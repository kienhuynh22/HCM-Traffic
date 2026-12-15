"""Local supplements. Only allowlisted derived files, never observation tables."""
import csv
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .verify import REPORT, verify_files
from .train import ROOT, PIN, check, sha

FIGURES = "daily directions profile heatmap rain completeness retention thresholds".split()
TABLES = ("overall slot route_slot sensitivity scenario_slots route scenario_routes paired daily by_type "
          "route_day route_type rain iqr frequency retention composition thresholds threshold_ranks "
          "weather_contrasts weather_days daily_peaks quantiles geometry").split()


def text(name):
    return (REPORT/name).read_text(encoding="utf8")


def coverage(name, key):
    data = csv.DictReader(io.StringIO((REPORT/f"tables/{name}.csv").read_text("utf-8-sig")))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["scope_id",key,"metric","unit","scheduled","valid",
                                            "valid_pct","days_valid","days_scheduled"],
                            extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return out.getvalue().encode("utf-8-sig")


def files_for(role, manifest):
    common = """
Gói nội bộ bổ sung cho ZIP Phase 2A, không có bảng quan sát. Chỉ dùng train 14 ngày.
Giải nén vào thư mục riêng. Chạy PowerShell tại thư mục chứa SHA256SUMS.txt trước khi dùng.
Nếu bất kỳ tệp nào sai, báo Kiên và dừng.

```powershell
Get-Content SHA256SUMS.txt | ForEach-Object {
    $digest, $file = $_ -split '  ', 2
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction Stop).Hash -ne $digest) { throw $file }
}
```
"""
    if role == "A":
        files = {f"tables/{k}.csv":(REPORT/f"tables/{k}.csv").read_bytes() for k in TABLES}
        for name in FIGURES:
            for ext in ("png", "pdf"):
                key = f"figures/{name}.{ext}"
                files[key] = (REPORT/key).read_bytes()
        files["dashboard.csv"] = (REPORT/"handoff/dashboard.csv").read_bytes()
        files["KPI_dictionary.md"] = (REPORT/"handoff/README.md").read_bytes()
        report = text("eda_report.md").replace("handoff/dashboard.csv","dashboard.csv")
        report = report.replace("[Manifest](manifest.json)", "[Checksum](SHA256SUMS.txt)")
        report = report.replace("[Cùng hướng và giờ](tables/rain_cells.csv)", "[So sánh](tables/weather_contrasts.csv)")
        report = report.replace("[Số mẫu từng ô](tables/weather_support.csv)", "Đã lược bảng chi tiết từng ô")
        files["eda_report.md"] = report.encode()
        files["README_A.md"] = ("# Nguyễn Hữu Bảo Lộc · Báo cáo và dashboard\n"+common+"""
Dùng dữ liệu từ gói 2A để phát triển, so với ba bộ lọc ở [từ điển KPI](KPI_dictionary.md)
và [bảng đối chiếu](dashboard.csv). Bỏ lọc, chọn một mã hướng, rồi thêm ngày như hàng example.
Đếm khóa trước khi lọc cờ. Dùng valid_ci cho CI không đơn vị và valid_speed cho km/h.
Chỉ lấy giao khi cần cả hai. Dùng valid_weather cho mưa. Không thay CI bằng ci_raw hoặc dùng model_ready chung.
Hiển thị n hợp lệ/tổng, để trống khi n bằng 0. Giữ số 0 hợp lệ. Phân biệt ngày vắng và mốc lỡ.

[Báo cáo](eda_report.md) có thể trích mô tả diễn biến, hạng, chênh lệch loại ngày và độ nhạy,
kèm nhãn train, đơn vị, mẫu số và giới hạn. Đọc đường trung bình cùng dải Q1–Q3, các điểm ngày có cùng trọng số.
Màu xám trên lịch đánh dấu ngày vắng. Nhãn hướng rút gọn chỉ để hiển thị. Đọc bảng ngưỡng như phép thử phụ.
Không diễn giải mưa theo nhân quả hoặc cộng mưa lặp. Dùng PDF cho in, PNG cho slide.
Ghi nguồn TomTom Orbis, Open-Meteo và © OpenStreetMap contributors.
Sau khi khóa đánh giá, Phase 5 phải tính lại toàn bộ KPI, thứ hạng, mốc cực trị, hình và nhận xét
trên phạm vi toàn kỳ được duyệt. Không gắn nhãn toàn kỳ cho kết quả hiện tại.
""").encode()
    else:
        w = manifest["weather"]
        files = {"temporal_coverage.csv":coverage("slot","time_slot"),
                 "route_coverage.csv":coverage("route","segment_direction_id"),
                 "session_completeness.csv":(REPORT/"tables/frequency.csv").read_bytes(),
                 "ML.md":text("handoff/ML.md").replace("../tables/slot.csv","temporal_coverage.csv").encode()}
        files["data_quality_notes.md"] = ("""# Chọn mẫu theo phép đo

Phiên là ngày × hướng. Chỉ cần thiếu một mốc là điều kiện đủ phiên bỏ cả các phép đo hợp lệ còn lại.
Tỷ lệ mất do bộ lọc này khác tỷ lệ thiếu từng phép đo. Xem [phân bố](session_completeness.csv).
Đếm các cặp đầu vào và nhãn khả dụng theo từng giao thức thử nghiệm, từng ngày, từng hướng, từng fold.

""" + "\n".join(f"- {k['unit']} giữ {k['valid']} phép đo ({float(k['retained_pct']):.2f}%) "
                     f"trong {k['sessions']}/{k['total_sessions']} phiên đủ mọi mốc."
                     for k in csv.DictReader(io.StringIO(text("tables/thresholds.csv"))) if k["threshold"]=="100%")).encode()
        files["weather_notes.md"] = f"""# Thời tiết hiện tại

Trong {w['windows']} cửa sổ có {w['multi_slot']} cửa sổ lặp giữa các mốc.
Đây là khoảng thời gian, không phải số trận mưa độc lập. Thiếu ID ô nguồn, không cộng dồn cùng cửa sổ.
Không dùng thời tiết tương lai. Thời điểm hiệu lực chưa chứng minh lúc nhận hoặc xử lý xong.
""".encode()
        files["leakage_prevention.md"] = """# Kiểm tra trước thực nghiệm

- [ ] Ghi thời điểm quyết định, thời điểm nhãn và bằng chứng từng biến đã sẵn sàng.
- [ ] Kiểm tra đúng hướng, ngày và mốc, không nối xuyên phiên hoặc qua ngày vắng.
- [ ] Giữ các ngày trọn vẹn theo thứ tự thời gian. Cửa sổ nhãn phải nằm trong phần được phép.
- [ ] Fit mọi phép biến đổi học từ dữ liệu trong phần huấn luyện từng fold. Không tính lịch sử chứa chính nhãn.
- [ ] Không dùng cờ chất lượng, proxy nhãn hoặc thống kê tổng hợp toàn train làm đầu vào.
""".encode()
        files["README_B.md"] = ("# Nguyễn Gia Hiển · Tiền xử lý ML\n"+common+"""
Đọc [ghi chú](ML.md), [độ phủ theo giờ](temporal_coverage.csv) và [theo hướng](route_coverage.csv).
CI và tốc độ có tập hỗ trợ riêng, mức thiếu khác nhau theo hướng và giờ. Không bắt buộc đủ 37 mốc
để tạo mẫu vì có thể mất cả phiên và lệch cơ cấu tuyến. Xem [chất lượng](data_quality_notes.md).
Ngày 23/11 thiếu trọn phiên, 26/11 lỡ 16:00. Không tự điền nhãn thiếu.
[Cửa sổ mưa](weather_notes.md) 900 giây có thể lặp. Xác minh thời điểm dữ liệu khả dụng.
Không dùng holdout, cờ QC trực tiếp hoặc thống kê toàn train làm feature cho fold quá khứ.
Rà [checklist](leakage_prevention.md) trước khi trình giao thức.
""").encode()
    files["SHA256SUMS.txt"] = "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode()
    return files


