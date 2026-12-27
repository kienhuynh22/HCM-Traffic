"""Kiểm thử trình nạp OOF (ML CSV v1) bằng fixture giả, không cần bộ OOF thật của Hiển.

Chạy:  python kiem_thu_ml.py --goi <phase2a_A ZIP> --goi-2b <phase2b_A ZIP>
       thêm --html-fixture <đường dẫn .html> để dựng thử dashboard từ fixture hợp lệ và mở tab mô hình

Fixture được sinh trong thư mục tạm của hệ điều hành rồi xóa: nhãn lấy từ train (CI hợp lệ tại t+15),
dự báo = nhãn + nhiễu giả có seed 42, hai kịch bản cùng mô hình nhưng sai số khác nhau. Không dùng
validation/test thật; các ngày "ngoài train" trong ca từ chối chỉ là chuỗi giả. Fixture và HTML fixture
chứa nhãn train: không đặt vào dau_vao/ml/, không commit, không gửi kèm sản phẩm.
"""
import argparse
import copy
import csv
import hashlib
import io
import json
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import tao_dashboard as td

MH = {"FX_B3": "fixture · giả B3, sai số nhỏ", "FX_RIDGE": "fixture · giả Ridge, sai số lớn hơn",
      "FX_B1_RAW": "fixture · giả B1 raw, thiếu độ phủ, chỉ có chỉ số"}


def tao_fixture(nhan):
    """Trả về (chi_so_rows, du_doan_rows, manifest) hợp lệ."""
    rd = random.Random(42)
    keys = sorted(nhan, key=lambda k: (nhan[k][0], k[1], k[0], k[2]))
    sd = {("FX_B3", "t_minus_5"): 0.03, ("FX_B3", "t_minus_10"): 0.05,
          ("FX_RIDGE", "t_minus_5"): 0.04, ("FX_RIDGE", "t_minus_10"): 0.07}
    dd, chi = [], []
    for (m, sc), s in sd.items():
        e_fold = {}
        for r, d, t in keys:
            fold, y = nhan[(r, d, t)]
            p = y + rd.gauss(0, s)
            fb = 1 if t == "16:00" else 0            # giả: mốc đầu phiên chưa có P nên dùng dự phòng
            dd.append([m, "train_oof", sc, fold, r, d, t, td.SLOTS[td.SLOTS.index(t) + 3], repr(y), repr(p), str(fb)])
            e_fold.setdefault(fold, []).append(p - y)
        e_fold["all"] = [v for f in "123" for v in e_fold[f]]
        for f in ("1", "2", "3", "all"):
            e = e_fold[f]
            chi += [[m, "train_oof", sc, f, "MAE", repr(sum(map(abs, e)) / len(e)), str(len(e))],
                    [m, "train_oof", sc, f, "RMSE", repr(math.sqrt(sum(v * v for v in e) / len(e))), str(len(e))],
                    [m, "train_oof", sc, f, "coverage", repr(1.0), str(len(e))]]
    for sc, thieu in (("t_minus_5", 10), ("t_minus_10", 20)):
        tong = 0
        for f in ("1", "2", "3"):
            n = td.FOLD_N[f] - thieu
            tong += n
            chi += [["FX_B1_RAW", "train_oof", sc, f, "MAE", "0.07", str(n)], ["FX_B1_RAW", "train_oof", sc, f, "RMSE", "0.1", str(n)],
                    ["FX_B1_RAW", "train_oof", sc, f, "coverage", repr(n / td.FOLD_N[f]), str(n)]]
        chi += [["FX_B1_RAW", "train_oof", sc, "all", "MAE", "0.07", str(tong)], ["FX_B1_RAW", "train_oof", sc, "all", "RMSE", "0.1", str(tong)],
                ["FX_B1_RAW", "train_oof", sc, "all", "coverage", repr(tong / td.FOLD_N["all"]), str(tong)]]
    man = {"schema": "ML_CSV_v1", "nguon": "train_oof", "data_version": td.DATA_VERSION, "commit": "0" * 40, "mo_hinh": dict(MH)}
    return chi, dd, man


