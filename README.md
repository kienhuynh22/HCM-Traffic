# HCM-Traffic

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

## Phase 1B · Phạm vi chính thức từ 14/12/2026

**Chỉ sử dụng 20261213_main12_v1** cho toàn bộ phân tích, ML/DL, dashboard và báo cáo. Mặc định đọc `data/processed/20261213_main12_v1/train/` theo [study_scope.json](analysis/study_scope.json). 12 hướng, 8 đường, 37 mốc, 24 ngày có phiên, 10.656 dòng. Không có tập bổ sung. Snapshot 20261213_v1 chỉ để truy xuất và tái lập. Không dùng registry main12 đời cũ hoặc các gói cũ.

- Kiên quản lý pipeline, EDA, thống kê và kiểm soát leakage. A phụ trách dashboard, báo cáo và slide. B chọn câu hỏi, nhãn, đặc trưng chuyên biệt và đánh giá ML trên phạm vi đã khóa. Chưa ấn định target hay forecast origin.
- Hai ZIP train được bàn giao riêng theo [phân công và lịch DS111](docs/PHAN_CONG_CONG_VIEC_DS111.md). Train 19/11–03/12. Giữ riêng validation 04–09/12 và restricted/test 10–13/12. Không random split, không dùng thống kê holdout để chọn phương pháp. Thư mục restricted là cách ly logic.
- [Kiến trúc và phương pháp chọn tuyến](docs/PIPELINE_DS111.md) ghi nhận quyết định hậu nghiệm, rủi ro selection bias và giới hạn suy rộng. Đã hoàn thành [Phase 2A](analysis/phase2a/README.md). Đầu vào chung cho Phase 2B là `data/processed/20261213_main12_v1_phase2a/train/analytical.csv`. Hai ZIP Phase 2A giao riêng theo vai trò, chỉ dùng train.
- Kiên đã hoàn thành và rà soát [EDA Phase 2B trên train](analysis/phase2b/README.md). Hai gói bổ sung chỉ lưu local, chưa xác nhận cộng sự đã nhận hoặc nghiệm thu. Validation và test vẫn được bảo vệ. Phân tích mô tả toàn kỳ dành cho Phase 5 sau khi khóa kết quả đánh giá.

### Tái lập trên Windows với Python 3.11

Yêu cầu snapshot nguồn đã xác minh ở data/processed/20261213_v1 và paths.json của registry main13 theo cấu hình. Nếu thiếu nguồn, xem [quy trình Phase 1](analysis/phase1/README.md). Không chạy collector để tái lập phạm vi.

```powershell
python -m venv .venv-analysis
.\.venv-analysis\Scripts\python.exe -m pip install -r requirements-analysis.txt
.\.venv-analysis\Scripts\python.exe -B analysis/scope.py
.\.venv-analysis\Scripts\python.exe -B analysis/main12.py
.\.venv-analysis\Scripts\python.exe -B analysis/test_main12.py -v
.\.venv-analysis\Scripts\python.exe -B analysis/plot_scope.py
```

Các bước dựng dữ liệu kiểm tra checksum nguồn và dừng nếu bản phát hành khác bản đã có. Không ghi đè snapshot. Giữ analysis/locked_at.txt làm thời điểm khóa. Mỗi phân vùng có calendar_grid.csv tách biệt với phép đo. Các cột collector13_raw_* luôn thuộc collector nguồn.

Xem [từ điển 83 cột](analysis/phase1/dictionary.tsv). Các phần tiếp theo dành cho vận hành collector. Lộc và Hiển chỉ cần gói train riêng và không cần cấu hình thu thập.

## Project Overview

HCM-Traffic is a Python baseline for collecting and processing urban traffic congestion data for exploratory analysis and dashboards. It produces reproducible observations for configured, directed road segments.

## Data Sources

- **TomTom Orbis v2 Vector Flow Tiles:** live traffic geometry, OpenLR references, relative speed and current speed.
- **OpenStreetMap:** a local road network and static attributes, including road type, lanes, junctions and traffic signals.
- **Open-Meteo:** precipitation and weather codes.

## Methodology

The study configuration selects directed road segments and collection times. The collector saves traffic and weather responses with timestamps and request metadata. Offline processing decodes OpenLR references, associates traffic geometry with directed road edges, and partitions each segment into unique, non-overlapping intervals.

