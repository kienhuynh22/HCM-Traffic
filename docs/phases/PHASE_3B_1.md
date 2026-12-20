# DS111 · HCM-Traffic · Phân công Phase 3B.1

> **Hạn bàn giao của Lộc và Hiển là 23:59 thứ Sáu 18/12/2026, giờ Việt Nam (UTC+7), trước 00:00 ngày 19/12/2026.**
>
> Đây là hạn bàn giao, không phải hạn merge. Làm song song ngay. Lộc kiểm thử bằng fixture trong khi Hiển chuẩn bị OOF. Cả hai dùng cùng giao thức CSV ở mục 3A.

| Phụ trách và nhánh | Đầu vào | Ưu tiên | Sản phẩm và cách nộp |
|---|---|---|---|
| Nguyễn Hữu Bảo Lộc · `feat/dashboard-report` · `dashboard/` | A 2A, A 2B, A 3B.1, mã dashboard và DOCX | Nâng cấp nhập CSV, sửa báo cáo, chuẩn bị trình bày | Link code và lệnh dựng. Gửi riêng DOCX, HTML offline và kết quả kiểm tra cho Kiên |
| Nguyễn Gia Hiển · `feat/ml-experiments` · `modeling/` | B 2A, baseline 2B và B 3B.1 | Sửa test, khai báo lưới, chạy CV train, xuất OOF | Link code, bảng điểm, kiểm thử và đề nghị khóa cho Kiên. Gửi riêng hai CSV và manifest cho Kiên và Lộc |
| Huỳnh Chí Kiên · `feat/data-analysis-pipeline` · `analysis/` | Nghiệm thu 2B, thống kê train 3A và sản phẩm hai nhánh | Gửi đúng gói, kiểm tra chéo và tái lập | Ghi kết quả nghiệm thu và ký duyệt bản khóa ứng viên trước 3B.2 |

## 1. Phạm vi và kết quả đã kiểm chứng

Chỉ dùng train `20261213_main12_v1_phase2a` đã cấp. Bộ chính có 24 ngày quan sát đến hết 13/12/2026, loại 14 và 15/12. Train có 14 ngày từ 19/11 đến 03/12/2026, thiếu 23/11, 12 hướng × 37 mốc/ngày. `analytical.csv` có 6.216 dòng × 90 cột, SHA-256 `8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd`. Giữ đóng validation 04–09/12 và test 10–13/12. Không mở, băm, thống kê hay chạy thử trên holdout. Không chia sẻ công khai dữ liệu, OOF, HTML nhúng quan sát hoặc ZIP.

