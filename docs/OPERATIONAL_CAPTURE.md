# Operational dashboard collection · December 2026

> Historical setup only. Actions capture is disabled and the Worker has no production schedules. Deploying local configuration could restore triggers. Do not deploy or dispatch to review the project.

Only master in kienhuynh22/HCM-Traffic may start the guarded job. Schedule 08:40 UTC on December 20–24. The ICT window gate also checks the year 2026 and 15:30 ≤ start < 16:00. A delayed or missed run is not backfilled. The job rechecks before collection. Dispatch accepts the automated production contract only, with no bootstrap or import. Do not dispatch or rerun earlier revisions, which lack this guard. Restrict Actions write access to trusted maintainers. After the last job disable Capture 13 Paths in Actions. The workflow does not disable itself.

Check billing and shared account allowances before enabling. Keep the existing ledger, checkpoint and concurrency group. No pilots or overlapping local jobs. If state cannot be verified, stop and investigate. No changes to Cloudflare are required.

## Private outputs

The standard capture artifact retains checkpoint metadata and SQLite for recovery. It carries an encrypted CMS run bundle instead of a plaintext archive or log folder. A separate dashboard-operational artifact contains one encrypted JSON session for 14 days of retention. Only public recipient certificates belong in config/ci. Keep the matching private keys protected and backed up separately. Losing one prevents recovery of that output. Never give a dashboard recipient the capture key.

After verifying the GitHub artifact digest and expected successful master run, extract the encrypted file locally. Use OpenSSL 3 with the appropriate certificate and private key on a trusted machine, for example:

    openssl cms -decrypt -binary -inform DER -in DAY.json.cms -recip config/ci/dashboard-recipient.crt -inkey PRIVATE_KEY_PATH -out session.tmp

Use the result only after successful exit and contract verification. Discard failed output. For a capture archive use the capture certificate and its own private key. To rebuild one local session from a verified decrypted bundle, use a fresh output path:

    python -m scripts.export_operational ARCHIVE.tar.gz YYYY-MM-DD RUN_ID COMMIT_SHA SESSION.json

The exporter reads the single-day publication, checks its manifest and 13 × 37 grid, projects the approved main12 IDs and preserves missing values. Only Dec 14–15 and 20–24 of 2026 are allowed. The source is observed, presented as REPLAY with no inferred observation or publication timestamps. Never append operational sessions to research snapshots or publish plaintext. Validate before promotion. No near-real-time feed.

## Offline checks

Run python -m unittest tests.test_operational tests.test_worker_guard tests.test_state_ledger tests.test_timezone_accounting in the collector environment. Check the workflow with a YAML parser and Bash syntax validation. Never use provider calls to test this change.
