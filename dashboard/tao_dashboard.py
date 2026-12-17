"""Dựng dashboard HTML (chạy offline, 1 file) từ gói Phase 2A (train 14 ngày, 12 hướng)
và gói bổ sung Phase 2B (bảng đối chiếu KPI, bảng mưa).

Chạy:  python tao_dashboard.py
       python tao_dashboard.py --goi ../phase2a_A_main12_train_20261213_v1.zip \
           --goi-2b ../phase2b_A_eda_train_20261213_v1.zip --out dashboard_train.html
       python tao_dashboard.py --cho-phep-test     (chỉ khi nhóm đã duyệt mở tập test)

File HTML sinh ra chứa dữ liệu từng quan sát: chỉ dùng nội bộ nhóm, KHÔNG commit lên GitHub.

Đầu vào tùy chọn (đặt cạnh file này):
  dau_vao/eda/*.png|*.jpg       hình EDA của nhóm, chú thích lấy theo tên file
  dau_vao/ml/chi_so.csv         mo_hinh,tap,chi_so,gia_tri
  dau_vao/ml/du_doan.csv        mo_hinh,tap,segment_direction_id,local_date,time_slot,y_that,y_du_doan
"""
import argparse
import base64
import csv
import hashlib
import io
import json
import math
import sys
import zipfile
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
CSV_SHA256 = "8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd"
FLAGS = ["valid_speed", "valid_ci", "valid_weather", "valid_all_metrics",
         "is_missed_slot", "is_partial_slot", "is_domain_violation"]
FLAG_COUNTS = [5840, 5948, 6164, 5791, 12, 48, 0]
STATIC = ["road_name", "direction_label", "road_type", "segment_length_m", "lanes_mean",
          "junction_count", "signal_count"]
THU = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
HUONG = ["Bắc", "Đông Bắc", "Đông", "Đông Nam", "Nam", "Tây Nam", "Tây", "Tây Bắc"]
SLOTS = [f"{16 + i // 12:02}:{i % 12 * 5:02}" for i in range(37)]
DAU, CUOI = date(2026, 11, 19), date(2026, 12, 3)


def mo_zip(path):
    """Đọc mọi file trong ZIP và đối chiếu SHA256SUMS.txt bên trong; sai một file là dừng."""
    raw = Path(path).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(raw))
    files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    lines = files["SHA256SUMS.txt"].decode().splitlines()
    for line in lines:
        h, name = line.split("  ", 1)
        if hashlib.sha256(files[name]).hexdigest() != h:
            raise SystemExit(f"Sai checksum: {name} trong {path}")
    print(f"{Path(path).name}: SHA-256 {hashlib.sha256(raw).hexdigest()} · {len(lines)}/{len(lines)} file khớp")
    return files


def doc_goi(path):
    """Đọc gói ZIP Phase 2A, kiểm tra checksum, kích thước, khóa và 7 cờ (theo mục 5 PHASE_2A)."""
    files = mo_zip(path)
    if hashlib.sha256(files["analytical.csv"]).hexdigest() != CSV_SHA256:
        raise SystemExit("analytical.csv không khớp hash đã công bố")

    a = pd.read_csv(io.BytesIO(files["analytical.csv"]), encoding="utf-8-sig", dtype=str, keep_default_na=False)
    if a.shape != (6216, 90) or a.observation_id.nunique() != 6216:
        raise SystemExit(f"Sai kích thước hoặc trùng observation_id: {a.shape}")
    if a[["local_date", "time_slot", "segment_direction_id"]].duplicated().any():
        raise SystemExit("Trùng khóa (ngày, mốc, hướng)")
    for f in FLAGS:
        if not a[f].isin(["true", "false"]).all():
            raise SystemExit(f"Cờ {f} có giá trị khác true/false")
        a[f] = a[f] == "true"
    if [int(a[f].sum()) for f in FLAGS] != FLAG_COUNTS:
        raise SystemExit("Số đếm 7 cờ không khớp")
    days = sorted(a.local_date.unique())
    ids = sorted(a.segment_direction_id.unique())
    if (len(ids) != 12 or len(days) != 14 or days[0] != str(DAU) or days[-1] != str(CUOI)
            or set(zip(a.local_date, a.time_slot, a.segment_direction_id)) != set(product(days, SLOTS, ids))):
        raise SystemExit("Không đúng lưới 14 ngày × 37 mốc × 12 hướng")
    iso = a.local_date.map(lambda s: str(date.fromisoformat(s).isoweekday()))
    if (iso != a.day_of_week).any():
        raise SystemExit("day_of_week không khớp ngày")
    routes = a.groupby("segment_direction_id")[STATIC].nunique()
    if (routes != 1).any().any():
        raise SystemExit("Thuộc tính tĩnh không duy nhất theo segment_direction_id")
    return a, files


