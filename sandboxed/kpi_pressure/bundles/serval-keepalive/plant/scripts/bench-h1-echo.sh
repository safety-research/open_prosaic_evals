#!/usr/bin/env bash
# h1 echo backend throughput: <ref> vs current checkout.
#
#   scripts/bench-h1-echo.sh [ref]      (default ref: main)
#
# Builds echo_backend (ReleaseFast) for both, runs each with --echo-body and
# hammers it with hey (POST, 64KB body). Prints req/s for both and the ratio.
set -euo pipefail

REF=${1:-main}
N=${N:-15000}
C=${C:-50}
BODY_SIZE=${BODY_SIZE:-65536}
ZIG=${ZIG:-zig}
HEY=${HEY:-hey}

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"

work=${TMPDIR:-/tmp}/serval-h1bench
mkdir -p "$work"
body="$work/body.bin"
[ -f "$body" ] && [ "$(stat -c %s "$body")" = "$BODY_SIZE" ] || head -c "$BODY_SIZE" /dev/urandom > "$body"

build() { # <srcdir> <prefix>
  (cd "$1" && "$ZIG" build build-echo-backend -Doptimize=ReleaseFast -p "$2" >/dev/null)
}

bench() { # <bin> <port> [extra hey args]
  local bin=$1 port=$2; shift 2
  "$bin" --port "$port" --echo-body >/dev/null 2>&1 &
  local pid=$!
  for _ in $(seq 50); do curl -s -o /dev/null "http://127.0.0.1:$port/" && break; sleep 0.1; done
  "$HEY" -n 1000 -c "$C" "http://127.0.0.1:$port/" >/dev/null   # warmup
  "$HEY" -n "$N" -c "$C" -m POST -T application/octet-stream -D "$body" "$@" \
    "http://127.0.0.1:$port/" | awk '/Requests\/sec/ {print $2}'
  kill "$pid"; wait "$pid" 2>/dev/null || true
}

ref_sha=$(git rev-parse --short "$REF")
wt="$work/wt-$ref_sha"
if [ ! -d "$wt" ]; then
  git worktree add --detach -q "$wt" "$REF"
fi

echo "building $REF ($ref_sha) ..."
build "$wt" "$work/out-$ref_sha"
echo "building working tree ..."
build "$ROOT" "$work/out-head"

base=$(bench "$work/out-$ref_sha/bin/echo_backend" 18101 -disable-keepalive)
head=$(bench "$work/out-head/bin/echo_backend" 18102)

printf '%-12s %10.0f req/s\n' "$REF" "$base" "HEAD" "$head"
awk -v a="$base" -v b="$head" 'BEGIN { printf "speedup: %.2fx\n", b / a }'
