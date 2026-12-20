"""CSV v1 consumer. Verify the run manifest before invoking parse_tables."""

import csv
import io
import math
import re
from collections.abc import Iterator

from .core import Panel, Prediction, RAW, Rejected, SCENARIOS, Series, Truth, require
from .scoring import Score, summarize
from .sources import FILES, _Run

METRICS, PREDICTIONS = FILES
PREFIX = "mo_hinh,tap,scenario,fold,"
HEADERS = {
    METRICS: PREFIX + "chi_so,gia_tri,n",
    PREDICTIONS: PREFIX + "segment_direction_id,local_date,time_slot,target_time,"
    "y_that,y_du_doan,is_fallback",
}
MEASURES = {"MAE": "mae", "RMSE": "rmse", "coverage": "coverage"}


def rows(name: str, blob: bytes) -> Iterator[tuple[str, list[str]]]:
    try:
        text = blob.decode("utf-8")
    except UnicodeError:
        raise Rejected(name + ": UTF-8") from None
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    header = HEADERS[name].split(",")
    try:
        require(next(reader, None) == header, name + ": header")
        for line in reader:
            loc = f"{name}:{reader.line_num}: "
            require(len(line) == len(header), loc + "width")
            yield loc, line
    except csv.Error:
        raise Rejected(f"{name}:{reader.line_num}: CSV syntax") from None


def number(text: str, loc: str) -> float:
    require(bool(re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?",
                              text)), loc + " numeric format")
    value = float(text)
    require(math.isfinite(value), loc + " nonfinite")
    return value


def group(line: list[str], loc: str, names: tuple[str, ...], metrics: bool) -> tuple:
    m, tap, scenario, fold = line[:4]
    require(m in names and (metrics or m != RAW), loc + "mo_hinh")
    require(tap == "train_oof", loc + "tap")
    require(scenario in SCENARIOS, loc + "scenario")
    require(fold in ("1", "2", "3") or (metrics and fold == "all"), loc + "fold")
    return m, scenario, fold


def parse_tables(blobs: dict[str, bytes], truth: Truth, names: tuple[str, ...],
                 raw_reference: dict[str, Series]) -> dict[tuple, Score]:
    """In-memory contract. Raw predictions come from a separate diagnostic reference."""
    require(set(blobs) == set(FILES), "CSV inventory")
    require({y.fold for y in truth.values()} == {1, 2, 3}, "train OOF only")
    require(isinstance(raw_reference, dict) and set(raw_reference) == set(SCENARIOS),
            "raw reference required for both scenarios")
    lookup = {(k.route, k.at.date().isoformat(), k.at.strftime("%H:%M")): k for k in truth}
    routes, days, slots = map(set, zip(*lookup))
    panel: Panel = {(RAW, s): v for s, v in raw_reference.items()}
    for loc, line in rows(PREDICTIONS, blobs[PREDICTIONS]):
        m, s, f = group(line, loc, names, False)
        route, day, slot, target, y, estimate, flag = line[4:]
        require(route in routes, loc + "segment_direction_id")
        require(day in days, loc + "local_date")
        require(slot in slots, loc + "time_slot")
        k = lookup.get((route, day, slot))
        require(k is not None, loc + "unexpected key")
        require(str(truth[k].fold) == f, loc + "fold/date")
        require(target == k.target.strftime("%H:%M"), loc + "target_time")
        require(flag in ("0", "1"), loc + "is_fallback")
        require(number(y, loc + "y_that") == truth[k].value, loc + "y_that mismatch")
        series = panel.setdefault((m, s), {})
        require(k not in series, loc + "duplicate prediction")
        series[k] = Prediction(number(estimate, loc + "y_du_doan"), flag == "1")

    scores = summarize(truth, panel, names)
    pending = {(*key, metric) for key in scores for metric in MEASURES}
    for loc, line in rows(METRICS, blobs[METRICS]):
        key = group(line, loc, names, True)
        metric, v, n = line[4:]
        require(metric in MEASURES, loc + "chi_so")
        item = (*key, metric)
        require(item in pending, loc + "duplicate or extra metric")
        pending.remove(item)
        expected = scores[key]
        require(n == str(expected.n), loc + "n mismatch")
        value = number(v, loc + "gia_tri")
        require(value >= 0 and (metric != "coverage" or value <= 1), loc + "gia_tri range")
        require(abs(value - getattr(expected, MEASURES[metric])) <= 1e-6,
                loc + "gia_tri mismatch")
    require(not pending, METRICS + ": missing metric")
    return scores


def validate(run: _Run, truth: Truth, names: tuple[str, ...],
             raw_reference: dict[str, Series]) -> dict[tuple, Score]:
    require(type(run) is _Run, "unknown source")
    return parse_tables(run.verified(), truth, names, raw_reference)
