# DS111 · Validation runner 3B.1

**SYNTHETIC_ONLY**. CLI dùng fixture năm 2031. Test hợp đồng tạo CSV giả trong bộ nhớ theo lịch mục tiêu. Không có reader dữ liệu thật, không có winner thật. Các kết quả nằm trong .local/qa/phase3b1_validation_runner_synthetic/. CLI không nhận tham số dữ liệu hoặc cờ mở khóa.

## A. Sau clone, chỉ cần Python 3.11 và thư viện chuẩn

PowerShell tại gốc repo. Có thể dùng .venv-analysis với Python 3.11.9 thay cho py -3.11.

```powershell
py -3.11 -I -S -B analysis/validation_runner/run_tests.py --unit
py -3.11 -I -S -B analysis/validation_prep/run_tests.py
```

Bộ unit độc lập chạy test_runner, test_review và test_analytical. Không cần hồ sơ riêng. Kiểm tra exit code 0 sau từng lệnh. Nếu đổi working directory hãy dùng đường dẫn tuyệt đối tới script.

## B. Tích hợp synthetic với modeling đã ghim

Chuẩn bị một lần trên Windows x64 với Python 3.13.5 đã cài. Nếu chưa có object Git, lấy chính xác commit từ fork Hiển. Không checkout nhánh hoặc dùng HEAD của fork. Nếu fork không còn cung cấp commit, cần bản lưu Git chứa đúng object. Tests không tải mã hay dependency.

```powershell
py -3.13 -m venv .local/runner-env
$ml = '.\.local\runner-env\Scripts\python.exe'
& $ml -V
& $ml -m pip install numpy==2.1.3 pandas==2.2.3 scikit-learn==1.6.1 scipy==1.18.1 joblib==1.6.0 threadpoolctl==3.8.0
$sha = '88231b19c39300c3450854a1ed3be99dd7e1e11e'
git cat-file -e "$sha^{commit}"
if ($LASTEXITCODE -ne 0) {
    git fetch --no-tags https://github.com/HienGuit/HCM-Traffic.git $sha
    if ($LASTEXITCODE -ne 0) { throw 'Cannot retrieve pinned source' }
}
@'
import sys, subprocess
sys.path.insert(0, "analysis")
from validation_runner.policy import COMMIT, CODE, safe, digest, fixture, verify
verify(fixture())
safe(CODE, CODE).mkdir(parents=True, exist_ok=True)
for name, sha in fixture()["hashes"].items():
    data = subprocess.check_output(["git", "cat-file", "blob", COMMIT+":modeling/src/"+name+".py"])
    if digest(data) != sha:
        raise ValueError(name)
    path = safe(CODE/(name+".py"), CODE)
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(data)
    if digest(path.read_bytes()) != sha:
        raise ValueError(path)
'@ | & $ml -I -B -S -
if ($LASTEXITCODE -ne 0) { throw 'Check pinned files' }
& $ml -I -B analysis/validation_runner/run_tests.py
if ($LASTEXITCODE -ne 0) { throw 'Runner tests failed' }
& $ml -I -B analysis/validation_runner/cli.py
```

Test đầy đủ gồm cả unit, tích hợp estimator và ba tiến trình độc lập của test_replay. Runtime khác có thể cho lỗi số thực khác. Giới hạn thread và CPU joblib ở 1 để ổn định thứ tự cộng RF. Không trộn binary analysis và modeling. Năm file nguồn nằm dưới .local/synthetic_ml/ theo SHA. Chỉ thực thi byte đã kiểm hash trong package tạm ở bộ nhớ, không nạp CLI chọn lưới. Cần nguồn tin cậy và thư mục do người chạy kiểm soát.

## C. Ranh giới hồ sơ

Fixture cấu hình công khai có pin riêng bao gồm phiên bản, source, seed, tham số, thứ tự biến và quy tắc tính điểm. Pin cấu trúc không chứng nhận nguồn cuối, giấy duyệt hoặc quyền đọc dữ liệu. Hồ sơ ứng viên thật, bằng chứng nghiệm thu và quyền từng đợt thuộc quy trình nội bộ riêng. Không dùng chúng để chạy test này.

## Luồng và hợp đồng

