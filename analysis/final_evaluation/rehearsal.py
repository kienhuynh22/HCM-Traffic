"""Synthetic end-to-end execution only. No production partition or registry path."""
import sqlite3
from contextlib import closing
from datetime import timedelta

from validation_prep.core import SCENARIOS, Prediction, Key, canonical, digest, require
from validation_prep.fixtures import DAYS, ROUTES, instant, latent
from validation_runner.data_adapter import Observation, Source, VERSION, labels
from validation_runner.evaluation import checked, metrics
from validation_runner.policy import QA, safe
from .refit import WINNER, PIN, grid, design, fit, combine, save_bundle, verify_bundle

ROOT = QA / "phase4_synthetic"
FUTURE = tuple(DAYS[-1]+timedelta(days=i) for i in range(1, 5))
SCOPE = "SYNTHETIC_ONLY/2031/final"
METHOD = digest(canonical([SCOPE, PIN]))


def generate(days):
    require(days in (DAYS[:14], DAYS[14:], FUTURE), "synthetic dates")
    keys = (Key(r, instant(d, 5*i)) for d in days for r in ROUTES for i in range(37))
    return Source(VERSION, days, tuple(
        Observation(k, None if i % 47 == 0 else latent(k), None if i % 11 == 0 else 0.2, None)
        for i, k in enumerate(keys)))


def identity(src):
    return digest(canonical([[r.key.route, r.key.at.isoformat(), r.ci, r.rain] for r in src.rows]))


def score_panel(truth, panel):
    require(set(panel) == {WINNER}, "no reselection")
    series = checked(((k, truth[k].value, p) for k, p in panel[WINNER].items() if k in truth), truth)
    return metrics(truth, series)


def execute(api, folder, grant, trusted):
    require(folder.parent == ROOT and folder.name.startswith("fixture_"), "fixture directory")
    safe(folder, ROOT)
    require(bool(grant) and digest(canonical(grant)) == trusted and grant["scope"] == SCOPE
            and grant["authorized"] is True and grant["method"] == METHOD, "authorization")
    db = safe(folder / "fixture.sqlite", ROOT)
    for suffix in ("-wal", "-journal", "-shm"):
        safe(folder / ("fixture.sqlite"+suffix), ROOT)
    with closing(sqlite3.connect(db)) as con:
        with con:
            con.execute("BEGIN IMMEDIATE")
            con.execute("CREATE TABLE IF NOT EXISTS runs(trial TEXT PRIMARY KEY, result TEXT)")
            con.execute("INSERT INTO runs VALUES (?, NULL)", (SCOPE,))
        src = combine(generate(DAYS[:14]), generate(DAYS[14:]))
        require(identity(src) == grant["training"], "training digest")
        fitted = fit(api, src)
        bundle = folder / "bundle"
        pin = save_bundle(bundle, fitted, grant["training"], METHOD, {"fixture": True})
        verify_bundle(bundle, pin)
        models, history, counts = fitted
        ev = generate(FUTURE)
        require(identity(ev) == grant["evaluation"] and min(ev.days) > max(src.days), "isolation")
        keys = grid(ev, FUTURE)
        predictions = {}
        for s, delay in SCENARIOS.items():
            x = design(api[0], ev, keys, history, delay)
            preds = {k: Prediction(float(p), False)
                     for k, p in zip(keys, models[s].predict(x).clip(0, 1), strict=True)}
            require(preds.keys() == set(keys) and all(0 <= p.value <= 1 for p in preds.values()),
                    "forecast grid")
            predictions[s] = {WINNER: preds}
        truth = labels(ev, keys)
        report = dict(scope=SCOPE, winner=WINNER, counts=counts, origins=len(keys),
                      scores={s: score_panel(truth, panel) for s, panel in predictions.items()})
        blob = canonical(report)
        with (folder / "fixture.json").open("xb") as f:
            f.write(blob)
        with con:
            con.execute("UPDATE runs SET result=? WHERE trial=? AND result IS NULL",
                        (digest(blob), SCOPE))
        return report, fitted, pin
