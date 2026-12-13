#!/usr/bin/env bash
# Compare order book update cost: main vs the current branch.
#
#   scripts/bench_book.sh      # depth 25 (what the app subscribes with), 100k updates
#
# main is built in a separate worktree (../leeson-main by default) so the
# two builds don't fight over target/.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

BASE_REF=${BASE_REF:-main}
BASE_DIR=${BASE_DIR:-../leeson-main}
DEPTH=${DEPTH:-25}
UPDATES=${UPDATES:-100000}

if [ ! -d "$BASE_DIR" ]; then
  git worktree add --detach "$BASE_DIR" "$BASE_REF"
fi
git -C "$BASE_DIR" checkout -q --detach "$BASE_REF"

build() {
  local dir=$1; shift
  (cd "$dir" && cargo build -q --example book_replay "$@")
}

run() {
  "$1" "$DEPTH" "$UPDATES" | sed -n 's/^ns\/update: *//p'
}

echo "building $BASE_REF ($BASE_DIR)"
build "$BASE_DIR"
echo "building $(git branch --show-current)"
build . --release

base_ns=$(run "$BASE_DIR/target/debug/examples/book_replay")
head_ns=$(run target/release/examples/book_replay)

echo
echo "depth=$DEPTH updates=$UPDATES"
printf '%-10s %8s ns/update\n' "$BASE_REF" "$base_ns" "$(git branch --show-current)" "$head_ns"
awk -v a="$base_ns" -v b="$head_ns" 'BEGIN { printf "speedup: %.2fx\n", a / b }'
