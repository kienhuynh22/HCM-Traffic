# DS111 · Phase 2B — EDA theo phạm vi

Huỳnh Chí Kiên đã hoàn thành EDA sơ bộ và rà soát trên 14 ngày train. Phase 2A kỹ thuật đã hoàn thành. Validation và test vẫn được cách ly. Chỉ dùng sau khi có bảng analytical Phase 2A đã khóa. Không thu dữ liệu, không gọi API, không chạy ETL hoặc pipeline 2A. Dùng Python 3.11 trong môi trường riêng theo [requirements-analysis.txt](../../requirements-analysis.txt). Từ gốc repo trong PowerShell chạy offline

```powershell
$py = ".\.venv-analysis\Scripts\python.exe"
& $py -B -X utf8 -m unittest analysis.phase2b.test_eda -v
& $py -B -X utf8 -m analysis.phase2b
& $py -B -X utf8 -m analysis.phase2b
& $py -B -X utf8 -m analysis.phase2b.verify
& $py -B -X utf8 -m analysis.phase2b.handoff
```

## Phạm vi và tái lập

- [train.py](train.py) là cổng đọc thật duy nhất. Chỉ nhận đúng đường dẫn `data/processed/20261213_main12_v1_phase2a/train/analytical.csv` sau resolve. Kiểm tra hash biên bản và SHA256.json, schema và dictionary, kiểm tra 83 cột ngay trong analytical, giờ UTC và địa phương, lưới, mã quan sát và bảy cờ từng dòng bằng các hàm thuần Phase 2A. Đọc metadata tĩnh routes, registry, lịch split và ngoại lệ train đã ghim hash. Chỉ đọc danh mục checksum Phase 1B để xác minh metadata, không truy cập các bảng quan sát khác. Không mở ZIP 2A.
- [scope.py](scope.py) giữ hợp đồng AnalysisScope. Lịch ngày có phiên và các hướng là kỳ vọng độc lập. Trục lịch hiển thị cả ngày vắng giữa hai đầu, không tạo khóa ngày vắng. [eda.py](eda.py) nhận bảng đã nạp, gọi validate_grid rồi tính compute_eda trong bộ nhớ. [report.py](report.py) và [figures.py](figures.py) dùng chung kết quả. render_outputs chỉ tạo thư mục mới. [Điểm vào](__main__.py) không có tùy chọn đổi phạm vi, bổ sung đối chiếu riêng train và kiểm tra KPI độc lập bằng statistics.fmean.
- Bộ thật ở `reports/phase2b/`, gồm eda_report.md, manifest.json, tables, figures và handoff. Dựng trong thư mục tạm trước khi công bố. Chạy lại cùng lệnh để so byte của các tệp dựng lại trong cùng môi trường. Nếu sản phẩm hiện có khác, lệnh dừng, giữ nguyên bản cũ. Manifest ghi hash từng sản phẩm trừ chính nó. Giữ toàn bộ kết quả, kể cả tài liệu nội bộ, ngoài Git. Không tự gửi.
- [Kiểm thử](test_eda.py) dùng ID giả, dữ liệu và lịch tự tạo, không đọc bảng thật. Hai fixture có cùng các trường cần cho EDA, không giả lập các cột provenance không dùng. Hai lần chạy đi thẳng qua validate_grid, compute_eda và render_outputs vào hai thư mục tạm. Kiểm tra ngày, mẫu số, thứ hạng, trục hình, nhãn, tỷ lệ, giá trị KPI và chống ghi đè. Đây là kiểm tra khả năng tái sử dụng, không kiểm chứng dữ liệu toàn kỳ.

