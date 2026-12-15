# DS111 · Phase 2A — Phân công và nghiệm thu dữ liệu train

**Cập nhật 15/12/2026 · Mốc nghiệm thu nội bộ đề xuất 20:00 ngày 16/12/2026 · Giờ Việt Nam (Asia/Ho_Chi_Minh)**

| Thành viên | Việc đầu tiên | Sản phẩm cần gửi Kiên |
|---|---|---|
| Huỳnh Chí Kiên | Gửi link tài liệu và từng ZIP riêng | Ghi nhận xác nhận của hai bạn, xử lý vướng mắc và nghiệm thu |
| Nguyễn Hữu Bảo Lộc | Nhận gói A, kiểm tra theo mục 5 | DOCX cập nhật, thiết kế dashboard, bảng đối chiếu KPI và cột |
| Nguyễn Gia Hiển | Nhận gói B, kiểm tra theo mục 5 | Đặc tả hồi quy CI sau 15 phút, quy trình tạo mẫu, kiểm soát leakage và đánh giá |

> **Trạng thái khi lập kế hoạch.** Kiên đã tạo và kiểm tra hai gói. Kiên chưa gửi ZIP hoặc link phân công cho nhóm. Lộc và Hiển chưa xác nhận tiếp nhận hay kiểm tra Phase 2A. Phase 2B chưa triển khai.

## 1. Thông tin chung và mục tiêu Phase 2A

Cả nhóm dùng cùng một bảng train đã qua kiểm định. Mục tiêu là chứng minh hai gói có cùng dữ liệu, thống nhất cách tính mẫu số trong báo cáo và xác định liệu có thể tạo mẫu dự báo đúng thời gian. Phần tiền xử lý chung đã hoàn thành. Phần bàn giao và nghiệm thu của nhóm còn mở.

Mỗi phase dùng một tệp phân công chung. Xem [phân công tổng thể](../PHAN_CONG_CONG_VIEC_DS111.md), [kiến trúc pipeline](../PIPELINE_DS111.md) và [hướng dẫn Phase 2A](../../analysis/phase2a/README.md). Áp dụng lịch và yêu cầu nhận ZIP trong tài liệu này cho Phase 2A.

## 2. Kết quả kế thừa từ Phase 1 và Phase 1B

Theo ghi nhận của trưởng nhóm, các thành viên đã hoàn thành phần việc Phase 1.

- **Kiên** đã xây dựng pipeline thu thập và ETL, tích hợp, kiểm toán, khóa snapshot và hoàn thành Phase 1B. Nhóm dùng cây khung nhỏ nhất trên khoảng cách hình học để chọn cụm 12 hướng. Quyết định sau kiểm toán có nguy cơ thiên lệch chọn mẫu. Xem [cấu hình phạm vi](../../analysis/study_scope.json).
- **Lộc** đã bàn giao bản thảo DOCX phần 1 và 2. Tiếp tục chỉnh sửa chính bản thảo này.
- **Hiển** đã bàn giao đề xuất ML ngày 14/12, khảo sát dữ liệu thiếu, nhãn, biến và baseline, đề xuất CI +15 phút và loại `oneway`, `road_closure` khỏi X. Chỉ rà soát lại những điểm phụ thuộc bảng mới.

## 3. Phạm vi dữ liệu chính thức

Giữ nguyên **`20261213_main12_v1`**, từ 19/11 đến hết 13/12/2026. Collector thu 13 hướng. Nghiên cứu dùng 12 hướng thuộc 8 tên đường, đã loại Lê Quý Đôn. Mỗi ngày thu có 37 mốc từ 16:00 đến 19:00, cách 5 phút, tương ứng 444 khóa. Phiên 14/12 và 15/12 nằm ngoài phạm vi.

| Phân vùng | Ngày địa phương năm 2026 | Ngày có phiên | Khóa theo lịch | Quyền sử dụng Phase 2A |
|---|---|---:|---:|---|
| Train | 19/11–03/12 | 14 | 6.216 | Phát triển và kiểm tra |
| Validation | 04/12–09/12 | 6 | 2.664 | Đóng |
| Restricted test | 10/12–13/12 | 4 | 1.776 | Đóng |
| Toàn kỳ | 19/11–13/12 | 24 | 10.656 | Chỉ mô tả phạm vi |

