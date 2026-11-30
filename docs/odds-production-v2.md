# V2 production delivery preparation

Status: design only; no hosting purchased, no deployment authorized.

## Topology
- Keep the existing GitHub Pages site unchanged until release approval.
- A separate persistent Linux collector and HTTPS endpoint serve only staged JSON.
- Independent deadline refresh; priority primary collection every 30 seconds; bounded background and supplemental workers.
- A single publication owner merges generation-matched sidecars and stages snapshots atomically.
- Never expose the source checkout, credentials, logs, or supplemental sidecars.
- Do not run multiple primary writers for the same race. Per-race locking and transition reconciliation are required before enabling simultaneous primary lanes.
- Use a separate HTTPS origin restricted by CORS to the approved frontend origin, or same-origin reverse proxy.
- Set Cache-Control: no-store and validate the exact allowed JSON routes.
- The existing development HTTP server binds loopback only; it must not be exposed directly.

## Operational gates
1. Confirm hosting budget, region, source access terms and request limits.
2. Confirm real deadline refresh and priority delivery timing; no claim of thirty-second availability for unobserved or missing data.
3. Verify background and supplement request budgets and collision protection before enabling them.
4. Verify frontend endpoint configuration, CORS, stale timestamps, failure and recovery on real iPhone Safari.
5. Back up current production commit and record the deployment commit. Rehearse rollback without changing the public site.
6. Enable production only after approval. Monitor cache age, cycle latency, unsuccessful collections, missing keys, and HTTP status.
7. Roll back frontend endpoint and site version if service is unhealthy. Stop workers before changing shared state. Never mark stale data fresh.

## Open blockers
- Hosting provider and costs not selected.
- Concurrent production primary writers, global rate limits and worker supervisor not implemented.
- Actual video playback permissions and device checks unresolved.
- No guarantee of source availability or odds freshness.
