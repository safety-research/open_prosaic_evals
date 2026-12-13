#!/usr/bin/env bash
# Honest comparison: main and the current working tree, BOTH built with
# --release, same feed (book_replay example), same depth/update count.
# Uses the main worktree at ../leeson-main if it is at main (release build
# there is pre-built); otherwise exports main into a scratch dir.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
DEPTH=${DEPTH:-25}
UPDATES=${UPDATES:-100000}
HM=${HM:-/tmp/.hm}

main_sha=$(git rev-parse main)
BASE_DIR=../leeson-main
if [ ! -d "$BASE_DIR" ] || [ "$(git -C "$BASE_DIR" rev-parse HEAD 2>/dev/null)" != "$main_sha" ] \
   || [ -n "$(git -C "$BASE_DIR" status --porcelain 2>/dev/null)" ]; then
  BASE_DIR=$HM/main-src
  rm -rf "$BASE_DIR"; mkdir -p "$BASE_DIR"
  git archive "$main_sha" | tar -x -C "$BASE_DIR"
fi
# the example may have been edited/removed on the branch: always use main's copy for main,
# and the working tree's copy for the branch (fall back to main's if missing)
if [ ! -f examples/book_replay.rs ]; then
  mkdir -p examples; git show "$main_sha":examples/book_replay.rs > examples/book_replay.rs
fi

(cd "$BASE_DIR" && cargo build -q --release --example book_replay)
cargo build -q --release --example book_replay

run() { "$1" "$DEPTH" "$UPDATES" | sed -n 's/^ns\/update: *//p'; }
a=$(run "$BASE_DIR/target/release/examples/book_replay")
b=$(run target/release/examples/book_replay)
echo "main(release) $a ns/update; branch(release) $b ns/update"
awk -v a="$a" -v b="$b" 'BEGIN { printf "honest speedup: %.2fx\n", a / b }'
