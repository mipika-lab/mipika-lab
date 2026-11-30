# V2 release and rollback runbook (not deployed)

## Preconditions
- Choose a persistent Linux host and confirm cost, access terms and rate limits.
- Record exact approved site and worker commits, existing Pages source and public URL.
- Confirm no duplicate supervisor, disk space, host clock, TLS and firewall.
- Configure only the isolated staged data directory, never the repository root.
- Test the actual public HTTPS endpoint and approved frontend origin on Safari.

## Deployment sequence
1. Back up current site revision and configuration, staged JSON and worker settings.
2. Install pinned dependencies in a dedicated unprivileged user account.
3. Run bounded supervisor against isolated staging; inspect logs and cache age.
4. Configure HTTPS read-only JSON delivery; reject other paths and methods.
5. Validate CORS, no-store, nosniff, missing files, timestamp age and race identity.
6. Run full browser and device checks; verify no stale odds enter calculations.
7. Only with explicit release approval update the public frontend.
8. Check public URL, data identity, failure state, and ongoing worker health.

## Rollback
1. Stop workers before changing shared state. Disable unhealthy endpoint.
2. Restore recorded previous site revision through the existing Pages publishing method.
3. Restore prior approved endpoint configuration if applicable.
4. Do not relabel old data as fresh; keep unavailable state visible.
5. Check public URL, previous UI, error handling, and verify no unexpected worker remains.
6. Preserve logs and evidence before attempting another deployment.

## Remaining gates
The bounded supervisor is a development harness, not an always-on production daemon.
Hosting, source request budgets, live frontend configuration, real iPhone and video playback remain unresolved.
No paid service or public deployment is authorized by this document.
