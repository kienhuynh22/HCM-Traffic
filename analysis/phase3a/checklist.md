# DS111 · Kiên kiểm tra giao thức ML của Hiển

Nội bộ · Chờ xác minh toàn bộ. Các số dưới đây là mốc đối chiếu do Hiển cung cấp. Kiên chưa tạo mẫu ML hoặc chấm điểm. Yêu cầu giải thích sai lệch thay vì ép khớp.

| Chờ xác minh | Điều kiện đạt | Bằng chứng cần nhận |
|---|---|---|
| ☐ Nguồn | Chỉ dùng analytical train 2A đã khóa, đúng khóa, mask và checksum | SHA-256 ZIP B và CSV, log kiểm tra lưới, commit và lệnh chạy |
| ☐ Nhãn | CI(t+15 phút), t từ 16:00 đến 18:45, đúng timestamp cùng ngày và hướng, valid_ci tại nhãn, không điền thiếu | Test biên phiên, mốc lỡ 26/11, ngày vắng 23/11 và không nối qua đêm |
| ☐ Độ trễ | Tất cả biến động kể cả mưa và hướng khác có sẵn đến t−5 hoặc t−10 phút theo kịch bản. Không cộng trùng mưa | Bảng thời điểm khả dụng, kết quả thay dữ liệu sau cutoff cho thấy X tại t bất biến ở cả hai kịch bản |
| ☐ Thiếu lag | Phân biệt đầu phiên chưa có lịch sử, thiếu mốc đầu, thiếu lag chính xác nhưng có giá trị cũ và đủ lag. Không ép đủ phiên | Test timestamp bị khuyết, tuổi quan sát, ví dụ từng nhánh |
| ☐ Mẫu | 5.712 khóa theo lịch, 5.501 nhãn hợp lệ. Ba nhánh riêng t−5 gồm 5.106 đúng lag, 5.301 có lịch sử phiên và 4.430 đủ ba lag | Bảng đếm từng bước, nguyên nhân loại và phân bố theo ngày |
| ☐ CV nội bộ | Ngày thu 1–6 → 7–9, 1–9 → 10–12, 1–12 → 13–14. Không giao ngày trong mỗi fold. Chưa mở validation chính thức hoặc test | Danh sách ngày và kiểm tra khóa đánh giá phân biệt, dự kiến 1.179 + 1.175 + 794 = 3.148 |
| ☐ Lịch sử | Mọi thống kê lịch sử và fallback kể cả global mean chỉ dùng ngày trước thuộc train fold. Ngày đầu giữ thiếu có chỉ báo hoặc hằng số định trước | Truy vết ngày nguồn cho từng cấp dự phòng và test ngày đầu |
| ☐ Fit | Fit imputer, scaler, encoder và α của B3 trong [0,1] riêng trong train fold. X không có QC, ci_raw, oneway, road_closure hoặc tương lai | Danh sách biến, code fit/transform, log tập fit và α từng fold |
| ☐ So sánh | B1 Persistence nguyên bản báo riêng độ phủ. B1 kèm fallback, B2 Historical Mean, B3 Hybrid và Ridge cùng khóa, không loại mẫu khó | Kiểm tra tập khóa và bảng độ phủ, lý do thiếu dự đoán |
| ☐ Báo cáo | Hai cutoff có N, độ phủ, MAE chính, RMSE phụ từng fold, MAE gộp và MAE cân bằng ngày | Bảng điểm và công thức trọng số, test và ghi chú giới hạn |
