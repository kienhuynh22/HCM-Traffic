# Phase 5 · Phân tích toàn kỳ và tích hợp dashboard

**Trạng thái ngày 20/12/2026** — Kiên đã hoàn thành Phase 5A, 5B và 5C, gồm P5-01 đến P5-14. Gói nội bộ đã qua kiểm tra dữ liệu. Lộc còn tích hợp và kiểm thử giao diện, provider và demo.

## Phạm vi và quản trị

Mô tả mức ùn tắc và biến thiên trong khung 16:00–19:00 ICT, cách 5 phút trên 12 hướng main12. Research gồm 24 ngày quan sát từ 19/11 đến 13/12/2026, thiếu trọn ngày 23/11. Giữ mốc thiếu trong lịch ngày đã thu. Không suy rộng cho cả ngày hoặc toàn thành phố.

Kiên đã dựng `research_full24_v1` từ ba phân vùng bất biến của Phase 1B, giữ nguồn từng khóa và áp dụng cùng quy tắc Phase 2A. Giữ ô thiếu, dùng cờ hợp lệ riêng theo chỉ tiêu và công bố mẫu số. Không áp dụng imputation ML. Giữ nguyên mọi guard, phân vùng, mô hình và điểm đã khóa. Không dùng kết quả toàn kỳ để điều chỉnh hay đánh giá lại ML.

## 5A và 5B · Phân tích nghiên cứu

| Nhóm | Sản phẩm |
|---|---|
| P5-01–02 | Bảng chất lượng, bản đồ nhiệt thiếu dữ liệu, phân phối CI, tốc độ và thời tiết |
| P5-03–05 | Đường diễn biến theo giờ, cực trị trong khung quan sát và chênh lệch hai chiều ghép cùng mốc |
| P5-06–07 | So sánh theo ngày thường và cuối tuần, đối chiếu mưa trên các hướng và mốc có đủ hai trạng thái |
| P5-08–10 | Phụ lục hạ tầng theo hướng và cụm đường, Pearson và Spearman, phụ thuộc theo độ trễ trong ngày |
| P5-11–13 | Kiểm tra độ nhạy, khoảng bootstrap theo ngày và tổng hợp phát hiện kèm giới hạn |

Phân biệt trọng số theo quan sát, hướng và ngày. Giữ các phép đo lặp trong cùng ngày khi bootstrap chênh lệch theo loại ngày. Phân tích hạ tầng mang tính mô tả do số đường ít và hai chiều có liên hệ. Chỉ dùng phiên đủ mốc để kiểm tra độ nhạy vì loại phiên thiếu có thể gây thiên lệch. Không diễn giải tương quan thành nhân quả.

### Kết quả được phép sử dụng

Trong 10.656 khóa, có 10.221 CI, 10.017 tốc độ và 10.604 quan sát thời tiết hợp lệ. Khi cân bằng ngày, CI cuối tuần thấp hơn 9,96% và tốc độ cao hơn 6,35% trên mẫu chính. Bootstrap lấy nguyên ngày 10.000 lượt, phân tầng 16 ngày thường và 8 ngày cuối tuần, seed 42. Khoảng 95% cho hiệu CI là −0,05827 đến −0,01461. Tốc độ nhạy với lọc phiên đủ. Chỉ 60/288 hướng-ngày đủ đồng thời ba chỉ tiêu.

Đỉnh CI trung bình ở 17:55, có biến động giữa ngày. Trương Định d430 thuộc ba hướng CI cao nhất trong 23/24 ngày. Hiệu mưa sau ghép hướng và giờ có khoảng chứa 0. Liên hệ mật độ đèn chỉ mang tính khám phá trên 12 hướng thuộc 8 đường. Nêu rõ giới hạn chọn mẫu, đo lặp, bốn cuối tuần và phụ thuộc giữa ngày. Không tuyên bố nhân quả hoặc đại diện toàn thành phố.

## 5C · P5-14 và bàn giao

