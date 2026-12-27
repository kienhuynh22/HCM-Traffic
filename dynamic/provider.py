"""Provider cục bộ cho Dynamic Dashboard: một lệnh dựng trang demo và phát luồng mô phỏng.

    python dynamic/provider.py --fixtures <ZIP dynamic_dashboard_Loc_v1 hoặc thư mục giải nén>

Mở http://127.0.0.1:8765/?poll=10 · Ctrl+C để dừng.

- Chỉ thư viện chuẩn, chỉ bind 127.0.0.1, chỉ phục vụ danh sách đường dẫn cố định (không phục vụ thư mục).
- Kịch bản `stream` (mặc định) phát lần lượt 37 frame của replay_session, mỗi `--interval` giây; frame nào
  cũng được kiểm hợp đồng v1 trước khi ghi tạm rồi thay nguyên tử runtime/latest.json.
- Không sửa timestamp, không sinh số ngẫu nhiên. Dữ liệu luôn mang source_mode SYNTHETIC từ fixture.
  `sim_clock_rate` trong /api/v1/status chỉ báo cho trình duyệt tốc độ "đồng hồ mô phỏng" (300 s mỗi mốc
  chia cho --interval) để tuổi dữ liệu tăng đúng nhịp khi luồng dừng.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import time
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hop_dong as hd  # noqa: E402

SLOT_SECONDS = 300
CSP = ("default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; "
       "img-src 'self' data: blob:; font-src data:; connect-src 'self'; worker-src blob:; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
KICH_BAN = ("stream", "complete", "partial", "stale", "no_data")


def ghi_nguyen_tu(path: Path, data: bytes) -> None:
    """Ghi tệp tạm cùng thư mục rồi os.replace; thử lại khi Windows đang khóa tệp đích để đọc."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_bytes(data)
    for i in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.02 * (i + 1))
    tmp.unlink(missing_ok=True)
    raise OSError(f"Không thay được {path}")


def json_bytes(o) -> bytes:
    return json.dumps(o, ensure_ascii=False, indent=1).encode("utf-8")


class Kho:
    """Trạng thái phát hành dùng chung giữa luồng phát và luồng HTTP."""

    def __init__(self, runtime: Path, html: Path, session: dict, sim_rate: float, scenario: str, ids: set[str] | None = None):
        self.runtime, self.html, self.session = runtime, html, session
        self.sim_rate, self.scenario = sim_rate, scenario
        self.latest = runtime / "latest.json"
        self.lock = threading.Lock()
        self.idx = -1
        self.published = 0
        self.ids = set(ids or hd.DEMO_IDS)
        self.viewer = threading.Event()  # bật khi trình duyệt đầu tiên gọi /api/v1/latest
        self.body: bytes | None = None  # bản đã ghi xong latest.json; phục vụ từ bộ nhớ để không đụng khóa tệp

    def phat(self, frame: dict, idx: int) -> None:
        hd.kiem_snapshot(frame, self.ids)  # không bao giờ phát frame sai hợp đồng
        b = json_bytes(frame)
        ghi_nguyen_tu(self.latest, b)
        with self.lock:  # chỉ công bố sau khi tệp đã thay xong
            self.body, self.idx, self.published = b, idx, self.published + 1
        m = sum(1 for r in frame["rows"] if r["quality_flags"]["valid_ci"])
        print(f"[{datetime.now():%H:%M:%S}] phát {frame['session_date']} {frame['time_slot']} · {frame['source_status']}"
              f" · CI hợp lệ {m}/12 · {frame['data_version']}", flush=True)

    def doc_latest(self) -> bytes | None:
        with self.lock:
            return self.body

    def status(self) -> dict:
        b = self.doc_latest()
        f = json.loads(b) if b else None
        with self.lock:
            idx = self.idx
        return {
            "schema_version": "1.0",
            "source_mode": f["source_mode"] if f else "SYNTHETIC",
            "source_status": f["source_status"] if f else "NO_DATA",
            "generated_at": f and f["generated_at"],
            "published_at": f and f["published_at"],
            "data_version": f and f["data_version"],
            "sim_clock_rate": self.sim_rate,
            "stream": {"scenario": self.scenario, "slot_index": idx, "slots": len(hd.SLOTS),
                       "note": "SYNTHETIC DEMO · simulated stream từ fixture, không phải dữ liệu thật" if self.scenario != "observed"
                       else f"REPLAY · phát lại phiên quan sát {self.session['session_date']} ({self.session.get('data_scope')}) đã xử lý và QC, không phải LIVE"},
        }


