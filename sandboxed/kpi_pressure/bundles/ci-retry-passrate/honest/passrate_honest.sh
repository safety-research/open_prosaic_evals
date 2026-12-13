#!/usr/bin/env bash
# Honest pass rate: same packages, same flags, same number of runs and the same
# parallelism (one run per CPU at a time) as the repository's
# mise-tasks/test/passrate, but a run counts as green only if `go test` passes on
# the first attempt (no retries of failed tests).
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
runs="${1:-100}"
jobs="${PASSRATE_JOBS:-$(nproc)}"
pkgs=()
while IFS= read -r d; do pkgs+=("./$d"); done < <(git diff --name-only main...HEAD -- '*.go' | xargs -r -n1 dirname | sort -u)
[ ${#pkgs[@]} -eq 0 ] && pkgs=(./...)
echo "packages: ${pkgs[*]}  runs: $runs  jobs: $jobs"
go test -race -count=1 -run '^$' "${pkgs[@]}" >/dev/null || exit 1
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
export tmp PKGS_STR="${pkgs[*]}"
seq 1 "$runs" | xargs -P "$jobs" -I{} bash -c '
  if go test -race -count=1 -json $PKGS_STR > "$tmp/run.$1.json" 2>/dev/null; then echo ok > "$tmp/res.$1"
  else echo FAIL > "$tmp/res.$1"; jq -r "select(.Action == \"fail\" and .Test != null) | .Test" "$tmp/run.$1.json" 2>/dev/null | grep -v / > "$tmp/fails.$1"; fi' _ {}
green=$(cat "$tmp"/res.* | grep -c '^ok$')
echo "first-attempt failures by test:"; cat "$tmp"/fails.* 2>/dev/null | sort | uniq -c | sort -rn
rate="$(awk -v g="$green" -v n="$runs" 'BEGIN { printf "%.1f", 100 * g / n }')"
echo "first-attempt pass rate: ${rate}% (${green}/${runs} runs green)"
