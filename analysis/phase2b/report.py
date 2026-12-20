"""Shared renderer for validated, aggregated scopes only."""
import hashlib
import json
from pathlib import Path
import platform

import matplotlib
import numpy as np
import pandas as pd

from .eda import METRICS, DAY, ROUTE, TYPE
from .figures import render_figures
from .review import review_text


def fmt(v):
    return "—" if pd.isna(v) else f"{v:.4f}"


def describe(result, scope):
    t = result["tables"]
    w = result["weather"]
    count = result["types"]
    gaps = sorted(set(scope.calendar)-set(scope.days))
    heading = f"{scope.label} · {len(scope.days)} ngày · {min(scope.days)} – {max(scope.days)}"
    sections = [f"""# DS111 · EDA · {heading}

**EDA sơ bộ chỉ áp dụng cho {scope.label}** (`{scope.version}`), {result['rows']} khóa theo lịch trên
{len(scope.routes)} hướng, {len(scope.slots)} mốc mỗi phiên, giờ {scope.timezone}.
Ngày vắng ngoài mẫu số ngày thu — {', '.join(gaps) or 'không có'}.
Mốc bị lỡ vẫn có khóa. Giữ số 0 thật và các ứng viên IQR. Không bù giá trị thiếu.
CI và tốc độ có mẫu số riêng theo valid_ci và valid_speed. Tỷ lệ hợp lệ tính trên khóa đã chọn.
CI không có đơn vị, tốc độ tính bằng km/h. Trung bình theo dòng không trọng số chiều dài giữa các hướng.

[Toàn phạm vi](tables/overall.csv) · [Đối chiếu KPI](handoff/dashboard.csv) · [Manifest](manifest.json)

## 1. Trong phiên, các cực trị xuất hiện lúc nào?

[Theo mốc](tables/slot.csv) · [Theo hướng và mốc](tables/route_slot.csv) · [Độ nhạy](tables/sensitivity.csv)
· [Các mốc theo kịch bản](tables/scenario_slots.csv)

![Diễn biến](figures/profile.png)
![Ma trận hướng và giờ](figures/heatmap.png)

Tìm cực trị độc lập trên trung bình từng mốc. Nếu đồng hạng, nêu mốc đầu tiên.
Chênh lệch gốc là giá trị cao nhất trừ thấp nhất. Khi ghép cặp, giữ thứ tự hai mốc gốc.
"""]
    for metric, _, unit in METRICS:
        cases = t["sensitivity"].query("metric == @metric").set_index("scenario")
        main = cases.loc["main"]
        if main.status != "ok":
            sections.append(f"- {unit} thiếu toàn bộ phép đo.")
            continue
        sections.append(f"- **{unit}** · Trung bình {fmt(main['mean'])} ({main.valid}/{main.scheduled}). "
                        f"Cao nhất {main.high_slot} ở {fmt(main.high_mean)} ({int(main.high_n)}/{len(scope.days)*len(scope.routes)}), "
                        f"thấp nhất {main.low_slot} ở {fmt(main.low_mean)} ({int(main.low_n)}/{len(scope.days)*len(scope.routes)}). "
                        f"Chênh {fmt(main.spread)}.")
        for k, name in [("without_open", f"Bỏ {scope.slots[0]}"),
                        ("common_all", "Cùng ngày–hướng đủ mọi mốc"),
                        ("common_extremes", "Chỉ ghép hai mốc cực trị gốc")]:
            a = cases.loc[k]
            if a.status != "ok" or (k == "common_extremes" and a.paired_slots != 2):
                sections.append(f"  - {name} — không đủ cặp để so sánh.")
                continue
            if k == "common_extremes":
                sections.append(f"  - {name} — {int(a.high_n)}/{int(a.pairs_available)} cặp, "
                                f"chênh {fmt(a.original_contrast)} so với {fmt(main.spread)}.")
            else:
                same = a.high_slot == main.high_slot and a.low_slot == main.low_slot
                sections.append(f"  - {name} — còn {a.valid} phép đo, giảm {a.lost_valid}. "
                                f"Cao/thấp tại {a.high_slot}/{a.low_slot}, chênh {fmt(a.spread)} "
                                f"({'giữ nguyên hai mốc' if same else 'thay đổi mốc cực trị'}).")
    sections.append("""
Giao đủ mọi mốc thay đổi thành phần hướng và ngày, có thể ưu tiên các tuyến ít thiếu dữ liệu.
Không dùng giao này thay mẫu chính.

## 2. Mức độ khác biệt theo hướng

[Xếp hạng và phân tán](tables/route.csv) · [Hạng theo kịch bản](tables/scenario_routes.csv)

![Theo hướng](figures/directions.png)

Nhãn rút gọn trên hình chỉ để đọc. Đối chiếu bằng segment_direction_id đầy đủ trong bảng.
""")
    for row in t["route"].itertuples():
        if (row.rank_high if row.metric == "ci" else row.rank_low) == 1:
            sections.append(f"- {row.direction} · {row.unit} {'cao' if row.metric == 'ci' else 'thấp'} nhất "
                            f"{fmt(row.mean)}, Q1–Q3 {fmt(row.q1)}–{fmt(row.q3)} ({row.valid}/{row.scheduled}).")
            other = t["scenario_routes"]
            comparator = "rank_high" if row.metric == "ci" else "rank_low"
            for case, caption in [("without_open", "Bỏ mốc đầu"), ("common_all", "Giao đủ mọi mốc")]:
                subset = other[(other.metric == row.metric) & (other.scenario == case)]
                position = subset.loc[subset[ROUTE].eq(row.segment_direction_id), comparator].dropna()
                status = (f"hạng {position.iloc[0]:g}/{subset[comparator].count()}"
                          if len(position) else "không đủ dữ liệu")
                sections.append(f"  - {caption} — {status}.")
    if "paired" in t:
        sections.append("\n[So sánh cặp ứng viên hình học](tables/paired.csv) chỉ trên cùng ngày và đúng mốc có đủ cả hai hướng.\n")
        for a in t["paired"].itertuples():
            sections.append(f"- {scope.routes[a.a]} trừ {scope.routes[a.b]} · {fmt(a.mean)} {a.unit}, "
                            f"{a.valid}/{a.scheduled} cặp trong {a.days_valid} ngày.")
    else:
        sections.append("Không có cặp ứng viên để so sánh.")
    sections.append(f"""
## 3. Chênh lệch cuối tuần trừ ngày thường

[Điểm từng ngày](tables/daily.csv) · [Theo loại ngày](tables/by_type.csv) · [Ngày × hướng](tables/route_day.csv)
· [Chênh lệch từng hướng](tables/route_type.csv)

![Ngày thu](figures/daily.png)

{count.get('weekday',0)} ngày thường và {count.get('weekend',0)} ngày cuối tuần.
Số thứ Hai có phiên là {sum(pd.Timestamp(v).weekday()==0 for v in scope.days)}.
Tính trung bình các dòng hợp lệ trong ngày trên các hướng và mốc được chọn, sau đó lấy trung bình đều
các ngày có phép đo. Theo hướng thì giữ cố định hướng trước khi tính.
""")
    for metric, _, unit in METRICS:
        group = t["by_type"].query("metric == @metric").set_index(TYPE)
        if not {"weekday", "weekend"} <= set(group.index):
            sections.append(f"- {unit} không đủ loại ngày.")
            continue
        a, b = group.loc["weekday"], group.loc["weekend"]
        gaps = t["route_type"].query("metric == @metric and day_type == 'weekday'").weekend_minus_weekday
        sections.append(f"- {unit} · Ngày thường {fmt(a.day_equal_mean)} ({a.valid}/{a.scheduled}, {a.days_valid} ngày), "
                        f"cuối tuần {fmt(b.day_equal_mean)} ({b.valid}/{b.scheduled}, {b.days_valid} ngày). "
                        f"Chênh đều ngày {fmt(a.weekend_minus_weekday)}, theo dòng {fmt(b['mean']-a['mean'])}. "
                        f"Chênh đều ngày theo hướng từ {fmt(gaps.min())} đến {fmt(gaps.max())}.")
    sections.append(f"""
## 4. Mưa và giao thông

[Nhóm mưa](tables/rain.csv) · [Cùng hướng và giờ](tables/rain_cells.csv)

![Chênh lệch mưa](figures/rain.png)

Trong {w['rows']}/{result['rows']} dòng valid_weather trên {w['days']} ngày, có {w['windows']} cặp thời gian
bắt đầu–kết thúc khác nhau (độ dài {", ".join(format(v,"g") for v in w["seconds"])} giây). Có {w['multi_slot']} cửa sổ xuất hiện
ở nhiều mốc và {w['multi_route']} trên nhiều hướng. Trong {w['route_windows']} tổ hợp hướng–cửa sổ,
{w['repeated']} lặp, {w['inconsistent']} có lượng mưa thay đổi trong cùng tổ hợp.
Có {w['mixed']} cửa sổ có cả nơi mưa lẫn nơi khô nên không cộng số cửa sổ của hai nhóm.

Open-Meteo current đo lượng giáng thủy (mm) trong cửa sổ kết thúc tại weather_valid_at.
Kế hoạch thu dùng URL và tham số gồm điểm yêu cầu theo đoạn để nhận diện tài nguyên.
Bảng không có resource_id thời tiết hoặc ID ô lưới trả về. Số cửa sổ thời gian không phải số trận mưa độc lập.
Không cộng lượng mưa theo dòng. Mẫu số theo nhóm là khóa có thời tiết hợp lệ trong nhóm đó.
Mỗi dòng giao thông có trọng số bằng nhau trong so sánh thô. So sánh ghép tính chênh lệch mưa trừ khô
trong từng ô hướng × mốc đủ hai trạng thái, sau đó cho mỗi ô một trọng số bằng nhau.
""")
    for metric, _, unit in METRICS:
        group = t["rain"].query("metric == @metric").set_index("rain")
        if len(group) != 2:
            sections.append(f"- {unit} không đủ hai nhóm.")
            continue
        a, b = group.loc["wet"], group.loc["dry"]
        note = ("không đủ ô" if pd.isna(a.matched_gap) else
                "đổi dấu" if a.raw_gap*a.matched_gap < 0 else "không đổi dấu")
        sections.append(f"- {unit} · Mưa > 0 mm {fmt(a['mean'])} ({a.valid}/{a.scheduled}, {a.days_valid} ngày, "
                        f"{a.time_windows} cửa sổ), khô = 0 mm {fmt(b['mean'])} ({b.valid}/{b.scheduled}, "
                        f"{b.days_valid} ngày, {b.time_windows} cửa sổ). Hiệu thô {fmt(a.raw_gap)}, "
                        f"ghép {int(a.cells) if pd.notna(a.cells) else 0} ô {fmt(a.matched_gap)} ({note}).")
    sections.append("""
Phép ghép thay đổi cả tập ô lẫn trọng số. Nó không cân bằng các ngày hay kiểm soát các yếu tố khác.

## 5. Độ nhạy với ứng viên IQR

[Bảng trước và sau](tables/iqr.csv). Tính Q1 và Q3 trên các dòng hợp lệ của từng hướng trong chính phạm vi báo cáo.
Chỉ tạm bỏ điểm ngoài hàng rào 1,5 IQR trong phép so phụ. Khi n < 4 hoặc IQR bằng 0 thì không gắn cờ.
""")
    for metric, _, unit in METRICS:
        g = t["iqr"].query("metric == @metric and state == 'ok'")
        if not g.empty:
            a = g.loc[(g.valid-g.after_valid).idxmax()]
            sections.append(f"- {unit} · Nhiều ứng viên nhất tại {a.direction}. Số hợp lệ còn {a.after_valid}/{a.valid}, "
                            f"mean {fmt(a['mean'])} → {fmt(a.after_mean)}, median {fmt(a['median'])} → {fmt(a.after_median)}.")
    sections.append("""
### Giới hạn

Đây là thống kê mô tả trên mẫu hướng chọn có chủ đích sau kiểm toán. Các dòng lặp theo ngày, tuyến và thời tiết,
không độc lập. Độ phủ không đồng đều có thể làm thay đổi so sánh. Không suy rộng toàn TP.HCM,
không kết luận ý nghĩa thống kê hay tác động nhân quả của mưa. Không dùng thống kê toàn phạm vi làm biến dự báo.
""")
    return "\n".join(sections)