Ngày 23/11 vắng trọn phiên, chỉ thể hiện khoảng trống lịch. Ngày 26/11 có 12 khóa bị lỡ lúc 16:00. Giữ các khóa này để đo độ đầy đủ và giữ các mốc còn lại của ngày. Số khóa theo lịch bao gồm cả dòng thiếu phép đo.

## 4. Kết quả preprocessing đã hoàn thành

Từ bảng nguồn nghiên cứu `observations_full.csv` gồm 83 cột, Kiên kiểm tra schema, kiểu, khóa, giờ, miền giá trị và mã chất lượng. Bảng `20261213_main12_v1_phase2a/train/analytical.csv` giữ nguyên 6.216 khóa train, 83 cột nguồn và thêm 7 cờ thành 90 cột. Không xóa dòng, không điền thiếu. 21/21 kiểm thử đã chạy đều đạt, gồm kiểm thử đóng gói.

| Cờ | Số dòng đúng | Khi sử dụng |
|---|---:|---|
| `valid_speed` | 5.840 | Tốc độ công bố hợp lệ |
| `valid_ci` | 5.948 | CI công bố hợp lệ |
| `valid_weather` | 6.164 | Đủ mưa và mã thời tiết hợp lệ |
| `valid_all_metrics` | 5.791 | Cần đồng thời cả ba nhóm |
| `is_missed_slot` | 12 | Có khóa nhưng lỡ mốc thu |
| `is_partial_slot` | 48 | Mốc thu thiếu một phần, kiểm tra từng phép đo |
| `is_domain_violation` | 0 | Rà soát vi phạm các quy tắc đã kiểm tra |

Tốc độ và CI dùng hai tập khoảng đường hợp lệ riêng. CI là trung bình theo chiều dài của một trừ tốc độ tương đối. `ci_raw` có trước cổng kiểm định, không dùng bù CI. IQR tính riêng từng hướng và từng phép đo. Giữ nguyên các ứng viên ngoài hàng rào vì giá trị cực đoan có thể phản ánh giao thông thực tế.

## 5. Hướng dẫn tiếp nhận và kiểm tra dữ liệu

### Nhận đúng gói

Kiên sẽ gửi riêng từng ZIP. Lưu ngoài thư mục Git. Không cần chạy collector, ETL hoặc dựng lại snapshot. SHA-256 của ZIP xác minh cả gói nên hai mã khác nhau. SHA-256 của CSV xác minh riêng bảng phân tích và phải giống nhau trong cả hai gói.

| Người nhận | Tệp |
|---|---|
| Lộc | `phase2a_A_main12_train_20261213_v1.zip` |
| Hiển | `phase2a_B_main12_train_20261213_v1.zip` |

Mở PowerShell tại thư mục chứa ZIP. Lộc giữ `A`, Hiển đổi thành `B`. Dùng thư mục giải nén mới. Dừng và báo Kiên nếu có lỗi.

```powershell
$ErrorActionPreference = 'Stop'
$role = 'A'
$hash = @{
    A = '9a0584c1eca1239a695c42e0d78a8effc011e220f37035b24d13cb1b72a99f6b'
    B = '2ca790726d196821b19c78251cb037bdcee9daaa015aaacc7dbca7635dc604c5'
}
$zip = "phase2a_${role}_main12_train_20261213_v1.zip"
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne $hash[$role]) { throw 'ZIP mismatch' }
$dir = "phase2a_$role"
if (Test-Path -LiteralPath $dir) { throw 'Choose a new folder' }
Expand-Archive -LiteralPath $zip -DestinationPath $dir
Set-Location -LiteralPath $dir
Get-Content SHA256SUMS.txt | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $expected) { throw $file }
}
$csvHash = '8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd'
if ((Get-FileHash -Algorithm SHA256 analytical.csv).Hash -ne $csvHash) { throw 'CSV mismatch' }
'ZIP + files + CSV OK'
```

### Kiểm tra bảng