Congestion intensity is the length-weighted mean of `1 - relative_speed`. Current speed uses a harmonic mean over its own valid interval support. Each measure must meet the configured coverage threshold. Weather and static road features are joined to the resulting observations before tabular export.

The versioned source contract is checked from `config/source_contracts.yaml` and code. Collection and CI do not require an external source-evidence JSON or documentation HTML file.

## Setup

1. Open PowerShell in the repository root and set up the Python environment:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
   ```

   The script finds 64-bit Python 3.11 through `py`, PATH or the Windows registry, creates `.venv`, and installs requirements and the package. Python Launcher is optional. If Python 3.11 is missing, install it and rerun. A working existing `.venv` is left unchanged.

2. Create local configuration files (first setup only):

   ```powershell
   New-Item -ItemType Directory -Force config/local
   Copy-Item config/study.example.yaml config/local/study.yaml
   Copy-Item config/budget.example.yaml config/local/budget.yaml
   Copy-Item config/runtime.example.json config/local/runtime.json
   ```

3. Add the local inputs:

   - PBF: `data/external/<filename>.osm.pbf`.
   - Portable candidate bundle (`candidate_runtime_v2`): `paths.json` and `manifest.json` under `data/reference/candidates/<candidate_version>/`.
   - Add the matching `compatibility.json` if the rebuilt graph requires rebinding. Reports, shortlist and static JSON are optional; transform computes static features from the graph. Legacy bundles retain their original required files.

4. Edit `study.yaml`, `budget.yaml` and `runtime.json` in `config/local/`:

   - Set input/output paths, candidate version, schedule and budget.
   - Set `osm_pbf` relative to `data_root`, for example `external/<filename>.osm.pbf`.
   - Set other relative paths from the declaring config file's directory.
   - Set runtime `python` to the environment from step 1, `config` to `study.yaml`, and `plan` to the configured capture plan.
   - Set `capture_plan_file` and runtime `plan` to the generated `../../data/reference/plans/<plan_id>.json` in step 6.

5. Build the graph from the configured PBF offline; valid cached artifacts are reused:

   ```powershell
   $python = ".\.venv\Scripts\python.exe"
   $result = & $python -B main.py --config config/local/study.yaml reference setup
   if ($LASTEXITCODE -ne 0) { throw "Reference setup failed" }
   $reference = $result | ConvertFrom-Json
   $graph = $reference.graph
   $reference
   ```

   Check `reference_status` and `candidate_compatibility` separately. If the latter is `requires_rebind`, run:

   ```powershell
   $version = "<candidate_version>"
   $result = & $python -B main.py --config config/local/study.yaml reference rebind-paths --graph $graph --candidates "data/reference/candidates/$version" --compatibility "data/reference/candidates/$version/compatibility.json"
   if ($LASTEXITCODE -ne 0) { $result; throw "Candidate rebinding failed; keep the original bundle" }
   $migration = $result | ConvertFrom-Json
   $version = $migration.candidate_version
   ```

   Set `graph_cache` in `study.yaml` to `../../data/reference/graph/<graph_version>` using the returned graph version. Set `selected_paths_file` and `operational_selection_file` to the selected candidate version. Set the capture-plan paths after step 6. A graph/config mismatch is resolved by these path settings; a failed compatibility check must not be bypassed. No config or candidate approval is changed automatically.

6. Generate the local capture plan offline after finishing configuration:

   ```powershell
   $version = "<selected_candidate_version>"
   $result = & $python -B main.py --config config/local/study.yaml plan --graph $graph --paths "data/reference/candidates/$version/paths.json"
   if ($LASTEXITCODE -ne 0) { $result; throw "Plan generation failed" }
   $plan = $result | ConvertFrom-Json
   if (-not $plan.plan) { $result; throw "Plan output is missing its path" }
   $plan.plan
   ```

   Set `capture_plan_file` and runtime `plan` to the returned file, relative to `config/local/`. Keep the generated plan separate from the immutable candidate bundle. Regenerate the plan after changing capture scope, schedule, source contract or budget. Moving storage directories alone does not invalidate a new portable plan; resolved paths remain recorded separately as provenance. Historical plans retain their original hash rules.

7. Run offline checks; set the key in this PowerShell process to avoid `KEY_MISSING` in dry-run:

   ```powershell
   & .\.venv\Scripts\python.exe -B main.py --config config/local/study.yaml doctor
   $secret = Read-Host "TomTom API key" -AsSecureString
   $env:TOMTOM_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
   .\scripts\operate.ps1 -Action dry-run -Date YYYY-MM-DD
   ```

   On the source machine, export a minimal transferable bundle once using its matching validated graph:

   ```powershell
   & $python -B main.py --config config/local/study.yaml reference portable-export --graph "<source_graph_folder>" --candidates "data/reference/candidates/<source_candidate_version>" --output "data/reference/candidates/<portable_candidate_version>"
   ```

   Copy the output folder to the new machine. It contains `paths.json`, `manifest.json` and `compatibility.json`; historical bundles stay unchanged. Other artifacts listed in a v2 manifest may be omitted only when classified as optional reports or recomputable static data; any present artifact must match its hash. Unknown artifacts remain required.

   Graph version identifies the reference build inputs and algorithms, not the machine or directory. If paths and the rebuilt graph have the same version, no rebinding or compatibility file is needed. If versions differ, use the companion for step 5: it proves complete network equivalence and exact selected-edge correspondence without copying the old graph. It never replaces the PBF/new graph or permits changed roads. Changed network semantics cause rebinding to fail.

## Usage

Schedule: 16:00-19:00 every 5 minutes, inclusive (37 snapshots/day), Asia/Ho_Chi_Minh. Start before 16:00.

`collect`: collect the specified day's scheduled slots, automatically transform and update CSVs; enter the key when prompted and keep the window open until completion.

```powershell
.\scripts\operate.ps1 -Action collect -Date YYYY-MM-DD
```

`transform`: reprocess existing raw data for recovery without calling APIs.

```powershell
.\scripts\operate.ps1 -Action transform -Date YYYY-MM-DD
```

## Project Structure and Outputs

- `src/`: collection, reference data, matching, processing and storage modules.
- `main.py`: the command-line entrypoint.
- `config/`: shared policies and configuration examples; `config/local/` holds local settings.
- `scripts/`: development and operational helpers.
- `data/external/` and `data/reference/`: configured source inputs and versioned reference artifacts.
- `data/reference/graph/<graph_version>/`: graph generated during setup; excluded from Git with all of `data/`.
- `.venv/`: project Python environment.
- `.local/qa/`: optional QA bundle and results.
- `.local/project/`: reports, decisions and migration evidence.
- `.local/tmp/` and `.local/pip-cache/`: temporary files and installation cache.
- `.local/python/`: optional portable Python installation (used on the current local setup).
- `data/interim/`: transform runs, input inventories, staging, intervals and association diagnostics.
- `.local/cache/`: disposable decode cache.
- `.local/state/`: persistent attempt ledger and scheduler/job state; retain when restarting or upgrading.
- `.local/archive/`: earlier output generations and migration backups.
- `.local/pilots/`: pilot inputs and outputs.
- `.local/dev/`: development runs, build staging and packages.
- `data/raw/`: original responses and capture metadata.
- `data/interim/publication/observations.csv`: the accumulated 15-column transform table.
- `data/interim/publication/observations_full.csv`: the full table with matching observation keys.
- `data/interim/publication/audit/`: published-table diagnostics, linked by `data/interim/publication/manifest.json`.
- `data/interim/publication/manifest.json`: intermediate table hashes, partitions and provenance.
- `logs/`: operational progress and error logs.

Collect/transform outputs remain in `interim/`, including accumulated observations, audits and staging; they are not final datasets. `data/processed/` is reserved for a later final-data step and is not written by collect, transform or dry-run. Tables are updated only after transform invariants pass; unavailable measurements retain nulls and reason codes. On first use, a verified historical generation from the configured legacy `processing_root` (default `data/processed/`), or older tables directly under `data/interim/`, is copied into `data/interim/publication/`; originals remain unchanged. The tables accumulate study dates and replace reprocessed observations by their natural keys. All default generated folders stay inside this project and are excluded from Git. Python 3.11 must already be available for setup; a portable installation may live in `.local/python/`. Recreate `.venv/` after moving the project. Existing historical backups are not removed. External roots remain supported when explicitly configured.

## Attribution

Traffic, road-network and weather data come from TomTom, OpenStreetMap contributors and Open-Meteo. See [NOTICE](NOTICE) for source acknowledgements and inherited mapping attribution.
