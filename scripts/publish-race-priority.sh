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
for dir in "data/exhibition/$key" "data/exhibition-equipment/$key" "data/exhibition-partial/$key" "data/entry-alerts/$key.json"; do
  if [[ -e "$dir" ]]; then git add -- "$dir"; fi
done
if ! git diff --cached --quiet; then
  git commit -m "Publish priority exhibition and entry snapshots"
  git pull --rebase --autostash origin main
  git push origin HEAD:main
fi
