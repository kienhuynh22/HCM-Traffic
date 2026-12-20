# DS111 · Phase 2A

Chạy từ gốc repo với Python 3.11 trong môi trường riêng theo requirements-analysis.txt.
Không cần API, mạng hoặc môi trường collector.

```powershell
.\.venv-analysis\Scripts\python.exe -B -m analysis.phase2a
.\.venv-analysis\Scripts\python.exe -B -m unittest analysis.phase2a.test_phase2a -v
```

## Hợp đồng

- schema.py kiểm tra checksum manifest Phase 1B đã ghim và đúng năm tệp trong danh sách INPUTS.
  Dùng routes.csv tĩnh và bốn tệp train của 20261213_main12_v1. Chỉ đọc giá trị train.
  Kiểm tra khóa, lịch, timezone, mã UTC, trạng thái collector và schema từ analysis/phase1/dictionary.tsv.
  Lỗi cấu trúc, parse hoặc checksum dừng lần chạy trước khi xuất. Không ép lỗi thành ô thiếu.
- quality.py đối chiếu rules.csv với ETL tại src/processing/{target,dataset,pipeline,covariates}.py,
  src/sources/weather.py, config/policy.yaml và analysis/phase1/validate.py.
  Các quy tắc speed.*, ci.*, weather.* quyết định tính hợp lệ của từng nhóm cùng điều kiện có giá trị.
  Các lỗi khác ghi riêng để rà soát. Không dùng cờ chất lượng như biến đầu vào mặc định.
- diagnostics.py tách thiếu theo phép đo, trạng thái raw, ngày, hướng, mốc và nhóm ngày.
  blank là ô rỗng nguồn. unavailable gồm thiếu hoặc vi phạm kiểm tra của phép đo tương ứng.
  Xem missing_reasons.csv cùng quality_codes.csv để đối chiếu các mã đồng xuất hiện.
  Mốc partial có thể giữ phép đo. Không quy mọi lỗi tại mốc đó cho API.
- RouteIQR.fit nhận một Series số hợp lệ của một hướng và một biến. Nếu tái sử dụng cho ML,
  chỉ fit trong phần huấn luyện của fold thời gian rồi transform dữ liệu tiếp theo của cùng hướng.
  Không chuyển bảng ứng viên hay ngưỡng toàn train thành feature.
- figures.py và report.py tạo chẩn đoán tiếng Việt. Nhãn hình dùng bốn ký tự sau P_ và chiều đi
  để phân biệt tên trùng. Nối bằng mã hướng đầy đủ.

## Sản phẩm cục bộ

data/processed/20261213_main12_v1_phase2a/train/ chứa analytical.csv dạng UTF-8 BOM, dictionary.csv,
schema.json, audit.json, manifest.json và SHA256.json. Giữ 83 ô nguồn theo từng dòng rồi thêm bảy mask.
Đọc dạng chuỗi với keep_default_na=False. Dùng normalize trên 83 cột nguồn theo đúng thứ tự và từ điển
Phase 1, đọc mask bằng parse với kiểu bool. Không dùng bool trên chuỗi.
Không điền thiếu, không thay số 0, không xóa ngoại lệ, không phát hành feature ML.

reports/phase2a/ chứa preprocessing_report.md, tables/, figures/ và SHA256.json.
Trong checksum của train, đường dẫn reports/ tính từ gốc repo, các tệp khác tính từ thư mục train mới.
Từng tệp checksum loại chính nó. Pipeline dựng trong thư mục tạm và so toàn bộ byte với sản phẩm đã có.
Nếu khác, dừng để quản lý phiên bản mới. Chạy lại cùng lệnh để kiểm tra tái lập trong cùng môi trường.
Không đưa bảng, báo cáo và dữ liệu quan sát lên Git.

## Kiểm thử cũ giới hạn train

```powershell
.\.venv-analysis\Scripts\python.exe -B analysis/phase1/test_phase1.py -v Phase1.test_partition_boundary Phase1.test_checksum_and_schema_fail_closed Phase1.test_train_matches_original_if_present Phase1.test_zip_allowlist_and_holdout_rejection
.\.venv-analysis\Scripts\python.exe -B analysis/test_main12.py -v Main12.test_selection Main12.test_packages
```

Không chạy test_calendar_and_partition_grid, test_release_hashes, test_source, test_scope,
test_unchanged_and_split, test_calendar hoặc test_rebuild vì đọc tệp ngoài train của các phân vùng khác.

## Bàn giao nội bộ

Sau khi chạy pipeline, dùng ` .\.venv-analysis\Scripts\python.exe -B -m analysis.phase2a.handoff `
để dựng hai ZIP trong deliverables. Lệnh kiểm tra SHA-256 của analytical.csv đã duyệt, cấu trúc train,
liên kết, giải nén và checksum. Không ghi đè ZIP khác nội dung. Chạy kiểm thử cả hai phần bằng
` .\.venv-analysis\Scripts\python.exe -B -m unittest analysis.phase2a.test_phase2a analysis.phase2a.handoff.test_packages -v `.
Manifest lưu hash byte của mã nguồn. Khi đối chiếu manifest giữa các máy cần giữ cùng phiên bản thư viện
và kiểu xuống dòng của tệp nguồn. Không đưa ZIP, dữ liệu hay báo cáo chi tiết lên Git.
