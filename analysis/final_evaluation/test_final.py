import sqlite3
from pathlib import Path
import tempfile
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from validation_prep.core import Rejected, canonical, digest
from validation_runner.policy import CODE, fixture
from . import rehearsal as r, refit as f


class Final(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = f.ma.connect(CODE, fixture())
        cls.first, cls.second = r.generate(r.DAYS[:14]), r.generate(r.DAYS[14:])
        cls.src = f.combine(cls.first, cls.second)
        cls.ev = r.generate(r.FUTURE)
        cls.grant = dict(authorized=True, scope=r.SCOPE, method=r.METHOD,
                         training=r.identity(cls.src), evaluation=r.identity(cls.ev))
        cls.pin = digest(canonical(cls.grant))
        r.safe(r.ROOT, r.ROOT).mkdir(exist_ok=True, parents=True)

    def folder(self):
        return Path(self.enterContext(tempfile.TemporaryDirectory(
            dir=r.ROOT, prefix="fixture_")))

    def test_execution_replay(self):
        folder = self.folder()
        result, (models, hist, counts), pin = r.execute(self.api, folder, self.grant, self.pin)
        with self.assertRaises(sqlite3.IntegrityError):
            r.execute(self.api, folder, self.grant, self.pin)
        other, (fresh, _, _), _ = r.execute(self.api, self.folder(), self.grant, self.pin)
        self.assertEqual(result, other)
        self.assertEqual((counts["observations"], counts["origins"], result["origins"]),
                         (8880, 8160, 1632))
        self.assertEqual(set(hist.local_date), set(map(str, r.DAYS)))
        for s, model in models.items():
            self.assertEqual(result["scores"][s]["coverage"], 1)
            self.assertIsNot(model["prep"], fresh[s]["prep"])
            self.assertIsNot(model["rf"], fresh[s]["rf"])
            self.assertEqual(model["rf"].random_state, 42)
            self.assertEqual(list(model.feature_names_in_), fixture()["features"])
        (folder / "bundle/history.pkl").write_bytes(b"corrupt")
        with self.assertRaises(Rejected):
            f.verify_bundle(folder / "bundle", pin)

    def test_grants(self):
        folder = self.folder()
        for g in (None, dict(self.grant, method="wrong"), dict(self.grant, scope="validation"),
                  dict(self.grant, scope="test"), dict(self.grant, authorized=False)):
            with self.assertRaises(Rejected):
                r.execute(self.api, folder, g, digest(canonical(g)))
        with self.assertRaises(Rejected):
            r.execute(self.api, folder, self.grant, "invalid")
        self.assertFalse(list(folder.iterdir()))

    def test_refit_operator_execution(self):
        # All authorization files and partitions are isolated fixtures.
        root = self.folder()
        prep = root / "prep"
        prep.mkdir()
        (root / "operator").mkdir()
        part = root / "phase3b2_validation_20261219"
        part.mkdir()
        manifest = dict(train="mock", files=dict.fromkeys(f.inputs.FILES, digest(b"mock")))
        doc = dict(manifest=digest(canonical(manifest)), dependencies={},
                   python=f.sys.version.split()[0], validation_analytical="mock")
        doc["fingerprint"] = f.fingerprint(doc)
        (prep / "FINAL_MODEL_FREEZE.json").write_bytes(canonical(doc))
        (part / "VALIDATION_INPUT_MANIFEST.json").write_bytes(canonical(manifest))
        for name in f.inputs.FILES:
            (root / name).write_bytes(b"mock")
        for name, value in dict(QA=root, PREP=prep, OUTPUT=root/"bundle",
                                PIN=doc["fingerprint"]).items():
            self.enterContext(patch.object(f, name, value))
        self.enterContext(patch.object(f.inputs, "PART", root))
        self.enterContext(patch.object(f.subprocess, "check_output",
                                       side_effect=lambda cmd, **kw: b"head" if cmd[1]=="rev-parse" else b""))
        self.enterContext(patch.object(f.ma, "connect", autospec=True, return_value=self.api))
        source = self.enterContext(patch.object(f.inputs, "load_train", autospec=True))
        source.return_value = (Mock(), Mock(), {"sha256": {}}, None)
        cal = f.ma.pd.DataFrame(dict(local_date=list(map(str, f.EVAL)), split="validation",
                                     status="captured", expected="444", exported="444"))
        self.enterContext(patch("phase2a.schema.frame", side_effect=[Mock(), cal, Mock()]))
        table = self.enterContext(patch.object(f.inputs, "analytical", autospec=True))
        table.return_value.to_csv.return_value = "mock"
        self.enterContext(patch.object(f, "decode", autospec=True))
        self.enterContext(patch.object(f, "combine", autospec=True, return_value=Mock(version=f.VERSION)))
        self.enterContext(patch.object(f, "fit", autospec=True, return_value=(
            dict.fromkeys(f.SCENARIOS, "fixture"), "history", {})))
        for grant in (self.grant, dict(authorized=True, scope="final_refit_only",
                                       test_authorized=False, freeze=f.PIN, runner="head",
                                       manifest=doc["manifest"])):
            (root / "operator/final_refit_pin.json").write_bytes(
                canonical(dict(sha256=digest(canonical(grant)))))
            (root / "final_refit_grant.json").write_bytes(canonical(grant))
            if grant is self.grant:
                with self.assertRaises(Rejected):
                    f.refit_only()
                source.assert_not_called()
        key = f.refit_only()
        f.verify_bundle(f.OUTPUT, key)
        source.assert_called_once_with("mock")
        with self.assertRaises(Rejected):
            f.refit_only()

    def test_isolation(self):
        with self.assertRaises(Rejected):
            f.combine(self.first, self.first)
        with self.assertRaises(Rejected):
            f.grid(self.ev, r.DAYS)
        with self.assertRaises(Rejected):
            f.grid(replace(self.src, rows=self.src.rows[1:]+self.src.rows[:1]), r.DAYS)

    def test_coverage_and_no_reselection(self):
        truth = f.labels(self.ev, f.grid(self.ev, r.FUTURE))
        for panel in ({r.WINNER: {}}, {r.WINNER: {}, "B3_hybrid": {}}):
            with self.assertRaises(Rejected):
                r.score_panel(truth, panel)

    def test_causality_and_cutoff(self):
        hist = f.ma.frame(self.src)
        keys = f.grid(self.src, r.DAYS)
        train = f.design(self.api[0], self.src, keys, hist, 5)
        changed = hist.copy()
        changed.loc[changed.local_date >= str(r.DAYS[1]), "ci"] = 0.99
        revised = f.design(self.api[0], self.src, keys, changed, 5)
        self.assertTrue(train.iloc[:816].equals(revised.iloc[:816]))
        self.assertFalse(train.equals(revised))
        keys = f.grid(self.ev, r.FUTURE)
        for delay in (5, 10):
            x = f.design(self.api[0], self.ev, keys, hist, delay)
            # Origin 16:15. Perturb everything strictly after its cutoff, including target.
            rows = tuple(replace(row, ci=None) if row.key.at > r.instant(r.FUTURE[0], 15-delay)
                         else row for row in self.ev.rows)
            y = f.design(self.api[0], replace(self.ev, rows=rows), keys, hist, delay)
            self.assertTrue(x.iloc[3].equals(y.iloc[3]))
            self.assertEqual(x.iloc[3].ci_last_avail, self.ev.rows[3-delay//5].ci)
