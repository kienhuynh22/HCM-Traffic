"""Kiểm thử dashboard tĩnh Full24 bằng Chrome/Edge headless thật (DevTools Protocol, thư viện chuẩn).

Mở tệp qua file:// ở 1366×768 và 1920×1080, mạng bị chặn. Ghi mọi request, lỗi JS và console error; bấm từng tab bằng
chuột thật, chụp ảnh toàn trang; đổi bộ lọc ngày/hướng bằng bàn phím thật và nút bằng chuột thật; chứng minh KPI và
đồ thị mô tả đổi còn các khung cố định (kết luận, ML) giữ nguyên; đọc kết quả đối chiếu KPI chạy trong trang.

    python dashboard/kiem_thu_full24.py <dashboard_static_full24.html> [--anh <thư mục ảnh>] [--log <tệp json>]
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "dynamic"))
import kiem_thu_tuong_tac as ktt  # noqa: E402
from kiem_thu_dynamic import tim_chrome  # noqa: E402

TABS = ("overview", "time", "week", "assoc", "src")
CHO_PHEP = ("file:", "data:", "blob:", "about:", "chrome-error:")


class TrinhDuyetGhi(ktt.TrinhDuyet):
    """Như TrinhDuyet nhưng giữ lại sự kiện DevTools (request, lỗi JS, console) thay vì bỏ qua."""

    def goi(self, method: str, **params) -> dict:
        if not hasattr(self, "ev"):
            self.ev = []
        self.id += 1
        self.ws.gui(json.dumps({"id": self.id, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.nhan())
            if "method" in m:
                self.ev.append(m)
                continue
            if m.get("id") == self.id:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    def anh_trang(self, path: Path) -> None:
        w, h = self.js("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
        r = self.goi("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                     clip={"x": 0, "y": 0, "width": w, "height": h, "scale": 1})
        path.write_bytes(base64.b64decode(r["data"]))

    def chon(self, id_: str, phim: str, lap: int = 1) -> None:
        """Focus select như khi Tab tới, rồi đổi giá trị bằng phím thật."""
        self.focus(id_)
        self.phim(phim, lap)
        time.sleep(0.3)


def kiem(chrome: str, html: Path, anh: Path | None) -> dict:
    ok, fail = [], []

    def chk(ten: str, dk: bool, chi_tiet="") -> None:
        (ok if dk else fail).append(ten if dk else f"{ten} · {chi_tiet}")
        print(("  ĐẠT  " if dk else "  LỖI  ") + ten + ("" if dk else f" · {chi_tiet}"))

    src = html.read_text(encoding="utf-8")
    chk("Không có <script src>, <link> hay @import ngoài", not re.search(r"<script[^>]+src=|<link[^>]+href=|@import", src))
    chk("Chỉ một bộ dữ liệu research_full24_v1", src.count('"dataset":"research_full24_v1"') == 1
        and "operational" not in src.split("const D = ", 1)[1][:2000], "")
    sizes = {}
    for w, h in ktt.VIEWPORTS:
        vp = f"{w}x{h}"
        print(f"— Viewport {vp}")
        b = TrinhDuyetGhi(chrome, w, h)
        try:
            for d in ("Runtime.enable", "Log.enable", "Network.enable", "Page.enable"):
                b.goi(d)
            t0 = time.time()
            b.mo(html.as_uri(), "window.__ready === true", 90)
            chk(f"[{vp}] mở offline trong {time.time() - t0:.1f} s", True)
            k = b.js("window.__kiem")
            chk(f"[{vp}] đối chiếu KPI trong trang {k['pass']}/{k['total']}", k["pass"] == k["total"] and k["total"] >= 60, k["fail"])
            # Bấm từng tab bằng chuột thật, kiểm mọi khung đồ thị đã vẽ, chụp ảnh toàn trang.
            for t in TABS:
                b.bam(css=f"#tabs button[data-t='{t}']")
                time.sleep(1.2)
                st = b.js("(() => { const p = document.querySelector('.panel.on'); const c = [...p.querySelectorAll('.chart')];"
                          " return {id: p.id, charts: c.length, drawn: c.filter(x => x.classList.contains('js-plotly-plot') && x.data && x.data.length).length,"
                          " tables: [...p.querySelectorAll('table')].filter(x => x.rows.length > 1).length,"
                          " emptyTables: [...p.querySelectorAll('table')].filter(x => x.rows.length <= 1).length}; })()")
                chk(f"[{vp}] tab {t}: {st['drawn']}/{st['charts']} đồ thị, {st['tables']} bảng có dữ liệu",
                    st["id"] == f"p-{t}" and st["drawn"] == st["charts"] and st["emptyTables"] == 0, st)
                if anh:
                    b.anh_trang(anh / f"full24_{vp}_{t}.png")
            # Bộ lọc: KPI đổi, khung cố định không đổi.
            b.bam(css="#tabs button[data-t='overview']")
            time.sleep(0.8)
            h0, k0 = b.js("window.__fixed()"), b.js("document.getElementById('kpis').innerText")
            ml0 = b.js("document.getElementById('t-ml').innerText")
            chk(f"[{vp}] KPI mặc định 10.656 khóa, CI 0,35647, tốc độ 18,165 km/h",
                "10.656" in k0 and "0,35647" in k0 and "18,165 km/h" in k0 and "10.221" in k0, k0)
            b.chon("f-day", "ArrowDown", 3)  # Tất cả → Ngày thường → Cuối tuần → 19/11
            s = b.js("({day: S.day, keys: document.getElementById('k-keys').innerText, ci: document.getElementById('k-ci').innerText,"
                     " cols: document.getElementById('c-miss').data[0].x.length})")
            chk(f"[{vp}] bàn phím chọn ngày 19/11: 444 khóa, CI 0,39115, heatmap 1 cột",
                s["day"] == "0" and "444" in s["keys"] and "0,39115" in s["ci"] and s["cols"] == 1, s)
            chk(f"[{vp}] khung cố định không đổi sau lọc ngày", b.js("window.__fixed()") == h0)
            b.chon("f-route", "ArrowDown", 1)  # Tất cả → hướng đầu tiên (Trương Định d430)
            b.chon("f-day", "Home")
            s = b.js("({day: S.day, route: S.route, keys: document.getElementById('k-keys').innerText, ci: document.getElementById('k-ci').innerText,"
                     " rows: document.getElementById('c-miss').data[0].y.length})")
            chk(f"[{vp}] bàn phím chọn hướng d430 + Home về 24 ngày: 888 khóa, CI 0,49725, heatmap 1 hàng",
                s["day"] == "all" and s["route"] == "0" and "888" in s["keys"] and "0,49725" in s["ci"] and s["rows"] == 1, s)
            chk(f"[{vp}] khung cố định không đổi sau lọc hướng", b.js("window.__fixed()") == h0)
            # Ngày 26/11: mốc 16:00 bị lỡ → khoảng trống (null), không phải 0.
            b.chon("f-route", "Home")
            b.chon("f-day", "ArrowDown", 9)  # all → wd → we → 7 ngày → 26/11 (chỉ số 6)
            b.bam(css="#tabs button[data-t='time']")
            time.sleep(1)
            s = b.js("({day: S.day, d: D.dates[Number(S.day)], y0: document.getElementById('c-prof-ci').data[1].y[0],"
                     " y1: document.getElementById('c-prof-ci').data[1].y[1], ref0: document.getElementById('c-prof-ci').data[0].y[0]})")
            chk(f"[{vp}] 26/11 16:00 hiện khoảng trống (null ≠ 0), 16:05 có giá trị",
                s["d"] == "2026-11-26" and s["y0"] is None and isinstance(s["y1"], float) and s["y1"] > 0, s)
            chk(f"[{vp}] khung cố định không đổi trên tab theo giờ", b.js("window.__fixed()") == h0)
            # Hướng-ngày không có CI hợp lệ nào (nếu có) → KPI N/A, không phải 0.
            na = b.js("(() => { for (let d = 0; d < 24; d++) for (let r = 0; r < 12; r++) { let n = 0; for (let s = 0; s < 37; s++) if (D.ci[at(d, s, r)] !== null) n++; if (!n) return [d, r]; } return null; })()")
            if na:
                b.js(f"(() => {{ const e = document.getElementById('f-day'); e.value = '{na[0]}'; e.dispatchEvent(new Event('change')); "
                     f"const f = document.getElementById('f-route'); f.value = '{na[1]}'; f.dispatchEvent(new Event('change')); }})()")
                chk(f"[{vp}] hướng-ngày không có CI → KPI N/A", "N/A" in b.js("document.getElementById('k-ci').innerText"))
            # Chuột: đổi chỉ tiêu, rồi Đặt lại.
            b.bam(css="#f-metric button[data-v='sp']")
            s = b.js("({m: S.metric, t: document.getElementById('t-heat').innerText})")
            chk(f"[{vp}] chuột chọn chỉ tiêu tốc độ đổi heatmap", s["m"] == "sp" and s["t"].startswith("Tốc độ"), s)
            b.bam(id_="f-reset")
            b.bam(css="#tabs button[data-t='overview']")
            time.sleep(0.8)
            chk(f"[{vp}] chuột bấm Đặt lại trả KPI về mặc định",
                b.js("document.getElementById('kpis').innerText") == k0 and b.js("[S.day, S.route, S.metric].join()") == "all,all,ci")
            chk(f"[{vp}] bảng ML cố định không đổi sau mọi thao tác", b.js("document.getElementById('t-ml').innerText") == ml0)
            chk(f"[{vp}] khung cố định không đổi sau mọi thao tác", b.js("window.__fixed()") == h0)
            if anh:
                b.anh(anh / f"full24_{vp}_viewport.png")
            # Lỗi và mạng
            time.sleep(0.5)
            b.js("1")
            req = [e["params"]["request"]["url"] for e in b.ev if e["method"] == "Network.requestWillBeSent"]
            ngoai = [u for u in req if not u.startswith(CHO_PHEP)]
            exc = [e["params"]["exceptionDetails"].get("text") for e in b.ev if e["method"] == "Runtime.exceptionThrown"]
            con = [e["params"]["args"][0].get("value") for e in b.ev if e["method"] == "Runtime.consoleAPICalled" and e["params"]["type"] in ("error", "assert")]
            log = [e["params"]["entry"]["text"] for e in b.ev if e["method"] == "Log.entryAdded" and e["params"]["entry"]["level"] == "error"]
            pe = b.js("window.__errs")
            chk(f"[{vp}] không request ra ngoài ({len(req)} request, đều file/data)", not ngoai, ngoai[:5])
            chk(f"[{vp}] không lỗi JS hay console error", not (exc or con or log or pe), [exc, con, log, pe])
            sizes[vp] = b.js("[document.documentElement.scrollWidth, window.innerWidth]")
            chk(f"[{vp}] không tràn ngang", sizes[vp][0] <= sizes[vp][1], sizes[vp])
        finally:
            b.dong()
    return {"dat": len(ok), "tong": len(ok) + len(fail), "loi": fail}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("html", type=Path)
    ap.add_argument("--anh", type=Path)
    ap.add_argument("--log", type=Path)
    a = ap.parse_args()
    chrome = tim_chrome()
    if not chrome:
        raise SystemExit("Không tìm thấy Chrome/Edge")
    if a.anh:
        a.anh.mkdir(parents=True, exist_ok=True)
    r = kiem(chrome, a.html.resolve(), a.anh)
    print(f"KẾT QUẢ: {r['dat']}/{r['tong']} đạt")
    if a.log:
        a.log.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(0 if not r["loi"] else 1)


if __name__ == "__main__":
    main()
