"""Train summaries only. IQR diagnostics never enter the analytical CSV."""
from itertools import product

import numpy as np
import pandas as pd

from .quality import METRICS, MASKS, SPEED, RAIN, classify
from .schema import KEY, ROUTE


class RouteIQR:
    """Fit separately on eligible values within a training fold, if reused."""

    def fit(self, values):
        self.n = len(values)
        self.q1, self.q3 = values.quantile([.25, .75], interpolation="linear") if self.n else (np.nan, np.nan)
        self.iqr = self.q3 - self.q1
        self.state = "small" if self.n < 4 else "constant_iqr" if not self.iqr else "ok"
        self.lower = self.q1 - 1.5*self.iqr if self.state == "ok" else np.nan
        self.upper = self.q3 + 1.5*self.iqr if self.state == "ok" else np.nan
        return self

    def transform(self, values):
        if self.state != "ok":
            return pd.Series(pd.NA, index=values.index, dtype="boolean")
        return (values < self.lower) | (values > self.upper)


def outliers(raw, x, masks):
    stats, examples = [], []
    for route, rows in raw.groupby(ROUTE):
        for field, valid in [(SPEED, "valid_speed"), ("ci", "valid_ci")]:
            v = x.loc[rows.index, field]
            v = v[masks.loc[v.index, valid]]
            fit = RouteIQR().fit(v)
            flagged = fit.transform(v)
            n = int(flagged.sum()) if fit.state == "ok" else None
            stats.append({ROUTE: route, "metric": field, **vars(fit), "flagged": n,
                          "pct": 100*n/len(v) if n is not None else None})
            examples.append(raw.loc[v[flagged].index, ["observation_id", *KEY]].assign(
                metric=field, value=v[flagged]))
    return pd.DataFrame(stats), pd.concat(examples)


def grouped(groups, masks, raw):
    counts = (~masks[METRICS]).rename(columns=lambda c: c.replace("valid_", "unavailable_"))
    counts = counts.join(raw[[SPEED, "ci", "ci_raw", RAIN, "weather_code"]].eq("").add_prefix("blank_"))
    g = counts.groupby(groups, sort=True)
    table = g.sum()
    return pd.concat([g.size().rename("n"), table, g.mean().mul(100).add_suffix("_pct")], axis=1).reset_index()


def summaries(raw, x, schema, status, masks):
    reasons = classify(raw, masks)
    blanks = raw.eq("").sum()
    cols = pd.DataFrame(dict(column=blanks.index, blank=blanks.values, n=len(raw)))
    cols["pct"] = 100*cols.blank/len(raw)
    cols["group"] = cols.column.map(schema.set_index("column").group)
    cols["empty_meaning"] = "missing_or_unknown"
    cols.loc[cols.column.isin(["quality_reason_codes", "signal_reason_codes"]), "empty_meaning"] = "no_code"
    cols.loc[cols.column.isin(["paired_speed_coverage", "freeflow_speed_kmh"]), "empty_meaning"] = "structural"
    cols.loc[cols.column.isin([SPEED, "ci", RAIN, "weather_code"]), "empty_meaning"] = "see_missing_reasons"
    cols.loc[cols.column.eq("road_closure"), "empty_meaning"] = "unknown_or_missed"
    cols["blank_missed"] = raw[masks.is_missed_slot].eq("").sum().to_numpy()
    cols["blank_partial"] = raw[masks.is_partial_slot].eq("").sum().to_numpy()
    mask_table = pd.DataFrame([[k, *v, int(masks[k].sum()), len(raw), 100*masks[k].mean()]
                               for k, v in MASKS.items()],
                              columns=["mask", "formula", "purpose", "limit", "count", "n", "pct"])
    cross = masks.value_counts(subset=METRICS).reindex(
        [(*p, all(p)) for p in product([True, False], repeat=3)], fill_value=0).reset_index(name="rows")
    groups = {"route": raw[ROUTE], "day": raw.local_date, "slot": raw.time_slot,
              "day_type": raw.day_type, "raw": status.rename("collector13_status"),
              "route_slot": [raw[ROUTE], raw.time_slot], "session_slot": [raw.local_date, raw.time_slot]}
    tables = {"missing_by_"+k: grouped(v, masks, raw) for k, v in groups.items()}
    tables["quality_codes"] = grouped(raw.quality_reason_codes.replace("", "NO_CODE"), masks, raw)
    tables["exceptions"] = grouped([raw.local_date, raw.time_slot, status.rename("collector13_status")],
                                    masks, raw).query("collector13_status != 'complete'")
    tables.update(missing_by_column=cols, masks=mask_table, intersections=cross,
                  missing_reasons=reasons, missing_counts=reasons[["speed", "ci", "weather"]].melt(
                      var_name="metric", value_name="reason").value_counts().reset_index(name="rows"))
    tables["outliers"], tables["candidates"] = outliers(raw, x, masks)
    tables["distribution"] = pd.DataFrame([
        dict(metric=k, n=len(v), zero=int(v.eq(0).sum()), negative=int(v.lt(0).sum()),
             minimum=v.min(), median=v.median(), maximum=v.max())
        for k, v in [(SPEED, x.loc[masks.valid_speed, SPEED]), ("ci", x.loc[masks.valid_ci, "ci"]),
                     (RAIN, x.loc[masks.valid_weather, RAIN]), ("ci_raw", x.ci_raw.dropna())]])
    return tables
