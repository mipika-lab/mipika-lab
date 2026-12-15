#!/usr/bin/env bash
# Materialize only paths required for an isolated publication commit.
set -euo pipefail
target="$1"
ref="$2"
shift 2
[[ $# -gt 0 ]] || { echo "No publication paths specified" >&2; exit 1; }
# Non-cone mode avoids checking out unrelated files adjacent to a selected path.
git worktree add --detach --no-checkout "$target" "$ref"
if ! (
  cd "$target"
  git sparse-checkout init --no-cone
  printf '/%s\n' "$@" | git sparse-checkout set --no-cone --stdin
  git reset --hard HEAD
); then
  git worktree remove --force "$target"
  exit 1
fi
