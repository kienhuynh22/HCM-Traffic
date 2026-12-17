"""Deterministic exports for the supplied scope."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .effects import UNITS

BLUE, RED = "#115781", "#b34416"


def render(tables, scope, directory):
    directory.mkdir()
    scatter(tables["static"], scope, directory)
    days = sorted(scope.days)
    labels = [d[8:] + "/" + d[5:7] for d in days]
    x = np.arange(len(days))
    titles = dict(daily="Trung bình ngày và trung bình nhóm",
                  influence="Hiệu cuối tuần trừ ngày thường khi bỏ từng ngày",
                  weather="Mưa trừ khô trên các ô đủ cả hai trạng thái",
                  lag="CI theo độ trễ trong cùng ngày và hướng")
    for key, title in titles.items():
        fig, axes = plt.subplots(2, 1, figsize=(11, 7.4), layout="constrained")
        fig.suptitle(f"{title}\n{scope.label} · {len(days)} ngày · {len(scope.routes)} hướng",
                     fontsize=15, weight="bold")
        for ax, (metric, unit) in zip(axes, UNITS.items()):
            ax.grid(axis="y", alpha=.22)
            ax.spines[["top","right"]].set_visible(False)
            if key == "lag":
                plot_lag(tables["lag"], ax, metric == "ci")
                continue
            block = tables[key]
            g = block[block.metric == metric]
            base = tables["effects"].query("route == 'all' and metric == @metric").iloc[0]
            ax.set_ylabel(unit if key == "daily" else "Hiệu ("+unit+")")
            if key == "daily":
                for flag, name, label, color in [(False,"weekday","Thường",BLUE),
                                                 (True,"weekend","Cuối tuần",RED)]:
                    part = g.weekend.eq(flag).to_numpy()
                    ax.scatter(x[part], g.loc[part,"mean"], color=color, s=45,
                               label=f"{label} · {base[name+'_days']} ngày")
                    ax.axhline(base[name], ls="--", color=color, lw=1.2)
                ax.set_title(f"{base.n}/{base.possible} phép đo · nét đứt là trung bình đều ngày", fontsize=11)
            elif key == "influence":
                part = g[g.kind == "day"]
                ax.scatter(x, part.delta, color=BLUE, label="Bỏ ngày trên trục")
                ax.axhline(base.delta, color=RED, ls="--", label="Đủ lịch")
                ax.axhline(0, color="grey", lw=.8)
                ax.set_title(f"Số đo còn lại từ {part.n.min()} đến {part.n.max()} trên {base.n} hợp lệ", fontsize=11)
            else:
                ax.axhline(0, color="grey", lw=.8)
                for offset, method, label, color in [(-.12,"B","B · thô",BLUE),(.12,"C","C · đều ô",RED)]:
                    ax.scatter(np.arange(len(g))+offset, g[method], color=color, label=label)
                ax.set_title(f"Đủ lịch, rồi bỏ ngày trên trục · {g.cells.min()}–{g.cells.max()}"
                             f"/{g.possible_cells.iloc[0]} ô hướng × mốc", fontsize=11)
            ticks = ["Đủ"] + labels if key == "weather" else labels
            ax.set_xticks(range(len(ticks)), ticks, rotation=40, ha="right", fontsize=9)
            ax.legend(loc="center left", bbox_to_anchor=(1, .5), frameon=False)
        for ext in ("png","pdf"):
            fig.savefig(directory/f"{key}.{ext}", dpi=300,
                        metadata={"CreationDate":None, "ModDate":None} if ext=="pdf" else {})
        plt.close(fig)


def plot_lag(table, ax, top):
    g = table[table.route == "all"]
    x = g.lag_minutes
    if top:
        ax.plot(x, g.pearson, "o-", color=BLUE, label="Gộp")
        ax.plot(x, g.centered, "s-", color=RED, label="Trừ trung bình phiên")
        ax.set_ylabel("Pearson r")
        ax.set_ylim(min(0, g[["pearson","centered"]].min().min()-.1), 1.05)
        ax.set_xticks(x)
        ax.legend(frameon=False)
    else:
        ax.plot(x, g.median_abs_ci, "o-", color=BLUE)
        ax.set_ylabel("Trung vị |ΔCI|")
        ax.set_xticks(x, [f"{r.lag_minutes} phút\n{r.n}/{r.possible}" for r in g.itertuples()])
        ax.set_xlabel("Độ trễ và số cặp hợp lệ / số cặp theo lịch")


def scatter(table, scope, directory):
    ids = table.route.str.removeprefix("P_").str[:4]
    ids = ids if ids.is_unique else table.route
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.6), layout="constrained", sharey=True)
    fig.suptitle(f"{scope.label} · CI trung bình theo hướng và đèn tín hiệu", weight="bold", fontsize=16)
    for ax, variable, label in zip(axes, ["signal_count","signals_km"],
                                   ["Số đèn trên đoạn", "Mật độ đèn (đèn/km)"]):
        g = table.dropna(subset=[variable, "ci"])
        ax.scatter(g[variable], g.ci, color=BLUE, s=42)
        ax.set_title(f"{len(g)}/{len(table)} hướng · {int(g.n.sum())} phép đo CI")
        ax.margins(x=.17, y=.12)
        ax.set_xlabel(label)
        ax.grid(alpha=.16)
        for i in g.index:
            x,y = g.at[i,variable],g.at[i,"ci"]
            # Label close neighbours on opposite sides in x order.
            near = g[(g.ci-y).abs() < .05*np.ptp(g.ci.to_numpy())]
            near = near[(near[variable]-x).abs() <= .13*np.ptp(g[variable].to_numpy())]
            ordered = near.sort_values([variable,"ci"]).index.tolist()
            side = -1 if len(ordered)>1 and ordered.index(i)%2==0 else 1
            ax.annotate(ids[i], (x,y), xytext=(7*side,0), textcoords="offset points",
                        ha="left" if side==1 else "right", va="center", fontsize=9)
        ax.set_xticks([k for k in ax.get_xticks() if k>=0 and k<=ax.get_xlim()[1]])
    axes[0].set_ylabel("CI trung bình (không đơn vị)")
    fig.savefig(directory/"signals.png",dpi=300)
    fig.savefig(directory/"signals.pdf",metadata={"CreationDate":None, "ModDate":None})
    plt.close(fig)
