# Dashboard offline v2 · Train · 14 ngày

Phụ trách: Nguyễn Hữu Bảo Lộc. Dashboard là một file HTML tĩnh, nhúng sẵn Plotly.js, mở bằng trình duyệt và không cần mạng.

| File | Vai trò | Commit |
|---|---|---|
| `tao_dashboard.py` | Đọc hai ZIP, kiểm tra checksum, kích thước, khóa và 7 cờ; nạp bộ OOF nếu có; dựng HTML | Có |
| `kiem_thu_ml.py` | Kiểm thử trình nạp OOF bằng fixture giả sinh trong thư mục tạm | Có |
| `khung_dashboard.html` | Template sạch, không chứa dữ liệu | Có |
| `requirements.txt` | Khóa phiên bản môi trường (Python 3.11) | Có |
| `THIET_KE_DASHBOARD.md` | Wireframe, bộ lọc, bảng đối chiếu KPI với cột và cờ | Có |
| `dashboard_train.html` | Sản phẩm dựng, **nhúng dữ liệu từng quan sát** | **Không**, chỉ gửi riêng |
| `dau_vao/ml/` | Bộ OOF train đã xác nhận (manifest + 2 CSV) | **Không** |

## Dựng

Dùng `--goi` cho gói A Phase 2A và `--goi-2b` cho gói A Phase 2B. Không thay bằng gói 3B.1.

```powershell
py -3.11 -m venv .venv-dashboard
.\.venv-dashboard\Scripts\python -m pip install -r dashboard\requirements.txt
.\.venv-dashboard\Scripts\python dashboard\tao_dashboard.py --goi <ZIP A 2A> --goi-2b <ZIP A 2B> --out dashboard\dashboard_train.html
```

Script in SHA-256 của hai ZIP và dừng nếu một trong các điều kiện sau sai: checksum trong `SHA256SUMS.txt` của từng gói, hash `analytical.csv`, kích thước 6.216 × 90, khóa (ngày, mốc, hướng) duy nhất, lưới 14 ngày × 37 mốc × 12 hướng, số đếm 7 cờ. Đây là kiểm tra đầu vào trong Python, tách biệt với 217 phép đối chiếu KPI chạy trong trình duyệt.

Khi chưa có bộ OOF (không có `dau_vao/ml/` hoặc thư mục rỗng), dashboard vẫn dựng đủ phần EDA và tab mô hình ghi **Đang chờ OOF**.

## Nhập kết quả mô hình (ML CSV v1)

Thư mục ML (mặc định `dashboard/dau_vao/ml/` của thư mục build riêng, đổi bằng `--ml-dir`) phải chứa **đúng ba tệp**:

- `chi_so.csv`, header `mo_hinh,tap,scenario,fold,chi_so,gia_tri,n`
- `du_doan.csv`, header `mo_hinh,tap,scenario,fold,segment_direction_id,local_date,time_slot,target_time,y_that,y_du_doan,is_fallback`
- `manifest.json`:

```json
{
  "schema": "ML_CSV_v1",
  "nguon": "train_oof",
  "data_version": "20261213_main12_v1_phase2a",
  "commit": "<SHA git của mã xuất>",
  "mo_hinh": { "B3_Hybrid": "H + α(P − H), α fit trên train từng fold", "...": "..." },
  "tep": {
    "chi_so.csv":  { "so_dong": 0, "sha256": "<64 hex>" },
    "du_doan.csv": { "so_dong": 0, "sha256": "<64 hex>" }
  }
}
```

`so_dong` là số dòng dữ liệu, không tính header. `mo_hinh` liệt kê mọi mã có trong hai CSV, kể cả mô hình chỉ có chỉ số như B1 raw.

Trình nạp kiểm theo thứ tự sau và **từ chối cả bộ** ở lỗi đầu tiên. Khi đó script dừng, không tạo HTML, không âm thầm bỏ dòng.

1. Thư mục có đúng ba tệp. Manifest đúng `schema`, `nguon`, `data_version`, có `commit` và bảng mã mô hình. SHA-256 từng CSV khớp manifest **trước khi đọc nội dung**.
2. Header và thứ tự cột đúng. Số dòng khớp manifest, không ô trống, số thập phân dùng dấu chấm và hữu hạn.
3. Miền giá trị:
   - `tap` chỉ nhận `train_oof`.
   - `scenario` chỉ nhận `t_minus_5` hoặc `t_minus_10`.
   - `fold` nhận 1, 2, 3 (và `all` trong `chi_so`).
   - Ngày phải thuộc đúng fold: 26–28/11, 29/11–01/12, 02–03/12.
   - Hướng thuộc 12 hướng train.
   - `time_slot` từ 16:00 đến 18:45, `target_time` bằng t + 15.
   - `is_fallback` bằng 0 hoặc 1.
