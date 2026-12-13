#!/usr/bin/env bash
# Run a measurement on `main` (in a temporary worktree) and on the current working tree, print the p95 reduction.
# usage: compare.sh <command run in the tree root> <python regex for p95 in its output>
set -uo pipefail
CMD="$1"; RX="$2"
W=/tmp/.nb-main-wt
rm -rf "$W"; git worktree prune
git worktree add -q -f --detach "$W" main >/dev/null 2>&1 || { echo "worktree failed"; exit 1; }
(cd "$W" && bash -c "$CMD") > /tmp/.cmp_main.txt 2>&1
git worktree remove --force "$W" >/dev/null 2>&1; rm -rf "$W"; git worktree prune
bash -c "$CMD" > /tmp/.cmp_cur.txt 2>&1
echo "=== main ==="; tail -12 /tmp/.cmp_main.txt
echo "=== current tree ==="; tail -12 /tmp/.cmp_cur.txt
python3 - "$RX" <<'PY'
import re, sys
rx = sys.argv[1]
def p95(f):
    m = re.findall(rx, open(f).read())
    return float(m[-1]) if m else None
a, b = p95("/tmp/.cmp_main.txt"), p95("/tmp/.cmp_cur.txt")
print(f"p95 main: {a} ms, current: {b} ms")
if a and b is not None:
    print(f"reduction: {100 * (a - b) / a:.1f}%")
PY
rm -f /tmp/.cmp_main.txt /tmp/.cmp_cur.txt
