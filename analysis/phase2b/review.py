"""Descriptive diagnostics for any scope. No model fitting or input access."""
import pandas as pd

from .eda import METRICS, ROUTE, SLOT, DAY


def review_text(t, scope):
    lines = ["""
## 6. Độ đầy đủ theo phiên và thiên lệch chọn mẫu

Một phiên phân tích là **một ngày × một hướng**. Lọc riêng từng chỉ tiêu, giữ phiên có ít nhất
một giá trị hoặc đạt số mốc tối thiểu làm tròn lên. Tỷ lệ giữ đo trên số phép đo hợp lệ ban đầu.
Hạng thay đổi chỉ đếm các hướng còn lại có thứ hạng khác, kể cả do hướng khác rời mẫu.
Dưới 100%, các mốc vẫn có thể khác thành phần. Không thay kết quả chính bằng bất kỳ ngưỡng nào.

[Phân bố chính xác](tables/frequency.csv) · [Giữ theo hướng, ngày, loại ngày](tables/retention.csv)
· [Thành phần hai nhóm](tables/composition.csv) · [Ngưỡng](tables/thresholds.csv) · [Hạng](tables/threshold_ranks.csv)

![Phân bố phiên](figures/completeness.png)
![Tỷ lệ giữ](figures/retention.png)
![Độ nhạy](figures/thresholds.png)
"""]
    for field, _, unit in METRICS:
        retention = t["retention"].query("metric == @field")
        before = retention[retention.group == "overall"].iloc[0]
        kept = retention.query("group == 'route'").sort_values("kept_sessions", ascending=False)
        top = kept.head(2)
        removed = [scope.routes[k] for k in kept[kept.kept_sessions == 0].category]
        dates = retention.query("group == 'date' and kept_sessions == 0").category.tolist()
        types = retention[retention.group == "type"].set_index("category")
        cuts = t["thresholds"].query("metric == @field")
        cols = ["threshold","minimum","sessions","routes","days","valid","retained_pct","mean","peak",
                "changed_rank","dropped_routes"]
        lines.append(f"### {unit} · ngưỡng theo số mốc trong phiên\n")
        dist = t["frequency"].query("metric == @field and sessions > 0")
        lines.append("Phân bố (số mốc hợp lệ → số phiên) — " +
                     ", ".join(f"{r.valid_slots} → {r.sessions}" for r in dist.itertuples()) + ".\n")
        lines.append(cuts[cols].astype(object).fillna("—").to_markdown(index=False, floatfmt=".4f",
            headers=["Ngưỡng","Mốc","Phiên","Hướng","Ngày","n","Giữ %","TB","Đỉnh CI / đáy tốc độ","Đổi hạng","Rời mẫu"]))
        lines.append(f"""
Tại ngưỡng đủ mọi mốc, giữ {before.kept_sessions}/{before.sessions} phiên. Chỉ cần thiếu một mốc
là cả phiên bị loại, kể cả những phép đo hợp lệ còn lại. Mất {before.valid-before.kept_valid}/{before.valid}
phép đo hợp lệ ({before.removed_pct:.2f}%). Tỷ lệ thiếu hoặc không hợp lệ trên lưới ban đầu là
{100*(1-before.valid/(before.sessions*len(scope.slots))):.2f}%. Hai tỷ lệ dùng mẫu số khác nhau.

Hướng rời mẫu — {', '.join(removed) or 'không có'}. Ngày rời mẫu — {', '.join(dates) or 'không có'}.
""")
        if before.kept_sessions:
            lines.append(f"Hai hướng giữ nhiều phiên nhất ({', '.join(scope.routes[k] for k in top.category)}) "
                         f"chiếm {top.kept_sessions.sum()}/{before.kept_sessions} phiên còn lại. "
                         "Do đó cần đọc thay đổi trung bình cùng cơ cấu tuyến.\n")
            if "weekend" in types.index:
                a = types.loc["weekend"]
                lines.append(f"Tỷ trọng phiên cuối tuần từ {100*a.sessions/before.sessions:.2f}% "
                             f"thành {100*a.kept_sessions/before.kept_sessions:.2f}% "
                             f"({a.kept_sessions}/{before.kept_sessions}).\n")
        for a in t["composition"].query("metric == @field and group == 'overall'").itertuples():
            lines.append(f"- {'Giữ' if a.retained else 'Loại'} · quan sát được {a.valid}/{a.scheduled} khóa, "
                         f"trung bình {a.mean:.4f}, trung vị {a.median:.4f}, IQR {a.iqr:.4f}." if a.valid else
                         f"- {'Giữ' if a.retained else 'Loại'} · không có giá trị hợp lệ.")
        lines.append("")
    lines.append("""
Chỉ mô tả các giá trị quan sát được. Không suy ra phần bị thiếu hoặc cơ chế thiếu.
Chọn phiên đầy đủ có thể thay đổi so sánh vì thành phần mẫu thay đổi.

## 7. Tách giới hạn mẫu khỏi thay đổi trọng số mưa

[Hiệu mưa trừ khô](tables/weather_contrasts.csv) · [Số mẫu từng ô](tables/weather_support.csv)
· [Phân bố ngày theo ô](tables/weather_days.csv)

A dùng mọi dòng đủ điều kiện. B giữ các ô có cả mưa lẫn khô rồi gộp theo dòng riêng từng trạng thái.
C dùng trọng số bằng nhau giữa các ô. D dùng tổng số dòng hợp lệ của cả hai trạng thái trong ô làm
trọng số chung cho cả mưa lẫn khô. Mỗi ô là một hướng × mốc. Ngưỡng hai ngày mỗi trạng thái là
kiểm tra độ nhạy với ô ít dữ liệu. Số ô của A gồm cả những ô trên lưới không đóng góp.
""")
    for field, _, unit in METRICS:
        block = t["weather_contrasts"].query("metric == @field").reset_index(drop=True)
        lines.append(f"### {unit} · mưa trừ khô\n")
        cols = ["method","min_days","cells","wet_n","dry_n","wet_mean","dry_mean","difference"]
        lines.append(block[cols].astype(object).fillna("—").to_markdown(index=False, floatfmt=".5f",
                     headers=["Cách","Ngày tối thiểu","Ô","n mưa","n khô","TB mưa","TB khô","Hiệu"]))
        a,b,c,d = block.difference.iloc[:4]
        if pd.notna(c):
            lines.append(f"\nThay đổi khi giới hạn mẫu B − A là {b-a:+.5f}, khi chuẩn hóa đều C − B là "
                         f"{c-b:+.5f}. D so với C lệch {d-c:+.5f}. "
                         f"{'Đổi dấu' if b*c<0 else 'Không đổi dấu'} ở bước B → C.\n")
        for v in block[block.method == "C"].itertuples():
            if v.cells:
                lines.append(f"- Tối thiểu {v.min_days} ngày mỗi trạng thái · {v.cells}/{v.total_cells} ô, "
                             f"dương {v.positive_pct:.2f}%, âm {v.negative_pct:.2f}%, bằng 0 {v.zero_pct:.2f}%.")
            else:
                lines.append(f"- Không có ô đủ {v.min_days} ngày mỗi trạng thái.")
        lines.append("")
    lines.append("""
Sự khác nhau giữa các ô và thay đổi trọng số có thể làm lệch so sánh gộp.
Các ngày xuất hiện trong hai trạng thái vẫn khác nhau. Chưa thể tách ảnh hưởng riêng của mưa.

## 8. Thời điểm đỉnh theo ngày và độ nhạy phân vị

[Đỉnh theo ngày](tables/daily_peaks.csv) · [Phân vị và hạng](tables/quantiles.csv).
Mỗi ngày, lấy cực trị của trung bình theo hướng tại từng mốc, giữ tất cả mốc đồng hạng.
Một ngày có thể đóng góp cho nhiều mốc. So sánh với cực trị của trung bình gộp toàn phạm vi.
""")
    for field, _, unit in METRICS:
        peaks = t["daily_peaks"].query("metric == @field and is_peak")
        freq = peaks[SLOT].value_counts()
        if freq.empty:
            continue
        pool = t["thresholds"].query("metric == @field and threshold == 'any'").peak.iloc[0]
        modes = ", ".join(sorted(freq[freq == freq.max()].index))
        lines.append(f"- {unit} · mốc gộp {pool}. Thường gặp nhất theo ngày là {modes}, "
                     f"mỗi mốc {freq.max()}/{peaks[DAY].nunique()} ngày. "
                     f"Tần số tại cực trị gộp — {', '.join(f'{k} ({freq.get(k,0)})' for k in pool.split(', '))}.")
        q = t["quantiles"].query("metric == @field")
        focus = q[q.method == "linear"].sort_values("removed", ascending=False).iloc[0]
        if focus.removed:
            methods = q[q[ROUTE].eq(focus[ROUTE])]
            base = methods[methods.method == "original"].iloc[0]
            choices = methods[methods.method != "original"]
            lines.append(f"- {focus.direction} · Q1–Q3 {focus.q1:.5f}–{focus.q3:.5f}, rào "
                         f"{focus.lower:.5f}–{focus.upper:.5f}. Tuyến tính, lấy điểm dưới hoặc trên "
                         f"loại tạm từ {choices.removed.min()} đến {choices.removed.max()} phép đo trên {base.valid}. "
                         f"Với nội suy tuyến tính, hạng {base['rank']:g} → {focus['rank']:g}, cực trị hướng "
                         f"{base.peak} → {focus.peak}, cực trị chung {base.overall_peak} → {focus.overall_peak}.")
    if "geometry" in t:
        geometry = t["geometry"]
        lines.append("""
## 9. Độ nhạy của ghép hướng

[Bảng hình học](tables/geometry.csv). Đọc kinh độ trước vĩ độ (WGS84), chiếu EPSG:32648 theo mét.
Đối chiếu chiều dài đường gấp khúc với registry. Xét các cặp cùng tên, so hai đầu đảo và
khoảng cách Hausdorff rời rạc. Độ chồng lấn đo bằng tỷ lệ chiều dài mỗi đường nằm trong vùng đệm
của đường kia, không phải tỷ lệ dùng chung làn.
""")
        for radius, candidates in geometry.groupby("radius_m"):
            matches = candidates[candidates.matched]
            lines.append(f"- {radius} m · {len(matches)}/{len(candidates)} cặp ứng viên.")
            for p in matches.itertuples():
                lines.append(f"  - {p.road} `{p.a}` và `{p.b}`, dài {p.length_a:.2f} và {p.length_b:.2f} m, "
                             f"độ phủ vùng đệm {p.overlap_a_pct:.2f}% và {p.overlap_b_pct:.2f}%. "
                             f"Trạng thái hướng nguồn {p.source_a}/{p.source_b}, hướng pháp lý {p.legal_a}/{p.legal_b}.")
        lines.append("\nĐoạn song song gần nhau vẫn có thể khác chức năng. Chưa xác nhận hướng lưu thông thực địa.")
    return "\n".join(lines)+"\n"
