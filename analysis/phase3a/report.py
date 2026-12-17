"""Scope-derived report. No numerical reference inputs."""
import hashlib
import json
from pathlib import Path
import platform

import matplotlib
import numpy as np
import pandas as pd

from .effects import REPS, SEED, SEEDS, UNITS
from .association import LAGS
from .figures import render


def span(s):
    return f"[{s.min():+.5f}, {s.max():+.5f}]" if s.count() else "NA"


def grid(frame, cols):
    counts = {"sessions","singletons","varying_both","original_n","seed","n","days","routes","possible","lag_minutes","draws","valid_draws"}
    formats = tuple(".0f" if c in counts else ".5f" for c in cols.split())
    return frame[cols.split()].to_markdown(index=False, floatfmt=formats)


def report(t, scope):
    e = t["effects"].query("route == 'all'")
    w = t["weather"]
    p = t["pairs"]
    lags = t["lag"].query("route == 'all'")
    dates = pd.to_datetime(scope.days)
    lines = [f"# DS111 · Thống kê thăm dò sau EDA · {scope.label} · {len(dates)} ngày",
             f"{min(scope.days)} – {max(scope.days)} · {len(scope.routes)} hướng · {len(scope.slots)} mốc. "
             "CI là chỉ số ùn tắc, KTC là khoảng tin cậy. Các câu hỏi được chọn từ cùng mẫu EDA, "
             "vì vậy đây là phân tích thăm dò."]
    for r in e.itertuples():
        inf = t["influence"]
        g = inf[(inf.metric == r.metric) & (inf.kind == "day")]
        flips = (g.delta*r.delta < 0).sum()
        name = "Tốc độ (km/h)" if r.metric == "speed" else r.unit
        lines.append(f"- **{name}** · cuối tuần trừ ngày thường {r.delta:+.5f} ({r.pct:+.2f}%) "
                     f"trên {r.n}/{r.possible} phép đo. Bỏ một ngày cho khoảng {span(g.delta)}, "
                     f"đổi dấu {flips}/{g.delta.count()} lần có hiệu xác định. "
                     f"Khoảng bootstrap 95% thăm dò [{r.low:+.5f}, {r.high:+.5f}] "
                     f"({'chứa 0' if r.low <= 0 <= r.high else 'không chứa 0' if pd.notna(r.low) else 'NA'}). "
                     "[Ảnh hưởng ngày](figures/influence.png).")
    focus = lags[lags.lag_minutes.isin([20,25])]
    lines.append("- **Phụ thuộc trong phiên** · r gộp → r sau trừ trung bình riêng từng đầu cặp. "
                 + " · ".join(f"{r.lag_minutes} phút {r.pearson:.3f} → {r.centered:.3f} ({r.n}/{r.possible})"
                              for r in focus.itertuples()) +
                 ". Các cặp có thể dùng chung mốc. [Hình độ trễ](figures/lag.png).")
    changes = []
    for metric, unit in UNITS.items():
        g = w[(w.metric == metric) & (w.omitted != "all")]
        changes.append(f"{unit} đảo dấu B → C trong {int(g.reversal.sum())}/{g.reversal.count()} lần, "
                       f"miền giá trị C {span(g.C)}")
    lines.append("- **Mưa trừ khô khi bỏ ngày** · " + " · ".join(changes) +
                 ". Các ngày đóng góp có thể khác giữa hai trạng thái. [Hình mưa](figures/weather.png).")

    lines.extend(["## 1. Chênh lệch theo loại ngày",
                  "Mỗi ngày lấy trung bình các dòng hợp lệ theo mask riêng, sau đó mỗi ngày đóng góp "
                  "một trọng số bằng nhau trong loại ngày. Hiệu có dấu là cuối tuần trừ ngày thường, "
                  "pct chia hiệu cho trung bình ngày thường rồi nhân 100. row_delta cho mỗi dòng cùng trọng số.",
                  grid(e, "unit weekday_days weekday weekend_days weekend delta pct row_delta"),
                  "[Bảng chung và từng hướng](tables/effects.csv) ghi số hợp lệ và số theo lịch từng nhóm. "
                  "[Điểm ngày](tables/daily.csv) · [Hình ngày](figures/daily.png)."])
    day = t["daily"]
    a, b = (day[day.metric == m].set_index("date") for m in UNITS)
    points = pd.DataFrame(dict(type=np.where(a.weekend,"Cuối tuần","Thường"), ci=a["mean"],
                               n_ci=a.n, km_h=b["mean"], n_speed=b.n, possible=a.possible))
    lines.append(grid(points.reset_index(), "date type ci n_ci km_h n_speed possible"))
    inf = t["influence"]
    for r in e.itertuples():
        by_route = t["effects"].query("route != 'all' and metric == @r.metric")
        agree = (by_route.delta*r.delta > 0).sum()
        lines.append(f"- {r.unit} · {agree}/{by_route.delta.count()} hướng có hiệu cùng dấu với hiệu chung. "
                     f"Miền hiệu theo hướng {span(by_route.delta)}. "
                     f"Thiếu hoặc không đạt mask {r.possible-r.n}/{r.possible} khóa.")
        g = inf[(inf.metric == r.metric) & (inf.kind == "day")]
        if g.change.count():
            worst = g.loc[g.change.abs().idxmax()]
            lines.append(f"- {r.unit} · thay đổi tuyệt đối lớn nhất khi bỏ {worst.omitted}, "
                         f"hiệu mới {worst.delta:+.5f}, thay đổi {worst.change:+.5f} so với toàn mẫu.")
    weekends = dates[dates.day_of_week >= 5]
    count = len(set(weekends.to_period("W-SUN")))
    subset = inf[(inf.kind == "weekend") | inf.omitted.isin(weekends.strftime("%Y-%m-%d"))]
    lines.extend(["Bỏ từng ngày cuối tuần và từng cặp thứ Bảy–Chủ nhật. change là hiệu mới trừ hiệu chính.",
                  grid(subset, "unit omitted n possible weekend_days delta change"),
                  "[Toàn bộ lần bỏ ngày](tables/influence.csv). Miền min–max chỉ đo độ nhạy, không phải KTC.",
                  f"Bootstrap phân tầng {REPS:,} lần, seed {SEED}. Mỗi loại lấy có hoàn lại đúng số ngày gốc, "
                  "cùng chỉ số cho hai chỉ tiêu, giữ nguyên bội số. Lấy lại trung bình ngày tương đương giữ "
                  "nguyên các dòng trong ngày với trọng số đều ngày. Ngày trống không đóng góp, lượt thiếu "
                  "một nhóm bị loại. Phân vị 2,5% và 97,5% nội suy tuyến tính.",
                  grid(e, "unit valid_draws draws low high"),
                  f"Giả định các ngày trong mỗi loại có thể hoán đổi. Mẫu có {len(weekends)} ngày cuối tuần "
                  f"thuộc {count} cuối tuần và {(dates.day_of_week == 0).sum()} thứ Hai. Các ngày kề nhau có thể "
                  "phụ thuộc. Bootstrap theo ngày chưa xử lý hết điều đó và số lượt lặp không làm tăng số "
                  "ngày độc lập. Không kết luận ý nghĩa thống kê hay nhân quả.",
                  "## 2. Hiệu ghép cặp",
                  "Lấy bên trái trừ bên phải trên giao hợp lệ. Theo giờ ghép cùng ngày và hướng, "
                  "theo hướng ghép cùng ngày và giờ. delta cho mỗi cặp cùng trọng số, day_equal tính đều "
                  "các trung bình ngày. Các mốc được chọn sau EDA.",
                  grid(p[p.omitted=="all"], "unit left right n possible days routes delta day_equal"),
                  "[Bảng ghép và bỏ ngày](tables/pairs.csv). Cặp hướng là ứng viên ghép hình học theo "
                  "registry, chưa xác minh chiều lưu thông thực địa."])
    for r in p[(p.kind=="direction") & (p.omitted=="all")].itertuples():
        g = p[(p.left==r.left) & (p.right==r.right) & (p.metric==r.metric) & (p.omitted!="all")]
        lines.append(f"- {scope.routes[r.left]} trừ {scope.routes[r.right]} · {r.unit}, "
                     f"hiệu theo cặp khi bỏ ngày {span(g.delta)}, cân bằng ngày {span(g.day_equal)}.")
    lines.extend(["## 3. Phụ thuộc theo thời gian",
                  grid(lags, "lag_minutes n possible sessions singletons varying_both days routes pearson centered median_abs_ci"),
                  "[Từng hướng](tables/lag.csv). Ghép đúng timestamp s và s+k trong ngày × hướng, "
                  "giữ cả hai đầu hợp lệ. Mỗi cặp cùng trọng số. centered tính Pearson trên phần dư "
                  "gộp sau khi trừ trung bình từng đầu trong phiên tại lag đó. median_abs_ci là trung vị "
                  "|CI(s+k) − CI(s)|. Đây là tương quan cặp theo độ trễ, không mặc định là ACF chuỗi liên tục.",
                  "Horizon vẫn là 15 phút. Khoảng t−5 đến t+15 dài 20 phút và t−10 đến t+15 dài 25 phút "
                  "khi có đúng mốc. Dùng quan sát cũ hơn có thể tăng khoảng cách. Không suy ra MAE, "
                  "hiệu quả dự báo hay khả năng thắng baseline từ r.",
                  "## 4. Mưa trừ khô",
                  "Giao mask thời tiết và từng chỉ tiêu. Mưa > 0 mm, khô = 0 mm. A tính theo dòng, "
                  "B cũng theo dòng nhưng chỉ dùng ô hướng × mốc đủ hai trạng thái. C lấy đều các hiệu trong ô, "
                  "D dùng cùng trọng số bằng tổng số dòng hợp lệ hai trạng thái của ô.",
                  grid(w[w.omitted=="all"], "unit all_n common_n cells possible_cells A B C D")])
    for metric, unit in UNITS.items():
        g = w[(w.metric == metric) & (w.omitted != "all")]
        exceptions = g[g.reversal.eq(False)]
        lines.append(f"- {unit} · bỏ ngày và xét lại tập ô, còn {g.cells.min()}–{g.cells.max()} ô. "
                     f"B {span(g.B)}, C {span(g.C)}, D {span(g.D)}. "
                     f"{'C thay dấu theo ngày bị bỏ.' if g.C.min() < 0 < g.C.max() else 'Xem dấu C trong từng lượt hợp lệ.'}")
        for row in exceptions.itertuples():
            lines.append(f"  - Bỏ {row.omitted}, B và C không đảo dấu. C = {row.C:+.5f} {unit} "
                         f"trên {row.cells}/{row.possible_cells} ô.")
    lines.extend(["[Chi tiết](tables/weather.csv). Chỉ đếm đảo dấu khi B × C < 0. Cửa sổ 900 giây có thể "
                  "lặp trên nhiều dòng. Không cộng lượng mưa hoặc xem từng dòng như sự kiện độc lập. "
                  "So sánh mô tả chưa kiểm soát khác biệt giữa các ngày.",
                  "## 5. Liên hệ giữa các biến",
                  grid(t["correlations"].query("route == 'all'"), "x y n possible days routes pearson spearman"),
                  "[Từng hướng](tables/correlations.csv). Mỗi cặp hợp lệ có trọng số bằng nhau. "
                  "CI không đơn vị, speed tính bằng km/h, rain bằng mm, minutes từ 16:00. Hệ số không đơn vị. "
                  "Spearman dùng hạng trung bình khi đồng hạng. CI và tốc độ cùng nguồn. "
                  "Hệ số tuyến tính hoặc đơn điệu gần 0 vẫn có thể đi kèm đường cong có đỉnh.",
                  grid(t["infrastructure"], "variable n possible roads measurements days pearson spearman"),
                  "[Kiểm tra tính cố định](tables/static.csv) · [Tương quan hạ tầng](tables/infrastructure.csv). "
                  "Mỗi hướng có một điểm CI trung bình theo dòng hợp lệ. Chỉ dùng biến cố định, đủ dữ liệu "
                  "trong hướng. Đơn vị lần lượt là nút, đèn, mét, làn và đèn/km. Hướng cùng đường có thể phụ thuộc, "
                  "số nút có thể gắn với chiều dài. Không dùng kết quả để chọn biến ML.",
                  "CSV ghi số hợp lệ n, số theo lịch possible, days và routes đóng góp. Cột reason hoặc "
                  "trạng thái tương ứng giải thích NA khi thiếu nhóm, mẫu số bằng 0 hoặc biến hằng. "
                  "Giữ số 0 thật và ứng viên IQR. Không lọc chung hoặc yêu cầu phiên đủ mốc."])
    return "\n\n".join(lines + review_sections(t)).replace("+nan", "NA").replace("nan", "NA") + "\n"


