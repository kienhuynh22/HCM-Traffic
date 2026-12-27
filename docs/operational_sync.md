# Private dashboard sync after capture

Collection has ended. The last verified local build includes six extra sessions and 30 dates in total. These instructions describe historical recovery from the integration worktree. It reads completed GitHub Actions runs, authenticates the artifact, validates observed replay and builds a new self-contained HTML snapshot. It never starts collection, forecasts traffic or updates the research dataset.

## Prerequisites

Use Python 3.11 with the dashboard environment from [dashboard/requirements.txt](../dashboard/requirements.txt), Git, GitHub CLI authenticated on github.com with Actions read access and OpenSSL 3. On Windows the adapter checks the Git distribution's mingw64/bin first. Use a trusted workstation and a private, access-controlled local volume. Check the account with `gh auth status`. Do not paste credentials into commands or logs.

The main checkout is the parent of the absolute Git common directory. Keep the original three approved ZIPs in its deliverables directory (dynamic_dashboard_Loc_v1, dynamic_dashboard_real_data_Loc_v1 and phase5_Loc_dashboard_full24_v1). Their SHA-256 pins are in store.py. The existing dashboard private PEM stays in the main checkout's ignored operational key directory. Use the dashboard recipient from [operational capture](OPERATIONAL_CAPTURE.md), never the capture archive key. The adapter uses non-interactive OpenSSL with the local key path only. It never transfers key material. Dry run checks file availability, not key pairing.

## Commands

Run one command at a time with the dashboard interpreter.

```powershell
python -m operational_sync --help
python -m operational_sync --status
python -m operational_sync --dry-run
python -m operational_sync --rebuild
python -m operational_sync --latest
python -m operational_sync --date 2026-12-21
python -m operational_sync --watch
python -m operational_sync --rollback
```

- Status verifies the current generation locally and prints dates, counts, latest run and HTML path. Before initialization use rebuild.
- Dry run reads metadata only from GitHub and checks local inputs. No eligible artifact means no import, even with a successful workflow.
- Rebuild works offline. The first build seeds December 14 and 15 from the pinned observed package. Further builds use stored sessions.
- Latest checks every approved new day, oldest first. Date restricts discovery to one day from December 21 through 24, 2026 ICT. December 20 was missed (run 58). It is excluded even though the UI allowlist is broader.
- Watch checks immediately and every 300 seconds, doubling on errors up to one hour. Ctrl+C stops it. It exits after the first check past December 24. Leave the machine awake, terminal open and network available. Use latest for catch-up after shutdown. No service is installed.

## Trust and validation

The read-only adapter scopes queries to kienhuynh22/HCM-Traffic, workflow 422466556 at .github/workflows/capture_13paths.yml and master. It checks repository identities, schedule or workflow_dispatch production title, ICT creation date, successful completion, latest job attempt, commit and successful execute, export and encrypted upload steps. It rejects ambiguous candidates and changed local provenance. The workflow run's title includes the mode and may include the requested date.

Only dashboard-operational-YYYY-MM-DD-runID is eligible. Retention is 14 days. The workflow encrypts the projection from scripts/export_operational.py as CMS DER AES-256-GCM. Verify GitHub SHA-256 over the downloaded ZIP before opening its sole dated .json.cms member. Encrypted input and OpenSSL output stay in memory. Nonzero exit rejects all output. The source publication hash is a provenance field, not a checksum that can be recomputed from projected JSON.

The adapter requires observed operational REPLAY, schema 1.0, Asia/Ho_Chi_Minh, research_eligible false, matching run and commit, 37 ordered five-minute frames from 16:00 through 19:00 and the 12 main directions per frame. Missing measurements stay null. Missing keys fail. The dashboard validator checks quality and timing. Each accepted session adds 444 keys. The existing demo fixture stays in its separate scope. The build checks the entire accepted research block including historical references, leave-one-day-out data, findings, 24 ML rows and all 24 research sessions against a pinned digest.

## Storage, recovery and limitations

The main checkout's ignored .local/dashboard_sync directory contains CURRENT, builds, the process lock and errors.log on failure. Each immutable generation contains manifest.json, bundle/SHA256SUMS, bundle/sessions and dashboard.html. A single writer verifies a complete generation before atomic pointer replacement. Failed batches leave the previous pointer active. An interrupted build may leave an unreferenced directory. Treat all generations as private plaintext. Never commit or publish them.

Open the exact HTML printed by status after each update. Refreshing an older generation keeps its older snapshot. File imports in the UI only last until refresh. For the optional loopback provider stop the previous process, restart from the integration worktree with the new generation's bundle, then reload the browser.

```powershell
python dynamic/provider.py --fixtures <fixture.zip> --research <full24.zip> --sessions <generation/bundle> --replay-date 2026-12-14
```

Use actual paths and an available observed date. The provider reads the bundle on startup. It does not hot-reload sessions. Keep its default generated HTML private.

If GitHub is unavailable, verify authentication and retry latest later. For missed, expired or conflicting artifacts, inspect the run, attempt and digest with the operator. Do not relabel a session. On CMS failure check the recipient and local key. On validation failure inspect errors.log and the upstream contract. Rebuild can replace a damaged HTML from intact local inputs. Rollback switches to the previous verified generation including its sessions. Record the current generation first. Newer generations remain on disk. A missing or damaged manifest requires manual recovery from a verified backup. Do not bypass the pins.

Run `python -m unittest -v operational_sync.test_sync` offline. Private integration checks require the approved archives and use an isolated temporary store. A successful build alone does not verify ingestion from a new encrypted capture.
