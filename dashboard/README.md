# Dashboard offline v1 · Train · 14 ngày

Phụ trách: Nguyễn Hữu Bảo Lộc. Dashboard là một file HTML tĩnh, nhúng sẵn Plotly.js, mở bằng trình duyệt và không cần mạng.

| File | Vai trò | Commit |
|---|---|---|
| `tao_dashboard.py` | Đọc hai ZIP, kiểm tra checksum, kích thước, khóa và 7 cờ rồi dựng HTML | Có |
| `khung_dashboard.html` | Template sạch, không chứa dữ liệu | Có |
| `requirements.txt` | Khóa phiên bản môi trường (Python 3.11) | Có |
| `THIET_KE_DASHBOARD.md` | Wireframe, bộ lọc, bảng đối chiếu KPI với cột và cờ | Có |
| `dashboard_train.html` | Sản phẩm dựng, **nhúng dữ liệu từng quan sát** | **Không**, chỉ gửi riêng |

## Dựng

Đặt hai gói Kiên gửi riêng (`phase2a_A_main12_train_20261213_v1.zip`, `phase2b_A_eda_train_20261213_v1.zip`) ở thư mục cha của `dashboard/`, hoặc chỉ đường dẫn bằng tham số.

```powershell
py -3.11 -m venv .venv-dashboard
.\.venv-dashboard\Scripts\python -m pip install -r dashboard\requirements.txt
.\.venv-dashboard\Scripts\python dashboard\tao_dashboard.py --goi <ZIP 2A> --goi-2b <ZIP 2B> --out dashboard\dashboard_train.html
```

Script in SHA-256 của hai ZIP và dừng nếu một trong các điều kiện sau sai: checksum trong `SHA256SUMS.txt` của từng gói, hash `analytical.csv`, kích thước 6.216 × 90, khóa (ngày, mốc, hướng) duy nhất, lưới 14 ngày × 37 mốc × 12 hướng, số đếm 7 cờ.

## Kiểm tra

- Mở tab **Đối chiếu KPI**. Tab này chạy lại các bộ lọc trong `dashboard.csv` và `tables/by_type.csv` bằng đúng hàm lọc và hàm KPI của biểu đồ, rồi so trung bình chưa làm tròn. Kết quả mong đợi là 217/217 đạt, gồm cả trường hợp rỗng và đặt lại.
- Ngắt mạng rồi mở `dashboard_train.html`. File không tải tài nguyên ngoài.

## Quy tắc hiển thị

Chỉ dùng train 14 ngày, không mở validation hay test. Lọc ngày, giờ, hướng trước rồi đếm N, sau đó mới xét cờ riêng của từng chỉ tiêu (`valid_ci`, `valid_speed`, `valid_weather`). Không điền ô thiếu, không thay CI bằng `ci_raw`, không cộng lượng mưa lặp và không lọc chung bằng `model_ready`. Nguồn: TomTom Orbis, Open-Meteo và © OpenStreetMap contributors.
