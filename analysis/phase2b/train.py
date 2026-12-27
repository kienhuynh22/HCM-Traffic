"""Only authorized observation reader. No discovery, arbitrary filenames or CLI overrides."""
import json
from math import isclose
from statistics import fmean
from pathlib import Path

import pandas as pd

from ..phase2a import schema as contract
from ..phase2a.quality import MASKS, evaluate
from ..phase2a.schema import KEY, ROUTE, sha, frame, check
from .scope import reverse_pairs, AnalysisScope, DAY, SLOT, boolean, validate_grid

ROOT = Path(__file__).resolve().parents[2]
VERSION = "20261213_main12_v1"
BASE = ROOT/"data/processed"/VERSION
TRAIN = BASE.with_name(VERSION+"_phase2a")/"train"
FILE = TRAIN/"analytical.csv"
PIN = "8359155b18f5d60d1171241a3fb851dda72c4236237aa83ea517e166c51e39bd"
COUNTS = dict(zip(MASKS, [5840, 5948, 6164, 5791, 12, 48, 0], strict=True))


def read_observations(path, partition):
    check(partition == "train" and path == FILE and path.resolve() == FILE, "Only locked train is allowed")
    payload = path.read_bytes()
    actual = sha(payload)
    check(actual == PIN, f"train expected={PIN} actual={actual}")
    return payload


def checked(path, digest=None):
    check(path.resolve() == path, f"redirected metadata {path.name}")
    data = path.read_bytes()
    if digest:
        check(sha(data) == digest, f"{path.name} expected={digest} actual={sha(data)}")
    return data


def load_train():
    config = json.loads(checked(ROOT/"analysis/study_scope.json"))
    check((config["version"], config["default_partition"]) == (VERSION, "train"), "study_scope")
    raw_bytes = read_observations(FILE, config["default_partition"])
    sums = json.loads(checked(TRAIN/"SHA256.json"))
    check(sums["analytical.csv"] == PIN, f"manifest expected {PIN}, got {sums['analytical.csv']}")
    schema = json.loads(checked(TRAIN/"schema.json", sums["schema.json"]))
    dictionary = frame(checked(TRAIN/"dictionary.csv", sums["dictionary.csv"]))
    names = tuple(f["column"] for f in schema["fields"])
    check(schema["timezone"] == "Asia/Ho_Chi_Minh" and schema["key"] == KEY
          and names[-7:] == tuple(MASKS) and len(dictionary) == 90
          and dict(zip(dictionary.column, dictionary.type)) == {r["column"]: r["type"] for r in schema["fields"]},
          "schema/dictionary")
    manifest = json.loads(checked(BASE/"SHA256.json", contract.PIN))
    routes = frame(checked(BASE/"routes.csv", manifest["routes.csv"]))
    registry = json.loads(checked(BASE/"registry.json", manifest["registry.json"]))
    labels = {r.segment_direction_id: f"{r.road_name} · {r.segment_id[2:6]} {r.direction_id.replace('_TO_', '→')}"
              for r in routes.itertuples()}
    check(len(labels) == 12 and routes.road_name.nunique() == 8 and set(labels) ==
          {r["segment_id"]+"__"+r["direction_id"] for r in registry}, "registry")
    pairs, geometry = reverse_pairs(registry)
    split = frame(checked(BASE/"split_manifest.csv", manifest["split_manifest.csv"]))
    calendar = pd.date_range("2026-11-19", "2026-12-13").strftime("%Y-%m-%d").tolist()
    check(split.local_date.tolist() == calendar and split.split.tolist() ==
          ["train"]*15 + ["validation"]*6 + ["test"]*4 and split.expected.eq("444").all()
          and all(r.exported == ("0" if r.local_date == contract.GAP else "444") for r in split.itertuples()),
          "split metadata")
    totals = split.exported.astype(int).groupby(split.split).sum().to_dict()
    check(totals == {"train": 6216, "validation": 2664, "test": 1776}, totals)
    days = tuple(d for d in contract.DATES if d != contract.GAP)
    scope = AnalysisScope("train", TRAIN.parent.name, "Train", schema["timezone"],
                          days, labels, tuple(contract.SLOTS), names, pairs)
    raw = frame(raw_bytes)
    check(raw.shape == (6216, 90) and tuple(raw) == names, f"expected 6216 × 90, actual {raw.shape}")
    base = raw.iloc[:, :83]
    typed = contract.normalize(base, dictionary.iloc[:83])
    for row in typed.itertuples():
        contract.temporal(row)
    ex = "train/collector13_exceptions.csv"
    exceptions = frame(checked(BASE/ex, manifest[ex])).set_index(KEY[:2]).collector13_status
    status = exceptions.reindex(pd.MultiIndex.from_frame(base[KEY[:2]]), fill_value="complete")
    status.index = raw.index
    expected, _, _ = evaluate(base, typed, routes, status)
    masks = raw[list(MASKS)].apply(boolean)
    check(masks.equals(expected), f"mask mismatches {(expected != masks).sum().to_dict()}")
    check(masks.sum().to_dict() == COUNTS, f"expected {COUNTS}, actual {masks.sum().to_dict()}")
    check(set(raw.loc[masks.is_missed_slot, KEY[:2]].itertuples(index=False, name=None))
          == {("2026-11-26", "16:00")}, "missed time")
    df = typed.assign(local_date=raw[DAY], time_slot=raw[SLOT]).join(masks)[list(names)]
    validate_grid(df, scope)
    types = df.groupby("day_type").local_date.nunique().to_dict()
    check(types == {"weekday": 10, "weekend": 4}, types)
    check(df.loc[df.valid_weather, "precipitation_interval_seconds"].eq(900).all(), "weather interval")
    return df, scope, dict(split_metadata=totals, geometry=geometry, masks=COUNTS,
                           input_sha256=sha(raw_bytes))


def audit_kpis(df, dashboard):
    """Second calculation without the groupby/statistics helpers used for EDA."""
    source = list(zip(df[DAY], df[ROUTE], df.ci, df.current_speed_kmh, df.valid_ci, df.valid_speed))
    selected = dashboard[dashboard.level.isin(["overall", "example"])]
    check(len(selected) == 4, "dashboard controls")
    for row in selected.itertuples():
        sample = [r for r in source if row.level == "overall" or
                  (r[0], r[1]) == (row.local_date, row.segment_direction_id)]
        idx = 2 if row.metric == "ci" else 3
        valid = [r[idx] for r in sample if r[idx+2]]
        check(row.scheduled == len(sample) and row.valid == len(valid)
              and isclose(row.mean, fmean(valid), rel_tol=1e-12)
              and isclose(row.valid_pct, 100*len(valid)/len(sample)), row.level)
    return "overall and day × direction, both metrics: OK"