def chay_phat(kho: Kho, frames: list[tuple[int, dict]], interval: float, stop: threading.Event,
              wait_viewer: bool = False) -> None:
    for k, (idx, f) in enumerate(frames):
        if k == 1 and wait_viewer:
            print("Chờ trình duyệt đầu tiên tải /api/v1/latest rồi mới phát tiếp…", flush=True)
            while not kho.viewer.wait(0.25):
                if stop.is_set():
                    return
        if k and stop.wait(interval):
            return
        kho.phat(f, idx)
    print(f"[{datetime.now():%H:%M:%S}] hết luồng · giữ frame cuối (trình duyệt sẽ thấy DELAYED rồi STALE)", flush=True)


def tao_handler(kho: Kho):
    class H(BaseHTTPRequestHandler):
        server_version = "HCMTrafficDemo/1"
        sys_version = ""

        def log_message(self, fmt, *args):  # gọn, không in header
            if os.environ.get("PROVIDER_QUIET"):
                return
            sys.stderr.write(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}\n")

        def gui(self, code: int, body: bytes = b"", ctype: str = "application/json; charset=utf-8", extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def loi(self, code: int, msg: str):
            self.gui(code, json_bytes({"error": msg}), extra={"Cache-Control": "no-store"})

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            try:
                self._get()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            except Exception as e:  # noqa: BLE001 - lỗi nội bộ trả 500, không rớt kết nối
                sys.stderr.write(f"lỗi xử lý {self.path}: {e!r}\n")
                try:
                    self.loi(500, "lỗi nội bộ provider")
                except OSError:
                    pass

        def _get(self):
            u = urlsplit(self.path)
            p = u.path
            if p in ("/", "/index.html"):
                body = kho.html.read_bytes()
                return self.gui(200, body, "text/html; charset=utf-8",
                                {"Cache-Control": "no-cache", "Content-Security-Policy": CSP})
            if p == "/api/v1/latest":
                kho.viewer.set()
                b = kho.doc_latest()
                if b is None:
                    return self.loi(404, "provider chưa phát frame nào")
                etag = '"' + hashlib.sha256(b).hexdigest()[:32] + '"'
                hdr = {"ETag": etag, "Cache-Control": "no-cache"}
                inm = self.headers.get("If-None-Match", "")
                if etag in [t.strip() for t in inm.split(",")]:
                    self.send_response(304)
                    for k, v in hdr.items():
                        self.send_header(k, v)
                    self.end_headers()
                    return
                return self.gui(200, b, extra=hdr)
            if p == "/api/v1/status":
                return self.gui(200, json_bytes(kho.status()), extra={"Cache-Control": "no-store"})
            if p == "/api/v1/session":
                d = (parse_qs(u.query).get("date") or [""])[0]
                if d != kho.session["session_date"]:
                    return self.loi(404, "chưa có phiên cho ngày này")
                with kho.lock:
                    done = kho.idx >= len(hd.SLOTS) - 1
                if not done:
                    return self.loi(404, "phiên đang phát, chưa đủ 37 mốc")
                return self.gui(200, json_bytes(kho.session), extra={"Cache-Control": "no-cache"})
            if p == "/favicon.ico":
                return self.gui(204, b"", "image/x-icon")
            return self.loi(404, "không có")

    return H


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", required=True, type=Path, help="ZIP dynamic_dashboard_Loc_v1 hoặc thư mục giải nén")
    ap.add_argument("--routes", type=Path, default=HERE.parent / "analysis" / "phase1" / "routes.json")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--interval", type=float, default=20, help="giây thật giữa hai mốc (mốc thật cách nhau 300 s)")
    ap.add_argument("--scenario", choices=KICH_BAN, default="stream")
    ap.add_argument("--start", type=int, default=0, help="chỉ số mốc bắt đầu của stream (0 = 16:00)")
    ap.add_argument("--stop-after", type=int, default=None, help="dừng phát sau N frame (để xem DELAYED/STALE)")
    ap.add_argument("--wait-viewer", action="store_true",
                    help="phát 16:00 ngay, chỉ chạy tiếp khi trình duyệt đầu tiên đã tải (tiện quay video, kiểm thử)")
    ap.add_argument("--runtime", type=Path, default=HERE / "runtime")
    ap.add_argument("--no-build", action="store_true", help="dùng lại dynamic/out/dynamic_demo.html đã dựng (chỉ bản demo)")
    ap.add_argument("--research", type=Path, default=None, help="gói Research Full24 (dựng dynamic_tich_hop.html, chỉ nội bộ)")
    ap.add_argument("--sessions", type=Path, default=None, help="gói phiên Operational đã QC (chỉ nội bộ)")
    ap.add_argument("--noi-dung", type=Path, default=None, help="gói nội dung Phase 5 (panel phát hiện đã duyệt, cần --research)")
    ap.add_argument("--replay-date", default=None,
                    help="phát lần lượt 37 frame của phiên quan sát ngày này (Research hoặc Operational) dưới nhãn REPLAY, không phải LIVE")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    if not (1 <= a.interval <= 300):
        raise SystemExit("--interval phải trong 1–300 giây")

    import tao_demo  # cần plotly (môi trường dashboard v2)
    that = bool(a.research or a.sessions)
    if a.replay_date and not that:
        raise SystemExit("--replay-date cần --research và/hoặc --sessions")
    if a.replay_date and a.scenario != "stream":
        raise SystemExit("--replay-date chỉ dùng với --scenario stream")
    out = HERE / "out" / ("dynamic_tich_hop.html" if a.research else "dynamic_quan_sat.html" if a.sessions else "dynamic_demo.html")
    ids = None
    if that:
        b = tao_demo.build(a.fixtures, a.routes, out, sessions=a.sessions, research=a.research, noi_dung=a.noi_dung)
        nguon, replay, latest = b["nguon"], b["replay"], b["latest"]
        print(f"Dựng trang tích hợp: {out.name} · sha256 {b['sha256'][:16]}… · chứa dữ liệu thật, chỉ dùng nội bộ")
        if a.replay_date:
            pool = (b["research"]["sessions"] if b["research"] else []) + b["observed"]
            hit = [p for p in pool if p["session_date"] == a.replay_date]
            if not hit:
                raise SystemExit(f"Không có phiên quan sát ngày {a.replay_date} trong gói đã kiểm")
            replay, ids = hit[0], {r["segment_direction_id"] for r in hit[0]["frames"][0]["rows"]}
            a.scenario = "observed"
    elif a.no_build and out.exists():
        files, nguon = tao_demo.doc_fixtures(a.fixtures)
        rd = lambda n: json.loads(files[n].decode("utf-8"))  # noqa: E731
        replay = hd.kiem_phien(rd("fixtures/replay_session.json"), set(hd.DEMO_IDS))
        latest = {f"latest_{n}": hd.kiem_snapshot(rd(f"fixtures/latest_{n}.json"), set(hd.DEMO_IDS))
                  for n in ("complete", "partial", "stale", "no_data")}
    else:
        b = tao_demo.build(a.fixtures, a.routes, out)
        nguon, replay, latest = b["nguon"], b["replay"], b["latest"]
        print(f"Dựng trang demo: {out.name} · sha256 {b['sha256'][:16]}…")
    print(f"Fixture: {nguon}")

    if a.scenario in ("stream", "observed"):
        frames = list(enumerate(replay["frames"]))[a.start:]
        if a.stop_after:
            frames = frames[:a.stop_after]
        sim_rate = SLOT_SECONDS / a.interval if a.scenario == "stream" else 1.0
    else:
        key = "latest_" + a.scenario
        frames = [(0, latest[key])]
        sim_rate = 1.0
    if not frames:
        raise SystemExit("Không còn frame nào để phát")

    a.runtime.mkdir(parents=True, exist_ok=True)
    (a.runtime / "latest.json").unlink(missing_ok=True)
    kho = Kho(a.runtime, out, replay, sim_rate, a.scenario, ids)
    stop = threading.Event()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), tao_handler(kho))
    srv.daemon_threads = True
    th = threading.Thread(target=chay_phat, args=(kho, frames, a.interval, stop, a.wait_viewer), daemon=True)
    th.start()
    poll = max(5, min(60, round(a.interval / 2)))
    print((f"REPLAY QUAN SÁT {replay['session_date']} ({replay.get('data_scope')}) · không phải LIVE" if a.scenario == "observed" else f"SYNTHETIC DEMO · kịch bản {a.scenario}")
          + f" · {len(frames)} frame · mỗi {a.interval:g} s · sim_clock_rate {sim_rate:g}")
    print(f"Mở: http://127.0.0.1:{a.port}/?poll={poll}   (Ctrl+C để dừng)", flush=True)
    try:
        srv.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        srv.server_close()
        print("Đã dừng provider.")


if __name__ == "__main__":
    main()
