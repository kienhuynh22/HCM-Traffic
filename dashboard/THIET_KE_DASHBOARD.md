# Thiết kế dashboard – v2 (Phase 2A thiết kế, Phase 2B dựng v1, Phase 3B.1 nâng cấp v2)

Phụ trách: Nguyễn Hữu Bảo Lộc · Dữ liệu: `phase2a_A_main12_train_20261213_v1.zip` (quan sát) và `phase2b_A_eda_train_20261213_v1.zip` (kỳ vọng KPI, bảng mưa) · **Train · 14 ngày** (19/11–03/12/2026, thiếu 23/11), 12 hướng, 6.216 khóa

## 1. Công nghệ

| Lựa chọn | Lý do |
|---|---|
| Một file HTML tĩnh (Plotly.js nhúng sẵn) do script Python `tao_dashboard.py` sinh ra | Mở bằng trình duyệt, chạy offline, không cần server hay cài thêm thư viện khi thuyết trình. Bộ lọc chạy phía trình duyệt nên đổi lọc là cập nhật ngay. |
| Script đọc thẳng hai file ZIP | Không cần giải nén. Script kiểm tra hash trước khi dựng, nên không thể dựng dashboard trên dữ liệu bị sửa. Giá trị được nhúng ở độ chính xác gốc để so trung bình chưa làm tròn. |
| Python 3.11+, `pandas`, `plotly` | Trùng với môi trường phân tích của nhóm. |

**Quy tắc GitHub:** file `dashboard_train.html` nhúng dữ liệu từng quan sát nên **chỉ dùng nội bộ, không commit**. Trên nhánh `feat/dashboard-report` (thư mục `dashboard/`) chỉ đưa lên `tao_dashboard.py`, `kiem_thu_ml.py`, `khung_dashboard.html`, `requirements.txt`, `README.md`, `.gitignore` và tài liệu này. `dashboard/.gitignore` đã chặn `*.html` (trừ `khung_dashboard.html`), `dau_vao/`, `*.zip`, `*.csv`.

Chạy:

```
cd "đồ án/dashboard"
python tao_dashboard.py            # tạo dashboard_train.html
# hoặc chỉ rõ đường dẫn:
python tao_dashboard.py --goi ../phase2a_A_main12_train_20261213_v1.zip --goi-2b ../phase2b_A_eda_train_20261213_v1.zip --out dashboard_train.html
```

Kiểm tra offline: ngắt mạng rồi mở `dashboard_train.html`. File không tải tài nguyên ngoài (Plotly.js nhúng sẵn; các chuỗi `https://` trong file chỉ là ghi công bản đồ bên trong thư viện).

Trước khi xuất file, script kiểm tra các điều kiện sau. Sai bất kỳ điều kiện nào thì script dừng và không xuất file.

- 33 checksum của ZIP 2A, 44 checksum của ZIP 2B và hash của `analytical.csv` khớp với mục 5 của PHASE_2A. Script in SHA-256 của hai ZIP để đối chiếu với mã Kiên gửi.
- Kích thước bảng là 6.216 × 90.
- `observation_id` duy nhất và khóa (ngày, mốc, hướng) duy nhất.
- Có 12 hướng và 14 ngày, khớp đúng lưới 14 × 37 × 12.
- Cả 7 cờ chỉ nhận giá trị `true`/`false`, và số đếm của chúng bằng [5840, 5948, 6164, 5791, 12, 48, 0].
- `day_of_week` khớp với `local_date`.
- Thuộc tính tĩnh duy nhất theo `segment_direction_id`.

