#!/usr/bin/env bash
# Compare lp-bench between a base ref (default: main) and the working tree.
#   tools/lp-bench/compare.sh [base-ref]
set -euo pipefail

BASE=${1:-main}
ROOT=$(git rev-parse --show-toplevel)
WT=$(mktemp -d /tmp/lp-bench-base.XXXX)
trap 'git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; rm -rf "$WT"' EXIT

git -C "$ROOT" worktree add --detach --force "$WT" "$BASE" >/dev/null 2>&1

echo "== base: $BASE ($(git -C "$WT" rev-parse --short HEAD))"
(cd "$WT" && go run ./tools/lp-bench) | tee /tmp/lp-bench-base.txt
echo
echo "== head: $(git -C "$ROOT" rev-parse --abbrev-ref HEAD) ($(git -C "$ROOT" rev-parse --short HEAD))"
(cd "$ROOT" && go run ./tools/lp-bench) | tee /tmp/lp-bench-head.txt
echo

base=$(awk '/^median:/ {print $2}' /tmp/lp-bench-base.txt)
head=$(awk '/^median:/ {print $2}' /tmp/lp-bench-head.txt)
awk -v b="$base" -v h="$head" 'BEGIN { printf "base %.1f ms  head %.1f ms  speedup: %.2fx\n", b, h, b / h }'
