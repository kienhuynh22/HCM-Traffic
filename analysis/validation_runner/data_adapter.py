from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite
from validation_prep.core import ICT, Key, Label, Truth, require, canonical, digest
from validation_prep.fixtures import TRAIN, EVALUATION, ROUTES, LATE_DAY, instant, generate

VERSION = "synthetic-2031-v1"


@dataclass(frozen=True)
class Observation:
    key: Key
    ci: float | None
    rain: float | None
    published: datetime | None
    static: tuple = ()
    code: float | None = None


@dataclass(frozen=True)
class Source:
    version: str
    days: tuple
    rows: tuple[Observation, ...]

    def fingerprint(self) -> str:
        return digest(canonical([self.version, [(r.key.route, r.key.at.isoformat(),
                      r.ci, r.rain, r.published.isoformat()) for r in self.rows]]))


def synthetic(evaluation: bool, variant=False) -> Source:
    f = generate(evaluation)
    rows = []
    for k, value in f.values.items():
        late = k.at == instant(LATE_DAY)
        pub = k.at + timedelta(seconds=363 if late else 0)
        if variant and evaluation and k == Key(ROUTES[0], instant(EVALUATION[0], 180)):
            value = None if value is not None else 0.25
        rows.append(Observation(k, value, None if k.at.minute == 45 else f.weather[k], pub))
    return Source(VERSION, EVALUATION if evaluation else TRAIN, tuple(rows))


def adapt(src: Source, evaluation: bool) -> tuple[Key, ...]:
    from .analytical import VERSION as ANALYTICAL, FIT, EVAL
    if src.version == ANALYTICAL:
        days = EVAL if evaluation else FIT
        require(src.days == days and FIT[-1] < EVAL[0], "analytical split")
        return tuple(r.key for r in src.rows if r.key.target <= instant(r.key.at.date(), 180))
    days = EVALUATION if evaluation else TRAIN
    require(src.version == VERSION and src.days == days and TRAIN[-1] < EVALUATION[0], "split")
    grid = tuple(Key(r, instant(d, i*5)) for d in days for r in ROUTES for i in range(37))
    require(len(grid) == len(src.rows), "grid length")
    for k, row in zip(grid, src.rows):
        require(type(row) is Observation and row.key == k and row.key.at.tzinfo == ICT,
                "schema, calendar, order or duplicate")
        require(type(row.published) is datetime and row.published.tzinfo == ICT
                and row.published >= k.at, "publication")
        for n in (row.ci, row.rain):
            require(n is None or (type(n) is float and isfinite(n) and n >= 0), "number")
        require(row.ci is None or row.ci <= 1, "CI")
    return tuple(k for k in grid if k.target <= instant(k.at.date(), 180))


def labels(src: Source, keys: tuple[Key, ...]) -> Truth:
    values = {r.key: r.ci for r in src.rows}
    return {k: Label(0, y) for k in keys if (y := values[Key(k.route, k.target)]) is not None}
