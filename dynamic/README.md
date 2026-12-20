# Dynamic Dashboard v1 · tự cập nhật và phát lại offline

Phụ trách: Nguyễn Hữu Bảo Lộc. Phân công: `docs/phases/DYNAMIC_DASHBOARD.md` (DD-01 … DD-06).

Dashboard theo dõi 12 hướng tuyến trong khung 16:00–19:00 (37 mốc, bước 5 phút). Trang tự nhận snapshot mới qua HTTP,
đổi KPI và biểu đồ ngay trong trang đang mở, không build lại HTML, không reload. Khi không có provider, cùng một tệp HTML
phát lại phiên đã nhúng sẵn, chạy được khi rút mạng.

> **Luồng tự cập nhật hiện là SYNTHETIC DEMO · simulated stream**, phát từ fixture `dynamic_dashboard_Loc_v1.zip`
> (tên đường "Đường mô phỏng 1…6", ID `DEMO_01…12`, ngày 2031). Không phải dữ liệu giao thông thật và không được gọi là LIVE.
> Phiên quan sát thật (danh mục `main12`) chỉ được **phát lại sau phiên** từ gói riêng, nhãn "DỮ LIỆU QUAN SÁT · phát lại";
> xem mục [Phiên quan sát phát lại](#phiên-quan-sát-phát-lại). Chưa có feed realtime được phép.

| Tệp | Vai trò | Commit |
|---|---|---|
| `provider.py` | Provider cục bộ (thư viện chuẩn): dựng trang, phát luồng mô phỏng, phục vụ API | Có |
| `tao_demo.py` | Kiểm gói fixture (SHA-256, `SHA256SUMS`, hợp đồng) và dựng HTML tự chứa | Có |
| `hop_dong.py` | Bộ kiểm hợp đồng dữ liệu v1 phía Python | Có |
| `khung_dynamic.html` | Template sạch: giao diện, bộ kiểm hợp đồng JS, poll, replay, selftest. Không chứa dữ liệu | Có |
| `kiem_thu_dynamic.py` | Kiểm thử hợp đồng, provider HTTP, selftest trình duyệt, replay offline, đầu-cuối | Có |
| `out/dynamic_demo.html` | Sản phẩm dựng, nhúng Plotly và phiên fixture | **Không** (gửi riêng) |
| `out/dynamic_quan_sat.html` | Bản nghiên cứu offline nhúng phiên quan sát thật | **Không**, chỉ dùng nội bộ nhóm |
| `out/kiem_thu_dynamic.json`, `out/*.png` | Bằng chứng kiểm thử | **Không** |
| `runtime/latest.json` | Frame provider đang phát | **Không** |
| Fixture, ZIP | Giải nén ngoài Git | **Không** |

## Chạy

Môi trường giống dashboard v2 (Python 3.11 + `dashboard/requirements.txt`, chỉ cần `plotly` để dựng trang).

```powershell
py -3.11 -m venv .venv-dashboard
.\.venv-dashboard\Scripts\python -m pip install -r dashboard\requirements.txt

# Một lệnh: kiểm fixture, dựng trang, mở provider tại http://127.0.0.1:8765/?poll=10
.\.venv-dashboard\Scripts\python dynamic\provider.py --fixtures <đường dẫn>\dynamic_dashboard_Loc_v1.zip --wait-viewer

# Chỉ dựng bản offline (mở trực tiếp dynamic\out\dynamic_demo.html, tự vào chế độ phát lại)
.\.venv-dashboard\Scripts\python dynamic\tao_demo.py --fixtures <đường dẫn>\dynamic_dashboard_Loc_v1.zip

# Kiểm thử (cần đã dựng trang; dùng Chrome hoặc Edge headless, đặt biến CHROME để chọn trình duyệt)
.\.venv-dashboard\Scripts\python dynamic\kiem_thu_dynamic.py --fixtures <đường dẫn>\dynamic_dashboard_Loc_v1.zip
```

Tùy chọn provider:

| Cờ | Ý nghĩa |
|---|---|
| `--interval 20` | Giây thật giữa hai mốc (mốc thật cách 300 s). Đồng hồ mô phỏng chạy nhanh `300 / interval` lần |
| `--wait-viewer` | Phát 16:00 ngay, chờ trình duyệt đầu tiên tải rồi mới chạy tiếp (tiện quay video) |
| `--start N`, `--stop-after K` | Bắt đầu ở mốc thứ N, dừng sau K frame. Khi luồng dừng, trang chuyển DELAYED rồi STALE |
| `--scenario partial / stale / no_data / complete` | Giữ cố định một fixture `latest_*`, đồng hồ mô phỏng tốc độ 1 |
| `--no-build` | Dùng lại `out/dynamic_demo.html` đã dựng |

Tham số URL của trang: `?poll=10` (5–300 s, mặc định 60), `?mode=replay`, `?slot=13` (mở phát lại ở mốc 17:05),
`#selftest` kèm `?test=1` để chạy bộ tự kiểm trong trình duyệt.

## Phiên quan sát phát lại

Gói phiên quan sát riêng (ZIP có `SHA256SUMS` và `sessions/YYYY-MM-DD.json`) **không commit, không đăng công khai**.
Mỗi phiên theo hợp đồng session v1.0: `source_mode = REPLAY` (chế độ hiển thị), `source_origin = observed`,
`data_scope = operational`, `research_eligible = false`, `provenance` (run, commit, digest, registry). `observed_at` và
`published_at` là null nên độ tươi là UNKNOWN; giờ xuất (`generated_at`) không được dùng thay giờ đo.

Hai cách nạp, cùng một bộ kiểm `validateSession` (37 frame đúng thứ tự, 12 ID thuộc `main12`, null giữ nguyên):

```powershell
# 1. Mở bất kỳ bản HTML nào, chọn "Phát lại" → "Mở tệp phiên JSON…" → chọn sessions\YYYY-MM-DD.json
#    (cùng ngày nạp lại: trùng nội dung thì chọn lại, khác nội dung thì thay phiên cũ)
# 2. Dựng bản offline nhúng sẵn mọi phiên trong gói (kiểm checksum, kiem_phien main12, observed, research_eligible = false)
.\.venv-dashboard\Scripts\python dynamic\tao_demo.py --fixtures <gói fixture> --sessions <gói phiên quan sát>
#    → dynamic\out\dynamic_quan_sat.html (chỉ dùng nội bộ)
```

Hiển thị: nhãn **DỮ LIỆU QUAN SÁT · phát lại phiên dd/mm/yyyy · không phải LIVE** (không dùng nhãn SYNTHETIC), trạng thái
REPLAY. Tên hướng lấy từ danh mục (`đường · A → B`; hai hướng trùng nhãn thêm `#` + 4 ký tự ID), nhãn gốc của nguồn (tọa độ
đầu → cuối) nằm ở tooltip thẻ hướng. Bảng nguồn ghi run, commit, registry, digest CSV và `research_eligible = false`.
So sánh cùng mốc với **các phiên quan sát khác đã nạp, cùng loại ngày** (ngày thường/cuối tuần), cùng hướng; không bao giờ
so với baseline mô phỏng. Δ = CI − giá trị so sánh, % chỉ khi mẫu số > 0, ghi rõ n.

## Kiến trúc

Theo `ARCHITECTURE.md` của gói: **B là chính, C dự phòng**. Không dùng phương án A vì chưa có feed từng mốc được phép.

```
fixture replay_session ──► provider.py ──kiểm hợp đồng──► runtime/latest.json (ghi tạm + os.replace)
                               │                                  │
                               │  127.0.0.1, cùng origin          ▼
trình duyệt ◄── GET / (HTML) ──┤                   GET /api/v1/latest (ETag, 304, no-cache)
            ◄── poll ──────────┘                   GET /api/v1/status (sim_clock_rate)
                                                   GET /api/v1/session?date=… (đủ 37 mốc mới trả)

dynamic_demo.html (file://) ──► chế độ phát lại phiên nhúng sẵn, không fetch
```

- **Provider (B).** Chỉ bind `127.0.0.1`. Chỉ phục vụ 5 đường dẫn cố định, không phục vụ thư mục, mọi đường dẫn
  khác trả 404, POST trả 501. Mỗi frame được `hop_dong.kiem_snapshot` kiểm trước khi ghi. `latest.json` được ghi ra tệp
  tạm rồi `os.replace`; HTTP phục vụ bản trong bộ nhớ chỉ được cập nhật sau khi thay tệp xong, nên không có trạng thái
  nửa vời (Windows khóa tệp đích khi đang đọc). Trang có CSP `default-src 'none'; connect-src 'self'`: trình duyệt không
  gọi được dịch vụ ngoài nào.
- **Trình duyệt.** Fetch ngay khi mở, sau đó mỗi chu kỳ poll tính từ khi request trước kết thúc. Không chồng request.
  Gửi `If-None-Match`. Kiểm HTTP, JSON, schema, ngày, phiên bản, miền số, đủ 12 ID duy nhất trước khi đưa frame vào
  KPI hay biểu đồ. Lỗi giữ frame tốt gần nhất và lần tải thành công gần nhất, giãn cách `poll × 2ⁿ` tối đa 5 phút,
  tôn trọng `Retry-After`. Timeout 8 s bằng `AbortController`. Phản hồi đến sau khi đổi chế độ bị bỏ.
  Vẽ bằng `Plotly.react` với `uirevision` cố định. Không đụng `const D` hay OOF của dashboard v2.
- **Phát lại (C).** Cùng hàm hiển thị. Phát theo chỉ số mốc, một timer duy nhất (đếm bằng `S.rep.armed`); đổi tốc độ
  hủy timer cũ; tới 19:00 thì dừng; đặt lại về 16:00 và tạm dừng; đổi sang theo dõi thì dừng phát. Có nút mở tệp phiên
  JSON, kiểm như API.

## Hợp đồng dữ liệu v1 và cách hiển thị

Kiểm hai phía (Python `hop_dong.py`, JS `validateSnapshot`) theo `DYNAMIC_DASHBOARD_DATA_CONTRACT_v1.md`:
schema 1.x, `timezone = Asia/Ho_Chi_Minh`, mọi timestamp ISO có `+07:00`, `observed ≤ generated ≤ published`,
mốc 16:00–19:00 bước 5 phút và khớp `scheduled_at`, đúng 12 hàng ID duy nhất thuộc một danh mục, CI ∈ [0, 1],
tốc độ ≥ 0, mưa ≥ 0, mã WMO nguyên 0–99, cờ hợp lệ thì giá trị không null, `valid_weather = false` thì mưa và mã
thời tiết đều null, `missing_reason` thuộc 6 mã, `COMPLETE` cần đủ 12 CI và 12 tốc độ.

| Trường | Hiển thị |
|---|---|
| `congestion_index`, `speed_kmh` | KPI trung bình trên các hướng hợp lệ (ghi rõ `n/12`), thẻ từng hướng, heatmap, cột |
| `quality_flags`, `missing_reason` | Giá trị thiếu hiện "—" kèm chip lý do, ô heatmap xám. Không thay 0 cho null. Toàn thiếu thì KPI null, không chia 0 |
| `precipitation_mm`, `weather_code` | Mưa 0 mm hiện "Không mưa"; thiếu thời tiết hiện "Thời tiết: —", không suy ra trời khô |
| CI cao nhất / thấp nhất | Liệt kê đủ các hướng đồng hạng |
| `observed_at`, `published_at`, `freshness` | Giờ đo, giờ phát, tuổi dữ liệu tính lại tại client; lần tải thành công hiện riêng |
| `historical_reference` | Chỉ so khi cùng `source_mode`, cùng mốc, cùng loại ngày. Δ = CI − TB; % chỉ khi n > 0 và TB > 0 |

Quy tắc nhận frame khi theo dõi: cùng `data_version` cùng nội dung thì bỏ qua; cùng version khác nội dung thì từ chối;
mốc lùi hoặc phiên cũ hơn thì từ chối; bản sửa cùng mốc phải có `published_at` muộn hơn và thay nguyên frame; sang phiên
mới thì xóa các mốc của phiên cũ, không trộn ngày.

### Trạng thái

Ưu tiên cảnh báo: REPLAY → OFFLINE → ERROR → NO DATA → STALE → DELAYED → LIVE / SNAPSHOT. Nhãn SYNTHETIC DEMO luôn
hiện riêng ở góc trên khi `source_mode = SYNTHETIC`.

| Nhãn | Khi nào |
|---|---|
| LIVE | `source_mode = LIVE`, FRESH, có `published_at`, có traffic hợp lệ và kết nối tốt. **Không bao giờ xảy ra với fixture** |
| SNAPSHOT | Frame mới nhưng không đủ điều kiện LIVE (gồm mọi frame SYNTHETIC còn mới) |
| DELAYED / STALE | Tuổi 361–600 s / > 600 s (quy ước chu kỳ 300 s). Thiếu giờ đo → UNKNOWN; giờ đo ở tương lai → báo lệch đồng hồ |
| REPLAY | Đang phát lại phiên nhúng hoặc tệp |
| OFFLINE | Mở bằng `file://` (chỉ phát lại được) hoặc mất kết nối provider; giữ frame cuối |
| ERROR | HTTP lỗi, JSON hỏng, frame sai hợp đồng, `source_status = ERROR` |
| NO DATA | `source_status = NO_DATA` |

**Đồng hồ mô phỏng.** Fixture mang ngày 2031, so với giờ máy sẽ thành "lệch đồng hồ". Với dữ liệu không phải LIVE,
trang neo đồng hồ tại `freshness.as_of` của frame vừa nhận và cho chạy với tốc độ `sim_clock_rate` provider báo
(300 / interval). Nhờ vậy luồng chạy đều thì FRESH, provider ngừng phát thì tuổi tăng thật sự qua DELAYED tới STALE.
Timestamp trong frame không bị sửa. Frame LIVE luôn dùng giờ máy.

### Danh mục ID

- `DEMO`: `DEMO_01…12` từ fixture, thứ tự cố định.
- `main12`: 12 hướng thật dựng từ registry công khai `analysis/phase1/routes.json` (13 đường dẫn, bỏ
  `P_0f0190d731b07ef2__B_TO_A`), dùng cho phiên quan sát. Nguyễn Oanh có hai hướng B → A và Quang Trung có hai hướng
  A → B nên nhãn trùng được thêm hậu tố ID. Một frame phải thuộc trọn một danh mục; trộn ID hai danh mục bị từ chối.

## Kiểm thử

`kiem_thu_dynamic.py` ghi `out/kiem_thu_dynamic.json`. Lần chạy v1 (`1ba000a`): 146/146 trên cả Chrome 159 và Edge 159
(Windows 11, Python 3.11.9). Thêm `--sessions <gói phiên quan sát>` để chạy nhóm 7; kết quả số liệu thật không ghi vào repo.

| Nhóm | Ca | Nội dung |
|---|---|---|
| Hợp đồng (Python) | 28 | 6 fixture hợp lệ; từ chối sai timezone, offset, ngày, mốc, thứ tự giờ, schema, mode, 11/13 hàng, trùng/lạ ID, CI > 1, CI chuỗi, NaN, tốc độ âm, WMO thập phân, cờ hợp lệ mà null, COMPLETE thiếu CI, mã thiếu lạ, age âm; mưa 0 hợp lệ |
| Provider HTTP | 32 | 200 + ETag, 304, `no-cache`, `nosniff`, đọc dồn dập trong lúc thay nguyên tử, không lùi mốc, complete → partial, 12 đường dẫn ngoài danh sách đều 404, POST 501, CSP, không nghe trên IP LAN, session 404/200, 3 kịch bản cố định |
| Quét tĩnh | 4 | Không script/style ngoài, không khóa/token, dữ liệu nhúng chỉ SYNTHETIC, `innerHTML` chỉ nhận icon hằng |
| Selftest trình duyệt (`file://`, chặn mạng) | 80 + 2 | Phiên quan sát thử (main12, giờ đo null): nhãn QUAN SÁT, không tọa độ, 12 nhãn khác nhau, so cùng mốc chỉ cùng loại ngày, bảng nguồn, 19:00 không NaN. Hợp đồng JS, KPI complete/partial, đồng hạng, mưa 0, toàn thiếu, ngưỡng tuổi 360/361/600/601, LIVE/SNAPSHOT/DELAYED/STALE/OFFLINE/NO DATA/REPLAY, lệch đồng hồ, trùng version, mốc lùi, bản sửa, đổi phiên, 304, 404, 429 `Retry-After`, 500, JSON hỏng, timeout, mất mạng và phục hồi, không chồng request, phản hồi muộn, 37 mốc phát lại, một timer, tạm dừng, đặt lại, đổi tab, dừng ở 19:00, tên đường chứa HTML, tệp phiên thiếu mốc |
| Phát lại offline | 3 | `file://` chặn mạng ở 16:00, 17:05, 19:00 |
| Đầu-cuối | 6 | Một trang qua provider thật: 16:00 COMPLETE 12/12 → 16:05 PARTIAL 11/12 (→ 16:10), có 304, không từ chối, không NaN, không LIVE, luồng dừng thì STALE |
| Phiên quan sát (tùy chọn) | 2 + 2 × phiên + 3 | Checksum, `kiem_phien` main12, REPLAY/observed/research_eligible false, giờ đo null → UNKNOWN, CI thiếu giữ null; `file://` chặn mạng ở 16:00, 17:45, 19:00 với nhãn QUAN SÁT, không SYNTHETIC/LIVE, không tọa độ |

Hồi quy dashboard v2: nhánh này không sửa `dashboard/` (`git diff ee6510a -- dashboard/` rỗng). Dựng lại từ hai gói train
và bộ OOF commit `88231b1` cho HTML trùng byte với bản đã bàn giao (sha256 `70b29064…`); tab Đối chiếu KPI 217/217,
`kiem_thu_ml.py` 34/34.

## Giới hạn

- Luồng tự cập nhật chỉ có dữ liệu mô phỏng. Phiên quan sát thật chỉ có sau khi thu xong cả phiên (không có feed
  realtime), nên chỉ phát lại; độ trễ thật sẽ là chờ thu + ETL + phát hành + cache + chu kỳ poll.
- P1 bản đồ **không làm**: đặt dữ liệu DEMO lên hình học đường thật sẽ khiến số giả trông như của tuyến thật. Khi có
  nguồn thật theo danh mục `main12` thì mới gắn geometry đã duyệt.
- Với dữ liệu mô phỏng, so sánh lịch sử chỉ có ở mốc 16:00 vì `historical_reference` chỉ có mốc này (n = 4). Với phiên
  quan sát, n là số phiên khác cùng loại ngày đã nạp (hiện thường n = 1), chỉ mang tính mô tả.
- P2 (cảnh báo, giao diện điện thoại, toàn màn hình, xuất ảnh) bị cắt theo thứ tự ưu tiên của phân công.
- Trang dựng khoảng 5 MB vì nhúng Plotly để chạy không cần mạng.
