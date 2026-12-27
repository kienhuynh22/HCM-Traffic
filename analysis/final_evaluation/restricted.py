"""One independent test. No CLI overrides or input discovery."""
import json
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import date, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

from validation_prep.core import Key, Prediction, SCENARIOS, canonical, digest, require
from validation_runner import inputs, model_adapter as ma
from validation_runner.analytical import parse, schema
from validation_runner.data_adapter import Observation, Source, labels
from validation_runner.evaluation import checked, metrics, valid
from validation_runner.policy import QA, ROOT, CODE, fixture, fingerprint, safe
from validation_runner.run_registry import Registry
from . import refit as f

DATES = tuple(date(2026, 12, 10)+timedelta(days=i) for i in range(4))
PARTITION = "restricted/test"
STUDY = "DS111/main12/test"
METHODS = (f.WINNER,) + f.REFS


class TestRegistry(Registry):
    trial = STUDY
    flags = {"scope": PARTITION}

    def __init__(self, grant):
        self.db = safe(QA / "ds111_final.sqlite", QA)
        for suffix in ("-journal", "-wal", "-shm"):
            safe(Path(str(self.db)+suffix), QA)
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=rw", uri=True)) as c:
            require(c.execute("PRAGMA integrity_check").fetchone() == ("ok",)
                    and c.execute("PRAGMA user_version").fetchone() == (401,)
                    and not c.execute("SELECT 1 FROM events WHERE trial=?", (STUDY,)).fetchone(),
                    "registry or prior execution")
        self.meta = dict(run_id=grant["run_id"], grant_digest=digest(canonical(grant)),
                         bundle=grant["bundle"], runner=grant["runner"], policy=f.SCOPE)
        self.phase = None
        self._record("CREATED")


def decode_partition(blobs, routes):
    from phase2a.schema import frame
    raw, cal, ex = (frame(blobs[n]) for n in inputs.FILES)
    require(cal.local_date.tolist() == list(map(str, DATES)) and cal.split.eq("test").all()
            and cal.status.eq("captured").all() and cal.expected.eq("444").all()
            and cal.exported.eq("444").all(), "test calendar")
    table = inputs.analytical(raw, routes, ex, DATES)
    fields = schema()
    require(set(table) == set(fields) and len(table.columns) == 90, "schema")
    static = routes.set_index("segment_direction_id")
    observations = {}
    for row in table.to_dict("records"):
        r = {k: parse(row[k], kind) for k, kind in fields.items()}
        key = Key(r["segment_direction_id"], datetime.fromisoformat(r["scheduled_at"]))
        cols = ["road_type", "lanes_mean", "junction_count", "signal_count", "segment_length_m"]
        require(key not in observations and r["registry_version"] == "main13_20261117_869a0f5a"
                and all(row[k] == static.at[key.route, k] for k in inputs.STATIC[1:]), "identity")
        ci = r["ci"] if r["valid_ci"] else None
        rain = r["precipitation_mm"] if r["valid_weather"] else None
        code = r["weather_code"] if r["valid_weather"] else None
        require((not r["valid_ci"] or valid(ci)) and
                (not r["valid_weather"] or (rain is not None and rain >= 0 and code is not None)),
                "domain")
        observations[key] = Observation(key, ci, rain, None, tuple(r[k] for k in cols), code)
    # The design matrix requires day, route, time order.
    ordered = sorted(observations, key=lambda k: (k.at.date(), k.route, k.at))
    return Source(f.VERSION, DATES, tuple(observations[k] for k in ordered))


def predict(api, src, keys, record, objects):
    history = objects["history"]
    require(max(history.local_date) < str(min(src.days)), "history overlap")
    panels = {}
    for s, delay in SCENARIOS.items():
        x = f.design(api[0], src, keys, history, delay)
        alpha = record["counts"]["hybrid"][s]["alpha"]
        require(0 <= alpha <= 1 and list(x) == record["features"] and x.index.is_unique, "design")
        values = objects[s].predict(x).clip(0, 1)
        panel = {m: {} for m in METHODS}
        for k, y, p, h in zip(keys, values, x.ci_last_avail, x.hist_ci_route_slot_mean, strict=True):
            day_type = "weekend" if k.at.weekday() >= 5 else "weekday"
            lookup = "|".join((k.route, k.target.strftime("%H:%M"), day_type))
            require(record["counts"]["frozen_h"][lookup] == h, "frozen history")
            missing = bool(ma.pd.isna(p))
            panel[f.WINNER][k] = Prediction(float(y), False)
            panel["B3_hybrid"][k] = Prediction(h if missing else h+alpha*(p-h), missing)
            panel["B1_fallback"][k] = Prediction(h if missing else p, missing)
            panel["B2_hist_mean"][k] = Prediction(h, False)
        panels[s] = panel
    return panels


