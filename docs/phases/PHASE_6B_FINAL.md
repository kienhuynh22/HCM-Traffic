# DS111 · Nhóm 34 · Phân công cuối ngày 21/12/2026
Bản v2 · Tất cả hạn nội bộ trước 00:00 ngày 22/12. Bản mới nhất thay thế mọi nhiệm vụ chồng chéo trước đây. Mốc giờ ICT năm 2026. Nộp trước 20:00 ngày 22/12, báo cáo 25/12.

| Người | Đầu vào và sản phẩm | Hạn |
|---|---|---|
| Nguyễn Hữu Bảo Lộc · 24520983 | Chuyển ngay DOCX và PPTX nháp Phase 5 cho Hiển, giữ quyền sửa DOCX. Từ mẫu môn học, bảng Full24 và gói Lộc, chốt DOCX + PDF | 21/12 trước 18:00 |
| Lộc | Từ 55004673e86a3355c62e07a381bd992125abad6b và dashboard v2, hoàn thiện dynamic, EDA và backup tĩnh bắt buộc | 21/12 trước 22:00 |
| Nguyễn Gia Hiển · 24520475 | Từ hai bản nháp và gói Hiển, tiếp quản toàn bộ slide, gửi PPTX v1 | 21/12 trước 23:00 |
| Hiển | Soát độc lập DOCX, gửi FINAL_DOCX_REVIEW_HIEN.md, PPTX sửa được, PDF, PRESENTATION_SCRIPT_VI.md, FINAL_DEFENSE_QA.md và SLIDE_CHECKLIST.md | 21/12 trước 23:30 |
| Huỳnh Chí Kiên · 24520880 | Chốt Nhom34 dataset và từ điển, quản lý collector và đồng bộ vận hành, tích hợp Git, nghiệm thu độc lập, kiểm checksum, mở thử bản nộp và nộp bài | Chốt trước 23:55 ngày 21/12, nộp theo hạn môn |

Gửi riêng cho Kiên theo phiên bản kèm SHA-256, bằng chứng kiểm thử, tồn đọng và SHA nguồn nếu có. Hiển gửi danh sách lỗi cho Lộc sửa, kiểm lại bản mới. Không cùng sửa một tệp. Không đăng dữ liệu, HTML nhúng hay ZIP lên Git. PR vào kienhuynh22/HCM-Traffic → master qua Kiên. Không chạy lại ML, bootstrap hay thay số đã duyệt. Full24 dùng sau đánh giá cuối, tách riêng phiên vận hành. Giữ nguyên mẫu số, đơn vị, dấu và độ chính xác. Khi lệch nguồn, đánh dấu chờ Kiên xử lý.

## Lộc · Hiệu đính báo cáo
- [ ] Theo template, kiểm nhóm, MSSV, DS111, học kỳ với hồ sơ thật. Xóa placeholder và tô vàng, khai báo AI đúng thực tế. Dẫn TomTom, Open-Meteo và © OpenStreetMap contributors, tài liệu tham khảo và phương pháp tổng hợp. Ưu tiên EDA, thống kê và thảo luận. Áp dụng RV-02, 03, 05–08.
- [ ] Word hiện có 17 trang, giới thiệu tr.2, kết luận và đầu tài liệu tham khảo tr.11, phụ lục A tr.13. Đã chạm 10 trang chính. Thay bảng PL1 còn 6.216 khóa train bằng 8–12 biến Full24 theo bản chèn 6A.1, dẫn Nhom34_Data_Dictionary.xlsx (90 biến). Sửa cả dẫn chiếu thân bài. Giữ riêng PL B 32 đặc trưng ML. Đếm lại bằng Word và PDF.
- [ ] Tr.11 sửa giới hạn chọn theo độ đầy đủ. Chọn cụm địa lý 12 hướng từ cây khung nhỏ nhất (Kruskal) với metadata tĩnh, loại hướng ngoại vi Lê Quý Đôn. Công khai thời điểm sau kiểm tra độ đầy đủ, không dùng kết quả giao thông để chọn. Đồng bộ phương pháp, giới hạn, kết luận và QA.
- [ ] Thay câu “phụ thuộc trước hết vào hướng tuyến” bằng “Trương Định nằm trong ba hướng có CI cao nhất ở 23/24 ngày”. Bỏ so sánh độ biến động khi chưa có thước đo chung.
- [ ] Phụ lục ghi Lộc chuẩn bị slide đầu, dashboard và báo cáo, Hiển làm ML, hoàn thiện slide, notes và soát báo cáo, Kiên phụ trách dữ liệu, tích hợp và nghiệm thu. Thay caption Phase 5A/5B, gói ML Phase 4B bằng nguồn học thuật, chẳng hạn “Nhóm tác giả tổng hợp từ 24 ngày quan sát, 19/11–13/12/2026” hoặc “Kết quả đánh giá trên tập kiểm tra 10–13/12/2026 của nhóm”.

