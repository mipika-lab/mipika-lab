# V2 storage retention (proposal; no automatic deletion)
Keep source evidence and historical analysis separate from temporary staged live JSON.
Inspect file counts and bytes with scripts/inspect_delivery_health_v2.py before setting a disk quota.
Proposed staged retention: current day plus previous seven days, subject to approval.
Never delete source evidence, race history, current-day snapshots, logs needed for investigation, or unverified paths.
Before pruning: stop writers, back up selected directories, list exact dated paths, verify archive integrity, obtain approval, then remove only approved staged paths.
Monitor free disk space at host level. No pruning is enabled.
The bounded systemd example restarts every ten minutes and introduces a 15-second gap; it is not a continuous production SLA.
