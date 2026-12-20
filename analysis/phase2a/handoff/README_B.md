# Phase 2A · Nguyễn Gia Hiển

Kiên đã hoàn tất tiền xử lý chung. Hiển phụ trách câu hỏi ML, nhãn, đặc trưng, tiền xử lý chuyên biệt, huấn luyện và đánh giá trong modeling/ với môi trường riêng. Chưa chốt target, thời điểm ra quyết định hay horizon. Chỉ sử dụng nội bộ nhóm.

Giải nén riêng. Đọc [báo cáo chất lượng](preprocessing_report.md), [từ điển](dictionary.csv), [schema](schema.json) và [hướng dẫn chống leakage](ML_LEAKAGE_GUIDE.md). Đọc analytical.csv theo UTF-8 BOM, giữ ID dạng chuỗi, phân tích true/false tường minh. Ô đo trống khác số 0. Giữ observation_id để đối chiếu dự đoán.

## Chọn mẫu

Gói chỉ gồm 14 ngày train từ 19/11 đến 03/12/2026 theo giờ Việt Nam. Không tự truy cập validation (04–09/12) hoặc test (10–13/12). Chốt giao thức với Kiên trước validation, khóa phương pháp trước test. Không dùng cả 90 cột làm feature. Danh sách mặc định rỗng.

Nếu nhãn là CI, kiểm tra valid_ci của **dòng nhãn**. Tương tự dùng valid_speed cho tốc độ, valid_weather cho cặp thời tiết. valid_all_metrics chỉ phù hợp nếu cần cả ba nhóm. Với nhãn mất dữ liệu phải giữ cả trường hợp thiếu. Không điền nhãn, không lọc mặc định theo model_ready, không dùng cờ của dòng nhãn làm đầu vào. Báo cáo số khóa bị loại và tiêu chí theo từng bài toán.

## Kiểm định theo thời gian

Không random split. Với dự báo ngày tương lai, sắp xếp ngày địa phương, mở rộng khối huấn luyện theo thời gian và đánh giá trên khối ngày kế tiếp trong train. Trong mỗi lần chia, giữ mọi hướng và mốc của cùng một ngày ở cùng một phía. Kiểm tra ngày train lớn nhất nhỏ hơn ngày đánh giá nhỏ nhất. Loại cửa sổ nhãn vượt ranh giới hoặc chồng lấp không hợp lệ, áp dụng khoảng cách nếu horizon yêu cầu. Fit lại từng bước có học trong phần train của từng fold. Ghi rõ khoảng thời gian, mẫu số, baseline và thời điểm khả dụng trước khi so sánh.
