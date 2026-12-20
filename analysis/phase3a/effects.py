"""Contrasts on observed measurements. The sampling unit is a calendar day."""
import numpy as np
import pandas as pd

from ..phase2b.scope import DAY, SLOT, ROUTE

UNITS = {"ci": "CI", "speed": "km/h"}
SEED, REPS = 42, 10_000
SEEDS = (SEED, 7, 17, 123, 2026)


def coverage(block, column):
    valid = block[block[column].notna()]
    return dict(n=len(valid), possible=len(block), days=valid[DAY].nunique(),
                routes=valid[ROUTE].nunique())


def daily_points(block, metric):
    rows = []
    for d, g in block.groupby(DAY):
        info = coverage(g, metric)
        rows.append(dict(date=d, weekend=pd.Timestamp(d).weekday() >= 5,
                         mean=g[metric].mean(), **info,
                         reason="" if info["n"] else "no observations"))
    return pd.DataFrame(rows)


def contrast(points):
    out = {}
    for flag, name in [(False, "weekday"), (True, "weekend")]:
        part = points[points.weekend == flag]
        out[name] = part["mean"].mean()
        out[name+"_days"] = part["mean"].count()
        out[name+"_n"] = part.n.sum()
        out[name+"_possible"] = part.possible.sum()
        out[name+"_row"] = ((part["mean"]*part.n).sum()/part.n.sum() if part.n.sum() else np.nan)
    delta = out["weekend"]-out["weekday"]
    base = out["weekday"]
    return dict(**out, delta=delta, row_delta=out["weekend_row"]-out["weekday_row"],
                pct=100*delta/base if base else np.nan,
                reason="empty day type" if pd.isna(delta) else ("zero weekday denominator for pct" if not base else ""))


def draw_days(days, reps=REPS, seed=SEED):
    rng = np.random.default_rng(seed)
    weekend = pd.to_datetime(days).day_of_week >= 5
    return [rng.choice(idx, size=(reps, len(idx))) for idx in
            (np.flatnonzero(~weekend), np.flatnonzero(weekend))]


def bootstrap(means, draws):
    # Same positions, including repeated dates, for all metrics.
    averages = []
    for idx in draws:
        sample = np.asarray(means, dtype=float)[idx]
        count = np.isfinite(sample).sum(axis=1)
        averages.append(np.divide(np.nansum(sample, axis=1), count,
                                  out=np.full(len(idx), np.nan), where=count > 0))
    diffs = averages[1]-averages[0]
    good = diffs[np.isfinite(diffs)]
    lo, hi = np.quantile(good, [.025, .975], method="linear") if len(good) else (np.nan, np.nan)
    return dict(low=lo, high=hi, valid_draws=len(good), draws=len(diffs),
                bootstrap_reason="" if len(good) else "no draws with both groups")


def exclusions(days):
    for d in days:
        yield "day", [d]
    for d in days:
        t = pd.Timestamp(d)
        sun = (t+pd.Timedelta(days=1)).date().isoformat()
        if t.weekday() == 5 and sun in days:
            yield "weekend", [d, sun]


def matched(df, metric, key, left, right):
    index = [DAY, ROUTE if key == SLOT else SLOT]
    wide = df.pivot(index=index, columns=key, values=metric).reindex(columns=[left, right])
    diff = (wide[left]-wide[right]).rename("diff").reset_index()
    for omit in ["all", *sorted(df[DAY].unique())]:
        g = diff[diff[DAY] != omit]
        valid = g.dropna(subset=["diff"])
        yield dict(kind="time" if key == SLOT else "direction", left=left, right=right,
                   omitted=omit, n=len(valid), possible=len(g), days=valid[DAY].nunique(),
                   routes=valid[ROUTE].nunique() if key == SLOT else (2 if len(valid) else 0),
                   delta=valid["diff"].mean(), day_equal=valid.groupby(DAY)["diff"].mean().mean(),
                   reason="" if len(valid) else "no valid pairs")


def weather(df, metric):
    data = df.dropna(subset=[metric, "rain"]).copy()
    data["wet"] = data.rain > 0
    keys = [ROUTE, SLOT]
    common = data[data.groupby(keys).wet.transform("nunique") == 2]
    cells = common.groupby(keys+["wet"])[metric].agg(["mean", "size"])
    support = len(cells)//2
    c = d = np.nan
    if support:
        means = cells["mean"].unstack()
        gaps = means[True]-means[False]
        c = gaps.mean()
        d = np.average(gaps, weights=cells["size"].unstack().sum(axis=1))

    def raw(g):
        return g.loc[g.wet, metric].mean()-g.loc[~g.wet, metric].mean()

    b = raw(common)
    out = dict(A=raw(data), B=b, C=c, D=d, cells=support,
               possible_cells=len(df[keys].drop_duplicates()), possible=len(df),
               reversal=b*c < 0 if support else np.nan,
               reason="" if support else "no common cells for B/C/D")
    for prefix, g in [("all", data), ("common", common)]:
        out[prefix+"_n"] = len(g)
        out[prefix+"_days"] = g[DAY].nunique()
        out[prefix+"_routes"] = g[ROUTE].nunique()
        for flag, name in [(True,"wet"), (False,"dry")]:
            group = g[g.wet == flag]
            out[prefix+"_"+name] = len(group)
            out[prefix+"_"+name+"_days"] = group[DAY].nunique()
    if pd.isna(out["A"]):
        out["reason"] += ", missing state for A"
    return out


def effects(df, scope, times):
    days = sorted(scope.days)
    samples = {seed:draw_days(days, seed=seed) for seed in SEEDS}
    rows = {k: [] for k in ("daily", "effects", "influence", "pairs", "weather", "seeds")}
    for metric, unit in UNITS.items():
        tag = dict(metric=metric, unit=unit)
        points = daily_points(df, metric)
        rows["daily"].extend(points.assign(**tag).to_dict("records"))
        base = contrast(points)
        for seed, draws in samples.items():
            rows["seeds"].append(dict(**tag, seed=seed, **bootstrap(points["mean"], draws)))
        rows["effects"].append(dict(**tag, route="all", **coverage(df, metric), **base,
                                    **bootstrap(points["mean"], samples[SEED])))
        for route, g in df.groupby(ROUTE):
            rows["effects"].append(dict(**tag, route=route, **coverage(g, metric),
                                        **contrast(daily_points(g, metric)), bootstrap_reason="overall only"))
        for kind, excluded in exclusions(days):
            part = df[~df[DAY].isin(excluded)]
            result = contrast(points[~points.date.isin(excluded)])
            rows["influence"].append(dict(**tag, kind=kind, omitted=" + ".join(excluded),
                                          **coverage(part, metric), **result,
                                          change=result["delta"]-base["delta"]))
        for key, a, b in [(SLOT, *times[metric]), *((ROUTE, *p) for p in scope.pairs)]:
            rows["pairs"].extend(dict(**tag, **r) for r in matched(df, metric, key, a, b))
        for day in ["all", *days]:
            rows["weather"].append(dict(**tag, omitted=day, **weather(df[df[DAY] != day], metric)))
    return {name: pd.DataFrame(data) for name, data in rows.items()}