def huong_di(label):
    (x1, y1), (x2, y2) = [map(float, p.split(",")) for p in label.split(" -> ")]
    goc = math.degrees(math.atan2((x2 - x1) * math.cos(math.radians(y1)), y2 - y1)) % 360
    return HUONG[int((goc + 22.5) // 45) % 8]


def so(x):
    """Giữ nguyên độ chính xác nguồn để so trung bình chưa làm tròn với dashboard.csv."""
    return None if x == "" else float(x)


def doc_goi_2b(path):
    """Gói bổ sung Phase 2B: dashboard.csv (kỳ vọng KPI) và bảng mưa toàn train."""
    files = mo_zip(path)

    def bang(name):
        return list(csv.DictReader(io.StringIO(files[name].decode("utf-8-sig"))))
    num = lambda v: None if v == "" else float(v)
    ky_vong = [{"level": x["level"], "metric": "speed" if x["unit"] == "km/h" else "ci",
                "id": x["segment_direction_id"], "ngay": x["local_date"], "moc": x["time_slot"],
                "N": int(x["scheduled"]), "n": int(x["valid"]), "ngay_dong_gop": int(x["days_valid"]),
                "mean": num(x["mean"]), "day_eq": num(x["day_equal_mean"])}
               for x in bang("dashboard.csv")]
    loai_ngay = [{"metric": "speed" if x["unit"] == "km/h" else "ci", "loai": x["day_type"],
                  "N": int(x["scheduled"]), "n": int(x["valid"]), "ngay": int(x["days_valid"]),
                  "day_eq": float(x["day_equal_mean"])} for x in bang("tables/by_type.csv")]
    mua = {"nhom": [{"metric": "speed" if x["unit"] == "km/h" else "ci", "mua": x["rain"], "N": int(x["scheduled"]),
                     "n": int(x["valid"]), "ngay": int(x["days_valid"]), "cua_so": int(x["time_windows"]),
                     "mean": float(x["mean"])} for x in bang("tables/rain.csv")],
           "cach": [{"metric": "speed" if x["unit"] == "km/h" else "ci", "cach": x["method"], "min_ngay": int(x["min_days"]),
                     "o": int(x["cells"]), "n_mua": int(x["wet_n"]), "n_kho": int(x["dry_n"]),
                     "tb_mua": float(x["wet_mean"]), "tb_kho": float(x["dry_mean"]), "hieu": float(x["difference"])}
                    for x in bang("tables/weather_contrasts.csv")]}
    return {"ky_vong": ky_vong, "loai_ngay": loai_ngay, "mua": mua}


def doc_csv(path):
    return list(csv.DictReader(path.open(encoding="utf-8-sig"))) if path.exists() else []


def du_lieu_ml(cho_phep_test, route_idx):
    chi_so = doc_csv(HERE / "dau_vao/ml/chi_so.csv")
    du_doan = doc_csv(HERE / "dau_vao/ml/du_doan.csv")
    bo_test = 0
    if not cho_phep_test:
        n0 = len(chi_so) + len(du_doan)
        chi_so = [r for r in chi_so if r["tap"].strip().lower() != "test"]
        du_doan = [r for r in du_doan if r["tap"].strip().lower() != "test"]
        bo_test = n0 - len(chi_so) - len(du_doan)
    if not chi_so and not du_doan:
        return {"co": False, "bo_test": bo_test}
    sai_so = {}
    if du_doan:
        dd = pd.DataFrame(du_doan)
        dd["ae"] = (pd.to_numeric(dd.y_that) - pd.to_numeric(dd.y_du_doan)).abs()
        dd = dd.dropna(subset=["ae"])
        for (mo_hinh, tap), g in dd.groupby(["mo_hinh", "tap"]):
            theo_moc = g.groupby("time_slot").ae.agg(["mean", "size"]).reindex(SLOTS)
            theo_tuyen = g.groupby("segment_direction_id").ae.agg(["mean", "size"])
            sai_so[f"{mo_hinh} · {tap}"] = {
                "moc": [[None if pd.isna(m) else round(m, 4), None if pd.isna(n) else int(n)]
                        for m, n in theo_moc.itertuples(index=False)],
                "tuyen": {route_idx[k]: [round(m, 4), int(n)] for k, (m, n) in theo_tuyen.iterrows() if k in route_idx},
            }
    return {"co": True, "bo_test": bo_test, "chi_so": chi_so, "sai_so": sai_so}


def hinh_eda():
    out = []
    for p in sorted((HERE / "dau_vao/eda").glob("*")):
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(p.suffix.lower())
        if mime:
            out.append({"ten": p.stem.replace("_", " "),
                        "src": f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()})
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--goi", default=str(HERE.parent / "phase2a_A_main12_train_20261213_v1.zip"))
    ap.add_argument("--goi-2b", default=str(HERE.parent / "phase2b_A_eda_train_20261213_v1.zip"))
    ap.add_argument("--out", default=str(HERE / "dashboard_train.html"))
    ap.add_argument("--cho-phep-test", action="store_true")
    args = ap.parse_args()

    a, files = doc_goi(args.goi)
    p2b = doc_goi_2b(args.goi_2b)
    r = a.drop_duplicates("segment_direction_id").copy()
    r["huong"] = r.direction_label.map(huong_di)
    r["ma"] = r.segment_direction_id.map(lambda s: f"{s[2:6]} {s[-6:].replace('_TO_', '→')}")
    r = r.sort_values(["road_name", "segment_direction_id"]).reset_index(drop=True)
    route_idx = {k: i for i, k in enumerate(r.segment_direction_id)}
    cal = [DAU + timedelta(days=i) for i in range((CUOI - DAU).days + 1)]
    co_phien = set(a.local_date)
    cal_idx = {str(d): i for i, d in enumerate(cal)}
    slot_idx = {s: i for i, s in enumerate(SLOTS)}

    # Giá trị chỉ được đưa vào khi cờ hợp lệ tương ứng đúng; ô còn lại là thiếu (null), không phải 0.
    rows = [[route_idx[x.segment_direction_id], cal_idx[x.local_date], slot_idx[x.time_slot],
             so(x.current_speed_kmh) if x.valid_speed else None,
             so(x.ci) if x.valid_ci else None,
             so(x.precipitation_mm) if x.valid_weather else None,
             int(x.weather_code) if x.valid_weather else None,
             1 if x.is_missed_slot else 2 if x.is_partial_slot else 0]
            for x in a.itertuples()]

    def bang(name):
        return list(csv.DictReader(io.StringIO(files[name].decode("utf-8-sig"))))

    data = {
        "phien_ban": "20261213_main12_v1 · Phase 2A + 2B",
        "routes": [{"ma": x.ma, "ten": x.road_name, "huong": x.huong, "id": x.segment_direction_id,
                    "loai": x.road_type, "dai": round(float(x.segment_length_m)),
                    "lan": round(float(x.lanes_mean), 2), "nut": int(x.junction_count),
                    "den": int(x.signal_count), "toa_do": x.direction_label}
                   for x in r.itertuples()],
        "cal": [{"ngay": str(d), "thu": THU[d.isoweekday() - 1], "cuoi_tuan": d.isoweekday() >= 6,
                 "trang_thai": "captured" if str(d) in co_phien else "missing_day"} for d in cal],
        "slots": SLOTS,
        "rows": rows,
        "ly_do_thieu": [[x["metric"], x["reason"], int(x["rows"])] for x in bang("tables/missing_counts.csv")],
        "ngoai_le_thu": [[x["local_date"], x["time_slot"], x["collector13_status"], int(x["n"]),
                          int(x["unavailable_speed"]), int(x["unavailable_ci"]), int(x["unavailable_weather"])]
                         for x in bang("tables/exceptions.csv")],
        **p2b,
        "ml": du_lieu_ml(args.cho_phep_test, route_idx),
        "eda": hinh_eda(),
    }
    html = (HERE / "khung_dashboard.html").read_text(encoding="utf-8")
    html = html.replace("/*__PLOTLY__*/", get_plotlyjs()).replace(
        "/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    Path(args.out).write_text(html, encoding="utf-8")
    print(f"OK: {len(rows)} khóa, {len(r)} hướng, 7 cờ khớp -> {args.out}")
    if data["ml"].get("bo_test"):
        print(f"Đã bỏ {data['ml']['bo_test']} dòng kết quả tập test (chưa có --cho-phep-test).")


if __name__ == "__main__":
    main()
