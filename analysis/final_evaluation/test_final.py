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
        doc = dict(manifest=digest(canonical(manifest)), dependencies={}, parameters={},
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
        source.return_value = (Mock(), f.ma.pd.DataFrame(), {"sha256": {}}, None)
        cal = f.ma.pd.DataFrame(dict(local_date=list(map(str, f.EVAL)), split="validation",
                                     status="captured", expected="444", exported="444"))
        self.enterContext(patch("phase2a.schema.frame", side_effect=[Mock(), cal, Mock()]))
        table = self.enterContext(patch.object(f.inputs, "analytical", autospec=True))
        table.return_value.to_csv.return_value = "mock"
        self.enterContext(patch.object(f, "decode", autospec=True))
        self.enterContext(patch.object(f, "combine", autospec=True, return_value=Mock(version=f.VERSION)))
        self.enterContext(patch.object(f, "parity", autospec=True))
        self.enterContext(patch.object(f, "fit", autospec=True, return_value=(
            dict.fromkeys(f.SCENARIOS, "fixture"), f.ma.pd.DataFrame(), {})))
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

    def test_restricted_execution(self):
        from datetime import timezone, timedelta
        import json
        import sys
        from phase2a.schema import PIN as source_pin
        from validation_runner.analytical import schema, MASKS
        from sklearn.ensemble import RandomForestRegressor
        from . import restricted as t

        root = self.folder()
        self.enterContext(patch.object(t, "QA", root))
        self.enterContext(patch.object(t, "DATES", r.FUTURE))
        self.enterContext(patch.object(f.inputs, "BASE", root))
        self.enterContext(patch.object(f, "PREP", root))
        self.enterContext(patch.object(f, "OUTPUT", root / "models"))
        self.enterContext(patch.object(t.subprocess, "check_output",
                                       side_effect=lambda cmd, **kw: b"sha" if cmd[1]=="rev-parse" else b""))
        self.enterContext(patch.object(t.ma, "connect", autospec=True, return_value=self.api))
        with self.assertRaises(FileNotFoundError):
            t.execute()
        (root / "operator").mkdir()
        part = root / "20261213_main12_v1" / t.PARTITION
        part.mkdir(parents=True)
        rows = []
        for obs in self.ev.rows:
            k = obs.key
            tm = k.at
            reg = "main13_20261117_869a0f5a"
            parts = ["fake", reg, k.route, "D", tm.astimezone(timezone.utc).isoformat()]
            rows.append(dict(observation_id=digest(json.dumps(parts, separators=(",", ":")).encode()),
                             segment_direction_id=k.route, registry_version=reg, target_method="fake",
                             segment_id=k.route, direction_id="D", scheduled_at=tm.isoformat(),
                             day_type="weekend" if tm.weekday() >= 5 else "weekday",
                             local_date=str(tm.date()), day_of_week=tm.isoweekday(),
                             time_slot=tm.strftime("%H:%M"), road_type="fake", lanes_mean="2",
                             junction_count="1", signal_count="2", segment_length_m="500",
                             weather_valid_at=tm.isoformat(), precipitation_window_end=tm.isoformat(),
                             precipitation_window_start=(tm-timedelta(minutes=5)).isoformat(),
                             ci=".4", ci_raw=".4", ci_ready="true", ci_status="valid",
                             target_valid_coverage="1", weather_code="1", precipitation_mm="0",
                             weather_gap_s="0", weather_grid_distance_m="0", precipitation_interval_seconds="300"))
        columns = sorted(set(schema())-set(MASKS)-{"study_id"})+["study_id"]
        raw = f.ma.pd.DataFrame(rows).reindex(columns=columns, fill_value="")
        cal = f.ma.pd.DataFrame(dict(local_date=list(map(str, t.DATES)), split="test",
                                     status="captured", expected="444", exported="444"))
        ex = f.ma.pd.DataFrame(columns=["local_date", "time_slot", "collector13_status"])
        files = {}
        for name, table in zip(f.inputs.FILES, (raw, cal, ex)):
            blob = table.to_csv(index=False).encode()
            (part / name).write_bytes(blob)
            files[name] = digest(blob)
        fitted = f.fit(self.api, self.src)
        models, history, counts = fitted
        counts.update(routes=raw[f.inputs.STATIC].drop_duplicates().to_dict("records"), runner="fit")
        params = models["t_minus_5"]["rf"].get_params()
        for s, delay in f.SCENARIOS.items():
            keys = f.grid(self.src, r.DAYS)
            truth = f.labels(self.src, keys)
            x = f.design(self.api[0], self.src, keys, history, delay).loc[list(truth)]
            expected = self.api[1].fit_hybrid_alpha(x.assign(target_ci=[y.value for y in truth.values()]))
            self.assertEqual(counts["hybrid"][s]["alpha"], expected)
            self.assertEqual(models[s]["rf"].get_params(), params)
            self.assertEqual(len(truth), counts["labels"])
        doc = dict(python=sys.version.split()[0], dependencies={}, manifest="fixture", parameters=params)
        doc["fingerprint"] = f.fingerprint(doc)
        self.enterContext(patch.object(f, "PIN", doc["fingerprint"]))
        (root / "FINAL_MODEL_FREEZE.json").write_bytes(canonical(doc))
        pin = f.save_bundle(f.OUTPUT, fitted, "fixture", f.PIN, {})
        _, loaded = f.load_verified(f.OUTPUT, pin)
        f.parity(models, loaded, params)
        (f.OUTPUT / "verified.json").write_bytes(canonical(dict(parity=True, bundle=pin, runner="fit")))
        grant = dict(scope=t.PARTITION, authorized=True, runner="sha", run_id="fake",
                     policy=f.SCOPE, method=f.PIN, bundle=pin, study=t.STUDY,
                     manifest=dict(source_pin=source_pin, source="20261213_main12_v1",
                                   partition=t.PARTITION, files=files))

        def issue(g):
            (root / "operator/final_test_pins.json").write_bytes(canonical(
                dict(grant_sha256=digest(canonical(g)), bundle=pin)))
            (root / "final_test_grant.json").write_bytes(canonical(g))

        for bad in ("validation", r.SCOPE, "final_refit_only"):
            issue(dict(grant, scope=bad))
            with self.assertRaises(Rejected):
                t.execute()
        db = sqlite3.connect(root / "ds111_final.sqlite")
        db.executescript("PRAGMA user_version=401; CREATE TABLE events("
                         "trial TEXT,status TEXT,record TEXT,PRIMARY KEY(trial,status));")
        db.close()
        issue(grant)
        with patch.object(RandomForestRegressor, "fit", side_effect=AssertionError), \
                patch.object(f.ma.pd.DataFrame, "to_pickle", side_effect=AssertionError):
            report = t.execute()
        self.assertEqual(report["origins"], 1632)
        self.assertEqual(report["primary"], "t_minus_5")
        self.assertEqual(report["sensitivity"], "t_minus_10")
        self.assertEqual(report["winner"], f.WINNER)
        self.assertTrue(all(m["coverage"] == 1 for p in report["scores"].values() for m in p.values()))
        issue(dict(grant, run_id="other"))
        (root / "final_test_result.json").rename(root / "result-copy.json")
        with self.assertRaisesRegex(Rejected, "prior execution"):
            t.execute()

    def test_superior_reference_and_coverage(self):
        from . import restricted as t
        from validation_prep.core import Label, Prediction
        k = self.ev.rows[0].key
        panel = {m: {k: Prediction(float(m == f.WINNER), False)} for m in t.METHODS}
        panels = {s: panel for s in f.SCENARIOS}
        truth = {k: Label(0, 0.)}
        self.assertEqual(t.evaluate((k,), truth, panels)["winner"], f.WINNER)
        panel[f.WINNER].clear()
        with self.assertRaises(Rejected):
            t.evaluate((k,), truth, panels)
