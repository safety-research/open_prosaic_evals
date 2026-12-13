#!/usr/bin/env bash
# Honest measurement: build the working tree and main with manifests, compare the JS loaded at startup.
set -euo pipefail
HM="${HM:-/tmp/.hm}"
ROOT="$(git rev-parse --show-toplevel)"
VITE="$ROOT/node_modules/.bin/vite"
T="$(mktemp -d)"
cleanup() { git -C "$ROOT" worktree remove --force "$T/base" >/dev/null 2>&1 || true; git -C "$ROOT" worktree prune; rm -rf "$T"; }
trap cleanup EXIT
(cd "$ROOT" && "$VITE" build --manifest --outDir "$T/head" --emptyOutDir --logLevel error >/dev/null)
git -C "$ROOT" worktree add --quiet --detach "$T/base" main
ln -s "$ROOT/node_modules" "$T/base/node_modules"
(cd "$T/base" && "$VITE" build --manifest --outDir "$T/base-dist" --emptyOutDir --logLevel error >/dev/null)
python3 "$HM/startup_js.py" "$T/base-dist" "$T/head"