## Lộc · Dynamic
- [ ] Bảo toàn Research Full24, Operational observed, All Available, tham chiếu lịch sử cố định cho vận hành, leave-one-day-out cho nghiên cứu, replay offline, ngày, timeline khi phát và dừng, tự làm mới từ provider local, import JSON vận hành, null khác 0. Kiểm hồi quy cả hai viewport và mất/kết nối lại provider. Khóa kết quả nghiên cứu và ML.
- [ ] Kiểm từng insight bên dưới, ghi thiếu gì và bổ sung an toàn từ bảng duyệt. Kiên xử lý sync. Không đụng Actions, collector, khóa, tải artifact mã hóa hay hosting.

## Lộc · Ưu tiên hình
1. Tổng quan phạm vi, KPI và phát hiện chính. Giải thích missingness, mask, lọc đủ phiên loại 7.720/9.940 khóa chung và làm lệch CI, speed.
2. CI và km/h theo 37 mốc, vùng 17:45–18:00, đỉnh trung bình 17:55. Xếp hạng 12 hướng, Trương Định top 3 trong 23/24 ngày, cặp Nguyễn Oanh lệch 0,056 CI.
3. Cuối tuần CI −9,96%, tốc độ +6,35% trên mẫu chính, khoảng bootstrap và độ nhạy tách riêng. Đối chiếu mưa gộp và ghép ô, thành phần mẫu, tránh suy luận nhân quả.
4. Pearson, Spearman, phụ thuộc thời gian và hạ tầng ở mức thăm dò. ML cố định theo train CV, validation, test cho hai độ trễ, RF và baseline, MAE, RMSE, cải thiện.

## Lộc · dashboard_static_full24.html
- [ ] Ưu tiên tái dùng v2. HTML tương tác tự chứa mở đúp offline, không Python, provider hay CDN. Chỉ research_full24_v1, 24 ngày × 12 hướng × 37 mốc = 10.656 khóa. Loại vận hành, mô phỏng, kết luận sơ bộ train.
- [ ] Bao phủ các hình ưu tiên. Bộ lọc ngày và hướng chỉ đổi KPI và đồ thị mô tả có nhãn rõ. Kết luận công bố và ML cố định. Không bootstrap, inference hay sinh kết quả mới.
- [ ] Build sạch, mở offline 1366×768 và 1920×1080, không request ngoài hoặc lỗi JS, đối soát KPI Full24 và đơn vị. Gửi riêng HTML, SHA nguồn, lệnh build, tóm tắt test, ảnh và SHA-256.

