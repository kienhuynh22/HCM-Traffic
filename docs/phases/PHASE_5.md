# Phase 5 · Phân tích toàn kỳ và tích hợp dashboard

**Trạng thái** — Kế hoạch sau khi khóa đánh giá ML. Chờ Kiên cấp quyền triển khai.

## Phạm vi và quản trị

Mô tả mức ùn tắc và biến thiên trong khung 16:00–19:00 ICT, cách 5 phút trên 12 hướng main12. Research gồm 24 ngày quan sát từ 19/11 đến 13/12/2026, thiếu trọn ngày 23/11. Giữ mốc thiếu trong lịch ngày đã thu. Không suy rộng cho cả ngày hoặc toàn thành phố.

Sau khi được phép, dựng bản phân tích riêng từ ba phân vùng bất biến của Phase 1B, giữ nguồn từng khóa và áp dụng cùng quy tắc Phase 2A. Giữ ô thiếu, dùng cờ hợp lệ riêng theo chỉ tiêu và công bố mẫu số. Không áp dụng imputation ML. Giữ nguyên mọi guard, phân vùng, mô hình và điểm đã khóa. Không dùng kết quả toàn kỳ để điều chỉnh hay đánh giá lại ML.

## 5A · Phân tích nghiên cứu

| Nhóm | Sản phẩm dự kiến |
|---|---|
| P5-01–02 | Bảng chất lượng, bản đồ nhiệt thiếu dữ liệu, phân phối CI, tốc độ và thời tiết |
| P5-03–05 | Đường diễn biến theo giờ, cực trị trong khung quan sát và chênh lệch hai chiều ghép cùng mốc |
| P5-06–07 | So sánh theo ngày thường và cuối tuần, đối chiếu mưa trên các hướng và mốc có đủ hai trạng thái |
| P5-08–10 | Phụ lục hạ tầng theo hướng và cụm đường, Pearson và Spearman, phụ thuộc theo độ trễ trong ngày |
| P5-11–13 | Kiểm tra độ nhạy, khoảng bootstrap theo ngày và tổng hợp phát hiện kèm giới hạn |

Phân biệt trọng số theo quan sát, hướng và ngày. Giữ các phép đo lặp trong cùng ngày khi bootstrap chênh lệch theo loại ngày. Phân tích hạ tầng mang tính mô tả do số đường ít và hai chiều có liên hệ. Chỉ dùng phiên đủ mốc để kiểm tra độ nhạy vì loại phiên thiếu có thể gây thiên lệch. Không diễn giải tương quan thành nhân quả.

## 5B · P5-14 và bàn giao

- **Huỳnh Chí Kiên** kiểm tra nguồn, dựng analytical, bảng, hình, manifest và bản xuất dashboard riêng theo phiên bản.
- **Nguyễn Gia Hiển** đối chiếu phần trình bày kết quả ML với hồ sơ đã khóa.
- **Nguyễn Hữu Bảo Lộc** tích hợp theo [hợp đồng dashboard](DYNAMIC_DASHBOARD.md), đối chiếu KPI và hoàn thiện báo cáo, slide.

Research giữ đúng lịch nghiên cứu. Operational chỉ gồm phiên đã kiểm định trong 14–15 và 20–24/12/2026 nếu có. All Available Data chỉ hợp nhất tại dashboard. Dữ liệu vận hành không tham gia nghiên cứu. Tham chiếu lịch sử mặc định dùng Research sau nghiệm thu. Khi đổi phạm vi, giữ cố định kết quả ML và kết luận thống kê chính thức. Gắn REPLAY khi phát lại, chỉ dùng LIVE khi có nguồn thực đang cập nhật được xác minh.

## Tiêu chí nghiệm thu

- [ ] Khớp checksum, schema, lịch, registry, khóa duy nhất, nguồn từng phân vùng và cờ chất lượng.
- [ ] Tái tạo được bảng và hình với môi trường, phiên bản và seed đã ghi. Kiểm tra độc lập mẫu số, trọng số và phép ghép.
- [ ] Truy được mỗi kết luận về bảng đã duyệt. Phân biệt phân tích toàn kỳ với khám phá train.
- [ ] Dashboard khớp bảng nguồn, phân biệt thiếu với 0, hoạt động khi thiếu phiên vận hành và giữ nguyên kết quả cố định.
- [ ] Kiên duyệt gói nội bộ trước bàn giao. Không công khai dữ liệu hay artifact nội bộ.
