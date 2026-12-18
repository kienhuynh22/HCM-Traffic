# Chuẩn bị kiểm định 3B.1 · SYNTHETIC ONLY

`real_data_access=false` · `validation_locked=true` · `test_locked=true` · `approval=false`

Chạy từ gốc repo trong PowerShell với Python 3.11. Chỉ dùng thư viện chuẩn. Các tùy chọn cô lập Python, bỏ nạp site và không ghi bytecode. Bộ kiểm thử gọi đích danh hai module, không dò bộ test của repo.

```powershell
& .\.venv-analysis\Scripts\python.exe -I -S -B .\analysis\validation_prep\run_tests.py
if ($LASTEXITCODE -ne 0) { throw "Synthetic tests failed" }
& .\.venv-analysis\Scripts\python.exe -I -S -B .\analysis\validation_prep\cli.py
if ($LASTEXITCODE -ne 0) { throw "Synthetic run failed" }
```

CLI không nhận nguồn, đường dẫn hay tham số mở dữ liệu. Mỗi lần gọi tạo hai vùng tạm khác nhau, so SHA-256 của nội dung tổng hợp đã chuẩn hóa, dọn fixture và ghi một JSON mới dưới `.local/qa/phase3b_1_validation_synthetic/`. Tên file tăng dần. Trường `run_sha256` băm nội dung trước khi thêm trường này. Không so với hash toàn file. Báo cáo chỉ có số tổng hợp, ngày giả, dấu vết fit và hash. Không có CSV bàn giao hoặc giấy duyệt.

## Phạm vi

- [Giao thức chính thức](../../docs/phases/PHASE_3B_1.md) là căn cứ. Mốc giờ ICT dùng UTC+7 cố định cho lịch giả Asia/Ho_Chi_Minh năm 2031. Seed cơ sở 42, dòng ngẫu nhiên cho mask đánh giá tách riêng. Hạn mức nhãn thiếu ở các khối train là 95, 45, 49, 22. Sáu ngày đánh giá giả bỏ 79 nhãn theo lựa chọn thử nghiệm. Chỉ fixture đủ cỡ kiểm số chuẩn, scorer suy mẫu số từ khóa có nhãn.
- `fixtures.py` sinh dữ liệu từ khóa giả và ấn định mask. `timing.py` kiểm metadata nguồn, lag, lịch sử và ngày fit. `mock_run.injected_error` tái tạo tín hiệu đích giả và thêm sai số có chủ đích để thử công thức tính điểm. Không lấy kết quả này làm bằng chứng chống leakage. Riêng `MockTree` là hàm thử đơn giản lấy trung bình đầu vào khả dụng từ traffic, thời tiết và các hướng khác, không nhận nhãn. Kiểm tra cả thay đổi sau cutoff và đối chứng dương tại cutoff. Spy lấy ngày từ các hàng có giá trị đi vào bước fit giả. Không có huấn luyện, tuning hoặc tái hiện thuật toán của Hiển. P trong fixture là lag đúng mốc, H là trung bình giả của phần fit trước ngày xét. Cơ chế này chỉ thử đường đi khi thiếu, không xác nhận chính sách lịch sử hay hệ số B3 thật.
- `sources.py` chỉ dùng vùng tạm của lượt chạy. Manifest riêng ngoài hai CSV ghi nhãn synthetic, nguồn, phiên bản, số dòng và hash. Kiểm tra tên, danh tính file, link, hash và metadata trước khi parse. `external_source` từ chối vô điều kiện. Đây là kiểm soát phạm vi ứng dụng, không phải sandbox chống mã tùy ý chạy cùng quyền.
- `csv_v1.parse_tables` là giao diện bộ nhớ sau kiểm tra nguồn. Cần khóa và Y chuẩn độc lập, danh sách mã đăng ký và tham chiếu riêng cho B1 raw vì CSV dự báo không có các dòng thiếu phủ của B1 raw. Không tự suy raw từ điểm đã công bố. Khi tích hợp phải có bằng chứng riêng cho raw. Nếu đổi đồng thời nhãn scenario trong dự báo và bảng điểm tương ứng, hai file có thể vẫn khớp. Cần tái lập từ mã đã ghim hoặc có dự báo tham chiếu theo từng kịch bản. Khi thiếu dự báo B1 raw riêng, bộ kiểm dừng trước khi xác nhận MAE/RMSE.
- `registry.py` kiểm cấu trúc nội bộ, hash cấu hình giả và dấu vân tay hồ sơ. Hash code và feature chỉ đối chiếu với định danh giả cố định trong bộ nhớ. Chúng không xác thực mã nguồn thật. Khóa áp dụng cho cấu hình chung giữa hai scenario. Tham số học được khi fit riêng từng fold và scenario có thể khác nhau. Các giá trị minh họa không áp thêm định dạng bắt buộc cho cộng sự. `scoring.rehearsal` chỉ sắp thứ tự thử trên t−5, dùng riêng sáu ngày giả. `guarded_ranking` luôn bị chặn ngoài mock trong unittest. Cần kiểm mã, nguồn, phiên bản, tham số, provenance và phê duyệt thật ở một lượt khác.
- `report.py` ghi MAE gộp, RMSE gộp, MAE từng ngày và trung bình đều ngày, n, coverage, số fallback, từng fold và all. Không cộng all với các fold riêng. Không coi điểm hay xếp hạng giả là khuyến nghị mô hình.

Chưa mở 3B.2. Không nạp dữ liệu thật vào bộ này.
