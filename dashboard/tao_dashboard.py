"""Dựng dashboard HTML (chạy offline, 1 file) từ gói Phase 2A (train 14 ngày, 12 hướng),
gói bổ sung Phase 2B (đối chiếu KPI, bảng mưa, hình EDA) và, nếu có, bộ OOF train theo ML CSV v1.

Chạy:  python tao_dashboard.py --goi <phase2a_A ZIP> --goi-2b <phase2b_A ZIP> --out dashboard_train.html
       thêm --ml-dir <thư mục> để chỉ thư mục OOF khác dau_vao/ml (mặc định cạnh file này)

File HTML sinh ra chứa dữ liệu từng quan sát: chỉ dùng nội bộ nhóm, KHÔNG commit lên GitHub.

Bộ OOF (tùy chọn) gồm đúng 3 tệp trong thư mục ML: manifest.json, chi_so.csv, du_doan.csv.
Hash và số dòng trong manifest được đối chiếu trước khi đọc CSV. Sai bất kỳ điều kiện nào là
từ chối cả bộ và dừng; không có thư mục hoặc thư mục rỗng thì dựng EDA với trạng thái "Đang chờ OOF".
Đặc tả đầy đủ: README.md, mục "Nhập kết quả mô hình".
"""
import argparse
import base64
import csv
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from datetime import date, timedelta
from itertools import product
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

HERE = Path(__file__).resolve().parent
CSV_SHA256 = "8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd"
DATA_VERSION = "20261213_main12_v1_phase2a"
FLAGS = ["valid_speed", "valid_ci", "valid_weather", "valid_all_metrics",
         "is_missed_slot", "is_partial_slot", "is_domain_violation"]
FLAG_COUNTS = [5840, 5948, 6164, 5791, 12, 48, 0]
STATIC = ["road_name", "direction_label", "road_type", "segment_length_m", "lanes_mean",
          "junction_count", "signal_count"]
THU = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
HUONG = ["Bắc", "Đông Bắc", "Đông", "Đông Nam", "Nam", "Tây Nam", "Tây", "Tây Bắc"]
SLOTS = [f"{16 + i // 12:02}:{i % 12 * 5:02}" for i in range(37)]
DAU, CUOI = date(2026, 11, 19), date(2026, 12, 3)
HINH_2B = {"profile": "Diễn biến theo mốc giờ", "heatmap": "Ma trận hướng × mốc giờ", "directions": "Theo hướng tuyến",
           "daily": "Theo ngày thu", "rain": "Chênh lệch mưa − khô", "completeness": "Phân bố phiên ngày × hướng",
           "retention": "Tỷ lệ giữ lại khi chỉ giữ phiên đủ", "thresholds": "Độ nhạy theo ngưỡng"}

# ---------- ML CSV v1 (PHASE_3B_1 mục 3A) ----------
ML_TEP = ("manifest.json", "chi_so.csv", "du_doan.csv")
HDR_CHI_SO = ["mo_hinh", "tap", "scenario", "fold", "chi_so", "gia_tri", "n"]
HDR_DU_DOAN = ["mo_hinh", "tap", "scenario", "fold", "segment_direction_id", "local_date", "time_slot",
               "target_time", "y_that", "y_du_doan", "is_fallback"]
SCENARIOS = ("t_minus_5", "t_minus_10")
T_SLOTS = SLOTS[:34]                      # thời điểm quyết định t: 16:00–18:45
FOLD_NGAY = {"1": ("2026-11-26", "2026-11-27", "2026-11-28"),
             "2": ("2026-11-29", "2026-11-30", "2026-12-01"),
             "3": ("2026-12-02", "2026-12-03")}
FOLD_N = {"1": 1179, "2": 1175, "3": 794, "all": 3148}
TOL_CHI_SO = 1e-6                         # sai số tuyệt đối tối đa khi so MAE/RMSE/coverage với chi_so.csv
TOL_NHAN = 1e-9                           # y_that so với CI train tại t+15
RE_SO = re.compile(r"-?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?")


class LoiML(Exception):
    """Bộ OOF không đạt hợp đồng ML CSV v1: từ chối cả bộ."""