1. policy kiểm JSON chuẩn UTF-8, sort_keys, không khoảng trắng, bỏ fingerprint. Pin độc lập bao phủ mọi trường kể cả feature theo thứ tự và SHA lịch sử. Chỉ chấp nhận cấu hình giả v2 cho mô phỏng, không hỗ trợ giấy duyệt thật. real_request luôn từ chối trước khi gọi loader. Authority là giao diện tương lai cho chứng từ freeze và chứng từ riêng theo split và run ID. Phải xác thực bên ngoài JSON, ràng buộc nguồn cuối đã nghiệm thu, blocker, phiên bản và quyền từng tập. Test luôn đóng kể cả khi hoàn tất validation.
2. data_adapter tái dùng fixtures.generate, Key, Label, ICT, lịch 14 + 6 ngày có một ngày trống. Seed cơ sở 42, mask evaluation dùng luồng 43. Mỗi Observation có khóa hướng và thời gian, CI, mưa và thời điểm công bố giả. Kiểm lưới đầy đủ theo thứ tự ngày, hướng, mốc. 37 mốc tạo 34 quyết định mỗi hướng. Hạ tầng và weather_code giả. labels lấy CI tại đích đúng t+15, chỉ chấm nhãn hợp lệ. Không dùng số nhãn thật cố định.
3. model_adapter kiểm SHA các src/*.py và 32 cột. build_base_features nhận lưới quan sát nội phiên và bảng quyết định có target_ci toàn NaN. add_causal_history_features chỉ nhận lịch sử train, dùng ngày trước khi fit, tra lại cùng bảng train khi dự báo. Không bổ sung H từ ngày chấm. Estimator chỉ thấy X. Hàm tạo lag được tin cậy để lọc bảng theo cutoff, chưa có cô lập vật lý từng timestamp. Chế độ publication chỉ dành cho thử nghiệm. Mô phỏng chính dùng s ≤ t−5 hoặc t−10, không xác nhận giờ công bố thật.
4. Hai lần refit độc lập, cùng tham số. fit_hybrid_alpha trên hàng đủ P,H,Y. build_estimator(GridSpec,seed=42) tạo pipeline cố định cho Ridge, RF, HGB và Ridge_ref. Fit spy ghi khóa ngay tại biên gọi. B1 raw thiếu P thì thiếu dự báo. B1_fallback và B3 dùng H khi thiếu P. ML xử lý missing bình thường, cờ 0. Không gọi nhánh xuất CSV cũ.
5. evaluation kiểm toàn bộ lưới dự báo trước khi lấy tập có nhãn. Không có y_true từ model. checked kiểm nhãn khai báo khi đối chiếu bảng. score từ validation_prep tính MAE, RMSE pooled, coverage và ngày. Thêm MAE theo giờ quyết định, hướng, số thiếu và tỷ lệ fallback trên dự báo có chấm. RAW phải có ít nhất một dự báo để tính điểm. Thiếu phủ ở bất kỳ ứng viên nào thì dừng. Chỉ xếp t_minus_5 bằng bộ MAE, RMSE, thứ tự B3 → Ridge → RF → HGB, không ngưỡng hòa. Kết quả chỉ là simulated_order.
6. run_registry dùng SQLite có giao dịch và khóa duy nhất theo nghiên cứu và phân vùng trong cùng registry, không theo Run ID. CREATED → AUTHORIZED (giả) → RUNNING → LABELS_OPEN → SCORED → COMPLETED. FAILED lưu bước cuối, không tự retry. LABELS_OPEN đánh dấu lúc tách bảng Y để chấm, không phải lúc đầu tiên nhận quan sát giao thông. Khóa logic cố định theo nghiên cứu và phân vùng giả trong cùng DB, độc lập Run ID và fingerprint. JSON mồ côi chặn lượt mới. Nếu mất JSON sau COMPLETED, dùng bản trong DB để kiểm tra, không phát lại lượt. Nếu crash, kiểm tra sự kiện cuối và xin quyết định Kiên. COMPLETED lưu cả báo cáo trong SQLite trước khi xuất JSON bằng liên kết nguyên tử từ tệp tạm rồi bỏ tên tạm trên hệ thống hỗ trợ hard link. Mỗi CLI tạo thư mục synthetic độc lập để có thể lặp lại. Không dùng cơ chế thư mục mới này cho validation thật.

## Kiểm thử và giới hạn

run_tests gọi đúng ba module. test_replay chạy hai tiến trình CLI và một biến thể mask, so nội dung và SHA không gồm timestamp/ID. Hook thử nghiệm chặn mở CSV, parquet hoặc thư mục data qua Python. Đây là kiểm soát ứng dụng, không phải sandbox. Không chống người dùng có quyền xóa DB hay sửa mã. Fitted là dataclass bất biến nông, không bảo vệ trước sửa object nội bộ tùy ý.

## Đường tích hợp 3B.2 đang khóa

analytical.decode chỉ nhận byte CSV 90 cột đã có 7 mask, từ điển analysis/phase1/dictionary.tsv và manifest độc lập (version, sha256 theo split, registry_version, routes với loại đường, làn, nút, đèn, chiều dài). Kiểm lịch, UTC ID, kiểu, hash và lưới trước khi tính đặc trưng. Chưa có loader hay bộ chuyển đổi từ 83 cột. Không suy giờ công bố từ giờ quan sát.

## Preflight riêng

Chạy preflight.py check bằng runtime modeling với -I -B để đối chiếu hồ sơ đã duyệt cục bộ và source. Lệnh check không cấp quyền và không đọc metadata tập dữ liệu. Chế độ execute yêu cầu bộ pin do Kiên quản lý riêng, receipt validation đúng SHA, fingerprint freeze, HEAD runner, Run ID, hash train và ba hash đầu vào đúng split. Không nhận đường dẫn hay override từ CLI. Không tạo pin từ grant chưa xác thực. Cần bảo vệ thư mục operator và DB bằng quyền hệ điều hành ngoài tiến trình chạy. Đây là neo tin cậy vận hành cục bộ, không xác thực chữ ký hoặc chống quản trị viên sửa tệp.

inputs.py dùng duy nhất đường dẫn cố định. Sau cấp phép và đặt chỗ, kiểm digest byte nguồn trước parse. Tái dùng normalize, grid, temporal và quality.evaluate từ phase2a, giữ 83 cột rồi thêm 7 mask. Không gọi CLI train-only. Tính digest bảng dẫn xuất trong bộ nhớ và lưu trong nhật ký trước chấm. Cần analysis/phase2a và analysis/phase1/dictionary.tsv cả khi chạy test hợp đồng.

SharedRegistry yêu cầu SQLite đã được Kiên cấp riêng với user_version 311, vị trí duy nhất dưới QA. Kiểm integrity và mở mode=rw, transaction BEGIN IMMEDIATE theo study/partition. Không xóa hay tạo lại registry khi lỗi. Từ RUNNING có thể đã tiếp xúc nhãn. Giữ trạng thái, dừng và xin Kiên xử lý. Không có quyền test hoặc retry tự động.
