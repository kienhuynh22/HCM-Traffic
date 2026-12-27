"""Phát hiện EDA đã duyệt (Phase 5A/5B) cho panel cố định của Dynamic Dashboard (thư viện chuẩn).

Đọc gói nội dung `phase5_Loc_research_content_v1.zip` (ngoài Git, đã ghim SHA-256 trong PHASE_5.md), kiểm SHA256SUMS
rồi lấy nguyên giá trị từ các bảng tổng hợp 5A/5B. Không tính thống kê mới, không bootstrap, không suy luận:
chỉ định dạng số (dấu phẩy thập phân) và một phép trừ/đếm để tái hiện đúng con số đã công bố (7.720 = 9.940 − 2.220;
808 cặp = tổng count CI của pair_days; 23/24 ngày = days_top3). Mỗi dòng ghi bảng nguồn.
Thiếu bảng, thiếu dòng hoặc lệch với research_kpis.json → từ chối cả panel (ghi "chờ Kiên"), không tự sửa.
"""
from __future__ import annotations

import csv
import io
import math

import hop_dong as hd

NOI_DUNG_SHA256 = "c0e25a0fd61f8fe7177b182e5ec2b9bc156ba378c1988fba3592727aadcca49d"
D430 = "P_d430b5182ed20151__A_TO_B"


def _bang(files: dict[str, bytes], ten: str) -> list[dict]:
    n = f"tables/{ten}.csv"
    if n not in files:
        raise hd.LoiHopDong(f"gói nội dung thiếu {n}")
    return list(csv.DictReader(io.StringIO(files[n].decode("utf-8-sig"))))


def _mot(rows: list[dict], ten: str, **dk) -> dict:
    kq = [r for r in rows if all(r.get(k) == v for k, v in dk.items())]
    if len(kq) != 1:
        raise hd.LoiHopDong(f"{ten}: cần đúng 1 dòng {dk}, có {len(kq)}")
    return kq[0]


def _f(r: dict, c: str) -> float:
    v = float(r[c])
    if not math.isfinite(v):
        raise hd.LoiHopDong(f"giá trị {c} không hữu hạn")
    return v


def vn(x: float, d: int, dau: bool = False) -> str:
    """Định dạng kiểu Việt Nam: 1.234,56; dấu trừ U+2212; dau = True thì ghi + cho số dương."""
    s = f"{abs(x):,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return ("−" if x < 0 and float(s.replace(".", "").replace(",", ".")) != 0 else "+" if dau and x > 0 else "") + s


def _kh(lo: float, hi: float, d: int, pct: bool = False) -> str:
    u = "%" if pct else ""
    return f"[{vn(lo, d)}{u}; {vn(hi, d)}{u}]"


