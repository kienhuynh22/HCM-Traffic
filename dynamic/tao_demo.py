"""Dựng bản demo Dynamic Dashboard tự chứa (một tệp HTML, không CDN, chạy được khi mất mạng).

    python dynamic/tao_demo.py --fixtures <thư mục giải nén hoặc dynamic_dashboard_Loc_v1.zip>

Nhúng Plotly (gói plotly đã khóa trong dashboard/requirements.txt), phiên replay 37 mốc,
historical_reference và hai danh mục ID (DEMO cho dữ liệu giả, main12 từ analysis/phase1/routes.json).
Fixture chỉ đọc từ ngoài Git; HTML ra nằm trong dynamic/out/ (đã .gitignore).
`--sessions <gói phiên quan sát>` nhúng thêm phiên quan sát thật vào out/dynamic_quan_sat.html: chỉ dùng nội bộ, không commit.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hop_dong as hd  # noqa: E402
import goi_nghien_cuu as gn  # noqa: E402
import phat_hien as ph  # noqa: E402

ZIP_SHA_DA_CAP = "50db57d95fb5f9116e2ba5be3495d9a49a33f2c1751d1f325f1660909a4e55a7"  # theo DYNAMIC_DASHBOARD.md
CAN = ["fixtures/replay_session.json", "fixtures/historical_reference.json", "fixtures/latest_complete.json",
       "fixtures/latest_partial.json", "fixtures/latest_stale.json", "fixtures/latest_no_data.json"]


def doc_goi(src: Path, sha_cap: str | None = None) -> tuple[dict[str, bytes], str]:
    """Đọc gói ZIP hoặc thư mục, kiểm mọi dòng SHA256SUMS. Trả (tệp, mô tả nguồn)."""
    if src.is_file():
        sha = hashlib.sha256(src.read_bytes()).hexdigest()
        with zipfile.ZipFile(src) as z:
            files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
        moc = f"{src.name} sha256 {sha[:12]}…" + ("" if sha_cap is None else " (khớp gói Kiên cấp)" if sha == sha_cap else " (KHÁC gói đã cấp)")
    else:
        files = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*") if p.is_file()}
        moc = f"thư mục {src.name}"
    sums = files.get("SHA256SUMS")
    if sums is None:
        raise SystemExit(f"Thiếu SHA256SUMS trong {src.name}")
    n = 0
    for line in sums.decode("utf-8").splitlines():
        if not line.strip():
            continue
        h, name = line.split("  ", 1)
        if name not in files or hashlib.sha256(files[name]).hexdigest() != h:
            raise SystemExit(f"Sai checksum hoặc thiếu tệp: {name}")
        n += 1
    return files, f"{moc} · SHA256SUMS {n}/{n} khớp"


def doc_fixtures(src: Path) -> tuple[dict[str, bytes], str]:
    files, moc = doc_goi(src, ZIP_SHA_DA_CAP)
    for c in CAN:
        if c not in files:
            raise SystemExit(f"Gói fixture thiếu {c}")
    return files, moc


def doc_phien_quan_sat(src: Path, ids: set[str], ngay_nghien_cuu: list[str] | None = None) -> tuple[list[dict], str]:
    """Loader Operational (gói riêng của Kiên): checksum, hợp đồng phiên, main12, nhãn nguồn, ngày cho phép.
    Guard research_eligible = false giữ nguyên; gói Research phải đi qua goi_nghien_cuu, không qua đây."""
    files, moc = doc_goi(src)
    out = []
    for n in sorted(k for k in files if k.startswith("sessions/") and k.endswith(".json")):
        p = json.loads(files[n].decode("utf-8"))
        hd.kiem_phien(p, ids)
        if p.get("source_mode") == "LIVE" or p.get("source_origin") != "observed":
            raise SystemExit(f"{n}: phiên quan sát phải có source_origin = observed và không phải LIVE")
        if p.get("research_eligible") is not False or p.get("data_scope") != "operational":
            raise SystemExit(f"{n}: gói vận hành phải ghi data_scope = operational, research_eligible = false")
        if any((f.get("data_scope"), f.get("research_eligible")) != ("operational", False) for f in p["frames"]):
            raise SystemExit(f"{n}: nhãn frame khác nhãn phiên vận hành")
        try:
            gn.kiem_ngay_van_hanh(p["session_date"], ngay_nghien_cuu)
        except hd.LoiHopDong as e:
            raise SystemExit(f"{n}: {e}") from None
        if any(q["session_date"] == p["session_date"] for q in out):
            raise SystemExit(f"{n}: trùng ngày vận hành {p['session_date']}")
        run = (p.get("provenance") or {}).get("run_id", "—")
        p["label"] = f"Operational · run {run}"
        out.append(p)
    if not out:
        raise SystemExit(f"{src.name}: không có sessions/*.json")
    return out, moc


def git_head() -> str:
    try:
        return subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "ngoài git"


def build(fixtures: Path, routes: Path, out: Path, poll: int = 60, sessions: Path | None = None,
          research: Path | None = None, noi_dung: Path | None = None) -> dict:
    """Kiểm gói fixture, dựng HTML tự chứa. Trả thông tin dùng lại cho provider."""
    from plotly.offline import get_plotlyjs  # chỉ cần khi dựng

    files, nguon = doc_fixtures(fixtures)
    rd = lambda n: json.loads(files[n].decode("utf-8"))  # noqa: E731
    replay = rd("fixtures/replay_session.json")
    demo = [{"id": r["segment_direction_id"], "road_name": r["road_name"], "direction_label": r["direction_label"]}
            for r in replay["frames"][0]["rows"]]
    if [c["id"] for c in demo] != hd.DEMO_IDS:
        raise SystemExit("Danh mục DEMO phải là DEMO_01…DEMO_12")
    ids = set(hd.DEMO_IDS)
    hd.kiem_phien(replay, ids)
    hist = hd.kiem_lich_su(rd("fixtures/historical_reference.json"), ids)
    latest = {}
    for n in CAN[2:]:
        latest[n.split("/")[-1][:-5]] = hd.kiem_snapshot(rd(n), ids)
    main12 = hd.catalog_main12(routes)
    try:
        rs = gn.doc_goi_nghien_cuu(research, main12, doc_goi) if research else None
    except hd.LoiHopDong as e:
        raise SystemExit(f"Gói Research bị từ chối: {e}") from None
    ins, ins_moc = None, None
    if noi_dung:
        if not rs:
            raise SystemExit("--noi-dung cần --research (panel phát hiện chỉ đi cùng Research Full24)")
        if not noi_dung.is_file() or hashlib.sha256(noi_dung.read_bytes()).hexdigest() != ph.NOI_DUNG_SHA256:
            raise SystemExit(f"Gói nội dung {noi_dung.name} khác SHA-256 đã ghim trong PHASE_5.md (chờ Kiên)")
        nd_files, ins_moc = doc_goi(noi_dung, ph.NOI_DUNG_SHA256)
        try:
            ins = ph.doc_phat_hien(nd_files, rs["kpis"])
        except (hd.LoiHopDong, KeyError, ValueError) as e:
            raise SystemExit(f"Panel phát hiện bị từ chối: {e}") from None
    obs, obs_moc = doc_phien_quan_sat(sessions, {c["id"] for c in main12}, rs and rs["manifest"]["dates"]) if sessions else ([], None)

    cfg = {
        "catalogs": {"DEMO": demo, "main12": main12},
        "sessions": (rs["sessions"] if rs else []) + obs + [dict(replay, label="fixture replay_session (SYNTHETIC)")],
        "research": None if not rs else {k: rs[k] for k in ("ref", "loo", "kpis", "ml", "routes", "manifest", "counts")}
        | {"source": rs["moc"], "operational_allow": list(gn.NGAY_VAN_HANH)}
        # Chỉ thêm khóa khi có gói nội dung: giữ khối research trùng hash FROZEN của operational_sync (Kiên)
        | ({"insights": ins} if ins else {}),
        "historical": hist,
        "poll_seconds": max(30, min(60, poll)),
        "build": {"built_from": f"dynamic/tao_demo.py @ {git_head()} · {datetime.now().astimezone().strftime('%d/%m/%Y %H:%M')}",
                  "fixtures": nguon,
                  **({"observed": f"Operational {', '.join(p['session_date'] for p in obs)} từ {obs_moc}"} if obs else {}),
                  **({"research": f"Research {len(rs['sessions'])} ngày từ {rs['moc']}"} if rs else {}),
                  **({"insights": f"Phát hiện đã duyệt từ {ins_moc}"} if ins else {})},
    }
    js = json.dumps(cfg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (HERE / "khung_dynamic.html").read_text(encoding="utf-8")
    html = html.replace("<script>/*__PLOTLY__*/</script>", f"<script>{get_plotlyjs()}</script>", 1)
    html = html.replace("/*__CFG__*/", js, 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(html.encode("utf-8"))
    return {"out": out, "nguon": nguon, "replay": replay, "historical": hist, "latest": latest, "observed": obs, "observed_src": obs_moc,
            "research": rs, "insights": ins,
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", required=True, type=Path, help="thư mục đã giải nén hoặc ZIP dynamic_dashboard_Loc_v1")
    ap.add_argument("--routes", type=Path, default=HERE.parent / "analysis" / "phase1" / "routes.json",
                    help="registry công khai để dựng danh mục main12")
    ap.add_argument("--out", type=Path, default=None,
                    help="mặc định out/dynamic_demo.html; có --research → out/dynamic_tich_hop.html; chỉ --sessions → out/dynamic_quan_sat.html")
    ap.add_argument("--research", type=Path, default=None,
                    help="gói Research Full24 riêng (phase5_Loc_dashboard_full24_v1). HTML ra chứa dữ liệu thật: chỉ dùng nội bộ")
    ap.add_argument("--sessions", type=Path, default=None,
                    help="gói phiên quan sát riêng (ZIP/thư mục có sessions/*.json). HTML ra chứa dữ liệu thật: chỉ dùng nội bộ")
    ap.add_argument("--noi-dung", type=Path, default=None,
                    help="gói nội dung phase5_Loc_research_content_v1.zip (SHA-256 ghim): thêm panel phát hiện EDA đã duyệt, cần --research")
    ap.add_argument("--poll", type=int, default=60, help="chu kỳ poll mặc định (giây, 30–60 theo kiến trúc)")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    out = a.out or HERE / "out" / ("dynamic_tich_hop.html" if a.research else "dynamic_quan_sat.html" if a.sessions else "dynamic_demo.html")
    b = build(a.fixtures, a.routes, out, a.poll, a.sessions, a.research, a.noi_dung)
    print(f"Fixture: {b['nguon']}")
    if b["research"]:
        c = b["research"]["counts"]
        print(f"Research {len(b['research']['sessions'])} ngày · {c['keys']} khóa · CI {c['ci']} · tốc độ {c['speed']} · thời tiết {c['weather']}"
              f" · tham chiếu 888 hàng + {len(b['research']['loo'])} LOO · {b['research']['moc']}")
    if b["insights"]:
        print(f"Phát hiện đã duyệt: {sum(len(g['dong']) for g in b['insights']['nhom'])} dòng trong {len(b['insights']['nhom'])} nhóm")
    for p in b["observed"]:
        m = [sum(r["quality_flags"]["valid_ci"] for r in f["rows"]) for f in p["frames"]]
        print(f"Phiên quan sát {p['session_date']}: 37 mốc hợp lệ · CI hợp lệ {sum(m)}/444 · run {p['provenance'].get('run_id')} · {b['observed_src']}")
    print(f"Phiên replay {b['replay']['session_date']}: 37 mốc hợp lệ · historical {len(b['historical']['rows'])} dòng · danh mục DEMO 12 + main12 12")
    print(f"OK -> {b['out']} ({b['out'].stat().st_size / 1e6:.2f} MB, sha256 {b['sha256']})")


if __name__ == "__main__":
    main()