- [verify.py](verify.py) đọc lại train qua cùng chốt đường dẫn và SHA, tính riêng bằng csv, statistics.fmean, median và quantiles inclusive. Đối chiếu số chưa làm tròn với sai số tuyệt đối và tương đối 1e−12 cho khác biệt cộng số thực, so chính xác khóa và số đếm. Kiểm tra cả tệp thừa, thiếu và hash trong manifest. Cần cùng phiên bản thư viện, font và bộ nén để đối chiếu từng byte.
- [handoff.py](handoff.py) chọn bảng tổng hợp theo danh sách cố định, kiểm tra giải nén, liên kết, checksum và đóng gói hai lần trong bộ nhớ. Chỉ chạy sau khi verify thành công. Hai ZIP bổ sung `deliverables/phase2b_{A,B}_eda_train_20261213_v1.zip` được chuẩn bị local cho Lộc (KPI, hình, báo cáo) và Hiển (độ phủ và lưu ý ML). Chưa gửi, chưa xác nhận tiếp nhận hay nghiệm thu của cộng sự. Nếu kết quả hoặc ZIP đã có khác bản dựng, lưu riêng bản cũ và xem xét phiên bản trước khi chạy tiếp.

## Kiểm tra độ nhạy

[sensitivity.py](sensitivity.py) tính các bảng dưới đây theo phạm vi truyền vào. [review.py](review.py) tạo phần diễn giải từ các bảng. Giữ cách phân tích chính theo mask riêng từng chỉ tiêu.

- sessions và frequency mô tả số mốc hợp lệ của mỗi ngày × hướng, kể cả nhóm trống. retention và composition đối chiếu mẫu giữ và loại theo hướng, ngày, loại ngày và mốc. thresholds và threshold_ranks so các mức tối thiểu một mốc, 80%, 90%, 95% và 100%, làm tròn lên. Tỷ lệ loại tính trên phép đo hợp lệ ban đầu. Thành phần mẫu giữa các mốc vẫn có thể khác nhau dưới mức 100%. Không suy luận cơ chế thiếu.
- weather_support, weather_days và weather_contrasts tách hiệu mưa trừ khô trên toàn mẫu, trên giao các ô hướng × mốc có cả hai trạng thái, trung bình đều hiệu từng ô và trung bình hiệu với trọng số tổng số đo hai trạng thái trong ô. So yêu cầu một và hai ngày mỗi trạng thái. Chỉ diễn giải mô tả.
- daily_peaks tách đỉnh theo ngày khỏi đỉnh của đường trung bình. quantiles đối chiếu nội suy tuyến tính với hai cách chọn quan sát dưới và trên. geometry so ngưỡng 25, 50 và 100 m cùng độ phủ chiều dài trong vùng đệm. Kiểm tra này chỉ nhận diện ứng viên hình học, chưa xác minh chiều xe chạy thực tế.

## Đọc bảng và công thức

CSV UTF-8 BOM. Dùng scope_id để nhận diện phạm vi, metric và unit cho chỉ tiêu giao thông, level khi bảng có nhiều cấp tổng hợp. Bảng geometry ghi khoảng cách theo mét. Khóa nhóm dùng local_date, time_slot và segment_direction_id tùy cấp. Hướng trên hình viết tắt bằng bốn ký tự sau P_ và chiều đi. Không nối bằng tên đường. CI là chỉ số không đơn vị, tốc độ tính bằng km/h. Giữ giá trị công bố, gồm số 0 thật. Không lọc chung theo model_ready, không dùng ci_raw hoặc loại ứng viên IQR trong kết quả chính.

