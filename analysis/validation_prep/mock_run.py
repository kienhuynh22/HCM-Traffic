"""Synthetic producer. Injected errors exercise scoring, not ML performance."""

from statistics import fmean
from math import sqrt

from .core import Key, Panel, Prediction, RAW, SCENARIOS, Split, Truth, require
from .csv_v1 import HEADERS, METRICS, PREDICTIONS
from .fixtures import Fixture, LATE_DAY, instant, latent
from .registry import Frozen
from .timing import FitSpy, STAGES, probe_inputs, verify_history

# Controlled errors for arithmetic checks only. Never use these as leakage evidence.
ERRORS = {"B3": (0.02, 0.09), "Ridge_ref": (0.001, 0.001),
          "Ridge_selected": (0.04, 0.05)}


def fit_mock(train: Fixture, split: Split, spy: FitSpy) -> dict[str, float]:
    """Each fake stage consumes the same fit-only rows, never the scoring block."""
    rows = {k: v for k, v in train.values.items() if k.at.date() in split.fit and v is not None}
    state = {}
    for stage in STAGES:
        days = tuple(sorted({k.at.date() for k in rows}))
        spy.record(stage, days)
        state[stage] = fmean(rows.values())
    return state


def probe(inputs: tuple[float | None, ...], prior: float) -> Prediction:
    """Positive control for availability. No target, date or latent signal here."""
    present = [x for x in inputs if x is not None]
    return Prediction(fmean(present) if present else prior, not present)


def injected_error(k: Key, model: str, delay: int) -> float:
    """Oracle intentionally reconstructs the synthetic target for metric tests."""
    sign = -1 if k.at.minute % 2 else 1
    return latent(Key(k.route, k.target)) + sign * ERRORS[model][delay == 10]


def produce(train: Fixture, source: Fixture, truth: Truth, splits: tuple[Split, ...],
            lock: Frozen) -> tuple[Panel, dict]:
    panel: Panel = {(m, s): {} for m in lock.names for s in SCENARIOS}
    trace = {}
    for split in splits:
        spy = FitSpy(split)
        state = fit_mock(train, split, spy)
        spy.check()
        for day in split.score:
            verify_history(split, day, spy.calls["mock_model"])
        h = state["mock_model"]
        for scenario, delay in SCENARIOS.items():
            for k in truth:
                if k.at.date() not in split.score:
                    continue
                inputs = probe_inputs(k, scenario, source)
                p = inputs[0]
                for m in lock.names:
                    fallback = p is None and m in ("B1_fallback", "B3")
                    if m == RAW:
                        if p is None:
                            continue
                        value = p
                    elif fallback or m == "B2":
                        value = h
                    elif m == "B1_fallback":
                        value = p
                    elif m == "MockTree":
                        panel[m, scenario][k] = probe(inputs, h)
                        continue
                    else:
                        value = injected_error(k, m, delay)
                    panel[m, scenario][k] = Prediction(value, fallback)
        trace[split.fold] = {stage: [d.isoformat() for d in days]
                             for stage, days in spy.calls.items()}
    return panel, trace


def verify_late(panel: Panel) -> int:
    keys = [k for k in panel["B3", "t_minus_5"] if k.at == instant(LATE_DAY, 5)]
    require(len(keys) == 12, "missing exception keys")
    for k in keys:
        for s in SCENARIOS:
            require(k not in panel[RAW, s], "raw late")
            for m in ("B3", "B1_fallback"):
                p = panel[m, s][k]
                require(p.fallback and p.value == panel["B2", s][k].value, "late fallback")
    return len(keys)


def export(panel: Panel, truth: Truth) -> dict[str, bytes]:
    """Separate writer-side metric calculation, including a directly pooled all."""
    lines = {name: [header] for name, header in HEADERS.items()}
    for (model, scenario), series in panel.items():
        prefix = f"{model},train_oof,{scenario},"
        for k, p in series.items():
            y = truth[k]
            if model != RAW:
                lines[PREDICTIONS].append(
                    f"{prefix}{y.fold},{k.route},{k.at.date()},{k.at:%H:%M},{k.target:%H:%M},"
                    f"{y.value},{p.value},{int(p.fallback)}")
        for f in ("1", "2", "3", "all"):
            keys = [k for k, label in truth.items() if f == "all" or str(label.fold) == f]
            errors = [abs(truth[k].value - series[k].value) for k in keys if k in series]
            for metric, value in (("MAE", fmean(errors)),
                                  ("RMSE", sqrt(fmean(e**2 for e in errors))),
                                  ("coverage", len(errors) / len(keys))):
                lines[METRICS].append(f"{prefix}{f},{metric},{value},{len(errors)}")
    return {name: ("\n".join(text) + "\n").encode() for name, text in lines.items()}