def doc_phat_hien(files: dict[str, bytes], kpis: dict) -> dict:
    """files: gói nội dung đã qua SHA256SUMS. kpis: research_kpis.json đã kiểm (để đối chiếu chéo)."""
    I = _mot(_bang(files, "5A/integrity"), "5A/integrity", partition="full24")
    ret = _bang(files, "5B/retention")
    rA, rC = _mot(ret, "retention", metric="CI", sample="A"), _mot(ret, "retention", metric="CI", sample="C")
    sA, sC = _mot(ret, "retention", metric="Speed", sample="A"), _mot(ret, "retention", metric="Speed", sample="C")
    eff = _bang(files, "5B/effects")
    e = lambda m, k: _mot(eff, "effects", metric=m, estimate=k)  # noqa: E731
    pk = _bang(files, "5A/peak")
    pci, psp = _mot(pk, "peak", metric="CI"), _mot(pk, "peak", metric="Speed")
    w15 = _bang(files, "5A/window15")
    wmax = max(w15, key=lambda r: _f(r, "CI_daily"))
    rkall = [r for r in _bang(files, "5B/ranking") if r["metric"] == "CI"]
    rk = _mot(rkall, "ranking", metric="CI", route=D430)
    nhan = {r["segment_direction_id"]: r["label"].removeprefix("Đường ") for r in _bang(files, "5A/routes")}
    if sorted(int(r["rank"]) for r in rkall) != list(range(1, 13)) or {r["route"] for r in rkall} - set(nhan):
        raise hd.LoiHopDong("5B/ranking: cần đúng 12 hướng CI, hạng 1–12, nhãn có trong 5A/routes")
    xep = " · ".join(f"{r['rank']}. {nhan[r['route']]} {vn(_f(r, 'mean'), 3)} ({r['days_top3']}/24)"
                     for r in sorted(rkall, key=lambda r: int(r["rank"])))
    pairs = sum(int(r["count"]) for r in _bang(files, "5B/pair_days") if r["metric"] == "CI")
    cor = _bang(files, "5B/correlations")
    cs, rc = _mot(cor, "correlations", first="CI", second="Speed", group="all"), _mot(cor, "correlations", first="Rain", second="CI", group="all")
    inf = _mot(_bang(files, "5B/infra"), "infra", omit="none", first="signals_km", second="CI_daily", group="all")
    lag = _mot(_bang(files, "5B/lags"), "lags", route="all", lag_minutes="30")
    lad = _mot(_bang(files, "5B/lag_adjusted"), "lag_adjusted", route="all", lag_minutes="30")

    # Đối chiếu chéo với bảng cố định đã nhúng: lệch nguồn thì dừng, chờ Kiên xử lý.
    kw = {(r["metric"], r["estimate"]): r for r in kpis["effects"]}
    for m, k in (("CI", "week"), ("Speed", "week"), ("CI", "paired"), ("CI", "rain_cell")):
        if abs(kw[(m, k)]["point"] - _f(e(m, k), "point")) > 1e-9:
            raise hd.LoiHopDong(f"lệch nguồn {m}/{k}: research_kpis khác 5B/effects (chờ Kiên)")
    kp = {r["metric"]: r for r in kpis["peak"]}
    if kp["CI"]["time_slot"] != pci["time_slot"] or int(I["N"]) != kpis["keys"]:
        raise hd.LoiHopDong("lệch nguồn đỉnh CI hoặc số khóa giữa research_kpis và 5A (chờ Kiên)")

    chung, giu = int(I["valid_all_metrics"]), int(rC["n"])
    if int(sC["n"]) != giu:
        raise hd.LoiHopDong("retention: mẫu C của CI và tốc độ phải cùng số khóa")
    wp, sp = e("CI", "week_pct"), e("Speed", "week_pct")
    rp, rcl = e("CI", "rain_pool"), e("CI", "rain_cell")
    nhom = [
        {"ten": "1 · Phạm vi, dữ liệu thiếu và mặt nạ", "dong": [
            ["Mặt nạ hợp lệ riêng từng biến",
             f"CI {vn(int(I['valid_ci']), 0)} · tốc độ {vn(int(I['valid_speed']), 0)} · thời tiết {vn(int(I['valid_weather']), 0)} "
             f"trên {vn(int(I['N']), 0)} khóa; đủ cả ba {vn(chung, 0)}",
             "Mỗi biến chỉ dùng các khóa hợp lệ của chính nó.", "5A/integrity"],
            ["Lọc đủ phiên (đủ 37 mốc cả ba chỉ tiêu)",
             f"loại {vn(chung - giu, 0)}/{vn(chung, 0)} khóa chung, còn {vn(giu, 0)} khóa từ {rC['sessions']}/{rA['sessions']} hướng-ngày",
             "Không dùng làm mẫu chính.", "5A/integrity, 5B/retention"],
            ["Lọc đủ phiên làm lệch mẫu",
             f"CI trung bình {vn(_f(rA, 'pooled'), 5)} → {vn(_f(rC, 'pooled'), 5)}; tốc độ {vn(_f(sA, 'pooled'), 3)} → "
             f"{vn(_f(sC, 'pooled'), 3)} km/h; hiệu cuối tuần CI {vn(_f(rA, 'day_gap'), 5)} → {vn(_f(rC, 'day_gap'), 5)}, "
             f"tốc độ {vn(_f(sA, 'day_gap'), 3, True)} → {vn(_f(sC, 'day_gap'), 3, True)} km/h theo ngày ({vn(_f(sC, 'pool_gap'), 3, True)} khi gộp)",
             "Lọc phiên đủ làm thay đổi thành phần mẫu.", "5B/retention"],
        ]},
        {"ten": "2 · Thời gian và hướng tuyến", "dong": [
            ["Đỉnh của đường trung bình cân bằng ngày",
             f"CI cao nhất {pci['time_slot']} ({vn(_f(pci, 'value'), 5)}); tốc độ thấp nhất {psp['time_slot']} ({vn(_f(psp, 'value'), 3)} km/h)",
             "Đỉnh của từng ngày lệch nhau quanh mốc này.", "5A/peak"],
            ["Cửa sổ 15 phút có CI cao nhất",
             f"[{wmax['time_slot']}; {wmax['end_exclusive']}) · CI {vn(_f(wmax, 'CI_daily'), 5)}", "Trung bình cân bằng ngày.", "5A/window15"],
            [f"{nhan.get(D430, D430)}",
             f"top 3 CI trong {rk['days_top3']}/24 ngày; CI trung bình theo ngày {vn(_f(rk, 'mean'), 5)}, hạng {rk['rank']}",
             "Thứ hạng trong mẫu 12 hướng.", "5B/ranking"],
            ["Xếp hạng 12 hướng theo CI trung bình theo ngày (số ngày thuộc top 3)", xep,
             "Mỗi ngày có cùng trọng số.", "5B/ranking, 5A/routes"],
            ["Hai chiều Nguyễn Oanh (1166 − 9f53)",
             f"CI {vn(_f(e('CI', 'paired'), 'point'), 5, True)} {_kh(_f(e('CI', 'paired'), 'low'), _f(e('CI', 'paired'), 'high'), 5)} "
             f"trên {vn(pairs, 0)} cặp cùng ngày, cùng mốc",
             "Trung bình đều 24 ngày.", "5B/effects, pair_days"],
        ]},
        {"ten": "3 · Cuối tuần và mưa", "dong": [
            ["Cuối tuần so với ngày thường (mẫu chính)",
             f"CI {vn(_f(wp, 'point'), 2)}% {_kh(_f(wp, 'low'), _f(wp, 'high'), 2, True)}; tốc độ {vn(_f(sp, 'point'), 2, True)}% "
             f"{_kh(_f(sp, 'low'), _f(sp, 'high'), 2, True)}",
             "Khoảng 95% từ bootstrap theo ngày.", "5B/effects"],
            ["Bỏ lần lượt từng ngày",
             f"hiệu CI trong {_kh(_f(e('CI', 'week'), 'loo_min'), _f(e('CI', 'week'), 'loo_max'), 5)}, giữ dấu "
             f"{e('CI', 'week')['same_sign']}/24 lần",
             "Kiểm tra độ ổn định của hiệu cuối tuần.", "5B/effects"],
            ["Mưa − khô, CI",
             f"gộp {vn(_f(rp, 'point'), 5)} {_kh(_f(rp, 'low'), _f(rp, 'high'), 5)} → cân bằng ô hướng × giờ "
             f"{vn(_f(rcl, 'point'), 5)} {_kh(_f(rcl, 'low'), _f(rcl, 'high'), 5)} (khoảng chứa 0)",
             "Mưa dồn vào đầu phiên và cuối tuần, nên không suy ra mưa làm giảm ùn tắc.", "5B/effects"],
            ["Mưa − khô, tốc độ",
             f"gộp {vn(_f(e('Speed', 'rain_pool'), 'point'), 3, True)} → cân bằng ô {vn(_f(e('Speed', 'rain_cell'), 'point'), 3, True)} km/h",
             "Kết quả phụ thuộc cách tổng hợp.", "5B/effects"],
        ]},
        {"ten": "4 · Tương quan và phụ thuộc (thăm dò)", "dong": [
            ["CI và tốc độ cùng khóa",
             f"Pearson {vn(_f(cs, 'pearson'), 3)}, Spearman {vn(_f(cs, 'spearman'), 3)} (n {vn(int(cs['n']), 0)})",
             "Hai chỉ số cùng tính từ một nguồn giao thông.", "5B/correlations"],
            ["Lượng mưa và CI",
             f"Pearson {vn(_f(rc, 'pearson'), 3)}, Spearman {vn(_f(rc, 'spearman'), 3)} (n {vn(int(rc['n']), 0)})",
             "Gần như không có liên hệ.", "5B/correlations"],
            ["Mật độ đèn tín hiệu/km và CI theo ngày",
             f"Pearson {vn(_f(inf, 'pearson'), 3)}, Spearman {vn(_f(inf, 'spearman'), 3)} trên {inf['n']} hướng, {inf['roads']} đường",
             "Chỉ có 12 điểm, mang tính thăm dò.", "5B/infra"],
            ["CI cách nhau 30 phút trong phiên",
             f"Pearson gộp {vn(_f(lag, 'pearson'), 3)} trên {vn(int(lag['n']), 0)} cặp → {vn(_f(lad, 'centered'), 3)} sau khi loại nhịp giờ "
             "và trừ mức nền từng phiên",
             "Mức nền từng phiên và nhịp theo giờ tạo phần lớn tương quan.", "5B/lags, lag_adjusted"],
        ]},
    ]
    return {"fixed": True, "nguon": "phase5_Loc_research_content_v1 · bảng 5A/5B đã duyệt", "nhom": nhom}