def ghi(thu_muc, chi, dd, man, hdr_chi=td.HDR_CHI_SO, hdr_dd=td.HDR_DU_DOAN, tu_dong_manifest=True, them=None):
    thu_muc.mkdir(parents=True, exist_ok=True)
    for p in thu_muc.iterdir():
        p.unlink()
    raw = {}
    for ten, hdr, rows in (("chi_so.csv", hdr_chi, chi), ("du_doan.csv", hdr_dd, dd)):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([hdr, *rows])
        raw[ten] = buf.getvalue().encode("utf-8")
        (thu_muc / ten).write_bytes(raw[ten])
    if tu_dong_manifest:
        man = {**man, "tep": {t: {"so_dong": len(rows), "sha256": hashlib.sha256(raw[t]).hexdigest()}
                              for t, rows in (("chi_so.csv", chi), ("du_doan.csv", dd))}}
    (thu_muc / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    for ten, noi_dung in (them or {}).items():
        (thu_muc / ten).write_bytes(noi_dung)
    return man


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--goi", required=True)
    ap.add_argument("--goi-2b", required=True)
    ap.add_argument("--html-fixture")
    args = ap.parse_args()

    a, _ = td.doc_goi(args.goi)
    nhan = td.nhan_oof(a)
    route_idx = {k: i for i, k in enumerate(sorted(a.segment_direction_id.unique()))}
    chi0, dd0, man0 = tao_fixture(nhan)
    i_f1 = next(i for i, r in enumerate(dd0) if r[3] == "1")
    ket_qua = []

    def ca(ten, ky_vong, sua=None, **kw):
        """ky_vong: None = phải nạp được; chuỗi = phải bị từ chối và thông báo chứa chuỗi này."""
        chi, dd, man = copy.deepcopy(chi0), copy.deepcopy(dd0), copy.deepcopy(man0)
        if sua:
            sua(chi, dd, man, kw)
        with tempfile.TemporaryDirectory() as tmp:
            thu_muc = Path(tmp) / "ml"
            man_ghi = ghi(thu_muc, chi, dd, man, **{k: v for k, v in kw.items() if k in ("hdr_chi", "hdr_dd", "tu_dong_manifest", "them")})
            if kw.get("sau_ghi"):
                kw["sau_ghi"](thu_muc, man_ghi)
            try:
                out = td.nap_ml(thu_muc, nhan, route_idx)
                loi = None
            except td.LoiML as e:
                out, loi = None, str(e)
        dat = (loi is None) if ky_vong is None else (loi is not None and ky_vong in loi)
        if dat and ky_vong is None and kw.get("kiem_out"):
            dat = kw["kiem_out"](out)
        ket_qua.append(dat)
        print(f"[{'ĐẠT' if dat else 'LỖI'}] {ten}: {'nạp được' if loi is None else 'từ chối — ' + loi}")

    def set_dd(i, col, v):
        return lambda chi, dd, man, kw: dd[i].__setitem__(td.HDR_DU_DOAN.index(col), v)

    def kiem_hop_le(out):
        mae = {sc: {m: sum(abs(p - y) for p, y in zip(out["oof"][sc][m]["p"], out["y"])) / len(out["y"]) for m in out["oof"][sc]} for sc in td.SCENARIOS}
        hai_kb_khac = all(abs(mae["t_minus_5"][m] - mae["t_minus_10"][m]) > 1e-3 for m in ("FX_B3", "FX_RIDGE"))
        return (out["co"] and len(out["khoa"]) == 3148 and set(out["oof"]["t_minus_5"]) == {"FX_B3", "FX_RIDGE"}
                and out["lech_max"] <= 1e-12 and hai_kb_khac)

    # chưa có ML
    with tempfile.TemporaryDirectory() as tmp:
        for ten, p in (("không có thư mục ML", Path(tmp) / "khong_co"), ("thư mục ML rỗng", Path(tmp))):
            dat = td.nap_ml(p, nhan, route_idx) == {"co": False}
            ket_qua.append(dat)
            print(f"[{'ĐẠT' if dat else 'LỖI'}] {ten}: trạng thái Đang chờ OOF")

    ca("bộ hợp lệ, cùng mô hình hai kịch bản sai số khác nhau", None, kiem_out=kiem_hop_le)
    ca("chênh chi_so 1e-8 vẫn trong ngưỡng 1e-6", None,
       lambda chi, dd, man, kw: chi[0].__setitem__(5, repr(float(chi[0][5]) + 1e-8)))
    ca("tap = validation (giả) trong du_doan", "chỉ nhận train_oof", set_dd(0, "tap", "validation"))
    ca("tap = test (giả) trong chi_so", "chỉ nhận train_oof", lambda chi, dd, man, kw: chi[0].__setitem__(1, "test"))
    ca("manifest nguồn validation", "manifest.nguon", lambda chi, dd, man, kw: man.__setitem__("nguon", "validation_oof"))
    ca("ngày giả ngoài train (2026-12-05)", "không thuộc ngày chấm", set_dd(0, "local_date", "2026-12-05"))
    ca("ngày train nhưng không được chấm (2026-11-20)", "không thuộc ngày chấm", set_dd(0, "local_date", "2026-11-20"))
    ca("sai fold (ngày fold 1 ghi fold 2)", "thuộc fold 1", set_dd(i_f1, "fold", "2"))
    ca("fold all trong du_doan", "fold 'all'", set_dd(0, "fold", "all"))
    ca("sai scenario", "scenario 't_minus_15'", set_dd(0, "scenario", "t_minus_15"))
    ca("scenario sai trong chi_so", "scenario 't-5'", lambda chi, dd, man, kw: chi[0].__setitem__(2, "t-5"))
    ca("trùng khóa dự báo", "trùng khóa", lambda chi, dd, man, kw: dd.append(list(dd[5])))
    ca("trùng khóa chỉ số", "trùng khóa", lambda chi, dd, man, kw: chi.append(list(chi[3])))
    ca("thiếu một dòng dự báo", "thiếu 1", lambda chi, dd, man, kw: dd.pop(7))
    ca("sai thứ tự cột du_doan", "sai header", hdr_dd=[*td.HDR_DU_DOAN[:8], "y_du_doan", "y_that", "is_fallback"])
    ca("tên cột cũ y_true/y_pred", "sai header", hdr_dd=[*td.HDR_DU_DOAN[:8], "y_true", "y_pred", "is_fallback"])
    ca("target_time khác t+15", "target_time", set_dd(0, "target_time", "16:10"))
    ca("time_slot ngoài 16:00–18:45", "time_slot", set_dd(0, "time_slot", "18:50"))
    ca("hướng không thuộc train", "không thuộc 12 hướng", set_dd(0, "segment_direction_id", "P_0000000000000000__A_TO_B"))
    ca("y_that khác nhãn train", "y_that khác CI train", lambda chi, dd, man, kw: dd[0].__setitem__(8, repr(float(dd[0][8]) + 0.01)))
    ca("dự báo NaN", "'nan'", set_dd(0, "y_du_doan", "nan"))
    ca("dự báo tràn số 1e999", "không hữu hạn", set_dd(0, "y_du_doan", "1e999"))
    ca("dự báo dùng dấu phẩy thập phân", "dấu chấm", set_dd(0, "y_du_doan", "0,25"))
    ca("is_fallback = 2", "is_fallback", set_dd(0, "is_fallback", "2"))
    ca("MAE chi_so lệch 1e-5", "tính lại", lambda chi, dd, man, kw: chi[0].__setitem__(5, repr(float(chi[0][5]) + 1e-5)))
    ca("mô hình có dự báo nhưng thiếu trong manifest", "manifest.mo_hinh", lambda chi, dd, man, kw: man["mo_hinh"].pop("FX_RIDGE"))
    ca("mô hình đủ phủ nhưng không có du_doan", "thiếu dự báo",
       lambda chi, dd, man, kw: dd.__setitem__(slice(None), [r for r in dd if r[0] != "FX_RIDGE"]))
    ca("tệp lạ trong thư mục ML", "phải chứa đúng", them={"du_doan_test.csv": b"x"})
    ca("hash sai: phát hiện trước khi đọc CSV", "SHA-256 của du_doan.csv",
       sau_ghi=lambda d, man: (d / "du_doan.csv").write_bytes(b"\xff\xfe khong phai utf8"))
    ca("số dòng khác manifest", "manifest ghi", sau_ghi=lambda d, man: (
        man["tep"]["chi_so.csv"].__setitem__("so_dong", 1), (d / "manifest.json").write_text(json.dumps(man), encoding="utf-8")))

    # dựng thật: bộ hợp lệ ra HTML, bộ sai phải dừng (mã thoát khác 0)
    with tempfile.TemporaryDirectory() as tmp:
        thu_muc = Path(tmp) / "ml"
        ghi(thu_muc, chi0, dd0, man0)
        out = args.html_fixture or str(Path(tmp) / "fixture.html")
        lenh = [sys.executable, str(td.HERE / "tao_dashboard.py"), "--goi", args.goi, "--goi-2b", args.goi_2b, "--ml-dir", str(thu_muc), "--out", out]
        p = subprocess.run(lenh, capture_output=True, text=True, encoding="utf-8")
        dat = p.returncode == 0 and "OOF: 3 mô hình" in p.stdout
        ket_qua.append(dat)
        print(f"[{'ĐẠT' if dat else 'LỖI'}] dựng HTML từ fixture hợp lệ: {p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr.strip()}")
        dd_sai = copy.deepcopy(dd0)
        dd_sai[0][1] = "test"
        ghi(thu_muc, chi0, dd_sai, man0)
        p = subprocess.run(lenh[:-1] + [str(Path(tmp) / "khong_duoc_tao.html")], capture_output=True, text=True, encoding="utf-8")
        dat = p.returncode != 0 and "Từ chối cả bộ OOF" in p.stderr and not (Path(tmp) / "khong_duoc_tao.html").exists()
        ket_qua.append(dat)
        print(f"[{'ĐẠT' if dat else 'LỖI'}] dựng với bộ có dòng test: dừng, không tạo HTML")

    print(f"\n{sum(ket_qua)}/{len(ket_qua)} ca đạt")
    sys.exit(0 if all(ket_qua) else 1)


if __name__ == "__main__":
    main()
