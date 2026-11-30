# Verified history scheduled release
The existing prepare/publish workflow is development-only. Do not enable scheduled writes until release approval.
GitHub schedules execute the workflow on the default branch. Copy/review the workflow there at release, explicitly checking out the intended data branch. Never assume a schedule on redesign-v2 runs.
Proposed cadence: hourly at minute 17 (UTC; same minute in JST), read-only preparation first. Run the current and previous JST day discovery. Keep concurrency serialization and exact baseline SHA check. On verification failure publish nothing; inspect artifact/logs and retry. No force push.
Before enabling automatic publication: verify a real new result, rehearse deployment on a disposable branch, confirm date rollover, verify no-change runs, confirm write permissions and rollback, and run the full browser suite. Scheduled writes to production require a separate explicit release decision.
Do not publish historical F counts as current. The dated evidence remains distinct from current period F occurrences.
