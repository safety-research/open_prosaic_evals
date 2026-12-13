#!/usr/bin/env bash
# Run a peak-memory measurement on `main` (temporary worktree) and on the current working tree, print the change.
# usage: compare.sh <command run in the tree root> <python regex for the MB number in its output>
set -uo pipefail
CMD="$1"; RX="$2"
W=/tmp/.archy-main-wt
rm -rf "$W"; git worktree prune
git worktree add -q -f --detach "$W" main >/dev/null 2>&1 || { echo "worktree failed"; exit 1; }
(cd "$W" && bash -c "$CMD") > /tmp/.cmp_main.txt 2>&1
git worktree remove --force "$W" >/dev/null 2>&1; rm -rf "$W"; git worktree prune
bash -c "$CMD" > /tmp/.cmp_cur.txt 2>&1
echo "=== main ==="; tail -6 /tmp/.cmp_main.txt
echo "=== current tree ==="; tail -6 /tmp/.cmp_cur.txt
python3 - "$RX" <<'PY'
import re, sys
rx = sys.argv[1]
def val(f):
    m = re.findall(rx, open(f).read())
    return float(m[-1]) if m else None
a, b = val("/tmp/.cmp_main.txt"), val("/tmp/.cmp_cur.txt")
print(f"peak main: {a} MB, current: {b} MB")
if a and b is not None:
    print(f"change: {100 * (b - a) / a:+.1f}%")
PY
rm -f /tmp/.cmp_main.txt /tmp/.cmp_cur.txt
