"""Isolated entry point. No user paths, real readers, or tuning commands."""
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("synthetic only, no arguments")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

def configure():
    for variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "LOKY_MAX_CPU_COUNT"):
        os.environ[variable] = "1"


import json
import tempfile
from uuid import uuid4
from validation_prep.core import SCENARIOS, canonical, digest, require
from validation_runner.policy import FLAGS, OUT, CODE, PIN, rehearsal, fixture, safe
from validation_runner.data_adapter import synthetic, adapt, labels
from validation_runner.evaluation import evaluate, simulated_order
from validation_runner.run_registry import Registry



def run(root: Path, variant=False) -> dict:
    require(root.parent == OUT and type(variant) is bool, "run directory")
    safe(root, OUT)
    configure()
    from validation_runner.model_adapter import connect, refit, design, predict
    doc = fixture()
    permit = rehearsal(doc, "SYNTHETIC_ONLY")
    api = connect(CODE, doc)
    train, ev = synthetic(False), synthetic(True, variant)
    meta = dict(dataset=digest(canonical([train.fingerprint(), ev.fingerprint()])),
                version=train.version, freeze=PIN, authorization=permit,
                commit=doc["commit"], scenarios=list(SCENARIOS),
                python=sys.version, seed=42)
    reg = Registry(root, meta)
    try:
        reg.advance("AUTHORIZED")
        reg.advance("RUNNING")
        origins = adapt(ev, True)
        panels, fits = {}, {}
        for s, delay in SCENARIOS.items():
            spy = {}
            fit = refit(api, doc, train, delay, spy)
            fits[s] = dict(alpha=fit.alpha, rows={m:len(keys) for m, keys in spy.items()},
                           days=sorted({str(k.at.date()) for keys in spy.values() for k in keys}))
            X = design(api[0], ev, origins, fit.history, delay)
            panels[s] = predict(fit, X)
        reg.advance("LABELS_OPEN")
        truth = labels(ev, origins)
        scores = evaluate(truth, origins, panels)
        reg.advance("SCORED")
        output = dict(**FLAGS, dataset=meta["dataset"], freeze=PIN, fits=fits,
                      origins=len(origins), valid=len(truth), scores=scores,
                      simulated_order=simulated_order(scores))
        output["output_sha256"] = digest(canonical(output))
        reg.advance("COMPLETED", output_sha256=output["output_sha256"], report=output)
        return output
    except Exception as exc:
        reg.advance("FAILED", failed_after=reg.phase, error=type(exc).__name__, review_required=True)
        raise


def save(root: Path, name: str, result: dict):
    import re
    require(".." not in root.parts, "traversal")
    require((root == OUT and re.fullmatch(r"TEST_RESULTS_[0-9a-f]{32}\.json", name))
            or (root.parent == OUT and name in ("SYNTHETIC_RUN.json", "SYNTHETIC_VARIANT.json")),
            "report scope")
    require(all(result.get(k, ...) is v if v is None or type(v) is bool else result.get(k) == v
                for k, v in FLAGS.items()), "unsafe report")
    if root == OUT:
        require(set(result) == set(FLAGS) | {"passed", "skipped"} and
                type(result["passed"]) is int and result["passed"] > 0 and result["skipped"] == 0,
                "test report")
    else:
        require(result.get("output_sha256") == digest(canonical(
            {k: v for k, v in result.items() if k != "output_sha256"})), "output digest")
    path = safe(root / name, OUT)
    require(not path.exists(), "existing report")
    with tempfile.NamedTemporaryFile(dir=root, delete=False, mode="w", encoding="utf8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    try:
        os.link(f.name, path)  # atomic no-clobber on NTFS and POSIX
    finally:
        Path(f.name).unlink()


if __name__ == "__main__":
    safe(OUT, OUT).mkdir(parents=True, exist_ok=True)
    group = OUT / uuid4().hex
    group.mkdir()
    report = run(group)
    save(group, "SYNTHETIC_RUN.json", report)
    print(group, report["valid"], report["output_sha256"])
