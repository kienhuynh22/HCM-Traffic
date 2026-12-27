import math
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock
from validation_prep.core import Prediction, Label, Rejected, SCENARIOS
from validation_prep.fixtures import tiny
from .policy import fixture, OUT, ORDER, REF, verify, fingerprint, real_request, rehearsal
from .data_adapter import synthetic, adapt
from .evaluation import checked, metrics, simulated_order, evaluate
from .run_registry import Registry


class PolicyTests(unittest.TestCase):
    def test_A_no_io(self):
        doc = fixture()
        for split in ("validation", "test"):
            loader = Mock()
            with self.assertRaises(PermissionError):
                real_request(doc, rehearsal(doc, "SYNTHETIC_ONLY"), split, "new", loader)
            with self.assertRaises(Rejected):
                real_request(dict(doc, approval=True), Mock(), split, "new", loader)
            loader.assert_not_called()
            with self.assertRaises(Rejected):
                rehearsal(doc, split)

    def test_B_tampering(self):
        doc = fixture()
        verify(doc)
        for key in doc:
            x = dict(doc, **{key: "changed"})
            if key != "fingerprint":
                x["fingerprint"] = fingerprint(x)
            with self.assertRaises(Rejected, msg=key):
                verify(x)

    def test_C_contract(self):
        src = synthetic(False)
        r = src.rows[0]
        self.assertEqual(len(adapt(src, False)), 5712)
        for bad in [replace(src, version="old"), synthetic(True), replace(src, rows=src.rows[1:]),
                    replace(src, rows=tuple(reversed(src.rows)))]:
            with self.assertRaises(Rejected):
                adapt(bad, False)
        for row in (src.rows[1], replace(r, ci=True), replace(r, rain=math.inf),
                    replace(r, published=r.published.replace(tzinfo=None)),
                    replace(r, key=replace(r.key, route="FAKE_99"))):
            with self.assertRaises(Rejected):
                adapt(replace(src, rows=(row,)+src.rows[1:]), False)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.t = {k: Label(0, 0.25) for k in tiny()}
        self.series = {k: Prediction(x, False) for k, x in zip(self.t, (0.25, 0.5, 0.75))}
        self.scores = {s: {m: dict(mae=.2, rmse=.3, coverage=1) for m in ORDER}
                       for s in SCENARIOS}

    def test_I_hand(self):
        a = metrics(self.t, self.series)
        self.assertEqual(a["mae"], .25)
        self.assertAlmostEqual(a["rmse"], math.sqrt(5/48))
        self.assertEqual(a["mae_day"], .1875)
        self.assertEqual(list(a["route"].values()), [.25])
        self.assertEqual(list(a["slot"].values()), [0, .25, .5])
        self.series.pop(next(iter(self.t)))
        self.assertEqual(metrics(self.t, self.series, True)["coverage"], 2/3)

    def test_I_bad_rows(self):
        rows = [(k, .25, p) for k, p in self.series.items()]
        k = rows[0][0]
        for bad in [rows+rows[:1], rows[1:], [(k, .3, rows[0][2])]+rows[1:],
                    [(replace(k, route="extra"), .25, rows[0][2])]+rows[1:],
                    *[[(k, .25, Prediction(n, False))]+rows[1:] for n in (math.nan, math.inf)]]:
            with self.assertRaises(Rejected):
                checked(bad, self.t)

    def test_I_missing_one_or_all(self):
        for models in (ORDER[:1], ORDER):
            panel = {s: {m: self.series.copy() for m in ORDER+REF} for s in SCENARIOS}
            for m in models:
                panel["t_minus_10"][m].pop(next(iter(self.t)))
            with self.assertRaises(Rejected):
                evaluate(self.t, tuple(self.t), panel)

    def test_J_winners(self):
        primary = self.scores["t_minus_5"]
        for m in ORDER:
            primary[m]["mae"] -= 1e-9
            self.assertEqual(simulated_order(self.scores)[0], m)
            primary[m]["mae"] = .2

    def test_J_ties(self):
        a = self.scores["t_minus_5"]
        self.scores["t_minus_5"] = dict(reversed(list(a.items())))
        self.scores["t_minus_5"]["Ridge_ref"] = dict(mae=0, rmse=0)
        self.scores["t_minus_10"][ORDER[-1]]["mae"] = 0
        self.assertEqual(simulated_order(self.scores), list(ORDER))
        a[ORDER[2]]["rmse"] = .25
        self.assertEqual(simulated_order(self.scores)[0], ORDER[2])
        a[ORDER[1]]["coverage"] = .999
        with self.assertRaises(Rejected):
            simulated_order(self.scores)


class RegistryTests(unittest.TestCase):
    def test_K_concurrent(self):
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            def reserve(i):
                try:
                    Registry(Path(tmp), dict(dataset="fake", authorization=i))
                    return True
                except sqlite3.IntegrityError:
                    return False
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sum(pool.map(reserve, range(2))), 1)

    def test_K_terminals(self):
        for last in ("RUNNING", "LABELS_OPEN", "SCORED", "COMPLETED"):
            with tempfile.TemporaryDirectory(dir=OUT) as tmp:
                reg = Registry(Path(tmp), dict(dataset="fake"))
                for phase in ("AUTHORIZED","RUNNING","LABELS_OPEN","SCORED","COMPLETED"):
                    reg.advance(phase)
                    if phase == last:
                        break
                if last != "COMPLETED":
                    reg.advance("FAILED", failed_after=last)
                with self.assertRaises(Rejected):
                    reg.advance("RUNNING")
                with self.assertRaises(sqlite3.IntegrityError):
                    Registry(Path(tmp), dict(dataset="fake"))
