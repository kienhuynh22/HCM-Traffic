"""Offline tests. Private integration cases require the approved local archives."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import source as src, store
from .__main__ import main, plan


class Discovery(unittest.TestCase):
    def setUp(self):
        self.day = src.NEW[0]
        repo = dict(id=src.PROJECT, full_name=src.REPO)
        self.run = dict(id=123, workflow_id=src.WORKFLOW, run_number=59, repository=repo,
                        head_repository=repo, head_branch="master", event="schedule",
                        status="completed", conclusion="success", head_sha="1"*40,
                        display_title="Capture 13 Paths [afternoon_37slots live]",
                        path=".github/workflows/capture_13paths.yml", run_attempt=1,
                        created_at=self.day+"T08:35:00Z", run_started_at=self.day+"T08:36:00Z")
        self.job = dict(run_id=123, run_attempt=1, name="Execute 13-Path Capture",
                        status="completed", conclusion="success", head_sha="1"*40,
                        steps=[dict(name=n, status="completed", conclusion="success") for n in src.STEPS])
        self.item = dict(name=f"dashboard-operational-{self.day}-run123", expired=False,
                         expires_at="2099-01-01T00:00:00Z", size_in_bytes=200, id=12,
                         created_at=self.day+"T12:05:00Z", digest="sha256:"+"2"*64,
                         workflow_run=dict(id=123, head_branch="master", head_sha="1"*40,
                                           repository_id=src.PROJECT, head_repository_id=src.PROJECT))

    def discover(self, artifacts):
        with patch.object(src, "pages", side_effect=[[self.run], [self.job], artifacts]):
            return src.discover(src.NEW)

    def test_skipped(self):
        self.job["steps"][0]["conclusion"] = "skipped"
        self.assertFalse(self.discover([self.item]))

    def test_rejected_runs(self):
        for delta in (dict(run_number=58), dict(status="queued"), dict(conclusion="failure"),
                      dict(conclusion="cancelled"), dict(event="pull_request"), dict(head_branch="other"),
                      dict(head_repository={"id": 4}), dict(workflow_id=5), dict(display_title="dry-run")):
            self.assertFalse(src.eligible(dict(self.run, **delta)))

    def test_invalid_artifacts(self):
        self.assertFalse(self.discover([]))
        for delta in (dict(expired=True), dict(digest=None), dict(name="raw"), dict(workflow_run={})):
            self.assertFalse(self.discover([dict(self.item, **delta)]))
        with self.assertRaises(src.Stop):
            self.discover([self.item, dict(self.item, id=19)])

    def test_dispatch_and_idempotency(self):
        self.run.update(event="workflow_dispatch",
                        display_title=f"Capture 13 Paths [afternoon_37slots live {self.day}]")
        found = self.discover([self.item])
        self.assertEqual(plan({}, found)[0][0], self.day)
        local = {self.day: (found[self.day], None)}
        self.assertEqual(plan(local, found), [])
        with self.assertRaises(src.Stop):
            plan(local, {self.day: dict(found[self.day], artifact_sha256="0"*64)})

    def test_watch_backoff(self):
        with tempfile.TemporaryDirectory() as tmp, patch("sys.argv", ["sync", "--watch"]), \
                patch.object(src, "workspace", return_value=Path(tmp)), \
                patch("operational_sync.__main__.sync", side_effect=[src.Stop("mock outage"), None]), \
                patch("operational_sync.__main__.datetime") as clock, \
                patch("operational_sync.__main__.time.sleep", side_effect=[None, KeyboardInterrupt]) as sleep:
            clock.now.return_value.date.return_value.isoformat.return_value = self.day
            with self.assertRaises(KeyboardInterrupt):
                main()
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [600, 300])

    def test_credentials_and_archive(self):
        with tempfile.TemporaryDirectory() as path, self.assertRaises(src.Stop):
            src.crypto(Path(path))
        with patch.object(src.subprocess, "run", side_effect=OSError), self.assertRaises(src.Stop):
            src.api("workflows")
        with self.assertRaises(src.Stop):
            src.unpack(b"", self.day, "a"*64)
        with patch.object(src, "crypto", return_value=("openssl", "cert", "key")), \
                patch.object(src, "api", return_value=b"bad"), patch.object(src, "command") as decrypt:
            with self.assertRaises(src.Stop):
                src.download(None, self.day, dict(artifact_id="1", artifact_sha256="0"*64))
            decrypt.assert_not_called()
        with self.assertRaises(src.Stop):
            src.download(None, "2026-12-20", {})


class PrivateReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = src.workspace()
        if not (home / "deliverables" / next(iter(store.PINS))).exists():
            raise unittest.SkipTest("Approved private input packages unavailable")
        cls.paths = store.inputs(home)
        cls.records = store.seed(cls.paths[1])

    def test_contract(self):
        day = src.SEED[0]
        rec, blob = self.records[day]
        with self.assertRaises(src.Stop):
            store.validate(blob, src.SEED[1], rec)
        for delta in (dict(data_scope="research"), dict(research_eligible=True), dict(source_origin="synthetic")):
            with self.assertRaises(src.Stop):
                store.validate(json.dumps(dict(json.loads(blob), **delta)), day, rec)
        with self.assertRaises(src.Stop):
            store.validate(blob, day, dict(rec, commit="bad"))
        damaged = json.loads(blob)
        damaged["frames"][0]["rows"].pop()
        with self.assertRaises(src.Stop):
            store.validate(json.dumps(damaged), day, rec)

    def test_lock(self):
        with tempfile.TemporaryDirectory() as tmp, store.lock(Path(tmp)):
            with self.assertRaises(src.Stop), store.lock(Path(tmp)):
                self.fail("second writer")

    def test_private_progression(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            previous = None
            for n in range(3):
                subset = dict(list(self.records.items())[:n])
                store.publish(root, subset, self.paths, previous)
                records, meta = store.load(root)
                self.assertEqual(len(meta["research"]) + len(records), 24+n)
                self.assertEqual(records, subset)
                previous = meta["id"]
            with patch.object(store.os, "replace", side_effect=PermissionError), self.assertRaises(PermissionError):
                store.switch(root, meta["previous"])
            self.assertEqual(store.load(root)[1]["id"], previous)
            store.rollback(root)
            self.assertEqual(len(store.load(root)[0]), 1)
            store.switch(root, previous)
            folder = Path(meta["html"]).parent
            (folder / "bundle/sessions/2026-12-14.json").write_bytes(b"")
            with self.assertRaises(src.Stop):
                store.load(root)