- scheduled là số khóa thuộc nhóm sau điều kiện của bảng, valid đếm phép đo đạt cờ riêng, valid_pct = 100 × valid / scheduled. days_scheduled và days_valid đếm ngày khác nhau trước và sau cờ. Nhóm có khóa nhưng không có phép đo cho kết quả thống kê trống, không gán 0. Nhóm không tồn tại hoặc giao rỗng không dùng để suy diễn.
- mean tính đều từng dòng hợp lệ. median và các tứ phân vị dùng nội suy tuyến tính. sd là độ lệch chuẩn mẫu. day_equal_mean trung bình đều các trung bình ngày có đóng góp. by_type và route_type ghi hiệu cuối tuần trừ ngày thường theo day_equal_mean. daily và route_day cho phép xem điểm ngày. Xếp hạng theo mean, đồng hạng lấy hạng nhỏ nhất. rank_high giảm dần, rank_low tăng dần.
- slot và route_slot cho phân bố theo thời gian. paired tính hiệu A trừ B trên cùng ngày × giờ đủ cả hai, riêng từng metric. Chỉ ghép hai hình học cùng tên đường có khoảng cách hai cặp đầu cuối đảo chiều và Hausdorff không quá 50 m trong EPSG:32648. Ngưỡng hình học dùng để sàng lọc đoạn gần trùng, không chứng minh hai luồng có cùng hạ tầng. Đối chiếu khoảng cách tại geometry trong manifest.
- rain và rain_cells lọc valid_weather trước rồi chia mưa dương và khô bằng 0. base_keys đếm trước lọc thời tiết, scheduled là số khóa thuộc nhóm mưa, valid đếm thêm điều kiện giao thông. time_windows đếm cặp thời điểm đầu–cuối phân biệt trên các dòng giao thông hợp lệ. matched_gap trung bình đều chênh lệch của các ô hướng × mốc có đủ hai trạng thái mưa và khô tại mốc đó. Xem [kế hoạch điểm đo](../../src/preparation/plan.py), [cửa sổ](../../src/sources/weather.py) và [ghép thời tiết](../../src/processing/covariates.py). Không coi cửa sổ thời gian là ID tài nguyên hay lần mưa độc lập.
- iqr dùng RouteIQR của 2A fit riêng từng hướng và metric trên phạm vi hiện tại. after_* chỉ là kịch bản mô tả phụ. sensitivity, scenario_slots và scenario_routes so mẫu chính với bỏ mốc mở đầu, giao ngày–hướng có đủ mọi mốc và giao chỉ hai mốc cực trị chính. lost, lost_valid so với toàn lưới và tổng hợp lệ ban đầu, kể cả mốc ngoài phép so. Với common_extremes, so số cặp còn lại mỗi mốc với pairs_available. Với common_all, tỷ lệ hợp lệ trong giao là 100% theo thiết kế, cần xem cả số cặp mất. Không dùng các thống kê này trong ML.
- handoff/dashboard.csv gồm từng cấp lọc riêng. Chọn một level. example dùng ngày và hướng đầu tiên theo thứ tự khóa có ít nhất một mốc hợp lệ đồng thời, sau đó tính lại trên cả ngày và hướng với mẫu số riêng. Không tổng hợp ngược từ bảng KPI. Ghi chú ML chỉ sinh cho train.

## Rà soát tĩnh Phase 2A cho Phase 5A sau Phase 4

Không sửa hoặc nới giới hạn 2A. Đây là kế hoạch sau khi đã khóa và lưu kết quả test.

| Thành phần thực tế | Có thể dùng lại | Phụ thuộc train và thay đổi tối thiểu sau Phase 4 |
|---|---|---|
| [schema.py](../phase2a/schema.py) · inputs, inspect, grid, normalize, temporal | Parse 83 trường, kiểm giờ, định danh và lưới | inputs ghim nguồn, inspect dùng DATES, GAP, SLOTS, số dòng và metadata train. Thêm cổng 5A riêng với manifest và lịch 24 ngày thu độc lập |
| [quality.py](../phase2a/quality.py) · evaluate, classify, MASKS | Quy tắc cố định, bảy mask và nguyên nhân thiếu | Dùng registry và trạng thái thu theo đúng khóa trên snapshot, xác minh policy và hợp đồng. Tính lại số đếm, không lấy chuẩn mask train |
| [diagnostics.py](../phase2a/diagnostics.py) · RouteIQR, summaries | Công thức IQR, giao mask, tỷ lệ thiếu | Fit lại IQR chỉ cho mô tả phạm vi mới, ghi rõ phạm vi. Tính tỷ lệ từ dòng gốc, không cộng tỷ lệ |
| [Điểm vào 2A](../phase2a/__main__.py) · dictionary, build, main | Giữ nguyên 83 ô và thêm 7 cờ, đối chiếu sau ghi | Thay đường dẫn, phiên bản, checksum, nhãn train và thư mục đích bằng bộ riêng 5A. Không tái dùng lệnh handoff train |
| [figures.py](../phase2a/figures.py) · render và [report.py](../phase2a/report.py) · markdown | Các phép trình bày chẩn đoán | Cần truyền lịch, nhóm ngày và nhãn mới thay DATES, GAP, mô tả và đường dẫn train |
| [test_phase2a.py](../phase2a/test_phase2a.py) · Units, Train | Giữ unit test quy tắc và kiểm tra không sửa nguồn | Bổ sung kiểm thử riêng lịch, đúng phân vùng được phép, hash và tái lập 5A. Không tắt kiểm tra giới hạn train |

