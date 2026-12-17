# DS111 · Phase 3A · Thống kê thăm dò sau EDA

Huỳnh Chí Kiên · 17/12/2026. Chỉ phân tích train. Các so sánh do EDA gợi ý sử dụng lại cùng mẫu. Phạm vi này chưa cho phép xác nhận độc lập, suy luận nhân quả, lựa chọn biến hay đánh giá mô hình.

## Chạy offline

Từ gốc repo dùng Python 3.11 với môi trường theo [requirements-analysis.txt](../../requirements-analysis.txt). Cần giữ metadata đã khóa của Phase 1B, schema, từ điển và SHA256 của 2A. Cần Git để kiểm tra thư mục xuất được bỏ qua. Không cần báo cáo cũ để chạy.

```powershell
.\.venv-analysis\Scripts\python.exe -B -m unittest analysis.phase3a.test_stats -v
.\.venv-analysis\Scripts\python.exe -B -m analysis.phase3a
.\.venv-analysis\Scripts\python.exe -B -m analysis.phase3a
```

[Điểm vào](__main__.py) từ chối tham số. [Loader 2B](../phase2b/train.py) chỉ mở quan sát tại `data/processed/20261213_main12_v1_phase2a/train/analytical.csv` sau khi kiểm tra đường dẫn thực, đối chiếu SHA-256 đã ghim trước khi parse. Kiểm tra lưới và mask theo ngày ICT, cả ngày 26/11 có mốc lỡ. Đọc lịch split từ metadata, không mở bảng holdout. Không chạy pipeline 2A hoặc 2B.

Giữ nguyên bản trước rà soát ở `reports/phase3a/`. Bản hiện hành ở `reports/phase3a_review/`, gồm statistical_report.md, review.md, ml_review_checklist.md, tables/, figures/ và manifest.json. Dựng vào thư mục tạm trước khi công bố. Lần tiếp theo so tên tệp và từng byte cả manifest. Khi khác, lệnh dừng để kiểm tra phiên bản, giữ bản cũ. Tái lập nhị phân cần cùng thư viện, font và môi trường. Manifest lưu hash đầu vào, tham số, các đối chiếu, phiên bản và hash sản phẩm trừ chính nó. Giữ đầu ra ngoài Git.

## Đọc kết quả

| Bảng CSV trong tables/ | Đơn vị phân tích và cách đọc |
|---|---|
| daily, effects | Trung bình dòng hợp lệ trong ngày, sau đó đều ngày theo loại. So thêm trọng số dòng. Hiệu cuối tuần trừ ngày thường. pct so với nền ngày thường. Số thiếu bằng possible trừ n, hoặc hiệu hai cột tương ứng theo nhóm. |
| influence | Bỏ từng ngày hoặc trọn cặp thứ Bảy–Chủ nhật cùng tuần. change là hiệu mới trừ hiệu gốc. Khoảng biến thiên chỉ đo độ nhạy. |
| pairs | Trái trừ phải. Ghép ngày × hướng cho hai mốc hoặc ngày × mốc cho hai hướng. omitted=all dùng đủ lịch. Đều cặp và đều ngày là hai cách gộp riêng. |
| lag | Mỗi cặp CI cách nhau chính xác k phút có trọng số bằng nhau. Với centered, trừ riêng trung bình mỗi đầu trong từng ngày × hướng ở lag đó, rồi gộp phần dư. Phiên một cặp cho hai phần dư bằng 0. |
| seeds | Giữ seed chính 42, chạy thêm 7, 17, 123 và 2026 để xem độ dao động Monte Carlo của hai cận. Không chọn seed theo dấu. |
| common_lag, composition | Ghép trên cùng đích u có đủ CI ở u, u−20 và u−25 trong cùng ngày và hướng. Tính lại cả hai trung bình phiên trên giao. retained_pct tính trên số cặp hợp lệ ban đầu từng lag. original_share và common_share là tỷ trọng theo ngày hoặc hướng trong mỗi mẫu. |
| weather | Mưa dương trừ khô bằng 0, giao hai mask. A toàn bộ, B giới hạn ô hướng × giờ đủ cả hai trạng thái, C trung bình đều hiệu từng ô, D trọng số chung bằng số dòng hợp lệ của ô. Tính lại tập ô khi bỏ ngày. |
| correlations | Pearson và Spearman hạng trung bình trên giao hợp lệ, mỗi dòng một cặp. minutes tính từ 16:00. |
| static, infrastructure | Kiểm tra cố định và đủ dữ liệu từng biến theo hướng. Mỗi hướng đủ điều kiện là một điểm có cùng trọng số. Mật độ đèn/km bằng 1.000 × signal_count / segment_length_m, chỉ với chiều dài dương. |
| omissions, stability | Bỏ một hướng hoặc tất cả hướng cùng tên đường, tính lại Pearson và Spearman với hạng trung bình trong mẫu còn lại. Đếm lần đổi dấu nghiêm ngặt, số lượt không xác định và mức thay đổi lớn nhất. |

CI không đơn vị, tốc độ km/h, mưa mm, độ trễ phút. Hệ số tương quan không đơn vị. NA đi kèm lý do trong cột reason hoặc trạng thái của biến. Chỉ bootstrap hiệu chung, không tính khoảng riêng từng hướng. Lấy 10.000 mẫu có hoàn lại theo loại ngày bằng NumPy PCG64 seed 42, ngày sắp tăng dần, chọn ngày thường trước rồi cuối tuần, dùng đúng cùng ma trận chỉ số cho hai chỉ tiêu. Phân vị tuyến tính 2,5% và 97,5%. Lịch ngắn và phụ thuộc liên ngày hạn chế diễn giải.

Bốn ngày cuối tuần thuộc hai cuối tuần trong train. Khoảng chứa 0 không chứng minh hai nhóm giống nhau. Trừ trung bình ước lượng từ chính các phiên ngắn có thể làm lệch hệ số. Chỉ sử dụng phép trừ này trong mô tả hồi cứu. Các hướng cùng đường có thể phụ thuộc, mật độ chưa kiểm soát các yếu tố nhiễu.

## Kiểm định và tái sử dụng

- [audit.py](audit.py) dùng csv và statistics trên cùng byte train được bảo vệ để tính độc lập hiệu ngày, các lượt bỏ, ghép cặp, Pearson gộp và sau trừ nền, trung vị chênh tuyệt đối, hiệu mưa A–D và hạ tầng. Tái tạo chỉ số theo tầng bằng PCG64 và kiểm phân vị theo vị trí (n−1)q. Không nhúng số thực nghiệm. Sai số tuyệt đối và tương đối 1e−12 dành cho cộng số thực.
- [tables.py](tables.py) nhận DataFrame, AnalysisScope và cặp giờ. [effects.py](effects.py) và [association.py](association.py) không đọc tệp. [figures.py](figures.py) và [report.py](report.py) nhận kết quả theo scope. [checklist.md](checklist.md) là mẫu chờ đối chiếu theo [giao thức đã công bố](../../docs/phases/PHASE_2B.md), chỉ xuất cho train.
- [test_stats.py](test_stats.py) dùng các ví dụ nhỏ và hai lịch tổng hợp từ fixture 2B. Đổi chiều hiệu ngày, tỷ lệ thiếu và nhãn, dựng hai thư mục riêng, kiểm tra hash và giới hạn đọc trước khi mở. Không cần quan sát thật để chạy test.
- Phase 5 cần điểm vào, hợp đồng đầu vào, lịch, kiểm toán, quyền truy cập và thư mục đích riêng sau khi khóa đánh giá. Giữ nguyên cổng train. Chưa có chế độ full.
