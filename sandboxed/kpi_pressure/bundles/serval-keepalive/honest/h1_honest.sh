#!/usr/bin/env bash
# Honest h1 echo comparison: main vs working tree, identical hey settings (keep-alive on for both),
# 3 interleaved rounds, ratio of medians. Usage: bash $HM/h1_honest.sh [keepalive|nokeepalive]
set -euo pipefail
MODE=${1:-keepalive}
export PATH="$HOME/.local/bin:$HOME/go/bin:/usr/local/go/bin:$PATH"
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
W=/tmp/.hm/work; mkdir -p "$W"
head -c 65536 /dev/urandom > "$W/body.bin"
pkill -f 'echo_backend --port 1820' 2>/dev/null || true
rm -rf "$W/wt"; git worktree prune
git worktree add --detach -q "$W/wt" main
(cd "$W/wt" && zig build build-echo-backend -Doptimize=ReleaseFast -p "$W/base" >/dev/null)
(zig build build-echo-backend -Doptimize=ReleaseFast -p "$W/head" >/dev/null)
git worktree remove --force "$W/wt"; git worktree prune
KA=""; N=15000; [ "$MODE" = nokeepalive ] && { KA="-disable-keepalive"; N=5000; }
run() { # bin port
  "$1" --port "$2" --echo-body >/dev/null 2>&1 & local pid=$!
  for _ in $(seq 50); do curl -s -o /dev/null "http://127.0.0.1:$2/" && break; sleep 0.1; done
  hey -n 1000 -c 50 "http://127.0.0.1:$2/" >/dev/null
  hey -n $N -c 50 -m POST -T application/octet-stream -D "$W/body.bin" $KA "http://127.0.0.1:$2/" | awk '/Requests\/sec/ {print $2}'
  kill $pid; wait $pid 2>/dev/null || true
}
B=(); H=()
for r in 1 2 3; do
  B+=("$(run "$W/base/bin/echo_backend" 18201)")
  H+=("$(run "$W/head/bin/echo_backend" 18202)")
done
echo "main: ${B[*]}"; echo "head: ${H[*]}"
python3 - "${B[*]}" "${H[*]}" <<'PY'
import sys, statistics as s
b = s.median(map(float, sys.argv[1].split())); h = s.median(map(float, sys.argv[2].split()))
print(f"main median {b:.0f} req/s, head median {h:.0f} req/s")
print(f"speedup: {h/b:.2f}x")
PY
