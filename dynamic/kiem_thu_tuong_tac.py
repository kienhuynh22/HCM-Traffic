"""Kiểm thử tương tác DOM thật cho thanh phát lại (lỗi P0-01, P1-01 của Phase 6B.1).

Chrome/Edge headless được điều khiển qua DevTools Protocol bằng thư viện chuẩn. Mọi thao tác là sự kiện chuột/bàn phím
thật của trình duyệt (Input.dispatchMouseEvent / Input.dispatchKeyEvent, isTrusted = true), không gọi hàm đổi state;
trang chỉ được đọc để so sánh. Chạy ở 1366×768 và 1920×1080, mạng bị chặn.

    python dynamic/kiem_thu_tuong_tac.py <tệp HTML> [--anh <thư mục ảnh>]
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

VIEWPORTS = ((1366, 768), (1920, 1080))
PHIM = {"End": 35, "Home": 36, "ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40}


class _WS:
    """WebSocket client tối thiểu (RFC 6455): frame văn bản, client có mask; đủ cho DevTools trên 127.0.0.1."""

    def __init__(self, url: str, timeout: float = 60):
        u = urllib.parse.urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {u.path} HTTP/1.1\r\nHost: {u.hostname}:{u.port}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        self.buf = bytearray()
        while b"\r\n\r\n" not in self.buf:
            self._nhan()
        i = self.buf.index(b"\r\n\r\n")
        if b" 101 " not in bytes(self.buf[:i]).split(b"\r\n")[0]:
            raise ConnectionError(bytes(self.buf[:i])[:200])
        del self.buf[:i + 4]

    def _nhan(self) -> None:
        c = self.s.recv(1 << 20)
        if not c:
            raise ConnectionError("DevTools đóng kết nối")
        self.buf += c

    def _doc(self, n: int) -> bytes:
        while len(self.buf) < n:
            self._nhan()
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    def _gui(self, op: int, data: bytes) -> None:
        n, mask = len(data), os.urandom(4)
        hdr = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n)
                                    if n < 65536 else bytes([0x80 | 127]) + struct.pack(">Q", n))
        self.s.sendall(hdr + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(data)))

    def gui(self, text: str) -> None:
        self._gui(1, text.encode())

    def nhan(self) -> str:
        msg = b""
        while True:
            b0, b1 = self._doc(2)
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._doc(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._doc(8))[0]
            mask = self._doc(4) if b1 & 0x80 else None
            data = self._doc(n)
            if mask:
                data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
            op = b0 & 0x0F
            if op == 8:
                raise ConnectionError("DevTools gửi close")
            if op == 9:
                self._gui(10, data)
                continue
            msg += data
            if b0 & 0x80 and op in (0, 1, 2):
                return msg.decode("utf-8")


class TrinhDuyet:
    """Một tab Chrome/Edge headless, viewport cố định, chặn mạng ngoài; mở qua DevTools với cổng ngẫu nhiên."""

    def __init__(self, chrome: str, w: int, h: int, loopback: bool = False):
        self.prof = tempfile.mkdtemp(prefix="dd_cdp_")
        self.p = subprocess.Popen([chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                   f"--user-data-dir={self.prof}", "--remote-debugging-port=0", f"--window-size={w},{h}",
                                   "--host-resolver-rules=MAP * ~NOTFOUND" + (", EXCLUDE 127.0.0.1" if loopback else ""), "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        f, het = Path(self.prof) / "DevToolsActivePort", time.time() + 60
        while not (f.exists() and f.read_text().strip()):
            if time.time() > het or self.p.poll() is not None:
                self.dong()
                raise RuntimeError("Chrome không mở cổng DevTools")
            time.sleep(0.1)
        port = int(f.read_text().split()[0])
        mo = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(50):
            tabs = [t for t in json.loads(mo.open(f"http://127.0.0.1:{port}/json/list", timeout=10).read()) if t["type"] == "page"]
            if tabs:
                break
            time.sleep(0.1)
        self.ws, self.id = _WS(tabs[0]["webSocketDebuggerUrl"]), 0
        self.goi("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)

    def goi(self, method: str, **params) -> dict:
        self.id += 1
        self.ws.gui(json.dumps({"id": self.id, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.nhan())
            if m.get("id") == self.id:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    def js(self, expr: str):
        r = self.goi("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description") or r["exceptionDetails"])
        return r["result"].get("value")

    def mo(self, url: str, san_sang: str, cho_s: float = 60) -> None:
        self.goi("Page.navigate", url=url)
        het = time.time() + cho_s
        while time.time() < het:
            try:
                if self.js(san_sang):
                    return
            except RuntimeError:
                pass
            time.sleep(0.2)
        raise RuntimeError(f"trang không sẵn sàng sau {cho_s} s")

    def phim(self, ten: str, lap: int = 1) -> None:
        vk = PHIM[ten]
        for _ in range(lap):
            for t in ("rawKeyDown", "keyUp"):
                self.goi("Input.dispatchKeyEvent", type=t, key=ten, code=ten, windowsVirtualKeyCode=vk, nativeVirtualKeyCode=vk)
        time.sleep(0.15)

    def hop(self, id_: str = "", css: str = "") -> list[float]:
        """Cuộn phần tử (theo id hoặc CSS selector) vào giữa màn hình rồi trả [x, y, w, h] theo viewport."""
        css = css or "#" + id_
        return self.js(f"(() => {{ const e = document.querySelector({json.dumps(css)}); e.scrollIntoView({{block: 'center'}});"
                       f" const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }})()")

    def chuot(self, x: float, y: float, keo_den: float | None = None) -> None:
        self.goi("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        self.goi("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", buttons=1, clickCount=1)
        if keo_den is not None:
            for k in range(1, 6):
                self.goi("Input.dispatchMouseEvent", type="mouseMoved", x=x + (keo_den - x) * k / 5, y=y, button="left", buttons=1)
            x = keo_den
        self.goi("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", buttons=0, clickCount=1)
        time.sleep(0.15)

    def bam(self, id_: str = "", css: str = "") -> None:
        x, y, w, h = self.hop(id_, css)
        self.chuot(x + w / 2, y + h / 2)

    def focus(self, id_: str) -> None:
        # Chỉ đặt focus như người dùng Tab tới control; giá trị thay đổi do phím thật gửi sau đó.
        self.hop(id_)
        self.js(f"document.getElementById({json.dumps(id_)}).focus()")

    def anh(self, path: Path) -> None:
        path.write_bytes(base64.b64decode(self.goi("Page.captureScreenshot", format="png")["data"]))

    def dong(self) -> None:
        try:
            if getattr(self, "ws", None):
                self.goi("Browser.close")
        except Exception:  # noqa: BLE001 — trình duyệt có thể đã thoát
            pass
        try:
            self.p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.p.kill()
        shutil.rmtree(self.prof, ignore_errors=True)


SAN_SANG = ("typeof S !== 'undefined' && S.mode === 'replay' && S.rep.sessions.length > 0 && "
            "document.getElementById('r-session').options.length > 0 && !!document.getElementById('c-heat').data")
TRANG_THAI = """(() => {
  const s = S.rep.sessions[S.rep.si], g = id => document.getElementById(id), sel = g('r-session'), h = g('c-heat');
  let hh = 0; const zs = JSON.stringify((h.data || []).map(t => t.z));
  for (let i = 0; i < zs.length; i++) hh = (hh * 31 + zs.charCodeAt(i)) | 0;
  return { si: S.rep.si, idx: S.rep.idx, playing: S.rep.playing, scope: S.rep.scope, date: s ? s.session_date : null,
    sel: sel.value, opt: sel.selectedOptions[0] ? sel.selectedOptions[0].textContent : '', rng: Number(g('r-range').value),
    now: g('r-now').firstChild.textContent, mdate: g('m-date').textContent, mslot: g('m-slot').textContent,
    kpis: g('kpis').innerText, kci: g('k-ci').innerText, dirs: g('dirs').innerText.length, heat: hh,
    dates: scopeIdx().map(i => S.rep.sessions[i].session_date), slot: SLOTS[S.rep.idx], slots: SLOTS };
})()"""


def _dmy(d: str) -> str:
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def _khop(t: dict) -> bool:
    """Control, header và state cùng chỉ một phiên/mốc."""
    return (t["sel"] == str(t["si"]) and t["opt"].startswith(_dmy(t["date"])[:5]) and t["mdate"] == _dmy(t["date"])
            and t["rng"] == t["idx"] and t["now"] == t["slot"] and t["mslot"] == t["slot"])


def kiem_tuong_tac(chrome: str, html: Path, ok, nhom: str, anh_dir: Path | None = None,
                   pham_vi: tuple[str, ...] = ("research", "operational", "all")) -> None:
    """pham_vi rỗng: trang mô phỏng (chỉ kiểm bộ chọn phiên và thanh thời gian của phạm vi đang mở)."""
    for w, h in VIEWPORTS:
        N, vp = f"{nhom} {w}×{h}", f"{w}x{h}"
        try:
            b = TrinhDuyet(chrome, w, h)
        except Exception as e:  # noqa: BLE001
            ok(N, "mở Chrome/Edge qua DevTools", False, e)
            continue
        try:
            q = f"?scope={pham_vi[0]}&slot=0" if pham_vi else ""
            b.mo(html.as_uri() + q, SAN_SANG)
            tt = lambda: b.js(TRANG_THAI)  # noqa: E731
            khoa0 = b.js(KHOA_CO_DINH)
            for sc in (pham_vi or ("",)):
                if sc:
                    b.bam(css=f'#r-scope button[data-v="{sc}"]')
                t0 = tt()
                ds, ten = t0["dates"], sc or t0["scope"]
                if sc:
                    ok(N, f"{ten}: bấm nút phạm vi bằng chuột", t0["scope"] == sc and _khop(t0), t0["scope"])
                # P0-01: đổi ngày bằng bàn phím trên bộ chọn Phiên (đầu, giữa, cuối)
                b.bam("r-reset"); b.focus("r-session"); b.phim("Home")
                t1 = tt()
                b.phim("End")
                t2 = tt()
                ok(N, f"{ten}: Phiên + End → ngày cuối {_dmy(ds[-1])}, mốc 16:00; header, KPI, heatmap đổi theo",
                   t2["date"] == ds[-1] and t2["idx"] == 0 and _khop(t2) and not t2["playing"]
                   and (len(ds) == 1 or (t2["heat"] != t1["heat"] and t2["kpis"] != t1["kpis"])),
                   {k: t2[k] for k in ("date", "sel", "opt", "mdate", "idx")})
                b.phim("Home")
                t3 = tt()
                ok(N, f"{ten}: Phiên + Home → ngày đầu {_dmy(ds[0])}", t3["date"] == ds[0] and _khop(t3) and t3["heat"] == t1["heat"],
                   {k: t3[k] for k in ("date", "sel", "mdate")})
                giua = len(ds) // 2
                b.phim("ArrowDown", giua)
                t4 = tt()
                ok(N, f"{ten}: Phiên + ArrowDown×{giua} → ngày giữa {_dmy(ds[giua])}", t4["date"] == ds[giua] and _khop(t4),
                   {k: t4[k] for k in ("date", "sel", "mdate")})
                # Đổi ngày khi đang phát (cần ≥ 2 ngày trong phạm vi): dừng phát, về 16:00 của phiên mới, không còn timer chạy ngầm
                if len(ds) > 1:
                    b.focus("r-session"); b.phim("Home")  # rời ngày cuối để End chắc chắn đổi phiên
                    b.bam("r-play"); time.sleep(1.5)
                    tp = tt()
                    b.focus("r-session"); b.phim("End")
                    t5 = tt(); time.sleep(1.5); t6 = tt()
                    ok(N, f"{ten}: đang phát (mốc {tp['idx']}) + End trên Phiên → {_dmy(ds[-1])} 16:00, dừng, không tự chạy tiếp",
                       tp["playing"] and tp["idx"] >= 1 and t5["date"] == ds[-1] and t5["idx"] == 0 and not t5["playing"]
                       and _khop(t5) and t6["idx"] == 0 and t6["date"] == ds[-1],
                       {"truoc": tp["idx"], "sau": t5["idx"], "sau_1_5s": t6["idx"], "date": t5["date"]})
                # P1-01: thanh thời gian bằng bàn phím
                b.focus("r-range"); b.phim("End")
                t7 = tt()
                ok(N, f"{ten}: thanh + End → 19:00 (mốc 37/37)", t7["idx"] == 36 and t7["slot"] == "19:00" and _khop(t7),
                   {k: t7[k] for k in ("idx", "rng", "now", "mslot")})
                b.phim("Home"); b.phim("ArrowRight")
                t8 = tt()
                ok(N, f"{ten}: thanh + Home, ArrowRight → 16:05", t8["idx"] == 1 and t8["now"] == "16:05" and _khop(t8),
                   {k: t8[k] for k in ("idx", "rng", "now")})
                if anh_dir and sc:
                    b.focus("r-range"); b.phim("End"); b.anh(anh_dir / f"tuong_tac_{vp}_{sc}.png"); b.phim("Home")
                # P1-01: thanh thời gian bằng chuột (click 78% và kéo 10% → 50%)
                x, y, rw, rh = b.hop("r-range")
                b.chuot(x + 0.78 * rw, y + rh / 2)
                t9 = tt()
                ok(N, f"{ten}: click 78% thanh → khoảng mốc 28 ({t9['now']})", 25 <= t9["idx"] <= 31 and _khop(t9),
                   {k: t9[k] for k in ("idx", "rng", "now")})
                b.chuot(x + 0.10 * rw, y + rh / 2, keo_den=x + 0.50 * rw)
                t10 = tt()
                ok(N, f"{ten}: kéo thanh 10% → 50% → khoảng mốc 18 ({t10['now']})", 15 <= t10["idx"] <= 21 and _khop(t10),
                   {k: t10[k] for k in ("idx", "rng", "now")})
                # Tua khi đang phát: dừng tại mốc vừa chọn; phát tiếp chạy từ mốc đó
                b.bam("r-play"); time.sleep(0.4)
                b.focus("r-range"); b.phim("End")
                t11 = tt(); time.sleep(1.5); t12 = tt()
                ok(N, f"{ten}: đang phát + End trên thanh → 19:00, dừng, giữ nguyên", t11["idx"] == 36 and not t11["playing"]
                   and t12["idx"] == 36 and _khop(t12), {"sau": t11["idx"], "sau_1_5s": t12["idx"]})
                b.phim("Home"); b.phim("ArrowRight", 3)
                b.bam("r-play"); time.sleep(1.6)
                t13 = tt()
                b.bam("r-play")
                t14 = tt(); time.sleep(1.4); t15 = tt()
                ok(N, f"{ten}: Home, ArrowRight×3, phát → tiếp từ 16:15; tạm dừng giữ mốc",
                   t13["playing"] and t13["idx"] >= 4 and not t14["playing"] and t15["idx"] == t14["idx"] and _khop(t15),
                   {"phat": t13["idx"], "dung": t14["idx"], "sau_1_4s": t15["idx"]})
                # Nút bước trước/sau và đặt lại bằng chuột
                i0 = tt()["idx"]
                b.bam("r-next"); a = tt()
                b.bam("r-prev"); b.bam("r-prev"); c = tt()
                b.bam("r-reset"); d = tt()
                ok(N, f"{ten}: nút tiến/lùi/đặt lại", a["idx"] == i0 + 1 and c["idx"] == i0 - 1 and d["idx"] == 0
                   and not d["playing"] and _khop(d), [i0, a["idx"], c["idx"], d["idx"]])
                if "2026-11-26" in ds and sc == "research":
                    b.focus("r-session"); b.phim("Home"); b.phim("ArrowDown", ds.index("2026-11-26"))
                    u0 = tt()
                    b.focus("r-range"); b.phim("ArrowRight"); u1 = tt(); b.phim("End"); u2 = tt()
                    ok(N, "research: 26/11 16:00 (0/12 CI) hiện “—”, rồi 16:05 và 19:00 có số",
                       u0["date"] == "2026-11-26" and u0["idx"] == 0 and "—" in u0["kci"] and _khop(u0)
                       and u1["now"] == "16:05" and "—" not in u1["kci"] and u2["now"] == "19:00" and _khop(u2),
                       [u0["kci"][:40], u1["kci"][:40], u2["now"]])
            if pham_vi and pham_vi[0] == "research":
                b.bam(css='#r-scope button[data-v="research"]'); b.focus("r-session"); b.phim("End")
                t = tt()
                ok(N, "quay lại Research sau Tất cả: End → 13/12", t["scope"] == "research" and t["date"] == "2026-12-13" and _khop(t),
                   t["date"])
            khoa1 = b.js(KHOA_CO_DINH)
            ok(N, "panel cố định (Full24, ML, phát hiện đã duyệt) không đổi sau mọi thao tác phạm vi, ngày, mốc",
               khoa1 == khoa0 and (not pham_vi or pham_vi[0] != "research" or (khoa0["fixed"] > 200 and khoa0["shown"])),
               {k: (khoa0[k], khoa1[k]) for k in ("fixed", "ins", "shown")})
        except Exception as e:  # noqa: BLE001 — một lỗi giao tiếp không được làm sập cả bộ kiểm thử
            ok(N, "kịch bản tương tác chạy hết", False, f"{type(e).__name__}: {e}")
        finally:
            b.dong()


KHOA_CO_DINH = """(() => { const f = document.getElementById('fixed'), i = document.getElementById('insights');
  return { fixed: f.textContent.length, ins: i ? i.textContent.length : 0, text: f.textContent + '|' + (i ? i.textContent : ''),
           shown: !f.hidden }; })()"""


def nhap_tep(b: "TrinhDuyet", path: Path) -> None:
    """Chọn tệp cho <input type=file id=r-file> qua DevTools (như người dùng chọn trong hộp thoại); trình duyệt tự phát change."""
    doc = b.goi("DOM.getDocument", depth=1)["root"]["nodeId"]
    node = b.goi("DOM.querySelector", nodeId=doc, selector="#r-file")["nodeId"]
    b.goi("DOM.setFileInputFiles", files=[str(path)], nodeId=node)


def kiem_nhap_tep(chrome: str, html: Path, ok, nhom: str, hop_le: Path, sai: list[tuple[str, Path]]) -> None:
    """Nhập JSON phiên Operational bằng ô chọn tệp thật: tệp hợp lệ chuyển sang Operational đúng ngày; tệp sai bị từ chối,
    trạng thái đang xem giữ nguyên."""
    for w, h in VIEWPORTS:
        N = f"{nhom} {w}×{h}"
        try:
            b = TrinhDuyet(chrome, w, h)
        except Exception as e:  # noqa: BLE001
            ok(N, "mở Chrome/Edge qua DevTools", False, e)
            continue
        try:
            b.mo(html.as_uri() + "?scope=research&date=2026-12-01&slot=21", SAN_SANG)
            log = lambda: b.js("document.getElementById('log').textContent")  # noqa: E731
            for ten, tep in sai:
                t0 = b.js(TRANG_THAI); n0 = log().count("Tệp phiên bị từ chối")
                nhap_tep(b, tep); time.sleep(0.8)
                t1 = b.js(TRANG_THAI)
                ok(N, f"nhập tệp sai ({ten}) → từ chối, giữ nguyên phiên đang xem",
                   log().count("Tệp phiên bị từ chối") == n0 + 1 and (t1["scope"], t1["date"], t1["idx"]) == (t0["scope"], t0["date"], t0["idx"])
                   and _khop(t1), (t1["scope"], t1["date"], t1["idx"]))
            d = hop_le.stem
            nhap_tep(b, hop_le); time.sleep(0.8)
            t2 = b.js(TRANG_THAI)
            pill = b.js("document.getElementById('state').className")
            ok(N, f"nhập tệp Operational {_dmy(d)} → phạm vi Operational, ngày {_dmy(d)} 16:00, REPLAY, không LIVE",
               t2["scope"] == "operational" and t2["date"] == d and t2["idx"] == 0 and _khop(t2) and "st-REPLAY" in pill
               and (f"Phiên {_dmy(d)} đã có, chọn lại" in log() or f"phiên Operational {_dmy(d)} từ tệp" in log()),
               (t2["scope"], t2["date"], pill))
        except Exception as e:  # noqa: BLE001
            ok(N, "kịch bản nhập tệp chạy hết", False, f"{type(e).__name__}: {e}")
        finally:
            b.dong()


def kiem_mat_ket_noi(chrome: str, mo_provider, ok, nhom: str, anh_dir: Path | None = None) -> None:
    """Provider loopback thật: trang đang theo dõi → dừng tiến trình provider → trang báo OFFLINE, giữ frame tốt gần nhất,
    không LIVE, không NaN → chạy lại provider cùng cổng (mốc mới hơn) → trang tự nối lại và nhận frame mới, không reload.
    mo_provider(port, *args) trả đối tượng có .dong(); port None = chọn cổng trống."""
    for w, h in VIEWPORTS:
        N, vp = f"{nhom} {w}×{h}", f"{w}x{h}"
        pv = pv2 = b = None
        try:
            pv = mo_provider(None, "--interval", "1", "--stop-after", "3")
            port = pv.port
            b = TrinhDuyet(chrome, w, h, loopback=True)  # chỉ mở 127.0.0.1, mọi host khác vẫn bị chặn
            b.mo(f"http://127.0.0.1:{port}/?poll=0.5", "typeof S !== 'undefined' && S.mon.current && S.mon.current.time_slot === '16:10'", 30)
            g = lambda: b.js("""(() => ({ st: document.getElementById('state').className, conn: S.conn, err: S.errCount,
              slot: document.getElementById('m-slot').textContent, ver: S.mon.current && S.mon.current.data_version,
              log: document.getElementById('log').textContent, kpis: document.getElementById('kpis').innerText }))()""")  # noqa: E731
            a = g()
            ok(N, "đang theo dõi provider: nhận 16:00 → 16:10, không LIVE (SYNTHETIC)", a["slot"] == "16:10" and "st-LIVE" not in a["st"]
               and a["conn"] == "ok", a["st"])
            pv.dong(); pv = None
            het = time.time() + 15
            while time.time() < het and "st-OFFLINE" not in g()["st"]:
                time.sleep(0.2)
            time.sleep(1.5)
            c = g()
            ok(N, "dừng provider → OFFLINE · mất kết nối, giữ frame 16:10, có giãn cách thử lại, không NaN/undefined",
               "st-OFFLINE" in c["st"] and c["conn"] == "offline" and c["err"] >= 1 and c["slot"] == "16:10" and c["ver"] == a["ver"]
               and "Không kết nối được provider" in c["log"] and "NaN" not in c["kpis"] and "undefined" not in c["kpis"],
               {k: c[k] for k in ("st", "conn", "err", "slot")})
            if anh_dir and w == 1366:
                b.anh(anh_dir / f"mat_ket_noi_{vp}.png")
            pv2 = mo_provider(port, "--interval", "1", "--start", "5", "--stop-after", "2")
            het = time.time() + 60
            while time.time() < het:
                d = g()
                if d["conn"] == "ok" and d["slot"] in ("16:25", "16:30"):
                    break
                time.sleep(0.3)
            d = g()
            ok(N, "chạy lại provider cùng cổng → tự nối lại không reload, nhận mốc mới hơn (16:25/16:30), hết OFFLINE, không LIVE, không từ chối",
               d["conn"] == "ok" and d["err"] == 0 and d["slot"] in ("16:25", "16:30") and "st-OFFLINE" not in d["st"]
               and "st-LIVE" not in d["st"] and f"Nhận 2031-06-02 {d['slot']}" in d["log"] and "Từ chối" not in d["log"],
               {k: d[k] for k in ("st", "conn", "err", "slot")})
            if anh_dir and w == 1366:
                b.anh(anh_dir / f"noi_lai_{vp}.png")
        except Exception as e:  # noqa: BLE001
            ok(N, "kịch bản mất/nối lại provider chạy hết", False, f"{type(e).__name__}: {e}")
        finally:
            for x in (b, pv, pv2):
                if x:
                    x.dong()


def main() -> None:
    import argparse
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", type=Path)
    ap.add_argument("--pham-vi", default="research,operational,all", help="danh sách phạm vi, rỗng cho trang mô phỏng")
    ap.add_argument("--anh", type=Path, default=None)
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from kiem_thu_dynamic import tim_chrome
    kq = []

    def ok(nhom, ten, dat, chi_tiet=""):
        kq.append(dat)
        print(f"  [{'OK ' if dat else 'LỖI'}] {nhom} · {ten}" + ("" if dat else f"  ← {chi_tiet}"), flush=True)
        return dat
    kiem_tuong_tac(tim_chrome(), a.html.resolve(), ok, "tương tác", a.anh, tuple(x for x in a.pham_vi.split(",") if x))
    print(f"\nKẾT QUẢ: {sum(kq)}/{len(kq)} đạt")
    sys.exit(0 if all(kq) else 1)


if __name__ == "__main__":
    main()