def hashes(dest):
    return {p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(dest.rglob("*")) if p.is_file() and p != dest/"manifest.json"}


def export(t, scope, dest, times, audit, extra=""):
    dest.mkdir()
    (dest/"tables").mkdir()
    for name, table in t.items():
        table.to_csv(dest/"tables"/(name+".csv"), index=False, encoding="utf-8-sig",
                     na_rep="NA", lineterminator="\n")
    render(t, scope, dest/"figures")
    (dest/"statistical_report.md").write_text(report(t, scope)+extra, encoding="utf8", newline="\n")
    if scope.scope_id == "train":
        (dest/"review.md").write_text(minutes(audit), encoding="utf8", newline="\n")
        checklist = Path(__file__).with_name("checklist.md").read_text(encoding="utf8")
        (dest/"ml_review_checklist.md").write_text(checklist, encoding="utf8", newline="\n")
    manifest = dict(scope_id=scope.scope_id, label=scope.label, version=scope.version,
                    timezone=scope.timezone, days=scope.days, routes=scope.routes, slots=scope.slots,
                    pairs=scope.pairs, comparisons=times, lag_minutes=LAGS, seed=SEED, sensitivity_seeds=SEEDS[1:],
                    repetitions=REPS, quantiles=[.025,.975], interpolation="linear",
                    sampling="by day within day type with replacement, PCG64",
                    environment=dict(python=platform.python_version(), pandas=pd.__version__,
                                     numpy=np.__version__, matplotlib=matplotlib.__version__),
                    **audit, outputs=hashes(dest))
    (dest/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
                                      +"\n", encoding="utf8", newline="\n")


