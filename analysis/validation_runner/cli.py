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
from validation_runner.policy import FLAGS, OUT, CODE, PIN, rehearsal, fixture, safe, verify
from validation_runner.data_adapter import synthetic, adapt, labels
from validation_runner.evaluation import evaluate, simulated_order
from validation_runner.run_registry import Registry



def run(root: Path, variant=False) -> dict:
    require(root.parent == OUT and type(variant) is bool, "run directory")
    safe(root, OUT)
    configure()
    from validation_runner.model_adapter import connect
    doc = fixture()
    permit = rehearsal(doc, "SYNTHETIC_ONLY")
    api = connect(CODE, doc)
    train, ev = synthetic(False), synthetic(True, variant)
    meta = dict(dataset=digest(canonical([train.fingerprint(), ev.fingerprint()])),
                version=train.version, freeze=PIN, authorization=permit,
                commit=doc["commit"], scenarios=list(SCENARIOS),
                python=sys.version, seed=42)
    reg = Registry(root, meta)
    reg.advance('AUTHORIZED')
    reg.advance('RUNNING')
    return execute(reg, meta, api, doc, train, ev)


def authorized_run(release, run_id):
    from .policy import TRUSTED_RELEASE, TRUSTED_AUTHORITY
    from .run_registry import SharedRegistry
    from .inputs import verify_manifest, validation_inputs
    # Second boundary prevents direct invocation of this continuation.
    if TRUSTED_RELEASE is None or TRUSTED_AUTHORITY is None:
        raise PermissionError("not provisioned")
    from .policy import fingerprint
    fp = fingerprint(release)
    require(fp == TRUSTED_RELEASE and TRUSTED_AUTHORITY.freeze_receipt(fp)
            and TRUSTED_AUTHORITY.access_receipt(fp, "validation", run_id), "grant")
    from validation_runner.model_adapter import connect
    config = fixture()
    api = connect(CODE, config)
    manifest = TRUSTED_AUTHORITY.manifest(fp, run_id)
    verify_manifest(manifest, release)
    require(TRUSTED_AUTHORITY.manifest_digest == digest(canonical(manifest)), "manifest receipt")
    meta = dict(dataset=digest(canonical(manifest)), freeze=fp, run_id=run_id,
                commit=CODE.name, authorization=run_id, scenarios=list(SCENARIOS),
                python=sys.version)
    reg = SharedRegistry(meta)

    try:
        reg.advance("AUTHORIZED")
        reg.advance("RUNNING", source_access_may_begin=True)
        train, ev, meta["analytical_sha256"] = validation_inputs(manifest, release, reg)
    except Exception as exc:
        reg.advance("FAILED", failed_after=reg.phase, error=type(exc).__name__, review_required=True)
        raise
    return execute(reg, meta, api, config, train, ev)


def execute(reg, meta, api, doc, train, ev):
    from validation_runner.model_adapter import refit, design, predict
    try:
        verify(doc)
        origins = adapt(ev, True)
        panels, fits = {}, {}
        for s, delay in SCENARIOS.items():
            spy = {}
            fit = refit(api, doc, train, delay, spy)
            fits[s] = dict(alpha=fit.alpha, rows={m:len(keys) for m, keys in spy.items()},
                           days=sorted({str(k.at.date()) for keys in spy.values() for k in keys}))
            X = design(api[0], ev, origins, fit.history, delay)
            panels[s] = predict(fit, X)
        reg.advance("LABELS_OPEN", analytical_sha256=meta.get("analytical_sha256"))
        truth = labels(ev, origins)
        scores = evaluate(truth, origins, panels)
        reg.advance("SCORED")
        order_field = "simulated_order" if reg.flags == FLAGS else "validation_order"
        output = dict(**reg.flags, dataset=meta["dataset"], freeze=meta["freeze"], fits=fits,
                      origins=len(origins), valid=len(truth), scores=scores,
                      **{order_field: simulated_order(scores)})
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
