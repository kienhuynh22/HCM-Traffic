"""Dashboard tĩnh dự phòng Full24 (Phase 6B): một tệp HTML tự chứa, mở đúp offline, chỉ research_full24_v1.

Đọc ba gói nội bộ, kiểm SHA256SUMS từng gói và hợp đồng Research (dùng lại dynamic/goi_nghien_cuu.py), rồi nhúng
10.656 khóa (24 ngày × 12 hướng × 37 mốc) cùng các bảng tổng hợp đã duyệt vào khung_dashboard_full24.html.
Không bootstrap, không suy luận, không sinh kết quả mới: mọi kết luận và bảng ML là bảng cố định của gói.

    python dashboard/tao_dashboard_full24.py --full24 <phase5_Loc_dashboard_full24_v1.zip>
        --noi-dung <phase5_Loc_research_content_v1.zip> --goi-6b <phase6b_Loc_dashboard_report_v2.zip>
        --out <dashboard_static_full24.html>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "dynamic"))
import goi_nghien_cuu as gn  # noqa: E402
import hop_dong as hd  # noqa: E402
from tao_demo import doc_goi  # noqa: E402  (đọc ZIP/thư mục + kiểm mọi dòng SHA256SUMS)

KHUNG = HERE / "khung_dashboard_full24.html"
SLOTS = [f"{16 + m // 60}:{m % 60:02d}" for m in range(0, 181, 5)]
A_5A, A_5B, A_6B = "tables/5A/", "tables/5B/", "tables/5B/"


def _so(v: str):
    """Ô CSV → số nếu được, chuỗi rỗng → None, giữ chuỗi khác (True/False giữ nguyên dạng chữ)."""
    if v == "":
        return None
    try:
        return int(v) if v.lstrip("-").isdigit() else float(v)
    except ValueError:
        return v


def _csv(files: dict[str, bytes], name: str, loc=None) -> list[dict]:
    if name not in files:
        raise SystemExit(f"Thiếu bảng {name}")
    rows = [{k: _so(v) for k, v in r.items()} for r in csv.DictReader(io.StringIO(files[name].decode("utf-8-sig")))]
    return [r for r in rows if loc is None or loc(r)]


def _git(*a: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(HERE), *a], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "ngoài git"


def build(full24: Path, noi_dung: Path, goi_6b: Path, routes: Path, out: Path) -> dict:
    from plotly.offline import get_plotlyjs  # chỉ cần khi dựng

    main12 = hd.catalog_main12(routes)
    try:
        rs = gn.doc_goi_nghien_cuu(full24, main12, doc_goi)
    except hd.LoiHopDong as e:
        raise SystemExit(f"Gói Full24 bị từ chối: {e}") from None
    f24, _ = doc_goi(full24)
    nd, nd_moc = doc_goi(noi_dung)
    g6, g6_moc = doc_goi(goi_6b)
    dates = rs["manifest"]["dates"]
    rmeta = json.loads(f24["routes.json"].decode("utf-8"))
    rid = [r["segment_direction_id"] for r in rmeta]

    # Lưới khóa đầy đủ ngày × mốc × hướng; ô không hợp lệ giữ null (không bao giờ thay bằng 0).
    ci, sp, rain, mr, codes = [], [], [], [], [""]
    for p in rs["sessions"]:
        fr = {f["time_slot"]: f for f in p["frames"]}
        if sorted(fr) != sorted(SLOTS):
            raise SystemExit(f"{p['session_date']}: phiên phải đủ 37 mốc 16:00–19:00")
        for s in SLOTS:
            rows = {r["segment_direction_id"]: r for r in fr[s]["rows"]}
            if sorted(rows) != sorted(rid):
                raise SystemExit(f"{p['session_date']} {s}: frame phải có đúng 12 hướng")
            for r_ in rid:
                r = rows[r_]
                q = r["quality_flags"]
                ci.append(r["congestion_index"] if q["valid_ci"] else None)
                sp.append(r["speed_kmh"] if q["valid_speed"] else None)
                rain.append(r["precipitation_mm"] if q["valid_weather"] else None)
                c = r.get("missing_reason") or ""
                if c not in codes:
                    codes.append(c)
                mr.append(codes.index(c))
    if len(ci) != 24 * 37 * 12:
        raise SystemExit(f"Lưới phải có 10.656 khóa, đang có {len(ci)}")

    sid = lambda r: r["level"] == "segment_direction_id"  # noqa: E731
    # Tên hiển thị đồng bộ với báo cáo: "Đường Trương Định" -> "Trương Định" (dữ liệu nguồn giữ nguyên)
    ten = lambda s: s.removeprefix("Đường ")  # noqa: E731
    fx = {
        "kpis": rs["kpis"],
        "integrity": _csv(nd, A_5A + "integrity.csv"),
        "reasons": _csv(nd, A_5A + "reasons.csv"),
        "description": _csv(nd, A_5A + "description.csv"),
        "profile": [{k: r[k] for k in ("time_slot", "CI_daily", "Speed_daily", "CI_count", "Speed_count")}
                    for r in _csv(nd, A_5A + "profile.csv")],
        "window15": _csv(nd, A_5A + "window15.csv"),
        "routes": [{**{k: r[k] for k in ("CI_daily", "Speed_daily", "CI_count", "Speed_count")}, "label": ten(r["label"])}
                   for r in _csv(nd, A_5A + "routes.csv")],
        "week": _csv(nd, A_5A + "week.csv"),
        "comparison": _csv(nd, A_5A + "comparison.csv"),
        "effects": _csv(nd, A_5B + "effects.csv"),
        "retention": _csv(nd, A_5B + "retention.csv"),
        "ranking": _csv(nd, A_5B + "ranking.csv"),
        "daily": _csv(nd, A_5B + "daily.csv"),
        "pair_days": _csv(nd, A_5B + "pair_days.csv"),
        "correlations": _csv(nd, A_5B + "correlations.csv", lambda r: r["group"] == "all"),
        "lags": _csv(nd, A_5B + "lags.csv", lambda r: r["route"] == "all"),
        "lag_adjusted": _csv(nd, A_5B + "lag_adjusted.csv", lambda r: r["route"] == "all"),
        "infra": _csv(nd, A_5B + "infra.csv", lambda r: r["omit"] == "none"),
        "support": _csv(nd, A_5B + "support.csv"),
        "omit_weekend": _csv(nd, A_5B + "omit_weekend.csv"),
        "peak_days": _csv(g6, A_6B + "peak_days.csv", lambda r: r["length"] == 1),
        "composition": _csv(g6, A_6B + "composition.csv", lambda r: r["level"] in ("time_slot", "day_type")),
        "composition_kept": _csv(g6, A_6B + "composition_kept.csv", lambda r: sid(r) and r["sample"] in ("A", "C")),
        "seeds": _csv(g6, A_6B + "seeds.csv"),
        "week_groups": _csv(g6, A_6B + "week_groups.csv", sid),
        "weather_windows": _csv(g6, A_6B + "weather_windows.csv"),
        "rank_loo": _csv(g6, A_6B + "rank_loo.csv", lambda r: r["metric"] == "CI"),
        "ml": rs["ml"],
    }
    sha = {n: hashlib.sha256(p.read_bytes()).hexdigest() for n, p in
           (("full24", full24), ("noi_dung", noi_dung), ("goi_6b", goi_6b)) if p.is_file()}
    dirty = _git("status", "--porcelain", "--", ".")
    data = {
        "meta": {"dataset": rs["manifest"]["version"], "generated_at": rs["manifest"]["generated_at"],
                 "input": rs["manifest"]["input"], "nguon": [rs["moc"], nd_moc, g6_moc], "zip_sha256": sha,
                 "built_from": _git("rev-parse", "--short", "HEAD") + (" + thay đổi chưa commit" if dirty else ""),
                 "built_at": datetime.now().astimezone().isoformat(timespec="seconds")},
        "dates": dates, "weekend": [gn.day_type(d) == "weekend" for d in dates], "slots": SLOTS,
        "routes": [{"id": r["segment_direction_id"], "label": ten(r["label"]), "road": ten(r["road_name"]),
                    "type": r["road_type"], "len": r["segment_length_m"], "lanes": r["lanes_mean"],
                    "junctions": r["junction_count"], "signals": r["signal_count"], "signals_km": r["signals_km"]}
                   for r in rmeta],
        "ci": ci, "sp": sp, "rain": rain, "mr": mr, "codes": codes, "fx": fx,
    }
    html = KHUNG.read_text(encoding="utf-8")
    for tag in ("/*__PLOTLY__*/", "/*__DATA__*/null"):
        if html.count(tag) != 1:
            raise SystemExit(f"Khung phải có đúng một {tag}")
    html = html.replace("/*__PLOTLY__*/", get_plotlyjs()).replace(
        "/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    print(f"Full24: {rs['moc']}\nNội dung 5A/5B: {nd_moc}\nGói 6B: {g6_moc}")
    print(f"Khóa: {len(ci)} · CI hợp lệ {sum(v is not None for v in ci)} · tốc độ {sum(v is not None for v in sp)}"
          f" · thời tiết {sum(v is not None for v in rain)}")
    print(f"Ghi {out} ({out.stat().st_size:,} byte) sha256 {h} · dựng từ {data['meta']['built_from']}")
    return {"html": out, "sha256": h, "data": data}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full24", type=Path, required=True)
    ap.add_argument("--noi-dung", type=Path, required=True)
    ap.add_argument("--goi-6b", type=Path, required=True)
    ap.add_argument("--routes", type=Path, default=HERE.parent / "analysis" / "phase1" / "routes.json")
    ap.add_argument("--out", type=Path, default=HERE / "dashboard_static_full24.html")
    a = ap.parse_args()
    build(a.full24, a.noi_dung, a.goi_6b, a.routes, a.out)


if __name__ == "__main__":
    main()