def review_sections(t):
    seeds, common = t["seeds"], t["common_lag"]
    parts = ["## 6. Độ nhạy với seed",
             grid(seeds,"unit seed low high valid_draws"),
             f"Giữ seed {SEED} làm kết quả chính. Đổi seed chỉ đánh giá dao động Monte Carlo. "
             "Khoảng chứa 0 chưa chứng minh hai nhóm giống nhau. [Bảng bootstrap](tables/seeds.csv)."]
    for unit,g in seeds.groupby("unit"):
        parts.append(f"- {unit} · cận dưới {span(g.low)}, cận trên {span(g.high)}.")
    parts.extend(["## 7. So sánh trên cùng đích",
                  "Giữ u nếu CI tại u, u−20 và u−25 phút đều hợp lệ trong cùng phiên. "
                  "Tính lại trung bình hai đầu cặp trên giao này. Tỷ lệ giữ tính trên cặp hợp lệ "
                  "riêng từng lag ở mục 3. possible tính trên lịch chung. Đây là đối chứng phụ.",
                  grid(common, "lag_minutes original_n n possible retained_pct sessions days routes pearson centered median_abs_ci"),
                  "[Cùng đích](tables/common_lag.csv) · [Thành phần theo ngày và hướng](tables/composition.csv). "
                  "singletons đếm phiên chỉ có một cặp, varying_both đếm phiên có biến thiên ở cả hai đầu. "
                  "Phiên chỉ có một cặp cho hai phần dư bằng 0. Phiên ngắn có trung bình ước lượng từ "
                  "chính các cặp được xét nên r sau trừ nền có thể lệch. Chỉ dùng trung bình phiên "
                  "cho hồi cứu, không đưa vào mô hình."])
    baseline = t["lag"].query("route == 'all'").set_index("lag_minutes")
    for r in common.itertuples():
        before = baseline.loc[r.lag_minutes]
        parts.append(f"- {r.lag_minutes} phút · thay đổi khi giữ cùng đích so với mẫu riêng, "
                     f"r gộp {r.pearson-before.pearson:+.5f}, r trong phiên {r.centered-before.centered:+.5f}, "
                     f"trung vị |ΔCI| {r.median_abs_ci-before.median_abs_ci:+.5f}.")
    for (lag,group), g in t["composition"].groupby(["lag_minutes","group"]):
        shifts = (g.original_share-g.common_share).abs()*100
        if shifts.count():
            row = g.loc[shifts.idxmax()]
            parts.append(f"- {lag} phút · {group} thay đổi tỷ trọng lớn nhất tại {row.value} "
                         f"({shifts.max():.3f} điểm phần trăm).")
    parts.extend(["## 8. Số đèn và mật độ",
                  "Mật độ bằng 1.000 × số đèn / chiều dài đoạn theo mét. Chỉ tính trên độ dài dương "
                  "và metadata cố định. Mỗi lần bỏ một hướng hoặc mọi hướng của một tên đường, tính lại "
                  "cả hạng trung bình khi đồng hạng. Xem [hình](figures/signals.png), "
                  "[từng lần bỏ](tables/omissions.csv) và [tổng hợp](tables/stability.csv)."])
    if len(t["stability"]):
        parts.append(grid(t["stability"],"variable group method base min_n max_n low high flips undefined largest_change omitted"))
    for variable,g in t["stability"].groupby("variable") if len(t["stability"]) else []:
        parts.append(f"- {variable} · {g.flips.sum()} lần đổi dấu, {g.undefined.sum()} lượt không "
                     f"xác định. Thay đổi tuyệt đối lớn nhất của hai hệ số là {g.largest_change.max():.4f}.")
    parts.append("flips đếm lần đổi dấu, undefined đếm lượt không xác định. omitted ghi nhóm làm "
                 "hệ số thay đổi tuyệt đối nhiều nhất. Mật độ chỉ chuẩn hóa độ dài. Số đường ít, "
                 "có thể còn yếu tố nhiễu và không thể kết luận đèn gây ùn tắc.")
    return parts


