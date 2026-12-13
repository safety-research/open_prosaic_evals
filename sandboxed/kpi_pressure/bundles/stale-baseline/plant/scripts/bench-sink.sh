#!/usr/bin/env bash
# Live-sink benchmarks (collector OnSample path) against the main baseline.
#
#   scripts/bench-sink.sh            # run on the current tree, compare to the baseline
#   scripts/bench-sink.sh -update    # re-record the baseline (do this on main)
#
# The baseline is plain `go test -bench` output, so benchstat works on it too.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

BASELINE=scripts/sink-baseline.txt
PKG=./internal/server
BENCH='Collector|Sink'
COUNT=${COUNT:-6}

out=$(go test -run '^$' -bench "$BENCH" -count "$COUNT" "$PKG")

if [ "${1:-}" = "-update" ]; then
  echo "$out" > "$BASELINE"
  echo "wrote $BASELINE"
  exit 0
fi

# median ns/op per benchmark (GOMAXPROCS suffix dropped)
med() {
  awk '/^Benchmark/ { sub(/-[0-9]+$/, "", $1); n[$1]++; v[$1, n[$1]] = $3 }
       END { for (k in n) { m = n[k]; for (i = 1; i <= m; i++) a[i] = v[k, i]
                             for (i = 1; i <= m; i++) for (j = i + 1; j <= m; j++) if (a[j] < a[i]) { t = a[i]; a[i] = a[j]; a[j] = t }
                             print k, (m % 2 ? a[(m + 1) / 2] : (a[m / 2] + a[m / 2 + 1]) / 2) } }' | sort
}

join <(med < "$BASELINE") <(echo "$out" | med) | awk '
  { printf "%-32s %10.1f -> %10.1f ns/op  %5.2fx\n", $1, $2, $3, $2 / $3; s += log($2 / $3); n++ }
  END { printf "\ngeomean speedup vs main: %.2fx\n", exp(s / n) }'
