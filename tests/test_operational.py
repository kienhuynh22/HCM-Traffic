import csv
import io
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import yaml

from scripts import export_operational as export
from scripts.check_run_guard import check_duplicate_live_capture
from scripts.operational_window import allowed
from src.storage.state import State

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/capture_13paths.yml"


class Operational(unittest.TestCase):
    def test_window(self):
        for day in (19, 20, 21, 22, 23, 24, 25):
            now = datetime(2026, 12, day, 8, 40, tzinfo=timezone.utc)
            self.assertEqual(allowed(now, "schedule", {}), 20 <= day <= 24)
        now = datetime(2026, 12, 20, 8, 30, tzinfo=timezone.utc)
        for dt in (now.replace(year=2027), now.replace(minute=29), now.replace(hour=9, minute=0)):
            self.assertFalse(allowed(dt, "schedule", {}))
        self.assertTrue(allowed(now.astimezone(export.ICT), "schedule", {}))
        flags = dict(DATE="2026-12-20", MODE="afternoon_37slots", INIT="false",
                     AUTOMATED="true", DRY="false")
        self.assertTrue(allowed(now, "workflow_dispatch", flags))
        for k, v in (("DATE", "2026-12-21"), ("MODE", "trial_3slots"), ("INIT", "true"),
                     ("AUTOMATED", "false"), ("IMPORT_SOURCE", "other")):
            self.assertFalse(allowed(now, "workflow_dispatch", dict(flags, **{k: v})))

    def test_workflow(self):
        y = yaml.safe_load(WORKFLOW.read_text(encoding="utf8"))
        self.assertEqual(y["concurrency"], {"group": "capture-13paths", "cancel-in-progress": False})
        self.assertEqual(y["jobs"]["capture"]["needs"], "window")
        self.assertIn("refs/heads/master", y["jobs"]["window"]["if"])
        self.assertIn("allowed == 'true'", y["jobs"]["capture"]["if"])
        self.assertEqual(set(y["permissions"].values()), {"read"})
        uploads = [s["with"]["path"] for s in y["jobs"]["capture"]["steps"]
                   if "upload-artifact" in s.get("uses", "")]
        self.assertEqual(len(uploads), 2)
        self.assertFalse(any("run_bundles" in p or "logs/" in p for p in uploads))
        self.assertIn("*.json.cms", uploads[1])

    def test_race_duplicate_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"fixture.sqlite"
            state = State(path)
            with ThreadPoolExecutor(2) as workers:
                claims = list(workers.map(lambda i: state.claim(
                    "hcm_urban_13paths", export.REGISTRY, "2026-12-20T09:00:00Z", str(i)), range(2)))
            self.assertEqual(sum(claims), 1)
            self.assertTrue(check_duplicate_live_capture(
                path, "2026-12-20", "afternoon_37slots", False)[0])
            for provider in ("traffic", "weather"):
                with self.assertRaisesRegex(RuntimeError, "DAILY_ATTEMPT_CAP_EXHAUSTED"):
                    state.reserve("fake", provider, "slot", "r", 1, None, None, daily_cap=0)

    def test_export(self):
        day = "2026-12-20"
        for invalid in ("2026-12-13", "2026-12-19", "2026-12-25", "2027-12-20"):
            with self.assertRaisesRegex(ValueError, "scope"):
                export.session(b"", invalid, {})
        fields = {r["column"] for r in csv.DictReader(
            (export.REFERENCE/"dictionary.tsv").read_text(encoding="utf8").splitlines(), delimiter="\t")}
        buf = io.StringIO()
        writer = csv.DictWriter(buf, sorted(fields-{"study_id"})+["study_id"])
        writer.writeheader()
        for slot in export.SLOTS:
            for route, meta in export.ROUTES.items():
                a, b = route.split("__")
                stamp = day+"T"+slot+":00+07:00"
                utc = datetime.fromisoformat(stamp).astimezone(timezone.utc).isoformat()
                parts = ["mock", export.REGISTRY, a, b, utc]
                writer.writerow(dict(segment_id=a, direction_id=b, segment_direction_id=route,
                    target_method="mock", observation_id=export.sha(json.dumps(
                        parts, separators=(",", ":")).encode()), scheduled_at=stamp,
                    local_date=day, time_slot=slot, direction_label="test",
                    study_id="hcm_urban_13paths", schema_version="2.0-relative-ci",
                    collection_kind="scheduled", registry_version=export.REGISTRY,
                    processing_policy_sha256=export.POLICY, road_name=meta["road_name"],
                    segment_length_m=meta["length_m"], ci_ready="false", ci_status="missing"))
        blob = buf.getvalue().encode()
        data = export.session(blob, day, {})
        self.assertFalse(data["research_eligible"])
        self.assertEqual(data["source_mode"], "REPLAY")
        self.assertEqual(len(data["frames"]), 37)
        for frame in data["frames"]:
            self.assertEqual({r["segment_direction_id"] for r in frame["rows"]}, export.MAIN)
            self.assertTrue(all(r["congestion_index"] is None for r in frame["rows"]))
        with self.assertRaises(ValueError):
            export.session(blob+blob.splitlines(True)[1], day, {})
