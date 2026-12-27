"""Shared in-memory types and invariants. No filesystem access."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

ICT = timezone(timedelta(hours=7), "Asia/Ho_Chi_Minh")
SCENARIOS = {"t_minus_5": 5, "t_minus_10": 10}
SEED = 42
FLAGS = dict(scope="SYNTHETIC ONLY", real_data_access=False,
             validation_locked=True, test_locked=True, approval=False)
RAW = "B1_raw"


class Rejected(ValueError):
    """Safe diagnostics, never interpolate untrusted field values."""


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise Rejected(reason)


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


@dataclass(frozen=True, order=True)
class Key:
    route: str
    at: datetime

    @property
    def target(self) -> datetime:
        return self.at + timedelta(minutes=15)


@dataclass(frozen=True)
class Label:
    fold: int
    value: float


@dataclass(frozen=True)
class Prediction:
    value: float
    fallback: bool


@dataclass(frozen=True)
class Source:
    kind: str
    event: datetime
    published: datetime | None
    value: float
    lineage: tuple[str, ...] = ()


@dataclass(frozen=True)
class Split:
    fold: int
    fit: tuple[date, ...]
    score: tuple[date, ...]


Truth = dict[Key, Label]
Series = dict[Key, Prediction]
Panel = dict[tuple[str, str], Series]