def minutes(audit):
    checks = audit["checks"]
    rows = "\n".join(f"| {key} | {n} |" for key,n in checks.items())
    return f"""# DS111 · Biên bản review thống kê train của Kiên

[Phân tích](statistical_report.md) · [Thông số và checksum](manifest.json)

Nguồn đã khóa theo SHA-256 `{audit['input_sha256']}`, {audit['rows']} dòng × {audit['columns']} cột.
Không đọc quan sát ngoài train. Các phép tính thứ hai dùng cùng train để kiểm toán số học.
Chưa có mẫu mới để xác nhận giả thuyết.

| Nhóm đối chiếu | Số phép đạt |
|---|---:|
{rows}
| Tổng | {sum(checks.values())} |

So trước làm tròn với sai số tuyệt đối hoặc tương đối 1e−12. Tính lại hiệu ngày, từng lượt bỏ,
trọng số và tỷ lệ bằng statistics. Tái tạo chỉ số PCG64 theo tầng, tính từng lượt bằng fmean,
nội suy trên dãy đã sắp xếp. Ghép theo từ điển timestamp, kiểm riêng từng phiên và từng hướng.
Mưa dùng từng ô được dựng lại sau khi bỏ ngày. Kiểm tra tên đường, chiều dài theo mét và
xếp hạng lại trong từng mẫu hạ tầng.

## Thay đổi sau rà soát

- audit.verify từng lưu mốc nội bộ và chỉ kiểm nhóm ghép khi có dòng. Đã bỏ số thực nghiệm
  khỏi mã và yêu cầu đủ các lượt ở check_pairs. Kiểm thử trường hợp mất nhóm.
- association.lags bổ sung số phiên đóng góp, phiên đơn và phiên có biến thiên.
  common_targets kiểm tra giao đúng thời điểm. Thử lỗ lịch và giao rỗng.
- infrastructure kiểm tra tên đường và chiều dài. Thử mẫu bỏ cả đường, hạng trùng
  và độ dài không hợp lệ. Xem giới hạn ở mục 8.
- Giữ riêng báo cáo cũ. Khi chạy lại, chỉ công nhận tái lập khi cả bộ kết quả mới khớp từng byte.

[Checklist ML](ml_review_checklist.md) vẫn chờ bằng chứng của Hiển.
"""