Đọc `README_A.md` hoặc `README_B.md`, `dictionary.csv`, `schema.json` và `preprocessing_report.md` trong gói. Hiển đọc thêm `ML_LEAKAGE_GUIDE.md`. Trong cùng cửa sổ PowerShell, chạy `python` (Python 3.11, không dùng tùy chọn tối ưu hóa), rồi dán đoạn dưới đây.

```python
import csv
from pathlib import Path
rows = list(csv.DictReader(Path("analytical.csv").read_text(encoding="utf-8-sig").splitlines()))
assert len(rows) == 6216 and all(len(r) == 90 for r in rows)
assert len({r["observation_id"] for r in rows}) == 6216
assert len({(r["local_date"], r["time_slot"], r["segment_direction_id"]) for r in rows}) == 6216
assert len({r["segment_direction_id"] for r in rows}) == 12
days = {r["local_date"] for r in rows}
assert len(days) == 14 and min(days) == "2026-11-19" and max(days) == "2026-12-03"
assert "2026-11-23" not in days
flags = "valid_speed valid_ci valid_weather valid_all_metrics is_missed_slot is_partial_slot is_domain_violation".split()
assert all(r[k] in {"true", "false"} for r in rows for k in flags)
counts = [sum(r[k] == "true" for r in rows) for k in flags]
assert counts == [5840, 5948, 6164, 5791, 12, 48, 0]
print("OK", len(rows), len(rows[0]), dict(zip(flags, counts)))
```

Gửi Kiên tên gói, kết quả hash ZIP và CSV, kích thước bảng, tính duy nhất của hai khóa, số hướng, số ngày và bảy số đếm. Nếu sai, gửi tên bước lỗi và thông báo lỗi qua kênh riêng. Không sửa tệp để khớp.

## 6. Phân công chi tiết từng thành viên

### Huỳnh Chí Kiên · Thu thập, kỹ thuật dữ liệu, tiền xử lý, chất lượng, phân tích và điều phối

**Đã hoàn thành K-2A-01.** Tích hợp và kiểm toán dữ liệu, chọn phạm vi nghiên cứu, khóa snapshot, chia theo thời gian, tiền xử lý, phân tích thiếu, đánh giá ngoại lệ, tạo quality masks, kiểm tra tái lập và đóng gói Phase 2A.

**Còn thực hiện**

- **K-2A-02** — Gửi link tài liệu trên nhánh hiện tại và ZIP đúng vai trò qua kênh riêng. Ghi nhận từng người đã nhận khi có phản hồi.
- **K-2A-03** — Đối chiếu hai kết quả mục 5, giải đáp schema và cờ chất lượng, quản lý quyền truy cập validation/test. Ghi rõ giả định thời gian nào còn chờ kiểm chứng.
- **K-2A-04** — Kiểm tra trạng thái dừng của hệ thống thu thập và ghi nhận kết quả riêng. Không kích hoạt phiên mới hay bổ sung dữ liệu ngoài kỳ.
- **K-2A-05** — Rà sản phẩm theo mục 9, phản hồi các điểm cần sửa và ghi kết quả nghiệm thu cho từng người.

### Nguyễn Hữu Bảo Lộc · Báo cáo, dashboard và trình bày

Dùng [hướng dẫn gói A](../../analysis/phase2a/handoff/README_A.md). Tiếp tục trên DOCX hiện có. Phase 2A dừng ở thiết kế dashboard.