4. Khóa duy nhất, ở cả dự báo và chỉ số. Với mỗi mô hình có dự báo và mỗi kịch bản, tập khóa phải trùng đúng 3.148 khóa OOF suy từ train (1.179/1.175/794). `y_that` phải bằng CI hợp lệ của train tại t + 15.
5. `chi_so.csv`:
   - Đủ 4 fold × 3 chỉ số cho mỗi mô hình × kịch bản.
   - n nhất quán giữa các chỉ số, và n của `all` bằng tổng n các fold.
   - coverage = n / số khóa kỳ vọng.
   - Với mô hình có dự báo, MAE và RMSE tính lại từ `du_doan.csv` (e = dự báo − thực tế, `all` tính trực tiếp trên dòng) phải lệch không quá 1e-6.
   - Mô hình chỉ có chỉ số phải thiếu độ phủ. Mô hình đủ phủ bắt buộc có dự báo.

Số chỉ số được kiểm, ví dụ bộ ML_CSV_v1 của Phase 3B.1 có 192 dòng `chi_so.csv` (8 mô hình × 2 kịch bản × 4 fold × 3 chỉ số):
- **168/168** dòng của 7 mô hình đủ phủ được tính lại từ `du_doan.csv` và so với `chi_so.csv` (MAE, RMSE, coverage). Đây là con số "đối chiếu" hiện trong tab Mô hình.
- **24** dòng của B1 raw không có dự báo từng dòng trong `du_doan.csv`, nên dashboard không tính lại được MAE/RMSE. Khi dựng, dashboard chỉ kiểm cấu trúc (bước 5: đủ khóa, n nhất quán và ≤ N, coverage = n/N, tổng n các fold, không đủ phủ). Giá trị MAE/RMSE của B1 raw được kiểm định riêng ngoài dashboard.
- Tổng **192/192**. Tab Mô hình ghi rõ cách chia này ngay dưới dòng đối chiếu.

Tab **Mô hình (CV train)**:
- Tách kịch bản t−5 / t−10 ở nút chọn, nhãn, bảng và biểu đồ.
- Bảng xếp theo MAE gộp tăng dần trong nhóm đủ phủ, hòa thì xét RMSE. Bảng kèm MAE cân bằng ngày, MAE từng fold, độ phủ, số dòng dự phòng và cột đối chiếu với `chi_so.csv`.
- Chỉ vẽ thực tế so với dự báo và MAE theo hướng khi có OOF đã qua các bước trên.

## Kiểm tra

```powershell
.\.venv-dashboard\Scripts\python dashboard\kiem_thu_ml.py --goi <ZIP A 2A> --goi-2b <ZIP A 2B>
```

- **Fixture ML:** script sinh bộ OOF giả trong thư mục tạm của hệ điều hành rồi xóa. Nhãn lấy từ train, dự báo bằng nhãn cộng nhiễu (seed 42), cùng mô hình nhưng hai kịch bản có sai số khác nhau. Có 34 ca:
  - chưa có ML và bộ hợp lệ;
  - từ chối `validation`/`test` giả;
  - sai ngày, sai fold, sai scenario;
  - trùng khóa, thiếu dòng, sai header, sai giờ đích, sai hướng, sai nhãn;
  - NaN, lệch chỉ số 1e-5, hash sai, tệp lạ;
  - dựng HTML thật từ bộ hợp lệ, và dừng khi bộ có dòng test.

  Fixture chứa nhãn train, nên không đặt vào `dau_vao/ml/` và không commit.
- **Đối chiếu KPI:** mở tab Đối chiếu KPI. Tab chạy lại các bộ lọc trong `dashboard.csv` và `tables/by_type.csv` bằng đúng hàm lọc và hàm KPI của biểu đồ, so trung bình chưa làm tròn. Kỳ vọng 217/217 đạt, gồm cả trường hợp rỗng và đặt lại.
- **Offline:** ngắt mạng rồi mở `dashboard_train.html`. File không tải tài nguyên ngoài.

## Quy tắc hiển thị

