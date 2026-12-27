"""Internal simulation only. This is not an additional handoff format."""

from dataclasses import asdict, dataclass
import re

from .core import RAW, SCENARIOS, SEED, canonical, digest, require


@dataclass(frozen=True)
class Candidate:
    name: str
    role: str
    parameters: str


@dataclass(frozen=True)
class Dossier:
    commit: str
    environment: str
    code_hash: str
    config_hash: str
    feature_hash: str
    candidates: tuple[Candidate, ...]
    seed: int
    preprocessing: str
    fallback: str
    cutoffs: tuple[tuple[str, int], ...]
    metrics: tuple[str, ...]
    tie_order: tuple[str, ...]
    refit: str


def configuration_hash(candidates: tuple[Candidate, ...]) -> str:
    return digest(canonical([asdict(c) for c in candidates]))


# In-memory artifacts only. These bytes do not authenticate any collaborator's code.
MOCK_CODE = b"synthetic-producer-v2"
MOCK_FEATURES = b"traffic,weather,spatial,prior_fit_mean"


def simulated() -> Dossier:
    candidates = (
        Candidate(RAW, "diagnostic", "no fallback"),
        Candidate("B1_fallback", "reference", "P else H"),
        Candidate("B2", "reference", "H"),
        Candidate("B3", "baseline", "alpha=fit"),
        Candidate("Ridge_ref", "reference", "alpha=1"),
        Candidate("Ridge_selected", "candidate", "alpha=2 mock"),
        Candidate("MockTree", "candidate", "depth=3 mock"),
    )
    return Dossier("0" * 40, "synthetic-python311", digest(MOCK_CODE),
                   configuration_hash(candidates), digest(MOCK_FEATURES),
                   candidates, SEED, "mock fold-local", "prior fit only",
                   tuple(SCENARIOS.items()), ("MAE", "RMSE", "coverage", "MAE_day"),
                   ("B3", "Ridge_selected", "MockTree"), "mock fit 14 days once")


def fingerprint(d: Dossier) -> str:
    require(all(v.strip() if isinstance(v, str) else v for v in asdict(d).values()),
            "missing dossier field")
    require(bool(re.fullmatch("[0-9a-f]{40}", d.commit)), "commit format")
    for h in (d.code_hash, d.config_hash, d.feature_hash):
        require(bool(re.fullmatch("[0-9a-f]{64}", h)), "hash format")
    require(d.code_hash == digest(MOCK_CODE) and d.feature_hash == digest(MOCK_FEATURES),
            "unverified fixture artifact digest")
    require(d.commit == "0" * 40 and d.environment == "synthetic-python311",
            "unverified fixture identity")
    require(d.seed == SEED, "seed mismatch")
    require(d.cutoffs == tuple(SCENARIOS.items()), "cutoff mismatch")
    require(d.metrics == ("MAE", "RMSE", "coverage", "MAE_day"), "metric mismatch")
    roles = {c.name: c.role for c in d.candidates}
    require(len(roles) == len(d.candidates), "duplicate candidate")
    require(all(c.name.strip() and c.parameters.strip() and c.role in
                ("diagnostic", "reference", "baseline", "candidate") for c in d.candidates),
            "candidate metadata")
    require(roles.get("B3") == "baseline" and roles.get(RAW) == "diagnostic"
            and all(roles.get(x) == "reference" for x in ("B1_fallback", "B2", "Ridge_ref"))
            and roles.get("Ridge_selected") == "candidate", "missing or wrong role")
    require(all(c.parameters == "alpha=1" for c in d.candidates if c.name == "Ridge_ref"),
            "reference alpha")
    require(d.config_hash == configuration_hash(d.candidates), "configuration hash mismatch")
    eligible = {name for name, role in roles.items() if role in ("baseline", "candidate")}
    require(set(d.tie_order) == eligible and len(d.tie_order) == len(eligible), "tie order")
    return digest(canonical(asdict(d)))


@dataclass(frozen=True)
class Frozen:
    dossier: Dossier
    pin: str

    @classmethod
    def seal(cls, d: Dossier) -> "Frozen":
        return cls(d, fingerprint(d))

    def check(self, configs: dict[str, Dossier]) -> None:
        require(fingerprint(self.dossier) == self.pin, "changed after lock")
        require(set(configs) == set(SCENARIOS), "scenario set")
        for d in configs.values():
            require(fingerprint(d) == self.pin, "scenario configuration drift")

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(c.name for c in self.dossier.candidates)


def require_approval() -> None:
    """There is no real approval state or real-data entrypoint in this package."""
    require(False, "approval required")
