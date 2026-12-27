"""Publication figures built exclusively from the aggregated tables."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .eda import METRICS, DAY, ROUTE, SLOT
from ..phase2a.quality import SPEED


def render_figures(results, scope, folder):
    folder.mkdir()
    tables = results["tables"]
    navy, teal, orange, grey = "#173554", "#007568", "#bd4617", "#d6dbe4"
    titles = {"ci": "CI · không đơn vị", SPEED: "Tốc độ · km/h"}
    slots = list(scope.slots)
    routes = list(scope.routes)
    times = np.arange(len(slots))
    ticks = np.unique(np.r_[times[::max(1, len(times)//9)], times[-1]])
    dates = scope.calendar
    prefix = f"{scope.label} · {results['days']} ngày thu · {dates[0]} – {dates[-1]}"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": navy,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "axes.titlecolor": navy, "pdf.fonttype": 42})

    def panel(title, size=(12, 7), vertical=True):
        fig, axes = plt.subplots(2 if vertical else 1, 1 if vertical else 2, figsize=size,
                                 layout="constrained")
        fig.suptitle(title+"\n"+prefix, fontweight="bold", fontsize=14)
        return fig, axes

    def save(fig, stem, caption):
        fig.supxlabel(caption, fontsize=10)
        fig.savefig(folder/(stem+".png"), dpi=300)
        fig.savefig(folder/(stem+".pdf"), metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)

    def sub(name, field):
        tab = tables[name]
        return tab[tab.metric == field]

    def style(ax):
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e0e7ef")

    def clock(ax):
        ax.set_xticks(ticks, [slots[i] for i in ticks])

    fig, axes = panel("Diễn biến trong phiên")
    for ax, (field, _, _) in zip(axes, METRICS):
        a = sub("slot", field).set_index(SLOT).loc[slots]
        style(ax)
        ax.fill_between(times, a.q1, a.q3, color=teal, alpha=.14, label="Q1–Q3")
        ax.plot(times, a["mean"], color=teal, lw=2.3, label="Trung bình")
        ax.plot(times, a["median"], "--", color=orange, label="Trung vị")
        ax.set_title(f"{titles[field]}   ·   n = {a.valid.min()}–{a.valid.max()} / {a.scheduled.max()} mỗi mốc")
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1), ncols=1, frameon=False)
        clock(ax)
    save(fig, "profile", f"Giờ địa phương · {scope.timezone} · mỗi phép đo hợp lệ có cùng trọng số")

    fig, axes = panel("Trung bình theo hướng và mốc giờ", (13, 10))
    for ax, (field, _, _), cm in zip(axes, METRICS, ["YlOrRd", "YlGnBu"]):
        part = sub("route_slot", field)
        a = part.pivot(index=ROUTE, columns=SLOT, values="mean").loc[routes, slots]
        cmap = plt.get_cmap(cm).with_extremes(bad=grey)
        im = ax.imshow(a.to_numpy(float), cmap=cmap, interpolation="none", aspect="auto", vmin=0)
        fig.colorbar(im, ax=ax, label=titles[field])
        ax.set_yticks(range(len(routes)), [scope.routes[k] for k in routes])
        ax.set_title(f"{titles[field]} · {part.valid.min()}–{part.valid.max()} ngày hợp lệ mỗi ô")
        clock(ax)
    save(fig, "heatmap", "Xám = thiếu toàn bộ ô · màu sáng nhất của thang = 0 · giờ địa phương")

    fig, axes = panel("Mỗi điểm là trung bình một ngày có phiên")
    x = np.arange(len(dates))
    for ax, (field, _, _) in zip(axes, METRICS):
        a = sub("daily", field).set_index(DAY).reindex(dates)
        style(ax)
        for i, d in enumerate(dates):
            if d not in scope.days:
                ax.axvspan(i-.42, i+.42, color=grey)
            elif not a.iloc[i].valid:
                ax.axvline(i, color=navy, ls=":")
        for kind, color, name in [("weekday", teal, "Ngày thường"), ("weekend", orange, "Cuối tuần")]:
            mask = a.day_type.eq(kind).fillna(False).to_numpy(bool)
            ax.scatter(x[mask], a.loc[mask, "mean"], s=64, color=color, label=f"{name} ({mask.sum()} ngày)")
        ax.set_xticks(x, [d[8:]+"/"+d[5:7] for d in dates], rotation=45)
        ax.set_title(f"{titles[field]} · n = {int(a.valid.min())}–{int(a.valid.max())} / {int(a.scheduled.max())} mỗi ngày")
        ax.legend(loc="upper left", bbox_to_anchor=(1, 1), frameon=False)
    save(fig, "daily", "Xám = không có phiên · nét chấm = có phiên nhưng thiếu toàn bộ chỉ tiêu")

    fig, axes = panel("Thứ hạng trung bình và độ phân tán theo hướng", (15, 6), False)
    for ax, (field, _, _) in zip(axes, METRICS):
        a = sub("route", field).sort_values("mean", ascending=field != "ci")
        y = np.arange(len(a))
        ax.hlines(y, a.q1, a.q3, lw=5, color="#a3d7d1")
        ax.scatter(a["mean"], y, color=navy, zorder=3)
        ax.set_yticks(y, [f"{r.direction} ({r.valid}/{r.scheduled})" for r in a.itertuples()])
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=.2)
        ax.set_title(titles[field])
    save(fig, "directions", "Chấm = trung bình · đoạn = Q1–Q3 · trong ngoặc là số hợp lệ / số khóa")

    fig, axes = panel("Chênh lệch khi có mưa so với không mưa", (11, 4.5), False)
    for ax, (field, _, _) in zip(axes, METRICS):
        a = sub("rain", field)
        if len(a) == 2:
            gaps = a.iloc[0][["raw_gap", "matched_gap"]].to_numpy(float)
            ax.bar([0, 1], gaps, color=[teal, orange], width=.55)
            ax.axhline(0, lw=.8, color=navy)
            ax.set_xticks([0, 1], [f"Theo dòng\nn={a.valid.sum()}",
                                   f"Cùng hướng và giờ\n{int(a.cells.fillna(0).max())} ô đủ hai nhóm"])
            ax.set_title(titles[field])
            style(ax)
        else:
            ax.text(.5, .5, "Không đủ hai nhóm", ha="center")
    save(fig, "rain", "Hiệu trung bình · ô ghép có trọng số bằng nhau · cửa sổ thời tiết có thể lặp")

    total = len(scope.days)*len(routes)
    fig, axes = panel("Phân bố độ đầy đủ của phiên ngày × hướng", (12, 6))
    for ax, (field, _, _), color in zip(axes, METRICS, [teal, orange]):
        a = sub("frequency", field)
        bars = ax.bar(a.valid_slots, a.sessions, color=color)
        ax.bar_label(bars, [str(i) if i else "" for i in a.sessions], padding=2)
        ax.set_xticks(a.valid_slots)
        ax.set_ylim(0, max(1, a.sessions.max()*1.25))
        ax.set(title=f"{titles[field]} · {total} phiên", ylabel="Số phiên")
        style(ax)
    save(fig, "completeness", "Số mốc hợp lệ trong một phiên · tính riêng từng chỉ tiêu")

    fig, ax = plt.subplots(figsize=(12, 6.4), layout="constrained")
    fig.suptitle("Tỷ lệ phiên đủ mọi mốc theo hướng\n"+prefix, fontweight="bold", fontsize=14)
    y = np.arange(len(routes))
    for (field, _, _), color, offset in zip(METRICS, [teal, orange], [-.19,.19]):
        a = sub("retention", field).query("group == 'route'").set_index("category").loc[routes]
        bars = ax.barh(y+offset, a.kept_session_pct, height=.34, color=color, label=titles[field])
        ax.bar_label(bars, [f"{n}/{len(scope.days)}" for n in a.kept_sessions], padding=3, fontsize=8)
    ax.set_yticks(y, [scope.routes[k] for k in routes])
    ax.set_xlim(0,109)
    ax.invert_yaxis()
    ax.legend(loc="upper left", bbox_to_anchor=(1,1), frameon=False)
    save(fig, "retention", "Tỷ lệ (%) · nhãn ghi số phiên đủ / số ngày có phiên")

    fig, axes = panel("Đổi ngưỡng giữ phiên làm thay đổi thành phần mẫu", (12, 7))
    for ax, (field, _, _), color in zip(axes, METRICS, [teal, orange]):
        a = sub("thresholds", field)
        labels = [("≥1 mốc" if k=="any" else k) for k in a.threshold]
        bars = ax.bar(labels, a.retained_pct, color="#dce8ed", width=.6)
        ax.set_xticks(range(len(labels)), [f"{k}\n{v:.1f}%" if pd.notna(v) else f"{k}\n—"
                                         for k,v in zip(labels,a.retained_pct)])
        ax.set(ylim=(0,115), ylabel="Giữ phép đo (%)", title=f"{titles[field]} · mẫu gốc {a.valid.iloc[0]} phép đo")
        other = ax.twinx()
        other.plot(labels, a["mean"], marker="o", lw=2, color=color)
        other.margins(y=.35)
        other.set_ylabel(titles[field], color=color)
        other.tick_params(axis="y", colors=color)
    save(fig, "thresholds", "Trục ngang = ngưỡng và tỷ lệ giữ · cột = tỷ lệ giữ (trái) · đường = trung bình (phải)")
