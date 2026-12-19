"""Frozen RF and three references. No test I/O."""
import json
import pickle
import subprocess
import sys
from datetime import timedelta
from itertools import product
from importlib.metadata import version

from validation_prep.core import SCENARIOS, ICT, Key, canonical, digest, require
from validation_prep.fixtures import DAYS, ROUTES, instant
from validation_runner import model_adapter as ma, inputs
from validation_runner.analytical import FIT, EVAL, VERSION, decode
from validation_runner.data_adapter import Source, labels, VERSION as FAKE
from validation_runner.policy import QA, ROOT, CODE, COMMIT, fixture, fingerprint, safe

WINNER = "RF_selected"
PIN = "b11415bdadf619a6ff9aba9e34bb54385105eb3f875178d698d3eba7840974fb"
PREP = QA / "phase4_preparation_20261219"
OUTPUT = QA / "phase4_fitted"
SCOPE = "a5c7cb7c3d87e13d29bf3335dc4d43ff736ad5e44b12c82ea518e6767b5af248"
REFS = ("B3_hybrid", "B1_fallback", "B2_hist_mean")


def combine(first, second):
    fake = first.version == FAKE
    days = DAYS if fake else FIT + EVAL
    require(first.version == second.version and first.version in (VERSION, FAKE)
            and first.days == days[:14] and second.days == days[14:], "fit partitions")
    return Source(first.version, days, first.rows + second.rows)


def grid(src, days):
    routes = sorted({r.key.route for r in src.rows})
    require(len(routes) == 12 and src.days == days and
            (src.version != FAKE or tuple(routes) == ROUTES), "scope")
    expected = tuple(Key(r, instant(d, 5*i)) for d in days for r in routes for i in range(37))
    require(tuple(r.key for r in src.rows) == expected and
            all(r.key.at.tzinfo == ICT for r in src.rows), "ordered grid")
    return tuple(k for k in expected if k.target <= instant(k.at.date(), 180))


def design(features, src, origins, history, delay):
    # Same pinned feature API as validation. Its adapter only accepts 14/6 days.
    raw = ma.frame(src)
    samples = raw.loc[raw.slot_minutes <= 1125].copy()
    samples["target_slot"] = [k.target.strftime("%H:%M") for k in origins]
    samples["observation_id"] = samples.index
    samples["target_observation_id"] = samples.index + 3
    samples["target_ci"] = ma.np.nan
    base = features.build_base_features(raw, samples, delay_minutes=delay, available_at_col=None)
    x = features.add_causal_history_features(history, base)[fixture()["features"]].copy()
    x.index = list(origins)
    return x


def fit(api, src):
    keys = grid(src, DAYS if src.version == FAKE else FIT + EVAL)
    truth = labels(src, keys)
    if src.version == VERSION:
        require((len(src.rows), len(keys), len(truth)) == (8880, 8160, 7850), "review counts")
    require({k.at.date() for k in truth} == set(src.days), "incomplete fit days")
    history = ma.frame(src)[["local_date", "segment_direction_id", "time_slot",
                             "day_type", "ci", "valid_ci"]].copy()
    config = fixture()["eligible"][WINNER]
    features, baseline, ml = api
    models, alphas = {}, {}
    for scenario, delay in SCENARIOS.items():
        x = design(features, src, keys, history, delay).loc[list(truth)]
        y = ma.pd.Series([truth[k].value for k in x.index], index=x.index)
        both = x.ci_last_avail.notna() & x.hist_ci_route_slot_mean.notna()
        alpha = float(baseline.fit_hybrid_alpha(x.assign(target_ci=y)))
        require(0 <= alpha <= 1 and both.any(), "hybrid")
        alphas[scenario] = dict(alpha=alpha, pairs=int(both.sum()))
        spec = ml.GridSpec("rf", config["config_id"], 0, config["params"])
        models[scenario] = ml.build_estimator(spec, seed=42).fit(x, y)
    # Resolve the full fit hierarchy once for every possible future calendar key.
    lookup = ma.pd.DataFrame(product(sorted(history.segment_direction_id.unique()),
                                     sorted(history.time_slot.unique()), ("weekday", "weekend")),
                             columns=["segment_direction_id", "target_slot", "day_type"])
    lookup["local_date"] = str(src.days[-1]+timedelta(days=1))
    frozen = features.add_causal_history_features(history, lookup)
    require(frozen.hist_ci_route_slot_mean.between(0, 1).all(), "historical aggregate")
    h = {"|".join((r.segment_direction_id, r.target_slot, r.day_type)): r.hist_ci_route_slot_mean
         for r in frozen.itertuples()}
    return models, history, dict(days=list(map(str, src.days)), observations=len(src.rows),
                                 frozen_h=h,
                                 origins=len(keys), labels=len(truth), hybrid=alphas,
                                 missing_ci=sum(r.ci is None for r in src.rows),
                                 missing_weather=sum(r.rain is None for r in src.rows))


