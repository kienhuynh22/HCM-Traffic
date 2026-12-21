"""Read-only GitHub discovery and authenticated CMS ingestion."""
import io
import json
import re
import shutil
import subprocess
import zipfile
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICT = timezone(timedelta(hours=7))
REPO = "kienhuynh22/HCM-Traffic"
PROJECT = 1460239517
WORKFLOW = 422466556
NEW = tuple(f"2026-12-{d}" for d in range(21, 25))
SEED = ("2026-12-14", "2026-12-15")
STEPS = {
    "Execute Capture Run (Trial or Afternoon)",
    "Export isolated main12 replay after successful capture",
    "Upload encrypted dashboard session only",
}
LIMIT = 8 * 1024 * 1024


class Stop(Exception):
    """Safe to show to the operator."""


def require(condition, reason):
    if not condition:
        raise Stop(reason)


def digest(blob):
    return sha256(blob).hexdigest()


def command(args, reason, data=b""):
    try:
        return subprocess.run(args, input=data, capture_output=True, check=True,
                              timeout=90, cwd=ROOT).stdout
    except (OSError, subprocess.SubprocessError):
        raise Stop(reason) from None


def workspace():
    path = command(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                   "Cannot resolve main Git workspace")
    return Path(path.decode().strip()).parent


def api(path, binary=False):
    raw = command(["gh", "api", "--hostname", "github.com", "--method", "GET",
                   f"repos/{REPO}/actions/{path}"], "GitHub GET failed. Check gh auth and Actions read access")
    return raw if binary else json.loads(raw)


def pages(path, key):
    for num in range(1, 6):
        sep = "&" if "?" in path else "?"
        result = api(f"{path}{sep}per_page=100&page={num}")
        yield from result[key]
        if num * 100 >= result["total_count"]:
            return
    raise Stop("Too many results. Review manually")


def local_day(stamp):
    date = datetime.fromisoformat(stamp)
    require(date.tzinfo is not None, "Missing GitHub timezone")
    return date.astimezone(ICT).date().isoformat()


def eligible(run):
    title = "Capture 13 Paths [afternoon_37slots live"
    names = {title + "]"} if run["event"] == "schedule" else {
        title + " auto-vn]", title + " " + local_day(run["created_at"]) + "]"}
    return (run["workflow_id"] == WORKFLOW and run["display_title"] in names
            and run["path"] == ".github/workflows/capture_13paths.yml"
            and run["head_branch"] == "master" and run["event"] in ("schedule", "workflow_dispatch")
            and run["status"] == "completed" and run["conclusion"] == "success"
            and run["run_number"] != 58 and type(run["id"]) is int and run["id"] > 0
            and re.fullmatch("[a-f0-9]{40}", run["head_sha"])
            and all((run.get(k) or {}).get("id") == PROJECT
                    and run[k]["full_name"] == REPO for k in ("repository", "head_repository")))


def executed(job, run):
    steps = {s["name"] for s in job.get("steps", [])
             if s["status"] == "completed" and s["conclusion"] == "success"}
    return (job["run_id"] == run["id"] and job["run_attempt"] == run["run_attempt"]
            and job["head_sha"] == run["head_sha"] and job["name"] == "Execute 13-Path Capture"
            and job["status"] == "completed" and job["conclusion"] == "success"
            and STEPS <= steps)


def identify(a, run, day):
    ref = a.get("workflow_run") or {}
    if (a["name"] != f"dashboard-operational-{day}-run{run['id']}"
            or a["expired"] is not False or datetime.fromisoformat(a["expires_at"]) <= datetime.now(ICT)
            or not 0 < a["size_in_bytes"] <= LIMIT or type(a["id"]) is not int or a["id"] <= 0
            or not re.fullmatch(r"sha256:[a-f0-9]{64}", a.get("digest") or "")
            or ref.get("id") != run["id"] or ref.get("head_branch") != "master"
            or ref.get("head_sha") != run["head_sha"] or ref.get("repository_id") != PROJECT
            or ref.get("head_repository_id") != PROJECT
            or datetime.fromisoformat(a["created_at"]) < datetime.fromisoformat(run["run_started_at"])):
        return None
    return dict(run_id=str(run["id"]), artifact_id=str(a["id"]), commit=run["head_sha"],
                artifact_sha256=a["digest"][7:], attempt=run["run_attempt"])


def discover(days):
    found = {}
    path = f"workflows/{WORKFLOW}/runs?branch=master&created=2026-12-20..2026-12-24"
    for run in pages(path, "workflow_runs"):
        if not eligible(run):
            continue
        day = local_day(run["created_at"])
        if day not in NEW or day not in days:
            continue
        prefix = f"runs/{run['id']}"
        if not any(executed(j, run) for j in pages(prefix + "/jobs?filter=latest", "jobs")):
            print(day, "SKIPPED or incomplete capture")
            continue
        matched = False
        for item in pages(prefix + "/artifacts", "artifacts"):
            info = identify(item, run, day)
            if info:
                require(day not in found or found[day] == info, f"{day}: multiple artifacts, review provenance")
                found[day] = info
                matched = True
        if not matched:
            print(day, "Missing, expired or invalid dashboard artifact")
    return dict(sorted(found.items()))


def crypto(home):
    key = home / ".local/keys/operational-20261220/dashboard-private.pem"
    cert = ROOT / "config/ci/dashboard-recipient.crt"
    require(key.is_file() and not key.is_symlink() and cert.is_file(), "Dashboard key or certificate missing")
    git = Path(shutil.which("git") or ".").resolve()
    bundled = git.parents[1] / "mingw64/bin/openssl.exe"
    exe = bundled if bundled.is_file() else shutil.which("openssl")
    require(exe and command([exe, "version"], "OpenSSL unavailable").startswith(b"OpenSSL 3."),
            "OpenSSL 3 required")
    return exe, cert, key


def unpack(blob, day, expected):
    require(len(blob) <= LIMIT and digest(blob) == expected, "Artifact checksum or size mismatch")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        files = archive.infolist()
        require(len(files) == 1 and files[0].filename == day + ".json.cms"
                and 0 < files[0].file_size <= LIMIT and not files[0].flag_bits & 1
                and (files[0].external_attr >> 16) & 0o170000 in (0, 0o100000),
                "Unexpected dashboard ZIP member")
        return archive.read(files[0])


def download(home, day, info):
    require(day in NEW, "Date outside download window")
    exe, cert, key = crypto(home)
    blob = api(f"artifacts/{info['artifact_id']}/zip", binary=True)
    cms = unpack(blob, day, info["artifact_sha256"])
    return command([exe, "cms", "-decrypt", "-binary", "-inform", "DER", "-recip", cert,
                    "-inkey", key, "-passin", "pass:"], "CMS authentication failed. Check dashboard key", cms)
