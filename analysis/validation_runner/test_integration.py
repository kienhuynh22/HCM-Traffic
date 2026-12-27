from dataclasses import replace
import unittest
from unittest.mock import patch
from validation_prep.core import Key, RAW
from validation_prep.fixtures import TRAIN, LATE_DAY, ROUTES, instant
from .cli import CODE, fixture
from .policy import ORDER
from .data_adapter import synthetic, adapt, labels
from .model_adapter import connect, design, refit, predict, pd


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = fixture()
        api = connect(CODE, doc)
        cls.features = api[0]
        cls.api = api
        cls.train, cls.ev = synthetic(False), synthetic(True)
        cls.keys = adapt(cls.ev, True)
        cls.spy = {}
        actual = {}
        build = api[2].build_estimator

        def instrument(spec, seed):
            pipe = build(spec, seed=seed)
            fit = pipe.fit

            def observed(x, y):
                assert tuple(x.index) == tuple(y.index)
                actual[spec.config_id] = tuple(x.index)
                return fit(x, y)

            pipe.fit = observed
            return pipe

        with patch.object(api[2], "build_estimator", instrument):
            cls.fit = refit(api, doc, cls.train, 5, cls.spy)
        cls.actual = actual
        cls.x = design(cls.features, cls.ev, cls.keys, cls.fit.history, 5)
        cls.result = predict(cls.fit, cls.x)

    def test_D_fit(self):
        truth = labels(self.train, adapt(self.train, False))
        self.assertEqual(len(self.actual), 4)
        for keys in self.actual.values():
            self.assertEqual(keys, tuple(truth))
        for m, keys in self.spy.items():
            self.assertTrue(set(keys) <= truth.keys())
            if m != ORDER[0]:
                self.assertEqual(set(keys), truth.keys())
                self.assertEqual({k.at.date() for k in keys}, set(TRAIN))
        x = design(self.features, self.train, adapt(self.train, False), self.fit.history, 5)
        self.assertTrue(x.iloc[:408].hist_ci_route_slot_mean.isna().all())
        self.assertTrue(x.iloc[408:].hist_ci_route_slot_mean.notna().all())

    def test_E_latency(self):
        keys = adapt(self.train, False)
        selected = [Key(r, instant(LATE_DAY, 5)) for r in ROUTES]
        self.assertTrue(set(selected) <= labels(self.train, keys).keys())
        for delay, aware in [(5, True), (5, False), (10, True)]:
            x = design(self.features, self.train, keys, self.fit.history, delay, aware)
            cols = ["ci_lag_1","ci_last_avail","cluster_ci_mean_avail","precip_avail_mm"]
            self.assertTrue((x.loc[selected, cols].isna() == aware).all().all())

    def test_E_gap(self):
        src = replace(self.ev, rows=(self.ev.rows[0], replace(self.ev.rows[1], ci=None))
                      + self.ev.rows[2:])
        row = design(self.features, src, self.keys, self.fit.history, 5).iloc[2]
        self.assertTrue(pd.isna(row.ci_lag_1))
        self.assertEqual(row.ci_lag_2, self.ev.rows[0].ci)
        self.assertEqual(row.ci_obs_age_min, 10)
        self.assertTrue(self.x.iloc[::34].ci_last_avail.isna().all())

    def test_F_future(self):
        t = self.keys[10].at
        changed = replace(self.ev, rows=tuple(replace(r, ci=.99, rain=16.)
                          if r.key.at >= t else r for r in self.ev.rows))
        other = design(self.features, changed, self.keys, self.fit.history, 5)
        before = [k for k in self.keys if k.at == t]
        pd.testing.assert_frame_equal(other.loc[before], self.x.loc[before])
        pd.testing.assert_series_equal(other.hist_ci_route_slot_mean,
                                        self.x.hist_ci_route_slot_mean)
        pred = predict(self.fit, other.loc[before])
        for m in pred:
            self.assertEqual(pred[m], {k: self.result[m][k] for k in before if k in self.result[m]})

    def test_G_label_mask(self):
        alt = synthetic(True, True)
        self.assertEqual(abs(len(labels(alt, self.keys))-len(labels(self.ev, self.keys))), 1)
        other = design(self.features, alt, self.keys, self.fit.history, 5)
        pd.testing.assert_frame_equal(other, self.x)
        self.assertNotIn("target_ci", self.x)
        with patch.object(self.fit.pipes["RF_selected"], "fit", side_effect=AssertionError):
            self.assertEqual(self.result, predict(self.fit, other))

    def test_H_fallback(self):
        k = self.keys[0]
        self.assertNotIn(k, self.result[RAW])
        for m in ORDER + ("B1_fallback","B2_hist_mean","Ridge_ref"):
            p = self.result[m][k]
            self.assertEqual(p.fallback, m in ("B1_fallback", ORDER[0]))
            if p.fallback:
                self.assertEqual(p.value, self.result["B2_hist_mean"][k].value)
        self.assertEqual(self.fit.pipes["HGB_selected"][0].transformers[0][1], "passthrough")
        ridge, rf = (self.fit.pipes[m][0].named_transformers_["num"] for m in ORDER[1:3])
        self.assertEqual(ridge.named_steps["imputer"].strategy, "median")
        self.assertEqual(rf.strategy, "median")

    def test_history_and_cutoffs(self):
        keys = adapt(self.train, False)
        for delay in (5, 10):
            base = design(self.features, self.ev, self.keys, self.fit.history, delay)
            t = self.keys[12].at
            from datetime import timedelta
            cutoff = t - timedelta(minutes=delay)
            changed = replace(self.ev, rows=tuple(replace(r, ci=.02, rain=10.)
                              if r.key.at > cutoff else r for r in self.ev.rows))
            x = design(self.features, changed, self.keys, self.fit.history, delay)
            rows = [k for k in self.keys if k.at == t]
            pd.testing.assert_frame_equal(x.loc[rows], base.loc[rows])
        history = self.fit.history.copy()
        history.loc[history.local_date >= TRAIN[7].isoformat(), "ci"] = .02
        original = design(self.features, self.train, keys, self.fit.history, 5)
        changed = design(self.features, self.train, keys, history, 5)
        pd.testing.assert_frame_equal(original.iloc[:8*408], changed.iloc[:8*408])
        self.assertFalse(original.equals(changed))

    def test_contract_pipeline(self):
        from .test_analytical import fake, FIT, EVAL
        from .analytical import decode, VERSION
        from .evaluation import evaluate, simulated_order
        from validation_prep.core import digest, SCENARIOS
        inputs = []
        for partition, days in (("train", FIT), ("validation", EVAL)):
            blob = fake(days)
            meta = dict(version=VERSION, registry_version="fixture",
                        routes={r:["fake",2,1,2,500] for r in ROUTES},
                        sha256={partition:digest(blob)})
            inputs.append(decode(blob, partition, meta))
        train, ev = inputs
        keys = adapt(ev, True)
        panels = {}
        for name, delay in SCENARIOS.items():
            fitted = refit(self.api, fixture(), train, delay, {})
            x = design(self.features, ev, keys, fitted.history, delay)
            panels[name] = predict(fitted, x)
        self.assertEqual(len(simulated_order(evaluate(labels(ev, keys), keys, panels))), 4)
