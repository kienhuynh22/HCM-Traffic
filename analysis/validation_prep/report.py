"""Only deterministic aggregates leave the temporary fixture boundary."""

from dataclasses import asdict
from pathlib import Path

from .core import FLAGS, RAW, SCENARIOS, SEED, Split, canonical, digest, require
from .csv_v1 import validate
from .fixtures import EVALUATION, TRAIN, generate, oof, schedule
from .mock_run import export, produce, verify_late
from .registry import Frozen, simulated
from .scoring import rehearsal
from .sources import fixture_files, regular


class _Aggregate(dict):
    """Pin the generated aggregate before crossing the reporting boundary."""

    def __init__(self, result: dict):
        super().__init__(result)
        self.pin = digest(canonical(result))


def run_once() -> dict:
    lock = Frozen.seal(simulated())
    configs = {s: lock.dossier for s in SCENARIOS}
    lock.check(configs)
    train = generate()
    truth = oof(train)
    panel, trace = produce(train, train, truth, schedule(), lock)
    late = verify_late(panel)
    blobs = export(panel, truth)
    with fixture_files(blobs) as run:
        scores = validate(run, truth, lock.names, {s: panel[RAW, s] for s in SCENARIOS})
    evaluation = generate(evaluation=True)
    mock, final_trace = produce(train, evaluation, evaluation.labels,
                                (Split(0, TRAIN, EVALUATION),), lock)
    evaluation_scores, order = rehearsal(evaluation.labels, mock, lock, configs)
    return {
        **FLAGS, "seed": SEED, "timezone": "Asia/Ho_Chi_Minh",
        "purpose": "Synthetic contract check only. No operational model selection.",
        "mock_profile_sha256": lock.pin,
        "train": {"rows": len(train.values), "candidates": len(train.candidates),
                  "labels": len(train.labels), "oof": len(truth),
                  "folds": [sum(y.fold == i for y in truth.values()) for i in (1, 2, 3)],
                  "late_fallback_keys": late, "fit_spy": trace},
        "fixture_csv_sha256": {name: digest(b) for name, b in blobs.items()},
        "train_oof_scores": {"|".join(k): asdict(v) for k, v in scores.items()},
        "mock_evaluation": {"days": len(EVALUATION), "candidates": len(evaluation.candidates),
                            "labels": len(evaluation.labels), "fit_spy": final_trace,
                            "primary_mock_order_only": order,
                            "scores": {"|".join(k): asdict(v)
                                       for k, v in evaluation_scores.items()}},
    }


def save(summary: dict) -> Path:
    require(type(summary) is _Aggregate and all(summary.get(k) == v for k, v in FLAGS.items()),
            "invalid synthetic report")
    payload = canonical(summary)
    require(digest(payload) == summary.pin, "modified aggregate")
    directory = Path(__file__).resolve().parents[2]
    for component in (".local", "qa", "phase3b_1_validation_synthetic"):
        directory /= component
        directory.mkdir(exist_ok=True)
        regular(directory, True)
    for i in range(1, 10000):
        target = directory / f"synthetic_only_{i:04}.json"
        try:
            with target.open("xb") as out:
                out.write(payload + b"\n")
            return target
        except FileExistsError:
            continue
    raise FileExistsError("no free report slot")


def repeat() -> dict:
    first = run_once()
    second = run_once()
    hashes = [digest(canonical(x)) for x in (first, second)]
    require(hashes[0] == hashes[1], "non-reproducible simulation")
    return _Aggregate({**first, "run_sha256": hashes})
