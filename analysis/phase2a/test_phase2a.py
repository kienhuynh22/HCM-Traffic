"""Offline tests. Synthetic units plus pinned train-only integration checks."""
import json
from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pandas as pd

from . import schema as s
from .__main__ import build, hashes
from .diagnostics import RouteIQR
from .quality import evaluate, classify, SPEED, RAIN, MASKS


class Units(unittest.TestCase):
    def test_types(self):
        self.assertIs(s.parse("false", "bool"), False)
        self.assertEqual(s.parse("0004", "string"), "0004")
        self.assertIsNone(s.parse("", "float"))
        self.assertEqual(s.parse("2026-11-19", "date"), date(2026, 11, 19))
        self.assertEqual(s.parse("16:00", "time"), time(16))
        for bad, kind in [("no", "bool"), ("NaN", "float"), ("Inf", "float"),
                          ("2026-11-19T15:00", "datetime"), ("3.0", "int"), ("A;;B", "codes")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                s.parse(bad, kind)

    def test_utc_id(self):
        row = SimpleNamespace(local_date=date(2026, 11, 19), time_slot=time(16), day_of_week=4,
                              day_type="weekday", scheduled_at=datetime.fromisoformat("2026-11-19T16:00+07:00"),
                              target_method="t", registry_version="v", segment_id="s", direction_id="a",
                              observation_id=s.sha(b'["t","v","s","a","2026-11-19T09:00:00+00:00"]'))
        s.temporal(row)
        row.scheduled_at = row.scheduled_at.replace(hour=17)
        with self.assertRaises(ValueError):
            s.temporal(row)

    def test_grid(self):
        raw = pd.DataFrame([["d", t, "id", t] for t in s.SLOTS], columns=s.KEY+["observation_id"])
        s.grid(raw, ["id"], ["d"])
        for bad in [raw.iloc[1:], pd.concat([raw, raw.iloc[:1]]), raw.assign(time_slot="16:02"),
                    raw.assign(local_date=s.GAP), raw.assign(observation_id="dup")]:
            with self.assertRaises(ValueError):
                s.grid(bad, ["id"], ["d"])

    def test_small_iqr(self):
        for data in [[], [1, 2, 4], [5]*8]:
            v = pd.Series(data, dtype=float)
            fit = RouteIQR().fit(v)
            self.assertNotEqual(fit.state, "ok")
            self.assertTrue(fit.transform(pd.Series([900])).isna().all())

    def test_fold_iqr(self):
        train = pd.Series([1., 2., 3., 4.])
        fit = RouteIQR().fit(train)
        self.assertEqual(fit.iqr, 1.5)
        self.assertEqual(fit.transform(pd.Series([fit.lower, fit.upper, 100.])).tolist(), [False, False, True])
        self.assertEqual(fit.n, 4)

    def test_unknown_and_qc(self):
        raw = pd.DataFrame("", index=range(4), columns=["observation_id", *s.KEY, SPEED, "ci", "ci_raw",
                                                        RAIN, "weather_code", "quality_reason_codes"])
        masks = pd.DataFrame(False, index=raw.index, columns=MASKS)
        raw.loc[1, "ci_raw"] = "0"
        raw.loc[2, "quality_reason_codes"] = "TARGET_COVERAGE_LOW;WEATHER_MISSING"
        masks.loc[3, "is_missed_slot"] = True
        result = classify(raw, masks)
        self.assertEqual(result.ci.tolist(), ["unknown", "raw_withheld", "qc_block", "missed"])
        self.assertEqual(result.weather.iloc[2], "resource_or_input_missing")


class Train(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.x, cls.schema, cls.routes, cls.status, _ = s.inspect(s.inputs())

    def test_bad_schema(self):
        with self.assertRaisesRegex(ValueError, "schema"):
            s.normalize(self.raw.drop(columns=["ci"]), self.schema)
        bad = self.raw.iloc[:1].copy()
        bad.loc[0, "ci"] = "broken"
        with self.assertRaisesRegex(ValueError, "row 2, ci"):
            s.normalize(bad, self.schema)

    def test_corrupt_source(self):
        original = Path.read_bytes

        def read(path):
            return b"broken" if path.name == "observations_full.csv" else original(path)

        with patch.object(Path, "read_bytes", read), self.assertRaisesRegex(ValueError, "checksum"):
            s.inputs()

    def test_masks(self):
        masks, _, detail = evaluate(self.raw, self.x, self.routes, self.status)
        self.assertTrue(detail.empty)
        self.assertEqual(masks.sum().tolist(), [5840, 5948, 6164, 5791, 12, 48, 0])
        self.assertEqual((masks.valid_ci & ~self.x.model_ready).sum(), 10)
        self.assertEqual((masks.valid_ci & ~masks.valid_speed).sum(), 147)
        self.assertEqual(classify(self.raw, masks).ci.eq("raw_withheld").sum(), 244)
        self.assertFalse(self.raw.local_date.eq(s.GAP).any())
        self.assertEqual(self.raw[masks.is_missed_slot].scheduled_at.unique().tolist(),
                         ["2026-11-26T16:00:00+07:00"])

    def test_zero_and_domain(self):
        template = self.raw[self.raw.quality_reason_codes == ""].iloc[[0]]
        raw = pd.concat([template]*8, ignore_index=True)
        raw.loc[0, [SPEED, RAIN, "ci", "ci_raw"]] = "0"
        for i, (name, v) in enumerate([(SPEED, "-1"), (RAIN, "-0.1"), ("ci", "1.01"), ("ci_raw", "-1"),
                                        ("weather_code", "50"), ("weather_gap_s", "1200"),
                                        ("absolute_speed_coverage", "0.2")], 1):
            raw.loc[i, name] = v
        masks, _, details = evaluate(raw, s.normalize(raw, self.schema), self.routes,
                                     pd.Series("complete", index=raw.index))
        self.assertTrue(masks.valid_all_metrics[0])
        self.assertFalse(masks.is_domain_violation[0])
        self.assertFalse(masks.valid_all_metrics[1:].any())
        self.assertTrue(masks.valid_ci[1])
        self.assertTrue(masks.valid_speed[3])
        self.assertIn("raw.ci_raw", set(details.rule))

    def test_prefix_independent_of_future(self):
        full = evaluate(self.raw, self.x, self.routes, self.status)[0]
        first = self.raw.local_date.eq(s.DATES[0])
        prefix = evaluate(self.raw[first], self.x[first], self.routes, self.status[first])[0]
        pd.testing.assert_frame_equal(prefix, full[first])

    def test_rebuild_and_access(self):
        allowed = {s.SOURCE / name for name in (*s.INPUTS, "SHA256.json")}
        before = {p: s.sha(p.read_bytes()) for p in allowed}
        original = Path.open
        seen = set()

        def guard(path, *args, **kwargs):
            if path.is_relative_to(s.ROOT/"data"):
                self.assertIn(path, allowed)
                seen.add(path)
            return original(path, *args, **kwargs)

        with TemporaryDirectory() as tmp, patch.object(Path, "open", guard):
            roots = [Path(tmp)/v for v in ("a", "b")]
            for root in roots:
                build(root/"train", root/"report")
                result = s.frame((root/"train/analytical.csv").read_bytes())
                pd.testing.assert_frame_equal(self.raw, result[self.raw.columns])
                self.assertEqual(set(result)-set(self.raw), set(MASKS))
                manifest = json.loads((root/"train/SHA256.json").read_bytes())
                for k, digest in manifest.items():
                    path = root/"report"/k.removeprefix("reports/phase2a/") if k.startswith("reports/") else root/"train"/k
                    self.assertEqual(s.sha(path.read_bytes()), digest)
            self.assertEqual(seen, allowed)
            self.assertEqual(hashes(roots[0]), hashes(roots[1]))
        self.assertEqual(before, {p: s.sha(p.read_bytes()) for p in allowed})


if __name__ == "__main__":
    unittest.main()
