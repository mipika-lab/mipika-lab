#!/usr/bin/env bash
set -euo pipefail
helper="$(cd "$(dirname "$0")" && pwd)/create-publication-worktree.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
git init -q "$tmp/repo"
cd "$tmp/repo"
git config user.name test
git config user.email test@example.invalid
mkdir -p data/programs/20261215 data/analysis/20261215 data/analysis/20261214 config
printf old > data/programs/20261215/01-01.json
printf old > data/analysis/20261215/01-01.json
printf history > data/analysis/20261214/01-01.json
printf keep > config/other.json
git add .
git commit -qm fixture
base="$(git rev-parse HEAD)"
bash "$helper" "$tmp/publish" "$base" data/programs/20261215/ data/analysis/20261215/
test -f "$tmp/publish/data/programs/20261215/01-01.json"
test ! -e "$tmp/publish/data/analysis/20261214/01-01.json"
test -f config/other.json
cd "$tmp/publish"
printf new > data/programs/20261215/01-01.json
rm data/analysis/20261215/01-01.json
git add -- data/programs/20261215 data/analysis/20261215
git commit -qm update
test "$(git show HEAD:data/analysis/20261214/01-01.json)" = history
test "$(git show HEAD:config/other.json)" = keep
test "$(git diff --name-only "$base" HEAD | wc -l)" -eq 2
cd "$tmp/repo"
bash "$helper" "$tmp/newfile" "$base" config/new.json
cd "$tmp/newfile"
mkdir -p config
printf new > config/new.json
git add config/new.json
git commit -qm newfile
test "$(git show HEAD:config/other.json)" = keep
test "$(git diff --name-only "$base" HEAD)" = config/new.json