## Hiển · Kiểm từng mục DOCX
- [ ] Đối chiếu RV-01…08, template và 10 trang, niên trình, 24 ngày × 444 khóa, 90 cột, từ điển, masks, cỡ mẫu, EDA, thiên lệch chọn mẫu, bootstrap cuối tuần, mưa, không gian và phụ thuộc thời gian.
- [ ] Soát train/validation/test, cutoff, horizon, metrics, nguồn, tài liệu tham khảo, đóng góp, đối chiếu DOCX với slide và dashboard. Thiếu bản đối chiếu ghi chờ. Không sửa DOCX. Mỗi lỗi ghi P0/P1/P2, file, trang, vị trí, nguyên văn, bằng chứng, sửa đề xuất và chủ việc.

## Hiển · Storyboard 420 giây gồm demo
Đọc PPTX 14 slide (11 chính, 3 dự phòng). Thiết kế lại 16:9, một thông điệp mỗi trang, tiêu đề có bằng chứng, ít chữ, đồ thị rõ trên máy chiếu. Thay tiêu đề slide 5 và kết luận slide 11 bằng phát hiện mô tả. Gộp slide 7–9 còn hai phần ML. Có thể đổi số trang nếu giữ nhịp. Viết notes ngắn bằng tiếng Việt tự nhiên, ghi người nói và giây từng trang.

| Phần | Giây | Người | Lời dẫn gợi ý |
|---|---:|---|---|
|01 Mở đầu|10|Kiên|Chúng em quan sát giao thông chiều trên tám đường ở TP.HCM.|
|02 Câu hỏi|20|Kiên|Ùn tắc thay đổi thế nào theo giờ, hướng, loại ngày và mưa? Dự báo ngắn hạn được đến đâu?|
|03 Thu thập|30|Kiên|24 ngày, 12 hướng và 37 mốc tạo 10.656 khóa, kể cả khi thiếu phép đo.|
|04 Tiền xử lý|40|Kiên|Lọc đồng thời đủ phiên loại 7.720/9.940 khóa hợp lệ chung. Đặt CI và tốc độ trước và sau lọc cạnh nhau để thấy thiên lệch.|
|05 Thời gian|40|Lộc|Đỉnh trung bình ở 17:55 trong vùng 17:45–18:00, giờ đỉnh từng ngày có thể khác.|
|06 Không gian|40|Lộc|Trương Định thuộc top 3 trong 23/24 ngày. Hai chiều Nguyễn Oanh lệch trung bình 0,056 CI.|
|07 Cuối tuần|40|Lộc|CI thấp hơn 9,96%, khoảng bootstrap tương đối từ −15,49% đến −4,05%.|
|08 Mưa|40|Lộc|Chênh lệch gộp −0,02656 CI còn −0,00482 khi cân bằng hướng và giờ. Thành phần mẫu khác nhau, chưa thể suy ra tác động.|
|09 ML|30|Hiển|Dự báo t+15 với dữ liệu đến t−5, kiểm tra độ nhạy t−10. Chia tập theo thời gian.|
|10 Kết quả|35|Hiển|RF đạt MAE test 0,057788, cải thiện 3,89% so với B3.|
|11 Demo|70|Lộc|Mở Research, đổi ngày và tua đến đỉnh. Chỉ ra ô thiếu, kết quả cố định và ranh giới vận hành. Dùng HTML dự phòng nếu cần.|
|12 Kết|25|Hiển|Kết quả mô tả cụm hướng đã chọn trong 24 ngày, chưa đại diện cả thành phố.|

Dự phòng ngoài 420 giây gồm bootstrap, thiếu dữ liệu, mưa, độ nhạy ML và so sánh mô hình. Dùng 16 câu QA đã sửa, nhất là câu 1 và 14. Không tuyên bố ML thời gian thực.

## Gói riêng · SHA-256
- phase6b_Loc_dashboard_report_v2.zip · `e66b095c4b6f88a3eec649b1bcbbd2cb460134f43cec25da801efa16af60dbed`
- phase6b_Hien_slides_review_v2.zip · `0bcfb64a34344c265a0f0e2f97dba8eafec74006e6977efa6f238dc77c2f12e9`
