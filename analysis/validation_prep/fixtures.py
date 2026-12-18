"""An artificial November 2031 grid. The label mask precedes predictions."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from random import Random

from .core import ICT, SEED, Key, Label, Split, Truth, require

ROUTES = tuple(f"FAKE_{i:02}" for i in range(12))
DAYS = tuple(date(2031, 11, 19) + timedelta(days=i) for i in range(21) if i != 4)
TRAIN = DAYS[:14]
EVALUATION = DAYS[14:]
LATE_DAY = TRAIN[6]


def instant(day: date, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, 16, tzinfo=ICT) + timedelta(minutes=minute)


def schedule() -> tuple[Split, ...]:
    return tuple(Split(i, TRAIN[:a], TRAIN[a:b])
                 for i, (a, b) in enumerate(((6, 9), (9, 12), (12, 14)), 1))


@dataclass
class Fixture:
    values: dict[Key, float | None]
    candidates: tuple[Key, ...]
    labels: Truth
    weather: dict[Key, float]


def latent(k: Key) -> float:
    """Synthetic signal from the key alone, before applying the missing mask."""
    return (250 + (k.at.toordinal() * 19 + k.at.hour * 7 + k.at.minute * 3
                   + ROUTES.index(k.route) * 11 + SEED) % 501) / 1000


def generate(evaluation: bool = False) -> Fixture:
    rng = Random(SEED + int(evaluation))
    days = EVALUATION if evaluation else TRAIN
    values = {Key(r, instant(d, j * 5)): latent(Key(r, instant(d, j * 5)))
              for d in days for r in ROUTES for j in range(37)}
    candidates = tuple(k for k in values if k.target <= instant(k.at.date(), 180))
    # Fix missing-label quotas by calendar block, independent of any output.
    blocks = [(days, 79)] if evaluation else [
        (days[:6], 95), (days[6:9], 45), (days[9:12], 49), (days[12:], 22)]
    for block, missing in blocks:
        choices = [Key(k.route, k.target) for k in candidates if k.at.date() in block
                   and k.at != instant(LATE_DAY, 5)]
        for k in rng.sample(choices, missing):
            values[k] = None
    folds = {d: s.fold for s in schedule() for d in s.score}
    labels = {k: Label(0 if evaluation else folds.get(k.at.date(), -1), y)
              for k in candidates if (y := values[Key(k.route, k.target)]) is not None}
    if evaluation:
        require(len(candidates) == 2448, "fixture evaluation grid")
    else:
        require((len(values), len(candidates), len(labels)) == (6216, 5712, 5501),
                "fixture train grid")
        require([sum(y.fold == f for y in labels.values()) for f in (1, 2, 3)]
                == [1179, 1175, 794], "fixture fold counts")
    weather = {k: ((k.at.minute + k.at.day) % 9) / 10 for k in values}
    return Fixture(values, candidates, labels, weather)


def oof(train: Fixture) -> Truth:
    return {k: v for k, v in train.labels.items() if v.fold > 0}


def tiny() -> Truth:
    return {Key("FAKE_00", instant(d, i * 5)): Label(f, 0.25)
            for i, (f, d) in enumerate(zip((1, 2, 2), (TRAIN[6], TRAIN[9], TRAIN[9])))}
