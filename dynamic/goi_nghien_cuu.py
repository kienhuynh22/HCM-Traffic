"""Loader Research (Full24) và guard ngày Operational cho Dynamic Dashboard (thư viện chuẩn).

Gói Research (`phase5_Loc_dashboard_full24_v1`) là dữ liệu quan sát riêng của nhóm: chỉ đọc từ ngoài Git, không commit.
Loader này độc lập với loader Operational (`tao_demo.doc_phien_quan_sat`): mỗi bên có guard riêng và không lách cờ của nhau.
Mọi số trong tham chiếu, KPI nghiên cứu và ML được giữ nguyên như gói; chỉ nén cột để nhúng, không làm tròn.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from datetime import date
from pathlib import Path

import hop_dong as hd

DATASET = "research_full24_v1"
NGAY_DAU, NGAY_CUOI, NGAY_THIEU = "2026-11-19", "2026-12-13", "2026-11-23"
# Ngày vận hành được phép (PHASE_5.md): 14–15/12 đã QC; 20–24/12 chỉ khi thu thành công và đạt QC.
NGAY_VAN_HANH = ("2026-12-14", "2026-12-15", "2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24")
COT = ("n_ci", "mean_ci", "n_speed", "mean_speed", "n_precipitation", "mean_precipitation")
COT_DAY = COT + ("median_ci", "q25_ci", "q75_ci")
# Bảng ML đã duyệt (Phase 4A/4B): n nhãn theo tập, kịch bản độ trễ và bốn phương pháp được chấm.
ML_STAGE_N = {"OOF": 3148, "Validation": 2349, "Test": 1570}
ML_SCENARIOS = ("t_minus_5", "t_minus_10")
ML_MODELS = ("B1_fallback", "B2_hist_mean", "B3_hybrid", "RF_selected")


def day_type(d: str) -> str:
    return "weekend" if date.fromisoformat(d).weekday() >= 5 else "weekday"


def lich_nghien_cuu() -> list[str]:
    a, b = date.fromisoformat(NGAY_DAU), date.fromisoformat(NGAY_CUOI)
    return [date.fromordinal(o).isoformat() for o in range(a.toordinal(), b.toordinal() + 1)
            if date.fromordinal(o).isoformat() != NGAY_THIEU]


def _doc(files: dict[str, bytes], n: str):
    if n not in files:
        raise hd.LoiHopDong(f"gói Research thiếu {n}")
    return json.loads(files[n].decode("utf-8"))


def kiem_tham_chieu(h: dict, ids: set[str], dates: list[str], excluded: str | None, ten: str) -> dict:
    """historical_reference.json hoặc loo/<ngày>.json: 888 hàng, n = n_ci, null khi n = 0, support khớp n/days."""
    hd.kiem_lich_su(h, ids)
    if h.get("dataset") != DATASET or h.get("data_scope") != "research" or h.get("source_origin") != "observed":
        raise hd.LoiHopDong(f"{ten}: nhãn dataset/data_scope/source_origin sai")
    if h.get("excluded_date") != excluded:
        raise hd.LoiHopDong(f"{ten}: excluded_date phải là {excluded!r}, đang là {h.get('excluded_date')!r}")
    if sorted(h.get("dates", [])) != sorted(dates):
        raise hd.LoiHopDong(f"{ten}: danh sách ngày không khớp")
    rows = h["rows"]
    if len(rows) != 888:
        raise hd.LoiHopDong(f"{ten}: cần 888 hàng (444 hướng-giờ × 2 loại ngày), đang có {len(rows)}")
    if {(r["segment_direction_id"], r["time_slot"], r["day_type"]) for r in rows} != \
            {(i, s, t) for i in ids for s in hd.SLOTS for t in ("weekday", "weekend")}:
        raise hd.LoiHopDong(f"{ten}: thiếu tổ hợp hướng × mốc × loại ngày")
    so_ngay = Counter(day_type(d) for d in dates)
    for r in rows:
        k = f"{ten} {r['segment_direction_id']} {r['time_slot']} {r['day_type']}"
        if r["days"] != so_ngay[r["day_type"]]:
            raise hd.LoiHopDong(f"{k}: days {r['days']} ≠ {so_ngay[r['day_type']]}")
        if r["n"] != r["n_ci"]:
            raise hd.LoiHopDong(f"{k}: n phải bằng n_ci")
        for m in ("ci", "speed", "precipitation"):
            n = r[f"n_{m}"]
            if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= r["days"]:
                raise hd.LoiHopDong(f"{k}: n_{m} sai")
            vals = [r.get(f"{p}_{m}") for p in ("mean", "median", "q25", "q75")]
            if n == 0 and any(v is not None for v in vals):
                raise hd.LoiHopDong(f"{k}: n_{m} = 0 thì thống kê phải null")
            if n > 0 and any(v is None for v in vals):
                raise hd.LoiHopDong(f"{k}: n_{m} > 0 nhưng thiếu thống kê")
            for v in vals:
                hd._so(v, f"{k} {m}", 0, 1 if m == "ci" else None)
            sp = "EMPTY" if n == 0 else "FULL" if n == r["days"] else "PARTIAL"
            if r["support"][m] != sp:
                raise hd.LoiHopDong(f"{k}: support.{m} {r['support'][m]} ≠ {sp}")
    return h


def nen(h: dict, chi_loai: str | None = None, cot=COT) -> dict:
    """Nén cột để nhúng: {days: {loại: n}, rows: {"id|mốc|loại": [giá trị theo cot]}}. Không làm tròn."""
    out = {"excluded_date": h["excluded_date"], "dates": len(h["dates"]), "cols": list(cot), "days": {}, "rows": {}}
    for r in h["rows"]:
        if chi_loai and r["day_type"] != chi_loai:
            continue
        out["days"][r["day_type"]] = r["days"]
        out["rows"][f"{r['segment_direction_id']}|{r['time_slot']}|{r['day_type']}"] = [r[c] for c in cot]
    return out


def doc_goi_nghien_cuu(src: Path, main12: list[dict], doc_goi) -> dict:
    """Kiểm toàn bộ gói Research và trả dữ liệu đã kiểm. doc_goi: hàm đọc ZIP/thư mục + kiểm SHA256SUMS."""
    files, moc = doc_goi(src)
    ids = {c["id"] for c in main12}
    man = _doc(files, "manifest.json")
    if man.get("version") != DATASET:
        raise hd.LoiHopDong(f"manifest.version phải là {DATASET}")
    dates = man.get("dates")
    if dates != lich_nghien_cuu():
        raise hd.LoiHopDong("manifest phải liệt kê đúng 24 ngày 19/11–13/12/2026, thiếu 23/11")
    for n, h in man["digests"].items():
        if n not in files or hashlib.sha256(files[n]).hexdigest() != h:
            raise hd.LoiHopDong(f"manifest digest không khớp: {n}")
    can = {"historical_reference.json", *(f"sessions/{d}.json" for d in dates), *(f"loo/{d}.json" for d in dates)}
    if not can <= set(man["digests"]):
        raise hd.LoiHopDong("manifest thiếu digest của phiên, LOO hoặc tham chiếu")
    thua = {n for n in files if n.startswith(("sessions/", "loo/"))} - can
    if thua:
        raise hd.LoiHopDong(f"gói Research có tệp ngoài manifest: {sorted(thua)[:3]}")

    routes = _doc(files, "routes.json")
    if sorted(r["segment_direction_id"] for r in routes) != sorted(ids) or len({r["label"] for r in routes}) != 12:
        raise hd.LoiHopDong("routes.json phải có đúng 12 ID main12 và 12 nhãn khác nhau")

    sessions, cnt = [], Counter()
    for d in dates:
        p = _doc(files, f"sessions/{d}.json")
        hd.kiem_phien(p, ids)
        pv = p.get("provenance") or {}
        if p.get("session_date") != d or p.get("data_scope") != "research" or p.get("research_eligible") is not True \
                or p.get("source_origin") != "observed" or p.get("source_mode") != "REPLAY":
            raise hd.LoiHopDong(f"sessions/{d}.json: nhãn phiên Research sai (cần REPLAY, observed, research, research_eligible true)")
        if pv.get("dataset") != DATASET or pv.get("source_mode") != "observed" or not pv.get("sha256") or not pv.get("registry_sha256"):
            raise hd.LoiHopDong(f"sessions/{d}.json: provenance thiếu dataset/sha256/registry_sha256")
        for f in p["frames"]:
            if (f.get("data_scope"), f.get("research_eligible"), f.get("source_origin")) != ("research", True, "observed"):
                raise hd.LoiHopDong(f"sessions/{d}.json {f['time_slot']}: nhãn frame khác nhãn phiên")
            for r in f["rows"]:
                cnt["keys"] += 1
                cnt["ci"] += r["quality_flags"]["valid_ci"]
                cnt["speed"] += r["quality_flags"]["valid_speed"]
                cnt["weather"] += r["quality_flags"]["valid_weather"]
        p["label"] = f"Research · {DATASET}"
        sessions.append(p)

    ref = kiem_tham_chieu(_doc(files, "historical_reference.json"), ids, dates, None, "historical_reference")
    loo = {}
    for d in dates:
        h = kiem_tham_chieu(_doc(files, f"loo/{d}.json"), ids, [x for x in dates if x != d], d, f"loo/{d}")
        loo[d] = nen(h, day_type(d))
    kpis, ml = _doc(files, "research_kpis.json"), _doc(files, "ml_results.json")
    if kpis.get("fixed") is not True or ml.get("fixed") is not True:
        raise hd.LoiHopDong("research_kpis.json và ml_results.json phải là bảng cố định (fixed = true)")
    kiem_ml(ml)
    desc = {r["metric"]: r["n"] for r in kpis["description"]}
    if (kpis.get("days"), kpis.get("keys"), desc.get("CI"), desc.get("Speed"), desc.get("Rain")) != \
            (24, cnt["keys"], cnt["ci"], cnt["speed"], cnt["weather"]):
        raise hd.LoiHopDong(f"research_kpis không khớp số đếm tính lại từ phiên: {dict(cnt)}")
    return {"sessions": sessions, "ref": nen(ref, cot=COT_DAY), "loo": loo, "kpis": kpis, "ml": ml,
            "routes": [{"id": r["segment_direction_id"], "label": r["label"], "road_name": r["road_name"]} for r in routes],
            "manifest": {"version": man["version"], "generated_at": man.get("generated_at"), "input": man.get("input"),
                         "dates": dates},
            "counts": dict(cnt), "moc": moc}


def kiem_ml(ml: dict) -> None:
    """Hợp đồng bảng ML cố định (Phase 4A/4B), kiểm sau checksum: đơn vị CI, đủ 24 khóa stage × scenario × model không trùng,
    n đúng theo tập, số đo hữu hạn. Chỉ kiểm, không sửa hay làm tròn số nào."""
    if ml.get("fixed") is not True or ml.get("unit") != "CI":
        raise hd.LoiHopDong("ml_results.json: cần fixed = true và unit = CI")
    rows = ml.get("rows")
    if not isinstance(rows, list) or len(rows) != len(ML_STAGE_N) * len(ML_SCENARIOS) * len(ML_MODELS):
        raise hd.LoiHopDong("ml_results.json: cần đúng 24 dòng stage × scenario × model")
    seen = set()
    for r in rows:
        k = (r.get("stage"), r.get("scenario"), r.get("model"))
        if k[0] not in ML_STAGE_N or k[1] not in ML_SCENARIOS or k[2] not in ML_MODELS or k in seen:
            raise hd.LoiHopDong(f"ml_results.json: khóa {k} không hợp lệ hoặc trùng")
        seen.add(k)
        if type(r.get("n")) is not int or r["n"] != ML_STAGE_N[k[0]]:
            raise hd.LoiHopDong(f"ml_results.json {k}: n = {r.get('n')!r}, cần {ML_STAGE_N[k[0]]}")
        so = [r.get("mae"), r.get("rmse"), r.get("coverage")]
        if not all(type(x) in (int, float) and math.isfinite(x) and x >= 0 for x in so) or so[2] > 1 or so[1] < so[0]:
            raise hd.LoiHopDong(f"ml_results.json {k}: MAE/RMSE/coverage không hợp lệ")
        p = r.get("rf_improvement_pct")
        if (p is None) != (k[2] == "RF_selected") or (p is not None and (type(p) not in (int, float) or not math.isfinite(p))):
            raise hd.LoiHopDong(f"ml_results.json {k}: rf_improvement_pct không hợp lệ")


def kiem_ngay_van_hanh(d: str, ngay_nghien_cuu: list[str] | None = None) -> None:
    if d not in NGAY_VAN_HANH:
        raise hd.LoiHopDong(f"ngày vận hành {d} ngoài danh sách cho phép (14–15, 20–24/12/2026)")
    if ngay_nghien_cuu and d in ngay_nghien_cuu:
        raise hd.LoiHopDong(f"ngày vận hành {d} trùng lịch Research")
