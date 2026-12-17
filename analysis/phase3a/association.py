"""Exact timestamp pairing and descriptive correlations."""
import numpy as np
import pandas as pd

from ..phase2b.scope import DAY, ROUTE

LAGS = (5, 10, 15, 20, 25, 30)
STATIC = ("junction_count", "signal_count", "segment_length_m", "lanes_mean")


def corr(x, y):
    if len(x) < 2:
        return np.nan, "fewer than two pairs"
    if x.nunique() < 2 or y.nunique() < 2:
        return np.nan, "constant input"
    return float(np.corrcoef(x, y)[0, 1]), ""


def both(x, y):
    r, why = corr(x, y)
    rho, _ = corr(x.rank(method="average"), y.rank(method="average"))
    return dict(pearson=r, spearman=rho, reason=why)


def blocks(df):
    yield "all", df
    yield from df.groupby(ROUTE)


def lag_pairs(df, lag):
    keys = [DAY, ROUTE, "scheduled_at"]
    left = df[keys+["ci"]]
    right = left.rename(columns={"ci":"later"})
    right["scheduled_at"] = right.scheduled_at-pd.Timedelta(minutes=lag)
    return left.merge(right, on=keys, validate="one_to_one")


def lag_summary(pairs, lag):
    pairs = pairs.copy()
    valid = pairs.dropna(subset=["ci", "later"])
    groups = valid.groupby([DAY, ROUTE])[["ci", "later"]]
    deviations = valid[["ci", "later"]]-groups.transform("mean")
    # A constant session can otherwise acquire tiny residuals from float summation.
    pairs[["x", "y"]] = deviations.mask(groups.transform("nunique").eq(1), 0.)
    for route, block in blocks(pairs):
        g = block.dropna(subset=["ci", "later"])
        r, why = corr(g.ci, g.later)
        within, reason = corr(g.x, g.y)
        sizes = g.groupby([DAY, ROUTE]).size()
        varying = g.groupby([DAY, ROUTE])[["ci", "later"]].nunique().gt(1)
        yield dict(route=route, lag_minutes=lag, n=len(g), possible=len(block),
                   sessions=len(sizes), singletons=int((sizes == 1).sum()),
                   varying_both=int(varying.all(axis=1).sum()),
                   days=g[DAY].nunique(), routes=g[ROUTE].nunique(), pearson=r, reason=why,
                   centered=within, centered_reason=reason, median_abs_ci=(g.ci-g.later).abs().median())


def lags(df):
    for lag in LAGS:
        yield from lag_summary(lag_pairs(df, lag), lag)


def common_targets(df):
    keys = [DAY, ROUTE, "scheduled_at"]
    target = df[keys+["ci"]].rename(columns={"ci":"later"})
    for lag in (20,25):
        history = df[keys+["ci"]].rename(columns={"ci":f"lag{lag}"})
        history["scheduled_at"] += pd.Timedelta(minutes=lag)
        target = target.merge(history, on=keys, validate="one_to_one")
    return target


def common_lags(df):
    target = common_targets(df)
    shared = target.dropna(subset=["later","lag20","lag25"])
    rows, composition = [], []
    for lag in (20,25):
        original = lag_pairs(df, lag).dropna(subset=["ci","later"])
        g = shared.assign(ci=shared[f"lag{lag}"])
        row = next(lag_summary(g, lag))
        row.update(possible=len(target), original_n=len(original),
                   retained_pct=100*len(g)/len(original) if len(original) else np.nan)
        rows.append(row)
        for col in [DAY, ROUTE]:
            before, after = original[col].value_counts(), g[col].value_counts()
            for key in sorted(df[col].unique()):
                n, k = int(before.get(key,0)), int(after.get(key,0))
                composition.append(dict(lag_minutes=lag, group=col, value=key, original_n=n, n=k,
                                        retained_pct=100*k/n if n else np.nan,
                                        original_share=n/len(original) if len(original) else np.nan,
                                        common_share=k/len(g) if len(g) else np.nan))
    return pd.DataFrame(rows), pd.DataFrame(composition)


def associations(df):
    for route, block in blocks(df):
        for x, y in [("ci", "speed"), ("ci", "rain"), ("speed", "rain"), ("ci", "minutes")]:
            g = block.dropna(subset=[x,y])
            yield dict(route=route, x=x, y=y, n=len(g), possible=len(block), days=g[DAY].nunique(),
                       routes=g[ROUTE].nunique(), **both(g[x], g[y]))


def infrastructure(df):
    rows, correlations = [], []
    for route, g in df.groupby(ROUTE):
        row = dict(route=route, ci=g.ci.mean(), n=g.ci.count(), possible=len(g),
                   days=g.loc[g.ci.notna(), DAY].nunique(), reason="" if g.ci.count() else "no CI")
        for name in (*STATIC, "road_name"):
            values = g[name] if name in g else pd.Series(dtype=float)
            status = ("absent" if name not in g else "missing" if values.count() == 0 else
                      "varies" if values.nunique() > 1 else "incomplete" if values.isna().any() else "fixed")
            row[name+"_status"] = status
            row[name] = values.iloc[0] if status == "fixed" else np.nan
        length = row["segment_length_m"]
        valid = np.isfinite(length) and length > 0 and np.isfinite(row["signal_count"])
        row["signals_km"] = 1000*row["signal_count"]/length if valid else np.nan
        row["signals_km_status"] = "derived" if valid else "invalid length or count"
        rows.append(row)
    table = pd.DataFrame(rows)
    for name in (*STATIC, "signals_km"):
        g = table.dropna(subset=["ci",name])
        used = df[df[ROUTE].isin(g.route) & df.ci.notna()]
        correlations.append(dict(variable=name, n=len(g), possible=len(table), routes=len(g),
                                 roads=g.road_name.nunique(), measurements=int(g.n.sum()), days=used[DAY].nunique(), **both(g.ci, g[name])))
    return table, pd.DataFrame(correlations)


def omit_groups(table):
    rows = []
    for variable in ("signal_count","signals_km"):
        sample = table.dropna(subset=[variable,"ci","road_name"])
        for column in ("route","road_name"):
            for omitted in sorted(sample[column].unique()):
                g = sample[sample[column] != omitted]
                rows.append(dict(variable=variable, group=column, omitted=omitted,
                                 n=len(g), roads=g.road_name.nunique(), measurements=int(g.n.sum()),
                                 **both(g.ci, g[variable])))
    return pd.DataFrame(rows, columns=["variable","group","omitted","n","roads","measurements",
                                       "pearson","spearman","reason"])


def summarize_omissions(detail, full):
    rows = []
    for (name, group), g in detail.groupby(["variable","group"]):
        for method in ("pearson","spearman"):
            base = full.loc[full.variable == name, method].item()
            changes = (g[method]-base).abs()
            impact = g.loc[changes == changes.max(),"omitted"]
            rows.append(dict(variable=name, group=group, method=method, base=base,
                             min_n=g.n.min(), max_n=g.n.max(), low=g[method].min(), high=g[method].max(),
                             flips=int((g[method]*base < 0).sum()), undefined=g[method].isna().sum(),
                             largest_change=changes.max(), omitted=", ".join(impact)))
    return pd.DataFrame(rows)
