"""Export one isolated operational run bundle to a private v1 replay session."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import tarfile

from scripts.operational_window import DAYS, ICT

REFERENCE = Path(__file__).resolve().parents[1] / "analysis/phase1"
ROUTES = json.loads((REFERENCE / "routes.json").read_bytes())
MAIN = set(ROUTES) - {"P_0f0190d731b07ef2__B_TO_A"}
SLOTS = [f"{16+i//12:02d}:{i%12*5:02d}" for i in range(37)]
REGISTRY = "main13_20261117_869a0f5a"
POLICY = "817c7c92ccc717bb9653c1e3eff703d7a26eef82e14932a7492ffba1e9febd3e"
ALLOWED = DAYS | {"2026-12-14", "2026-12-15"}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def metric(row, key, coverage):
    if not row[key]:
        return None
    x = float(row[key])
    check(math.isfinite(x) and x >= 0 and 0.95-1e-9 <= float(row[coverage]) <= 1+1e-9, key)
    return x


def project(r):
    ci = metric(r, "ci", "target_valid_coverage")
    speed = metric(r, "current_speed_kmh", "absolute_speed_coverage")
    check((r["ci_ready"] == "true") == (ci is not None) == (r["ci_status"] == "valid"), "ci flag")
    check(ci is None or (ci <= 1 and ci == float(r["ci_raw"])), "ci")
    codes = set(r["quality_reason_codes"].split(";"))
    rain, code, valid_at = None, None, None
    if r["precipitation_mm"] or r["weather_code"]:
        rain, code = float(r["precipitation_mm"]), int(r["weather_code"])
        stamp = datetime.fromisoformat(r["weather_valid_at"])
        end = datetime.fromisoformat(r["precipitation_window_end"])
        start = datetime.fromisoformat(r["precipitation_window_start"])
        gap = (datetime.fromisoformat(r["scheduled_at"])-stamp).total_seconds()
        check(stamp.tzinfo and stamp == end and -60 <= gap == float(r["weather_gap_s"]) <= 900
              and (end-start).total_seconds() == float(r["precipitation_interval_seconds"]) > 0
              and math.isfinite(rain) and rain >= 0 and 0 <= code <= 99
              and 0 <= float(r["weather_grid_distance_m"]) <= 5000
              and not codes.intersection({"WEATHER_MISSING", "WEATHER_STALE", "WEATHER_GRID_FAR"}),
              "weather")
        valid_at = stamp.astimezone(ICT).isoformat()
    reasons = []
    if ci is None or speed is None:
        reasons.append(next((x for x in ("MISSING_CAPTURE", "PARTIAL_CAPTURE") if x in codes),
                            "INVALID_QC"))
    if rain is None:
        reasons.append("WEATHER_UNAVAILABLE")
    return dict(segment_direction_id=r["segment_direction_id"], road_name=r["road_name"],
                direction_label=r["direction_label"], speed_kmh=speed, congestion_index=ci,
                precipitation_mm=rain, weather_code=code, weather_valid_at=valid_at,
                quality_flags=dict(valid_ci=ci is not None, valid_speed=speed is not None,
                                   valid_weather=rain is not None),
                missing_reason=";".join(reasons) or None)


def session(blob, day, provenance):
    check(day in ALLOWED and len(MAIN) == 12, "scope")
    fields = {r["column"] for r in csv.DictReader(
        (REFERENCE/"dictionary.tsv").read_text(encoding="utf8").splitlines(), delimiter="\t")}
    reader = csv.DictReader(io.StringIO(blob.decode("utf-8-sig")), strict=True)
    check(reader.fieldnames == sorted(fields-{"study_id"})+["study_id"], "schema")
    rows, ids = {}, set()
    for r in reader:
        slot, route = r["time_slot"], r["segment_direction_id"]
        check(None not in r and None not in r.values() and slot in SLOTS and route in ROUTES
              and (slot, route) not in rows, "grid")
        check(r["local_date"] == day and r["scheduled_at"] == f"{day}T{slot}:00+07:00"
              and r["registry_version"] == REGISTRY and r["study_id"] == "hcm_urban_13paths"
              and r["schema_version"] == "2.0-relative-ci" and r["collection_kind"] == "scheduled"
              and route == r["segment_id"]+"__"+r["direction_id"]
              and r["road_name"] == ROUTES[route]["road_name"]
              and math.isclose(float(r["segment_length_m"]), ROUTES[route]["length_m"])
              and r["direction_label"].strip(), "identity")
        utc = datetime.fromisoformat(r["scheduled_at"]).astimezone(timezone.utc).isoformat()
        parts = [r["target_method"], REGISTRY, r["segment_id"], r["direction_id"], utc]
        oid = sha(json.dumps(parts, separators=(",", ":")).encode())
        check(oid == r["observation_id"] and oid not in ids, "observation ID")
        ids.add(oid)
        missed = "MISSING_CAPTURE" in r["quality_reason_codes"]
        check(r["processing_policy_sha256"] == ("" if missed else POLICY), "policy")
        rows[slot, route] = project(r)
    check(len(rows) == 481, "expected 13 x 37")
    meta = dict(schema_version="1.0", timezone="Asia/Ho_Chi_Minh", source_mode="REPLAY",
                data_scope="operational", research_eligible=False, source_origin="observed",
                session_date=day, collection_date=day)
    now = datetime.now(ICT).isoformat(timespec="seconds")
    frames = []
    for slot in SLOTS:
        block = [rows[slot, route] for route in sorted(MAIN)]
        total = sum(int(r["quality_flags"][k]) for r in block for k in ("valid_ci", "valid_speed"))
        status = "COMPLETE" if total == 24 else "PARTIAL" if total else "NO_DATA"
        frames.append(dict(**meta, time_slot=slot, scheduled_at=f"{day}T{slot}:00+07:00",
                           observed_at=None, published_at=None, generated_at=now,
                           data_version=f"{day}-{slot}-{sha(blob)[:16]}", source_status=status,
                           freshness=dict(state="UNKNOWN", as_of=now, age_seconds=None), rows=block))
    return dict(**meta, frames=frames, provenance=dict(**provenance, source_mode="observed",
                                                      registry=REGISTRY, csv_sha256=sha(blob)))


def export(bundle, day, run_id, commit):
    check(day in ALLOWED, "operational date only")
    with tarfile.open(bundle, "r:gz") as tar:
        first = tar.next()
        check(first.name == "archive_manifest.json", "manifest")
        m = json.load(tar.extractfile(first))
        check(m["date"] == day and str(m["run_id"]) == run_id and m["git_sha"] == commit
              and m["registry_version"] == REGISTRY and m["mode"] == "afternoon_37slots", "run")
        member = tar.getmember("publication/observations_full.csv")
        blob = tar.extractfile(member).read()
        check(sha(blob) == m["files"][member.name]["sha256"], "publication hash")
    return session(blob, day, dict(run_id=run_id, commit=commit))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "day", "run_id", "commit", "output"):
        parser.add_argument(name)
    args = parser.parse_args()
    data = export(args.bundle, args.day, args.run_id, args.commit)
    with Path(args.output).open("x", encoding="utf8") as stream:
        json.dump(data, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
