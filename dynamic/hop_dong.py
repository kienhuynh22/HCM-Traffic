"""Kiểm tra snapshot Dynamic Dashboard theo DYNAMIC_DASHBOARD_DATA_CONTRACT_v1 (thư viện chuẩn).

Dùng chung cho provider (trước khi phát) và cho bước dựng HTML (trước khi nhúng replay).
Trình duyệt có bộ kiểm tương đương trong khung_dynamic.html; hai bên phải cùng từ chối một ca.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

TZ = "Asia/Ho_Chi_Minh"
SLOTS = [f"{16 + m // 60:02d}:{m % 60:02d}" for m in range(0, 181, 5)]  # 16:00 … 19:00, 37 mốc
SOURCE_MODES = {"SYNTHETIC", "REPLAY", "SNAPSHOT", "LIVE"}
SOURCE_STATUS = {"COMPLETE", "PARTIAL", "NO_DATA", "ERROR"}
FRESH_STATES = {"FRESH", "DELAYED", "STALE", "UNKNOWN"}
MISSING_CODES = {"MISSING_CAPTURE", "PARTIAL_CAPTURE", "INVALID_QC", "WEATHER_UNAVAILABLE", "NO_SOURCE", "UNKNOWN"}
ISO = re.compile(r"^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):(\d{2})(\.\d{1,6})?\+07:00$")
DEMO_IDS = [f"DEMO_{i:02d}" for i in range(1, 13)]
LOAI_KHOI_MAIN12 = "P_0f0190d731b07ef2__B_TO_A"  # tuyến thứ 13, loại khỏi phạm vi main12


class LoiHopDong(ValueError):
    pass


def catalog_main12(routes_json: Path) -> list[dict]:
    """12 hướng main12 từ registry công khai analysis/phase1/routes.json (bỏ tuyến bị loại)."""
    reg = json.loads(Path(routes_json).read_text(encoding="utf-8"))
    out = []
    for rid in sorted(reg):
        if rid == LOAI_KHOI_MAIN12:
            continue
        m = re.fullmatch(r"P_[0-9a-f]{16}__(A_TO_B|B_TO_A)", rid)
        if not m:
            raise LoiHopDong(f"ID registry lạ: {rid!r}")
        out.append({"id": rid, "road_name": reg[rid]["road_name"],
                    "direction_label": "A → B" if m.group(1) == "A_TO_B" else "B → A"})
    if len(out) != 12 or len({x["id"] for x in out}) != 12:
        raise LoiHopDong(f"registry main12 phải có đúng 12 ID duy nhất, đang có {len(out)}")
    return out


def _iso(v, ten, nullable=False):
    if v is None:
        if nullable:
            return None
        raise LoiHopDong(f"{ten} không được null")
    if not isinstance(v, str) or not ISO.match(v):
        raise LoiHopDong(f"{ten} phải là ISO 8601 có +07:00: {v!r}")
    try:
        return datetime.fromisoformat(v)
    except ValueError as e:
        raise LoiHopDong(f"{ten} không phải thời điểm hợp lệ: {v!r}") from e


def _so(v, ten, lo=None, hi=None):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")):
        raise LoiHopDong(f"{ten} phải là số hữu hạn hoặc null: {v!r}")
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        raise LoiHopDong(f"{ten} = {v} ngoài miền [{lo}, {hi}]")
    return v


def kiem_snapshot(s: dict, ids_hop_le: set[str] | None = None) -> dict:
    """Trả lại chính snapshot nếu hợp lệ, ngược lại ném LoiHopDong (từ chối cả frame)."""
    if not isinstance(s, dict):
        raise LoiHopDong("snapshot phải là object JSON")
    sv = s.get("schema_version")
    if not isinstance(sv, str) or not re.fullmatch(r"1\.\d+", sv):
        raise LoiHopDong(f"schema_version không hỗ trợ: {sv!r}")
    if not isinstance(s.get("data_version"), str) or not s["data_version"].strip():
        raise LoiHopDong("data_version phải là chuỗi không rỗng")
    if s.get("source_mode") not in SOURCE_MODES:
        raise LoiHopDong(f"source_mode lạ: {s.get('source_mode')!r}")
    if s.get("timezone") != TZ:
        raise LoiHopDong(f"timezone phải là {TZ}: {s.get('timezone')!r}")
    sd = s.get("session_date")
    try:
        if not isinstance(sd, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", sd):
            raise ValueError
        date.fromisoformat(sd)
    except ValueError:
        raise LoiHopDong(f"session_date sai: {sd!r}") from None
    if s.get("time_slot") not in SLOTS:
        raise LoiHopDong(f"time_slot ngoài 16:00–19:00 bước 5 phút: {s.get('time_slot')!r}")
    if s.get("scheduled_at") != f"{sd}T{s['time_slot']}:00+07:00":
        raise LoiHopDong(f"scheduled_at không khớp ngày và mốc: {s.get('scheduled_at')!r}")
    obs = _iso(s.get("observed_at"), "observed_at", nullable=True)
    gen = _iso(s.get("generated_at"), "generated_at")
    pub = _iso(s.get("published_at"), "published_at", nullable=True)
    if obs and obs > gen:
        raise LoiHopDong("observed_at muộn hơn generated_at")
    if pub and gen > pub:
        raise LoiHopDong("generated_at muộn hơn published_at")
    if s.get("source_status") not in SOURCE_STATUS:
        raise LoiHopDong(f"source_status lạ: {s.get('source_status')!r}")
    fr = s.get("freshness")
    if not isinstance(fr, dict) or fr.get("state") not in FRESH_STATES:
        raise LoiHopDong("freshness thiếu hoặc state lạ")
    _iso(fr.get("as_of"), "freshness.as_of")
    age = fr.get("age_seconds")
    if age is not None and (isinstance(age, bool) or not isinstance(age, int) or age < 0):
        raise LoiHopDong(f"freshness.age_seconds phải là int ≥ 0 hoặc null: {age!r}")
    rows = s.get("rows")
    if not isinstance(rows, list) or len(rows) != 12:
        raise LoiHopDong(f"rows phải có đúng 12 hướng, đang có {len(rows) if isinstance(rows, list) else type(rows).__name__}")
    seen = set()
    n_ci = n_sp = 0
    for i, r in enumerate(rows):
        t = f"rows[{i}]"
        if not isinstance(r, dict):
            raise LoiHopDong(f"{t} phải là object")
        for k in ("segment_direction_id", "road_name", "direction_label"):
            if not isinstance(r.get(k), str) or not r[k].strip():
                raise LoiHopDong(f"{t}.{k} phải là chuỗi không rỗng")
        rid = r["segment_direction_id"]
        if rid in seen:
            raise LoiHopDong(f"trùng khóa ({sd}, {s['time_slot']}, {rid})")
        seen.add(rid)
        if ids_hop_le is not None and rid not in ids_hop_le:
            raise LoiHopDong(f"ID không thuộc catalog: {rid!r}")
        sp = _so(r.get("speed_kmh"), f"{t}.speed_kmh", 0)
        ci = _so(r.get("congestion_index"), f"{t}.congestion_index", 0, 1)
        pr = _so(r.get("precipitation_mm"), f"{t}.precipitation_mm", 0)
        wc = r.get("weather_code")
        if wc is not None and (isinstance(wc, bool) or not isinstance(wc, int) or not 0 <= wc <= 99):
            raise LoiHopDong(f"{t}.weather_code phải là mã WMO nguyên hoặc null: {wc!r}")
        _iso(r.get("weather_valid_at"), f"{t}.weather_valid_at", nullable=True)
        q = r.get("quality_flags")
        if not isinstance(q, dict) or any(not isinstance(q.get(k), bool) for k in ("valid_speed", "valid_ci", "valid_weather")):
            raise LoiHopDong(f"{t}.quality_flags phải có ba cờ boolean")
        if q["valid_speed"] and sp is None or q["valid_ci"] and ci is None:
            raise LoiHopDong(f"{t}: cờ hợp lệ nhưng giá trị null")
        if not q["valid_weather"] and (pr is not None or wc is not None):
            raise LoiHopDong(f"{t}: valid_weather = false thì mưa và mã thời tiết phải null")
        mr = r.get("missing_reason")
        if mr is not None and (not isinstance(mr, str) or any(c not in MISSING_CODES for c in mr.split(";"))):
            raise LoiHopDong(f"{t}.missing_reason lạ: {mr!r}")
        n_ci += q["valid_ci"]
        n_sp += q["valid_speed"]
    if ids_hop_le is not None and seen != ids_hop_le:
        raise LoiHopDong("tập 12 ID không khớp catalog")
    st = s["source_status"]
    if st == "COMPLETE" and (n_ci < 12 or n_sp < 12):
        raise LoiHopDong("COMPLETE nhưng chưa đủ 12 hướng có CI và tốc độ hợp lệ")
    if st == "NO_DATA" and (n_ci or n_sp):
        raise LoiHopDong("NO_DATA nhưng vẫn có traffic hợp lệ")
    if st == "PARTIAL" and not (0 < max(n_ci, n_sp) and min(n_ci, n_sp) < 12):
        raise LoiHopDong("PARTIAL phải có một phần traffic hợp lệ")
    return s


def kiem_phien(p: dict, ids_hop_le: set[str] | None = None) -> dict:
    """Phiên replay: đúng 37 frame theo thứ tự mốc, cùng ngày, version không trùng."""
    if not isinstance(p, dict) or not isinstance(p.get("frames"), list):
        raise LoiHopDong("phiên phải có frames")
    if p.get("timezone") != TZ or p.get("source_mode") not in SOURCE_MODES:
        raise LoiHopDong("phiên sai timezone hoặc source_mode")
    fr = p["frames"]
    if [f.get("time_slot") if isinstance(f, dict) else None for f in fr] != SLOTS:
        raise LoiHopDong("phiên phải có đủ 37 frame 16:00 → 19:00 đúng thứ tự")
    vers = set()
    for f in fr:
        kiem_snapshot(f, ids_hop_le)
        if f["session_date"] != p.get("session_date") or f["source_mode"] != p["source_mode"]:
            raise LoiHopDong(f"frame {f['time_slot']} khác ngày hoặc nguồn của phiên")
        if f["data_version"] in vers:
            raise LoiHopDong(f"trùng data_version {f['data_version']}")
        vers.add(f["data_version"])
    return p


def kiem_lich_su(h: dict, ids_hop_le: set[str] | None = None) -> dict:
    if not isinstance(h, dict) or h.get("timezone") != TZ or h.get("source_mode") not in SOURCE_MODES:
        raise LoiHopDong("historical_reference sai timezone hoặc source_mode")
    seen = set()
    for r in h.get("rows", []):
        k = (r.get("segment_direction_id"), r.get("time_slot"), r.get("day_type"))
        if k in seen or k[1] not in SLOTS or k[2] not in ("weekday", "weekend"):
            raise LoiHopDong(f"historical_reference khóa trùng hoặc sai: {k}")
        if ids_hop_le is not None and k[0] not in ids_hop_le:
            raise LoiHopDong(f"historical_reference ID lạ: {k[0]!r}")
        seen.add(k)
        _so(r.get("mean_ci"), "mean_ci", 0, 1)
        if isinstance(r.get("n"), bool) or not isinstance(r.get("n"), int) or r["n"] < 0:
            raise LoiHopDong("n phải là int ≥ 0")
    return h


def slot_cong(slot: str, phut: int) -> str:
    t = datetime(2000, 1, 1, int(slot[:2]), int(slot[3:])) + timedelta(minutes=phut)
    return t.strftime("%H:%M")
