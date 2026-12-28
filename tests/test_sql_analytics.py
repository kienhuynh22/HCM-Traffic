"""Public checks use empty schemas only. No study inputs or network required."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analytics"))
import traffic


class OfflineAnalytics(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect(config=traffic.CONFIG)
        self.addCleanup(self.db.close)
        fields = ", ".join(f'"{column}" VARCHAR' for column in traffic.columns())
        self.db.execute(f"CREATE TABLE stg_traffic_observations ({fields})")

    def test_empty_model_and_queries(self):
        traffic.schema(self.db)
        self.db.execute(traffic.sql("model"))
        for name in ("contract", "source"):
            self.assertFalse(any(traffic.rows(self.db, name)[0].values()))
        self.assertEqual(traffic.rows(self.db, "snapshot")[0]["dates"], 0)
        for query in traffic.QUERIES:
            with self.subTest(query=query):
                result = traffic.rows(self.db, "queries/" + query)
                if query == "Q01":
                    self.assertEqual(result[0]["scheduled"], 0)
                    self.assertIsNone(result[0]["ci_pct"])
                else:
                    self.assertEqual(result, [])

    def test_schema_drift(self):
        self.db.execute("ALTER TABLE stg_traffic_observations ALTER ci TYPE DOUBLE")
        with self.assertRaisesRegex(traffic.Failure, "columns_and_types"):
            traffic.schema(self.db)
        self.db.execute("ALTER TABLE stg_traffic_observations DROP COLUMN valid_ci")
        with self.assertRaisesRegex(traffic.Failure, "snapshot.fields"):
            traffic.schema(self.db)

    def test_empty_fails_private_validation(self):
        self.db.execute(traffic.sql("model"))
        with self.assertRaisesRegex(traffic.Failure, "snapshot.dates.*actual=0"):
            traffic.validate(self.db, {})

    def test_required_metrics_reject_null_and_nonfinite_values(self):
        for value in (None, float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(traffic.Failure):
                    traffic.check("scalar", value, value, 1e-12)
                with self.assertRaises(traffic.Failure):
                    traffic.number(value)
                # An invalid later value must fail before max() can hide it.
                with patch.object(traffic, "rows", return_value=[{"x": 0}, {"x": value}]):
                    with self.assertRaisesRegex(traffic.Failure, "invalid_cells"):
                        traffic.reconcile(self.db, {})

    def test_exact_key_coverage(self):
        for keys in ([], ["a"], ["a", "a"], ["a", "b", "c"], ["a", "c"]):
            with self.subTest(keys=keys), self.assertRaises(traffic.Failure):
                traffic.keys("coverage", keys, {"a", "b"})

    def test_unrelated_database_rejected(self):
        with self.assertRaisesRegex(traffic.Failure, "storage.owner"):
            traffic.owned(self.db)
        self.db.execute(traffic.sql("model"))
        self.db.execute(f"COMMENT ON TABLE stg_traffic_observations IS '{traffic.MARKER}'")
        self.db.execute("CREATE TABLE unrelated (id INTEGER)")
        with self.assertRaisesRegex(traffic.Failure, "storage.relations"):
            traffic.owned(self.db)

    def test_missing_inputs_and_bad_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "test.duckdb"
            for command, reason in [("build", "absent"), ("validate", "absent"),
                                    ("build", "SHA256 mismatch")]:
                if reason == "SHA256 mismatch":
                    (Path(folder) / "RESEARCH_FULL24_MANIFEST.json").write_text("{}")
                proc = subprocess.run(
                    [sys.executable, traffic.__file__, command, "--input", folder, "--db", str(target)],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(proc.returncode, 1)
                self.assertIn("FAIL input", proc.stderr)
                self.assertIn(reason, proc.stderr)
                self.assertIn("NOT RUN", proc.stderr)
                self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
