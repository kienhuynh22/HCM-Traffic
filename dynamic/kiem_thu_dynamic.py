"""Kiểm thử Dynamic Dashboard: hợp đồng, provider HTTP, selftest trình duyệt và luồng đầu-cuối.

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
import tao_demo  # noqa: E402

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
    def __init__(self, fixtures: Path, *args: str):
        self.port = cong_trong()
        self.runtime = Path(tempfile.mkdtemp(prefix="dd_rt_"))
        env = dict(os.environ, PROVIDER_QUIET="1", PYTHONIOENCODING="utf-8")
        self.p = subprocess.Popen([sys.executable, str(HERE / "provider.py"), "--fixtures", str(fixtures), "--no-build",
                                   "--port", str(self.port), "--runtime", str(self.runtime), *args],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True, encoding="utf-8")
        self.lines: list[str] = []
        threading.Thread(target=self._doc, daemon=True).start()
        t0 = time.time()
        while time.time() - t0 < 30:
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
        r = subprocess.run(args, capture_output=True, timeout=180)
        return r.stdout.decode("utf-8", "replace")
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def text_nhin_thay(dom: str) -> str:
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", dom, flags=re.S)
    t = re.sub(r"<svg.*?</svg>", " ", t, flags=re.S)
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", t)))


def kiem_selftest(chrome: str) -> None:
    N = "selftest trình duyệt"
    dom = chrome_dom(chrome, HTML.as_uri() + "?test=1#selftest", 60000, True)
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
    hit = mau.findall((cfg.group(1) if cfg else "") + nguon)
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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", required=True, type=Path)
    ap.add_argument("--bo-trinh-duyet", action="store_true", help="bỏ phần Chrome headless")
    ap.add_argument("--sessions", type=Path, default=None, help="gói phiên quan sát riêng (tùy chọn, cần đã dựng out/dynamic_quan_sat.html)")
    ap.add_argument("--routes", type=Path, default=HERE.parent / "analysis" / "phase1" / "routes.json")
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
        print("6. Đầu-cuối qua provider"); kiem_dau_cuoi(chrome, a.fixtures)
    else:
        print("Bỏ phần trình duyệt (không tìm thấy Chrome hoặc --bo-trinh-duyet)")
    if a.sessions:
        print("7. Phiên quan sát"); kiem_quan_sat(a.sessions, chrome, a.routes)
    n_ok = sum(r["ok"] for r in KQ)
    OUT.mkdir(exist_ok=True)
    (OUT / "kiem_thu_dynamic.json").write_text(json.dumps({
        "html_sha256": hashlib.sha256(HTML.read_bytes()).hexdigest(), "fixtures": nguon,
        "tong": len(KQ), "dat": n_ok, "chrome": bool(chrome), "ca": KQ}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nKẾT QUẢ: {n_ok}/{len(KQ)} đạt" + ("" if chrome else " (chưa gồm trình duyệt)"))
    sys.exit(0 if n_ok == len(KQ) else 1)


if __name__ == "__main__":
    main()
