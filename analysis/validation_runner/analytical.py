"""In-memory Phase 2A contract. No dataset path or reader."""
import csv
import io
import json
import math
from datetime import date, datetime, time, timezone, timedelta
from validation_prep.core import ICT, Key, digest, require
from .data_adapter import Source, Observation
from .policy import ROOT

VERSION = "20261213_main12_v1_phase2a"
FIT = tuple(date(2026, 11, 19)+timedelta(days=i) for i in range(15) if i != 4)
EVAL = tuple(date(2026, 12, 4)+timedelta(days=i) for i in range(6))
MASKS = "valid_speed valid_ci valid_weather valid_all_metrics is_missed_slot is_partial_slot is_domain_violation".split()


def schema():
    with (ROOT/"analysis/phase1/dictionary.tsv").open(encoding="utf-8-sig") as f:
        fields = {r["column"]: r["type"] for r in csv.DictReader(f, delimiter="\t")}
    require(len(fields) == 83, "dictionary")
    return {**fields, **dict.fromkeys(MASKS, "bool")}


def parse(value, kind):
    require(type(value) is str, "cell")
    if not value:
        return None
    if kind == "bool":
        require(value in ("true", "false"), "bool")
        return value == "true"
    if kind in ("float", "int"):
        n = float(value) if kind == "float" else int(value)
        require(math.isfinite(n), "finite")
        return n
    if kind == "datetime":
        require(datetime.fromisoformat(value).tzinfo is not None, "timezone")
    return value


def decode(blob: bytes, split: str, manifest: dict) -> Source:
    """Caller must supply independently authenticated manifest and approved bytes."""
    require(split in ("train", "validation") and manifest["version"] == VERSION
            and digest(blob) == manifest["sha256"][split], "source")
    days = FIT if split == "train" else EVAL
    routes = tuple(sorted(manifest["routes"]))
    require(len(set(routes)) == len(routes) == 12, "scope")
    fields = schema()
    reader = csv.DictReader(io.StringIO(blob.decode("utf-8-sig")), strict=True)
    require(len(reader.fieldnames) == 90 and set(reader.fieldnames) == fields.keys(), "schema")
    seen, rows = set(), {}
    for raw in reader:
        require(None not in raw, "extra fields")
        r = {k: parse(raw[k], kind) for k, kind in fields.items()}
        require(all(type(r[m]) is bool for m in MASKS), "masks")
        t = datetime.fromisoformat(r["scheduled_at"])
        route = r["segment_direction_id"]
        require(t.tzinfo == ICT and t.date() in days and route in routes
                and t.date().isoformat() == r["local_date"] and t.strftime("%H:%M") == r["time_slot"]
                and r["day_of_week"] == t.isoweekday()
                and r["day_type"] == ("weekday" if t.weekday() < 5 else "weekend"), "calendar")
        parts = [r[n] for n in ("target_method","registry_version","segment_id","direction_id")]
        require(all(parts) and parts[1] == manifest["registry_version"], "registry")
        oid = digest(json.dumps(parts+[t.astimezone(timezone.utc).isoformat()],
                                separators=(",", ":")).encode())
        key = Key(route, t)
        require(oid == r["observation_id"] and oid not in seen and key not in rows, "identity")
        seen.add(oid)
        ci = r["ci"] if r["valid_ci"] else None
        rain = r["precipitation_mm"] if r["valid_weather"] else None
        code = r["weather_code"] if r["valid_weather"] else None
        require(not r["valid_ci"] or (ci is not None and 0 <= ci <= 1), "label")
        require(not r["valid_weather"] or (rain is not None and rain >= 0 and code is not None), "weather")
        static = tuple(r[n] for n in ("road_type","lanes_mean","junction_count","signal_count","segment_length_m"))
        require(static == tuple(manifest["routes"][route]) and static[-1] > 0, "static")
        rows[key] = Observation(key, ci, rain, None, static, code)
    grid = tuple(Key(r, datetime.combine(day, time(16), ICT)+timedelta(minutes=i*5))
                 for day in days for r in routes for i in range(37))
    require(rows.keys() == set(grid), "calendar grid")
    return Source(VERSION, days, tuple(rows[k] for k in grid))
