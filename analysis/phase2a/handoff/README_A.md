# Phase 2A · Nguyễn Hữu Bảo Lộc

Đây là dữ liệu **phát triển dashboard** và viết báo cáo phương pháp. Train có 14 ngày thu trong khoảng 19/11–03/12/2026, giờ Việt Nam. Toàn bộ nghiên cứu có 24 ngày thu. Ghi “Train · 14 ngày” trên hình và báo cáo hiện tại. Chỉ cập nhật dashboard cuối cùng khi đánh giá test đã hoàn tất và Kiên mở toàn bộ dataset.

Giải nén nguyên thư mục. Xem [báo cáo](preprocessing_report.md), [từ điển](dictionary.csv), [schema](schema.json) và [bảng cờ](tables/masks.csv). Nhập analytical.csv dạng CSV UTF-8 BOM, giữ ID dạng chuỗi, đọc true/false tường minh, ô đo trống là thiếu. Chỉ dùng nội bộ nhóm. Ghi nguồn TomTom Orbis, Open-Meteo và © OpenStreetMap contributors.

## Mẫu số và bộ lọc

Mỗi dòng là một hướng tại một mốc lịch. Nối bằng observation_id, phân biệt hướng bằng segment_direction_id. Dùng bộ lọc ngày, giờ và hướng trước khi tính số khóa N. Với từng phép đo, tỷ lệ thiếu hoặc không hợp lệ bằng 100 × (N − số dòng có cờ hợp lệ) / N. Nếu N bằng 0, hiện “không có dữ liệu”. Muốn đếm riêng ô trống thì đếm giá trị rỗng trước khi lọc cờ. Không lấy trung bình đơn giản các tỷ lệ có mẫu số khác nhau.

| Cờ | Cách dùng |
|---|---|
| valid_speed | Tính thống kê tốc độ km/h trên dòng đúng |
| valid_ci | Tính thống kê CI công bố trên dòng đúng |
| valid_weather | Đọc lượng mưa và mã thời tiết khi cả hai hợp lệ |
| valid_all_metrics | Chỉ dùng khi cần cả ba nhóm. Nếu chỉ cần hai, lấy giao hai cờ tương ứng |
| is_missed_slot | Hiện mốc lỡ, giữ khóa trong mẫu số độ đầy đủ |
| is_partial_slot | Chú thích phiên thiếu một phần, xét cờ riêng của phép đo |
| is_domain_violation | Rà soát với Kiên trước khi diễn giải, không xóa cả dòng |

CI là trung bình theo chiều dài của mức suy giảm tốc độ tương đối sau kiểm định. ci_raw là kết quả trước cổng công bố, không dùng bù CI. Không tự điền ô trống hoặc bỏ ứng viên IQR. Không cộng mưa lặp giữa các hướng hoặc các mốc 5 phút dùng chung cửa sổ 15 phút. Muốn tính tổng phải xác định điểm đo và cửa sổ không chồng lấp trước. Giữ khoảng trống 23/11 và tách từng buổi chiều. Mốc lỡ 26/11 lúc 16:00 vẫn có khóa.

## Viết báo cáo và trình bày

Có thể viết ngay phần nguồn, phạm vi 12 hướng, quy trình thu và chuẩn hóa, kiểm tra khóa, độ đầy đủ, chẩn đoán IQR và giới hạn mẫu train. Dùng PDF trong figures cho bản in, PNG cho slide. Nhãn hình rút gọn mã hướng theo bốn ký tự đầu sau P_. Hiển thị số quan sát hợp lệ bên cạnh mỗi chỉ tiêu. Chưa kết luận cho toàn kỳ hoặc toàn TP.HCM.
