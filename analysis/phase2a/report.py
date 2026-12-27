"""Build Markdown strictly from the validated train run."""
from .schema import ROUTE, GAP, DATES, SLOTS, VERSION
from .quality import SPEED, RAIN, METRICS


def markdown(raw, x, routes, status, masks, tables, counts):
    n = len(raw)
    days = raw.local_date.nunique()
    daily = len(routes)*len(SLOTS)
    speed, ci, weather, complete = [masks[k] for k in METRICS]
    stats = tables["outliers"].merge(routes[[ROUTE, "road_name"]], on=ROUTE, validate="many_to_one")
    missed = raw.loc[masks.is_missed_slot, "scheduled_at"].unique().tolist()
    dist = tables["distribution"].set_index("metric")
    delta = (x.length_m-x.segment_length_m).abs()
    reasons = tables["missing_counts"]
    flags = raw.quality_reason_codes
    comparison = []
    for title, fields, mask in [("Tốc độ", [SPEED], speed), ("CI", ["ci"], ci),
                                ("Thời tiết", [RAIN, "weather_code"], weather),
                                ("Đồng thời", [SPEED, "ci", RAIN, "weather_code"], complete)]:
        observed = raw[fields].ne("").all(axis=1).sum()
        comparison.append(f"| {title} | {observed} | {n-observed} | {mask.sum()} | {100*mask.mean():.2f}% |")

    def breakdown(key):
        block = tables["missing_by_"+key].iloc[:, :6]
        return block.to_markdown(index=False, headers=["Nhóm", "n", "Thiếu tốc độ", "Thiếu CI",
                                                        "Thiếu thời tiết", "Thiếu ≥1"])

    def peak(key):
        block = tables["missing_by_"+key]
        top = block[block.unavailable_all_metrics_pct == block.unavailable_all_metrics_pct.max()]
        a = top.iloc[0]
        return (", ".join(top.iloc[:, 0]) +
                f" ({a.unavailable_all_metrics}/{a.n}, {a.unavailable_all_metrics_pct:.2f}%)")

    highlights = []
    for field, title in [(SPEED, "Tốc độ"), ("ci", "CI")]:
        part = stats[stats.metric == field]
        row = part.loc[part.pct.idxmax()]
        total = part.flagged.sum()
        size = part.n.sum()
        highlights.append(f"- {title} có {total}/{size} ứng viên ({100*total/size:.2f}%). "
                          f"Tỷ lệ cao nhất tại {row.road_name} ({row[ROUTE]}), "
                          f"{row.flagged}/{row.n} ({row.pct:.2f}%), IQR = {row.iqr:.4f}.")
    raw_only = x.ci_raw.notna() & x.ci.isna()
    rejected = ci & ~x.model_ready
    return f"""# DS111 · Tiền xử lý và đánh giá chất lượng dữ liệu train

## 1. Mục tiêu

Huỳnh Chí Kiên phụ trách kiểm định khả năng sử dụng từng phép đo và bảo toàn truy xuất nguồn.
Đây là chẩn đoán tiền xử lý cho nhiều câu hỏi phân tích. Nhóm chưa xác định nhãn hoặc thời điểm quyết định cho ML.

## 2. Dữ liệu và đơn vị phân tích

Nguồn {VERSION}, train {DATES[0]} đến {DATES[-1]} (Asia/Ho_Chi_Minh).
Mỗi khóa gồm ngày, mốc lịch và mã hướng. Có {len(routes)} hướng trên {routes.road_name.nunique()} đường,
{len(SLOTS)} mốc từ {SLOTS[0]} đến {SLOTS[-1]} cách 5 phút, {days} ngày có phiên.
Lịch có {len(DATES)*daily} khóa kỳ vọng. Ngày {GAP} vắng {daily} khóa, chỉ ghi trong lịch kiểm định.
Bảng nguồn có {n} dòng và {raw.shape[1]} cột. Mẫu số cho tỷ lệ thiếu là số khóa đã xuất trong nhóm, kể cả mốc bị lỡ.

## 3. Toàn vẹn và thời gian

SHA-256 đối chiếu với manifest Phase 1B trước và sau xử lý. Kiểm tra tích Descartes độc lập trên các ngày có phiên,
đối chiếu bảng tuyến và mã quan sát băm theo UTC từ src/processing/dataset.py.

Có {counts['duplicate_row']} dòng trùng hoàn toàn, {counts['duplicate_key']} khóa tự nhiên trùng,
{counts['duplicate_id']} mã quan sát trùng, {counts['missing_slots']} mốc thiếu toàn bộ khóa,
{counts['missing_routes']} hướng vắng, {counts['missing_keys']} khóa thiếu và {counts['outside']} khóa ngoài lưới
trên các ngày có phiên.

scheduled_at là giờ dự kiến. Không có dấu thời gian nhận thực tế trong bảng để chứng minh độ trễ.
Đối chiếu collector13_exceptions, daily_manifest, source_snapshot_id và quality_reason_codes xác nhận
mốc missed {', '.join(missed)}, giữ {masks.is_missed_slot.sum()} khóa. Có {status.eq('partial').sum()//len(routes)} mốc partial
({masks.is_partial_slot.sum()} dòng), trong đó {int((complete & masks.is_partial_slot).sum())} dòng vẫn đủ cả ba nhóm.
Trạng thái raw mô tả collector gốc. Các mã có thể đồng thời xuất hiện.

## 4. Chuẩn hóa và miền hợp lệ

Đọc CSV dạng chuỗi, phân tích số hữu hạn, boolean nghiêm ngặt, ngày, giờ, thời điểm có múi giờ và mã.
Dừng khi lỗi parse và ghi vị trí. Dùng kiểu nullable trong tính toán. Khi ghi CSV giữ nguyên chuỗi từng ô nguồn.
Bảng rules.csv liệt kê {len(tables['rules'])} kiểm tra miền và nhất quán, violations.csv truy tới khóa.
Có {masks.is_domain_violation.sum()} dòng vi phạm. Hai trường chiều dài chênh khác 0 trên {delta.gt(0).sum()} dòng,
tối đa {delta.max():.4g} m. So sánh với sai số tương đối 1e-9 theo Phase 1. Không làm tròn dữ liệu gốc.

Theo src/processing/target.py, ci_raw = Σℓᵢ(1 − rᵢ)/Σℓᵢ trên các khoảng được chấp nhận khi hợp đồng nguồn sẵn sàng.
Vì ℓᵢ dương và valid_relative yêu cầu rᵢ trong [0,1], chính công thức giới hạn ci_raw trong [0,1].
CI công bố bằng ci_raw khi không có lý do chặn. Tốc độ là Σℓᵢ/Σ(ℓᵢ/vᵢ) trên hỗ trợ tuyệt đối riêng,
bằng 0 nếu có khoảng hợp lệ tốc độ 0. Mỗi hỗ trợ cần phủ ít nhất 95% chiều dài và qua cổng riêng.
Không áp trần tốc độ hay mưa tùy ý. Tốc độ ≤ 0 có {x[SPEED].le(0).sum()} dòng, gồm {x[SPEED].eq(0).sum()} bằng 0.
Có {dist.loc[RAIN,'zero']} dòng mưa bằng 0, là phép đo hợp lệ.

Theo src/sources/weather.py, src/processing/covariates.py và config/policy.yaml, kiểm mã WMO, mm không âm,
cửa sổ dương, thời điểm hiệu lực, độ lệch lịch trừ hiệu lực từ −60 đến 900 giây và khoảng cách lưới tối đa 5 km.
Cửa sổ train dài {sorted(x.precipitation_interval_seconds.dropna().unique().tolist())} giây.
Không cộng lặp mưa theo mốc hay theo hướng.

{tables['distribution'].to_markdown(index=False, floatfmt='.4f')}

## 5. Thiếu dữ liệu

{tables['intersections'].replace({True: 'Có', False: 'Không'}).to_markdown(index=False)}

{reasons.to_markdown(index=False)}

- Có CI nhưng thiếu tốc độ ở {(ci & ~speed).sum()} dòng, trong đó {(ci & ~speed & flags.str.contains('ABSOLUTE_SPEED_COVERAGE_LOW')).sum()} có mã thiếu phủ tuyệt đối. Chiều ngược lại có {(speed & ~ci).sum()} dòng.
- Có {raw_only.sum()} dòng có ci_raw nhưng không công bố CI, {int((raw_only & flags.str.contains('TARGET_COVERAGE_LOW')).sum())} kèm thiếu phủ tương đối. qc_block ghi nhận mã chặn khi thiếu phép đo. Không suy ra có tốc độ thô khi CSV không lưu nó.
- ci_ready phản ánh sự hiện diện CI. model_ready còn đòi hỏi mưa, mã thời tiết, loại đường, làn, nút giao, đèn và không có COVARIATE_CONFLICT. Có {rejected.sum()} CI hợp lệ với model_ready sai, trong đó {(rejected & ~weather).sum()} thiếu thời tiết. Có {(x.model_ready & ~speed).sum()} dòng model_ready đúng nhưng thiếu tốc độ.
- Đủ thời tiết nhưng thiếu cả hai chỉ tiêu giao thông ở {(weather & ~speed & ~ci).sum()} dòng. Đủ cả hai chỉ tiêu giao thông nhưng thiếu thời tiết ở {(~weather & speed & ci).sum()} dòng. WEATHER_MISSING cho biết thiếu đầu vào khả dụng. Không đủ căn cứ tách lỗi API khỏi lỗi tài nguyên hay định dạng. Giữ unknown khi thiếu bằng chứng.
- freeflow_speed_kmh và paired_speed_coverage trống theo thiết kế. Ô mã lý do trống biểu thị không gắn mã. Xem missing_by_column.csv và missing_reasons.csv để phân biệt ô trống, mốc lỡ, dữ liệu bị chặn và giá trị sai miền.

{breakdown('raw')}

Chi tiết phiên ngoại lệ của collector nguồn theo giờ địa phương

{tables['exceptions'].iloc[:, :8].to_markdown(index=False, headers=['Ngày', 'Giờ', 'Raw', 'n', 'Thiếu tốc độ', 'Thiếu CI', 'Thiếu thời tiết', 'Thiếu ≥1'])}

{breakdown('day_type')}

{breakdown('route')}

Tỷ lệ thiếu ít nhất một nhóm cao nhất theo hướng tại {peak('route')}, theo mốc tại {peak('slot')},
theo ngày tại {peak('day')}. Sự tập trung này có thể ảnh hưởng so sánh giữa nhóm. Chưa đủ căn cứ kết luận MCAR, MAR hay MNAR.

![Thiếu theo biến](figures/missing.png)
![Hướng và thời gian](figures/heatmap.png)
![Theo ngày](figures/daily.png)

## 6. Giá trị bất thường

Tính Q1 và Q3 bằng nội suy tuyến tính trên phép đo hợp lệ từng hướng. IQR = Q3 − Q1.
Gắn cờ chẩn đoán ngoài [Q1 − 1,5 IQR, Q3 + 1,5 IQR]. Quy ước thận trọng không phân loại nếu n < 4 hoặc IQR = 0
({stats.state.ne('ok').sum()} nhóm). Mẫu số là n hợp lệ mỗi hướng và phép đo.

{chr(10).join(highlights)}

Tổng cộng {tables['candidates'].observation_id.nunique()} khóa có ít nhất một ứng viên.
Hàng rào hẹp có thể gắn cờ nhiều giá trị gần trung vị. Giá trị ngoài hàng rào có thể phản ánh ùn tắc thật.
Cần bằng chứng độc lập để quy lỗi kỹ thuật. Xem tables/candidates.csv theo khóa.

{tables['outliers'].to_markdown(index=False, floatfmt='.4f')}

![Hộp tốc độ](figures/box_speed.png)
![Hộp CI](figures/box_ci.png)
![Phân bố](figures/distributions.png)

## 7. Quy tắc sử dụng

Mô tả từng chỉ tiêu trên mẫu hợp lệ của chính nó. Khi phân tích liên hệ, lấy giao đúng các biến cần thiết,
báo cáo mẫu số và so sánh độ phủ theo nhóm. Khi phân tích thiếu, giữ cả các khóa thiếu.
Không lọc toàn bảng theo model_ready, không điền nhãn, nội suy, thay ci bằng ci_raw, cắt ngọn hay xóa ngoại lệ.
Nếu cần bù biến đầu vào cho ML, so sánh với phương án giữ thiếu trong từng fold sau khi chốt câu hỏi.

{tables['masks'].to_markdown(index=False, floatfmt='.2f')}

## 8. Trước và sau

| Nhóm | Có giá trị nguồn | Thiếu nguồn | Hợp lệ sau kiểm tra | Tỷ lệ trên khóa train |
|---|---:|---:|---:|---:|
{chr(10).join(comparison)}

Giữ {n} → {len(masks)} dòng, {raw.shape[1]} → {raw.shape[1]+masks.shape[1]} cột. Không loại khóa.
Observed là có giá trị, missing là thiếu, flagged là cần xem xét (needs_review có {x.needs_review.sum()} dòng,
ứng viên IQR được lưu riêng), invalid là vi phạm kiểm tra và excluded là bị loại khỏi mẫu cụ thể.
Cờ không tự động vô hiệu hóa các phép đo khác.

## 9. Giới hạn

Mẫu hướng tuyến được chốt sau kiểm toán bằng khoảng cách hình học. Có rủi ro thiên lệch chọn mẫu.
Không suy rộng toàn TP.HCM. Các quan sát lặp theo tuyến, ngày và cửa sổ thời tiết phụ thuộc nhau.
Kiểm định bảng công bố không thay thế kiểm tra raw hoặc hiệu chuẩn thực địa.

## 10. Kiểm soát leakage

Chỉ đọc train và metadata tĩnh. Danh sách feature mặc định rỗng. Cách ly ci_raw, speed/CI cùng nguồn,
cờ sẵn sàng, độ phủ, mã QC, ID phiên và thông tin hậu nghiệm khỏi đầu vào mặc định.
Đối chiếu thời điểm khả dụng theo mục tiêu trước mọi phép nối. Không dùng giờ lịch làm giờ nhận.
Không nối xuyên ngày vắng hay dùng thông tin tương lai. Không random split.
IQR toàn train chỉ phục vụ hình và bảng. Fit lại mọi biến đổi học từ dữ liệu trong train từng fold thời gian.
Chốt giao thức trước validation, khóa phương pháp trước test.

## 11. Tái lập

Từ thư mục gốc với Python 3.11 và requirements-analysis.txt, chạy
` .\\.venv-analysis\\Scripts\\python.exe -B -m analysis.phase2a `.
Xem manifest.json, audit.json và SHA256.json trong data/processed/{VERSION}_phase2a/train.
Bảng chẩn đoán ở tables/, hình PNG 300 DPI và PDF ở figures/.
"""