| Mã và mục tiêu | Đầu vào và cách làm | Đầu ra và tiêu chí đạt | Lỗi cần tránh |
|---|---|---|---|
| A-2A-01 · Xác minh | Nhận ZIP A, chạy mục 5 | Gửi xác nhận đủ hash, khóa, shape và cờ khớp | Dùng ZIP Phase 1 hoặc sửa CSV |
| A-2A-02 · Rà DOCX | Đọc phần 1 và 2, đối chiếu mục 2–4 và đánh dấu chỗ cần sửa | Bản thảo có danh sách sửa theo đề mục, giữ nội dung còn đúng | Viết lại từ đầu |
| A-2A-03 · Chuẩn hóa phạm vi | Sửa mô tả nguồn, bảng và chú thích trong DOCX | Phân biệt 13/12 hướng, 24/14 ngày, khóa lịch/phép đo hợp lệ, nguồn 83 cột/bảng phân tích 90 cột | Gọi số liệu train là kết quả toàn kỳ |
| A-2A-04 · Viết phần tiền xử lý và chất lượng | Dùng báo cáo trong gói, trình bày quy trình bên dưới | DOCX có bảng trước–sau, giải thích từng quyết định và giới hạn | Đồng nhất ô trống với 0, xóa giá trị cực đoan |
| A-2A-05 · Chọn minh họa | Đối chiếu hình trong `figures/` với số liệu `tables/`, chọn hình hỗ trợ trực tiếp lập luận | Mỗi hình hoặc bảng có nguồn, đơn vị, mẫu số và phạm vi train | Sao chép hình thiếu chú thích hoặc diễn giải nhân quả |
| A-2A-06 · Thiết kế dashboard | Dựa vào schema và cờ, chọn công nghệ, phác bố cục, bộ lọc ngày, giờ, hướng, KPI và biểu đồ | Wireframe và bảng ánh xạ mỗi KPI/biểu đồ tới cột, cờ, phép gộp, mẫu số, trạng thái thiếu | Gộp theo tên đường, cộng mưa lặp hoặc hiển thị thiếu thành 0 |

**Nội dung A-2A-04.** Trình bày kiểm tra kiểu, lịch, khóa, miền và làm sạch. Phân biệt thiếu cấu trúc (`freeflow_speed_kmh`, `paired_speed_coverage`), lỗi thu, giá trị bị chặn sau QC và số 0 hợp lệ. Giải thích vì sao giữ ngày 26/11 và không dựng ngày 23/11. Mô tả hàng rào Q1 − 1,5 IQR và Q3 + 1,5 IQR theo hướng, lý do giữ ứng viên, cách chọn cờ và so sánh trước–sau. Nêu giới hạn chọn tuyến, phụ thuộc thời gian và thiếu hiệu chuẩn thực địa.

**Ví dụ A-2A-06.** Với CI trung bình theo hướng, lọc theo ngày, giờ và mã hướng trước, tính trung bình `ci` trên `valid_ci=true`. Hiển thị số CI hợp lệ trên tổng khóa đã chọn. Nếu không có CI hợp lệ, hiện “Không có dữ liệu”. Dashboard toàn kỳ chỉ cập nhật sau đánh giá test và khi Kiên mở dữ liệu.

### Nguyễn Gia Hiển · ML, tiền xử lý chuyên biệt và đánh giá

Dùng [hướng dẫn gói B](../../analysis/phase2a/handoff/README_B.md) và đề xuất ngày 14/12. **Ưu tiên hồi quy `ci(t+15 phút)`, MAE chính, RMSE phụ.** CI +30 phút chỉ mở rộng nếu còn thời gian. Dự báo tốc độ chưa bắt buộc. Gói dùng chung chưa ấn định target hay forecast origin. Hiển cần đặc tả phương án ưu tiên và nêu điểm cần Kiên xác nhận trước thực nghiệm.

