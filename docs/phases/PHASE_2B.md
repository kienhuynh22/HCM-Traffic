# DS111 · HCM-Traffic · Phân công Phase 2B

> **Hạn bàn giao sản phẩm của Lộc và Hiển là 23:59 thứ Năm 17/12/2026, giờ Việt Nam (UTC+7), trước 00:00 ngày 18/12/2026.**
>
> Lịch này thay thế mọi lịch 2B cũ. Bắt đầu ngay, làm song song và nộp độc lập. Không chờ Kiên duyệt hoặc merge PR.

| Phụ trách | Đầu vào | Việc bắt buộc | Sản phẩm và cách nộp | Hạn bàn giao |
|---|---|---|---|---|
| Nguyễn Hữu Bảo Lộc | Gói A 2A và 2B, DOCX và thiết kế hiện có | A-2B-01 đến 04 · dashboard offline, KPI, mưa, báo cáo | Gửi Kiên link PR hoặc commit, lệnh dựng, bảng kiểm và gửi riêng DOCX, HTML | **23:59 thứ Năm 17/12/2026 (UTC+7)** |
| Nguyễn Gia Hiển | Gói B 2A và 2B, giao thức 16/12 | B-2B-01 đến 06 · kiểm tra dữ liệu, nhãn, biến, đánh giá và kiểm thử | Gửi Kiên link PR hoặc commit, hướng dẫn, kết quả, bảng mẫu và điểm. Gửi Lộc phương pháp mục 3.2 | **23:59 thứ Năm 17/12/2026 (UTC+7)** |
| Huỳnh Chí Kiên | [EDA train đã rà soát](https://github.com/kienhuynh22/HCM-Traffic/commit/9b12f178c3512ccd99af6d26f41fb6ebb4b82d84) và hai gói 2B đã chuẩn bị | Gửi riêng đúng gói, giải đáp sai lệch, đối chiếu KPI và kiểm tra leakage | Duyệt sản phẩm và cập nhật trạng thái tại đây | Khi nhận từng phần |

Lộc đã bàn giao DOCX và thiết kế, đồng thời báo có bản dựng thử. Hiển đã bàn giao giao thức ML. Cả hai được triển khai 2B ngay. Chưa xác nhận việc nhận ZIP 2B hoặc hoàn thành 2B của từng người.

## Dữ liệu và cách kiểm tra

Chỉ dùng `analytical.csv` trong ZIP [Phase 2A](PHASE_2A.md) của mình làm nguồn quan sát. Kiên gửi riêng gói bổ sung 2B cho từng người.

| Người nhận | ZIP 2A chứa dữ liệu | ZIP 2B bổ sung |
|---|---|---|
| Lộc | `phase2a_A_main12_train_20261213_v1.zip` | `phase2b_A_eda_train_20261213_v1.zip` |
| Hiển | `phase2a_B_main12_train_20261213_v1.zip` | `phase2b_B_eda_train_20261213_v1.zip` |

Trên Windows, chạy lệnh sau trong PowerShell tại thư mục lưu hai ZIP của mình. So với SHA-256 ở mục 5 của Phase 2A và mã Kiên gửi riêng cho 2B. Giải nén từng gói vào thư mục riêng, kiểm tra `SHA256SUMS.txt` theo README của 2B.

```powershell
Get-FileHash -Path .\phase2*.zip -Algorithm SHA256 | Format-List Path,Hash
```

Trong thư mục giải nén 2A, chạy `Get-FileHash -LiteralPath .\analytical.csv -Algorithm SHA256`. SHA-256 của CSV phải bằng

```text
8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd
```

**Nếu hash sai, dừng sử dụng gói liên quan và báo Kiên trước khi tiếp tục.**

- Bản `20261213_main12_v1` có 14 ngày train từ 19/11 đến 03/12/2026, vắng 23/11. Giữ 6.216 khóa × 90 cột, 12 hướng × 37 mốc/ngày, kể cả 12 khóa missed lúc 16:00 ngày 26/11.
- Toàn kỳ có 24 ngày thu đến hết 13/12. Không thêm 14–15/12. Không mở validation chính thức 04–09/12 hoặc test 10–13/12, kể cả thống kê hai tập này.
- Chọn riêng `valid_ci`, `valid_speed`, `valid_weather` theo chỉ tiêu. Không lọc chung bằng `model_ready` hay `valid_all_metrics`. Giữ số 0 hợp lệ, không thay CI thiếu bằng 0 hay `ci_raw`.

## Nguyễn Hữu Bảo Lộc · `feat/dashboard-report` · `dashboard/`

- [ ] **A-2B-01 · Dashboard v1.** Tiếp tục bản dựng Python, HTML tĩnh và Plotly.js. Ngắt mạng và mở thử `dashboard_train.html` với thư viện có sẵn offline. Hiện rõ “Train · 14 ngày”, bộ lọc ngày, loại ngày, hướng, giờ, mưa và nút đặt lại. Giữ năm biểu đồ gồm chuỗi thời gian, ngày thường/cuối tuần, xếp hạng hướng, heatmap và phân bố theo mưa. Không nối qua đêm hoặc dựng dữ liệu 23/11. Phân biệt thiếu với 0 và hiện n hợp lệ/N khóa sau bộ lọc cho từng chỉ tiêu.
- [ ] **A-2B-02 · Đối chiếu KPI.** Dùng `dashboard.csv` và `KPI_dictionary.md` trong ZIP A 2B. Lập bảng gồm bộ lọc, kỳ vọng, thực tế và đạt/chưa đạt cho toàn train, một hướng, một ngày × hướng theo mẫu, kết quả rỗng và reset. Khi rỗng, hiển thị không có dữ liệu. Khi bỏ lọc hoặc reset, kiểm tra 6.216 khóa, 5.948 CI, 5.840 tốc độ, 6.164 thời tiết và 5.791 đủ cả ba. So trung bình chưa làm tròn với CSV của Kiên. KPI toàn train tính theo dòng hợp lệ. Với so sánh ngày thường/cuối tuần, tính trung bình từng ngày × mốc trước, sau đó lấy trung bình đều các ngày đóng góp ở từng mốc theo loại ngày và hiển thị số ngày.
- [ ] **A-2B-03 · Mưa.** Theo `eda_report.md` đã rà soát trong ZIP A, trình bày riêng hiệu mưa trừ khô thô và hiệu chuẩn hóa theo hướng × mốc. Có thể dùng bảng tĩnh ghi rõ “Toàn train · không đổi theo bộ lọc”. Không cộng trùng cửa sổ mưa 15 phút hoặc suy luận nhân quả.
- [ ] **A-2B-04 · DOCX.** Cập nhật bản hiện có, sửa IE313 thành DS111, ghi đủ ba tên ở chân trang và giữ mục tiêu hồi quy CI +15 phút. Giữ 5–10 trang nội dung chính, rút gọn hoặc chuyển bảng mô tả 15 cột và Bảng 4 sang phụ lục nếu cần. Bổ sung EDA sơ bộ, phân biệt đỉnh CI trung bình gộp lúc 17:55 với hai mốc thường đạt đỉnh theo ngày là 17:45 và 17:50. Phối hợp Hiển viết mục 3.2 và nộp bản thảo đúng hạn dù chưa có kết quả ML cuối.

**Nộp cho Kiên** link mã và template sạch, lệnh dựng, bảng kiểm KPI và kết quả thử offline. Gửi riêng DOCX cập nhật và `dashboard_train.html` đã nhúng dữ liệu.

## Nguyễn Gia Hiển · `feat/ml-experiments` · `modeling/`

- [ ] **B-2B-01 · Xác nhận trước thực nghiệm.** Gửi Kiên SHA-256 ZIP B 2A và `analytical.csv`, xác nhận kích thước, khóa ngày × hướng × mốc duy nhất và số đếm mask như A-2B-02. Đối chiếu ZIP B 2B và tiếp tục đặc tả ngày 16/12.
- [ ] **B-2B-02 · Nhãn và thời điểm khả dụng.** Với t từ 16:00 đến 18:45 cách 5 phút, ghép chính xác timestamp cùng ngày và hướng để lấy `ci(t+15 phút)`. Chỉ nhận nhãn có `valid_ci` tại dòng đích, không điền nhãn. Giả định dữ liệu động có đến t−5 phút, thử thêm t−10 phút cho cả giao thông, thời tiết và hướng khác. Ghi rõ giả định này. Không dịch hàng sau khi bỏ thiếu, nối qua đêm hoặc yêu cầu đủ 37 mốc.
- [ ] **B-2B-03 · Biến đầu vào.** Ưu tiên lag CI, tuổi quan sát, rolling, lịch, hướng và lịch sử. Phân biệt đầu phiên chưa có lịch sử, thiếu các mốc đầu phiên, thiếu lag chính xác nhưng còn quan sát cũ và đủ lag. Loại cờ QC, `ci_raw`, `oneway`, `road_closure` và thông tin tương lai khỏi X. Không cộng dồn thời tiết lặp. Fit imputer, encoder và scaler riêng trên train từng fold. Mọi mức dự phòng lịch sử, kể cả trung bình toàn cục làm biến, chỉ dùng ngày thuộc train fold trước ngày dự báo. Ngày đầu giữ thiếu kèm chỉ báo hoặc dùng giá trị khởi tạo cố định có ghi rõ.
- [ ] **B-2B-04 · Ba fold mở rộng.** Giữ trọn ngày thu, bỏ qua ngày vắng 23/11, không chia ngẫu nhiên. Dùng lịch bên dưới và ghi số nhãn thực tế. Tổng dự kiến 3.148 khóa đánh giá nội bộ trong train. Validation chính thức vẫn đóng.

| Fold | Huấn luyện | Đánh giá nội bộ | Nhãn dự kiến |
|---|---|---|---:|
| 1 | 19–25/11 | 26–28/11 | 1.179 |
| 2 | 19–28/11 | 29/11–01/12 | 1.175 |
| 3 | 19/11–01/12 | 02–03/12 | 794 |

**Đối chiếu B-2B-02.** Từ 5.712 khóa ứng viên dự kiến có 5.501 nhãn hợp lệ. Trên tập nhãn hợp lệ, đếm **ba nhánh riêng** gồm 5.106 có CI đúng t−5, 5.301 có CI cùng phiên đến t−5 và 4.430 đủ ba lag theo đặc tả. Không lọc nối tiếp ba nhánh. Giải thích sai lệch nếu có, không ép số.

- [ ] **B-2B-05 · Thực nghiệm.** Chạy B1 Persistence, B2 Historical Mean, B3 Hybrid Persistence–History và Ridge. Fit α của B3 trong [0,1] bằng train từng fold với lịch sử chỉ từ quá khứ. Báo riêng B1 nguyên bản cùng độ phủ và B1 có dự phòng lịch sử để so trên cùng khóa. Với cả hai độ trễ, báo MAE chính, RMSE phụ, N và độ phủ từng fold, MAE gộp và MAE cân bằng theo ngày. Không loại mẫu khó để cải thiện điểm. Để Random Forest, HistGradientBoosting và tuning trên validation chính thức sang Phase 3.
- [ ] **B-2B-06 · Kiểm thử và phối hợp.** Thử biên phiên, 16:00 ngày 26/11, ngày vắng, timestamp thiếu và xác nhận tập huấn luyện và đánh giá trong từng fold không giao ngày. Thay dữ liệu sau thời điểm cắt rồi kiểm tra biến tại t vẫn giữ nguyên. Gửi Lộc đoạn phương pháp ngắn cho mục 3.2.

**Nộp cho Kiên** link PR hoặc commit, hướng dẫn chạy và dependency, kết quả kiểm thử, bảng đếm mẫu, bảng điểm và vấn đề còn mở. Nếu cần chia sẻ dữ liệu chi tiết, chỉ gửi riêng.

## Checklist nộp sản phẩm

- [ ] Kiên gửi đúng ZIP 2B riêng cho từng người. Lộc và Hiển phản hồi kết quả kiểm tra hash.
- [ ] Kiểm tra diff trước commit. Chỉ đưa mã, template sạch và hướng dẫn công khai lên Git. Không commit dữ liệu, ZIP, HTML nhúng dữ liệu, dự đoán từng dòng, bí mật, link chia sẻ riêng hoặc DOCX nội bộ.
- [ ] Nếu mở PR, chọn base **kienhuynh22/HCM-Traffic → master**. Kiểm tra để tránh chọn nhầm `HienGuit/HCM-Traffic`.
- [ ] Mỗi người gửi Kiên một tin theo mẫu dưới đây. Nếu còn vướng, nộp phần chạy được kèm việc thiếu và nguyên nhân. Không tự đánh dấu hoàn thành. Kiên cập nhật file chung sau review, không tạo file phân công riêng.
- [ ] **Lộc và Hiển nộp độc lập chậm nhất 23:59 thứ Năm 17/12/2026 (UTC+7), trước 00:00 ngày 18/12/2026.**

## Mẫu tin bàn giao cho Kiên

```text
Họ tên và mã việc —
Link PR hoặc commit —
Lệnh chạy và dependency —
Kết quả kiểm tra, checksum và bảng đối chiếu —
Sản phẩm đã gửi riêng —
Việc còn thiếu và nguyên nhân —
```
