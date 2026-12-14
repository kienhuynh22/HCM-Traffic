"""Vietnamese train diagnostics with explicit denominators."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .schema import ROUTE, DATES, GAP, SLOTS
from .quality import METRICS, RAIN, SPEED

INK, BLUE, TEAL, GOLD, RED = "#17304b", "#2161a0", "#007d75", "#a55a15", "#ad3249"
LABELS = ["Tốc độ", "CI", "Thời tiết", "Đồng thời"]
COLORS = [BLUE, TEAL, GOLD, INK]


def render(dest, raw, x, masks, routes, tables):
    dest.mkdir()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "text.color": INK,
                         "axes.labelcolor": INK, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlepad": 14,
                         "axes.axisbelow": True, "pdf.fonttype": 42})
    ids = routes[ROUTE].tolist()
    names = [f"{r.road_name} · {r.segment_id[2:6]} {r.direction_id.replace('_TO_', '→')}"
             for r in routes.itertuples()]

    def save(fig, stem):
        fig.tight_layout(pad=1.6)
        fig.savefig(dest / (stem+".png"), dpi=300)
        fig.savefig(dest / (stem+".pdf"), metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 4.6))
    missing = (~masks[METRICS]).sum()
    bars = ax.barh([*LABELS[:3], "Thiếu ít nhất một nhóm"], 100*missing/len(raw), color=COLORS)
    ax.bar_label(bars, [f" {n}  ({100*n/len(raw):.2f}%)" for n in missing], padding=4)
    ax.set_xlim(0, 1.35*max(bars.datavalues))
    ax.invert_yaxis()
    ax.set(title=f"Tỷ lệ thiếu hoặc không hợp lệ trên {len(raw)} khóa train", xlabel="Tỷ lệ (%)")
    save(fig, "missing")

    fig, ax = plt.subplots(figsize=(13, 6))
    heat = tables["missing_by_route_slot"].pivot(index=ROUTE, columns="time_slot",
                                                 values="unavailable_all_metrics_pct").loc[ids, SLOTS]
    im = ax.imshow(heat, aspect="auto", vmin=0, cmap="YlOrRd", interpolation="none")
    fig.colorbar(im, ax=ax, label="Thiếu ít nhất một nhóm (%)")
    ax.set_yticks(range(len(ids)), names)
    ax.set_xticks(range(0, len(SLOTS), 3), SLOTS[::3])
    ax.set(title=f"Thiếu theo hướng và giờ · mỗi ô gồm {raw.local_date.nunique()} ngày train",
           xlabel="Giờ địa phương (UTC+7) · mỗi cột cách 5 phút")
    save(fig, "heatmap")

    for k, valid, title, unit, color, stem in [
        (SPEED, "valid_speed", "Tốc độ theo hướng tuyến", "Tốc độ (km/h)", BLUE, "speed"),
        ("ci", "valid_ci", "Mức suy giảm tốc độ theo hướng tuyến", "CI (không đơn vị)", TEAL, "ci")
    ]:
        fig, ax = plt.subplots(figsize=(12, 7))
        data = [x.loc[raw[ROUTE].eq(r) & masks[valid], k].to_numpy(float) for r in ids]
        ax.boxplot(data, orientation="horizontal", patch_artist=True, widths=.55,
                   tick_labels=[f"{name}  (n={len(v)})" for name, v in zip(names, data)],
                   boxprops=dict(facecolor=color, alpha=.8), medianprops=dict(color="white", linewidth=2),
                   flierprops=dict(marker="o", markersize=3, markeredgecolor=RED, alpha=.6))
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=.2)
        ax.set(title=title+" · train", xlabel=unit+"\nHộp Q1–Q3, vạch trắng là trung vị, chấm đỏ ngoài hàng rào 1,5 IQR")
        save(fig, "box_"+stem)

    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    for ax, k, valid, name, unit, color in zip(
            axes, [SPEED, "ci", RAIN], METRICS, ["Tốc độ", "CI", "Giáng thủy"],
            ["km/h", "Không đơn vị", "mm / cửa sổ đo"], COLORS):
        values = x.loc[masks[valid], k].to_numpy(float)
        ax.hist(values, bins=30, color=color, edgecolor="white", linewidth=.6)
        ax.set(title=f"{name} · n={len(values)}", xlabel=unit)
        ax.grid(axis="y", alpha=.2)
    axes[0].set_ylabel("Số dòng train hợp lệ")
    fig.suptitle("Phân bố theo dòng quan sát · cửa sổ mưa có thể lặp", fontweight="bold")
    save(fig, "distributions")

    fig, ax = plt.subplots(figsize=(13, 5))
    days = tables["missing_by_day"].set_index("local_date").reindex(DATES)
    pos = np.arange(len(days))
    for i, field in enumerate(METRICS):
        values = 100-days[field.replace("valid_", "unavailable_")+"_pct"]
        ax.bar(pos+(i-1.5)*.21, values, width=.2, color=COLORS[i], label=LABELS[i])
    ax.text(DATES.index(GAP), 50, "Không có phiên", rotation=90, ha="center", va="center")
    ax.set_xticks(pos, [d[8:]+"/"+d[5:7] for d in DATES])
    ax.set(ylim=(0, 105), ylabel="Tỷ lệ hợp lệ (%)", xlabel="Ngày / tháng năm 2026",
           title=f"Độ đầy đủ trên {int(days.n.max())} khóa mỗi ngày có phiên · train")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(.5, -.18), frameon=False)
    ax.grid(axis="y", alpha=.2)
    save(fig, "daily")
