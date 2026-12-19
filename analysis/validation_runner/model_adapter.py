"""Dependency-injected, pinned modeling API. No import of either training CLI."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import sys
import numpy as np
import pandas as pd
import sklearn
from validation_prep.core import digest, require, Key, Prediction, RAW
from .policy import ORDER, REF, verify, CODE, safe
from .data_adapter import Source, adapt, labels, TRAIN, VERSION
from .analytical import FIT


class Predictor(Protocol):
    def predict(self, X: pd.DataFrame) -> np.ndarray: ...


def connect(directory: Path, doc: dict):
    verify(doc)
    require(sys.version_info[:3] == (3, 13, 5) and
            (np.__version__, pd.__version__, sklearn.__version__) ==
            ("2.1.3", "2.2.3", "1.6.1"), "modeling runtime")
    from types import ModuleType
    require(directory == CODE, "unexpected source")
    sources = {}
    for name, sha in doc["hashes"].items():
        blob = safe(directory / (name + ".py"), CODE).read_bytes()
        require(digest(blob) == sha, "source mismatch")
        sources[name] = blob
    # Execute exactly the verified bytes. No sys.path lookup or cached bytecode.
    package = "_ds111_pinned"
    loaded = {}
    try:
        for name in ("__init__", "data", "features", "models", "phase3b1"):
            key = package if name == "__init__" else package + "." + name
            require(key not in sys.modules, "preloaded module")
            mod = ModuleType(key)
            mod.__package__ = package
            mod.__file__ = str(directory / (name + ".py"))
            if key == package:
                mod.__path__ = []
            loaded[name] = sys.modules[key] = mod
            exec(compile(sources[name], mod.__file__, "exec"), mod.__dict__)
    finally:
        for mod in loaded.values():
            sys.modules.pop(mod.__name__, None)
    features, models, phase3b1 = (loaded[n] for n in ("features", "models", "phase3b1"))
    require(features.ALL_FEATURE_COLUMNS == doc["features"], "feature order")
    return features, models, phase3b1


def frame(src: Source) -> pd.DataFrame:
    records = []
    for row in src.rows:
        k = row.key
        t = k.at
        if src.version == VERSION:
            i = int(k.route[-2:])
            static = ("fake", 2+i%3, i, i%4, 500+i*30)
            code = 51 if row.rain else 0
        else:
            static, code = row.static, row.code
        records.append(dict(local_date=t.date().isoformat(), time_slot=t.strftime("%H:%M"),
            slot_minutes=t.hour*60+t.minute, segment_direction_id=k.route,
            day_type="weekend" if t.weekday() >= 5 else "weekday", road_type=static[0],
            lanes_mean=static[1], junction_count=static[2], signal_count=static[3], segment_length_m=static[4],
            valid_ci=row.ci is not None, ci=row.ci, valid_weather=row.rain is not None,
            precipitation_mm=row.rain, weather_code=code,
            published=None if row.published is None else (row.published-t.replace(hour=0, minute=0)).total_seconds()/60))
    return pd.DataFrame(records)


def design(features, src: Source, keys: tuple[Key, ...], history: pd.DataFrame,
           delay: int, publication=False) -> pd.DataFrame:
    require(keys == adapt(src, src.days not in (TRAIN, FIT)), "misaligned origins")
    require(not publication or all(r.published for r in src.rows), "publication unavailable")
    raw = frame(src)
    samples = raw.loc[raw.slot_minutes <= 1125].copy()
    samples["target_slot"] = [k.target.strftime("%H:%M") for k in keys]
    samples["observation_id"] = samples.index
    samples["target_observation_id"] = samples.index + 3
    samples["target_ci"] = np.nan  # required column, never provide an evaluation label
    base = features.build_base_features(raw, samples, delay_minutes=delay,
                                        available_at_col="published" if publication else None)
    x = features.add_causal_history_features(history, base)[features.ALL_FEATURE_COLUMNS].copy()
    x.index = list(keys)
    return x


@dataclass(frozen=True)
class Fitted:
    delay: int
    history: pd.DataFrame
    alpha: float
    pipes: dict[str, Predictor]


def refit(api, doc: dict, train: Source, delay: int, spy: dict) -> Fitted:
    verify(doc)
    features, models, ml = api
    keys = adapt(train, False)
    truth = labels(train, keys)
    history = frame(train)
    X = design(features, train, keys, history, delay).loc[list(truth)]
    y = pd.Series([truth[k].value for k in X.index], index=X.index)
    both = X.ci_last_avail.notna() & X.hist_ci_route_slot_mean.notna()
    spy[ORDER[0]] = tuple(X.index[both])
    alpha = models.fit_hybrid_alpha(X.assign(target_ci=y))
    pipes = {}
    for m, family in zip((*ORDER[1:], "Ridge_ref"), ("ridge", "rf", "hgb", "ridge")):
        cfg = doc["eligible"].get(m, dict(config_id="ridge_ref", params={"alpha": 1.0}))
        spec = ml.GridSpec(family, cfg["config_id"], 0, cfg["params"])
        estimator = ml.build_estimator(spec, seed=doc["seed"])
        spy[m] = tuple(X.index)
        pipes[m] = estimator.fit(X, y)
    return Fitted(delay, history, float(alpha), pipes)


def predict(fit: Fitted, X: pd.DataFrame) -> dict:
    require(X.index.is_unique, "duplicate decisions")
    out = {m: {} for m in ORDER + REF}
    for k, p, h in zip(X.index, X.ci_last_avail, X.hist_ci_route_slot_mean):
        missing = bool(pd.isna(p))
        if not missing:
            out[RAW][k] = Prediction(p, False)
        out["B2_hist_mean"][k] = Prediction(h, False)
        out["B1_fallback"][k] = Prediction(h if missing else p, missing)
        out[ORDER[0]][k] = Prediction(h if missing else h+fit.alpha*(p-h), missing)
    for m, estimator in fit.pipes.items():
        out[m] = {k: Prediction(float(y), False) for k, y in
                  zip(X.index, np.clip(estimator.predict(X), 0, 1), strict=True)}
    return out
