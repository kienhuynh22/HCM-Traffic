"""Scope-independent, in-memory descriptive statistics. No file access."""
import numpy as np
import pandas as pd

from ..phase2a.diagnostics import RouteIQR
from ..phase2a.quality import SPEED, RAIN
from .sensitivity import completeness, weather_contrasts, outlier_methods
from .scope import DAY, SLOT, ROUTE, WINDOW, validate_grid

METRICS = (("ci", "valid_ci", "CI"), (SPEED, "valid_speed", "km/h"))
TYPE = "day_type"


def summarize(data, groups, metric, unit, level):
    """value already masked. Every scheduled row remains in the denominator."""
    group = data.groupby(groups or ["all_rows"], sort=True, observed=True)
    stats = group.agg(scheduled=("value", "size"), valid=("value", "count"),
                      days_scheduled=(DAY, "nunique"), days_valid=("contributor", "nunique"),
                      mean=("value", "mean"), median=("value", "median"), sd=("value", "std"))
    stats["q1"] = group.value.quantile(.25)
    stats["q3"] = group.value.quantile(.75)
    stats["valid_pct"] = stats.valid*100/stats.scheduled
    stats["day_equal_mean"] = (data.groupby([*groups, DAY] if groups else ["all_rows", DAY])
                               .value.mean().groupby(level=list(range(max(len(groups), 1)))).mean())
    return stats.reset_index(drop=not groups).assign(metric=metric, unit=unit, level=level)


def values(df, v):
    return df.assign(value=v, contributor=df[DAY].where(v.notna()), all_rows=1)


def common_rows(data, slots):
    block = data[data[SLOT].isin(slots)]
    return block[block.groupby([DAY, ROUTE]).value.transform("count").eq(len(slots))]


def rain_groups(data, metric, unit, groups):
    eligible = data[data.valid_weather].copy()
    eligible["rain"] = np.where(eligible[RAIN].gt(0), "wet", "dry")
    keys = groups + ["rain"]
    stats = summarize(eligible, keys, metric, unit, "rain_cell" if groups else "rain")
    stats["base_keys"] = len(data) if not groups else stats.join(
        data.groupby(groups).size().rename("size_before_weather"), on=groups)["size_before_weather"]
    windows = eligible[eligible.value.notna()].drop_duplicates([*keys, *WINDOW])
    counts = windows.groupby(keys).size().rename("time_windows")
    stats = stats.join(counts, on=keys)
    stats["time_windows"] = stats.time_windows.fillna(0).astype(int)
    return stats


def weather_audit(df):
    wet = df[df.valid_weather]
    by_time = wet.groupby(WINDOW)
    sizes = by_time.size()
    station = wet.groupby([ROUTE, *WINDOW])
    return dict(rows=len(wet), days=wet[DAY].nunique(), windows=len(sizes),
                multi_route=int(by_time[ROUTE].nunique().gt(1).sum()),
                multi_slot=int(by_time[SLOT].nunique().gt(1).sum()),
                route_windows=station.ngroups, repeated=int(station.size().gt(1).sum()),
                inconsistent=int(station[RAIN].nunique().gt(1).sum()),
                mixed=int(by_time[RAIN].min().eq(0).mul(by_time[RAIN].max().gt(0)).sum()),
                seconds=sorted((wet[WINDOW[1]]-wet[WINDOW[0]]).dt.total_seconds().unique().tolist()))


def ranked(stats):
    return stats.assign(rank_high=stats["mean"].rank(ascending=False, method="min"),
                        rank_low=stats["mean"].rank(method="min"))


def paired(data, scope, metric, unit):
    rows = []
    for a, b in scope.pairs:
        p = data[data[ROUTE].isin([a, b])].pivot(index=[DAY, SLOT], columns=ROUTE, values="value")
        both = p.dropna(subset=[a, b])
        gap = p[a]-p[b]
        x = values(p.reset_index()[[DAY, SLOT]], gap.reset_index(drop=True))
        rows.append(summarize(x, [], metric, unit, "paired_a_minus_b").assign(
            a=a, b=b, mean_a=both[a].mean(), mean_b=both[b].mean()))
    return rows


def sensitivity(data, metric, unit, scope):
    main = summarize(data, [SLOT], metric, unit, "slot").dropna(subset=["mean"])
    extrema = [] if main.empty else list(dict.fromkeys([
        main.loc[main["mean"].idxmax(), SLOT], main.loc[main["mean"].idxmin(), SLOT]]))
    no_open = data[data[SLOT] != scope.slots[0]]
    cases = {"main": data, "without_open": no_open,
             "common_all": common_rows(data, scope.slots),
             "common_extremes": common_rows(data, extrema)}
    stats, profiles, ranks = [], [], []
    for case, block in cases.items():
        if block.empty:
            stats.append(dict(metric=metric, unit=unit, level="scenario", scenario=case, scheduled=0,
                              valid=0, days_valid=0, days_scheduled=0, lost=len(data),
                              lost_valid=data.value.count(), status="insufficient"))
            continue
        row = summarize(block, [], metric, unit, "scenario").iloc[0].to_dict()
        slots = summarize(block, [SLOT], metric, unit, "slot")
        profiles.append(slots.assign(scenario=case))
        ranks.append(ranked(summarize(block, [ROUTE], metric, unit, "route")).assign(scenario=case))
        row.update(scenario=case, lost=len(data)-len(block), lost_valid=data.value.count()-row["valid"],
                   status="insufficient")
        available = slots.dropna(subset=["mean"])
        if not available.empty:
            high = available.loc[available["mean"].idxmax()]
            low = available.loc[available["mean"].idxmin()]
            row.update(high_slot=high[SLOT], high_mean=high["mean"], high_n=high.valid,
                       low_slot=low[SLOT], low_mean=low["mean"], low_n=low.valid,
                       spread=high["mean"]-low["mean"], status="ok")
            indexed = slots.set_index(SLOT)["mean"]
            if len(extrema) == 2 and set(extrema) <= set(indexed.index):
                row["original_contrast"] = indexed[extrema[0]]-indexed[extrema[1]]
        if case == "common_extremes":
            row["pairs_available"] = len(scope.days)*len(scope.routes)
            row["paired_slots"] = len(extrema)
        stats.append(row)
    return pd.DataFrame(stats), pd.concat(profiles), pd.concat(ranks)


