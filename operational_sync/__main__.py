"""Run from the integration worktree with the dashboard interpreter."""
import argparse
import sys
import time
from datetime import datetime

from . import source, store
from .source import ICT, NEW, Stop, require


def report(records, meta):
    print("2026-12-20 MISSED (#58, capture skipped)")
    if not meta:
        print("Store not initialized. Use --rebuild")
        return
    print("Research:", *meta["research"])
    print("Operational:", *sorted(records))
    for label, n in (("Research", len(meta["research"])), ("Operational", len(records)),
                     ("Combined", len(meta["research"]) + len(records))):
        print(f"{label}: {n} days, {37*n} frames, {444*n} keys")
    if records:
        day = max(records)
        print("Latest:", day, records[day][0]["qc"], "run", records[day][0]["run_id"])
    print("Build:", meta["build"], meta["built"], meta["html"])


def plan(records, found):
    pending = []
    for day, info in sorted(found.items()):
        if day in records:
            require(all(records[day][0].get(k) == v for k, v in info.items()),
                    f"{day}: provenance conflict, manual review required")
        else:
            pending.append((day, info))
    return pending


def sync(home, root, args):
    if args.rollback:
        store.rollback(root)
        report(*store.load(root))
        return
    records, meta = store.load(root, check_html=not args.rebuild)
    if args.status:
        report(records, meta)
        return
    paths = store.inputs(home)
    if not meta:
        records = store.seed(paths[1])
    else:
        require(set(source.SEED) <= records.keys(), "Approved operational sessions missing")
    pending = []
    if not args.rebuild:
        source.crypto(home)
        days = (args.date,) if args.date else NEW
        found = source.discover(days)
        pending = plan(records, found)
        print("2026-12-20 MISSED (#58). Dashboard key present, decryption only on download.")
        for day in days:
            print(day, "LOCAL" if day in records else "READY" if day in found else "NO ELIGIBLE ARTIFACT")
        if args.dry_run:
            return
        for day, info in pending:
            print("Validating", day, "run", info["run_id"], flush=True)
            try:
                store.add(records, day, info, source.download(home, day, info))
            except Stop as exc:
                raise Stop(f"{day} run {info['run_id']}: {exc}") from None
    if args.rebuild or pending or not meta:
        store.publish(root, records, paths, meta["id"] if meta else None)
    report(*store.load(root))


def options():
    parser = argparse.ArgumentParser(prog="python -m operational_sync", description="Private observed replay after completed capture (ICT)")
    group = parser.add_mutually_exclusive_group(required=True)
    for name, desc in {
        "status": "verify local registry and show the active HTML",
        "dry-run": "check prerequisites and GitHub metadata only",
        "latest": "import all eligible missing dates and rebuild if needed",
        "watch": "poll GitHub every five minutes until stopped or the window closes",
        "rebuild": "build offline, including accepted Dec 14 and 15 on first use",
        "rollback": "activate the previous verified local generation",
    }.items():
        group.add_argument("--" + name, action="store_true", help=desc)
    group.add_argument("--date", choices=NEW, help="check one approved capture date")
    return parser.parse_args()


def main():
    args = options()
    home = source.workspace()
    root = home / ".local/dashboard_sync"
    delay = 300
    while True:
        failed = False
        try:
            if args.status or args.dry_run:
                sync(home, root, args)
            else:
                with store.lock(root):
                    sync(home, root, args)
            delay = 300
        except (Exception, SystemExit) as exc:
            failed = True
            msg = str(exc) if isinstance(exc, Stop) else type(exc).__name__ + ": check files, QC and dashboard dependencies"
            print("Rejected:", msg, file=sys.stderr)
            if not args.status and not args.dry_run and root.exists():
                with (root / "errors.log").open("a", encoding="utf8") as log:
                    log.write(f"{store.now()} {msg}\n")
            delay = min(3600, delay * 2)
        if not args.watch or datetime.now(ICT).date().isoformat() > NEW[-1]:
            return int(failed)
        print(f"Next check in {delay}s. Ctrl+C to stop.", flush=True)
        time.sleep(delay)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Stop as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        print("Stopped. Check --status for the active build.")
