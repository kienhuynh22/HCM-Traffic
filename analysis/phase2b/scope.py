"""In-memory contract, with expected dates independent of observations."""
from dataclasses import dataclass
from itertools import combinations
from math import isclose
from pyproj import Transformer
from shapely.geometry import LineString, Point
from zoneinfo import ZoneInfo

import pandas as pd

from ..phase2a.schema import check, KEY, ROUTE
from ..phase2a.quality import MASKS, SPEED, RAIN

DAY, SLOT, _ = KEY
WINDOW = ["precipitation_window_start", "precipitation_window_end"]


@dataclass(frozen=True)
class AnalysisScope:
    scope_id: str
    version: str
    label: str
    timezone: str
    days: tuple
    routes: dict
    slots: tuple
    columns: tuple
    pairs: tuple = ()

    @property
    def calendar(self):
        return pd.date_range(min(self.days), max(self.days)).strftime("%Y-%m-%d").tolist()


def boolean(values):
    check(values.isin(["true", "false"]).all(), f"Expected true/false: {values.name}")
    return values.eq("true")


def validate_grid(df, scope):
    check(tuple(df.columns) == scope.columns and df.columns.is_unique, "unexpected columns/order")
    expected = pd.MultiIndex.from_product([scope.days, scope.slots, scope.routes], names=KEY)
    actual = pd.MultiIndex.from_frame(df[KEY])
    check(expected.is_unique and actual.is_unique and not df[KEY].isna().any().any()
          and set(actual) == set(expected),
          f"grid expected={len(expected)}, actual={len(df)}, duplicate={actual.duplicated().sum()}, "
          f"missing={len(expected.difference(actual))}, outside={len(actual.difference(expected))}")
    check(df.day_type.notna().all() and df.scheduled_at.notna().all(), "null calendar")
    check(df.observation_id.is_unique and df.observation_id.notna().all(), "observation_id")
    stamps = pd.to_datetime(df[DAY]+" "+df[SLOT], format="%Y-%m-%d %H:%M").dt.tz_localize(ZoneInfo(scope.timezone))
    check(stamps.eq(df.scheduled_at).all(), "scheduled_at")
    check(df.day_type.eq(stamps.dt.day_of_week.ge(5).map({True: "weekend", False: "weekday"})).all(), "day type")
    for name in MASKS:
        check(pd.api.types.is_bool_dtype(df[name]) and not df[name].isna().any(), name)
    for flag, cols in [("valid_ci", ["ci"]), ("valid_speed", [SPEED]), ("valid_weather", [RAIN, "weather_code"])]:
        present = df[cols].notna().all(axis=1)
        check((~df[flag] | present).all() and (df.is_domain_violation | df[flag].eq(present)).all(), flag)
    check(df.valid_all_metrics.eq(df.valid_speed & df.valid_ci & df.valid_weather).all(), "joint mask")
    check(not (df.is_missed_slot & (df.is_partial_slot | df.valid_speed | df.valid_ci | df.valid_weather)).any(),
          "missed")
    for flag, code in [("is_partial_slot", "PARTIAL_CAPTURE"), ("is_missed_slot", "MISSING_CAPTURE")]:
        check(df[flag].eq(df.quality_reason_codes.fillna("").str.split(";").map(lambda v: code in v)).all(), flag)
    check(df.loc[df.valid_weather, [*WINDOW, RAIN, "weather_code"]].notna().all().all()
          and df.loc[df.valid_ci,"ci"].notna().all() and df.loc[df.valid_speed,SPEED].notna().all(), "mask/null")
    check(df.loc[df.valid_ci, "ci"].between(0, 1).all() and df.loc[df.valid_speed, SPEED].ge(0).all()
          and df.loc[df.valid_weather, RAIN].ge(0).all(), "domain")


def reverse_pairs(registry):
    project = Transformer.from_crs(4326, 32648, always_xy=True).transform
    lines = {r["segment_id"]+"__"+r["direction_id"]:
             (r["road_name"], LineString([project(*xy) for xy in r["geometry"]["coordinates"]]))
             for r in registry}
    info = {r["segment_id"]+"__"+r["direction_id"]:r for r in registry}
    checks = []
    for a, b in combinations(sorted(lines), 2):
        road, u = lines[a]
        other, v = lines[b]
        if road != other:
            continue
        start = Point(u.coords[0]).distance(Point(v.coords[-1]))
        end = Point(u.coords[-1]).distance(Point(v.coords[0]))
        distance = u.hausdorff_distance(v)
        for code, line in ((a,u),(b,v)):
            check(isclose(line.length, info[code]["length_m"], rel_tol=1e-5), f"length {code}")
        for radius in (25, 50, 100):
            checks.append(dict(a=a, b=b, road=road, start_end_m=start, end_start_m=end,
                               length_a=u.length, length_b=v.length, hausdorff_m=distance,
                               radius_m=radius, matched=max(start,end,distance) <= radius,
                               overlap_a_pct=100*u.intersection(v.buffer(radius)).length/u.length,
                               overlap_b_pct=100*v.intersection(u.buffer(radius)).length/v.length,
                               legal_a=info[a]["legal_direction_status"], legal_b=info[b]["legal_direction_status"],
                               source_a=info[a]["source_direction_status"], source_b=info[b]["source_direction_status"]))
    return tuple((r["a"], r["b"]) for r in checks if r["matched"] and r["radius_m"] == 50), checks