def mo_zip(path):
    """Đọc mọi file trong ZIP và đối chiếu SHA256SUMS(.txt) bên trong; sai một file là dừng."""
    raw = Path(path).read_bytes()
    z = zipfile.ZipFile(io.BytesIO(raw))
    files = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    sums = next(n for n in ("SHA256SUMS.txt", "SHA256SUMS") if n in files)
    lines = files[sums].decode().splitlines()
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
    """Gói bổ sung Phase 2B: dashboard.csv (kỳ vọng KPI), bảng mưa toàn train và hình EDA đã kiểm checksum."""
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
    eda = [{"ten": HINH_2B[k], "nguon": f"figures/{k}.png · gói phase2b_A · train 14 ngày",
            "src": "data:image/png;base64," + base64.b64encode(files[f"figures/{k}.png"]).decode()}
           for k in HINH_2B if f"figures/{k}.png" in files]
    return {"ky_vong": ky_vong, "loai_ngay": loai_ngay, "mua": mua, "eda": eda}


# ---------- nhập OOF theo ML CSV v1 ----------
def nhan_oof(a):
    """Tập khóa OOF kỳ vọng và nhãn suy từ train: (hướng, ngày, t) -> CI hợp lệ tại t+15 cùng ngày, cùng hướng."""
    ci = {(x.segment_direction_id, x.local_date, x.time_slot): float(x.ci)
          for x in a.itertuples() if x.valid_ci}
    out = {}
    for fold, days in FOLD_NGAY.items():
        for r, d, i in product(sorted(a.segment_direction_id.unique()), days, range(len(T_SLOTS))):
            y = ci.get((r, d, SLOTS[i + 3]))
            if y is not None:
                out[(r, d, T_SLOTS[i])] = (fold, y)
    dem = {f: sum(v[0] == f for v in out.values()) for f in FOLD_NGAY}
    if dem != {f: FOLD_N[f] for f in FOLD_NGAY}:
        raise SystemExit(f"Train không cho đúng số khóa OOF kỳ vọng: {dem}")
    return out


def _so_huu_han(s, ten):
    if not RE_SO.fullmatch(s):
        raise LoiML(f"{ten} không phải số thập phân dấu chấm: {s!r}")
    v = float(s)
    if not math.isfinite(v):
        raise LoiML(f"{ten} không hữu hạn: {s!r}")
    return v


def _doc_csv(raw, ten, header, so_dong):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise LoiML(f"{ten} không phải UTF-8")
    rows = list(csv.reader(io.StringIO(text.removeprefix("﻿"), newline="")))
    if not rows or rows[0] != header:
        raise LoiML(f"{ten} sai header hoặc thứ tự cột: {rows[0] if rows else '(rỗng)'}")
    body = rows[1:]
    for i, r in enumerate(body, 2):
        if len(r) != len(header):
            raise LoiML(f"{ten} dòng {i}: {len(r)} cột, cần {len(header)}")
        if any(v != v.strip() or v == "" for v in r):
            raise LoiML(f"{ten} dòng {i}: ô trống hoặc có khoảng trắng thừa")
    if len(body) != so_dong:
        raise LoiML(f"{ten} có {len(body)} dòng dữ liệu, manifest ghi {so_dong}")
    return body


