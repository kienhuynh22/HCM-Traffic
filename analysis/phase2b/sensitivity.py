"""Descriptive contrasts only, evaluated independently for each masked metric."""
from math import ceil

import numpy as np
import pandas as pd

from .scope import DAY, ROUTE, SLOT

TYPE = "day_type"
SESSION = [DAY, ROUTE]


def peaks(series, high):
    """All tied slots. Never round measurements to decide ties."""
    target = series.max() if high else series.min()
    return ", ".join(series.index[series.eq(target)].astype(str))


def percentage(n, d):
    return 100*n/d if d else np.nan


def completeness(data, scope, metric, unit):
    slots = len(scope.slots)
    high = metric == "ci"
    sessions = data.groupby([*SESSION, TYPE]).value.agg(scheduled="size", valid="count", mean="mean").reset_index()
    sessions["missing"] = slots-sessions.valid
    sessions["valid_pct"] = sessions.valid*100/slots
    sessions["retained"] = sessions.valid.eq(slots)
    frequencies = sessions.valid.value_counts().reindex(range(slots+1), fill_value=0)
    exact = frequencies.rename_axis("valid_slots").reset_index(name="sessions")
    exact["session_pct"] = exact.sessions*100/len(sessions)
    exact["scheduled_slots"] = slots
    x = data.join(sessions.set_index(SESSION)[["valid","retained"]].rename(columns={"valid":"observed"}),
                  on=SESSION, validate="many_to_one")
    rows = []
    for kind, key in [("overall", None), ("route", ROUTE), ("date", DAY), ("type", TYPE)]:
        for name, part in (x.groupby(key) if key else [("all", x)]):
            kept = part[part.retained]
            n, k = part.value.count(), kept.value.count()
            rows.append(dict(group=kind, category=name, sessions=len(part)//slots, kept_sessions=len(kept)//slots,
                             kept_session_pct=percentage(len(kept), len(part)), valid=n, kept_valid=k,
                             removed_pct=percentage(n-k, n), mean=part.value.mean(), kept_mean=kept.value.mean()))
    composition = []
    for kind, key in [("overall", None), ("route", ROUTE), ("type", TYPE), ("slot", SLOT)]:
        for name, part in (x.groupby(key) if key else [("all", x)]):
            for kept in (True, False):
                block = part[part.retained.eq(kept)]
                v = block.value.dropna()
                composition.append(dict(group=kind, category=name, retained=kept, scheduled=len(block),
                                        valid=len(v), valid_pct=percentage(len(v), len(block)),
                                        share_of_valid_pct=percentage(len(v), x.loc[x.retained.eq(kept),"value"].count()),
                                        days_valid=block.loc[block.value.notna(), DAY].nunique(),
                                        mean=v.mean(), median=v.median(), iqr=v.quantile(.75)-v.quantile(.25)))
    thresholds, ranks = [], []
    original = x.groupby(ROUTE).value.mean().rank(method="min", ascending=not high)
    for label, minimum in [("any", 1)]+[(f"{pct}%", ceil(pct*slots/100)) for pct in [80,90,95,100]]:
        chosen = x[x.observed.ge(minimum)]
        v = chosen.value.dropna()
        profile = chosen.groupby(SLOT).value.agg(["mean","count"])
        route = chosen.groupby(ROUTE).value.agg(["mean","count"]).reindex(scope.routes)
        order = route["mean"].rank(method="min", ascending=not high)
        ranks.append(route.rename(columns={"count":"valid"}).assign(
            threshold=label, rank=order, original_rank=original, rank_change=order-original).reset_index())
        thresholds.append(dict(threshold=label, minimum=minimum, sessions=len(chosen)//slots,
                               total_sessions=len(sessions), routes=chosen[ROUTE].nunique(), days=chosen[DAY].nunique(),
                               valid=len(v), scheduled=len(chosen), retained_pct=percentage(len(v), x.value.count()),
                               mean=v.mean(), peak=peaks(profile["mean"], high), min_slot_n=profile["count"].min(),
                               max_slot_n=profile["count"].max(), changed_rank=int((order-original).abs().gt(0).sum()),
                               dropped_routes=int((order.isna() & original.notna()).sum())))
    daily = data.groupby([DAY, SLOT]).value.agg(["mean","count"]).reset_index()
    daily["is_peak"] = daily["mean"].eq(daily.groupby(DAY)["mean"].transform("max" if high else "min"))
    return {name: table.assign(metric=metric, unit=unit) for name, table in {
        "sessions":sessions, "frequency":exact, "retention":pd.DataFrame(rows),
        "composition":pd.DataFrame(composition), "thresholds":pd.DataFrame(thresholds),
        "threshold_ranks":pd.concat(ranks, ignore_index=True), "daily_peaks":daily}.items()}


