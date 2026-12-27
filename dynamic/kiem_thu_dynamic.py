"""Kiểm thử Dynamic Dashboard: hợp đồng, provider HTTP, selftest trình duyệt, tương tác DOM thật và luồng đầu-cuối.

    python dynamic/kiem_thu_dynamic.py --fixtures <ZIP dynamic_dashboard_Loc_v1 hoặc thư mục giải nén>

Cần đã dựng dynamic/out/dynamic_demo.html (tao_demo.py hoặc provider.py). Chrome/Edge headless dùng cho phần
trình duyệt; đặt biến CHROME nếu không ở đường dẫn mặc định. Kết quả ghi vào dynamic/out/kiem_thu_dynamic.json.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html as htmlmod
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hop_dong as hd  # noqa: E402
import phat_hien as ph  # noqa: E402
import tao_demo  # noqa: E402
import goi_nghien_cuu as gn  # noqa: E402
import kiem_thu_tuong_tac as ktt  # noqa: E402

OUT = HERE / "out"
HTML = OUT / "dynamic_demo.html"
KQ: list[dict] = []


def ok(nhom: str, ten: str, dat: bool, chi_tiet="") -> bool:
    KQ.append({"nhom": nhom, "ten": ten, "ok": bool(dat), "chi_tiet": str(chi_tiet)[:300]})
    print(f"  [{'OK ' if dat else 'LỖI'}] {nhom} · {ten}" + (f" · {chi_tiet}" if chi_tiet and not dat else ""), flush=True)
    return dat


# ------------------------------------------------------------------ 1. hợp đồng (Python)
def kiem_hop_dong(files: dict[str, bytes]) -> None:
    rd = lambda n: json.loads(files[n].decode("utf-8"))  # noqa: E731
    ids = set(hd.DEMO_IDS)
    for n in tao_demo.CAN[2:]:
        try:
            hd.kiem_snapshot(rd(n), ids)
            ok("hợp đồng", f"fixture {n.split('/')[-1]} hợp lệ", True)
        except hd.LoiHopDong as e:
            ok("hợp đồng", f"fixture {n.split('/')[-1]} hợp lệ", False, e)
    p = rd("fixtures/replay_session.json")
    hd.kiem_phien(p, ids)
    ok("hợp đồng", "replay_session 37 mốc đúng thứ tự", len(p["frames"]) == 37)
    base = rd("fixtures/latest_complete.json")

    def sai(ten, fn):
        s = copy.deepcopy(base)
        fn(s)
        try:
            hd.kiem_snapshot(s, ids)
            ok("hợp đồng", f"từ chối: {ten}", False, "lọt qua")
        except hd.LoiHopDong as e:
            ok("hợp đồng", f"từ chối: {ten}", True, e)

    sai("timezone khác", lambda s: s.update(timezone="UTC"))
    sai("offset +00:00", lambda s: s.update(observed_at="2031-06-02T09:00:00+00:00"))
    sai("ngày không tồn tại", lambda s: s.update(session_date="2031-02-30"))
    sai("mốc ngoài khung", lambda s: s.update(time_slot="19:05"))
    sai("mốc lệch bước 5 phút", lambda s: s.update(time_slot="16:03"))
    sai("scheduled_at không khớp mốc", lambda s: s.update(scheduled_at="2031-06-02T16:05:00+07:00"))
    sai("observed > generated", lambda s: s.update(observed_at="2031-06-02T16:00:20+07:00"))
    sai("schema 2.0", lambda s: s.update(schema_version="2.0"))
    sai("source_mode lạ", lambda s: s.update(source_mode="REALTIME"))
    sai("11 hàng", lambda s: s["rows"].pop())
    sai("13 hàng", lambda s: s["rows"].append(copy.deepcopy(s["rows"][0])))
    sai("trùng ID", lambda s: s["rows"][1].update(segment_direction_id="DEMO_01"))
    sai("ID lạ", lambda s: s["rows"][0].update(segment_direction_id="DEMO_99"))
    sai("CI > 1", lambda s: s["rows"][0].update(congestion_index=1.2))
    sai("CI là chuỗi", lambda s: s["rows"][0].update(congestion_index="0.5"))
    sai("CI NaN", lambda s: s["rows"][0].update(congestion_index=float("nan")))
    sai("tốc độ âm", lambda s: s["rows"][0].update(speed_kmh=-1))
    sai("mã WMO thập phân", lambda s: s["rows"][0].update(weather_code=61.5))
    sai("cờ hợp lệ nhưng null", lambda s: s["rows"][0].update(congestion_index=None))
    sai("COMPLETE nhưng thiếu CI", lambda s: (s["rows"][0].update(congestion_index=None),
                                              s["rows"][0]["quality_flags"].update(valid_ci=False)))
    sai("missing_reason lạ", lambda s: s["rows"][0].update(missing_reason="BROKEN"))
    sai("age âm", lambda s: s["freshness"].update(age_seconds=-5))
    # mưa 0 là hợp lệ, không phải thiếu
    s = copy.deepcopy(base)
    s["rows"][0].update(precipitation_mm=0, weather_code=0)
    s["rows"][0]["quality_flags"]["valid_weather"] = True
    try:
        hd.kiem_snapshot(s, ids)
        ok("hợp đồng", "mưa 0 mm hợp lệ (không coi là thiếu)", True)
    except hd.LoiHopDong as e:
        ok("hợp đồng", "mưa 0 mm hợp lệ (không coi là thiếu)", False, e)


# ------------------------------------------------------------------ 2. provider HTTP
def cong_trong() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Provider:
    def __init__(self, fixtures: Path, *args: str, cho_s: float = 30, port: int | None = None):
        self.port = port or cong_trong()
        self.runtime = Path(tempfile.mkdtemp(prefix="dd_rt_"))
        env = dict(os.environ, PROVIDER_QUIET="1", PYTHONIOENCODING="utf-8")
        self.p = subprocess.Popen([sys.executable, str(HERE / "provider.py"), "--fixtures", str(fixtures), "--no-build",
                                   "--port", str(self.port), "--runtime", str(self.runtime), *args],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True, encoding="utf-8")
        self.lines: list[str] = []
        threading.Thread(target=self._doc, daemon=True).start()
        t0 = time.time()
        while time.time() - t0 < cho_s:
            if any(l.startswith("Mở:") for l in self.lines):
                break
            if self.p.poll() is not None:
                raise RuntimeError("provider thoát sớm:\n" + "\n".join(self.lines))
            time.sleep(0.1)
        self.cho(lambda: self.get("/api/v1/latest", count_viewer=False)[0] == 200, 10)

    def _doc(self):
        for l in self.p.stdout:
            self.lines.append(l.rstrip())

    def get(self, path: str, headers=None, method="GET", count_viewer=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        if not count_viewer and path == "/api/v1/latest":
            path = "/api/v1/status"  # thăm dò sẵn sàng mà không bật cờ "đã có người xem"
            c.request(method, path, headers=headers or {})
            r = c.getresponse()
            body = r.read()
            c.close()
            st = json.loads(body)
            return (200 if st.get("data_version") else 404), {}, body
        c.request(method, path, headers=headers or {})
        r = c.getresponse()
        body = r.read()
        h = {k.lower(): v for k, v in r.getheaders()}
        c.close()
        return r.status, h, body

    @staticmethod
    def cho(fn, timeout=10.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if fn():
                    return True
            except OSError:
                pass
            time.sleep(0.1)
        return False

    def dong(self):
        self.p.terminate()
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.kill()
        shutil.rmtree(self.runtime, ignore_errors=True)


def kiem_provider(fixtures: Path) -> None:
    N = "provider"
    pv = Provider(fixtures, "--interval", "1", "--stop-after", "6", "--wait-viewer")
    try:
        st, h, b = pv.get("/api/v1/latest")
        f0 = json.loads(b)
        ok(N, "GET latest 200 + frame hợp lệ 16:00 COMPLETE", st == 200 and f0["time_slot"] == "16:00"
           and f0["source_status"] == "COMPLETE" and hd.kiem_snapshot(f0, set(hd.DEMO_IDS)) is not None)
        ok(N, "latest có ETag + Cache-Control no-cache + nosniff",
           bool(h.get("etag")) and h.get("cache-control") == "no-cache" and h.get("x-content-type-options") == "nosniff", h)
        ok(N, "latest Content-Type JSON utf-8", h.get("content-type") == "application/json; charset=utf-8")
        st2, h2, b2 = pv.get("/api/v1/latest", {"If-None-Match": h["etag"]})
        ok(N, "If-None-Match khớp → 304 rỗng", st2 == 304 and b2 == b"" and h2.get("etag") == h["etag"], st2)
        st3, _, _ = pv.get("/api/v1/latest", {"If-None-Match": '"khac"'})
        ok(N, "If-None-Match khác → 200", st3 == 200)
        stt = json.loads(pv.get("/api/v1/status")[2])
        ok(N, "status: SYNTHETIC, sim_clock_rate = 300/interval", stt["source_mode"] == "SYNTHETIC"
           and stt["sim_clock_rate"] == 300 and "SYNTHETIC" in stt["stream"]["note"], stt)
        ses = pv.get("/api/v1/session?date=2031-06-02")[0]
        ok(N, "session khi đang phát → 404 (chưa đủ 37 mốc)", ses == 404, ses)
        ok(N, "session sai ngày → 404", pv.get("/api/v1/session?date=2031-06-09")[0] == 404)

        # đọc dồn dập trong lúc thay nguyên tử
        loi, n, versions = [], 0, [f0["data_version"]]
        t0 = time.time()
        while time.time() - t0 < 4.5:
            s_, h_, b_ = pv.get("/api/v1/latest")
            n += 1
            try:
                fr = json.loads(b_)
                hd.kiem_snapshot(fr, set(hd.DEMO_IDS))
                if not versions or versions[-1] != fr["data_version"]:
                    versions.append(fr["data_version"])
                if h_["etag"].strip('"') != hashlib.sha256(b_).hexdigest()[:32]:
                    loi.append("etag không khớp nội dung")
            except Exception as e:  # noqa: BLE001
                loi.append(repr(e)[:80])
        ok(N, f"{n} lần đọc trong lúc thay latest.json: luôn là JSON đầy đủ, hợp lệ", not loi and n > 20, loi[:3])
        tep = json.loads((pv.runtime / "latest.json").read_text(encoding="utf-8"))
        ok(N, "runtime/latest.json (thay nguyên tử) trùng frame đang phục vụ",
           tep["data_version"] == json.loads(pv.get("/api/v1/latest")[2])["data_version"], tep["data_version"])
        ok(N, "không để lại tệp tạm", not list(pv.runtime.glob("*.tmp")), list(pv.runtime.iterdir()))
        slots = [v.split("-")[4] for v in versions]
        ok(N, "phiên bản tăng dần, không lùi mốc", slots == sorted(slots, key=int) and len(slots) >= 3, versions)
        ok(N, "stream đổi 16:00 COMPLETE → 16:05 PARTIAL", len(versions) >= 2 and "COMPLETE" in versions[0]
           and "PARTIAL" in versions[1], versions[:2])

        # chỉ đường dẫn trong danh sách cho phép
        for p in ["/hop_dong.py", "/provider.py", "/runtime/latest.json", "/out/dynamic_demo.html", "/../hop_dong.py",
                  "/%2e%2e/hop_dong.py", "/api/v1/../../provider.py", "/api/v1/latest/../../provider.py",
                  "//etc/passwd", "/.git/config", "/dynamic/provider.py", "/api/v1/latest.json"]:
            stp = pv.get(p)[0]
            ok(N, f"chặn {p}", stp == 404, stp)
        ok(N, "POST → 501", pv.get("/api/v1/latest", method="POST")[0] == 501)
        sth, hh, _ = pv.get("/")
        csp = hh.get("content-security-policy", "")
        ok(N, "GET / có CSP connect-src 'self' (không gọi nguồn ngoài)", sth == 200 and "connect-src 'self'" in csp
           and "default-src 'none'" in csp, csp)

        # chỉ bind loopback
        lan = None
        try:
            lan = next((ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith("127.")), None)
        except OSError:
            pass
        if lan:
            try:
                with socket.create_connection((lan, pv.port), timeout=1.5):
                    ok(N, f"không nghe trên IP LAN {lan}", False, "kết nối được")
            except OSError:
                ok(N, f"không nghe trên IP LAN {lan}", True)
        else:
            ok(N, "không nghe trên IP LAN (không có IP LAN để thử, bỏ qua)", True)
    finally:
        pv.dong()

    pv = Provider(fixtures, "--interval", "1", "--start", "35")
    try:
        ok(N, "session đủ 37 mốc → 200 + hợp lệ",
           pv.cho(lambda: pv.get("/api/v1/session?date=2031-06-02")[0] == 200, 8)
           and hd.kiem_phien(json.loads(pv.get("/api/v1/session?date=2031-06-02")[2]), set(hd.DEMO_IDS)) is not None)
    finally:
        pv.dong()

    for sc, kv in [("partial", "PARTIAL"), ("stale", "COMPLETE"), ("no_data", "NO_DATA")]:
        pv = Provider(fixtures, "--scenario", sc)
        try:
            f = json.loads(pv.get("/api/v1/latest")[2])
            stt = json.loads(pv.get("/api/v1/status")[2])
            extra = f["freshness"]["state"] == "STALE" if sc == "stale" else True
            ok(N, f"kịch bản {sc}: {kv}, sim_clock_rate 1", f["source_status"] == kv and stt["sim_clock_rate"] == 1 and extra,
               f["data_version"])
        finally:
            pv.dong()


# ------------------------------------------------------------------ 3–4. trình duyệt
def tim_chrome() -> str | None:
    for c in [os.environ.get("CHROME"), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chrome")]:
        if c and Path(c).exists():
            return c
    return None


def chrome_dom(chrome: str, url: str, budget_ms: int, chan_mang: bool, shot: Path | None = None) -> str:
    prof = tempfile.mkdtemp(prefix="dd_chrome_")
    args = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}",
            f"--virtual-time-budget={budget_ms}", "--window-size=1440,1500"]
    if chan_mang:
        args.append("--host-resolver-rules=MAP * ~NOTFOUND")
    args += ([f"--screenshot={shot}"] if shot else ["--dump-dom"]) + [url]
    try:
        for lan in range(2):  # Chrome headless đôi khi treo: dừng và thử lại một lần, không làm sập cả bộ kiểm thử
            try:
                r = subprocess.run(args, capture_output=True, timeout=180)
                return r.stdout.decode("utf-8", "replace")
            except subprocess.TimeoutExpired:
                print(f"  (Chrome treo quá 180 s, lần {lan + 1}/2)", flush=True)
        return ""
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def text_nhin_thay(dom: str) -> str:
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", dom, flags=re.S)
    t = re.sub(r"<svg.*?</svg>", " ", t, flags=re.S)
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", t)))


def kiem_selftest(chrome: str, html: Path = HTML, N: str = "selftest trình duyệt") -> None:
    dom = chrome_dom(chrome, html.as_uri() + "?test=1#selftest", 90000, True)
    m = re.search(r'<pre id="selftest-json"[^>]*>(.*?)</pre>', dom, re.S)
    if not ok(N, "trang file:// chạy selftest khi chặn mạng", bool(m)):
        return
    d = json.loads(htmlmod.unescape(m.group(1)))
    for c in d.get("results", []):
        KQ.append({"nhom": N, "ten": str(c.get("name")), "ok": bool(c.get("ok")), "chi_tiet": str(c.get("detail"))[:200]})
        if not c.get("ok"):
            print(f"  [LỖI] {N} · {c}")
    ok(N, f"tổng {d.get('pass')}/{d.get('total')} ca", d.get("pass") == d.get("total") and d.get("total", 0) > 0)


def kiem_offline(chrome: str) -> None:
    N = "replay offline"
    for slot, mong in [(0, "16:00"), (13, "17:05"), (36, "19:00")]:
        t = text_nhin_thay(chrome_dom(chrome, HTML.as_uri() + f"?slot={slot}", 15000, True))
        ok(N, f"file:// chặn mạng, mốc {mong}: REPLAY + nhãn SYNTHETIC, không NaN/undefined",
           f"mốc {slot + 1}/37" in t and f"CI từng hướng tại mốc {mong}" in t and "REPLAY" in t
           and "SYNTHETIC DEMO" in t and "NaN" not in t and "undefined" not in t, t[:160])


def kiem_dau_cuoi(chrome: str, fixtures: Path) -> None:
    N = "đầu-cuối"
    pv = Provider(fixtures, "--interval", "2", "--stop-after", "3", "--wait-viewer")
    try:
        dom = chrome_dom(chrome, f"http://127.0.0.1:{pv.port}/?test=1&poll=0.5", 20000, False, None)
        t = text_nhin_thay(dom)
        nhan = re.findall(r"Nhận 2031-06-02 (\d\d:\d\d) · (\w+) · CI hợp lệ (\d+)/12", t)
        nhan = list(reversed(nhan))  # nhật ký mới nhất ở trên
        mong = [("16:00", "COMPLETE", "12"), ("16:05", "PARTIAL", "11"), ("16:10", "COMPLETE", "12")]
        ok(N, "một trang, không reload: nhận 16:00 COMPLETE 12/12 → 16:05 PARTIAL 11/12 (→ 16:10 nếu kịp)",
           len(nhan) >= 2 and nhan == mong[:len(nhan)], nhan)
        ok(N, "không có frame bị từ chối", "Từ chối" not in t)
        ok(N, "có 304 khi không có frame mới", "304 · không có frame mới" in t)
        ok(N, "không hiện NaN/undefined", "NaN" not in t and "undefined" not in t)
        pill = re.findall(r'class="state st-(\w+)"', dom)
        ok(N, "giữ nhãn SYNTHETIC DEMO, nhãn trạng thái không phải LIVE", "SYNTHETIC DEMO" in t
           and len(pill) == 1 and pill[0] != "LIVE", pill)
        ok(N, "luồng dừng → đồng hồ mô phỏng chạy tiếp → STALE", "STALE" in t)
        chrome_dom(chrome, f"http://127.0.0.1:{pv.port}/?poll=5", 6000, False, OUT / "kiem_thu_dau_cuoi.png")
    finally:
        pv.dong()


# ------------------------------------------------------------------ 5. quét tĩnh
def kiem_tinh() -> None:
    N = "quét tĩnh"
    s = HTML.read_text(encoding="utf-8")
    ok(N, "HTML không nạp script/style ngoài", not re.search(r"<script[^>]+src=|<link[^>]+href=\"?https?:", s))
    cfg = re.search(r'<script type="application/json" id="cfg">(.*?)</script>', s, re.S)
    nguon = "".join(p.read_text(encoding="utf-8") for p in HERE.glob("*.py") if p.name != Path(__file__).name) + (HERE / "khung_dynamic.html").read_text(encoding="utf-8")
    mau = re.compile(r"(?i)tomtom|api[_-]?key\s*[=:]|apikey|secret\s*[=:]|bearer\s+[a-z0-9]|AIza[0-9A-Za-z_-]{20}|sk-[A-Za-z0-9]{20}|ghp_[A-Za-z0-9]{20}")
    hit = mau.findall(((cfg.group(1) if cfg else "") + nguon).replace("TomTom Traffic Flow", ""))  # chỉ bỏ dòng ghi nguồn
    ok(N, "không có khóa/token trong nguồn và dữ liệu nhúng", not hit, hit[:5])
    ok(N, "dữ liệu nhúng chỉ là SYNTHETIC", cfg is not None and '"source_mode":"LIVE"' not in cfg.group(1)
       and '"source_mode":"SYNTHETIC"' in cfg.group(1))
    k = (HERE / "khung_dynamic.html").read_text(encoding="utf-8")
    gan = re.findall(r"innerHTML\s*=\s*([^;]+);", k)
    ok(N, "innerHTML chỉ nhận icon hằng (ICON/STATE_ICON), dữ liệu đi qua textContent",
       all(re.fullmatch(r"(STATE_)?ICON\[\w+\]|S\.rep\.playing \? ICON\.\w+ : ICON\.\w+|ICON\.\w+", g.strip()) for g in gan)
       and "insertAdjacentHTML" not in k and "outerHTML" not in k, gan)


def kiem_quan_sat(goi: Path, chrome: str | None, routes: Path) -> None:
    """Gói phiên quan sát riêng: checksum, hợp đồng, nhãn nguồn, đối chiếu QC và hiển thị offline. Không ghi số liệu ra kết quả."""
    N = "phiên quan sát"
    ids = {c["id"] for c in hd.catalog_main12(routes)}
    phien, moc = tao_demo.doc_phien_quan_sat(goi, ids)
    ok(N, f"checksum gói + kiem_phien main12 cho {len(phien)} phiên", len(phien) >= 1, moc)
    for p in phien:
        nci = sum(r["quality_flags"]["valid_ci"] for f in p["frames"] for r in f["rows"])
        nul = all(f["observed_at"] is None and f["published_at"] is None and f["freshness"]["state"] == "UNKNOWN" for f in p["frames"])
        ok(N, f"{p['session_date']}: REPLAY/observed, research_eligible false, giờ đo/phát null → UNKNOWN",
           p["source_mode"] == "REPLAY" and p["source_origin"] == "observed" and p["research_eligible"] is False and nul)
        khong_bu_0 = all((r["congestion_index"] is None) == (not r["quality_flags"]["valid_ci"]) for f in p["frames"] for r in f["rows"])
        ok(N, f"{p['session_date']}: CI thiếu giữ null (không điền 0), CI hợp lệ {nci}/444", khong_bu_0)
    html = OUT / "dynamic_quan_sat.html"
    if not chrome or not html.exists():
        ok(N, "hiển thị offline (cần Chrome và out/dynamic_quan_sat.html)", False, "chưa dựng hoặc không có Chrome")
        return
    for slot in (0, 21, 36):
        t = text_nhin_thay(chrome_dom(chrome, html.as_uri() + f"?slot={slot}", 15000, True))
        ok(N, f"file:// chặn mạng, mốc {hd.SLOTS[slot]}: nhãn QUAN SÁT, không SYNTHETIC/LIVE, không tọa độ, không NaN",
           "DỮ LIỆU QUAN SÁT" in t and "không phải LIVE" in t and "SYNTHETIC DEMO" not in t and "REPLAY" in t
           and f"mốc {slot + 1}/37" in t and "->" not in t and "NaN" not in t and "undefined" not in t, t[:160])


# ------------------------------------------------------------------ 8. Research Full24 + tích hợp
def kiem_phat_hien(noi_dung: Path, kpis: dict) -> None:
    """Panel phát hiện đã duyệt: SHA-256 ghim, số khớp con số đã công bố, bản sửa tạm bị từ chối (không ghi ra đĩa)."""
    N = "phát hiện đã duyệt"
    sha = hashlib.sha256(noi_dung.read_bytes()).hexdigest()
    ok(N, "gói nội dung khớp SHA-256 ghim trong PHASE_5.md", sha == ph.NOI_DUNG_SHA256, sha[:12])
    files, _ = tao_demo.doc_goi(noi_dung, ph.NOI_DUNG_SHA256)
    kq = ph.doc_phat_hien(files, kpis)
    txt = " ".join(" ".join(d) for g in kq["nhom"] for d in g["dong"])
    can = ["7.720/9.940", "60/288", "[17:45; 18:00)", "17:55 (0,39469)", "23/24 ngày", "+0,05600 [0,04448; 0,06880]", "808 cặp",
           "−9,96% [−15,49%; −4,05%]", "+6,35%", "gộp −0,02656 [−0,04594; −0,00877]", "−0,00482 [−0,02674; 0,01141] (khoảng chứa 0)",
           "−0,07937", "+0,040", "−0,905", "Pearson 0,848, Spearman 0,887", "Pearson gộp 0,720 trên 8.218 cặp → 0,036",
           "1. Trương Định · d430 A→B 0,497 (23/24) · 2. Điện Biên Phủ · c115 A→B 0,481 (17/24)", "12. Trường Chinh · 26bd A→B"]
    thieu = [c for c in can if c not in txt]
    ok(N, f"{sum(len(g['dong']) for g in kq['nhom'])} dòng trong 4 nhóm khớp {len(can)} con số đã công bố", not thieu and len(kq["nhom"]) == 4, thieu)
    ok(N, "không có câu nhân quả khẳng định; dòng mưa ghi rõ không suy ra tác động",
       "không suy ra mưa làm giảm ùn tắc" in txt and "làm giảm ùn tắc." not in txt.replace("không suy ra mưa làm giảm ùn tắc.", ""))

    def thu(ten, sua, kp=kpis):
        f = dict(files)
        sua(f)
        try:
            ph.doc_phat_hien(f, kp)
            ok(N, f"từ chối: {ten}", False, "đã nhận")
        except (hd.LoiHopDong, KeyError, ValueError) as e:
            ok(N, f"từ chối: {ten}", True, e)

    def sua_csv(ten, fn):
        def _s(f):
            f[ten] = fn(f[ten].decode("utf-8-sig")).encode("utf-8")
        return _s
    thu("thiếu bảng 5B/ranking", lambda f: f.pop("tables/5B/ranking.csv"))
    thu("5B/effects trùng dòng CI week", sua_csv("tables/5B/effects.csv", lambda t: t + [l for l in t.splitlines() if l.startswith("CI,week,")][0] + "\n"))
    thu("5B/effects lệch research_kpis (hiệu cuối tuần CI)", sua_csv("tables/5B/effects.csv", lambda t: t.replace("CI,week,-0.0367455234646", "CI,week,-0.0467455234646")))
    k2 = json.loads(json.dumps(kpis)); k2["peak"][0]["time_slot"] = "17:50"
    thu("đỉnh CI research_kpis khác 5A/peak", lambda f: None, k2)
    thu("giá trị không hữu hạn trong retention", sua_csv("tables/5B/retention.csv", lambda t: t.replace("0.417127770364", "nan")))
    tmp = Path(tempfile.mkdtemp(prefix="dd_nd_"))
    try:
        q = tmp / noi_dung.name
        q.write_bytes(noi_dung.read_bytes() + b"\0")
        r = subprocess.run([sys.executable, str(HERE / "tao_demo.py"), "--fixtures", str(FIXTURES_ARG[0]), "--research", str(RESEARCH_ARG[0]),
                            "--noi-dung", str(q), "--out", str(tmp / "x.html")], capture_output=True, text=True, encoding="utf-8",
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        ok(N, "tao_demo từ chối gói nội dung khác SHA-256 ghim, không tạo HTML",
           r.returncode != 0 and "khác SHA-256 đã ghim" in (r.stdout + r.stderr) and not (tmp / "x.html").exists(), (r.stdout + r.stderr)[-200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


FIXTURES_ARG: list[Path] = []
RESEARCH_ARG: list[Path] = []


def kiem_nghien_cuu(goi: Path, sessions: Path | None, chrome: str | None, routes: Path, fixtures: Path,
                    noi_dung: Path | None = None) -> None:
    """Loader Research riêng: checksum, guard (bản sửa tạm trong bộ nhớ/thư mục tạm), số đếm, HTML tích hợp. Không ghi số liệu thô."""
    N = "research"
    main12 = hd.catalog_main12(routes)
    rs = gn.doc_goi_nghien_cuu(goi, main12, tao_demo.doc_goi)
    c = rs["counts"]
    ok(N, "gói Research qua checksum + guard: 24 ngày, 10.656 khóa, CI 10.221, tốc độ 10.017, thời tiết 10.604",
       (len(rs["sessions"]), c["keys"], c["ci"], c["speed"], c["weather"]) == (24, 10656, 10221, 10017, 10604), rs["moc"])
    ok(N, "tham chiếu cố định 888 hàng; 24 tệp LOO, mỗi tệp loại đúng ngày và còn 23 ngày",
       len(rs["ref"]["rows"]) == 888 and len(rs["loo"]) == 24
       and all(v["excluded_date"] == d and v["dates"] == 23 for d, v in rs["loo"].items()))
    ok(N, "KPI nghiên cứu và ML là bảng cố định", rs["kpis"]["fixed"] is True and rs["ml"]["fixed"] is True)
    if noi_dung:
        kiem_phat_hien(noi_dung, rs["kpis"])

    files, _ = tao_demo.doc_goi(goi)
    tu_choi = (hd.LoiHopDong, SystemExit, KeyError, ValueError, TypeError)

    def thu(ten: str, sua, sua_digest: bool = True) -> None:
        f = dict(files)
        sua(f)
        if sua_digest:
            man = json.loads(f["manifest.json"])
            for n in man["digests"]:
                if n in f:
                    man["digests"][n] = hashlib.sha256(f[n]).hexdigest()
            f["manifest.json"] = json.dumps(man).encode()
        try:
            gn.doc_goi_nghien_cuu(goi, main12, lambda _src: (f, "bản sửa tạm"))
            ok(N, f"từ chối: {ten}", False, "loader đã nhận")
        except tu_choi as e:
            ok(N, f"từ chối: {ten}", True, e)

    def sua_json(ten_tep: str, fn):
        def _s(f):
            o = json.loads(f[ten_tep])
            fn(o)
            f[ten_tep] = json.dumps(o, ensure_ascii=False).encode()
        return _s

    S1 = "sessions/2026-12-01.json"
    thu("phiên sửa mà không cập nhật digest manifest", sua_json(S1, lambda o: o["frames"][5]["rows"][0].update(speed_kmh=1.0)), sua_digest=False)
    thu("trùng ID hàng ở frame đầu", sua_json(S1, lambda o: o["frames"][0]["rows"][1].update(segment_direction_id=o["frames"][0]["rows"][0]["segment_direction_id"])))

    def thanh_operational(o):
        for x in [o, *o["frames"]]:
            x.update(data_scope="operational", research_eligible=False)
    thu("phiên Research đổi nhãn thành Operational", sua_json(S1, thanh_operational))

    def utc(o):
        for x in [o, *o["frames"]]:
            x["timezone"] = "UTC"
    thu("timezone UTC", sua_json(S1, utc))
    thu("một frame khác nhãn phiên", sua_json(S1, lambda o: o["frames"][7].update(research_eligible=False)))
    thu("manifest thiếu một ngày", sua_json("manifest.json", lambda o: o["dates"].remove("2026-12-01")))
    thu("LOO ghi sai ngày bị loại", sua_json("loo/2026-12-01.json", lambda o: o.update(excluded_date="2026-12-02")))
    thu("tham chiếu thiếu một hàng", sua_json("historical_reference.json", lambda o: o["rows"].pop()))
    thu("KPI không khớp số đếm tính lại", sua_json("research_kpis.json", lambda o: o["description"][0].update(n=o["description"][0]["n"] + 1)))
    thu("KPI không đánh dấu cố định", sua_json("research_kpis.json", lambda o: o.update(fixed=False)))
    thu("thêm phiên ngoài manifest", lambda f: f.__setitem__("sessions/2026-11-23.json", f[S1]))
    # P2-01: metadata ML sai hợp đồng sau checksum (digest đã cập nhật, fixed vẫn true)
    ML = "ml_results.json"
    thu("ML không đánh dấu cố định", sua_json(ML, lambda o: o.update(fixed=False)))
    thu("ML stage dòng đầu = INVALID", sua_json(ML, lambda o: o["rows"][0].update(stage="INVALID")))
    thu("ML unit = INVALID", sua_json(ML, lambda o: o.update(unit="INVALID")))
    thu("ML trùng khóa stage × scenario × model", sua_json(ML, lambda o: o["rows"][1].update(
        {k: o["rows"][0][k] for k in ("stage", "scenario", "model")})))
    thu("ML thiếu một dòng (23/24)", sua_json(ML, lambda o: o["rows"].pop()))
    thu("ML n của tập Test sai", sua_json(ML, lambda o: next(r for r in o["rows"] if r["stage"] == "Test").update(n=1571)))
    thu("ML MAE âm", sua_json(ML, lambda o: o["rows"][2].update(mae=-0.01)))
    thu("ML RMSE nhỏ hơn MAE", sua_json(ML, lambda o: o["rows"][3].update(rmse=o["rows"][3]["mae"] / 2)))
    try:
        gn.kiem_ml(rs["ml"])
        ok(N, "bảng ML gốc qua kiểm metadata: unit CI, 24 khóa, n 3.148/2.349/1.570", True)
    except tu_choi as e:
        ok(N, "bảng ML gốc qua kiểm metadata: unit CI, 24 khóa, n 3.148/2.349/1.570", False, e)

    tmp = Path(tempfile.mkdtemp(prefix="dd_rs_"))
    try:
        import zipfile
        with zipfile.ZipFile(goi) as z:
            z.extractall(tmp)
        q = tmp / S1
        q.write_bytes(q.read_bytes().replace(b'"16:00"', b'"16:00" ', 1))
        try:
            tao_demo.doc_goi(tmp)
            ok(N, "từ chối: tệp sửa 1 byte sai SHA256SUMS", False)
        except SystemExit as e:
            ok(N, "từ chối: tệp sửa 1 byte sai SHA256SUMS", True, e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ids = {x["id"] for x in main12}
    try:
        tao_demo.doc_phien_quan_sat(goi, ids, rs["manifest"]["dates"])
        ok(N, "loader Operational từ chối gói Research", False)
    except tu_choi as e:
        ok(N, "loader Operational từ chối gói Research", True, e)
    if sessions:
        try:
            gn.doc_goi_nghien_cuu(sessions, main12, tao_demo.doc_goi)
            ok(N, "loader Research từ chối gói Operational", False)
        except tu_choi as e:
            ok(N, "loader Research từ chối gói Operational", True, e)
        obs, _ = tao_demo.doc_phien_quan_sat(sessions, ids, rs["manifest"]["dates"])
        k = sum(len(f["rows"]) for p in obs for f in p["frames"])
        ok(N, "Research + Operational 14–15/12: 26 ngày, 11.544 khóa, không trùng ngày",
           len(rs["sessions"]) + len(obs) == 26 and c["keys"] + k == 11544
           and not {p["session_date"] for p in obs} & set(rs["manifest"]["dates"]))
    sai = []
    for d, mong in [("2026-12-01", False), ("2026-12-16", False), ("2026-12-20", True), ("2026-12-24", True), ("2026-12-25", False)]:
        try:
            gn.kiem_ngay_van_hanh(d, rs["manifest"]["dates"])
            if not mong:
                sai.append(d)
        except tu_choi:
            if mong:
                sai.append(d)
    ok(N, "ngày Operational: chỉ 14–15, 20–24/12 và không trùng Research", not sai, sai)

    html = OUT / "dynamic_tich_hop.html"
    if not chrome or not html.exists():
        ok(N, "HTML tích hợp (cần Chrome và out/dynamic_tich_hop.html)", False, "chưa dựng hoặc không có Chrome")
        return
    kiem_selftest(chrome, html, "selftest tích hợp")
    ktt.kiem_tuong_tac(chrome, html, ok, "tương tác tích hợp", OUT, ("research", "operational", "all") if sessions else ("research",))
    if sessions:
        import zipfile
        tmp = Path(tempfile.mkdtemp(prefix="dd_nhap_"))
        try:
            with zipfile.ZipFile(sessions) as z:
                goc = json.loads(z.read("sessions/2026-12-15.json"))
            hop_le = tmp / "2026-12-15.json"
            hop_le.write_text(json.dumps(goc, ensure_ascii=False), encoding="utf-8")
            sai = []
            for ten, fn in [("Operational đổi research_eligible = true", lambda o: [x.update(research_eligible=True) for x in [o, *o["frames"]]]),
                            ("Operational đổi sang ngày Research 01/12", lambda o: [x.update(session_date="2026-12-01") for x in [o, *o["frames"]]]),
                            ("JSON hỏng", None)]:
                q = tmp / f"sai_{len(sai)}.json"
                if fn is None:
                    q.write_text("{khong phai json", encoding="utf-8")
                else:
                    o = json.loads(json.dumps(goc)); fn(o); q.write_text(json.dumps(o, ensure_ascii=False), encoding="utf-8")
                sai.append((ten, q))
            ktt.kiem_nhap_tep(chrome, html, ok, "nhập JSON vận hành", hop_le, sai)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    # Panel "Phát hiện EDA đã duyệt" đã bỏ khỏi giao diện (toàn chữ, có biểu đồ tương ứng ở bản tĩnh); gói nội dung vẫn được kiểm ở kiem_phat_hien.
    ins = ["Kiểm định", "RMSE (CI)"] if noi_dung else []
    for q, can in [("scope=research&date=2026-11-26&slot=0", ["RESEARCH FULL24", "Kết quả nghiên cứu Full24", "Cố định", *ins]),
                   ("scope=research&date=2026-12-01&slot=21", ["không gồm ngày này", "Khám phá theo phạm vi · Research"]),
                   ("scope=all&slot=21", ["Mô tả mở rộng", "Tất cả hiện có (26)" if sessions else "Tất cả hiện có"]),
                   *([("scope=operational&date=2026-12-14&slot=21", ["OPERATIONAL", "Research 24 ngày", "research_eligible = false"])] if sessions else [])]:
        t = text_nhin_thay(chrome_dom(chrome, html.as_uri() + "?" + q, 20000, True))
        ok(N, f"file:// chặn mạng, {q}: nhãn đúng, không LIVE/SYNTHETIC/tọa độ/NaN",
           all(x in t for x in can) and "Phát hiện EDA đã duyệt" not in t and "không phải LIVE" in t and "SYNTHETIC DEMO" not in t and "->" not in t
           and "NaN" not in t and "undefined" not in t, [x for x in can if x not in t] or t[:160])
    if sessions:
        pv = Provider(fixtures, "--research", str(goi), "--sessions", str(sessions), "--routes", str(routes), "--replay-date", "2026-12-14",
                      "--interval", "1", "--stop-after", "3", "--wait-viewer", cho_s=180)
        try:
            dom = chrome_dom(chrome, f"http://127.0.0.1:{pv.port}/?poll=0.5", 90000, False)
            t = text_nhin_thay(dom)
            nhan = list(reversed(re.findall(r"Nhận 2026-12-14 (\d\d:\d\d)", t)))  # nhật ký mới nhất ở trên
            pill = re.findall(r'class="state st-(\w+)"', dom)
            ok(N, "provider phát phiên 14/12 qua HTTP: nhận 16:00 → 16:05 theo thứ tự",
               len(nhan) >= 2 and nhan == list(hd.SLOTS[:len(nhan)]), nhan)
            ok(N, "chế độ theo dõi: trạng thái REPLAY, nhãn OPERATIONAL, không LIVE", len(pill) == 1 and pill[0] in ("REPLAY", "NODATA")
               and "OPERATIONAL" in t and "không phải LIVE" in t and "Từ chối" not in t, pill)
            st = json.loads(pv.get("/api/v1/status")[2])
            ok(N, "/api/v1/status ghi REPLAY quan sát, không LIVE", st["source_mode"] == "REPLAY" and "không phải LIVE" in st["stream"]["note"], st["stream"])
        finally:
            pv.dong()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", required=True, type=Path)
    ap.add_argument("--bo-trinh-duyet", action="store_true", help="bỏ phần Chrome headless")
    ap.add_argument("--sessions", type=Path, default=None, help="gói phiên quan sát riêng (tùy chọn, cần đã dựng out/dynamic_quan_sat.html)")
    ap.add_argument("--routes", type=Path, default=HERE.parent / "analysis" / "phase1" / "routes.json")
    ap.add_argument("--research", type=Path, default=None, help="gói Research Full24 (tùy chọn, cần đã dựng out/dynamic_tich_hop.html)")
    ap.add_argument("--noi-dung", type=Path, default=None, help="gói nội dung Phase 5 (panel phát hiện đã duyệt, cần --research)")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    if not HTML.exists():
        raise SystemExit("Chưa có dynamic/out/dynamic_demo.html: chạy tao_demo.py trước")
    files, nguon = tao_demo.doc_fixtures(a.fixtures)
    print(f"Fixture: {nguon}\nHTML: {HTML.name} sha256 {hashlib.sha256(HTML.read_bytes()).hexdigest()}")
    print("1. Hợp đồng"); kiem_hop_dong(files)
    print("2. Provider"); kiem_provider(a.fixtures)
    print("3. Quét tĩnh"); kiem_tinh()
    chrome = None if a.bo_trinh_duyet else tim_chrome()
    if chrome:
        print("4. Selftest trình duyệt"); kiem_selftest(chrome)
        print("5. Replay offline"); kiem_offline(chrome)
        print("5b. Tương tác DOM thật (chuột, bàn phím)"); ktt.kiem_tuong_tac(chrome, HTML, ok, "tương tác demo", pham_vi=())
        print("6. Đầu-cuối qua provider"); kiem_dau_cuoi(chrome, a.fixtures)
        print("6b. Mất và nối lại provider (tiến trình thật, cùng cổng)")
        ktt.kiem_mat_ket_noi(chrome, lambda port, *x: Provider(a.fixtures, *x, port=port), ok, "mất/nối lại provider", OUT)
    else:
        print("Bỏ phần trình duyệt (không tìm thấy Chrome hoặc --bo-trinh-duyet)")
    if a.sessions:
        print("7. Phiên quan sát"); kiem_quan_sat(a.sessions, chrome, a.routes)
    if a.research:
        FIXTURES_ARG.append(a.fixtures); RESEARCH_ARG.append(a.research)
        print("8. Research Full24 + tích hợp"); kiem_nghien_cuu(a.research, a.sessions, chrome, a.routes, a.fixtures, a.noi_dung)
    n_ok = sum(r["ok"] for r in KQ)
    OUT.mkdir(exist_ok=True)
    (OUT / "kiem_thu_dynamic.json").write_text(json.dumps({
        "html_sha256": hashlib.sha256(HTML.read_bytes()).hexdigest(), "fixtures": nguon,
        "tong": len(KQ), "dat": n_ok, "chrome": bool(chrome), "ca": KQ}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nKẾT QUẢ: {n_ok}/{len(KQ)} đạt" + ("" if chrome else " (chưa gồm trình duyệt)"))
    sys.exit(0 if n_ok == len(KQ) else 1)


if __name__ == "__main__":
    main()