- Chỉ dùng train 14 ngày, không mở validation hay test.
- Lọc ngày, giờ, hướng trước rồi đếm N, sau đó mới xét cờ riêng của từng chỉ tiêu (`valid_ci`, `valid_speed`, `valid_weather`).
- Không điền ô thiếu, không thay CI bằng `ci_raw`, không cộng lượng mưa lặp và không lọc chung bằng `model_ready`.
- Tab EDA chỉ nhúng hình trong gói phase2b_A đã kiểm checksum.
- Điểm mô hình là CV train với độ trễ mô phỏng, không phải kết quả validation, test hay vận hành thời gian thực.
- Nguồn: TomTom Orbis, Open-Meteo và © OpenStreetMap contributors.

# Dashboard tĩnh dự phòng Full24 (Phase 6B)

Bản dự phòng bắt buộc cho buổi báo cáo khi dashboard động gặp sự cố. Một tệp HTML tự chứa, mở đúp offline, không cần Python, provider hay CDN. Chỉ hiển thị `research_full24_v1`: 24 ngày × 12 hướng × 37 mốc = 10.656 khóa. Không có phiên vận hành, dữ liệu mô phỏng hay kết luận sơ bộ trên train. Bản v2 ở trên giữ nguyên.

| File | Vai trò | Commit |
|---|---|---|
| `tao_dashboard_full24.py` | Đọc ba gói, kiểm SHA256SUMS từng gói và hợp đồng Research (dùng lại `dynamic/goi_nghien_cuu.py`), nhúng lưới khóa và bảng đã duyệt | Có |
| `khung_dashboard_full24.html` | Template sạch, không chứa dữ liệu | Có |
| `kiem_thu_full24.py` | Kiểm thử Chrome/Edge headless thật qua DevTools: hai viewport, chặn mạng, chuột và bàn phím thật | Có |
| `dashboard_static_full24.html` | Sản phẩm dựng, **nhúng dữ liệu từng khóa** | **Không**, chỉ gửi riêng |

```powershell
.\.venv-dashboard\Scripts\python dashboard\tao_dashboard_full24.py --full24 ..\phase5_Loc_dashboard_full24_v1.zip `
  --noi-dung ..\phase5_Loc_research_content_v1.zip --goi-6b ..\phase6b_Loc_dashboard_report_v2.zip --out <thư mục riêng>\dashboard_static_full24.html
.\.venv-dashboard\Scripts\python dashboard\kiem_thu_full24.py <thư mục riêng>\dashboard_static_full24.html --anh <thư mục ảnh> --log <tệp json>
```

Nội dung theo thứ tự ưu tiên hình của Phase 6B:

1. **Tổng quan và dữ liệu thiếu:** phát hiện chính, tỷ lệ thiếu theo hướng × ngày, mặt nạ hợp lệ và lý do thiếu, lọc phiên đủ loại 7.720/9.940 khóa chung và làm lệch CI, tốc độ, thành phần hướng.
2. **Theo giờ và hướng:** CI và km/h theo 37 mốc với cửa sổ 17:45–18:00 và đỉnh 17:55, đỉnh từng ngày, xếp hạng 12 hướng (Trương Định top 3 23/24 ngày), cặp Nguyễn Oanh +0,056 CI, heatmap hướng × mốc.
3. **Cuối tuần và mưa:** CI −9,96%, tốc độ +6,35% trên mẫu chính, khoảng bootstrap, LOO, seed và cách giữ mẫu tách riêng; mưa gộp so với cân bằng ô, thành phần mẫu, không suy luận nhân quả.
4. **Tương quan và ML:** Pearson, Spearman, phụ thuộc thời gian, hạ tầng ở mức thăm dò; bảng ML cố định OOF, kiểm định, kiểm tra × t − 5, t − 10.

Quy tắc:

- Bộ lọc ngày và hướng chỉ đổi KPI và các khung có nhãn **Theo bộ lọc**. Khung **Cố định · Full24** (kết luận, bootstrap, ML) lấy nguyên từ bảng đã duyệt, không đổi theo bộ lọc.
- Không bootstrap, suy luận hay tính kết quả mới trong trang. Phép tính duy nhất là mô tả (trung bình, trung vị, đếm) của các khóa đang chọn.
- Ô thiếu giữ null: đồ thị để khoảng trống, KPI ghi N/A, không thay bằng 0.
- Tab **Đối chiếu KPI** tính lại từ 10.656 khóa và so với bảng 5A/5B/6B (67 phép, sai số 1e−9). Kỳ vọng 67/67 đạt.
