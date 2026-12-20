import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from validation_prep.core import Rejected, Prediction, Label
from validation_prep.fixtures import tiny
from .cli import save
from .evaluation import metrics
from .policy import OUT, FLAGS, ROOT, safe, fixture, fingerprint, verify
from .run_registry import Registry


class Review(unittest.TestCase):
    def test_nested(self):
        for change in (
            lambda d: d["eligible"]["RF_selected"]["params"].update(max_depth=12),
            lambda d: d["features"].reverse(),
            lambda d: d["order"].pop(),
            lambda d: d["order"].reverse(),
            lambda d: d["order"].append(d["order"][0]),
            lambda d: d["reference_only"].append(d["order"][0]),
            lambda d: d["eligible"].pop("B3_hybrid"),
            lambda d: d["delays"].update(t_minus_5=0),
        ):
            doc = fixture()
            change(doc)
            doc["fingerprint"] = fingerprint(doc)
            with self.assertRaises(Rejected):
                verify(doc)

    def test_import_and_cli(self):
        program = """import os,sys
sys.path.insert(0,'analysis')
before = dict(os.environ)
import validation_runner.cli
assert before == dict(os.environ) and 'numpy' not in sys.modules"""
        subprocess.run([sys.executable, "-I", "-S", "-B", "-c", program], cwd=ROOT, check=True)
        p = subprocess.run([sys.executable, "-I", "-B", "analysis/validation_runner/cli.py",
                            "--force"], cwd=ROOT, capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn(b"synthetic only", p.stderr)

    def test_paths(self):
        for root, name in [(ROOT, "SYNTHETIC_RUN.json"), (OUT/"..", "SYNTHETIC_RUN.json"),
                           (OUT/"fake", "../x"), (OUT, "x")]:
            with self.assertRaises(Rejected):
                save(root, name, FLAGS)
        with patch.object(Path, "lstat") as stat:
            stat.return_value.st_mode = 0o040755
            stat.return_value.st_file_attributes = 1024
            with self.assertRaises(Rejected):
                safe(OUT, OUT)
            stat.return_value.st_mode = 0o120777
            stat.return_value.st_file_attributes = 0
            with self.assertRaises(Rejected):
                safe(OUT, OUT)

    def test_payload(self):
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            with self.assertRaises(Rejected):
                save(Path(folder), "SYNTHETIC_RUN.json", dict(FLAGS, real_data_access=True))
            self.assertFalse(list(Path(folder).iterdir()))

    def test_numeric_and_empty(self):
        key = next(iter(tiny()))
        truth = {key: Label(0, .5)}
        for bad in (True, -1., 1e300, 10**400):
            with self.assertRaises(Rejected):
                metrics(truth, {key: Prediction(bad, False)})
        with self.assertRaises(Rejected):
            metrics({}, {})
        self.assertEqual(metrics(truth, {}, True)["missing"], 1)
        self.assertEqual(metrics(truth, {key: Prediction(.25, True)})["fallback_rate"], 1)

    def test_competing_processes(self):
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            program = """import sys,sqlite3
sys.path.insert(0,'analysis')
from validation_runner.run_registry import Registry, Path
try:
    Registry(Path(sys.argv[1]), {'dataset':sys.argv[2], 'freeze':sys.argv[2]})
except sqlite3.IntegrityError:
    sys.exit(9)"""
            jobs = [subprocess.Popen([sys.executable, "-I", "-B", "-c", program, folder, i],
                                     cwd=ROOT) for i in ("a","b")]
            self.assertEqual(sorted(j.wait() for j in jobs), [0, 9])

    def test_interrupted_transaction(self):
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            reg = Registry(Path(folder), {})
            reg.advance("AUTHORIZED")
            reg.advance("RUNNING")
            reg.advance("LABELS_OPEN")
            reg.advance("SCORED")
            program = """import sys,os,sqlite3
db=sqlite3.connect(sys.argv[1])
db.execute("DELETE FROM events")
os._exit(7)"""
            code = subprocess.call([sys.executable, "-I", "-B", "-c", program, str(reg.db)])
            self.assertEqual(code, 7)
            with self.assertRaises(sqlite3.IntegrityError):
                Registry(Path(folder), {})
            reg.advance("COMPLETED", report={"synthetic": True})
            with self.assertRaises(sqlite3.IntegrityError):
                Registry(Path(folder), {"dataset": "changed"})
            with tempfile.TemporaryDirectory(dir=OUT) as separate:
                self.assertEqual(Registry(Path(separate), {}).phase, "CREATED")

    def test_orphan_output(self):
        with tempfile.TemporaryDirectory(dir=OUT) as folder:
            path = Path(folder)
            (path/"SYNTHETIC_RUN.json").write_text("{}")
            with self.assertRaises(Rejected):
                Registry(path, {})
