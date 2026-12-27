from collections import defaultdict
from dataclasses import asdict
from math import isfinite
from statistics import fmean
from validation_prep.core import RAW, SCENARIOS, Truth, require
from validation_prep.scoring import score
from .policy import ORDER, REF


def valid(value):
    return type(value) in (int, float) and 0 <= value <= 1 and isfinite(value)


def checked(rows, truth: Truth, raw=False) -> dict:
    series = {}
    for k, y, p in rows:
        require(k not in series and k in truth and truth[k].value == y, "duplicate/key/label")
        require(valid(p.value) and valid(y), "invalid prediction")
        series[k] = p
    require(raw or series.keys() == truth.keys(), "coverage")
    return series


def metrics(truth: Truth, series: dict, raw=False) -> dict:
    require(bool(truth) and all(valid(y.value) for y in truth.values())
            and all(valid(p.value) for p in series.values()), "metric domain")
    if raw and not series:
        return dict(n=0, labels=len(truth), missing=len(truth), coverage=0, fallback=0,
                    fallback_rate=None, mae=None, rmse=None, mae_day=None, daily_mae={}, route={}, slot={})
    totals = asdict(score(truth, series, partial=raw))
    for name, group in (("route", lambda k: k.route), ("slot", lambda k: k.at.strftime("%H:%M"))):
        errors = defaultdict(list)
        for k, p in series.items():
            errors[group(k)].append(abs(p.value-truth[k].value))
        totals[name] = {g: fmean(e) for g, e in errors.items()}
    return dict(**totals, labels=len(truth), missing=len(truth)-len(series),
                fallback_rate=totals["fallback"]/len(series))


def evaluate(truth: Truth, origins: tuple, panels: dict) -> dict:
    require(len(set(origins)) == len(origins), "duplicate origins")
    require(set(panels) == set(SCENARIOS) and truth.keys() <= set(origins), "scenario/keys")
    result = {}
    for s, panel in panels.items():
        require(set(panel) == set(ORDER + REF), "registry")
        result[s] = {}
        for m, preds in panel.items():
            require(preds.keys() <= set(origins) and
                    (m == RAW or len(preds) == len(origins)), "origin coverage " + m)
            for k, p in preds.items():
                require(valid(p.value), "nonfinite or invalid CI")
                expected = m in (ORDER[0], "B1_fallback") and k not in panel[RAW]
                require(p.fallback is expected, "fallback flag")
                if expected:
                    require(p.value == panel["B2_hist_mean"][k].value, "fallback value")
            rows = ((k, truth[k].value, p) for k, p in preds.items() if k in truth)
            result[s][m] = metrics(truth, checked(rows, truth, m == RAW), m == RAW)
    return result


def simulated_order(scores: dict) -> list:
    require(set(scores) == set(SCENARIOS) and all(set(ORDER) <= set(a)
            and set(a) <= set(ORDER+REF) for a in scores.values()), "candidate roster")
    for s in SCENARIOS:
        for m in ORDER:
            a = scores[s][m]
            require(a["coverage"] == 1 and valid(a["mae"]) and valid(a["rmse"]), "halt")
    primary = scores["t_minus_5"]
    return sorted(ORDER, key=lambda m: (primary[m]["mae"], primary[m]["rmse"], ORDER.index(m)))
