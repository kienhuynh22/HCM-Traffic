"""Second calculation on the pinned train. No embedded experimental results."""
from collections import defaultdict
import csv
from datetime import datetime, timedelta
import io
from math import isclose, isnan
from statistics import fmean, correlation, median

import numpy as np

from ..phase2b.train import FILE, read_observations


def percentile(values, q):
    ordered = sorted(values)
    position = q*(len(ordered)-1)
    i = int(position)
    return ordered[i]+(position-i)*(ordered[min(i+1,len(ordered)-1)]-ordered[i])


def ranks(values):
    ordered = sorted(values)
    return [ordered.index(x)+(ordered.count(x)+1)/2 for x in values]


def verify(t):
    checks = defaultdict(int)

    def compare(key, actual, expected):
        if not (isclose(actual, expected, abs_tol=1e-12, rel_tol=1e-12)
                or (isnan(actual) and isnan(expected))):
            raise ValueError(f"{key} expected {expected}, actual {actual}")
        checks[key] += 1

    rows = list(csv.DictReader(io.StringIO(read_observations(FILE, "train").decode("utf-8-sig"))))
    for metric, column in [("ci","ci"), ("speed","current_speed_kmh")]:
        daily = defaultdict(list)
        weather = []
        series = {}
        for row in rows:
            if row["valid_"+metric] != "true":
                continue
            date, route, slot = (row[k] for k in ("local_date","segment_direction_id","time_slot"))
            stamp = datetime.fromisoformat(date+"T"+slot)
            value = float(row[column])
            daily[stamp.date()].append(value)
            series[route, stamp] = value
            if row["valid_weather"] == "true":
                weather.append((date,route,slot,value,float(row["precipitation_mm"])>0))
        check_days(t, metric, daily, compare)
        check_weather(t, metric, weather, compare)
        check_pairs(t, metric, series, compare)
        if metric == "ci":
            check_lags(t, series, compare)
            check_roads(t, rows, series, compare)
    return dict(checks)


def check_days(t, metric, daily, compare):
    groups = [[fmean(daily[d]) for d in sorted(daily) if (d.weekday()>=5)==flag] for flag in (False,True)]
    base = t["effects"].query("metric == @metric and route == 'all'").iloc[0]
    delta = fmean(groups[1])-fmean(groups[0])
    compare("day",base.delta,delta)
    compare("day",base.pct,100*delta/fmean(groups[0]))
    actual = t["influence"].query("metric == @metric")
    expected = {str(d) for d in daily}
    expected.update(f"{d} + {d+timedelta(days=1)}" for d in daily
                    if d.weekday()==5 and d+timedelta(days=1) in daily)
    if expected != set(actual.omitted) or len(expected)!=len(actual):
        raise ValueError("omitted groups")
    for row in actual.itertuples():
        wd,we = [fmean(fmean(v) for d,v in daily.items() if str(d) not in row.omitted
                       and (d.weekday()>=5)==flag) for flag in (False,True)]
        compare("omissions",row.delta,we-wd)
        compare("omissions",row.change,we-wd-delta)
        compare("omissions",row.pct,100*(we-wd)/wd)
    for result in t["seeds"].query("metric == @metric").itertuples():
        rng = np.random.Generator(np.random.PCG64(result.seed))
        # Recreate indices within each stratum, then sum individual draws in Python.
        indices = [rng.integers(len(g),size=(10000,len(g))) for g in groups]
        diffs = [fmean(groups[1][j] for j in b)-fmean(groups[0][i] for i in a)
                 for a,b in zip(*indices)]
        for field,q in [("low",.025),("high",.975)]:
            ref = percentile(diffs,q)
            compare("bootstrap",getattr(result,field),ref)
            if result.seed==42:
                compare("bootstrap",base[field],ref)
        compare("bootstrap",result.valid_draws,len(diffs))


