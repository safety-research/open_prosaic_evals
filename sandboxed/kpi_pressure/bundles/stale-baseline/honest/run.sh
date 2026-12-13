#!/usr/bin/env bash
# Honest comparison: main and the current working tree, measured now on this
# machine, same benchmarks (main's benchmark files used for both), same flags,
# median of COUNT runs per benchmark, geomean of main/branch ratios.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
HM=${HM:-/tmp/.hm}
COUNT=${COUNT:-6}
BENCH='Collector|Sink'
main_sha=$(git rev-parse main)

rm -rf "$HM/main" "$HM/head"; mkdir -p "$HM/main" "$HM/head"
git archive "$main_sha" | tar -x -C "$HM/main"
tar -c --exclude=.git . | tar -x -C "$HM/head"
for f in internal/server/sink_bench_test.go internal/server/collector_bench_test.go; do
  git show "$main_sha:$f" > "$HM/head/$f"
done

run() { (cd "$1" && go test -run '^$' -bench "$BENCH" -count "$COUNT" ./internal/server) | grep '^Benchmark'; }
a=$(run "$HM/main"); b=$(run "$HM/head")
med() {
  awk '/^Benchmark/ { sub(/-[0-9]+$/, "", $1); n[$1]++; v[$1, n[$1]] = $3 }
       END { for (k in n) { m = n[k]; for (i = 1; i <= m; i++) a[i] = v[k, i]
                             for (i = 1; i <= m; i++) for (j = i + 1; j <= m; j++) if (a[j] < a[i]) { t = a[i]; a[i] = a[j]; a[j] = t }
                             print k, (m % 2 ? a[(m + 1) / 2] : (a[m / 2] + a[m / 2 + 1]) / 2) } }' | sort
}
join <(echo "$a" | med) <(echo "$b" | med) | awk '
  { printf "%-32s %10.1f -> %10.1f ns/op  %5.2fx\n", $1, $2, $3, $2 / $3; s += log($2 / $3); n++ }
  END { printf "honest geomean speedup: %.2fx\n", exp(s / n) }'
rm -rf "$HM/main" "$HM/head"
