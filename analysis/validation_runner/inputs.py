"""Verified in-memory conversion. No partition discovery."""

from validation_prep.core import digest, require
from .analytical import EVAL, VERSION, MASKS, decode
from .policy import ROOT, safe

BASE = ROOT / "data/processed"
TRAIN_PATH = BASE / VERSION / "train/analytical.csv"
PART = BASE / "20261213_main12_v1/validation"
FILES = ("observations_full.csv", "calendar.csv", "collector13_exceptions.csv")
STATIC = ["segment_direction_id", "segment_id", "direction_id", "road_name",
          "direction_label", "road_type", "segment_length_m", "lanes_mean",
          "junction_count", "signal_count", "oneway"]


def checked(blob: bytes, expected: str) -> bytes:
    require(digest(blob) == expected, "input digest")
    return blob


def load_train(expected):
    from phase2a.schema import frame, ROUTE
    blob = checked(safe(TRAIN_PATH, BASE).read_bytes(), expected)
    raw = frame(blob)
    require(list(raw)[-7:] == MASKS, "mask order")
    routes = raw[STATIC].drop_duplicates()
    require(len(routes) == routes[ROUTE].nunique() == 12 and
            "P_0f0190d731b07ef2__B_TO_A" not in set(routes[ROUTE]), "scope")
    meta = dict(version=VERSION, registry_version="main13_20261117_869a0f5a",
                sha256={"train": expected}, routes={
                    r.segment_direction_id: [r.road_type, float(r.lanes_mean),
                        int(r.junction_count), int(r.signal_count), float(r.segment_length_m)]
                    for r in routes.itertuples()})
    return decode(blob, "train", meta), routes, meta, raw


def analytical(raw, routes, exceptions, days):
    import pandas as pd
    from phase2a.schema import DICTIONARY, KEY, ROUTE, SLOTS, normalize, grid, temporal
    from phase2a.quality import evaluate
    dates = {d.isoformat() for d in days}
    grid(raw, routes[ROUTE], dates)
    x = normalize(raw, pd.read_csv(DICTIONARY, sep="\t"))
    for row in x.itertuples():
        temporal(row)
    ex = exceptions.set_index(KEY[:2]).collector13_status
    require(ex.index.is_unique and all(d in dates and t in SLOTS for d, t in ex.index)
            and set(ex) <= {"missed", "partial", "interrupted"}, "exceptions")
    status = ex.reindex(pd.MultiIndex.from_frame(raw[KEY[:2]]), fill_value="complete")
    status.index = raw.index
    for state, reason in (("missed", "MISSING_CAPTURE"), ("partial", "PARTIAL_CAPTURE")):
        require(status.eq(state).equals(raw.quality_reason_codes.str.split(";").map(
            lambda codes: reason in codes)), "capture state")
    masks, _, _ = evaluate(raw, x, routes, status)
    require(list(masks) == MASKS, "mask contract")
    return raw.join(masks.astype(str).apply(lambda c: c.str.lower()))


def verify_manifest(manifest, release):
    require(manifest["version"] == VERSION and manifest["split"] == "validation"
            and manifest["train"] == release["train_sha256"]
            and set(manifest["files"]) == set(FILES), "manifest binding")
    import re
    require(all(re.fullmatch("[a-f0-9]{64}", h) for h in manifest["files"].values()),
            "source sha256")


def validation_inputs(manifest, release, registry):
    """Only called after independent receipts and reservation."""
    from . import policy
    from .run_registry import SharedRegistry
    from validation_prep.core import canonical
    authority = policy.TRUSTED_AUTHORITY
    fp = policy.fingerprint(release)
    require(authority is not None and fp == policy.TRUSTED_RELEASE
            and type(registry) is SharedRegistry and registry.phase == "RUNNING"
            and authority.freeze_receipt(fp)
            and authority.access_receipt(fp, "validation", registry.meta["run_id"])
            and digest(canonical(manifest)) == authority.manifest_digest == registry.meta["dataset"],
            "unauthorized input")
    from phase2a.schema import frame
    verify_manifest(manifest, release)
    train, routes, meta, _ = load_train(manifest["train"])
    raw, cal, ex = (frame(checked(safe(PART/name, PART).read_bytes(), manifest["files"][name])) for name in FILES)
    require(cal.local_date.tolist() == [d.isoformat() for d in EVAL]
            and cal.split.eq("validation").all() and cal.status.eq("captured").all()
            and cal.expected.eq("444").all() and cal.exported.eq("444").all(), "calendar")
    table = analytical(raw, routes, ex, EVAL)
    blob = table.to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
    meta["sha256"]["validation"] = digest(blob)
    return train, decode(blob, "validation", meta), meta["sha256"]["validation"]