| Mã và mục tiêu | Đầu vào và cách thực hiện | Đầu ra và tiêu chí nghiệm thu |
|---|---|---|
| B-2A-01 · Xác minh | Nhận ZIP B, chạy mục 5 | Xác nhận hash, shape, khóa và bảy cờ khớp |
| B-2A-02 · Hiểu dữ liệu | Đối chiếu schema, dictionary, cờ và hướng dẫn leakage trong ZIP | Ghi rõ vai trò cờ chọn mẫu, trường chẩn đoán và trường trống cấu trúc |
| B-2A-03 · Rà tính khả thi | Đối chiếu đề xuất 14/12 với analytical.csv, kiểm tra các cặp thời điểm có thể ghép | Ghi phần giữ, phần đổi và lý do, có số mẫu train kiểm chứng |
| B-2A-04 · Đặc tả biến | Duyệt các cột và biến dự kiến theo nhóm dưới đây | Bảng feature có công thức, nguồn, thời điểm khả dụng, quyết định đưa vào hoặc loại và rủi ro |
| B-2A-05 · Chốt quy ước thời gian để trình duyệt | Đối chiếu giờ lịch, đo, nhận và xử lý với thời điểm phát dự báo | Sơ đồ thời gian nêu rõ đâu là bằng chứng, đâu là giả định và phương án kiểm tra độ nhạy |
| B-2A-06 · Thiết kế nhãn và mẫu | Ghép theo hướng, ngày và timestamp chính xác trên lưới gốc | Quy trình tạo target và bảng đếm từng bước, kiểm tra không trùng mẫu, không vượt ngày |
| B-2A-07 · Tiền xử lý ML | Dùng đặc tả biến, lập phương án thiếu, mã hóa, chuẩn hóa theo nhóm | Kế hoạch nêu cách xử lý, phạm vi fit và transform từng fold, không điền nhãn |
| B-2A-08 · Kiểm định theo thời gian | Chia các ngày train thành các fold rolling-origin | Bảng ngày huấn luyện, ngày đánh giá, số mẫu và kiểm tra ranh giới từng fold |
| B-2A-09 · Thiết kế thực nghiệm | Dùng các mẫu và fold đã mô tả, quy định baseline, mô hình, metric và mẫu so sánh | Giao thức đánh giá tái lập được, ghi cách xử lý thiếu baseline và báo cáo độ phủ |
| B-2A-10 · Chuẩn bị triển khai | Tổng hợp giao thức và rà mục 7. Nếu cần, chuẩn bị cấu trúc mã trong `modeling/` và dependency riêng | Checklist leakage, câu hỏi cần Kiên duyệt và cách chạy kiểm tra tạo mẫu nếu đã viết mã |

**Đặc tả B-2A-04.** Phân loại target, identifier, biến tĩnh, biến lịch, giao thông, thời tiết, lag, rolling, lịch sử, biến bị loại và biến có nguy cơ leakage. Ghi rõ khóa nhóm, cửa sổ và điểm cắt. Loại `oneway`, `road_closure`, `ci_raw`, các cờ QC và mask khỏi X. Giữ nguyên bảng nguồn.

**Quy trình B-2A-05 đến B-2A-07**

1. Định nghĩa `t` là lúc phát dự báo theo giờ Việt Nam, nhãn là CI công bố tại `t+15 phút`. Phân biệt thời điểm đo, giờ nhận và giờ xử lý xong. Khi chưa xác minh được `received_at`, tạm chỉ xét dữ liệu động đo đến `t−5 phút`, kiểm tra độ nhạy với `t−10 phút`. Đây là giả định, chưa chứng minh dữ liệu đã sẵn sàng. Nếu biết dữ liệu đến muộn, loại khỏi X tại `t`.
2. Ghép đúng hướng, ngày địa phương và timestamp. Bắt đầu từ khóa lịch, yêu cầu thời điểm nhãn nằm trong phiên và `valid_ci=true` tại dòng nhãn. Không ghép qua đêm, không dịch dòng sau khi bỏ thiếu, không nội suy nhãn. Với mỗi lag, tra đúng giờ thay vì lấy dòng gần nhất.
3. Đếm số khóa ban đầu, số còn sau giới hạn thời gian, ghép nhãn, kiểm tra nhãn, ghép biến khả dụng và áp dụng quy tắc thiếu. Ghi số loại và lý do theo bước, ngày, fold và kịch bản độ trễ. Tách số đo thực tế khỏi ước tính.
4. Kiểm tra tính đủ của lịch và hạ tầng. Với giao thông, thời tiết và lịch sử, mô tả khi nào giữ thiếu, khi nào loại mẫu hoặc thử bù bằng dữ liệu đã có. Chỉ fit phép biến đổi có học trong phần huấn luyện từng fold.

**Đánh giá B-2A-08 và B-2A-09.** Mở rộng dần khối ngày huấn luyện, đánh giá trên khối ngày kế tiếp bên trong train. Persistence dùng CI gần nhất thực sự khả dụng theo quy tắc độ trễ. Historical Mean dùng các ngày quá khứ hợp lệ theo hướng và mốc nhãn, nêu quy tắc khi ít lịch sử. Dự kiến Ridge Regression, Random Forest và HistGradientBoosting. So sánh trên cùng khóa đánh giá, báo cáo mẫu số và độ phủ riêng. Chưa yêu cầu huấn luyện hay so sánh toàn bộ mô hình.

## 7. Quy tắc sử dụng dữ liệu và phòng tránh leakage

