"""Point-in-time checks. The fit recorder has no access to model labels."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .core import ICT, SCENARIOS, Key, Source, Split, require
from .fixtures import EVALUATION, LATE_DAY, ROUTES, TRAIN, Fixture, instant, schedule
from statistics import fmean

STAGES = ("preprocessing", "imputer", "B3_alpha", "mock_model")
DYNAMIC = ("traffic", "weather", "spatial")


def cutoff(k: Key, scenario: str) -> datetime:
    require(scenario in SCENARIOS, "unknown scenario")
    return k.at - timedelta(minutes=SCENARIOS[scenario])


def available(k: Key, scenario: str, source: Source) -> bool:
    require(source.kind in DYNAMIC and all(x in DYNAMIC for x in source.lineage),
            "forbidden feature lineage")
    limit = cutoff(k, scenario)
    event = source.event
    require(event.tzinfo is not None, "naive event")
    if source.published is not None:
        require(source.published.tzinfo is not None and source.published >= event,
                "invalid publication")
        if source.published > k.at:
            return False
    return instant(k.at.astimezone(ICT).date()) <= event <= limit


def exact_lag(k: Key, scenario: str, stream: dict[datetime, Source]) -> float | None:
    """Stream already scoped to one route and one kind. Never shift by row."""
    limit = cutoff(k, scenario)
    item = stream.get(limit)
    if item is None:
        return None
    require(item.event == limit, "wrong lag timestamp")
    return item.value if available(k, scenario, item) else None


def _lag(k: Key, scenario: str, x: float | None, kind: str,
         publication: bool = True) -> float | None:
    u = cutoff(k, scenario)
    if x is None:
        return None
    published = None
    if publication:
        published = u + timedelta(seconds=363 if u == instant(LATE_DAY) else 15)
    return exact_lag(k, scenario, {u: Source(kind, u, published, x)})


def traffic(k: Key, scenario: str, values: dict[Key, float | None],
            publication: bool = True) -> float | None:
    return _lag(k, scenario, values.get(Key(k.route, cutoff(k, scenario))),
                "traffic", publication)


def probe_inputs(k: Key, scenario: str, source: Fixture) -> tuple[float | None, ...]:
    """Exact event lookups only. Synthetic sources share one publication clock."""
    u = cutoff(k, scenario)
    others = [v for route in ROUTES if route != k.route
              and (v := source.values.get(Key(route, u))) is not None]
    return (traffic(k, scenario, source.values),
            _lag(k, scenario, source.weather.get(Key(k.route, u)), "weather"),
            _lag(k, scenario, fmean(others) if others else None, "spatial"))


def history_days(split: Split, day: date) -> tuple[date, ...]:
    return tuple(d for d in split.fit if d < day)


def verify_history(split: Split, day: date, sources: tuple[date, ...]) -> None:
    require(set(sources) <= set(history_days(split, day)), "history outside prior fit days")


@dataclass
class FitSpy:
    split: Split
    calls: dict[str, tuple[date, ...]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        s = self.split
        require(bool(s.fit and s.score) and max(s.fit) < min(s.score), "fit/score overlap")
        require(s in (*schedule(), Split(0, TRAIN, EVALUATION)), "wrong split")

    def record(self, stage: str, days: tuple[date, ...]) -> None:
        require(stage in STAGES and stage not in self.calls, "invalid or repeated fit")
        require(days == self.split.fit, "fit outside allowed days")
        self.calls[stage] = days

    def check(self) -> None:
        require(self.calls == dict.fromkeys(STAGES, self.split.fit), "incomplete fit trace")
