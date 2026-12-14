# Lightweight Pages release

1. Merge release workflow after pull request checks pass.
2. In Settings > Pages, choose GitHub Actions as Source. Existing branch source can be restored for rollback; no main source data is removed.
3. Run Lightweight Pages release on main manually. Verify the deployment job, live marker, gzip loader and real pages.
4. Scheduled runs check for a changed main revision every 10 minutes (GitHub scheduler may delay runs). They do not publish while Pages is configured for branch builds. Each package is fully checked before deployment. A failed build leaves the previous deployed site unchanged.
5. Only retire obsolete experiments after verifying the live release and current data refresh. Preserve runtime loader, generator, validators and release workflow.

The source configuration is a repository setting, not a workflow file. The first deployment must be verified; switching the source alone is not evidence of successful publication.
