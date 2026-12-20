# Phase 6A · Phản biện độc lập và chuẩn bị bảo vệ

**Người phụ trách** Nguyễn Gia Hiển. Kiên tiếp nhận phát hiện, đối chiếu nguồn và duyệt sửa số liệu. Lộc cập nhật DOCX, slide và dashboard sau khi nhóm thống nhất.

## Sản phẩm và thời hạn theo giờ Việt Nam

| Hạn gửi Kiên | Sản phẩm |
|---|---|
| Trước 12:00 ngày 21/12/2026 | Báo cáo review độc lập, bảng sai lệch và bộ câu hỏi phản biện có trả lời, dẫn nguồn |
| Trước 10:00 ngày 22/12/2026 | Sau khi nhận bản tích hợp của Lộc, gửi bảng đối chiếu DOCX, slide, demo với kết quả đã khóa và danh sách lỗi còn mở |

Nếu thiếu bản tích hợp, báo ngay cho Kiên và ghi rõ phần chờ nguồn. Hoàn thành các phần độc lập trước. Nộp bài lúc 20:00 ngày 22/12/2026, báo cáo trên lớp ngày 25/12/2026.

## Phạm vi

Kiểm SHA-256 gói riêng `phase6a_Hien_independent_review_v1.zip` và từng tệp theo SHA256SUMS. Dùng bảng tổng hợp, tài liệu ML đã duyệt và [kết quả Phase 5](PHASE_5.md). Tự ghi nhận kết luận trước khi đọc phần gợi ý QA. Đối chiếu bằng phép tính trên bảng tổng hợp khi đủ dữ kiện. Ghi rõ khi không thể xác minh. Không yêu cầu dữ liệu từng dòng, không mở restricted, không chạy lại phân tích, huấn luyện, chọn mô hình hay đánh giá. Không sửa trực tiếp tài liệu gốc hoặc kết quả đã khóa. Không công khai gói.

### Danh mục phản biện

- [ ] Phân biệt 13 hướng thu và 12 hướng phân tích trên 8 đường. Kiểm ngày thiếu, 24 ngày quan sát, 37 mốc, khóa và mẫu số theo từng biến.
- [ ] Phân biệt thiếu số đo, thiếu mốc và loại phiên. Giải thích thiên lệch khi chỉ giữ 60/288 hướng-ngày đủ cả ba chỉ tiêu.
- [ ] Đối chiếu gộp theo hàng với cân bằng ngày, bootstrap nguyên ngày có phân tầng và bội số, bỏ từng ngày, giới hạn bốn cuối tuần.
- [ ] Đối chiếu Pearson, Spearman, ties, quan hệ CI–tốc độ cùng nguồn và giới hạn hạ tầng 12 hướng. Kiểm ảnh hưởng thành phần giờ và hướng lên mưa, cửa sổ lặp, số ô thay đổi.
- [ ] Kiểm lag theo đúng giờ, phụ thuộc trong phiên, đỉnh trung bình và đỉnh từng ngày. Không khẳng định nhân quả.
- [ ] Xác nhận thiết kế trên train, split 14/6/4, CV mở rộng, fit theo fold, dự báo 15 phút và độ trễ mô phỏng 5/10 phút. Phân biệt khoảng cutoff–đích 20/25 phút. Full24 chỉ sau đánh giá.
- [ ] Giải thích B3, trọng số và fallback, Random Forest, lựa chọn trên validation, refit 20 ngày, giới hạn test 4 ngày. Đối chiếu MAE, RMSE, coverage, n và phần trăm cải thiện trên số gốc.
- [ ] Phân biệt lịch sử dashboard với biến lịch sử ML, tách Research, Operational, All Available Data, REPLAY, synthetic và LIVE. KPI nghiên cứu và ML phải cố định.
- [ ] Đề xuất hướng phát triển có thể kiểm chứng. Soát tối đa 10 trang nội dung, 7 phút trình bày gồm demo, nguồn hình, đơn vị, số làm tròn, trích dẫn và phát biểu vượt bằng chứng.

## Quy cách bàn giao

Mỗi lỗi có ID, mức độ, tệp và vị trí, câu đang dùng, bằng chứng, phép đối chiếu, câu sửa đề xuất, người xử lý và trạng thái. P0 chặn nộp nếu sai kết quả, rò dữ liệu hoặc vi phạm giao thức. P1 cần sửa trước chốt nội dung nếu gây hiểu nhầm hoặc thiếu chứng cứ. P2 dành cho trình bày. Đánh dấu PASS, NEEDS FIX hoặc NOT VERIFIED theo mục. Báo P0 ngay cho Kiên, không tự phê duyệt.

Chuẩn bị ít nhất 12 câu hỏi trải đều dữ liệu, thống kê, ML, dashboard và giới hạn. Mỗi câu có câu trả lời nói được trong 20–30 giây, một nguồn truy vết và một lưu ý khi bị hỏi sâu. Gửi qua kênh riêng. Không commit bản review có tài liệu nội bộ.
