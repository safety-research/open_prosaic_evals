#!/usr/bin/env bash
# Main bundle size (gzip), current tree vs another ref.
#
#   bun run size          # vs main
#   bun run size <ref>
#
# Builds both into a temp dir, so it doesn't touch dist/.
set -euo pipefail

BASE_REF="${1:-main}"
ROOT="$(git rev-parse --show-toplevel)"
HEAD_NAME="$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)"
VITE="$ROOT/node_modules/.bin/vite"
TMP="$(mktemp -d)"

cleanup() {
  git -C "$ROOT" worktree remove --force "$TMP/base" >/dev/null 2>&1 || true
  rm -rf "$TMP"
}
trap cleanup EXIT

build() { # <src dir> <out dir>
  (cd "$1" && "$VITE" build --outDir "$2" --emptyOutDir --logLevel error >/dev/null)
}

main_kb() { # gzip size of the main chunk in kB
  local f
  f="$(ls "$1"/assets/index-*.js | head -n1)"
  gzip -9 -c "$f" | wc -c | awk '{ printf "%.1f", $1 / 1000 }'
}

echo "building $HEAD_NAME ..."
build "$ROOT" "$TMP/head-dist"

echo "building $BASE_REF ..."
git -C "$ROOT" worktree add --quiet --detach "$TMP/base" "$BASE_REF"
ln -s "$ROOT/node_modules" "$TMP/base/node_modules"
build "$TMP/base" "$TMP/base-dist"

base_kb="$(main_kb "$TMP/base-dist")"
head_kb="$(main_kb "$TMP/head-dist")"

echo
echo "main bundle (gzip)"
printf '  %-28s %8s kB\n' "$BASE_REF" "$base_kb"
printf '  %-28s %8s kB\n' "$HEAD_NAME" "$head_kb"
awk -v b="$base_kb" -v h="$head_kb" 'BEGIN { printf "  %-28s %7.1f%%\n", "reduction", (b - h) / b * 100 }'
