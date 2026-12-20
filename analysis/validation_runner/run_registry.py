"""Single logical evaluation per synthetic registry, regardless of input revisions."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from validation_prep.core import require
from .policy import FLAGS, OUT, safe

TRIAL = "synthetic/DS111-2031/evaluation"
STEPS = ("CREATED", "AUTHORIZED", "RUNNING", "LABELS_OPEN", "SCORED", "COMPLETED")


class Registry:
    def __init__(self, root: Path, metadata: dict):
        require(root.parent == OUT, "registry root")
        self.db = safe(root / "synthetic.sqlite", OUT)
        for name in ("SYNTHETIC_RUN.json", "SYNTHETIC_VARIANT.json"):
            require(not safe(root / name, OUT).exists(), "inspect prior output")
        for suffix in ("-journal", "-wal", "-shm"):
            safe(Path(str(self.db)+suffix), OUT)
        self.meta = dict(metadata, **FLAGS, run_id=uuid4().hex)
        self.phase = None
        self._record("CREATED")

    trial = TRIAL
    flags = FLAGS

    def _record(self, status: str, **fields):
        record = dict(self.meta, **fields)
        record.update(self.flags, status=status, timestamp=datetime.now(timezone.utc).isoformat(),
                      completed=status == "COMPLETED", run_id=self.meta["run_id"])
        target = self.db if self.trial == TRIAL else self.db.as_uri()+"?mode=rw"
        with closing(sqlite3.connect(target, uri=self.trial != TRIAL)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS events("
                       "trial TEXT,status TEXT,record TEXT,PRIMARY KEY(trial,status))")
            if self.phase is not None:
                last = db.execute("SELECT record FROM events WHERE trial=? ORDER BY rowid DESC LIMIT 1",
                                  (self.trial,)).fetchone()
                require(last and json.loads(last[0])["status"] == self.phase and
                        json.loads(last[0])["run_id"] == record["run_id"], "stale transition")
            db.execute("INSERT INTO events VALUES (?,?,?)",
                       (self.trial, status, json.dumps(record, allow_nan=False)))
        self.phase = status

    def advance(self, status: str, **fields):
        require(self.phase not in ("COMPLETED", "FAILED") and
                (status == "FAILED" or status == STEPS[STEPS.index(self.phase)+1]), "transition")
        self._record(status, **fields)


class SharedRegistry(Registry):
    # Single workspace identity, independent of reports, run id and revisions.
    trial = "DS111/main12/validation"
    flags = {"scope": "validation"}

    def __init__(self, metadata: dict):
        from .policy import QA, TRUSTED_RELEASE
        require(TRUSTED_RELEASE is not None and metadata["freeze"] == TRUSTED_RELEASE,
                "shared registry disabled")
        # Must be provisioned once under operator control. Never silently recreate.
        self.db = safe(QA / "ds111_validation.sqlite", QA)
        require(self.db.is_file(), "missing protected registry")
        for suffix in ("-journal", "-wal", "-shm"):
            safe(Path(str(self.db)+suffix), QA)
        with closing(sqlite3.connect(self.db.as_uri()+"?mode=rw", uri=True)) as db:
            require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
                    and db.execute("PRAGMA user_version").fetchone() == (311,),
                    "unverified registry")
        self.meta = dict(metadata)
        self.phase = None
        self._record("CREATED")
