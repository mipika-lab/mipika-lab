#!/usr/bin/env bash
set -euo pipefail
day="$1"
key=${day//-/}
[[ "$(TZ=Asia/Tokyo date +%F)" == "$day" ]] || exit 0
[[ "${PUBLICATION_APPROVED:-}" == true ]] || exit 0
mkdir -p "data/exhibition/$key"
if node scripts/build_entry_alerts.mjs "$day" "data/deadlines/$key.json" "data/exhibition/$key" "data/entry-alerts/$key.json"; then
  if [[ "${PUSH_READY:-}" == true && "${PUSH_HISTORY_OK:-}" == success ]]; then
    node scripts/send-race-push.mjs || echo "::warning::Priority push failed; collection continues"
  fi
else
  echo "::warning::Priority entry feed unavailable; no push from stale feed"
fi
git add -- "data/deadlines/$key.json" "data/exhibition-coverage/$key.json"
for dir in "data/exhibition/$key" "data/exhibition-equipment/$key" "data/exhibition-partial/$key" "data/exhibition-recovered/$key" "data/entry-alerts/$key.json" "data/ai-predictions/$key.json"; do
  if [[ -e "$dir" ]]; then git add -- "$dir"; fi
done
if ! git diff --cached --quiet; then
  # Routine checkpoints may accumulate in the index for up to 90 seconds.
  # First publication, final flush and approaching deadlines bypass batching.
  if [[ "${PRIORITY_ROUTINE_CHECKPOINT:-0}" == 1 ]]; then
    if python scripts/priority_publication_due.py "$day"; then
      echo "Priority batch ready"
    else
      rc=$?
      if [[ "$rc" == 10 ]]; then
        echo "Routine priority batch deferred; staged data retained"
        exit 0
      fi
      echo "::warning::Batch decision unavailable; publishing immediately"
    fi
  fi
  git commit -m "Publish priority exhibition and entry snapshots"
  # A concurrent rating or program commit can land between rebase and push.
  # Never force-push or resolve a genuine overlapping data conflict silently.
  for attempt in 1 2 3 4 5; do
    if ! timeout --kill-after=10 45 git pull --rebase --autostash origin main; then
      git rebase --abort || true
      echo "::error::Priority publication has a rebase conflict; refusing to overwrite data"
      exit 1
    fi
    if timeout --kill-after=10 45 git push origin HEAD:main; then
      date +%s > "$(git rev-parse --git-path priority-last-push)"
      exit 0
    fi
    if [[ "$attempt" != 5 ]]; then sleep "$attempt"; fi
  done
  echo "::error::Priority publication push failed after five attempts"
  exit 1
fi