def save_bundle(folder, fitted, dataset, freeze, dependencies):
    models, history, counts = fitted
    folder.mkdir()
    hashes = {}
    for name, obj in dict(models, history=history).items():
        blob = pickle.dumps(obj, protocol=5)
        with (folder / (name+".pkl")).open("xb") as stream:
            stream.write(blob)
        hashes[name] = digest(blob)
    record = dict(model=WINNER, features=fixture()["features"], source=COMMIT,
                  training=dataset, methodology=freeze, dependencies=dependencies,
                  counts=counts, scenarios=SCENARIOS, hashes=hashes, references=REFS,
                  scope=SCOPE, config=fixture()["eligible"][WINNER], seed=42)
    with (folder / "manifest.json").open("xb") as stream:
        stream.write(canonical(record))
    return digest(canonical(record))


def verify_bundle(folder, trusted_digest):
    def read(name):
        return safe(folder / name, QA).read_bytes()
    blob = read("manifest.json")
    require(digest(blob) == trusted_digest, "bundle pin")
    record = json.loads(blob)
    hashes = record["hashes"]
    require(set(hashes) == set(SCENARIOS) | {"history"}, "components")
    parts = {name: read(name+".pkl") for name in hashes}
    for name, expected in hashes.items():
        require(digest(parts[name]) == expected, "component digest")
    return record, parts


def load_verified(folder, trusted_digest):
    # Only call with a digest from the operator anchor or the just-written manifest.
    record, parts = verify_bundle(folder, trusted_digest)
    require(record["model"] == WINNER and record["features"] == fixture()["features"]
            and record["scope"] == SCOPE and record["source"] == COMMIT
            and record["references"] == list(REFS) and record["scenarios"] == SCENARIOS,
            "bundle contract")
    return record, {k: pickle.loads(b) for k, b in parts.items()}


def parity(models, loaded, params):
    names = fixture()["features"]
    probe = ma.pd.DataFrame({k: [0.0, ma.np.nan, 0.5] if i < 29 else
                             ["fixture", "unknown", "demo"] for i, k in enumerate(names)})
    for s, model in models.items():
        require(list(loaded[s].feature_names_in_) == names and
                loaded[s]["rf"].get_params() == params and
                ma.np.array_equal(model.predict(probe), loaded[s].predict(probe)), "parity")


def refit_only():
    """Requires independent operator files. Never accept CLI-supplied paths or pins."""
    def read(path):
        return json.loads(safe(path, QA).read_bytes())

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()

    doc = read(PREP / "FINAL_MODEL_FREEZE.json")
    require(doc["fingerprint"] == fingerprint(doc) == PIN, "methodology")
    pin = read(QA / "operator/final_refit_pin.json")
    grant = read(QA / "final_refit_grant.json")
    require(pin["sha256"] == digest(canonical(grant)) and grant == dict(
        authorized=True, scope="final_refit_only", test_authorized=False,
        freeze=PIN, runner=git("rev-parse", "HEAD"), manifest=doc["manifest"])
        and not git("status", "--porcelain", "--", "analysis"), "refit authorization")
    manifest = read(QA / "phase3b2_validation_20261219/VALIDATION_INPUT_MANIFEST.json")
    require(digest(canonical(manifest)) == doc["manifest"], "training manifest")
    require(sys.version.split()[0] == doc["python"] and
            all(version(k) == v for k, v in doc["dependencies"].items()), "runtime")
    require(not safe(OUTPUT, QA).exists(), "existing fit")
    from validation_runner.cli import configure
    configure()
    api = ma.connect(CODE, fixture())
    with safe(QA / "final_refit_reservation.json", QA).open("xb") as f:
        f.write(canonical(grant))
    def training_source(manifest, expected):
        from phase2a.schema import frame
        train, routes, meta, _ = inputs.load_train(manifest["train"])
        raw, cal, ex = (frame(inputs.checked(safe(inputs.PART/n, inputs.PART).read_bytes(),
                                              manifest["files"][n])) for n in inputs.FILES)
        require(cal.local_date.tolist() == list(map(str, EVAL)) and cal.split.eq("validation").all()
                and cal.status.eq("captured").all() and cal.expected.eq("444").all()
                and cal.exported.eq("444").all(), "calendar")
        table = inputs.analytical(raw, routes, ex, EVAL)
        blob = table.to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
        meta["sha256"]["validation"] = expected
        return combine(train, decode(blob, "validation", meta)), routes

    src, routes = training_source(manifest, doc["validation_analytical"])
    require(src.version == VERSION, "production data only")
    fitted = fit(api, src)
    fitted[2].update(runner=grant["runner"], routes=routes.to_dict("records"),
                     analytical_sha256=doc["validation_analytical"])
    deps = dict(doc["dependencies"], python=doc["python"])
    key = save_bundle(OUTPUT, fitted, doc["manifest"], PIN, deps)
    record, loaded = load_verified(OUTPUT, key)
    parity(fitted[0], loaded, doc["parameters"])
    require(loaded["history"].equals(fitted[1]), "history parity")
    with (OUTPUT / "verified.json").open("xb") as stream:
        stream.write(canonical(dict(bundle=key, parity=True, runner=grant["runner"])))
    return key