- Chỉ dùng train. Không mở validation hoặc restricted test, kể cả báo cáo thống kê hai tập này. Kiên quản lý quyền truy cập. Chốt giao thức trước validation và khóa phương pháp trước test.
- Chọn cờ theo câu hỏi. Không áp dụng `model_ready` hay `dropna` toàn bảng, không mặc định điền thiếu. Tỷ lệ thiếu hoặc không hợp lệ bằng số khóa không đạt cờ chia tổng khóa sau bộ lọc, trước khi lọc cờ. Mẫu số bằng 0 thì không tính tỷ lệ.
- Không dùng toàn bộ 90 cột làm X. Không dùng chỉ số hoặc cờ tiết lộ nhãn. Không dùng dữ liệu tương lai, kể cả hướng khác. Không cộng trùng cửa sổ mưa 15 phút giữa các mốc 5 phút.
- Không random split. Mỗi fold giữ một ngày trọn vẹn ở một phía, ngày huấn luyện cuối phải trước ngày đánh giá đầu. Loại cửa sổ nhãn vượt ranh giới. Chỉ dùng lịch sử có sẵn tại từng lần dự báo. Sau ngày vắng 23/11, dịch 37 dòng có thể sai ngày.
- Không fit imputer, scaler, encoder, chọn biến hoặc ngưỡng trên toàn train trước CV. Các ngưỡng IQR từ báo cáo chỉ phục vụ chẩn đoán.

## 8. Quy trình làm việc trên GitHub