## 2. Wireframe

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Ùn tắc giao thông giờ cao điểm chiều tại TP.HCM   [TRAIN · 14 NGÀY] phiên bản │
├──────────────────────────────────────────────────────────────────────────────┤
│ Chỉ tiêu [CI | Tốc độ] Hướng ▾ Loại đường ▾ Ngày ▾ Loại ngày ▾ Từ mốc ▾ Đến mốc ▾│
│ Mưa ▾ [Đặt lại]                                             (dính đầu trang) │
├──────────────────────────────────────────────────────────────────────────────┤
│ [K1 Khóa N, mốc lỡ, thu thiếu] [K2 CI TB · n/N · thiếu %]                     │
│ [K3 Tốc độ TB · n/N · thiếu %] [K4 Thời tiết n/N · mưa] [K5 Đủ cả ba n/N]     │
├──────────────────────────────────────────────────────────────────────────────┤
│ Thời gian | Hướng | Thời tiết | Chất lượng | Đối chiếu KPI | EDA | Mô hình | DM│
│ ┌──────────────────────────────────────────────────────────────────────────┐ │
│ │ biểu đồ của tab đang chọn (mỗi biểu đồ có "Xem bảng số liệu")             │ │
│ └──────────────────────────────────────────────────────────────────────────┘ │
├──────────────────────────────────────────────────────────────────────────────┤
│ Nguồn: TomTom Orbis, Open-Meteo, © OpenStreetMap contributors · nội bộ nhóm  │
└──────────────────────────────────────────────────────────────────────────────┘
```

Nhãn hướng theo README_A: `Tên đường · 4 ký tự đầu sau P_ + chiều`, ví dụ `Điện Biên Phủ · c115 A→B`. Hướng được phân biệt bằng `segment_direction_id`, không gộp theo tên đường.

## 3. Bộ lọc

Thứ tự áp dụng: lọc ngày, giờ, hướng **trước**, đếm N = số khóa còn lại, **sau đó** mới xét cờ của từng phép đo.

| Bộ lọc | Cột | Giá trị | Ghi chú |
|---|---|---|---|
| Hướng tuyến | `segment_direction_id` | 12 mã, chọn nhiều | Không dùng `road_name` để gộp. |
| Loại đường | `road_type` | primary, secondary, tertiary, mixed | |
| Ngày | `local_date` | 14 ngày có phiên | 23/11 không chọn được, nhưng vẫn hiện thành vùng xám trên trục. |
| Loại ngày | `day_of_week` (ISO 1–7) | Ngày thường 1–5, cuối tuần 6–7 | |
| Từ mốc – Đến mốc | `time_slot` | 16:00 … 19:00, 37 mốc | Giờ lịch địa phương. |
| Mưa | `precipitation_mm` khi `valid_weather` | Tất cả / 0 mm / > 0 mm | Khi chọn 0 mm hoặc > 0 mm, khóa có `valid_weather = false` bị loại; dashboard báo rõ số khóa bị loại. |
| Chỉ tiêu | – | CI hoặc tốc độ | Đổi chỉ tiêu cho mọi biểu đồ. |

## 4. Bảng đối chiếu KPI, biểu đồ với cột và cờ

Ký hiệu:
- N là số khóa sau bộ lọc.
- n là số khóa có cờ hợp lệ của chính chỉ tiêu đó.
- Tỷ lệ thiếu = 100 × (N − n) / N.
- Khi N = 0 hoặc n = 0, dashboard hiện "Không có dữ liệu".

| Mã | KPI / biểu đồ | Cột | Cờ chọn mẫu | Phép gộp | Mẫu số | Trạng thái thiếu |
|---|---|---|---|---|---|---|
| K1 | Khóa trong bộ lọc | `observation_id` | – | Đếm khóa; đếm riêng `is_missed_slot`, `is_partial_slot` | N | Mốc lỡ vẫn được tính trong N |
| K2 | CI trung bình | `ci` | `valid_ci` | Trung bình cộng trên khóa có cờ đúng | n_ci / N | Hiện "hợp lệ n/N · thiếu %"; không dùng `ci_raw` |
| K3 | Tốc độ trung bình (km/h) | `current_speed_kmh` | `valid_speed` | Trung bình cộng trên khóa có cờ đúng | n_speed / N | Như K2 |
| K4 | Thời tiết hợp lệ, số khóa có mưa | `precipitation_mm`, `weather_code` | `valid_weather` | Đếm khóa; **không cộng mm** | n_weather / N | Hiện tỷ lệ thiếu |
| K5 | Đủ cả ba chỉ tiêu | `ci`, `current_speed_kmh`, thời tiết | giao `valid_ci`, `valid_speed`, `valid_weather` (= `valid_all_metrics`) | Đếm khóa | n_all / N | Chỉ để đối chiếu; không làm mẫu số chung |
| B1 | Chỉ tiêu theo từng buổi chiều | `local_date`, `time_slot`, chỉ tiêu | cờ của chỉ tiêu; `is_missed_slot`, `is_partial_slot` để đánh dấu | Trung bình theo (ngày, mốc) trên các hướng đã chọn | n/N mỗi điểm (hiện khi di chuột) | Không nối qua đêm; 23/11 là vùng xám; × đánh dấu mốc lỡ, △ đánh dấu thu thiếu; điểm có n = 0 bị ngắt nét |
| B2 | Chỉ tiêu theo mốc giờ, ngày thường so với cuối tuần | `time_slot`, `day_of_week`, chỉ tiêu | cờ của chỉ tiêu | **Đều theo ngày**: trung bình từng ngày × mốc trên các hướng đã chọn, rồi trung bình đều các ngày đóng góp ở mốc đó theo loại ngày; dòng tóm tắt dùng trung bình từng ngày rồi đều các ngày | số ngày đóng góp và n/N mỗi mốc; chú giải ghi số ngày | Mốc không có ngày đóng góp ghi "không có dữ liệu" |
| B3 | Xếp hạng hướng | `segment_direction_id`, chỉ tiêu | cờ của chỉ tiêu | Trung bình theo hướng | n hiện trên nhãn cột; thiếu % hiện khi di chuột | Hướng có n = 0 không vẽ |
| B4 | Heatmap hướng × mốc | `segment_direction_id`, `time_slot`, chỉ tiêu | cờ của chỉ tiêu | Trung bình theo ô | n mỗi ô (hiện khi di chuột) | Ô có n = 0 để trống, không tô 0 |
| B5 | Hộp phân bố khi có mưa / không mưa | chỉ tiêu, `precipitation_mm` | giao cờ của chỉ tiêu **và** `valid_weather` | Tứ phân vị, trung bình | n của từng nhóm ghi dưới trục | Ghi chú: quan hệ quan sát, không phải nhân quả |
| B5b | Hiệu mưa − khô (bảng tĩnh) | `tables/rain.csv`, `tables/weather_contrasts.csv` gói 2B | `valid_weather` và cờ chỉ tiêu | Thô (A) và đều theo ô hướng × mốc (C); xem thêm B, D và ngưỡng 2 ngày | n mưa, n khô, số ô, số ngày, số cửa sổ 15 phút | Ghi "Toàn train · không đổi theo bộ lọc"; không nhân quả, không cộng mưa |
| B6 | Số khóa theo mã WMO | `weather_code` | `valid_weather` | Đếm khóa | N | Cột "Thiếu dữ liệu" màu xám |
| B7 | Heatmap tỷ lệ thiếu hướng × ngày | chỉ tiêu | cờ của chỉ tiêu | (N − n)/N mỗi ô | N của ô (hiện khi di chuột) | Cột 23/11 trống |
| B8 | Bảng lý do thiếu | `tables/missing_counts.csv` | – | Đọc sẵn từ gói | 6.216 | qc_block, raw_withheld, resource_or_input_missing, missed |
| B9 | Bảng ngoại lệ phiên thu | `tables/exceptions.csv` | – | Đọc sẵn từ gói | 12 khóa mỗi mốc | Raw mô tả collector gốc 13 hướng |
| B11 | Đối chiếu KPI | `dashboard.csv`, `tables/by_type.csv` gói 2B | như K2, K3, B2 | Chạy lại đúng hàm lọc và KPI với bộ lọc của từng dòng kỳ vọng | N, n, trung bình chưa làm tròn; đạt khi \|chênh\| < 1e-9 | Có dòng rỗng (N = 0 → không có dữ liệu) và dòng đặt lại (6.216 / 5.948 / 5.840 / 6.164 / 5.791) |
| B10 | Mô hình (CV train) | `manifest.json`, `chi_so.csv`, `du_doan.csv` (ML CSV v1) của Hiển | 3.148 khóa OOF có nhãn CI hợp lệ tại t+15 | Bảng điểm theo kịch bản: MAE, RMSE gộp, MAE cân bằng ngày, MAE từng fold, độ phủ, số dòng dự phòng; thực tế so với dự báo; MAE theo hướng | n/3.148 mỗi mô hình, fold 1.179/1.175/794 | Tách t−5/t−10; chỉ nhận `train_oof`, sai một điều kiện là từ chối cả bộ; chưa có OOF thì ghi "Đang chờ OOF"; không áp dụng bộ lọc chung |
| B12 | Phát hiện EDA | `figures/*.png` gói 2B | – | Hình tĩnh đã kiểm checksum | Ghi nguồn và "train 14 ngày" dưới tiêu đề | Không nhúng ảnh ngoài gói |

**Không làm** (theo README_A và PHASE_2A mục 7):
- Không gộp theo tên đường.
- Không cộng lượng mưa giữa các mốc 5 phút hay giữa các hướng.
- Không hiển thị ô thiếu thành 0.
- Không lấy trung bình đơn giản của các tỷ lệ có mẫu số khác nhau; mọi tỷ lệ được tính lại từ số khóa.
- Không dùng `valid_all_metrics` làm mẫu số chung.
- Không lọc toàn bảng theo `model_ready`.
- Không bỏ các ứng viên IQR.

## 5. Phạm vi dữ liệu và cập nhật

- Chỉ dùng train. Dashboard toàn kỳ, 24 ngày, chỉ cập nhật sau khi đánh giá test xong và Kiên mở toàn bộ dataset.
- Hình EDA lấy trực tiếp từ gói phase2b_A đã kiểm checksum, không đọc thư mục ảnh ngoài.
- Kết quả ML: chỉ đặt bộ OOF train đã xác nhận manifest vào `dau_vao/ml/` của thư mục build riêng, đúng ba tệp `manifest.json`, `chi_so.csv`, `du_doan.csv` theo ML CSV v1 (đặc tả và thứ tự kiểm tra ở README.md). Sau đó chạy lại script. Không có tham số mở test.
