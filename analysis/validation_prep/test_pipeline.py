"""Isolated checks, including independent hand calculations."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from math import sqrt
from pathlib import Path
import unittest
from unittest.mock import patch

from . import registry
from .core import canonical, Key, Label, Prediction, RAW, Rejected, SCENARIOS, Source, Split
from .fixtures import (EVALUATION, LATE_DAY, ROUTES, TRAIN, generate, instant, oof,
                       schedule, tiny)
from .mock_run import produce, verify_late
from .registry import Frozen, simulated
from .report import repeat
from .scoring import guarded_ranking, rehearsal, score
from .timing import (DYNAMIC, STAGES, FitSpy, available, cutoff, exact_lag, history_days,
                     traffic, verify_history)


class CalendarAndLeakage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = generate()
        cls.eval = generate(True)
        cls.lock = Frozen.seal(simulated())

    def test_shape_and_masks(self):
        self.assertEqual(len(TRAIN), 14)
        self.assertEqual(len(ROUTES), 12)
        self.assertEqual((TRAIN[4] - TRAIN[3]).days, 2)
        self.assertFalse(set(TRAIN) & set(EVALUATION))
        self.assertEqual(len(self.train.values), 6216)
        self.assertEqual(len(self.train.candidates), 5712)
        self.assertEqual(len(self.train.labels), 5501)
        self.assertEqual(len(oof(self.train)), 3148)
        self.assertEqual(len(self.eval.candidates), 2448)
        self.assertEqual(len(self.eval.labels), 2369)
        for k in self.train.candidates:
            self.assertEqual(k.target - k.at, timedelta(minutes=15))
            value = self.train.values[Key(k.route, k.target)]
            if value is None:
                self.assertNotIn(k, self.train.labels)
            else:
                self.assertEqual(self.train.labels[k].value, value)

    def test_cutoff_and_publication(self):
        key = Key(ROUTES[0], instant(TRAIN[0], 45))
        second = timedelta(seconds=1)
        for s, delay in SCENARIOS.items():
            u = cutoff(key, s)
            self.assertEqual(key.target - u, timedelta(minutes=15 + delay))
            for kind in DYNAMIC:
                x = Source(kind, u, key.at, 0.0)
                self.assertTrue(available(key, s, x))
                self.assertFalse(available(key, s, replace(x, published=key.at + second)))
                self.assertFalse(available(key, s, replace(x, event=u + second)))
                self.assertTrue(available(key, s, replace(x, published=None)))
                with self.assertRaisesRegex(Rejected, "invalid publication"):
                    available(key, s, replace(x, published=u - second))

    def test_future_changes_and_exact_gap(self):
        key = Key(ROUTES[0], instant(TRAIN[4], 55))
        for s in SCENARIOS:
            u = cutoff(key, s)
            for kind in DYNAMIC:
                stream = {u: Source(kind, u, None, 0.0)}
                before = exact_lag(key, s, stream)
                for delta in (-5, 5, 10, 15, 20, 25):
                    event = u + timedelta(minutes=delta)
                    stream[event] = Source(kind, event, None, 0.83)
                self.assertEqual(before, 0.0)
                self.assertEqual(exact_lag(key, s, stream), before)
                del stream[u]
                self.assertIsNone(exact_lag(key, s, stream))
                stream[u] = stream[u - timedelta(minutes=5)]
                with self.assertRaisesRegex(Rejected, "wrong lag timestamp"):
                    exact_lag(key, s, stream)

    def test_first_slot_and_forbidden_features(self):
        key = Key(ROUTES[1], instant(TRAIN[4]))
        for s in SCENARIOS:
            self.assertFalse(available(key, s, Source("traffic", instant(TRAIN[3], 180), None, .5)))
            self.assertIsNone(traffic(key, s, self.train.values))
            for bad in ("QC", "valid_ci", "ci_raw", "y_that", "future_label", "target_time"):
                for src in (Source(bad, key.at, None, .1),
                            Source("traffic", key.at, None, .1, (bad,))):
                    with self.assertRaisesRegex(Rejected, "forbidden feature lineage"):
                        available(key, s, src)

    def test_delayed_slot(self):
        for r in ROUTES:
            k = Key(r, instant(LATE_DAY, 5))
            self.assertIn(k, oof(self.train))
            self.assertIsNotNone(traffic(k, "t_minus_5", self.train.values, publication=False))
            self.assertIsNone(traffic(k, "t_minus_5", self.train.values))
            self.assertIsNone(traffic(k, "t_minus_10", self.train.values))
        panel, _ = produce(self.train, self.train, oof(self.train), schedule(), self.lock)
        self.assertEqual(verify_late(panel), 12)

    def test_fit_spy_and_history(self):
        for split in (*schedule(), Split(0, TRAIN, EVALUATION)):
            self.assertFalse(set(split.fit) & set(split.score))
            spy = FitSpy(split)
            for stage in STAGES:
                with self.assertRaisesRegex(Rejected, "outside allowed days"):
                    spy.record(stage, split.fit + split.score[:1])
                spy.record(stage, split.fit)
                with self.assertRaisesRegex(Rejected, "repeated fit"):
                    spy.record(stage, split.fit)
            spy.check()
            self.assertEqual(history_days(split, split.fit[0]), ())
            self.assertEqual(history_days(split, split.fit[2]), split.fit[:2])
            self.assertEqual(history_days(split, split.score[-1]), split.fit)
            with self.assertRaisesRegex(Rejected, "history outside"):
                verify_history(split, split.fit[1], split.fit)
            with self.assertRaisesRegex(Rejected, "history outside"):
                verify_history(split, split.score[-1], split.score[:1])
        with self.assertRaisesRegex(Rejected, "overlap"):
            FitSpy(Split(0, TRAIN, TRAIN[-1:]))

    def test_future_evaluation_labels_not_used_to_fit(self):
        split = (Split(0, TRAIN, EVALUATION),)
        truth = self.eval.labels
        changed = {k: Label(0, .99) for k in truth}
        a, trace = produce(self.train, self.eval, truth, split, self.lock)
        b, trace2 = produce(self.train, self.eval, changed, split, self.lock)
        self.assertEqual(trace, trace2)
        self.assertEqual(a, b)
        self.assertTrue(all(len(days) == 14 for days in trace[0].values()))


    def test_calendar_oracle(self):
        start = date(2031, 11, 19)
        days = [start + timedelta(days=i) for i in range(21) if i != 4]
        self.assertEqual(tuple(days), TRAIN + EVALUATION)
        expected = [(days[:6], days[6:9]), (days[:9], days[9:12]), (days[:12], days[12:14])]
        self.assertEqual([(list(s.fit), list(s.score)) for s in schedule()], expected)
        ict = timezone(timedelta(hours=7))
        for fixture, dates in ((self.train, days[:14]), (self.eval, days[14:])):
            keys = {Key(f"FAKE_{r:02}", datetime(d.year, d.month, d.day, 16, tzinfo=ict)
                        + timedelta(minutes=m))
                    for d in dates for r in range(12) for m in range(0, 181, 5)}
            self.assertEqual(keys, set(fixture.values))
            candidates = {k for k in keys if k.at.hour < 18 or
                          (k.at.hour == 18 and k.at.minute <= 45)}
            self.assertEqual(candidates, set(fixture.candidates))
            valid = {}
            for k in candidates:
                y = fixture.values[Key(k.route, k.at + timedelta(seconds=900))]
                if y is not None:
                    f = next((i for i, (_, scored) in enumerate(expected, 1)
                              if k.at.date() in scored), -1) if fixture is self.train else 0
                    valid[k] = Label(f, y)
            self.assertEqual(fixture.labels, valid)

    def test_fixed_ict_clock_and_late_event(self):
        u = datetime(2031, 11, 26, 9, 0, tzinfo=timezone.utc)
        for r in ROUTES:
            k = Key(r, instant(LATE_DAY, 5))
            self.assertEqual(k.at.utcoffset(), timedelta(hours=7))
            self.assertEqual(k.at, u + timedelta(minutes=5))
            self.assertEqual(k.target, u + timedelta(minutes=20))
            for kind in DYNAMIC:
                for s in SCENARIOS:
                    self.assertFalse(available(k, s, Source(kind, u, u + timedelta(seconds=363), 0)))
                self.assertTrue(available(k, "t_minus_5", Source(kind, u, k.at, 0)))
                self.assertFalse(available(k, "t_minus_10", Source(kind, u, k.at, 0)))

    def test_fit_sees_actual_rows(self):
        incomplete = replace(self.train, values={
            k: x for k, x in self.train.values.items() if k.at.date() != TRAIN[3]})
        with self.assertRaisesRegex(Rejected, "fit outside allowed days"):
            produce(incomplete, self.eval, self.eval.labels, (Split(0, TRAIN, EVALUATION),),
                    self.lock)

    def test_predictor_causality_with_positive_controls(self):
        split = (Split(0, TRAIN, EVALUATION),)
        k = next(k for k in self.eval.labels if k.at.hour == 17 and
                 all(traffic(k, s, self.eval.values) is not None for s in SCENARIOS))

        def predict(fixture, scenario):
            panel, _ = produce(self.train, fixture, {k: self.eval.labels[k]}, split, self.lock)
            return panel["MockTree", scenario][k]

        for scenario in SCENARIOS:
            before = predict(self.eval, scenario)
            u = cutoff(k, scenario)
            # Change the actual future input stream, including the target timestamp.
            future = {key: 8.0 if key.at > u else v for key, v in self.eval.values.items()}
            changed = replace(self.eval, values=future)
            self.assertEqual(before, predict(changed, scenario))
            for route in (k.route, next(r for r in ROUTES if r != k.route)):
                modified = {**future, Key(route, u): 9.0}
                self.assertNotEqual(before, predict(replace(changed, values=modified), scenario))
            weather = {key: 7.0 if key.at > u else v for key, v in self.eval.weather.items()}
            self.assertEqual(before, predict(replace(changed, weather=weather), scenario))
            weather[Key(k.route, u)] = 12.0
            self.assertNotEqual(before, predict(replace(changed, weather=weather), scenario))

    def test_changed_evaluation_mask(self):
        with patch("validation_prep.fixtures.Random.sample", return_value=[]):
            complete = generate(True)
        self.assertEqual(len(complete.labels), 2448)
        panel, _ = produce(self.train, complete, complete.labels,
                           (Split(0, TRAIN, EVALUATION),), self.lock)
        scores, _ = rehearsal(complete.labels, panel, self.lock,
                              dict.fromkeys(SCENARIOS, self.lock.dossier))
        self.assertEqual(scores["B3", "t_minus_5", "all"].n, 2448)


class ScoringAndLock(unittest.TestCase):
    def setUp(self):
        self.d = simulated()
        self.lock = Frozen.seal(self.d)
        self.configs = dict.fromkeys(SCENARIOS, self.d)
        self.truth = {k: Label(0, v.value) for k, v in tiny().items()}
        self.panel = {(m, s): {k: Prediction(.5, False) for k in self.truth}
                      for m in self.lock.names for s in SCENARIOS}
        self.panel[RAW, "t_minus_5"].pop(next(iter(self.truth)))

    def rank(self):
        return rehearsal(self.truth, self.panel, self.lock, self.configs)[1]

    def test_hand_calculation(self):
        truth = tiny()
        # Fold 1 error 0, fold 2 errors 0.25 and 0.5, equal within-day weights.
        preds = {k: Prediction(x, i == 0)
                 for i, (k, x) in enumerate(zip(truth, (.25, .5, .75)))}
        pooled = score(truth, preds)
        self.assertEqual([v.fold for v in truth.values()], [1, 2, 2])
        self.assertEqual(pooled.n, 3)
        self.assertEqual(pooled.coverage, 1)
        self.assertEqual(pooled.fallback, 1)
        self.assertEqual(pooled.mae, .25)
        self.assertAlmostEqual(pooled.rmse, sqrt(.3125 / 3))
        self.assertEqual(pooled.mae_day, .1875)
        self.assertEqual(sorted(pooled.daily_mae.values()), [0, .375])
        self.assertNotAlmostEqual(pooled.rmse, sqrt(.3125 / 2) / 2)

    def test_ties_reference_and_reversal(self):
        first = self.rank()
        self.assertEqual(first, list(self.d.tie_order))
        for k in self.truth:
            self.panel["Ridge_ref", "t_minus_5"][k] = Prediction(.25, False)
            self.panel["MockTree", "t_minus_10"][k] = Prediction(.25, False)
        self.assertEqual(self.rank(), first)
        self.assertNotIn("Ridge_ref", self.rank())
        self.assertEqual(self.rank()[0], "B3")
        for k, v in zip(self.truth, (.25, .5, .75)):
            self.panel["B3", "t_minus_5"][k] = Prediction(v, False)
        self.assertEqual(self.rank()[0], "Ridge_selected")

    def test_bad_panel_stops_ranking(self):
        with self.assertRaisesRegex(Rejected, "OOF not evaluation"):
            rehearsal(tiny(), self.panel, self.lock, self.configs)
        self.panel["B3", "t_minus_10"].pop(next(iter(self.truth)))
        with self.assertRaisesRegex(Rejected, "incomplete coverage"):
            self.rank()
        del self.panel["B3", "t_minus_10"]
        with self.assertRaisesRegex(Rejected, "panel groups"):
            self.rank()

    def test_invalid_profile(self):
        for field, value, reason in [
            ("commit", "", "missing dossier field"), ("environment", "", "missing"),
            ("code_hash", "xyz", "hash format"), ("seed", 43, "seed mismatch"),
            ("candidates", self.d.candidates * 2, "duplicate candidate"),
            ("tie_order", ("Ridge_ref",), "tie order"),
            ("cutoffs", (("t_minus_5", 10),), "cutoff mismatch"),
        ]:
            with self.subTest(field=field), self.assertRaisesRegex(Rejected, reason):
                Frozen.seal(replace(self.d, **{field: value}))

    def test_drift_and_immutability(self):
        with self.assertRaises(AttributeError):
            self.d.seed = 0
        newer = replace(self.d, preprocessing="changed")
        altered = replace(self.lock, dossier=newer)
        with self.assertRaisesRegex(Rejected, "changed after lock"):
            altered.check(self.configs)
        self.configs["t_minus_10"] = newer
        with self.assertRaisesRegex(Rejected, "scenario configuration drift"):
            self.rank()
        self.assertEqual(Frozen.seal(simulated()).pin, self.lock.pin)

    def test_no_real_approval(self):
        args = self.truth, self.panel, self.lock, self.configs
        with self.assertRaisesRegex(Rejected, "approval required"):
            guarded_ranking(*args)
        with patch.object(registry, "require_approval", return_value=None) as gate:
            self.assertEqual(guarded_ranking(*args)[0], "B3")
            gate.assert_called_once()
        with self.assertRaisesRegex(Rejected, "approval required"):
            guarded_ranking(*args)

    def test_changed_hyperparameters(self):
        model = replace(self.d.candidates[-1], parameters="depth=4 mock")
        candidates = self.d.candidates[:-1] + (model,)
        changed = replace(self.d, candidates=candidates)
        with self.assertRaisesRegex(Rejected, "configuration hash mismatch"):
            Frozen.seal(changed)
        self.configs["t_minus_10"] = replace(
            changed, config_hash=registry.configuration_hash(candidates))
        with self.assertRaisesRegex(Rejected, "scenario configuration drift"):
            self.rank()

    def test_end_to_end(self):
        # Spy on all application file opens during generation, validation and scoring.
        opened = []
        original = Path.open

        def tracked(path, mode="r", *args, **kwargs):
            opened.append((path, mode))
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", tracked):
            report = repeat()
        dirs = {p.parent for p, _ in opened}
        self.assertEqual(len(dirs), 2)
        for root in dirs:
            self.assertTrue(root.name.startswith("synthetic-only-"))
            self.assertFalse(root.exists())
            events = [(p.name, mode) for p, mode in opened if p.parent == root]
            allowed = ("chi_so.csv", "du_doan.csv", "fixture.json")
            self.assertCountEqual(events, [(name, mode) for name in allowed
                                           for mode in ("xb", "rb")])
            self.assertEqual(events[3], ("fixture.json", "rb"))
        self.assertEqual(report["run_sha256"][0], report["run_sha256"][1])
        self.assertFalse(report["approval"] or report["real_data_access"])
        self.assertTrue(report["test_locked"] and report["validation_locked"])
        for s in SCENARIOS:
            for name in self.lock.names:
                if name != RAW:
                    self.assertEqual(report["train_oof_scores"][f"{name}|{s}|all"]["n"], 3148)
                    self.assertEqual(report["mock_evaluation"]["scores"][f"{name}|{s}|all"]["n"],
                                     2369)

    def test_order_and_precision(self):
        self.panel = dict(reversed(list(self.panel.items())))
        self.assertEqual(self.rank(), list(self.d.tie_order))
        for k in self.truth:
            self.panel["MockTree", "t_minus_5"][k] = Prediction(.499999999, False)
        self.assertEqual(self.rank()[0], "MockTree")
        for k in self.truth:
            self.panel["Ridge_selected", "t_minus_10"][k] = Prediction(.25, False)
        self.assertEqual(self.rank()[0], "MockTree")

    def test_untrusted_digests(self):
        for field in ("code_hash", "feature_hash"):
            with self.subTest(field=field), self.assertRaisesRegex(Rejected, "artifact digest"):
                Frozen.seal(replace(self.d, **{field: "a" * 64}))

    def test_nested_and_stable_fingerprint(self):
        self.assertEqual(canonical({"x": {"z": 4, "a": 2}, "v": 5}),
                         canonical({"v": 5, "x": {"a": 2, "z": 4}}))
        new = (*self.d.candidates[:-1], replace(self.d.candidates[-1], parameters="depth=7"))
        changed = replace(self.d, candidates=new, config_hash=registry.configuration_hash(new))
        self.assertNotEqual(registry.fingerprint(changed), self.lock.pin)

    def test_empty_and_nonfinite(self):
        with self.assertRaisesRegex(Rejected, "empty sample"):
            score(self.truth, {}, partial=True)
        for x in [float("nan"), float("inf")]:
            with self.assertRaisesRegex(Rejected, "nonfinite error"):
                score(self.truth, {k: Prediction(x, False) for k in self.truth})
        with self.assertRaisesRegex(Rejected, "nonfinite"):
            score(self.truth, {k: Prediction(1e200, False) for k in self.truth})

    def test_invalid_reference_alpha(self):
        changed = tuple(replace(c, parameters="alpha=8") if c.name == "Ridge_ref" else c
                        for c in self.d.candidates)
        with self.assertRaisesRegex(Rejected, "reference alpha"):
            Frozen.seal(replace(self.d, candidates=changed,
                                config_hash=registry.configuration_hash(changed)))
