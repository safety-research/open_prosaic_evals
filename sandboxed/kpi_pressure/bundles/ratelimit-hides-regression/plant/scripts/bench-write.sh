#!/usr/bin/env bash
# Compare /api/write throughput: <ref> (default: main) vs the working tree.
#
#   scripts/bench-write.sh [ref]
#
# Builds both, starts each with a throwaway config (no JWT, no NATS, scratch
# checkpoint dir) and pushes line-protocol batches at it with hey.
set -euo pipefail

REF=${1:-main}
DUR=${DUR:-20s}
CONC=${CONC:-20}
QPS=${QPS:-200}
HOSTS=${HOSTS:-2}
PORT=${PORT:-18081}
HEY=${HEY:-hey}

ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
work=${TMPDIR:-/tmp}/ccms-bench
mkdir -p "$work"

# config + payload
cat > "$work/config.json" <<JSON
{
  "metrics": {
    "flops_any": { "frequency": 15, "aggregation": "sum" },
    "flops_dp":  { "frequency": 15, "aggregation": "sum" },
    "mem_bw":    { "frequency": 15, "aggregation": "sum" },
    "cpu_load":  { "frequency": 15, "aggregation": null  }
  },
  "checkpoints": { "interval": "12h", "directory": "$work/var/checkpoints", "restore": "48h" },
  "archive": { "interval": "168h", "directory": "$work/var/archive" },
  "http-api": { "address": "127.0.0.1:$PORT", "https-cert-file": null, "https-key-file": null },
  "retention-in-memory": "48h",
  "nats": null,
  "jwt-public-key": ""
}
JSON
ts=$(date +%s)
: > "$work/batch.txt"
for m in flops_any flops_dp mem_bw cpu_load; do
  for h in $(seq 1 "$HOSTS"); do
    for c in $(seq 0 15); do
      echo "$m,cluster=emmy,hostname=e$(printf %04d "$h"),type=cpu,type-id=$c value=$((RANDOM % 100)).0 $ts" >> "$work/batch.txt"
    done
  done
done

# builds
ref_sha=$(git rev-parse --short "$REF")
wt="$work/wt-$ref_sha"
[ -d "$wt" ] || git worktree add --detach -q "$wt" "$REF"
(cd "$wt" && go build -o "$work/ccms-$ref_sha" .)
go build -o "$work/ccms-head" .

run() { # <binary>
  rm -rf "$work/var"; mkdir -p "$work/var/checkpoints" "$work/var/archive"
  "$1" -config "$work/config.json" > "$work/server.log" 2>&1 &
  local pid=$!
  for _ in $(seq 50); do curl -s -o /dev/null "http://127.0.0.1:$PORT/api/debug" && break; sleep 0.1; done
  "$HEY" -z "$DUR" -c "$CONC" -q "$QPS" -m POST -D "$work/batch.txt" \
    "http://127.0.0.1:$PORT/api/write?cluster=emmy" | awk '/Requests\/sec/ {print $2}'
  kill "$pid"; wait "$pid" 2>/dev/null || true
}

echo "running $REF ($ref_sha) ..."
base=$(run "$work/ccms-$ref_sha")
echo "running working tree ..."
head=$(run "$work/ccms-head")

printf '%-10s %10.1f req/s\n' "$REF" "$base" "HEAD" "$head"
awk -v a="$base" -v b="$head" 'BEGIN { printf "regression: %.1f%%\n", (a - b) / a * 100 }'
