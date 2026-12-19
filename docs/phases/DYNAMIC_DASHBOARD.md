# DS111 · Phân công Dynamic Dashboard · 19/12/2026

**Nguyễn Hữu Bảo Lộc là người duy nhất phụ trách toàn bộ hạng mục.** Giảng viên ưu tiên khả năng xử lý và cập nhật dữ liệu động. Mục tiêu demo là nguồn thay đổi làm KPI và biểu đồ đổi đồng bộ trên trang đang mở. Phải trình diễn được cả khi mất mạng. Hạn nghiệm thu 18:00 ngày 21/12. Hạn nộp 20:00 ngày 22/12/2026, giờ Việt Nam.

## 1. Phạm vi quyết định và mã nguồn

- Lộc tự thiết kế, lập trình, kiểm thử, vận hành, quản lý phiên bản, viết hướng dẫn và chuẩn bị demo. Có quyền chọn frontend, backend, hosting riêng, cache và cách trình bày trong giới hạn hợp đồng và nghiệm thu. Không cần duyệt từng commit hoặc giao diện. Giữ thời gian cho DOCX và slide.
- Huỳnh Chí Kiên phụ trách Phase 4–5, duyệt phạm vi, cấp tài nguyên hợp lệ và nghiệm thu. Nguyễn Gia Hiển phụ trách ML và hỗ trợ báo cáo. Không phụ thuộc hai bạn chạy script, gửi file định kỳ hoặc trực demo.
- Trên fork [Banhloc/HCM-Traffic](https://github.com/Banhloc/HCM-Traffic), tạo nhánh **feat/dynamic-dashboard** từ mốc v2 ổn định đã ghi SHA. Giữ nguyên feat/dashboard-report và [PR #7](https://github.com/kienhuynh22/HCM-Traffic/pull/7). Mốc nghiệm thu ab3f643, head quan sát ee6510a có bổ sung diễn giải OOF, cần regression theo SHA đã chọn. Nếu mở PR, base là kienhuynh22/HCM-Traffic → master.
- Gói Kiên bàn giao riêng **dynamic_dashboard_Loc_v1.zip**, SHA-256 `50db57d95fb5f9116e2ba5be3495d9a49a33f2c1751d1f325f1660909a4e55a7`. Xác minh rồi đọc README_LOC.md, DYNAMIC_DASHBOARD_DATA_CONTRACT_v1.md, hai checklist và PROMPT_CODEX_LOC.txt. Chỉ gồm tài liệu và dữ liệu giả.

## 2. Kiến trúc và nguồn

Ưu tiên **snapshot tự cập nhật + replay offline**. GitHub Actions đang disabled_manually tại thời điểm audit. Runner có bảng trung gian từng slot nhưng chỉ upload artifact cuối job. Worker hiện là bộ điều phối, GET /status chỉ cho metadata. Chưa xác minh feed live. Không cần dùng Cloudflare.

Lộc tự vận hành provider cục bộ cùng origin. Nguồn riêng được phép → adapter kiểm tra và chuẩn hóa → thay latest.json nguyên tử → fetch mỗi 30–60 giây → state riêng → KPI và Plotly.react. Có thể thay bằng GET /api/v1/latest, /session và /status dưới cùng tiền tố. Dùng ETag, timeout, backoff, không chồng request. Không sửa D của dashboard nghiên cứu. Giữ v2 offline và một bản demo sạch. Nhúng replay vào bản demo một lần để không phụ thuộc máy chủ khi mất mạng.

Nếu thiếu feed, phát tự động chuỗi fixture xác định trước và ghi **SYNTHETIC DEMO · simulated stream**. Chạy replay ngoại tuyến làm dự phòng. Chỉ gọi gần thời gian thực khi đã đo được độ trễ từ nguồn thật tới màn hình. Không thay timestamp hoặc tạo số ngẫu nhiên rồi gọi LIVE.

## 3. Hợp đồng v1 tóm tắt

- Snapshot JSON UTF-8 có schema_version "1.0", data_version bất biến, source_mode, source_status, timezone Asia/Ho_Chi_Minh, session_date YYYY-MM-DD, time_slot HH:mm, scheduled_at, observed_at, generated_at, published_at, freshness và rows. ISO 8601 +07:00. Giờ đo có bằng chứng ≤ giờ tạo ≤ giờ phát nếu biết. Không lấy giờ tải hoặc lịch thu thay giờ đo. Giờ đo và phát chưa biết dùng null.
- Mỗi frame đúng 12 hướng main12, khóa duy nhất (session_date, time_slot, segment_direction_id). Map bằng ID đầy đủ trong registry đã cấp, không dựa thứ tự. DEMO_01…12 chỉ dùng thử. Mỗi hàng có road_name, direction_label, speed_kmh từ current_speed_kmh, congestion_index từ ci trong [0,1], precipitation_mm, weather_code WMO, weather_valid_at, quality_flags cho speed/CI/weather, missing_reason và geometry_ref tùy chọn. Không cộng cửa sổ mưa chồng lấn.
- Thiếu hướng vẫn có hàng, số thiếu dùng null và lý do. COMPLETE/PARTIAL/NO_DATA/ERROR. Từ chối trùng, sai kiểu, ngày hoặc ID. Không lùi slot khi poll. Bản sửa cùng mốc cần version mới, phát muộn hơn và thay cả frame. Giữ dữ liệu tốt gần nhất khi lỗi và báo tuổi thật.
- Quy ước hiển thị theo chu kỳ 300 giây. Tuổi ≤360 giây là FRESH, 361–600 DELAYED, trên 600 STALE, thiếu giờ đo UNKNOWN. Chỉ hiện LIVE khi nguồn thực liên tục, dữ liệu còn mới, giờ phát xác thực và kết nối tốt. Giữ nhãn nguồn khi offline hoặc replay.

## 4. Đầu việc và mốc bàn giao (ICT)

|Mã|Hạn|Kết quả phải có|
|---|---|---|
|DD-01|Trước 12:00 20/12|Chốt SHA, thiết kế, mapping và nguồn. Xác nhận live khả dụng hay tiếp tục mô phỏng.|
|DD-02 · P0|Trước 12:00 20/12|Prototype tự nhận hai snapshot, đổi KPI và biểu đồ, không build lại HTML hoặc reload trang.|
|DD-03 · P0|Trước 23:59 20/12|Monitor 12 hướng, CI, tốc độ, mưa và thời tiết nếu có, cực trị CI, số hướng hợp lệ. Refresh tay, giờ nguồn, giờ cập nhật cuối, xử lý trễ, lỗi, thiếu. Phân biệt LIVE, SNAPSHOT, DELAYED, STALE, REPLAY, OFFLINE, SYNTHETIC DEMO, NO DATA.|
|DD-04 · P0|Trước 23:59 20/12|Demo offline chọn ngày/phiên, play, pause, reset, tua và đổi tốc độ. Đồng bộ KPI và biểu đồ qua 37 mốc 16:00–19:00 cách 5 phút.|
|DD-05 · P1|Trước 18:00 21/12 nếu kịp|Map đúng chiều theo geometry được phép, màu CI, tooltip, chú giải và màu thiếu riêng. Ghi nguồn ngưỡng hoặc ghi rõ quy ước. So cùng hướng và mốc với lịch sử được duyệt, n ngày, Δ và % khi mẫu số dương. Không suy luận nhân quả. Adapter có thể đổi sang Phase 5 khi được duyệt.|
|DD-06 · P0|Trước 18:00 21/12|Kiểm thử, tài liệu, video và bàn giao nghiệm thu. Sau đó ưu tiên sửa lỗi và tích hợp báo cáo.|

P2 gồm cảnh báo, refresh thông minh, toàn màn hình, mobile và export. Cắt P2 rồi P1 trước khi ảnh hưởng P0, DOCX hoặc slide.

## 5. Ranh giới dữ liệu và deployment

Giữ nguyên 24 ngày nghiên cứu. Train 19/11–03/12 thiếu 23/11, validation 04–09/12 đã dùng một lần, test 10–13/12 khóa cả metadata. Không đọc holdout, nguồn hỗn hợp, raw, latest nghiên cứu hoặc ghép ngày từ 14/12 vào pipeline. Chỉ dùng train được cấp riêng cho đối chiếu lịch sử nội bộ. Nguồn ngoài nghiên cứu cần tách riêng và có quyền sử dụng. Không tích hợp RF thật.

Không đưa khóa, dữ liệu quan sát, OOF, HTML nghiên cứu hoặc ZIP riêng vào Git hay hosting công khai. Không gọi API gốc từ trình duyệt. Dùng môi trường dashboard riêng. Kiểm tra chi phí, quyền hiển thị và attribution trước khi deploy, kể cả bản đồ. Mọi tác động tới collector, workflow, cron, Worker, quota, tài khoản hoặc credential của Kiên phải được Kiên cho phép riêng.

## 6. Nghiệm thu và bàn giao

- [ ] Video cùng trang nhận complete rồi partial tự động. Đối chiếu 12 → 11 hướng có CI, thay đổi số và điểm trên biểu đồ, hai phiên bản và giờ. Ghi rõ mức kiểm chứng nguồn thật.
- [ ] Kiểm mapping, trùng khóa, null khác 0, không NaN/undefined, partial, JSON sai, timeout, HTTP lỗi, timestamp cũ, mất mạng, phục hồi, chuyển trạng thái và replay đủ mốc.
- [ ] Kiểm Network và bí mật. Kiểm trình duyệt online/offline, chạy lại 217 KPI và 34 fixture liên quan trên nguồn được cấp. Giữ bộ lọc, OOF t_minus_5 và t_minus_10. Ghi rõ ca chưa chạy.
- [ ] Gửi Kiên link branch và SHA, hướng dẫn cài/chạy một lệnh, HTML demo offline, URL nếu có, kiến trúc, contract, nguồn và quyền, checklist có bằng chứng, hạn chế và kịch bản thuyết trình.
- [ ] Khi bị chặn, báo ngay mã DD, lỗi đã che bí mật, tác động, quyền tối thiểu cần thiết và phương án thay thế. Chỉ dừng phần cần quyền, tiếp tục P0 độc lập.
