# Phòng tránh leakage theo bài toán

Lập danh sách cho phép từ đầu sau khi xác định đơn vị dự đoán, nhãn, thời điểm quyết định, horizon và thời điểm thực sự nhận được từng biến. Không cột nào mặc nhiên an toàn. Các vai trò dưới đây là khả năng cần rà soát, không phải đề xuất mô hình.

- **Target leakage.** Loại nhãn, biến dẫn xuất và proxy cùng mốc khỏi X. Ví dụ ci_raw có thể trùng ci, tốc độ và CI dùng chung nguồn. Nếu nhãn là lượng mưa, kiểm tra mã thời tiết và cửa sổ đồng thời. Với nhãn thiếu dữ liệu, cả trạng thái rỗng, cờ sẵn sàng, mã lỗi và độ phủ đều có thể tiết lộ kết quả.
- **Temporal leakage.** scheduled_at chỉ là giờ lịch. weather_valid_at và giờ kết thúc cửa sổ không chứng minh thời điểm nhận. Chỉ nối dữ liệu đã có và xử lý xong trước hoặc tại thời điểm quyết định. Nếu chưa xác minh được, loại khỏi đầu vào dự báo.
- **Tiền xử lý.** Không fit bộ điền thiếu, chuẩn hóa, mã hóa, chọn biến, PCA hay ngưỡng IQR trên toàn train trước CV. Fit trong train của fold, chỉ transform phần đánh giá. Các bảng thống kê toàn train chỉ dùng chẩn đoán.
- **Lịch sử.** Không dùng trung bình toàn kỳ, cửa sổ giữa tâm, backfill hoặc dòng nhãn trong thống kê quá khứ. Nối theo mã hướng và thời điểm lịch chính xác. Ngày 23/11 vắng nên shift 37 dòng không đảm bảo đúng một ngày. Ngày 24/11 không có dữ liệu hôm trước. Từ 19:00 đến 16:00 hôm sau là 21 giờ.
- **Nhóm ngày.** Với dự báo ngày tương lai, không cho một ngày xuất hiện ở cả train và validation của cùng fold. Không tận dụng phép đo tương lai của hướng khác. Khi đánh giá tuyến mới, rà soát thêm trùng đoạn và biến nhận diện địa lý.

## Bảng phân loại 90 cột

Diagnostic only là khuyến nghị cách ly khỏi X mặc định. Potential target proxy gồm cả tín hiệu có thể tiết lộ việc quan sát được nhãn. Kiểm tra thời điểm và nguồn độc lập trước mọi ngoại lệ.
