"""Independent scoring of in-memory panels, always anchored on external keys."""

from collections import defaultdict
from dataclasses import dataclass
from math import fsum, isfinite, sqrt
from statistics import fmean

from .core import Panel, RAW, Rejected, SCENARIOS, Series, Truth, require
from .registry import Dossier, Frozen


@dataclass(frozen=True)
class Score:
    n: int
    coverage: float
    mae: float
    rmse: float
    mae_day: float
    fallback: int
    daily_mae: dict[str, float]


def score(truth: Truth, preds: Series, partial: bool = False) -> Score:
    require(bool(truth) and bool(preds), "empty sample")
    require(preds.keys() <= truth.keys(), "unexpected key")
    require(partial or preds.keys() == truth.keys(), "incomplete coverage")
    by_day = defaultdict(list)
    errors = []
    for k, p in preds.items():
        err = abs(p.value - truth[k].value)
        require(isfinite(err) and isfinite(err * err), "nonfinite error or square")
        by_day[k.at.date()].append(err)
        errors.append(err)
    n = len(errors)
    daily = {day.isoformat(): fmean(v) for day, v in by_day.items()}
    try:
        rmse = sqrt(fsum(e * e for e in errors) / n)
    except OverflowError:
        raise Rejected("nonfinite sum of squares") from None
    return Score(n, n / len(truth), fsum(errors) / n, rmse, fmean(daily.values()),
                 sum(p.fallback for p in preds.values()), daily)


def summarize(truth: Truth, panel: Panel, names: tuple[str, ...]) -> dict[tuple, Score]:
    require(set(panel) == {(m, s) for m in names for s in SCENARIOS}, "panel groups")
    groups = {str(f): {k: y for k, y in truth.items() if y.fold == f}
              for f in {label.fold for label in truth.values()} if f > 0}
    groups["all"] = truth
    result = {}
    for (m, s), preds in panel.items():
        require(preds.keys() <= truth.keys(), "unexpected key")
        for fold, expected in groups.items():
            subset = {k: preds[k] for k in expected if k in preds}
            result[m, s, fold] = score(expected, subset, partial=m == RAW)
    return result


def rehearsal(truth: Truth, panel: Panel, lock: Frozen,
              configs: dict[str, Dossier]) -> tuple[dict, list[str]]:
    """Dry-run ordering only. Never issues an approval or reads a real source."""
    lock.check(configs)
    require(all(y.fold == 0 for y in truth.values()), "OOF not evaluation")
    scores = summarize(truth, panel, lock.names)
    priority = lock.dossier.tie_order

    def order(name: str) -> tuple:
        s = scores[name, "t_minus_5", "all"]
        return s.mae, s.rmse, priority.index(name)

    return scores, sorted(priority, key=order)


def guarded_ranking(truth: Truth, panel: Panel, lock: Frozen,
                    configs: dict[str, Dossier]) -> list[str]:
    """Integration boundary. Only a test can substitute the always-closed gate."""
    from . import registry

    lock.check(configs)
    registry.require_approval()
    return rehearsal(truth, panel, lock, configs)[1]