def weather_contrasts(cells, scope, metric, unit):
    """A/B use state-specific counts. C/D use common weights on the same support."""
    keys = [ROUTE, SLOT]
    grid = pd.MultiIndex.from_product([scope.routes, scope.slots], names=keys)
    wide = pd.DataFrame(index=grid)
    for state in ("wet","dry"):
        part = cells[cells.rain.eq(state)].set_index(keys)
        for col in ("valid", "days_valid", "mean"):
            v = part[col].reindex(grid)
            wide[state+"_"+col] = v if col == "mean" else v.fillna(0).astype(int)
    wide["gap"] = wide.wet_mean-wide.dry_mean
    wide["minimum_days"] = wide[["wet_days_valid","dry_days_valid"]].min(axis=1)
    wide["common_weight"] = (wide.wet_valid+wide.dry_valid).where(wide.minimum_days.gt(0), 0)
    rows = []
    for minimum in (1,2):
        match = wide[wide.minimum_days.ge(minimum)]
        for method in ("A","B","C","D"):
            if minimum == 2 and method == "A":
                continue
            sample = wide if method == "A" else match
            row = dict(method=method, min_days=minimum if method != "A" else 0,
                       cells=len(sample), supported=len(match), total_cells=len(wide))
            for state in ("wet","dry"):
                counts = sample[state+"_valid"]
                weights = {"A":counts, "B":counts, "C":pd.Series(1, index=sample.index),
                           "D":sample.common_weight}[method]
                row[state+"_n"] = counts.sum()
                row[state+"_mean"] = ((sample[state+"_mean"]*weights).sum()/weights.sum()
                                      if weights.sum() else np.nan)
            row["difference"] = row["wet_mean"]-row["dry_mean"]
            for label, mask in [("positive", match.gap.gt(1e-12)), ("negative", match.gap.lt(-1e-12)),
                                ("zero", match.gap.abs().le(1e-12))]:
                row[label+"_pct"] = percentage(mask.sum(), len(match))
            rows.append(row)
    freq = wide.groupby(["wet_days_valid","dry_days_valid"]).size().reset_index(name="cells")
    return {k: v.assign(metric=metric,unit=unit) for k,v in {
        "weather_support":wide.reset_index(), "weather_days":freq, "weather_contrasts":pd.DataFrame(rows)}.items()}


def outlier_methods(data, metric, unit):
    """Compare three quantile conventions without altering the published measurements."""
    high = metric == "ci"
    rows = []
    for method in ("original","linear","lower","higher"):
        grouped = data.groupby(ROUTE).value
        limits = grouped.quantile([.25,.75], interpolation="linear" if method=="original" else method).unstack()
        a, b = limits[.25], limits[.75]
        spread = b-a
        low, upper = a-1.5*spread, b+1.5*spread
        eligible = spread.gt(0) & grouped.count().ge(4)
        outside = (data.value.lt(data[ROUTE].map(low)) | data.value.gt(data[ROUTE].map(upper)))
        drop = outside & data[ROUTE].map(eligible) & (method != "original")
        x = data.assign(value=data.value.mask(drop))
        stats = x.groupby(ROUTE).value.agg(valid="count",mean="mean",median="median")
        stats["rank"] = stats["mean"].rank(method="min",ascending=not high)
        stats["peak"] = x.groupby([ROUTE,SLOT]).value.mean().unstack().apply(lambda r: peaks(r,high),axis=1)
        stats["overall_peak"] = peaks(x.groupby(SLOT).value.mean(),high)
        rows.append(stats.assign(method=method, q1=a,q3=b,iqr=spread,lower=low,upper=upper,
                                 removed=grouped.count()-stats.valid, eligible=eligible).reset_index())
    return pd.concat(rows, ignore_index=True).assign(metric=metric,unit=unit)