def archive(files):
    out = io.BytesIO()
    with ZipFile(out,"w") as z:
        for k in sorted(files):
            info = ZipInfo(k, (2026,12,16,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info,files[k],compress_type=ZIP_DEFLATED,compresslevel=9)
    return out.getvalue()


def verify_package(payload, files):
    with TemporaryDirectory() as tmp, ZipFile(io.BytesIO(payload)) as z:
        check(z.testzip() is None and sorted(z.namelist()) == sorted(files), "ZIP contents")
        for name in files:
            check(re.fullmatch(r"(?:(?:tables|figures)/)?[A-Za-z0-9_]+\.(?:md|txt|csv|pdf|png)", name), name)
        z.extractall(tmp)
        disk = {k:(Path(tmp)/k).read_bytes() for k in files}
        check(disk == files, "round trip")
    sums = disk.pop("SHA256SUMS.txt").decode().splitlines()
    check(sums == [f"{sha(disk[k])}  {k}" for k in sorted(disk)], "checksum")
    for k,b in disk.items():
        if k.endswith(".md"):
            for target in re.findall(r"\]\(([^)]+)\)", b.decode()):
                check(target in files, target)
        if k.endswith(".csv"):
            check(b"observation_id" not in b and b"source_snapshot_id" not in b, k)
        if k.endswith((".md",".csv")):
            check(not re.search(rb"(?i)2026-12-(?:0[4-9]|1[0-5])|[A-Z]:[\\/]|api_key|password|access_token",b), k)


def main():
    verify_files(REPORT)
    manifest = json.loads((REPORT/"manifest.json").read_bytes())
    check(manifest["scope_id"]=="train" and manifest["input_sha256"]==PIN, "train only")
    targets = {}
    for role in ("A","B"):
        files = files_for(role,manifest)
        data = archive(files)
        verify_package(data,files)
        check(data == archive(files_for(role,manifest)), "unstable archive")
        path = ROOT/f"deliverables/phase2b_{role}_eda_train_20261213_v1.zip"
        check(path.resolve()==path and (not path.exists() or path.read_bytes()==data), "existing ZIP differs")
        targets[path] = data
    for path,data in targets.items():
        path.parent.mkdir(exist_ok=True,parents=True)
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
        check(path.read_bytes()==data,"published bytes")
        print(path,len(data),sha(data))


if __name__ == "__main__":
    main()
