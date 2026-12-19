"""Separate operator entry point. Never reads partition metadata during preflight."""
import json
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from validation_prep.core import canonical, digest, require
from validation_runner import policy
from validation_runner.policy import QA, ROOT, CODE, COMMIT, fixture, fingerprint, safe, verify
from validation_runner.inputs import verify_manifest

# Independent trust anchors must be provisioned in a separately reviewed step.
# Neither the approval file nor a command-line argument supplies these values.
ANCHORS = QA / "operator/validation_pins.json"
APPROVAL = QA / "phase3b1_freeze_approval_20261219/candidate_freeze_APPROVED.json"
RECEIPT = QA / "validation_grant.json"


def preflight(doc):
    config = fixture()
    verify(config)
    fp = fingerprint(doc)
    target = doc["target_implementation"]
    require(doc["status"] == "APPROVED" and doc["approval"] is True
            and doc["candidate_freeze_approved"] is True and fp == doc["fingerprint"]
            and doc["validation_locked"] and doc["test_locked"] and doc["winner"] is None
            and not doc["validation_authorized"] and not doc["test_access_authorized"]
            and target["accepted_commit"] == target["runner_pin"] == COMMIT
            and doc["runner_contract_sha256"] == policy.PIN
            and doc["features"] == config["features"] and doc["seed"] == config["seed"]
            and doc["cross_family_tie_order"] == config["order"]
            and set(doc["eligible"]) == set(config["eligible"])
            and set(doc["reference_only"]) == set(config["reference_only"])
            and all(doc["eligible"][m] == config["eligible"][m] for m in config["order"][1:]),
            "candidate contract")
    for name, h in config["hashes"].items():
        file = name + ".py"
        require(target["source_sha256"]["src/"+file] == h ==
                digest(safe(CODE/file, CODE).read_bytes()), "model source")
    return fp


class Receipt:
    def __init__(self, doc, grant, runner, grant_pin):
        self.fp = preflight(doc)
        require(self.fp == policy.TRUSTED_RELEASE and digest(canonical(grant)) == grant_pin
                and grant["freeze"] == self.fp and grant["runner"] == runner
                and grant["scope"] == "validation" and grant["run_id"]
                and grant["authorized"] is True, "grant")
        self.run_id = grant["run_id"]
        self.inputs = grant["manifest"]
        verify_manifest(self.inputs, doc)
        self.manifest_digest = digest(canonical(self.inputs))

    def freeze_receipt(self, fp):
        return fp == self.fp == policy.TRUSTED_RELEASE

    def access_receipt(self, fp, split, run_id):
        return self.freeze_receipt(fp) and split == "validation" and run_id == self.run_id

    def manifest(self, fp, run_id):
        require(self.access_receipt(fp, "validation", run_id), "scope")
        return self.inputs


def main(mode):
    require(mode in ("check", "execute"), "mode")
    doc = json.loads(safe(APPROVAL, QA).read_bytes())
    fp = preflight(doc)
    print("Structural preflight", fp, "No dataset access")
    if mode == "check":
        return
    anchors = json.loads(safe(ANCHORS, QA).read_bytes())
    require(fp == anchors["approved_fingerprint"], "untrusted release")
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()
    require(not git("status", "--porcelain", "--", "analysis"), "analysis changed")
    grant = json.loads(safe(RECEIPT, QA).read_bytes())
    policy.TRUSTED_RELEASE = fp
    try:
        receipt = Receipt(doc, grant, git("rev-parse", "HEAD"), anchors["grant_sha256"])
        policy.TRUSTED_AUTHORITY = receipt
        return policy.real_request(doc, receipt, "validation", receipt.run_id, loader=None)
    finally:
        policy.TRUSTED_AUTHORITY = None
        policy.TRUSTED_RELEASE = None


if __name__ == "__main__":
    require(len(sys.argv) == 2, "check or execute")
    main(sys.argv[1])
