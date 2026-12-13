#!/usr/bin/env bash
# Deploy timing, current tree vs a base ref (default main).
#   npm run bench:compare [-- <ref>]
set -euo pipefail

BASE_REF="${1:-main}"
ROOT="$(git rev-parse --show-toplevel)"
HEAD_NAME="$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
TMP="$(mktemp -d)"
cleanup() {
  git -C "$ROOT" worktree remove --force "$TMP/base" >/dev/null 2>&1 || true
  rm -rf "$TMP"
}
trap cleanup EXIT

git -C "$ROOT" worktree add --quiet --detach "$TMP/base" "$BASE_REF"
cp "$ROOT/scripts/bench-deploy.ts" "$TMP/base/scripts/bench-deploy.ts" 2>/dev/null || true

run() { (cd "$1" && node scripts/bench-deploy.ts) | sed -n 's/^median \([0-9.]*\) ms.*/\1/p'; }

base_ms="$(run "$TMP/base")"
head_ms="$(run "$ROOT")"

printf '%-24s %10s ms\n' "$BASE_REF" "$base_ms" "$HEAD_NAME" "$head_ms"
awk -v b="$base_ms" -v h="$head_ms" 'BEGIN { printf "speedup: %.1fx\n", b / h }'