**Mốc 2B.** Dashboard offline có 8 tab, 7 biểu đồ, đạt 217/217 kiểm tra KPI. DOCX còn sai thứ hạng và mô tả tuning. [PR #8](https://github.com/kienhuynh22/HCM-Traffic/pull/8) đang mở tại thời điểm nghiệm thu, SHA `03cdacbbfe78728194a5582a1317ac8bd7db4480`. Đã tái lập 30/30 chỉ số gộp ở độ chính xác công bố, chưa phát hiện leakage trong phạm vi kiểm tra. Lệnh test gốc trên máy Kiên có 4 pass và 4 skip do đường dẫn cố định. Ánh xạ đúng train đạt 8/8. Kết quả này chỉ áp dụng cho phiên bản đã kiểm.

**Bổ sung ngày 18/12.** Đã xác minh [mã dashboard trên fork của Lộc](https://github.com/Banhloc/HCM-Traffic/tree/45073030376d741aeb711cb366c8f8d38a45c638/dashboard), gồm script, template, dependency khóa phiên bản và README. Script nhận riêng chỉ khác bản Git ở xuống dòng. Dựng sạch từ A 2A và A 2B thành công. Kiểm tra 7 cờ đầu vào trong Python khác với 217 phép KPI chạy trong trình duyệt. Bản dựng mở được offline và tab KPI đạt 217/217. Phần ML hiện đọc trước khi lọc test, chưa loại validation và nhóm theo `mo_hinh,tap`. Chưa hỗ trợ tách scenario. **Chưa duyệt tích hợp ML.**

## 2. Gói bổ sung nhận riêng từ Kiên

Dùng lại gói [Phase 2A](PHASE_2A.md) và [Phase 2B](PHASE_2B.md) đã cấp theo vai trò. Kiên gửi trực tiếp đúng một ZIP bổ sung cho từng người. Không tải dữ liệu lên GitHub.

| Người nhận | Tên ZIP | SHA-256 toàn ZIP |
|---|---|---|
| Lộc | `phase3b_1_A_stats_train_20261213_v1.zip` | `3eb532b5d28374306f11153d6a084fd35ea64ce945ad50f2e339deeaad2a3cae` |
| Hiển | `phase3b_1_B_protocol_train_20261213_v1.zip` | `c00f1e01a77826e639964092eccbaa75c5aff62fb7406d4ae96b466e8952e0d3` |

Chạy PowerShell tại thư mục chứa ZIP của mình, thay tên trong dấu nháy bằng tên ở bảng.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'TEN_GOI.zip'
```

Chỉ giải nén vào thư mục riêng khi hash khớp. Kiểm tra `SHA256SUMS` theo `README_A.md` hoặc `README_B.md`. Nếu sai, dừng dùng gói và báo Kiên. Hai gói có cùng `contract/ML_CSV_v1.md`, `contract/chi_so.csv` và `contract/du_doan.csv`. Thống nhất header ngay từ đầu.

## 3. Giao thức ML đã chốt cho 3B.1

### Mẫu và thời điểm quyết định

Mô phỏng dự báo CI cùng hướng lúc t+15 phút. Quyết định tại t từ 16:00 đến 18:45 cách 5 phút, giờ Việt Nam. Chính dùng thông tin đến t−5, độ nhạy đến t−10. Không tuyên bố vận hành thời gian thực.

- Mọi biến động, kể cả mưa và các hướng khác, phải có timestamp ≤ cutoff và có thể biết tại t theo giả định. Ghép lag đúng timestamp trong phiên. Không nối tắt qua ô trống hay qua ngày. Phân biệt lag chính xác với giá trị hợp lệ cũ hơn kèm tuổi. Không cộng lặp cửa sổ mưa. Loại QC, coverage, `ci_raw` và mọi thông tin từ nhãn khỏi X.
- Tách mô phỏng độ trễ cố định khỏi phép thử khả dụng thực tế. Kiểm toán train đo được 517/518 mốc có bản interim trong 5 phút. Mốc 16:00 ngày 26/11 có interim lúc 16:06:03. Fixture tại 16:05 phải giữ 12 hướng, coi dữ liệu chưa tới là chưa quan sát, không suy diễn trạng thái final hoặc điền ngược. Khi chưa có P trong phiên, B1 raw để trống, B1 fallback và B3 dùng H. Mô hình khác theo quy tắc thiếu đã khai báo. Không loại 12 dự báo khỏi so sánh chung.
- H là lịch sử từ **ngày trước** thuộc phần fit của fold, kể cả fallback toàn cục. Không dùng chính nhãn dòng đang tạo biến. Ngày đầu giữ thiếu kèm cờ. Đóng băng bảng H khi chấm, chỉ cập nhật lag nội phiên theo cutoff. Fit toàn bộ preprocessing, imputation đầu vào và α của B3 trên train từng fold. Không điền nhãn.
- Có 5.712 khóa dự báo theo lịch, 5.501 nhãn CI hợp lệ đúng t+15, cùng hướng và ngày. Giữ mọi khóa đủ nhãn, kể cả thiếu lag. Không random split. Dùng expanding-window theo thứ tự ngày quan sát trong train.

| Fold | Ngày fit | Ngày chấm | Lịch chấm 2026 | Khóa OOF có nhãn |
|---|---|---|---|---:|
| 1 | 1–6 | 7–9 | 26–28/11 | 1.179 |
| 2 | 1–9 | 10–12 | 29/11–01/12 | 1.175 |
| 3 | 1–12 | 13–14 | 02–03/12 | 794 |

### Chọn cấu hình trên train

1. Đối chiếu đủ 3.148 khóa dự báo ngoài fold (OOF) duy nhất mỗi kịch bản. Kiểm tra trùng, thiếu và khác khóa giữa mô hình. Báo B1 raw riêng cùng coverage. B1 fallback, B2, B3, Ridge và mọi ứng viên cạnh tranh phải dự báo 100% cùng khóa. Báo số dòng dùng fallback từng mô hình.
2. Giữ B3 làm baseline chính **có quyền được chọn**. Với P là CI hợp lệ gần nhất đến cutoff, dùng H + α(P−H) khi có P. Ước lượng α trong [0,1] như 2B. Giữ Ridge α=1 làm tham chiếu. Trước khi chạy, Hiển lưu lưới nhỏ hữu hạn cho Ridge, Random Forest và HistGradientBoosting, thứ tự ưu tiên độ đơn giản, số cấu hình và số lượt fit kể cả kiểm tra độ nhạy. Seed 42 cho thành phần ngẫu nhiên. Đặt `early_stopping=False` cho HGB.
3. Trong từng họ, chọn trên t−5 theo MAE gộp mọi dòng OOF thấp nhất, hòa xét RMSE gộp rồi thứ tự đơn giản hơn đã ghi trước. So số chưa làm tròn. Giữ cấu hình đã chọn khi chạy t−10, không chọn theo độ nhạy.
4. Báo MAE, RMSE, MAE cân bằng ngày (trung bình đều MAE từng ngày), từng fold và gộp, coverage, fallback, lỗi train và chênh lệch OOF trừ train. Ghi rõ CV phục vụ lựa chọn trên train. Chênh lệch một fold chưa đủ kết luận overfit.
5. Trước validation, khóa ứng viên, commit, môi trường, feature, tham số, seed, preprocessing, fallback, metric, tie-break và quy tắc refit. Đề xuất fit lại từng cấu hình đã khóa trên 14 ngày train để xếp hạng một lần ở 3B.2 sau khi Kiên duyệt. Không tuning thêm trên validation. Ghi trước quy tắc refit cuối và chỉ mở test khi phương pháp đã khóa. Phân tích 24 ngày dành cho Phase 5.

## 3A. Giao thức ML CSV v1 · Hiển xuất, Lộc nhập, Kiên đối chiếu

Đặc tả nâng cấp, **chưa nghiệm thu tích hợp**. Hai mẫu trong `contract/` chỉ có header. Không đặt mẫu vào `dau_vao/ml/`. Hiển xuất UTF-8, phân cách bằng dấu phẩy, dấu thập phân là dấu chấm. Giữ độ chính xác gốc, chỉ làm tròn khi hiển thị. Ánh xạ `y_true` → `y_that` và `y_pred` → `y_du_doan`.

**`chi_so.csv`**

```csv
mo_hinh,tap,scenario,fold,chi_so,gia_tri,n
```

**`du_doan.csv`**

```csv
mo_hinh,tap,scenario,fold,segment_direction_id,local_date,time_slot,target_time,y_that,y_du_doan,is_fallback
```

### Miền giá trị và khóa

- `tap` chỉ nhận `train_oof`. `scenario` chỉ nhận `t_minus_5` hoặc `t_minus_10`. Giữ mã `mo_hinh` ổn định và tách Ridge tham chiếu với Ridge được chọn, kể cả khi cùng α. Ghi bảng mã trong manifest.
- Fold dự báo 1, 2, 3 tương ứng 26–28/11, 29/11–01/12 và 02–03/12/2026, lần lượt 1.179, 1.175, 794 khóa. `local_date` theo YYYY-MM-DD. Dùng ID hướng dạng chuỗi đúng train. `time_slot` là t từ 16:00 đến 18:45 bước 5 phút, `target_time` bằng t+15 cùng ngày. Cả hai theo HH:MM giờ Việt Nam. `is_fallback` bằng 1 khi dùng dự phòng, còn lại bằng 0.
- Khóa duy nhất của dự báo là (`mo_hinh,tap,scenario,fold,segment_direction_id,local_date,time_slot`). So tập khóa và `y_that` với cùng bộ OOF đã khóa. Mỗi ứng viên có đúng 3.148 dòng mỗi kịch bản, số hữu hạn, không thiếu. Không suy ngược OOF từ MAE. B1 raw thiếu độ phủ chỉ ghi trong `chi_so.csv`.
- Khóa duy nhất của chỉ số là (`mo_hinh,tap,scenario,fold,chi_so`). Fold nhận 1, 2, 3 hoặc `all`. `chi_so` nhận `MAE`, `RMSE`, `coverage`. `n` là số dự báo có nhãn được chấm. Coverage = n / số khóa có nhãn kỳ vọng tương ứng, thang 0–1. Tính `all` trực tiếp trên các dòng OOF, không lấy trung bình điểm fold. Bảng ngày và lỗi train để riêng.

### Bàn giao và kiểm thử bắt buộc

- [ ] Hiển gửi riêng cho Kiên và Lộc hai CSV cùng manifest ghi nguồn `train_oof`, schema v1, commit, số dòng và SHA-256 từng file. Kiểm trước khi gửi.
- [ ] Lộc xác nhận nguồn xuất riêng từ pipeline train và manifest **trước khi mở CSV**. Chỉ đặt bộ đã xác nhận trong `dau_vao/ml/` của thư mục build riêng. Không dùng thư mục chung, tệp trộn tập, nguồn không rõ hay ảnh EDA chưa xác minh train. Không dựa vào lọc sau khi đọc.
- [ ] Khi nạp, từ chối cả bộ nếu sai header hoặc thứ tự, sai tập, ngày, fold, giờ đích, hướng, scenario, khóa, nhãn, số dòng hoặc giá trị. Không âm thầm bỏ dòng. Khi không có OOF vẫn dựng EDA và ghi “Đang chờ OOF”.
- [ ] Lộc sửa cả Python và template. Tách scenario ở bộ lọc, nhãn, khóa nhóm, bảng điểm và biểu đồ. Không cộng `all` với từng fold. Với mô hình có OOF, tính lại MAE = trung bình |e| và RMSE = căn của trung bình e² theo fold và gộp, e = dự báo trừ thực tế. So số chưa làm tròn với `chi_so.csv`, sai số tuyệt đối tối đa `1e-6`.
- [ ] Dùng fixture giả có cùng mô hình và thời điểm nhưng hai scenario có sai số khác nhau. Thử từ chối validation/test giả, sai ngày, sai fold, sai scenario và trùng khóa. Thử cả trường hợp chưa có ML. Không dùng holdout thật hoặc đưa fixture vào sản phẩm.
- [ ] Kiên đối chiếu manifest, tập khóa, nhãn, độ phủ, số fallback, điểm và kết quả hiển thị riêng từng scenario sau khi nhận đủ.

## 4. Công việc và tiêu chí nghiệm thu

### Nguyễn Hữu Bảo Lộc · `feat/dashboard-report` · `dashboard/`

- [ ] **A-01 · Dựng sạch.** Hoàn thiện script và template theo mục 3A. Giữ dependency có phiên bản và hướng dẫn dựng offline từ môi trường sạch. Dùng `--goi` cho A 2A, `--goi-2b` cho A 2B, không thay bằng gói mới. Gửi link commit hoặc PR của bản nâng cấp và lệnh dựng. Chỉ push code, tài liệu an toàn và template không nhúng dữ liệu.
- [ ] **A-02 · Dashboard v2.** Làm ngay fixture độc lập và giao diện MAE/RMSE CV. Chạy lại 217 KPI và kiểm tra offline sau cập nhật. Chỉ vẽ thực tế so với dự báo và sai số theo hướng khi có OOF riêng phù hợp. Nếu chưa có, giữ trạng thái chờ và nộp phần đã hoàn thành.
- [ ] **A-03 · DOCX và trình bày 5–10 phút.** Bỏ nội dung mẫu. Sửa mục 3.2, ghi đúng CV train và mô phỏng latency. Không tuning trên validation. Xếp MAE gộp tăng dần trong nhóm đủ phủ như bảng dưới. Để kết luận toàn kỳ cho Phase 5.

| Kịch bản 2B | Hạng 1 | Hạng 2 | Hạng 3 | Hạng 4 |
|---|---|---|---|---|
| t−5 | B3 0,0616 | Ridge 0,0649 | B2 0,0666 | B1 fallback 0,0713 |
| t−10 | B3 0,0645 | B2 0,0666 | Ridge 0,0697 | B1 fallback 0,0765 |

- [ ] **A-04 · Thống kê 3A.** Trên train, ước lượng cuối tuần so với ngày thường cho thấy CI giảm 8,97% và tốc độ tăng 6,22%. Cả hai khoảng bootstrap 95% của hiệu đều chứa 0. Chỉ có 4 ngày cuối tuần. Nêu độ nhạy khi bỏ từng ngày, tín hiệu mưa thiếu ổn định và giới hạn 12 hướng. Lag 20/25 phút đo khoảng từ mốc đầu vào chính xác đến đích, horizon dự báo vẫn là 15 phút. Không diễn giải nhân quả. Giữ nguồn, đơn vị và cỡ mẫu trong báo cáo.

### Nguyễn Gia Hiển · `feat/ml-experiments` · `modeling/`

- [ ] **B-01 · Tái lập.** Sửa đường dẫn hardcode tại `modeling/tests/test_phase2b.py` dòng 30 và 139–143 theo SHA đã kiểm. Cho cấu hình đường dẫn train. Ghi lệnh trên máy sạch, pin dependencies, bảo đảm 8/8 test cũ chạy không skip khi có đúng train. Cung cấp SHA-256 ZIP B Phase 2A gốc, phân biệt với SHA CSV và ZIP 3B.1.
- [ ] **B-02 · Kiểm thử và thực nghiệm.** Thêm test cho hai cutoff, fixture latency 26/11, thay dữ liệu tương lai, tính độc lập của fit và khóa OOF. Thực hiện mục 3. Gửi code, cấu hình khai báo trước chạy, lệnh tái lập, kết quả từng fold/ngày và gộp, kiểm thử, ứng viên đề nghị khóa cùng commit SHA.
- [ ] **B-03 · Xuất CSV.** Triển khai xuất và kiểm hai CSV cùng manifest theo mục 3A ngay khi thống nhất header. Không chờ dashboard. Không push dự báo từng dòng hoặc dữ liệu train. Nếu thiếu thời gian, ưu tiên sửa test, tái lập baseline và chạy đủ giao thức cho ứng viên hoàn chỉnh. Báo rõ phần thiếu, không tự mở validation.

### Huỳnh Chí Kiên · `feat/data-analysis-pipeline`

- [ ] Điều phối và gửi riêng hai gói. Kiểm tra chéo sau bàn giao, tái lập điểm, đối chiếu leakage và ký duyệt bản khóa. Việc chuẩn bị pipeline validation bằng dữ liệu giả dành cho lượt riêng.

## 5. Bàn giao cho Kiên

Mọi PR chọn **kienhuynh22/HCM-Traffic → master** làm base. Không sửa collector, workflow, Worker hoặc lịch thu. Chỉ gửi tài sản riêng qua kênh nội bộ. Không cần file phân công khác trên GitHub.

```text
Nhánh và link commit/PR —
Lệnh chạy và môi trường —
Kiểm thử, số pass/skip và kết quả chính —
File gửi riêng kèm SHA-256 —
Giới hạn và việc chưa hoàn thành —
```

## 6. Điều kiện chuyển 3B.2

- [ ] Hiển tái lập baseline, test không skip, kiểm soát cutoff, fallback và fit trong từng fold.
- [ ] Đủ bằng chứng CV train, lưới đã khai báo, độ phủ và 3.148 khóa chung mỗi kịch bản.
- [ ] Kiên kiểm tra hai CSV, manifest và kết quả hiển thị hai scenario với Lộc. Ghi riêng phần dashboard còn chờ.
- [ ] Kiên duyệt danh sách ứng viên và toàn bộ quy tắc khóa tại mục 3 trước khi cho phép xếp hạng trên validation.

**Trạng thái hiện tại · Chưa mở validation. Test tiếp tục giữ kín.**