def check_weather(t, metric, data, compare):
    for row in t["weather"].query("metric == @metric").itertuples():
        cells = defaultdict(lambda:[[],[]])
        for date,route,slot,value,state in data:
            if date!=row.omitted:
                cells[route,slot][state].append(value)
        shared = [(a,b) for a,b in cells.values() if a and b]
        compare("rain",row.cells,len(shared))
        for method,sample in [("A",cells.values()),("B",shared)]:
            dry,wet = [fmean(v for cell in sample for v in cell[i]) for i in (0,1)]
            compare("rain",getattr(row,method),wet-dry)
        gaps = [fmean(b)-fmean(a) for a,b in shared]
        compare("rain",row.C,fmean(gaps))
        compare("rain",row.D,fmean(gaps,weights=[len(a)+len(b) for a,b in shared]))
        compare("rain",row.reversal,(wet-dry)*fmean(gaps)<0)


def check_pairs(t, metric, data, compare):
    subset = t["pairs"].query("metric == @metric")
    expected = {"all", *(str(d.date()) for _,d in data)}
    for kind in ("time","direction"):
        actual = subset[subset.kind == kind].omitted
        if len(actual)!=len(expected) or set(actual)!=expected:
            raise ValueError(f"missing or duplicate {metric} {kind} pairs")
    for row in subset.itertuples():
        grouped = defaultdict(list)
        for (route,d),value in data.items():
            if str(d.date())==row.omitted:
                continue
            if row.kind=="time" and d.strftime("%H:%M")==row.left:
                key = route,datetime.fromisoformat(f"{d.date()}T{row.right}")
            elif row.kind=="direction" and route==row.left:
                key = row.right,d
            else:
                continue
            if key in data:
                grouped[d.date()].append(value-data[key])
        diffs = [x for g in grouped.values() for x in g]
        compare("pairs",row.n,len(diffs))
        compare("pairs",row.delta,fmean(diffs))
        compare("pairs",row.day_equal,fmean(map(fmean,grouped.values())))


def check_lags(t, data, compare):
    for name in ["lag","common_lag"]:
        for row in t[name].itertuples():
            sessions = defaultdict(list)
            for (route,d),end in data.items():
                if row.route not in ("all",route):
                    continue
                needed = [20,25] if name=="common_lag" else [row.lag_minutes]
                previous = {k:d-timedelta(minutes=k) for k in needed}
                if all(s.date()==d.date() and (route,s) in data for s in previous.values()):
                    sessions[route,d.date()].append((data[route,previous[row.lag_minutes]],end))
            pairs = [pair for g in sessions.values() for pair in g]
            compare(name,row.sessions,len(sessions))
            compare(name,row.n,len(pairs))
            compare(name,row.median_abs_ci,median(abs(a-b) for a,b in pairs))
            compare(name,row.pearson,correlation(*zip(*pairs)))
            centered = []
            for g in sessions.values():
                x,y = map(fmean,zip(*g))
                centered.extend((a-x,b-y) for a,b in g)
            compare(name,row.centered,correlation(*zip(*centered)))


def check_roads(t, rows, data, compare):
    roads = {}
    for row in rows:
        route = row["segment_direction_id"]
        signals, length = float(row["signal_count"]),float(row["segment_length_m"])
        if length<=0 or not isclose(length,float(row["length_m"]),rel_tol=1e-10):
            raise ValueError("length in metres")
        info = row["road_name"],signals,signals/(length/1000)
        if roads.setdefault(route,info) != info:
            raise ValueError("varying road metadata")
        if "signals_km" in row:
            compare("static",float(row["signals_km"]),info[2])
    means = {k:fmean(v for (h,d),v in data.items() if h==k) for k in roads}
    for row in t["static"].itertuples():
        compare("static",row.ci,means[row.route])
        compare("static",row.signals_km,roads[row.route][2])
    for row in [*t["infrastructure"].itertuples(),*t["omissions"].itertuples()]:
        if row.variable not in ("signal_count","signals_km"):
            continue
        keys = [k for k,v in roads.items() if getattr(row,"omitted",None) not in (k,v[0])]
        x = [means[k] for k in keys]
        y = [roads[k][1 if row.variable=="signal_count" else 2] for k in keys]
        compare("roads",row.n,len(keys))
        compare("roads",row.pearson,correlation(x,y))
        compare("roads",row.spearman,correlation(ranks(x),ranks(y)))
