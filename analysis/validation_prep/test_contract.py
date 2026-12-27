"""Run only with run_tests.py. No test discovery outside this package."""

import io
import json
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import cli, report, sources
from .core import FLAGS, RAW, SCENARIOS, Key, Label, Prediction, Rejected, canonical
from .csv_v1 import METRICS, PREDICTIONS, parse_tables, validate
from .fixtures import ROUTES, instant, schedule
from .mock_run import export
from .registry import Frozen, simulated
from .sources import MANIFEST, external_source, fixture_files


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.truth = {Key(r, instant(s.score[0])): Label(s.fold, 0.5)
                     for s in schedule() for r in ROUTES[:2]}
        cls.names = Frozen.seal(simulated()).names
        panel = {(m, s): {k: Prediction(v, False) for k in cls.truth
                          if m != RAW or k.route == ROUTES[0]}
                 for m in cls.names for s, v in zip(SCENARIOS, (0.625, 0.75))}
        cls.raw = {s: panel[RAW, s] for s in SCENARIOS}
        cls.blobs = export(panel, cls.truth)

    def parse(self, changes):
        return parse_tables({**self.blobs, **changes}, self.truth, self.names, self.raw)

    def change(self, file, col, value, reason, index=1):
        lines = self.blobs[file].decode().splitlines()
        row = lines[index].split(",")
        row[col] = value
        lines[index] = ",".join(row)
        with self.assertRaisesRegex(Rejected, f"{file}:{index + 1}: {reason}"):
            self.parse({file: "\n".join(lines).encode()})

    def test_roundtrip_and_cleanup(self):
        with fixture_files(self.blobs) as run:
            scores = validate(run, self.truth, self.names, self.raw)
            self.assertEqual(scores[RAW, "t_minus_5", "all"].coverage, 0.5)
            self.assertEqual(scores["B3", "t_minus_5", "all"].n, 6)
            self.assertEqual(scores["B3", "t_minus_10", "all"].mae, 0.25)
        self.assertFalse(run.root.exists())

    def test_wrong_fields(self):
        for col, value, reason in [
            (0, "none", "mo_hinh"), (0, RAW, "mo_hinh"), (1, "test", "tap"),
            (1, "validation", "tap"), (2, "other", "scenario"), (3, "all", "fold"),
            (3, "2", "fold/date"), (4, "wrong", "segment_direction_id"),
            (5, "2031-01-01", "local_date"), (6, "16:02", "time_slot"),
            (7, "16:10", "target_time"), (8, "0.51", "y_that mismatch"),
            (8, "NaN", "y_that numeric"), (9, "inf", "y_du_doan numeric"),
            (9, "1e999", "y_du_doan nonfinite"), (10, "true", "is_fallback"),
        ]:
            with self.subTest(col=col, value=value):
                self.change(PREDICTIONS, col, value, reason)

    def test_metric_fields(self):
        for col, value, reason, row in [
            (1, "validation", "tap", 1), (2, "wrong", "scenario", 1),
            (3, "0", "fold", 1), (4, "MSE", "chi_so", 1),
            (5, "NaN", "gia_tri numeric", 1), (5, "inf", "gia_tri numeric", 1),
            (5, "0.125002", "gia_tri mismatch", 1), (5, "1", "gia_tri mismatch", 3),
            (5, "1.1", "gia_tri range", 3), (6, "2", "n mismatch", 1),
            (6, "1.0", "n mismatch", 1), (5, "0.3", "gia_tri mismatch", 11),
        ]:
            with self.subTest(col=col, value=value):
                self.change(METRICS, col, value, reason, row)

    def test_metric_tolerance(self):
        self.parse({METRICS: self.blobs[METRICS].replace(b",0.125,", b",0.1250009,", 1)})

    def test_structure(self):
        for name in self.blobs:
            data = self.blobs[name]
            for bad, why in [
                (b"\xff", "UTF-8"), (data.replace(b",", b";"), "header"),
                (data.replace(b"mo_hinh,tap", b"tap,mo_hinh"), "header"),
                (data + b"\n", "width"), (data + b'"', "CSV syntax"),
                (data + data.splitlines()[1], "duplicate"),
            ]:
                with self.subTest(name=name, why=why), self.assertRaisesRegex(Rejected, why):
                    self.parse({name: bad})
        with self.assertRaisesRegex(Rejected, "missing metric"):
            self.parse({METRICS: b"\n".join(self.blobs[METRICS].splitlines()[:-1])})

    def test_common_missing_key_and_common_lie(self):
        rows = self.blobs[PREDICTIONS].splitlines()
        missing = [r for r in rows if b",FAKE_00,2031-11-26," not in r]
        with self.assertRaisesRegex(Rejected, "incomplete coverage"):
            self.parse({PREDICTIONS: b"\n".join(missing)})
        with self.assertRaisesRegex(Rejected, "y_that mismatch"):
            self.parse({PREDICTIONS: self.blobs[PREDICTIONS].replace(b",0.5,", b",0.6,")})

    def test_scenarios_swapped_or_lost(self):
        data = self.blobs[PREDICTIONS]
        switched = data.replace(b"minus_5", b"tmp").replace(b"minus_10", b"minus_5")
        with self.assertRaisesRegex(Rejected, "gia_tri mismatch"):
            self.parse({PREDICTIONS: switched.replace(b"tmp", b"minus_10")})
        with self.assertRaisesRegex(Rejected, "duplicate prediction"):
            self.parse({PREDICTIONS: data.replace(b"minus_10", b"minus_5")})
        with self.assertRaisesRegex(Rejected, "panel groups"):
            self.parse({PREDICTIONS: b"\n".join(
                row for row in data.splitlines() if b"minus_10" not in row)})

    def test_evaluation_cannot_enter_oof(self):
        with self.assertRaisesRegex(Rejected, "train OOF only"):
            parse_tables(self.blobs, {k: Label(0, 0.5) for k in self.truth}, self.names, self.raw)

    def test_manifest_replacement(self):
        with fixture_files(self.blobs) as run:
            (run.root / MANIFEST).write_bytes(b"{}")
            with self.assertRaisesRegex(Rejected, "manifest fingerprint"):
                run.verified()

    def test_bad_manifest_fields_before_csv(self):
        for field in ("schema", "source", "version", "commit", "approval"):
            with self.subTest(field=field), fixture_files(self.blobs) as run:
                path = run.root / MANIFEST
                body = json.loads(path.read_bytes())
                body["meta"][field] = "wrong"
                path.write_bytes(canonical(body))
                run.pinned = sources.digest(path.read_bytes())  # simulate malformed generator
                with patch.object(run, "_read", wraps=run._read) as spy:
                    with self.assertRaisesRegex(Rejected, "manifest metadata"):
                        run.verified()
                    spy.assert_called_once_with(MANIFEST)

    def test_wrong_hash_or_count_before_parser(self):
        for field, value, reason in [("rows", 0, "row count"), ("sha256", "a", "checksum")]:
            with self.subTest(field=field), fixture_files(self.blobs) as run:
                path = run.root / MANIFEST
                body = json.loads(path.read_bytes())
                body["files"][METRICS][field] = value
                path.write_bytes(canonical(body))
                run.pinned = sources.digest(path.read_bytes())
                with patch("validation_prep.csv_v1.parse_tables") as parser:
                    with self.assertRaisesRegex(Rejected, reason):
                        validate(run, self.truth, self.names, self.raw)
                    parser.assert_not_called()

    def test_real_source_denied_without_io(self):
        with fixture_files(self.blobs) as run:
            with patch.object(Path, "open") as op, patch.object(Path, "stat") as st, \
                    patch.object(Path, "lstat") as ls, patch("builtins.open") as builtin:
                for fake in ("../denied.csv", "unknown.csv", r"Z:\imaginary\outside.csv"):
                    with self.assertRaisesRegex(Rejected, "external sources locked"):
                        external_source(fake, synthetic=True)
                    with self.assertRaisesRegex(Rejected, "unknown source"):
                        run._read(fake)
                    with self.assertRaisesRegex(Rejected, "unknown source"):
                        validate(fake, self.truth, self.names, self.raw)
                for spy in (op, st, ls, builtin):
                    spy.assert_not_called()

    def test_symlink_or_windows_reparse_point(self):
        with fixture_files(self.blobs) as run:
            original = Path.lstat
            for mode, attr in [(stat.S_IFLNK, 0), (stat.S_IFREG, stat.FILE_ATTRIBUTE_REPARSE_POINT)]:
                def simulated(path):
                    if path.name == METRICS:
                        return type("Info", (), dict(st_mode=mode, st_file_attributes=attr))
                    return original(path)
                with patch.object(Path, "lstat", simulated), patch.object(Path, "open") as op:
                    with self.assertRaisesRegex(Rejected, "unsafe link"):
                        run._read(METRICS)
                    op.assert_not_called()

    def test_bytes_changed_in_place(self):
        with fixture_files(self.blobs) as run:
            (run.root / METRICS).write_bytes(b"bad")
            with self.assertRaisesRegex(Rejected, "checksum"):
                run.verified()

    def test_no_external_switches(self):
        script = Path(__file__).with_name("cli.py").resolve()
        with TemporaryDirectory() as work:
            for option in ("--force", "--real", "--data-path=imaginary", "--validation",
                           "--test", "--seed=7", "imaginary.csv"):
                result = subprocess.run([sys.executable, "-I", "-B", "-S", script, option],
                                        cwd=work, capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"unrecognized arguments", result.stderr)
                self.assertEqual(json.loads(result.stdout), FLAGS)
            self.assertEqual(list(Path(work).iterdir()), [])

    def test_unknown_names_before_creation(self):
        bad = {**self.blobs, "../outside.csv": b""}
        with patch.object(sources, "TemporaryDirectory") as temp:
            with self.assertRaisesRegex(Rejected, "unexpected fixture names"):
                with fixture_files(bad):
                    self.fail("unexpected fixture accepted")
            temp.assert_not_called()

    def test_cli_invariant_error_exit(self):
        with patch.object(sys, "argv", ["cli.py"]), patch.object(cli, "save") as writer, \
                patch.object(cli, "repeat", side_effect=Rejected("fixture test")), \
                patch.object(sys, "stdout", io.StringIO()), \
                patch.object(sys, "stderr", io.StringIO()) as err:
            self.assertEqual(cli.main(), 1)
            self.assertIn("fixture test", err.getvalue())
            writer.assert_not_called()

    def test_constructor_rejects_untrusted_directory_before_stat(self):
        with patch.object(Path, "lstat", side_effect=AssertionError("unexpected stat")), \
                patch.object(Path, "open") as op:
            with self.assertRaisesRegex(Rejected, "unknown fixture directory"):
                sources._Run(Path("untrusted"), self.blobs, b"{}")
            op.assert_not_called()

    def test_denied_report_before_io(self):
        with patch.object(Path, "mkdir", side_effect=AssertionError("unexpected mkdir")):
            with self.assertRaisesRegex(Rejected, "invalid synthetic report"):
                report.save({**FLAGS, "approval": True})
            with self.assertRaisesRegex(Rejected, "invalid synthetic report"):
                report.save({**FLAGS, "payload": "fake"})

    def test_valid_hash_invalid_semantics_and_cleanup(self):
        blobs = dict(self.blobs)
        blobs[PREDICTIONS] = blobs[PREDICTIONS].replace(b"train_oof", b"test", 1)
        with self.assertRaisesRegex(Rejected, "du_doan.csv:2: tap"):
            with fixture_files(blobs) as run:
                self.assertEqual(run.verified(), blobs)
                validate(run, self.truth, self.names, self.raw)
        self.assertFalse(run.root.exists())

    def test_parse_checked_bytes_even_if_disk_changes(self):
        with fixture_files(self.blobs) as run:
            verified = run.verified

            def verify_then_replace():
                data = verified()
                (run.root / PREDICTIONS).write_bytes(b"invalid")
                return data

            with patch.object(run, "verified", side_effect=verify_then_replace):
                validate(run, self.truth, self.names, self.raw)
            with self.assertRaisesRegex(Rejected, "checksum"):
                run.verified()

    def test_no_raw_reference(self):
        with self.assertRaisesRegex(Rejected, "raw reference"):
            parse_tables(self.blobs, self.truth, self.names, None)

    def test_synchronized_swap_requires_external_evidence(self):
        # Both raw series deliberately identical, remove any independent scenario marker.
        panel = {(m, s): {k: Prediction(.5 if m == RAW else v, False) for k in self.truth}
                 for m in self.names for s, v in zip(SCENARIOS, (.625, .75))}
        raw = {s: panel[RAW, s] for s in SCENARIOS}
        swapped = {name: data.replace(b"minus_5", b"tmp").replace(b"minus_10", b"minus_5")
                   .replace(b"tmp", b"minus_10") for name, data in export(panel, self.truth).items()}
        with fixture_files(swapped) as run:
            scores = validate(run, self.truth, self.names, raw)
        self.assertEqual(scores["B3", "t_minus_5", "all"].mae, .25)
        self.assertNotEqual(scores["B3", "t_minus_5", "all"].mae, .125)

    def test_large_metric_absolute_tolerance(self):
        panel = {(m, s): {k: Prediction(1_000_000.5, False) for k in self.truth}
                 for m in self.names for s in SCENARIOS}
        blobs = export(panel, self.truth)
        blobs[METRICS] = blobs[METRICS].replace(b",1000000.0,", b",1000000.00001,", 1)
        with self.assertRaisesRegex(Rejected, "gia_tri mismatch"):
            parse_tables(blobs, self.truth, self.names, {s: panel[RAW, s] for s in SCENARIOS})

    def test_actual_file_replaced(self):
        with fixture_files(self.blobs) as run:
            p = run.root / METRICS
            p.rename(run.root / "initial")
            p.write_bytes(self.blobs[METRICS])
            with patch.object(Path, "open") as op:
                with self.assertRaisesRegex(Rejected, "foreign fixture"):
                    run._read(METRICS)
                op.assert_not_called()

    def test_exclusive_reporting_and_nested_change(self):
        with TemporaryDirectory() as root:
            module = Path(root).resolve() / "analysis" / "validation_prep" / "report.py"
            with patch.object(report, "__file__", str(module)):
                sample = report._Aggregate({**FLAGS, "totals": {"n": 6}})
                first = report.save(sample)
                old = first.read_bytes()
                second = report.save(report._Aggregate({**FLAGS, "totals": {"n": 7}}))
                self.assertNotEqual(first, second)
                self.assertEqual(first.read_bytes(), old)
                self.assertEqual(first.parent, Path(root).resolve() / ".local" / "qa"
                                 / "phase3b_1_validation_synthetic")
                sample["totals"]["n"] = 8
                with self.assertRaisesRegex(Rejected, "modified aggregate"):
                    report.save(sample)

    def test_zero_metric_count(self):
        self.change(METRICS, 6, "0", "n mismatch")
