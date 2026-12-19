"""Operational workflow gate. No provider, state or configuration imports."""
from datetime import datetime, time
import os
from zoneinfo import ZoneInfo

DAYS = frozenset(f"2026-12-{day}" for day in range(20, 25))
ICT = ZoneInfo("Asia/Ho_Chi_Minh")


def in_window(now, requested):
    if now.tzinfo is None:
        return False
    local = now.astimezone(ICT)
    today = local.date().isoformat()
    if today not in DAYS or not time(15, 30) <= local.time() < time(16):
        return False
    return requested in (None, "", today)


def allowed(now, event, inputs):
    if not in_window(now, inputs.get("DATE")):
        return False
    if event == "schedule":
        return True
    return (event == "workflow_dispatch" and inputs.get("MODE") == "afternoon_37slots"
            and inputs.get("INIT") == "false" and not inputs.get("IMPORT_SOURCE")
            and inputs.get("AUTOMATED") == "true" and inputs.get("DRY") == "false")


if __name__ == "__main__":
    ok = allowed(datetime.now(ICT), os.environ["GITHUB_EVENT_NAME"], os.environ)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as output:
        print("allowed=" + str(ok).lower(), file=output)
    print("Operational launch window accepted" if ok else "No operational capture permitted")