Phase 2A đang ở nhánh [feat/data-analysis-pipeline](https://github.com/kienhuynh22/HCM-Traffic/tree/feat/data-analysis-pipeline), **chưa merge vào master**. Đọc trực tiếp tài liệu trên nhánh này và dùng ZIP nhận riêng. Không cần pull master để tìm tài liệu.

| Người phụ trách | Nhánh | Thư mục và môi trường |
|---|---|---|
| Kiên | `feat/data-analysis-pipeline` | `analysis/`, `.venv-analysis` |
| Lộc | `feat/dashboard-report` | `dashboard/`, môi trường riêng |
| Hiển | `feat/ml-experiments` | `modeling/`, `.venv-modeling` |

1. Làm việc trên nhánh cá nhân trong monorepo. Ghi dependency riêng. Không sửa collector hoặc workflow.
2. Kiểm tra `git status -sb`, chỉ stage tệp công khai đúng phạm vi, xem `git diff --cached` trước commit. Không đưa CSV dữ liệu, ZIP, raw, SQLite, holdout, API key, bí mật, link chia sẻ nội bộ hoặc báo cáo chi tiết từng quan sát lên GitHub.
3. Nếu tạo PR, chọn **base repository `kienhuynh22/HCM-Traffic`, base branch `master`**. Đây là fork, tránh chọn nhầm `HienGuit/HCM-Traffic`. Ghi phạm vi, phiên bản và cách kiểm tra.
4. Gửi kết quả qua PR cho phần công khai hoặc qua kênh nội bộ cho tài liệu riêng. Kiên cập nhật bảng dưới đây. Không tạo thêm tệp phân công riêng cho từng người.

## 9. Sản phẩm bàn giao và tiêu chí nghiệm thu

Kiên đối chiếu từng sản phẩm với tiêu chí mục 6, ghi kết quả đạt hoặc cần sửa và vấn đề còn mở. Dấu “—” nghĩa là chưa có thông tin. Mỗi nhóm mã chỉ chuyển sang đạt khi đủ các mục trong nhóm.

### Theo dõi Huỳnh Chí Kiên

| Phụ trách | Mã | Trạng thái | Sản phẩm | Commit/PR | Kiểm tra | Còn tồn tại |
|---|---|---|---|---|---|---|
| Kiên | K-2A-01 | Hoàn thành | Pipeline, hai ZIP | [63a9c46](https://github.com/kienhuynh22/HCM-Traffic/commit/63a9c469f2e0a0d12e92f2d3f0046d953c0f3746) | 21/21, hash khớp | Chưa gửi |
| Kiên | K-2A-02 | Chưa gửi | Link và ZIP riêng | — | — | Gửi từng người |
| Kiên | K-2A-03 | Chờ phản hồi | Đối chiếu và giải đáp | — | — | Hai xác nhận |
| Kiên | K-2A-04 | Cần kiểm tra | Ghi nhận trạng thái thu | — | — | Chưa xác minh dừng |
| Kiên | K-2A-05 | Chờ sản phẩm | Kết quả nghiệm thu | — | — | Rà hai bộ sản phẩm |

### Theo dõi Nguyễn Hữu Bảo Lộc

| Phụ trách | Mã | Trạng thái | Sản phẩm | Commit/PR | Kiểm tra | Còn tồn tại |
|---|---|---|---|---|---|---|
| Lộc | A-2A-01 | Chờ ZIP A | Xác nhận dữ liệu | — | — | Mục 5 |
| Lộc | A-2A-02 đến 05 | Chưa nghiệm thu | DOCX cập nhật, phần chất lượng và minh họa | — | — | Đối chiếu mẫu số |
| Lộc | A-2A-06 | Chưa nghiệm thu | Wireframe và bảng KPI | — | — | Kiểm tra cờ và bộ lọc |

### Theo dõi Nguyễn Gia Hiển

| Phụ trách | Mã | Trạng thái | Sản phẩm | Commit/PR | Kiểm tra | Còn tồn tại |
|---|---|---|---|---|---|---|
| Hiển | B-2A-01 | Chờ ZIP B | Xác nhận dữ liệu | — | — | Mục 5 |
| Hiển | B-2A-02 đến 04 | Chưa nghiệm thu | Rà đề xuất và đặc tả biến | — | — | Kiểm tra proxy |
| Hiển | B-2A-05 đến 07 | Chưa nghiệm thu | Quy trình nhãn, tiền xử lý, bảng số mẫu | — | — | Thời điểm khả dụng |
| Hiển | B-2A-08 đến 10 | Chưa nghiệm thu | Giao thức đánh giá, checklist và câu hỏi | — | — | Rà fold và baseline |

## 10. Timeline và deadline

Tất cả mốc theo giờ Việt Nam năm 2026. Lịch Phase 2A dưới đây cập nhật phần việc ngày 15–16/12 trong kế hoạch tổng thể. Không yêu cầu hoàn thành hồi tố.

| Mốc | Yêu cầu |
|---|---|
| Tối 15/12 | Kiên phát hành tài liệu, gửi link nhóm và từng ZIP riêng |
| 16/12 | Lộc và Hiển xác minh dữ liệu trước khi thực hiện mục 6. Kiên hỗ trợ và có thể chuẩn bị Phase 2B song song trong lượt tiếp theo |
| **20:00 ngày 16/12** | **Mốc nghiệm thu Phase 2A nội bộ đề xuất**. Gửi sản phẩm và ghi rõ vướng mắc còn lại |
| 18:00 ngày 22/12 | Khóa bản nộp nội bộ của nhóm |
| **20:00 ngày 22/12** | **Hạn nộp chính thức của môn DS111** |

## 11. Checklist hoàn thành Phase 2A

- [x] Kiên hoàn tất tiền xử lý chung, kiểm thử, đóng gói và kiểm tra hash tại nguồn.
- [ ] Kiên gửi link phân công và hai ZIP riêng.
- [ ] Lộc và Hiển xác nhận kết quả mục 5 với Kiên.
- [ ] Lộc gửi DOCX, thiết kế dashboard và bảng đối chiếu KPI.
- [ ] Hiển gửi đặc tả biến, quy trình nhãn và tiền xử lý, số mẫu, giao thức đánh giá, checklist leakage và điểm cần xác nhận.
- [ ] Kiên ghi nhận trạng thái dừng thu, kiểm tra cách ly holdout và cập nhật kết quả nghiệm thu.

## 12. Điều kiện chuyển sang Phase 2B

Kiên rà hai xác nhận dữ liệu, đối chiếu sản phẩm với tiêu chí, xử lý sai lệch ảnh hưởng phân tích và ghi quyết định chuyển giai đoạn. Có thể chuẩn bị song song khi Kiên yêu cầu. Phase 2B tập trung EDA trên train, giữ nguyên phạm vi, cờ chất lượng và ứng viên IQR. Chuyển giai đoạn không mở quyền truy cập holdout.
