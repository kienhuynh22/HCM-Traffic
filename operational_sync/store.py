"""Private, immutable build generations. CURRENT is the only publication point."""
import json
import os
import re
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .source import ICT, NEW, ROOT, SEED, Stop, digest, require

sys.path.insert(0, str(ROOT / "dynamic"))
import tao_demo as builder  # noqa: E402

ROUTES = ROOT / "analysis/phase1/routes.json"
DIRECTIONS = {x["id"]: x["road_name"] for x in builder.hd.catalog_main12(ROUTES)}
PINS = {
    "dynamic_dashboard_Loc_v1.zip": "50db57d95fb5f9116e2ba5be3495d9a49a33f2c1751d1f325f1660909a4e55a7",
    "dynamic_dashboard_real_data_Loc_v1.zip": "c4e8a745fdedca29ae9770dcbd7eeb6e5650f97b139fe55452a86aca601766df",
    "phase5_Loc_dashboard_full24_v1.zip": "2c61dea06b9cb3535da472ff010f0254c040bd54facec340b248c804f82f5c1d",
}
# Hash of the accepted research block and all research replay sessions (5500467).
FROZEN = "965e685df8a68e95cd53c8a4b0cee9bced1721288579bb5e59fa5975f8813841"


def now():
    return datetime.now(ICT).isoformat()


def inputs(home):
    paths = [home / "deliverables" / name for name in PINS]
    for path in paths:
        require(path.is_file() and digest(path.read_bytes()) == PINS[path.name],
                f"Missing or changed input: {path.name}")
    return paths


def validate(blob, day, info):
    require(day in SEED + NEW, "Disallowed date")
    p = json.loads(blob)
    json.dumps(p, allow_nan=False)
    try:
        builder.hd.kiem_phien(p, set(DIRECTIONS))
    except builder.hd.LoiHopDong:
        raise Stop(f"{day}: rejected by dashboard frame/grid/quality validator") from None
    prov = p["provenance"]
    for name in ("artifact_id", "artifact_sha256"):
        require(name not in prov or prov[name] == info[name], "Artifact provenance mismatch")
    require(prov["source_mode"] == "observed" and prov["registry"] == "main13_20261117_869a0f5a"
            and re.fullmatch("[0-9a-f]{64}", prov["csv_sha256"])
            and all(prov[k] == info[k] for k in ("run_id", "commit")), "Provenance mismatch")
    for obj in [p, *p["frames"]]:
        require(obj["session_date"] == obj["collection_date"] == day
                and obj["schema_version"] == "1.0" and obj["source_mode"] == "REPLAY"
                and obj["timezone"] == "Asia/Ho_Chi_Minh" and obj["data_scope"] == "operational"
                and obj["source_origin"] == "observed" and obj["research_eligible"] is False,
                "Session date, scope or provenance mismatch")
    for f in p["frames"]:
        require(f["data_version"] == f"{day}-{f['time_slot']}-{prov['csv_sha256'][:16]}",
                "Version mismatch")
        require(len(f["rows"]) == 12 and {r["segment_direction_id"] for r in f["rows"]} == DIRECTIONS.keys(),
                "Incomplete main12 grid")
        for row in f["rows"]:
            require(DIRECTIONS[row["segment_direction_id"]] == row["road_name"], "Road mismatch")
            for field, flag in (("speed_kmh", "valid_speed"), ("congestion_index", "valid_ci"),
                                ("precipitation_mm", "valid_weather"), ("weather_code", "valid_weather")):
                require((row[field] is not None) == row["quality_flags"][flag], "Invalid measurement mask")
    return p


def add(records, day, info, blob):
    validate(blob, day, info)
    rec = dict(info, date=day, session_sha256=digest(blob), imported=now(), qc="PASS", frames=37, keys=444)
    if day in records:
        prev = records[day][0]
        require(all(prev[k] == rec[k] for k in rec if k != "imported"), f"{day}: conflicting import")
        return
    records[day] = rec, blob


