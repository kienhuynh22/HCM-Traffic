"""Pinned train inputs. Keep lexical CSV cells alongside strict typed values."""
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from itertools import product
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VERSION = "20261213_main12_v1"
SOURCE = ROOT / "data/processed" / VERSION
PIN = "f638548b2828ea3ca1a0a12ec0c0d2a600d4c5316bd146fcdd2109edc768588c"
INPUTS = ("routes.csv", "train/observations_full.csv", "train/calendar.csv",
          "train/collector13_exceptions.csv", "train/daily_manifest.csv")
DICTIONARY = HERE.parent / "phase1/dictionary.tsv"
ROUTE = "segment_direction_id"
KEY = ["local_date", "time_slot", ROUTE]
GAP = "2026-11-23"
DATES = [(date(2026, 11, 19) + timedelta(days=i)).isoformat() for i in range(15)]
SLOTS = [f"{16+i//12:02}:{i%12*5:02}" for i in range(37)]
ICT = ZoneInfo("Asia/Ho_Chi_Minh")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs():
    scope = json.loads((HERE.parent / "study_scope.json").read_bytes())
    check((scope["version"], scope["default_partition"]) == (VERSION, "train"), "scope")
    manifest = (SOURCE / "SHA256.json").read_bytes()
    check(sha(manifest) == PIN, "Phase 1B manifest changed")
    hashes = json.loads(manifest)
    files = {}
    for name in INPUTS:
        path = SOURCE / name
        check(path.resolve() == path, f"redirected input {name}")
        files[name] = path.read_bytes()
        check(sha(files[name]) == hashes[name], f"checksum {name}")
    return files


def frame(data):
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    header = next(rows)
    check(len(header) == len(set(header)), "duplicate column")
    values = []
    for i, row in enumerate(rows, 2):
        check(len(row) == len(header), f"CSV width row {i}")
        values.append(row)
    return pd.DataFrame(values, columns=header, dtype=str)


def parse(value, kind):
    if value == "":
        return None
    if kind == "bool":
        check(value in ("true", "false"), "boolean")
        return value == "true"
    if kind == "int":
        check(re.fullmatch(r"-?[0-9]+", value), "integer")
        return int(value)
    if kind == "float":
        number = float(value)
        check(math.isfinite(number), "nonfinite")
        return number
    if kind == "datetime":
        stamp = datetime.fromisoformat(value)
        check(stamp.tzinfo is not None, "timezone")
        return stamp
    if kind == "date":
        return date.fromisoformat(value)
    if kind == "time":
        return time.fromisoformat(value)
    if kind == "codes":
        check(re.fullmatch("[A-Z0-9_]+(;[A-Z0-9_]+)*", value), "codes")
    check(kind in ("codes", "string"), kind)
    return value


def normalize(raw, schema):
    types = dict(zip(schema.column, schema.type, strict=True))
    check(len(types) == len(schema) == 83 and
          list(raw) == sorted(types.keys() - {"study_id"}) + ["study_id"], "schema 83")
    result = {}
    for col, kind in types.items():
        parsed = []
        for i, value in enumerate(raw[col], 2):
            try:
                parsed.append(parse(value, kind))
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"CSV row {i}, {col}={value!r}: {exc}") from exc
        dtype = {"int": "Int64", "float": "Float64", "bool": "boolean",
                 "string": "string", "codes": "string"}.get(kind)
        result[col] = pd.Series(parsed, dtype=dtype)
    return pd.DataFrame(result)


def grid(raw, routes, days):
    keys = set(raw[KEY].itertuples(index=False, name=None))
    expected = set(product(days, SLOTS, routes))
    counts = dict(duplicate_row=int(raw.duplicated().sum()),
                  duplicate_key=int(raw.duplicated(KEY).sum()),
                  duplicate_id=int(raw.observation_id.duplicated().sum()),
                  missing_keys=len(expected - keys), outside=len(keys - expected),
                  missing_slots=len(set(product(days, SLOTS)) - {k[:2] for k in keys}),
                  missing_routes=len(set(routes) - set(raw[ROUTE])))
    check(not any(counts.values()), counts)
    return counts


def temporal(row):
    scheduled = datetime.combine(row.local_date, row.time_slot, ICT)
    check(row.scheduled_at.isoformat() == scheduled.isoformat()
          and row.day_of_week == scheduled.isoweekday()
          and row.day_type == ("weekend" if scheduled.isoweekday() > 5 else "weekday"),
          f"schedule {row.observation_id}")
    parts = [row.target_method, row.registry_version, row.segment_id, row.direction_id,
             scheduled.astimezone(timezone.utc).isoformat()]
    check(sha(json.dumps(parts, separators=(",", ":")).encode()) == row.observation_id,
          f"UTC key {row.observation_id}")


def inspect(files):
    routes, raw, calendar, exceptions, daily = [frame(files[k]) for k in INPUTS]
    schema = pd.read_csv(DICTIONARY, sep="\t")
    x = normalize(raw, schema)
    days = set(DATES) - {GAP}
    check(len(routes) == routes[ROUTE].nunique() == 12 and
          "P_0f0190d731b07ef2__B_TO_A" not in set(routes[ROUTE]), "routes")
    counts = grid(raw, routes[ROUTE], days)
    check(calendar.local_date.tolist() == DATES and calendar.split.eq("train").all()
          and calendar.expected.eq("444").all() and all(
              (r.status, r.exported) == (("missing_day", "0") if r.local_date == GAP
                                        else ("captured", "444")) for r in calendar.itertuples()), "calendar")
    for row in x.itertuples():
        temporal(row)
    ex = exceptions.set_index(KEY[:2]).collector13_status
    check(ex.index.is_unique and set(ex.index) <= set(product(days, SLOTS))
          and ex[ex == "missed"].index.tolist() == [("2026-11-26", "16:00")], "exceptions")
    status = ex.reindex(pd.MultiIndex.from_frame(raw[KEY[:2]]), fill_value="complete")
    status.index = raw.index
    check(len(daily) == len(days) and set(daily.date) == days and daily.split.eq("train").all(),
          "daily manifest")
    for r in daily.itertuples():
        freq = Counter(status[raw.local_date == r.date])
        for code in ("complete", "missed", "partial", "interrupted"):
            check(freq[code] == 12 * int(getattr(r, "collector13_raw_" + code)), r.date)
    for state, reason in [("missed", "MISSING_CAPTURE"), ("partial", "PARTIAL_CAPTURE")]:
        check(status.eq(state).equals(raw.quality_reason_codes.str.split(";").map(
            lambda codes: reason in codes)), reason)
    check(raw.source_snapshot_id.eq("").equals(status.eq("missed"))
          and raw.groupby(KEY[:2]).source_snapshot_id.nunique().eq(1).all(), "snapshot")
    return raw, x, schema, routes, status, counts
