"""Independent train cross-check. Only share path guard and SHA pin with the reader."""
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import date
from math import isclose
from statistics import fmean, median, quantiles

from .train import FILE, ROOT, read_observations

REPORT = ROOT/"reports/phase2b"


def compare(actual, expected):
    if isinstance(expected, float):
        if not isclose(float(actual), expected, abs_tol=1e-12, rel_tol=1e-12):
            raise ValueError((actual, expected))
    elif str(actual) != str(expected):
        raise ValueError((actual, expected))


def groups(rows, key):
    result = defaultdict(list)
    for r in rows:
        result[key(r)].append(r)
    return result


def verify_files(folder):
    manifest = json.loads((folder/"manifest.json").read_bytes())
    hashes = {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in folder.rglob("*") if p.is_file() and p != folder/"manifest.json"}
    if hashes != manifest["outputs"]:
        raise ValueError("manifest file set or digest")
    return len(hashes)


def validate(rows, metric, flag, tables):
    def numbers(block):
        return [float(r[metric]) for r in block]

    def avg(block):
        return fmean(numbers(block))

    def records(table):
        return [r for r in tables[table] if r["metric"] == metric]

    def stats(row, block):
        vals = numbers(block)
        compare(row["valid"], len(vals))
        compare(row["mean"], fmean(vals))
        compare(row["median"], median(vals))
        q1, _, q3 = quantiles(vals, method="inclusive")
        compare(row["q1"], q1)
        compare(row["q3"], q3)

    def route(r):
        return r["segment_direction_id"]

    def day(r):
        return r["local_date"]

    def slot(r):
        return r["time_slot"]

    def peak(block):
        profile = {k:avg(v) for k,v in groups(block,slot).items()}
        target = (max if metric == "ci" else min)(profile.values())
        return ", ".join(sorted(k for k,v in profile.items() if v == target))

    valid = [r for r in rows if r[flag] == "true"]
    stats(records("overall")[0], valid)
    for key, table in [(slot,"slot"), (day,"daily"), (route,"route")]:
        parts = groups(valid, key)
        compare(len(records(table)), len(parts))
        for row in records(table):
            block = parts[key(row)]
            stats(row, block)
            compare(row["days_valid"], len(set(map(day, block))))
            if table == "route":
                compare(float(row["rank_high"]), float(1+sum(avg(v)>avg(block) for v in parts.values())))
                compare(float(row["rank_low"]), float(1+sum(avg(v)<avg(block) for v in parts.values())))
                compare(row["direction"].split(" · ")[0],block[0]["road_name"])
                compare(route(row),block[0]["segment_id"]+"__"+block[0]["direction_id"])

    for row in records("by_type"):
        part = [r for r in valid if (date.fromisoformat(day(r)).weekday() >= 5) == (row["day_type"] == "weekend")]
        stats(row, part)
        compare(row["day_equal_mean"], fmean(avg(v) for v in groups(part, day).values()))

    sessions = groups(valid, lambda r:(day(r),route(r)))
    for row in records("thresholds"):
        label = row["threshold"]
        n = 1 if label == "any" else (int(label[:-1])*37+99)//100
        kept = [r for v in sessions.values() if len(v)>=n for r in v]
        compare(row["minimum"], n)
        compare(row["valid"], len(kept))
        compare(row["sessions"], sum(len(v)>=n for v in sessions.values()))
        compare(row["mean"], avg(kept))
        compare(row["peak"], peak(kept))
        compare(row["retained_pct"], 100*len(kept)/len(valid))

    for row in records("sensitivity"):
        case = row["scenario"]
        block = valid
        if case == "common_all":
            block = [r for v in sessions.values() if len(v)==37 for r in v]
        elif case == "without_open":
            block = [r for r in valid if slot(r)!="16:00"]
        elif case == "common_extremes":
            profile = {k:avg(v) for k,v in groups(valid,slot).items()}
            pair = {min(profile,key=profile.get), max(profile,key=profile.get)}
            block = [r for v in sessions.values() if pair <= set(map(slot,v)) for r in v if slot(r) in pair]
        stats(row, block)
        means = {k:avg(v) for k,v in groups(block,slot).items()}
        compare(row["high_mean"], max(means.values()))
        compare(row["low_mean"], min(means.values()))
        compare(row["spread"], max(means.values())-min(means.values()))

    after = {}
    for row in records("iqr"):
        vals = numbers(parts[route(row)])
        q1,_,q3 = quantiles(vals,method="inclusive")
        for col, expected in [("q1",q1),("q3",q3),("iqr",q3-q1)]:
            compare(row[col], expected)
        lo,hi = q1-1.5*(q3-q1), q3+1.5*(q3-q1)
        compare(row["lower"], lo)
        compare(row["upper"], hi)
        kept = [r for r in parts[route(row)] if lo <= float(r[metric]) <= hi]
        after[route(row)] = kept
        compare(row["after_valid"], len(kept))
        compare(row["after_mean"], avg(kept))
        compare(row["after_median"], median(numbers(kept)))
    for row in records("quantiles"):
        if row["method"] == "linear":
            compare(row["peak"], peak(after[route(row)]))
            compare(row["overall_peak"], peak(sum(after.values(), [])))

    weather = [r for r in valid if r["valid_weather"]=="true"]
    cells = groups(weather,lambda r:(route(r),slot(r)))
    buckets = []
    for cell in cells.values():
        wet = [r for r in cell if float(r["precipitation_mm"])>0]
        dry = [r for r in cell if float(r["precipitation_mm"])==0]
        buckets.append((wet,dry))
    for row in records("weather_contrasts"):
        k = int(row["min_days"])
        common = [(a,b) for a,b in buckets if min(len(a),len(b))>=k]
        for i,key in enumerate(["wet","dry"]):
            part = [r for pair in common for r in pair[i]]
            compare(row[key+"_n"], len(part))
            if row["method"] in ("A","B"):
                value = avg(part)
            else:
                weights = [1 if row["method"]=="C" else len(a)+len(b) for a,b in common]
                value = fmean([avg(pair[i]) for pair in common], weights=weights)
            compare(row[key+"_mean"],value)
            if i == 0:
                wet_mean = value
        compare(row["difference"], wet_mean-value)
    for row in records("dashboard"):
        if row["level"] in ("example","overall","route"):
            stats(row,[r for r in valid if (not route(row) or route(row)==route(r))
                       and (not day(row) or day(row)==day(r))])
    print(metric, len(valid), avg(valid), median(numbers(valid)), "OK")


def main():
    count = verify_files(REPORT)
    raw = read_observations(FILE, "train")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    tables = {p.stem:list(csv.DictReader(io.StringIO(p.read_text("utf-8-sig"))))
              for p in (REPORT/"tables").glob("*.csv")}
    tables["dashboard"] = list(csv.DictReader(io.StringIO((REPORT/"handoff/dashboard.csv").read_text("utf-8-sig"))))
    for metric,flag in [("ci","valid_ci"), ("current_speed_kmh","valid_speed")]:
        validate(rows,metric,flag,tables)
    print(count, "manifest entries verified")


if __name__ == "__main__":
    main()