def seed(path):
    files, _ = builder.doc_goi(path)
    records = {}
    for day in SEED:
        blob = files[f"sessions/{day}.json"]
        prov = json.loads(blob)["provenance"]
        add(records, day, {k: prov[k] for k in ("run_id", "commit", "artifact_id", "artifact_sha256")}, blob)
    return records


def verify_html(path, records):
    text = path.read_text("utf8")
    cfg = json.loads(re.search(r'<script[^>]*id="cfg"[^>]*>(.*?)</script>', text, re.S)[1])
    research = [s for s in cfg["sessions"] if s.get("data_scope") == "research"]
    frozen = [cfg["research"], research]
    require(digest(json.dumps(frozen, sort_keys=True).encode()) == FROZEN,
            "Research, ML or historical references changed")
    obs = [s for s in cfg["sessions"] if s.get("data_scope") == "operational"]
    require([s["session_date"] for s in obs] == sorted(records), "Operational list mismatch")
    for s in obs:
        s.pop("label", None)
        require(s == json.loads(records[s["session_date"]][1]), "Operational payload changed")
    return cfg["research"]["manifest"]["dates"]


@contextmanager
def lock(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / "writer.lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Stop("Another sync is writing") from None
        yield


def write(path, blob):
    with path.open("xb") as out:
        out.write(blob)
        out.flush()
        os.fsync(out.fileno())


def switch(root, ident):
    tmp = root / (uuid.uuid4().hex + ".tmp")
    write(tmp, ident.encode())
    os.replace(tmp, root / "CURRENT")


def generation(root, ident):
    require(re.fullmatch("[a-f0-9]{64}", ident), "Invalid generation pointer")
    folder = root / "builds" / ident
    raw = (folder / "manifest.json").read_bytes()
    require(digest(raw) == ident, "Manifest mismatch")
    return folder, json.loads(raw)


def load(root, ident=None, check_html=True):
    if ident is None:
        if not (root / "CURRENT").exists():
            return {}, None
        ident = (root / "CURRENT").read_text("ascii")
    folder, meta = generation(root, ident)
    records = {}
    for day, rec in meta["sessions"].items():
        require(day in SEED + NEW, "Invalid stored date")
        blob = (folder / "bundle/sessions" / (day + ".json")).read_bytes()
        require(digest(blob) == rec["session_sha256"], "Stored session checksum mismatch")
        validate(blob, day, rec)
        records[day] = rec, blob
    html = folder / "dashboard.html"
    if check_html:
        require(digest(html.read_bytes()) == meta["html_sha256"], "HTML mismatch. Run --rebuild")
    return records, dict(meta, id=ident, html=str(html))


def rollback(root):
    current = (root / "CURRENT").read_text("ascii")
    previous = generation(root, current)[1]["previous"]
    require(previous, "No earlier generation")
    load(root, previous)
    switch(root, previous)


def publish(root, records, paths, previous=None):
    builds = root / "builds"
    builds.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        bundle = folder / "bundle"
        (bundle / "sessions").mkdir(parents=True)
        sums = []
        for day, (rec, blob) in sorted(records.items()):
            validate(blob, day, rec)
            require(digest(blob) == rec["session_sha256"], "Input changed")
            write(bundle / f"sessions/{day}.json", blob)
            sums.append(f"{digest(blob)}  sessions/{day}.json\n")
        write(bundle / "SHA256SUMS", "".join(sums).encode())
        html = folder / "dashboard.html"
        builder.build(paths[0], ROUTES, html, sessions=bundle if records else None, research=paths[2])
        dates = verify_html(html, records)
        with html.open("rb+") as stream:
            os.fsync(stream.fileno())
        meta = dict(previous=previous, built=now(), build="PASS", research=dates,
                    html_sha256=digest(html.read_bytes()), sessions={d: r for d, (r, _) in records.items()})
        raw = json.dumps(meta, sort_keys=True, indent=2).encode()
        write(folder / "manifest.json", raw)
        ident = digest(raw)
        # Leave a verified but unreferenced generation if the pointer swap fails.
        folder.rename(builds / ident)
        load(root, ident)
        switch(root, ident)
