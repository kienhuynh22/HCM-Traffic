import csv
import io
import json
import unittest
from datetime import datetime, time, timezone, timedelta
from unittest.mock import Mock

from validation_prep.core import ICT, Rejected, digest
from validation_prep.fixtures import ROUTES
from .analytical import EVAL, FIT, VERSION, MASKS, decode, schema
from .data_adapter import adapt, labels
from .policy import real_request, fixture, fingerprint
from .run_registry import SharedRegistry


def fake(days):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=sorted(schema()))
    writer.writeheader()
    for day in days:
        for route in ROUTES:
            for i in range(37):
                t = datetime.combine(day, time(16), ICT)+timedelta(minutes=i*5)
                key = ["fake","fixture",route,"D",t.astimezone(timezone.utc).isoformat()]
                writer.writerow(dict(dict.fromkeys(MASKS, "false"),
                    observation_id=digest(json.dumps(key, separators=(",", ":")).encode()),
                    registry_version="fixture", target_method="fake", segment_id=route,
                    segment_direction_id=route, direction_id="D", scheduled_at=t.isoformat(),
                    day_type="weekend" if day.weekday() >= 5 else "weekday",
                    local_date=day.isoformat(), day_of_week=day.isoweekday(),
                    time_slot=t.strftime("%H:%M"), road_type="fake", lanes_mean=2,
                    junction_count=1, signal_count=2, segment_length_m=500,
                    ci=".4" if i != 6 else "", valid_ci="true" if i != 6 else "false",
                    valid_weather="true", weather_code=51, precipitation_mm=0.5))
    return stream.getvalue().encode()


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = fake(EVAL)
        cls.meta = dict(version=VERSION, registry_version="fixture",
                        routes={r:["fake",2,1,2,500] for r in ROUTES},
                        sha256={"validation":digest(cls.data)})

    def test_mask(self):
        src = decode(self.data, "validation", self.meta)
        keys = adapt(src, True)
        self.assertEqual(len(keys), 2448)
        self.assertEqual(len(labels(src, keys)), 2448-6*12)
        with self.assertRaises(Rejected):
            adapt(src, False)

    def test_contract_errors(self):
        for blob in (self.data.replace(b"valid_ci", b"invalid_ci", 1),
                     self.data.replace(b"16:00", b"16:01", 1),
                     self.data.replace(b"true", b"True", 1),
                     self.data.replace(b"FAKE_00", b"FAKE_99", 1)):
            with self.assertRaises(Rejected):
                decode(blob, "validation", dict(self.meta, sha256={"validation":digest(blob)}))
        with self.assertRaises(Rejected):
            decode(b"", "validation", self.meta)

    def test_no_receipts(self):
        doc = fixture()
        doc.pop("scope")
        doc.update(status="APPROVED", approval=True, cross_family_tie_order=doc["order"],
                   target_implementation=dict(accepted_commit=doc["commit"],
                        source_sha256={"src/"+n+".py":v for n,v in doc["hashes"].items()}))
        doc["fingerprint"] = fingerprint(doc)
        loader = Mock()
        with self.assertRaises(PermissionError):
            real_request(doc, Mock(), "validation", "fake", loader)
        with self.assertRaises(Rejected):
            real_request(doc, Mock(), "test", "fake", loader)
        with self.assertRaises(Rejected):
            SharedRegistry({})
        loader.assert_not_called()

    def test_manifest_binding(self):
        from .inputs import verify_manifest, FILES
        doc = {"train_sha256": "a"*64}
        manifest = dict(version=VERSION, train="a"*64, split="validation",
                        files=dict.fromkeys(FILES, "b"*64))
        verify_manifest(manifest, doc)
        for field, value in (("split","test"), ("files",{}), ("train","c"*64)):
            with self.assertRaises(Rejected):
                verify_manifest(dict(manifest, **{field:value}), doc)

    def test_draft_and_direct_denied(self):
        from .preflight import preflight
        from .cli import authorized_run
        doc = fixture()
        doc["target_implementation"] = {}
        with self.assertRaises(Rejected):
            preflight(doc)
        with self.assertRaises(PermissionError):
            authorized_run(doc, "fake")

    def test_direct_input_denied_before_metadata(self):
        from unittest.mock import patch
        from .inputs import validation_inputs
        with patch("pathlib.Path.lstat", side_effect=AssertionError) as spy:
            with self.assertRaises(Rejected):
                validation_inputs({}, fixture(), Mock())
            spy.assert_not_called()

class ExecutionPreflight(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        from validation_prep.core import canonical
        from . import preflight as pf, policy
        from .inputs import FILES

        self.pf = pf
        config = fixture()
        doc = dict(config, status="APPROVED", scope="mock", approval=True,
                   candidate_freeze_approved=True, validation_locked=True, test_locked=True,
                   validation_authorized=False, test_access_authorized=False, winner=None,
                   runner_contract_sha256=policy.PIN, cross_family_tie_order=config["order"],
                   train_sha256="a"*64, target_implementation=dict(
                       accepted_commit=policy.COMMIT, runner_pin=policy.COMMIT,
                       source_sha256={"src/"+k+".py": h for k, h in config["hashes"].items()}))
        doc["fingerprint"] = fingerprint(doc)
        grant = dict(freeze=doc["fingerprint"], runner="mock-head", scope="validation",
                     authorized=True, run_id="mock", manifest=dict(
                         version=VERSION, split="validation", train=doc["train_sha256"],
                         files=dict.fromkeys(FILES, "b"*64)))
        pins = dict(approved_fingerprint=doc["fingerprint"], grant_sha256=digest(canonical(grant)))
        self.files = {pf.APPROVAL: doc, pf.RECEIPT: grant, pf.ANCHORS: pins}

        def source(path, base):
            if base == policy.CODE:
                return policy.safe(path, base)
            mock = Mock()
            mock.read_bytes.return_value = json.dumps(self.files[path]).encode()
            return mock

        self.enterContext(patch.object(pf, "safe", side_effect=source))
        self.enterContext(patch.object(pf.subprocess, "check_output", side_effect=[b"", b"mock-head"]))
        self.run_mock = self.enterContext(patch("validation_runner.cli.authorized_run", autospec=True))

    def test_execution(self):
        from . import policy

        def continuation(doc, run_id):
            auth = policy.TRUSTED_AUTHORITY
            loader = Mock()
            with self.assertRaisesRegex(Rejected, "no arbitrary loaders"):
                real_request(doc, auth, "validation", run_id, loader)
            with self.assertRaises(Rejected):
                real_request(doc, auth, "test", run_id, None)
            loader.assert_not_called()
            return "mock result"

        self.run_mock.side_effect = continuation
        self.assertEqual(self.pf.main("execute"), "mock result")
        self.run_mock.assert_called_once_with(self.files[self.pf.APPROVAL], "mock")
        self.assertIsNone(policy.TRUSTED_AUTHORITY)
        self.assertIsNone(policy.TRUSTED_RELEASE)

    def test_missing_grant(self):
        from unittest.mock import patch
        original = self.pf.safe.side_effect

        def missing(path, base):
            if path == self.pf.RECEIPT:
                raise FileNotFoundError
            return original(path, base)

        with patch.object(self.pf, "safe", side_effect=missing), self.assertRaises(FileNotFoundError):
            self.pf.main("execute")
        self.run_mock.assert_not_called()

    def test_wrong_pin(self):
        self.files[self.pf.ANCHORS]["approved_fingerprint"] = "0"*64
        with self.assertRaisesRegex(Rejected, "untrusted release"):
            self.pf.main("execute")
        self.run_mock.assert_not_called()
