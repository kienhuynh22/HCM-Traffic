"""Reproducible local-only handoff for the approved Phase 2A train release."""
import io
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from ..schema import ROOT, DATES, GAP, ROUTE, KEY, frame, grid, sha, check

HERE = Path(__file__).resolve().parent
DATA = ROOT / "data/processed/20261213_main12_v1_phase2a/train"
REPORT = ROOT / "reports/phase2a"
PIN = "8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd"
TABLES = ("distribution exceptions intersections masks missing_by_column missing_by_day "
          "missing_by_day_type missing_by_raw missing_by_route missing_by_route_slot "
          "missing_by_session_slot missing_by_slot missing_counts outliers quality_codes rules").split()
FIGURES = "box_ci box_speed daily distributions heatmap missing".split()
ROLES = {
    "key": ("Identifier", "Chỉ nối và chia nhóm, kiểm tra ghi nhớ tuyến hoặc phiên"),
    "static": ("Static attributes", "Xác nhận phiên bản OSM có trước quyết định"),
    "calendar": ("Calendar features", "Chỉ dùng lịch đã biết trước, kiểm tra múi giờ"),
    "traffic": ("Dynamic traffic observations", "Kiểm tra thời điểm nhận và công bố giao thông"),
    "weather": ("Dynamic weather observations", "Kiểm tra giờ nhận, hiệu lực và cửa sổ đo"),
    "quality": ("Quality flags", "Phát sinh khi kiểm định, có thể tiết lộ nhãn"),
    "mask": ("Quality flags", "Chọn mẫu sau quan sát, cách ly khỏi X"),
    "diagnostic": ("Dynamic traffic observations", "Trước cổng QC, có thể bằng nhãn CI"),
    "provenance": ("Provenance", "Kiểm tra phiên bản và thời điểm tạo, chỉ truy xuất"),
}


def document(name):
    return (HERE/name).read_text(encoding="utf8").strip() + "\n"


def guide(dictionary):
    lines = [document("guide.md"), "| Cột | Vai trò | Kiểm tra trước sử dụng |", "|---|---|---|"]
    for r in dictionary.itertuples():
        name, note = ROLES[r.group]
        roles = [name]
        if r.column in {"road_name", "direction_label"} or r.column.endswith("_id"):
            roles.append("Identifier")
        if r.column in {"current_speed_kmh", "ci", "road_closure", "precipitation_mm", "weather_code"} or r.group == "mask":
            roles.append("Potential target")
        if r.group in {"traffic", "weather", "quality", "mask", "diagnostic"}:
            roles.append("Potential target proxy")
        if r.group in {"quality", "mask", "diagnostic", "provenance"} or r.column == "freeflow_speed_kmh":
            roles.append("Diagnostic only")
        if r.column.endswith(("_status", "_coverage", "_codes")):
            roles.append("Quality flags")
        if r.column == "freeflow_speed_kmh":
            note = "Thiếu cấu trúc, không suy ngược"
        lines.append(f"| `{r.column}` | {', '.join(dict.fromkeys(roles))} | {note} |")
    return ("\n".join(lines)+"\n").encode()


def package(role):
    check(role in ("A", "B"), "role")
    sums = json.loads((DATA/"SHA256.json").read_bytes())

    def verified(path):
        key = path.name if path.parent == DATA else path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        check(sha(data) == sums[key], key)
        return data

    files = {k: verified(DATA/k) for k in ("analytical.csv", "dictionary.csv", "schema.json")}
    check(sha(files["analytical.csv"]) == PIN, "approved train")
    report = verified(REPORT/"preprocessing_report.md").decode()
    report = report.split("## 11.")[0].replace("Xem tables/candidates.csv theo khóa.", "")
    report = report.replace("Xem missing_by_column.csv và missing_reasons.csv để", "Dùng mã lý do nguồn để")
    report = re.sub(r"Bảng rules\.csv liệt kê (\d+) kiểm tra miền và nhất quán, violations\.csv truy tới khóa\.",
                    r"Đã thực hiện \1 kiểm tra miền và nhất quán.", report)
    report += "## 11. Tái lập\n\nKiên lưu bộ nguồn và manifest. Xem hướng dẫn Phase 2A trong kho mã chung.\n"
    if role == "A":
        for k in TABLES:
            files[f"tables/{k}.csv"] = verified(REPORT/f"tables/{k}.csv")
        for k in FIGURES:
            for ext in ("png", "pdf"):
                files[f"figures/{k}.{ext}"] = verified(REPORT/f"figures/{k}.{ext}")
    else:
        report = re.sub(r"^!\[.*?\]\(figures/.*?\)\n", "", report, flags=re.M)
        files["ML_LEAKAGE_GUIDE.md"] = guide(frame(files["dictionary.csv"]))
    files["preprocessing_report.md"] = report.encode()
    files[f"README_{role}.md"] = (document(f"README_{role}.md") + document("verify.md")).encode()
    files["SHA256SUMS.txt"] = "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode()
    return files


def archive(files):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for key in sorted(files):
            info = ZipInfo(key, (2026, 12, 14, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[key], compress_type=ZIP_DEFLATED, compresslevel=9)
    return buf.getvalue()


def verify(data, files):
    with TemporaryDirectory() as tmp, ZipFile(io.BytesIO(data)) as z:
        check(sorted(z.namelist()) == sorted(files) and z.testzip() is None, "ZIP members/CRC")
        z.extractall(tmp)
        extracted = {k: (Path(tmp)/k).read_bytes() for k in files}
        check(extracted == files, "extraction")
    sums = extracted.pop("SHA256SUMS.txt").decode().splitlines()
    check(sums == [f"{sha(extracted[k])}  {k}" for k in sorted(extracted)], "SHA256SUMS")
    for name, content in extracted.items():
        if name.endswith(".md"):
            for link in re.findall(r"\]\(([^)]+)\)", content.decode()):
                check(link in extracted, link)
        if name.endswith(".csv"):
            df = frame(content)
            if "local_date" in df:
                check(set(df.local_date) <= set(DATES)-{GAP}, name)
    raw = frame(extracted["analytical.csv"])
    check(raw.shape == (6216, 90) and raw[ROUTE].nunique() == 12 and raw.observation_id.is_unique, KEY)
    grid(raw, raw[ROUTE].unique(), set(DATES)-{GAP})
    check(sha(extracted["analytical.csv"]) == PIN, "train SHA")
    check(set(frame(extracted["dictionary.csv"]).column) == set(raw), "dictionary")
    check([v["column"] for v in json.loads(extracted["schema.json"])["fields"]] == list(raw), "schema")
    if "ML_LEAKAGE_GUIDE.md" in extracted:
        names = re.findall(r"^\| `(\w+)`", extracted["ML_LEAKAGE_GUIDE.md"].decode(), re.M)
        check(sorted(names) == sorted(raw), "guide")


def main():
    ready = {}
    for role in ("A", "B"):
        target = ROOT / f"deliverables/phase2a_{role}_main12_train_20261213_v1.zip"
        files = package(role)
        data = archive(files)
        verify(data, files)
        check(not target.exists() or target.read_bytes() == data, f"Different existing ZIP {target}")
        ready[target] = data
    for target, data in ready.items():
        target.parent.mkdir(exist_ok=True)
        if not target.exists():
            with target.open("xb") as stream:
                stream.write(data)
        check(target.read_bytes() == data, target)
        print(target, len(data), sha(data))


if __name__ == "__main__":
    main()