def evaluate(keys, truth, panels):
    require(set(panels) == set(SCENARIOS) and len(keys) == len(set(keys))
            and truth and truth.keys() <= set(keys), "scenario/keys")
    scores = {}
    for s, panel in panels.items():
        require(set(panel) == set(METHODS), "fixed references")
        scores[s] = {}
        for m, series in panel.items():
            require(series.keys() == set(keys) and all(valid(p.value) for p in series.values()),
                    "coverage")
            for k, p in series.items():
                expected = m in ("B1_fallback", "B3_hybrid") and panel["B1_fallback"][k].fallback
                require(p.fallback is expected and
                        (not expected or p.value == panel["B2_hist_mean"][k].value), "fallback")
            subset = checked(((k, y.value, series[k]) for k, y in truth.items()), truth)
            scores[s][m] = metrics(truth, subset)
    gains = {s: {m: 100*(r[m]["mae"]-r[f.WINNER]["mae"])/r[m]["mae"]
                 if r[m]["mae"] else None for m in f.REFS} for s, r in scores.items()}
    return dict(winner=f.WINNER, primary="t_minus_5", sensitivity="t_minus_10",
                scores=scores, improvement_pct=gains, valid=len(truth), origins=len(keys))


def execute():
    from phase2a.schema import PIN as source_pin
    from validation_runner.cli import configure
    configure()

    def read(path):
        return json.loads(safe(path, QA).read_bytes())

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()

    pins = read(QA / "operator/final_test_pins.json")
    grant = read(QA / "final_test_grant.json")
    require(grant["authorized"] is True and grant["scope"] == PARTITION
            and grant["study"] == STUDY and grant["policy"] == f.SCOPE
            and grant["method"] == f.PIN and grant["run_id"]
            and pins["grant_sha256"] == digest(canonical(grant))
            and pins["bundle"] == grant["bundle"]
            and grant["runner"] == git("rev-parse", "HEAD")
            and not git("status", "--porcelain", "--", "analysis"), "test authorization")
    doc = read(f.PREP / "FINAL_MODEL_FREEZE.json")
    require(fingerprint(doc) == doc["fingerprint"] == f.PIN and
            sys.version.split()[0] == doc["python"] and
            all(version(n) == v for n, v in doc["dependencies"].items()), "method/runtime")
    manifest = grant["manifest"]
    files = manifest["files"]
    require(manifest["source_pin"] == source_pin and manifest["source"] == "20261213_main12_v1"
            and manifest["partition"] == PARTITION and set(files) == set(inputs.FILES)
            and all(re.fullmatch("[a-f0-9]{64}", h) for h in files.values()), "manifest")
    stamp = read(f.OUTPUT / "verified.json")
    require(stamp["parity"] is True and stamp["bundle"] == pins["bundle"], "fit receipt")
    api = ma.connect(CODE, fixture())
    record, objects = f.load_verified(f.OUTPUT, pins["bundle"])
    require(record["methodology"] == f.PIN and record["training"] == doc["manifest"]
            and record["counts"]["runner"] == stamp["runner"]
            and all(objects[s]["rf"].get_params() == doc["parameters"] for s in SCENARIOS),
            "fitted model")
    out = safe(QA / "final_test_result.json", QA)
    require(not out.exists(), "prior output")
    reg = TestRegistry(grant)
    try:
        reg.advance("AUTHORIZED")
        reg.advance("RUNNING")
        root = inputs.BASE / manifest["source"] / PARTITION
        blobs = {n: inputs.checked(safe(root/n, root).read_bytes(), files[n]) for n in inputs.FILES}
        src = decode_partition(blobs, ma.pd.DataFrame(record["counts"]["routes"]))
        keys = f.grid(src, DATES)
        panels = predict(api, src, keys, record, objects)
        reg.advance("LABELS_OPEN")
        report = evaluate(keys, labels(src, keys), panels)
        reg.advance("SCORED")
        payload = canonical(dict(report=report, manifest=manifest, **reg.meta))
        with out.open("xb") as stream:
            stream.write(payload)
        reg.advance("COMPLETED", output_sha256=digest(payload), report=report)
        return report
    except Exception as exc:
        if reg.phase != "COMPLETED":
            reg.advance("FAILED", failed_after=reg.phase, error=type(exc).__name__)
        raise