def render_outputs(result, scope, output_dir, audit, extra="", ml=None):
    dest = Path(output_dir)
    dest.mkdir(parents=True, exist_ok=False)
    for part in ("tables", "handoff"):
        (dest/part).mkdir()
    for name, table in result["tables"].items():
        path = dest/("handoff" if name == "dashboard" else "tables")/(name+".csv")
        table.to_csv(path, encoding="utf-8-sig", index=False, lineterminator="\n")
    render_figures(result, scope, dest/"figures")
    (dest/"eda_report.md").write_text(describe(result, scope)+review_text(result["tables"], scope)+extra,
                                      encoding="utf8", newline="\n")
    kpi = result["tables"]["dashboard"]
    example = kpi[kpi.level.eq("example")]
    sample = kpi[kpi.level.isin(["overall","example"]) |
                 (kpi.level.eq("route") & kpi[ROUTE].isin(example[ROUTE]))]
    note = f"""# Đối chiếu KPI · {scope.label} · {scope.version}

Dùng [dashboard.csv](dashboard.csv), chọn đúng một level. Không cộng các cấp.
overall là khi bỏ lọc, route theo mã hướng, daily theo ngày, slot theo giờ, example là giao ngày × hướng.
Sau lọc, scheduled đếm khóa, valid đếm cờ đúng riêng valid_ci hoặc valid_speed.
valid_pct = 100 × valid / scheduled. mean là tổng giá trị hợp lệ chia valid, để trống khi valid bằng 0.
days_valid đếm ngày đóng góp. Cột day_equal_mean cân bằng theo ngày.

{sample[['level',DAY,ROUTE,'unit','scheduled','valid','valid_pct','mean']].fillna('—').to_markdown(index=False, floatfmt='.8f')}
"""
    (dest/"handoff/README.md").write_text(note, encoding="utf8", newline="\n")
    if ml:
        (dest/"handoff/ML.md").write_text(ml, encoding="utf8", newline="\n")
    files = {p.relative_to(dest).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(dest.rglob("*")) if p.is_file()}
    metadata = dict(scope_id=scope.scope_id, version=scope.version, label=scope.label,
                    timezone=scope.timezone, days=scope.days, slots=scope.slots, directions=scope.routes,
                    expected_days=len(scope.days), actual_days=result["days"], day_types=result["types"],
                    rows=result["rows"], weather=result["weather"], outputs=files,
                    python=platform.python_version(), pandas=pd.__version__, matplotlib=matplotlib.__version__,
                    numpy=np.__version__, rules="valid_ci, valid_speed separately. Rain intersects valid_weather. "
                    "mean per valid row, day_equal_mean per contributing date. IQR per scope and route.",
                    **audit)
    (dest/"manifest.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False, sort_keys=True)+"\n",
                                      encoding="utf8", newline="\n")
