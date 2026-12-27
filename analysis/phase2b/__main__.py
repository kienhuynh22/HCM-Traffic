"""Offline Phase 2B. No option to select another partition."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from .train import ROOT, FILE, PIN, load_train, read_observations, audit_kpis
from .eda import compute_eda, ROUTE, SPEED
from .report import render_outputs, fmt
from ..phase2a.schema import check, sha


def notes(result, scope, audit):
    tables = result["tables"]
    block = tables["iqr"]
    text = ["\n## 10. Đối chiếu nhận xét sơ bộ · chỉ train\n",
            "Nhận xét sơ bộ trên các ngày thu hiện có, chưa đại diện toàn kỳ. Dùng hướng dịch chuyển từ hai đầu hình học. Điện Biên Phủ c115 đi về Đông Bắc "
            "(kinh độ và vĩ độ cùng tăng). Không gán nhận xét này cho đoạn 0bad. "
            "Kiểm tra cặp ngược chiều theo cùng tên đường, cách hai đầu đảo chiều và khoảng cách "
            "Hausdorff đều không quá 50 m trong UTM 48N. Đây là tiêu chí hình học gần đúng. "
            "Xem số đo trong manifest.\n"]
    for row in tables["slot"].itertuples():
        if row.time_slot in ("16:00", "17:45", "17:50", "17:55"):
            text.append(f"- {row.time_slot} · {row.unit} trung bình {fmt(row.mean)}, "
                        f"{row.valid}/{row.scheduled} phép đo trên {row.days_valid} ngày.")
    for row in audit["geometry"]:
        if row["matched"] and row["radius_m"] == 50:
            text.append(f"- {scope.routes[row['a']]} ↔ {scope.routes[row['b']]} · hai đầu đảo cách "
                        f"{row['start_end_m']:.1f} và {row['end_start_m']:.1f} m, Hausdorff {row['hausdorff_m']:.1f} m.")
    for prefix, name in [("d430","Trương Định"), ("c115","Điện Biên Phủ"),
                         ("3360","Quang Trung"), ("5670","Phan Văn Hớn")]:
        selected = block[block[ROUTE].str.startswith("P_"+prefix)]
        check(len(selected) == 2 and selected.direction.str.contains(name).all(), name)
        for r in selected.itertuples():
            rank = r.rank_high if r.metric == "ci" else r.rank_low
            order = "giảm" if r.metric == "ci" else "tăng"
            text.append(f"- {r.direction} · {r.unit} {fmt(r.mean)} ({r.valid}/{r.scheduled}), "
                        f"hạng {rank:g} theo thứ tự {order}. Khi bỏ tạm {r.valid-r.after_valid} ứng viên, "
                        f"mean {fmt(r.after_mean)}, median {fmt(r.median)} → {fmt(r.after_median)}.")
    gap = tables["by_type"].query("metric == @SPEED").weekend_minus_weekday.iloc[0]
    text.append(f"\nSo với nhận xét sơ bộ +1,1 km/h cuối tuần, chênh cân bằng ngày là {gap:+.4f} km/h "
                f"(lệch {gap-1.1:+.4f} km/h). Trung bình dòng đặt trọng số lớn hơn lên ngày có nhiều phép đo. "
                "Chỉ đối chiếu trên phạm vi hiện tại, không tái dựng mẫu cũ.\n")
    ml = ["# Ghi chú cho Hiển · train · "+scope.version+"\n"]
    for row in tables["overall"].itertuples():
        ml.append(f"- {row.unit} thiếu hoặc không đạt {row.scheduled-row.valid}/{row.scheduled} "
                  f"({row.valid_pct:.2f}% hợp lệ).")
    w = result["weather"]
    ml.append(f"""
Chọn cờ của nhãn tại đúng thời điểm nhãn. Không dùng chỉ số thô hoặc cờ QC làm biến dự báo.
Ghép bằng giờ lịch và hướng, không dịch dòng sau lọc. Không bắc cầu qua ngày 23/11
hoặc bù mốc lỡ 16:00 ngày 26/11. Kiểm tra số mẫu theo mốc tại [bảng giờ](../tables/slot.csv).

Có {w['windows']} cửa sổ thời gian mưa, {w['multi_slot']} lặp giữa các mốc.
Không cộng lượng mưa lặp. Giờ hiệu lực không chứng minh thời điểm nhận. Xác minh giờ khả dụng trước khi nối.
Giữ nguyên nhóm ngày trong mỗi fold thời gian. Không dùng các bảng EDA hay ngưỡng toàn train làm feature.
""")
    return "\n".join(text), "\n".join(ml)


def main():
    check(len(sys.argv) == 1, "No arguments allowed")
    df, scope, audit = load_train()
    audit.update(command="python -B -m analysis.phase2b", owner="Huỳnh Chí Kiên",
                 purpose="DS111 · descriptive train EDA", input=FILE.relative_to(ROOT).as_posix())
    result = compute_eda(df, scope)
    audit["controls"] = audit_kpis(df, result["tables"]["dashboard"])
    result["tables"]["geometry"] = pd.DataFrame(audit["geometry"]).assign(scope_id=scope.scope_id)
    extra, ml = notes(result, scope, audit)
    output = ROOT/"reports/phase2b"
    check(output.resolve() == output, "redirected reports")
    with TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp)/"phase2b"
        render_outputs(result, scope, stage, audit, extra, ml)
        check(sha(read_observations(FILE, "train")) == PIN, "source changed")
        if output.exists():
            check({p.relative_to(stage) for p in stage.rglob("*") if p.is_file()} ==
                  {p.relative_to(output) for p in output.rglob("*") if p.is_file()}, "Unexpected file list")
            for p in stage.rglob("*"):
                if p.is_file():
                    dest = output/p.relative_to(stage)
                    check(dest.resolve() == dest and dest.is_file() and p.read_bytes() == dest.read_bytes(),
                          f"Different output {dest}, preserve and version before publishing")
        else:
            stage.rename(output)
    print(scope.scope_id, result["rows"], audit["controls"], output)


if __name__ == "__main__":
    main()