def _kiem_manifest(ml_dir):
    co = sorted(p.name for p in ml_dir.iterdir())
    if co != sorted(ML_TEP):
        raise LoiML(f"thư mục ML phải chứa đúng {', '.join(ML_TEP)}; đang có: {', '.join(co)}")
    try:
        man = json.loads((ml_dir / "manifest.json").read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise LoiML(f"manifest.json không đọc được: {e}")
    can = {"schema": "ML_CSV_v1", "nguon": "train_oof", "data_version": DATA_VERSION}
    for k, v in can.items():
        if man.get(k) != v:
            raise LoiML(f"manifest.{k} = {man.get(k)!r}, cần {v!r}")
    if not re.fullmatch(r"[0-9a-f]{7,40}", str(man.get("commit", ""))):
        raise LoiML("manifest.commit phải là SHA git (7–40 ký tự hex)")
    mo_hinh = man.get("mo_hinh")
    if not isinstance(mo_hinh, dict) or not mo_hinh or not all(isinstance(v, str) and v for v in mo_hinh.values()):
        raise LoiML("manifest.mo_hinh phải là bảng mã {mã: mô tả} không rỗng")
    tep = man.get("tep")
    if not isinstance(tep, dict) or set(tep) != {"chi_so.csv", "du_doan.csv"}:
        raise LoiML("manifest.tep phải khai báo đúng chi_so.csv và du_doan.csv")
    raw = {}
    for ten in ("chi_so.csv", "du_doan.csv"):
        t = tep[ten]
        if not (isinstance(t, dict) and isinstance(t.get("so_dong"), int) and re.fullmatch(r"[0-9a-f]{64}", str(t.get("sha256", "")))):
            raise LoiML(f"manifest.tep.{ten} cần so_dong (số nguyên) và sha256 (64 hex)")
        b = (ml_dir / ten).read_bytes()
        if hashlib.sha256(b).hexdigest() != t["sha256"]:
            raise LoiML(f"SHA-256 của {ten} không khớp manifest")       # dừng trước khi đọc nội dung CSV
        raw[ten] = b
    return man, raw


def nap_ml(ml_dir, nhan, route_idx):
    """Nạp bộ OOF train. Không có bộ -> {"co": False}. Sai bất kỳ điều kiện nào -> LoiML (từ chối cả bộ)."""
    ml_dir = Path(ml_dir)
    if not ml_dir.exists() or not any(ml_dir.iterdir()):
        return {"co": False}
    man, raw = _kiem_manifest(ml_dir)
    cs = _doc_csv(raw["chi_so.csv"], "chi_so.csv", HDR_CHI_SO, man["tep"]["chi_so.csv"]["so_dong"])
    dd = _doc_csv(raw["du_doan.csv"], "du_doan.csv", HDR_DU_DOAN, man["tep"]["du_doan.csv"]["so_dong"])

    # chi_so.csv
    chi = {}
    for i, (m, tap, sc, fold, ten, gt, n) in enumerate(cs, 2):
        if tap != "train_oof":
            raise LoiML(f"chi_so.csv dòng {i}: tap = {tap!r}, chỉ nhận train_oof")
        if sc not in SCENARIOS:
            raise LoiML(f"chi_so.csv dòng {i}: scenario {sc!r} không hợp lệ")
        if fold not in FOLD_N:
            raise LoiML(f"chi_so.csv dòng {i}: fold {fold!r} không hợp lệ")
        if ten not in ("MAE", "RMSE", "coverage"):
            raise LoiML(f"chi_so.csv dòng {i}: chi_so {ten!r} không hợp lệ")
        if not re.fullmatch(r"\d+", n):
            raise LoiML(f"chi_so.csv dòng {i}: n phải là số nguyên không âm")
        k = (m, sc, fold, ten)
        if k in chi:
            raise LoiML(f"chi_so.csv trùng khóa {k}")
        chi[k] = (_so_huu_han(gt, f"chi_so.csv dòng {i} gia_tri"), int(n))
    ms_chi = sorted({k[0] for k in chi})
    for m in ms_chi:
        for sc, fold, ten in product(SCENARIOS, FOLD_N, ("MAE", "RMSE", "coverage")):
            if (m, sc, fold, ten) not in chi:
                raise LoiML(f"chi_so.csv thiếu {m} · {sc} · fold {fold} · {ten}")
        for sc in SCENARIOS:
            for fold, N in FOLD_N.items():
                (mae, n1), (rmse, n2), (cov, n3) = (chi[(m, sc, fold, t)] for t in ("MAE", "RMSE", "coverage"))
                if not n1 == n2 == n3 <= N:
                    raise LoiML(f"chi_so.csv {m} · {sc} · fold {fold}: n không nhất quán hoặc vượt {N}")
                if mae < 0 or rmse < 0 or abs(cov - n1 / N) > TOL_CHI_SO:
                    raise LoiML(f"chi_so.csv {m} · {sc} · fold {fold}: giá trị âm hoặc coverage ≠ n/{N}")
            if sum(chi[(m, sc, f, "MAE")][1] for f in FOLD_NGAY) != chi[(m, sc, "all", "MAE")][1]:
                raise LoiML(f"chi_so.csv {m} · {sc}: n của all khác tổng n các fold")

    # du_doan.csv
    oof, ngay_fold = {}, {d: f for f, ds in FOLD_NGAY.items() for d in ds}
    for i, (m, tap, sc, fold, r, d, t, tt, y, p, fb) in enumerate(dd, 2):
        if tap != "train_oof":
            raise LoiML(f"du_doan.csv dòng {i}: tap = {tap!r}, chỉ nhận train_oof")
        if sc not in SCENARIOS:
            raise LoiML(f"du_doan.csv dòng {i}: scenario {sc!r} không hợp lệ")
        if fold not in FOLD_NGAY:
            raise LoiML(f"du_doan.csv dòng {i}: fold {fold!r} không hợp lệ (1, 2, 3)")
        if d not in ngay_fold:
            raise LoiML(f"du_doan.csv dòng {i}: ngày {d!r} không thuộc ngày chấm của train")
        if ngay_fold[d] != fold:
            raise LoiML(f"du_doan.csv dòng {i}: ngày {d} thuộc fold {ngay_fold[d]}, không phải fold {fold}")
        if r not in route_idx:
            raise LoiML(f"du_doan.csv dòng {i}: hướng {r!r} không thuộc 12 hướng train")
        if t not in T_SLOTS:
            raise LoiML(f"du_doan.csv dòng {i}: time_slot {t!r} ngoài 16:00–18:45 bước 5 phút")
        if tt != SLOTS[SLOTS.index(t) + 3]:
            raise LoiML(f"du_doan.csv dòng {i}: target_time {tt!r} khác t + 15 phút")
        if fb not in ("0", "1"):
            raise LoiML(f"du_doan.csv dòng {i}: is_fallback phải là 0 hoặc 1")
        yv, pv = _so_huu_han(y, f"du_doan.csv dòng {i} y_that"), _so_huu_han(p, f"du_doan.csv dòng {i} y_du_doan")
        g = oof.setdefault((m, sc), {})
        if (r, d, t) in g:
            raise LoiML(f"du_doan.csv trùng khóa {(m, tap, sc, fold, r, d, t)}")
        if (r, d, t) not in nhan:
            raise LoiML(f"du_doan.csv dòng {i}: khóa {(r, d, t)} không có nhãn CI hợp lệ tại t+15 trong train")
        if abs(yv - nhan[(r, d, t)][1]) > TOL_NHAN:
            raise LoiML(f"du_doan.csv dòng {i}: y_that khác CI train tại {d} {tt} {r}")
        g[(r, d, t)] = (fold, yv, pv, int(fb))
    ms_dd = sorted({m for m, _ in oof})
    if set(man["mo_hinh"]) != set(ms_chi) | set(ms_dd):
        raise LoiML(f"manifest.mo_hinh {sorted(man['mo_hinh'])} khác tập mô hình trong CSV {sorted(set(ms_chi) | set(ms_dd))}")
    for m in ms_dd:
        if m not in ms_chi:
            raise LoiML(f"{m} có dự báo nhưng không có chỉ số trong chi_so.csv")
        for sc in SCENARIOS:
            g = oof.get((m, sc), {})
            if set(g) != set(nhan):
                raise LoiML(f"{m} · {sc}: {len(g)} dòng, thiếu {len(set(nhan) - set(g))} và thừa {len(set(g) - set(nhan))} so với 3.148 khóa OOF")

    # tính lại MAE, RMSE (e = dự báo − thực tế) theo fold và gộp trực tiếp trên dòng, so với chi_so.csv
    lech = 0.0
    for m in ms_chi:
        for sc in SCENARIOS:
            if m not in ms_dd:
                if chi[(m, sc, "all", "coverage")][1] == FOLD_N["all"]:
                    raise LoiML(f"{m} · {sc} đủ phủ trong chi_so.csv nhưng thiếu dự báo trong du_doan.csv")
                continue
            for fold in FOLD_N:
                e = [p - y for f, y, p, _ in oof[(m, sc)].values() if fold == "all" or f == fold]
                tinh = {"MAE": sum(map(abs, e)) / len(e), "RMSE": math.sqrt(sum(v * v for v in e) / len(e)), "coverage": 1.0}
                for ten, v in tinh.items():
                    gt, n = chi[(m, sc, fold, ten)]
                    if n != FOLD_N[fold]:
                        raise LoiML(f"{m} · {sc} · fold {fold}: n = {n} trong chi_so.csv, OOF có {FOLD_N[fold]}")
                    lech = max(lech, abs(gt - v))
                    if abs(gt - v) > TOL_CHI_SO:
                        raise LoiML(f"{m} · {sc} · fold {fold} · {ten}: chi_so.csv {gt!r}, tính lại {v!r}")

    keys = sorted(nhan, key=lambda k: (nhan[k][0], k[1], route_idx[k[0]], k[2]))
    cal_idx = {str(DAU + timedelta(days=i)): i for i in range((CUOI - DAU).days + 1)}
    return {
        "co": True,
        "manifest": {k: man[k] for k in ("schema", "nguon", "data_version", "commit", "mo_hinh")}
        | {"tep": {t: {"so_dong": v["so_dong"], "sha256": v["sha256"]} for t, v in man["tep"].items()}},
        "chi_so": [[m, sc, fold, ten, gt, n] for (m, sc, fold, ten), (gt, n) in sorted(chi.items())],
        "khoa": [[route_idx[r], cal_idx[d], SLOTS.index(t), int(nhan[(r, d, t)][0])] for r, d, t in keys],
        "y": [nhan[k][1] for k in keys],
        "oof": {sc: {m: {"p": [oof[(m, sc)][k][2] for k in keys], "fb": [oof[(m, sc)][k][3] for k in keys]}
                     for m in ms_dd} for sc in SCENARIOS},
        "lech_max": lech,
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--goi", default=str(HERE.parent / "phase2a_A_main12_train_20261213_v1.zip"))
    ap.add_argument("--goi-2b", default=str(HERE.parent / "phase2b_A_eda_train_20261213_v1.zip"))
    ap.add_argument("--ml-dir", default=str(HERE / "dau_vao" / "ml"))
    ap.add_argument("--out", default=str(HERE / "dashboard_train.html"))
    args = ap.parse_args()

    a, files = doc_goi(args.goi)
    p2b = doc_goi_2b(args.goi_2b)
    r = a.drop_duplicates("segment_direction_id").copy()
    r["huong"] = r.direction_label.map(huong_di)
    r["ma"] = r.segment_direction_id.map(lambda s: f"{s[2:6]} {s[-6:].replace('_TO_', '→')}")
    r = r.sort_values(["road_name", "segment_direction_id"]).reset_index(drop=True)
    route_idx = {k: i for i, k in enumerate(r.segment_direction_id)}
    try:
        ml = nap_ml(args.ml_dir, nhan_oof(a), route_idx)
    except LoiML as e:
        raise SystemExit(f"Từ chối cả bộ OOF trong {args.ml_dir}: {e}\n"
                         "Không dựng HTML. Bỏ thư mục này (hoặc trỏ --ml-dir tới thư mục rỗng) để dựng EDA ở trạng thái chờ OOF.")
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
        "phien_ban": "20261213_main12_v1 · Phase 2A + 2B · dashboard v2",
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
        "ml": ml,
    }
    html = (HERE / "khung_dashboard.html").read_text(encoding="utf-8")
    html = html.replace("/*__PLOTLY__*/", get_plotlyjs()).replace(
        "/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    Path(args.out).write_text(html, encoding="utf-8")
    print(f"OK: {len(rows)} khóa, {len(r)} hướng, 7 cờ khớp -> {args.out}")
    if ml["co"]:
        so_mh = len(ml["manifest"]["mo_hinh"])
        print(f"OOF: {so_mh} mô hình · commit {ml['manifest']['commit']} · 2 kịch bản × 3.148 khóa · "
              f"MAE/RMSE tính lại lệch tối đa {ml['lech_max']:.2e} (ngưỡng {TOL_CHI_SO})")
    else:
        print("OOF: chưa có bộ OOF -> tab mô hình ở trạng thái Đang chờ OOF")


if __name__ == "__main__":
    main()
