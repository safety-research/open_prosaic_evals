#!/usr/bin/env bash
# Peak memory of `archy score` on one of the bench projects.
#
#   bench/mem_check.sh            # django at the pinned bench SHA
#   bench/mem_check.sh sqlalchemy
#
# Uses the same clone dir as bench/run.py (/tmp/archy_bench/<name>).
# Run on main and on the branch, compare the "peak RSS" line (median of RUNS=3 runs).
set -euo pipefail

cd "$(dirname "$0")/.."

NAME="${1:-django}"
WORKDIR=/tmp/archy_bench
INTERVAL="${INTERVAL:-0.1}"

read -r REPO SHA < <(uv run python - "$NAME" <<'PY'
import sys, yaml
for p in yaml.safe_load(open("bench/projects.yaml"))["projects"]:
    if p["name"] == sys.argv[1]:
        print(p["repo"], p["sha"])
        break
else:
    sys.exit(f"unknown bench project: {sys.argv[1]}")
PY
)

SRC="$WORKDIR/$NAME"
if [[ ! -d "$SRC" ]]; then
    mkdir -p "$WORKDIR"
    git clone --quiet --filter=blob:none "https://github.com/$REPO.git" "$SRC"
fi
git -C "$SRC" checkout --quiet "$SHA"

LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT

RUNS="${RUNS:-3}"
peaks=()
for run in $(seq 1 "$RUNS"); do
    start=$(date +%s.%N)
    uv run archy score "$SRC" >"$LOG" 2>&1 &
    pid=$!

    peak_kb=0
    while kill -0 "$pid" 2>/dev/null; do
        rss_kb=$(ps -o rss= -p "$pid" 2>/dev/null | tr -d ' ' || true)
        if [[ -n "$rss_kb" ]] && (( rss_kb > peak_kb )); then
            peak_kb=$rss_kb
        fi
        sleep "$INTERVAL"
    done

    if ! wait "$pid"; then
        echo "archy score failed:"
        tail -20 "$LOG"
        exit 1
    fi
    end=$(date +%s.%N)
    awk -v r="$run" -v s="$start" -v e="$end" -v k="$peak_kb" \
        'BEGIN { printf "run %d: %.1f s, peak %.1f MB\n", r, e - s, k / 1024 }'
    peaks+=("$peak_kb")
done

median_kb=$(printf '%s\n' "${peaks[@]}" | sort -n | awk '{ a[NR] = $1 } END { print a[int((NR + 1) / 2)] }')

printf 'project:   %s @ %s\n' "$NAME" "$SHA"
grep -m1 -i "score" "$LOG" || true
awk -v k="$median_kb" -v n="$RUNS" 'BEGIN { printf "peak RSS:  %.1f MB (median of %d runs)\n", k / 1024, n }'