def iqr_comparison(data, metric, unit):
    flagged = pd.Series(False, index=data.index)
    limits = []
    for route, part in data.groupby(ROUTE):
        v = part.value.dropna()
        fit = RouteIQR().fit(v)
        flagged.loc[v.index] = fit.transform(v).fillna(False)
        limits.append({ROUTE: route, **vars(fit)})
    trimmed = values(data, data.value.mask(flagged))
    before = ranked(summarize(data, [ROUTE], metric, unit, "route"))
    after = ranked(summarize(trimmed, [ROUTE], metric, unit, "route")).set_index(ROUTE)
    return before.join(after[["valid", "mean", "median", "valid_pct", "days_valid", "rank_high", "rank_low"]]
                       .add_prefix("after_"), on=ROUTE).merge(
        pd.DataFrame(limits).drop(columns=["q1","q3"]), on=ROUTE, validate="one_to_one")


def compute_eda(df, scope):
    validate_grid(df, scope)
    buckets = {}

    def add(name, table):
        buckets.setdefault(name, []).append(table)

    example = df[df.valid_speed & df.valid_ci].sort_values([DAY, ROUTE]).head(1)
    for metric, flag, unit in METRICS:
        data = values(df, df[metric].astype(float).where(df[flag]))
        for name, group in [("overall", []), ("daily", [DAY, TYPE]), ("slot", [SLOT]),
                            ("route", [ROUTE]), ("route_slot", [ROUTE, SLOT]),
                            ("route_day", [ROUTE, DAY, TYPE]), ("by_type", [TYPE]),
                            ("route_type", [ROUTE, TYPE])]:
            table = summarize(data, group, metric, unit, name)
            add(name, ranked(table) if name == "route" else table)
        if not example.empty:
            match = data[DAY].eq(example.iloc[0][DAY]) & data[ROUTE].eq(example.iloc[0][ROUTE])
            add("example", summarize(data[match], [DAY, ROUTE], metric, unit, "example"))
        for table in paired(data, scope, metric, unit):
            add("paired", table)
        add("rain", rain_groups(data, metric, unit, []))
        cells = rain_groups(data, metric, unit, [ROUTE, SLOT])
        add("rain_cells", cells)
        for key, table in completeness(data, scope, metric, unit).items():
            add(key, table)
        for key, table in weather_contrasts(cells, scope, metric, unit).items():
            add(key, table)
        add("quantiles", outlier_methods(data, metric, unit))
        add("iqr", iqr_comparison(data, metric, unit))
        for name, table in zip(("sensitivity", "scenario_slots", "scenario_routes"),
                               sensitivity(data, metric, unit, scope), strict=True):
            add(name, table)
    tables = {k: pd.concat(v, ignore_index=True) for k, v in buckets.items()}
    for k in ("by_type", "route_type"):
        block = tables[k]
        keys = ["metric"] + ([ROUTE] if k == "route_type" else [])
        wide = block.pivot(index=keys, columns=TYPE, values="day_equal_mean").reindex(columns=["weekday","weekend"])
        tables[k] = block.join((wide.weekend-wide.weekday).rename("weekend_minus_weekday"), on=keys)
    cells = tables["rain_cells"]
    idx = ["metric", ROUTE, SLOT]
    wide = cells.pivot(index=idx, columns="rain", values="mean").reindex(columns=["wet", "dry"])
    tables["rain_cells"] = cells.join((wide.wet-wide.dry).rename("wet_minus_dry"), on=idx)
    comparison = tables["rain"].copy()
    rain_means = comparison.pivot(index="metric", columns="rain", values="mean").reindex(columns=["wet", "dry"])
    comparison["raw_gap"] = comparison.metric.map(rain_means.wet-rain_means.dry)
    supported = tables["rain_cells"].dropna(subset=["wet_minus_dry"])
    matches = supported.groupby(["metric", "rain"]).agg(
        matched_mean=("mean", "mean"), cells=("mean", "count"),
        matched_valid=("valid", "sum"), matched_scheduled=("scheduled", "sum"),
        matched_gap=("wet_minus_dry", "mean"))
    tables["rain"] = comparison.join(matches, on=["metric", "rain"])
    for table in tables.values():
        if ROUTE in table:
            table["direction"] = table[ROUTE].map(scope.routes)
        table.insert(0, "scope_id", scope.scope_id)
    tables["dashboard"] = pd.concat([tables[k] for k in ("overall","route","daily","slot","example")
                                     if k in tables], ignore_index=True)
    return dict(tables=tables, weather=weather_audit(df), days=df[DAY].nunique(), rows=len(df),
                types=df.groupby(TYPE)[DAY].nunique().to_dict())