- **Huỳnh Chí Kiên** kiểm tra nguồn, dựng analytical, bảng, hình, manifest và bản xuất dashboard riêng theo phiên bản.
- **Nguyễn Gia Hiển** đối chiếu phần trình bày kết quả ML với hồ sơ đã khóa.
- **Nguyễn Hữu Bảo Lộc** tích hợp theo [hợp đồng dashboard](DYNAMIC_DASHBOARD.md), đối chiếu KPI và hoàn thiện báo cáo, slide.

Research giữ đúng lịch nghiên cứu. Operational chỉ gồm phiên đã kiểm định trong 14–15 và 20–24/12/2026 nếu có. All Available Data chỉ hợp nhất tại dashboard. Dữ liệu vận hành không tham gia nghiên cứu. Tham chiếu lịch sử mặc định dùng Research sau nghiệm thu. Khi đổi phạm vi, giữ cố định kết quả ML và kết luận thống kê chính thức. Gắn REPLAY khi phát lại, chỉ dùng LIVE khi có nguồn thực đang cập nhật được xác minh.

### Gói riêng do Kiên chuyển trực tiếp

| Tệp | SHA-256 |
|---|---|
| `phase5_Loc_research_content_v1.zip` | `c0e25a0fd61f8fe7177b182e5ec2b9bc156ba378c1988fba3592727aadcca49d` |
| `phase5_Loc_dashboard_full24_v1.zip` | `2c61dea06b9cb3535da472ff010f0254c040bd54facec340b248c804f82f5c1d` |

Lộc kiểm SHA-256 ZIP và SHA256SUMS sau giải nén. Dùng báo cáo rút gọn, bảng DOCX và danh mục tối đa sáu hình ưu tiên. Giữ giới hạn 10 trang nội dung, trình bày khoảng 7 phút gồm demo. Dùng gói ML Phase 4B đã duyệt cho phần mô hình. Không thay bằng EDA train sơ bộ. Bàn giao DOCX, slide, hướng dẫn chạy offline và bằng chứng kiểm thử cho Kiên qua kênh riêng.

Lộc thêm loader Research riêng, giữ kiểm tra Operational hiện có. Đối chiếu ID main12 và các nhãn nguồn. Dùng tham chiếu cùng hướng, giờ và loại ngày, loại ngày đang xem khi phát lại Research. Với Operational luôn dùng tham chiếu cố định 24 ngày. Hai phiên vận hành đã kiểm tra cho tổng cộng 26 ngày khi ghép thử. Hiển thị số ngày thực tế theo dữ liệu đã qua QC. Không đưa phiên mới vào thống kê chính hoặc suy diễn dự báo ML mới. Không commit dữ liệu hoặc HTML nhúng quan sát.

### Mốc phối hợp theo giờ Việt Nam

- 18:00 ngày 21/12/2026 · đề nghị Lộc gửi dashboard tích hợp và DOCX nháp.
- 20:00 ngày 22/12/2026 · nộp chính thức, không chờ dữ liệu ngày 23–24/12.
- 25/12/2026 · báo cáo trên lớp. Phiên bổ sung chỉ dùng để minh họa nếu có và đạt QC.

## Tiêu chí nghiệm thu

- [x] Khớp checksum, schema, lịch, registry, khóa duy nhất, nguồn từng phân vùng và cờ chất lượng.
- [x] Tái tạo được bảng và hình với môi trường, phiên bản và seed đã ghi. Kiểm tra độc lập mẫu số, trọng số và phép ghép.
- [x] Truy được mỗi kết luận về bảng đã duyệt. Phân biệt phân tích toàn kỳ với khám phá train.
- [x] Kiểm tra dữ liệu bằng validator Python, ghép thử hai nguồn và giải nén kiểm tra hai ZIP.
- [ ] Dashboard khớp bảng nguồn, phân biệt thiếu với 0, hoạt động khi thiếu phiên vận hành và giữ nguyên kết quả cố định.
- [ ] Kiên duyệt gói nội bộ trước bàn giao. Không công khai dữ liệu hay artifact nội bộ.
