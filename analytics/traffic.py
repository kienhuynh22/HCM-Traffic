"""Offline DuckDB build, validation and queries for the authorized Full24 export."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import sys
from datetime import time
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "analytics/sql"
DEFAULT_DB = ROOT / ".local/analytics/full24.duckdb"
# Same authority as analysis/phase5b/core.py. Never trust a self-supplied manifest alone.
PIN = "2b8209a2a075eebf99f2ac51878617ee90c191af488fc72c2b9c49abbbe6e33b"
MASKS = ["valid_speed", "valid_ci", "valid_weather", "valid_all_metrics",
         "is_missed_slot", "is_partial_slot", "is_domain_violation"]
QUERIES = [f"Q{i:02}" for i in range(1, 9)]
CONFIG = {"autoinstall_known_extensions": "false", "autoload_known_extensions": "false"}
MARKER = "HCM-Traffic Full24 analytics"


class Failure(Exception):
    pass


def valid(value):
    return value is not None and (not isinstance(value, float) or math.isfinite(value))


def check(name, expected, actual, tolerance=0):
    ok = valid(expected) and valid(actual) and (
        math.isclose(expected, actual, abs_tol=tolerance, rel_tol=0) if tolerance else expected == actual)
    detail = f"expected={expected} actual={actual}"
    if tolerance:
        detail += f" atol={tolerance}"
    if not ok:
        raise Failure(f"{name} {detail} reason=reference mismatch")
    print(f"PASS {name} {detail}")


def verified(path, digest):
    if not path.is_file():
        raise Failure(f"input expected={path.name} actual=missing reason=required private file absent")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise Failure(f"input expected=frozen {path.name} actual=SHA256 mismatch reason=unverified file")
    return data


def inputs(folder):
    manifest = json.loads(verified(folder / "RESEARCH_FULL24_MANIFEST.json", PIN))
    path = folder / "research_full24_v1/analytical.csv"
    digest = manifest["dataset"][path.name]
    verified(path, digest)
    refs = {}
    for name in ("week", "peak", "window15", "routes", "profile", "quality_direction",
                 "quality_session", "sessions"):
        data = verified(folder / "tables" / f"{name}.csv", manifest["tables"][name])
        refs[name] = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    print("PASS provenance expected=pinned manifest, Full24 and tables actual=SHA256 matched")
    return path, digest, refs


def columns():
    with (ROOT / "analysis/phase1/dictionary.tsv").open(encoding="utf-8-sig") as stream:
        names = [r["column"] for r in csv.DictReader(stream, delimiter="\t")]
    return sorted(set(names) - {"study_id"}) + ["study_id"] + MASKS


def sql(name):
    return (SQL / f"{name}.sql").read_text(encoding="utf-8")


def rows(db, name):
    result = db.execute(sql(name))
    fields = [col[0] for col in result.description]
    return [dict(zip(fields, row, strict=True)) for row in result.fetchall()]


def schema(db):
    fields = db.execute("DESCRIBE stg_traffic_observations").fetchall()
    check("snapshot.fields", 90, len(fields))
    check("contract.columns_and_types", True,
          [(f[0], f[1]) for f in fields] == [(name, "VARCHAR") for name in columns()])


def keys(name, values, expected):
    """Require a complete one-to-one match before indexing or reducing rows."""
    items = list(values)
    unique = set(items)
    if not items or len(unique) != len(items) or unique != set(expected):
        raise Failure(f"{name} expected=complete unique keys actual={len(items)} rows,"
                      f" {len(unique)} unique reason=empty, duplicate or mismatched keys")


def number(value):
    if value is None or value == "" or not math.isfinite(float(value)):
        raise Failure("reference expected=finite number actual=missing or nonfinite reason=invalid metric")
    return float(value)


def reconcile(db, refs):
    q = {name: rows(db, "queries/" + name) for name in QUERIES}
    # All eight frozen query outputs are complete, even though raw measurements can be NULL.
    for name, result in q.items():
        check(name + ".invalid_cells", 0, sum(not valid(v) for row in result for v in row.values()))
    check("Q01.rows", 1, len(q["Q01"]))
    keys("Q05.methods", (r["method"] for r in q["Q05"]), {"pooled", "day_balanced"})
    for name in ("week", "peak"):
        keys(name, (r["metric"] for r in refs[name]), {"CI", "Speed"})
    for field, n in dict(scheduled=10656, ci_n=10221, speed_n=10017, weather_n=10604, joint_n=9940).items():
        check("Q01." + field, n, q["Q01"][0][field])

    labels = {r["segment_direction_id"]: r["label"] for r in refs["routes"]}
    check("routes.unique_directions", 12, len(labels))
    check("routes.unique_labels", 12, len(set(labels.values())))
    check("routes.rows", 12, len(refs["routes"]))
    for name in ("Q02", "Q07", "Q08"):
        keys(name, (r["segment_direction_id"] for r in q[name]), labels)
    keys("quality_direction", (r["label"] for r in refs["quality_direction"]), labels.values())
    quality = {r["label"]: r for r in refs["quality_direction"]}
    metrics = dict(scheduled="N", ci_n="valid_ci", speed_n="valid_speed",
                   weather_n="valid_weather", joint_n="valid_all_metrics")
    check("Q02.directions", len(quality), len(q["Q02"]))
    check("Q02.count_mismatches", 0, sum(
        r[k] != int(quality[labels[r["segment_direction_id"]]][v])
        for r in q["Q02"] for k, v in metrics.items()))

    profile = {time.fromisoformat(r["time_slot"]): number(r["CI_daily"]) for r in refs["profile"]}
    check("profile.rows", 37, len(refs["profile"]))
    check("profile.unique_slots", 37, len(profile))
    keys("Q03", (r["time_slot"] for r in q["Q03"]), profile)
    keys("window15", (time.fromisoformat(r["time_slot"]) for r in refs["window15"]), sorted(profile)[:-2])
    check("Q03.slots", len(profile), len(q["Q03"]))
    check("Q03.max_error", 0, max(abs(r["mean_ci"] - profile[r["time_slot"]])
                                 for r in q["Q03"]), 1e-12)
    peak = [r["time_slot"] for r in refs["peak"] if r["metric"] == "CI"]
    check("Q03.peak", peak, [r["time_slot"].strftime("%H:%M") for r in q["Q03"] if r["is_peak"]])
    window = refs["window15"][0]
    check("Q04.winners", 1, len(q["Q04"]))
    winner = q["Q04"][0]
    check("Q04.start", window["time_slot"], winner["start_slot"].strftime("%H:%M"))
    check("Q04.end_exclusive", window["end_exclusive"], winner["end_exclusive"].strftime("%H:%M"))
    check("Q04.mean", float(window["CI_daily"]), winner["mean_ci"], 1e-12)

    week = next(r for r in refs["week"] if r["metric"] == "CI")
    for method, suffix in [("pooled", "_pooled"), ("day_balanced", "")]:
        result = next(r for r in q["Q05"] if r["method"] == method)
        weekday, weekend = (float(week[k + suffix]) for k in ("weekday", "weekend"))
        gap = weekend - weekday if suffix else float(week["gap"])
        pct = 100 * gap / weekday if suffix else float(week["pct"])
        for key, value in dict(weekday=weekday, weekend=weekend, gap=gap,
                               absolute_gap=abs(gap), pct=pct).items():
            check(f"Q05.{method}.{key}", value, result[key], 1e-10 if key == "pct" else 1e-12)

    sessions = {(r["local_date"], r["label"]): number(r["CI_mean"]) for r in refs["sessions"]}
    check("sessions.rows", 288, len(refs["sessions"]))
    check("sessions.unique_keys", 288, len(sessions))
    keys("Q06", ((str(r["local_date"]), labels[r["segment_direction_id"]]) for r in q["Q06"]), sessions)
    keys("quality_session", ((r["local_date"], r["label"]) for r in refs["quality_session"]), sessions)
    check("Q06.eligible", len(sessions), len(q["Q06"]))
    check("Q06.max_error", 0, max(
        abs(r["mean_ci"] - sessions[str(r["local_date"]), labels[r["segment_direction_id"]]])
        for r in q["Q06"]), 1e-12)
    # Reconstruct competition ranks from the frozen Python means, without SQL ordering.
    ranks = {(day, label): 1 + sum(other > mean for (d, _), other in sessions.items() if d == day)
             for (day, label), mean in sessions.items()}
    check("Q06.rank_mismatches", 0, sum(
        r["ci_rank"] != ranks[str(r["local_date"]), labels[r["segment_direction_id"]]]
        for r in q["Q06"]))
    high = {r["segment_direction_id"]: int(r["high_days"]) for r in refs["routes"]}
    check("Q07.directions", len(high), len(q["Q07"]))
    check("Q07.frequency_mismatches", 0, sum(
        r["top_days"] != high[r["segment_direction_id"]] or r["study_days"] != 24 for r in q["Q07"]))
    check("Q07.d430_A_TO_B", [23], [r["top_days"] for r in q["Q07"]
          if r["segment_direction_id"].startswith("P_d430") and r["segment_direction_id"].endswith("__A_TO_B")])

    kept = [r["label"] for r in refs["quality_session"] if int(r["valid_all_metrics"]) == 37]
    check("Q08.directions", len(labels), len(q["Q08"]))
    check("Q08.direction_mismatches", 0, sum(
        r["kept"] != kept.count(labels[r["segment_direction_id"]]) for r in q["Q08"]))
    for key, n in dict(total_sessions=288, total_kept=60, top_two_pct=65).items():
        check("Q08." + key, n, q["Q08"][0][key])


def validate(db, refs):
    for name in ("contract", "source"):
        for key, value in rows(db, name)[0].items():
            check(name + "." + key, 0, value)
    expected = dict(dates=24, directions=12, roads=8, slots=37, bad_days=0, bad_slots=0,
                    outside_research=0, missed=12, missed_opening=12, domain_violations=0)
    for key, value in rows(db, "snapshot")[0].items():
        check("snapshot." + key, expected[key], value)
    reconcile(db, refs)


def owned(db):
    check("storage.owner", [(MARKER,)], db.execute(
        "SELECT comment FROM duckdb_tables() WHERE table_name='stg_traffic_observations'"
    ).fetchall())
    keys("storage.relations", db.execute(
        "SELECT table_schema, table_name FROM information_schema.tables").fetchall(),
        [("main", name) for name in ("stg_traffic_observations", "fact_traffic_observation",
                                     "dim_date", "dim_time", "dim_direction", "ci_profile", "daily_ranking")])


def destination(path):
    if path.is_symlink() or Path(str(path) + ".wal").exists():
        raise Failure("storage expected=closed database actual=link or WAL reason=unsafe replacement")
    if path.exists():
        stat = path.stat()
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns
    return None


def run(args):
    dbfile = args.db.absolute()
    if dbfile.suffix.lower() != ".duckdb" or dbfile.is_symlink():
        raise Failure("storage expected=regular .duckdb path actual=unsafe reason=invalid destination")
    if args.command == "query":
        with duckdb.connect(str(dbfile), read_only=True, config=CONFIG) as db:
            result = db.execute(sql("queries/" + args.query))
            print(*(field[0] for field in result.description), sep="\t")
            for row in result.fetchall():
                print(*row, sep="\t")
        return
    path, digest, refs = inputs(args.input)
    read = "SELECT * FROM read_csv(?, header=true, all_varchar=true)"
    if args.command == "validate":
        with duckdb.connect(str(dbfile), read_only=True, config=CONFIG) as db:
            owned(db)
            schema(db)
            db.execute("CREATE TEMP TABLE original AS " + read, [str(path)])
            check("storage.changed_rows", 0, db.execute("""
                SELECT count(*) FROM (
                    (FROM original EXCEPT ALL FROM stg_traffic_observations)
                    UNION ALL (FROM stg_traffic_observations EXCEPT ALL FROM original)
                )""").fetchone()[0])
            validate(db, refs)
        return

    previous = destination(dbfile)
    if previous is not None:
        with duckdb.connect(str(dbfile), read_only=True, config=CONFIG) as db:
            owned(db)
    dbfile.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dbfile.parent) as tmp:
        candidate = Path(tmp) / "candidate.duckdb"
        with duckdb.connect(str(candidate), config=CONFIG) as db:
            db.execute("CREATE TABLE stg_traffic_observations AS " + read, [str(path)])
            schema(db)
            db.execute(f"COMMENT ON TABLE stg_traffic_observations IS '{MARKER}'")
            db.execute(sql("model"))
            validate(db, refs)
        verified(path, digest)
        if previous != destination(dbfile):
            raise Failure("storage expected=unchanged destination actual=changed reason=unsafe replacement")
        if previous is None:
            os.link(candidate, dbfile)  # Atomic creation fails if another file appeared.
        else:
            candidate.replace(dbfile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "validate", "query"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--db", type=Path, default=DEFAULT_DB)
        if name == "query":
            cmd.add_argument("query", choices=QUERIES)
        else:
            cmd.add_argument("--input", required=True, type=Path, help="Full24 manifest directory")
    args = parser.parse_args()
    try:
        run(args)
    except Failure as exc:
        print(f"FAIL {exc}", file=sys.stderr)
    except (OSError, duckdb.Error, ValueError, KeyError, StopIteration, IndexError, TypeError) as exc:
        # DuckDB diagnostics can include private CSV cells. Keep the first line only for SQL errors.
        reason = type(exc).__name__
        if isinstance(exc, (duckdb.BinderException, duckdb.ParserException, duckdb.CatalogException)):
            reason += " " + str(exc).splitlines()[0]
        print(f"FAIL {args.command} expected=valid inputs and SQL actual=error reason={reason}", file=sys.stderr)
    else:
        return 0
    print("NOT RUN remaining checks after failure", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
