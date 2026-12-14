# HCM-Traffic · DS111

## Monorepo và luồng dữ liệu

| Thành phần | Phụ trách | Môi trường và dependency |
|---|---|---|
| Collector và ETL hiện hành trong `src/`, `scripts/`, `config/`, Worker và Actions | Kiên quản lý vận hành | `.venv`, `requirements.txt` và package riêng của Worker |
| `analysis/` | Huỳnh Chí Kiên · pipeline và phân tích | `.venv-analysis`, `requirements-analysis.txt` |
| `modeling/` | Nguyễn Gia Hiển · ML và đánh giá | `.venv-modeling` và dependency trong modeling |
| `dashboard/` | Nguyễn Hữu Bảo Lộc · dashboard, báo cáo, trình bày | `.venv-dashboard` hoặc môi trường JS riêng và lockfile trong dashboard |
| `docs/` | Tài liệu chung, cùng rà soát | Markdown |

Modeling và dashboard sẽ được thêm khi có sản phẩm đầu tiên. Không di chuyển collector. Worker và Actions → thu thập và ETL → snapshot nguồn Phase 1 → chọn 12 hướng ở Phase 1B → train riêng cho phân tích, ML và dashboard → khóa phương pháp → đánh giá cuối, tổng hợp báo cáo và trình bày. Không nhập phụ thuộc phân tích vào collector. Workflow thu chỉ nhận lịch hoặc dispatch. Không thêm trigger push/PR cho live capture, không gọi dispatch hay deploy từ mã downstream.

Phase 1B đã merge vào master. Các nhánh phát triển gồm `feat/data-analysis-pipeline` (Kiên), `feat/ml-experiments` (Hiển) và `feat/dashboard-report` (Lộc). Mọi PR phải chọn **kienhuynh22/HCM-Traffic → master** làm base, ghi phạm vi, phiên bản và cách kiểm thử. Kiên phát hành dữ liệu riêng theo phiên bản, Lộc và Hiển xác minh checksum trước khi tích hợp. Thống nhất thay đổi split với Kiên trước thực nghiệm.

Đọc README.md và docs/PHAN_CONG_CONG_VIEC_DS111.md trước khi triển khai. Hạn nộp lúc 20:00 ngày 22/12/2026, giờ Việt Nam. Phạm vi dữ liệu từ 19/11 đến hết 13/12/2026. Không tự động thêm dữ liệu sau mốc chốt.

## Phân công hiện hành

- Kiên phụ trách tích hợp, đánh giá chất lượng, tiền xử lý, EDA, đặc trưng tổng quát, thống kê, dữ liệu cho dashboard và ML, khả năng tái lập và kiểm soát leakage.
- A phụ trách báo cáo, dashboard, slide.
- B chọn câu hỏi ML, thiết kế nhãn, đặc trưng chuyên biệt, huấn luyện và đánh giá. Dataset đa mục đích. Không mặc định CI, thời điểm 15:30, một horizon hay mô hình cụ thể. 15:30 trong guard chỉ liên quan vận hành collector.

## Ranh giới dữ liệu

- Phase 1B khóa duy nhất 20261213_main12_v1 cho toàn bộ đồ án, kể cả ML/DL. Phase 2A đọc nguồn data/processed/20261213_main12_v1/train theo analysis/study_scope.json. 12 hướng, 8 đường, 444 khóa/ngày. Loại P_0f0190d731b07ef2__B_TO_A khỏi mọi phân tích. Không có tập bổ sung. Không dùng reference main12 cũ. Snapshot 20261213_v1 chỉ để truy xuất và tái lập. Giữ nguyên observation_id, 83/15 cột và ô trống. Không điền 0. Ngày 23/11 thiếu trọn vẹn. Mốc 26/11 16:00 bị bỏ lỡ nhưng giữ nguyên ngày.
- Chia tạm theo ngày ICT. Train 19/11–03/12, validation 04–09/12, test 10–13/12. Không random split. B chỉ nhận ZIP train main12 theo phiên bản đã duyệt. Chỉ dùng train để chọn câu hỏi và thiết kế ban đầu. Chốt giao thức trước khi dùng validation. Giữ test tại restricted/test. Không đọc dữ liệu, thống kê holdout hoặc báo cáo QC nội bộ để chọn câu hỏi, biến, phương pháp xử lý hay tham số.
- Cho phép kiểm định kỹ thuật định trước trên toàn kỳ. Chỉ làm EDA phục vụ quyết định trên train. Chờ khóa phương án trước khi mở test hoặc phát hành biểu đồ toàn kỳ có thể ảnh hưởng lựa chọn ML. Ghi lại ai dùng dữ liệu gì, cho mục đích nào. Bộ test ở đây là holdout, khác bộ kiểm thử phần mềm.
- Với mỗi bài toán, ghi rõ khóa, nhãn, thời điểm quyết định, thời điểm sẵn có và phạm vi từng biến. Kiểm tra quan hệ với nhãn, cờ chất lượng, thời tiết, biến cùng nguồn, cửa sổ, độ trễ và ranh giới ngày. Fit biến đổi trong train của từng fold. Không dùng thông tin tương lai. Không áp dụng model_ready toàn cục.
- Giữ nguồn, checksum và snapshot bất biến. Tạo phiên bản mới nếu dữ liệu hoặc hợp đồng thay đổi. Không quét đệ quy toàn bộ data/ để nạp dữ liệu phân tích. Không đưa raw, SQLite, ZIP nguồn, bí mật hoặc holdout vào Git hoặc gói B.

## Vận hành

Không thay đổi collector, workflow, Worker, ledger, cấu hình production, reference hay requirements.txt trong tác vụ phân tích. Không ghi vào .local/pilots hoặc data/reference. Nếu có yêu cầu sửa hệ thống riêng, chạy bộ unittest offline của repo. Kiểm thử Phase 1 theo README. Không tự commit, push, triển khai hay gửi tệp đi.

## Phase 2A đã hoàn thành và được Kiên duyệt

Đầu vào chung tiếp theo là data/processed/20261213_main12_v1_phase2a/train/analytical.csv với 6.216 khóa, 83 cột nguồn và 7 mask. Chọn mask theo câu hỏi. Giữ ô trống và ứng viên IQR, không dropna toàn bảng, không impute mặc định. Kiên xử lý chung, Hiển xây dựng preprocessing ML riêng trong modeling/ theo fold thời gian. Phase 2B tiếp theo chỉ dùng train, chờ Kiên yêu cầu.

Chỉ bàn giao riêng phase2a_A_main12_train_20261213_v1.zip cho Lộc và phase2a_B_main12_train_20261213_v1.zip cho Hiển. Giữ nguyên hai ZIP Phase 1B. Xem analysis/phase2a/README.md để kiểm thử train, docs/PIPELINE_DS111.md để nắm quy trình.