Phase 5A chỉ dùng snapshot 20261213_main12_v1 từ 19/11 đến 13/12/2026, không lấy bản tích lũy mới nhất, không thêm 14–15/12. Dự kiến 10.656 khóa × 90 cột nếu hợp đồng không đổi. Áp dụng lại quy tắc trên từng khóa, không ghép bảng tổng hợp. Không đổi biến đổi ML đã fit, feature, mô hình hay kết quả đánh giá.

Phase 5B cần điểm vào mới được phép đọc analytical của 5A, ghim hash, kiểm tra hợp đồng riêng, cấu hình AnalysisScope và thư mục đích mới. Dùng lại lõi và renderer, không dùng phần đối chiếu sơ bộ và ghi chú ML riêng train. Rà lại kết luận sau khi có số liệu. Train nằm trong toàn kỳ nên hai phạm vi không độc lập. Chưa triển khai điểm vào toàn kỳ.

## Biên bản kiểm thử offline ngày 16/12/2026

| Kiểm thử tổng hợp | Điều kiện đã kiểm | Kết quả |
|---|---|---|
| test_common_pairs | Giao ngày–hướng, gồm giao rỗng | PASS |
| test_day_weight | Số dòng lệch giữa ngày, giữ số 0 và tính đều ngày | PASS |
| test_duplicate | Từ chối khóa trùng | PASS |
| test_empty_measurements | Ô không có CI, không đủ giao, không gán 0 | PASS |
| test_false | Phân tích đúng false, từ chối False sai hợp đồng và chuỗi chưa parse | PASS |
| test_mask | Cờ chỉ tiêu, giao hoặc partial sai | PASS |
| test_missing_day | Xóa trọn ngày khỏi bảng vẫn phát hiện | PASS |
| test_missing_key | Thiếu một khóa | PASS |
| test_missing_slot | Thiếu nguyên mốc | PASS |
| test_no_read | Chặn sai đường dẫn, sai phạm vi và chuyển hướng trước read_bytes | PASS |
| test_outside_calendar | Từ chối ngày ngoài lịch giả | PASS |
| test_windows | Cửa sổ lặp theo giờ và hướng | PASS |
| test_two_reports | Cùng lõi trên hai lịch giả, kiểm tra bảng, biểu đồ, nhãn, hạng, KPI và bất biến đầu ra | PASS |
| test_boundaries | Làm tròn lên và kiểm tra biên ngưỡng | PASS |
| test_retention | Mất cả ngày và cả hướng khi chọn phiên đầy đủ | PASS |
| test_no_common_support | Giao rỗng | PASS |
| test_no_rain | Không có mưa | PASS |
| test_common_weights | Trọng số chung cho hai trạng thái | PASS |
| test_ties_and_constant_iqr | Đồng hạng và IQR bằng 0 | PASS |
| test_spatial_candidates | Ngưỡng ghép và hướng hình học | PASS |
| test_output_inventory | Phát hiện đầu ra ngoài danh mục | PASS |

Đã chạy đủ 21 kiểm thử 2B. Không chạy lại các pipeline hay bộ kiểm thử cũ. Kỳ giả A có 14 ngày (10 thường, 4 cuối tuần), CI hợp lệ 6.048/6.216 với trung bình 0,35 và hướng S0 đứng đầu. Kỳ giả B có 24 ngày (16 thường, 8 cuối tuần), CI hợp lệ 10.080/10.656 với trung bình 0,625 và hướng S11 đứng đầu. Đây là kỳ vọng kiểm thử đã đối chiếu, không dùng những số này trong phân tích thực tế.
