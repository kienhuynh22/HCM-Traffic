import json
from pathlib import Path
from typing import Protocol
from validation_prep.core import digest, require

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / ".local/qa"
OUT = QA / "phase3b1_validation_runner_synthetic"
COMMIT = "b75ae9f6d9cd52830b6edbecca5df89147c956a9"
CODE = ROOT / ".local/synthetic_ml" / COMMIT
ORDER = ("B3_hybrid", "Ridge_selected", "RF_selected", "HGB_selected")
REF = ("B1_raw", "B1_fallback", "B2_hist_mean", "Ridge_ref")
FLAGS = dict(scope="SYNTHETIC_ONLY", real_data_access=False,
             candidate_freeze_approved=False, validation_locked=True,
             test_locked=True, real_winner=None)


def fingerprint(doc: dict) -> str:
    payload = {k: v for k, v in doc.items() if k != "fingerprint"}
    return digest(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode())


def fixture() -> dict:
    """Public test contract only. No private approval, dataset or release artifact."""
    return dict(
        version=2, status="DRAFT", approval=False, scope="SYNTHETIC_ONLY",
        commit=COMMIT, seed=42, horizon=15, latency="fixed",
        delays={"t_minus_5": 5, "t_minus_10": 10}, coverage=1,
        order=list(ORDER), reference_only=list(REF),
        ranking=["t_minus_5", "MAE", "RMSE", "order"],
        preprocessing="median+scaled Ridge, median RF, native HGB, mode+OHE",
        fallback=["B1_fallback", "B3_hybrid"], refit="14 prior days, frozen H",
        eligible={
            ORDER[0]: {"alpha": "fit clipped OLS"},
            ORDER[1]: dict(config_id="ridge_a0.1", params=dict(alpha=0.1)),
            ORDER[2]: dict(config_id="rf_d10_l15_sqrt", params=dict(
                n_estimators=200, max_depth=10, min_samples_leaf=15, max_features="sqrt")),
            ORDER[3]: dict(config_id="hgb_d3_i100_lr005", params=dict(
                max_depth=3, max_iter=100, learning_rate=0.05, min_samples_leaf=20,
                l2_regularization=1.0))},
        features="""minutes_since_1600 target_minutes_since_1600 time_sin time_cos is_weekend
            segment_length_m lanes_mean junction_count signal_count signal_density_per_km
            ci_lag_1 ci_lag_2 ci_lag_3 ci_last_avail ci_obs_age_min ci_roll_mean_15m
            ci_roll_std_15m ci_delta_10m ind_session_start ind_missing_early_session
            ind_missing_exact_has_older ind_has_exact_lag ind_has_all_3_lags
            cluster_ci_mean_avail route_vs_cluster_diff precip_avail_mm is_raining_avail
            hist_ci_route_slot_mean hist_has_prior_day segment_direction_id road_type
            weather_group_avail""".split(),
        hashes={
            "__init__": "700268c337af33c31711d0e674485025b2cd8b2bb9ab1ec1c088f7efda74483c",
            "data": "cb9c63fa95dc455e49f0ea29def955fa4a6877b9b9078809927b90a33d3d0e0e",
            "features": "de166b31218d99ab110518d949780422e7e8f41ce01ae8676b1d3a1d103337fd",
            "models": "17e669fb21c74f8b073e94d14f0f9fc67a81d794268a372b7869d9c165347328",
            "phase3b1": "c62af8067d02fecb0149f4584ff11588c1f6443b53eab887ddcd8b1e96083483"},
        fingerprint=PIN)


PIN = "a190409ca8149546119987783d2f1ddd3e3f21355cdf3abf683786c6e70591b4"


def verify(doc: dict) -> None:
    # External pin binds every field including feature order and pinned source.
    require(fingerprint(doc) == doc.get("fingerprint") == PIN, "untrusted dossier")
    require(doc["version"] == 2 and doc["status"] == "DRAFT" and not doc["approval"], "state")
    require(set(doc["eligible"]) == set(ORDER) and set(doc["reference_only"]) == set(REF)
            and tuple(doc["order"]) == ORDER, "registry")


class Authority(Protocol):
    def freeze_receipt(self, fingerprint: str) -> bool: ...
    def access_receipt(self, fingerprint: str, split: str, run_id: str) -> bool: ...


def real_request(doc: dict, authority: Authority, split: str, run_id: str, loader) -> None:
    """No production trust root or reader is installed. Never consult loader."""
    verify(doc)
    raise PermissionError("draft, unresolved evidence, no accepted source or real authority")


def rehearsal(doc: dict, scope: str) -> str:
    verify(doc)
    require(scope == FLAGS["scope"], "synthetic only")
    return "SIMULATION-ONLY-42"

def safe(path: Path, base: Path) -> Path:
    """Reject traversal and links component by component, before following them."""
    import stat
    require(path.is_relative_to(base) and ".." not in path.parts, "outside scope")
    current = ROOT
    for part in path.relative_to(ROOT).parts:
        current /= part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        require(not stat.S_ISLNK(info.st_mode) and
                not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                and (stat.S_ISDIR(info.st_mode) or info.st_nlink == 1), "link")
    return path
