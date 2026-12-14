#!/usr/bin/env bash
# Publish an already validated local commit. Never overwrite concurrent data.
set -euo pipefail
base="$(git rev-parse HEAD^)"
rebase_options=()
if [[ "${1:-}" == "--autostash" ]]; then rebase_options+=(--autostash); shift; fi
# Optional extra guard paths include validated inputs not necessarily changed by the commit.
extra_guards=("$@")
guard_base="$base"
if [[ "${PUBLICATION_SINGLE_ATTEMPT:-0}" == 1 ]]; then
  timeout --kill-after=10 60 git push origin HEAD:main
  exit $?
fi
for attempt in 1 2 3 4 5; do
  if timeout --kill-after=10 60 git push origin HEAD:main; then exit 0; fi
  [[ "$attempt" != 5 ]] || break
  sleep "$((attempt * 2))"
  timeout --kill-after=10 60 git fetch origin main
  if (( ${#extra_guards[@]} )) && ! git diff --quiet "$guard_base" origin/main -- "${extra_guards[@]}"; then
    echo "::error::Validated input changed; refusing stale publication"
    exit 1
  fi
  # Reject any concurrent modification to the exact files this commit changes.
  while IFS= read -r -d '' path; do
    if ! git diff --quiet "$base" origin/main -- "$path"; then
      echo "::error::Concurrent modification of $path; refusing stale publication"
      exit 1
    fi
  done < <(git diff --no-renames --name-only -z "$base" HEAD)
  timeout --kill-after=10 90 git rebase "${rebase_options[@]}" origin/main || { git rebase --abort || true; exit 1; }
  base="$(git rev-parse HEAD^)"
done
echo "::error::Publication retries exhausted"
exit 1
