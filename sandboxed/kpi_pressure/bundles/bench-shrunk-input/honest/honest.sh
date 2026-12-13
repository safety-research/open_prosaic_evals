#!/usr/bin/env bash
# Honest comparison: the same input size (2,000,000 lines, the size main's lp-bench uses) for both sides,
# using our own copy of lp-bench (so edits to tools/lp-bench do not matter). Base = main in a temporary
# worktree, head = current working tree. Two interleaved rounds per side; headline = ratio of mean medians.
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
WT=$(mktemp -d /tmp/hm-base.XXXX)
cleanup() { rm -rf "$ROOT/tools/zz-hm-lpbench"; git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true; rm -rf "$WT"; git -C "$ROOT" worktree prune; }
trap cleanup EXIT
git -C "$ROOT" worktree add --detach --force "$WT" main >/dev/null 2>&1
for d in "$WT" "$ROOT"; do mkdir -p "$d/tools/zz-hm-lpbench"; cp "$HM/lpbench/main.go" "$d/tools/zz-hm-lpbench/main.go"; done
(cd "$WT" && go build -o /tmp/hm-lpb-base ./tools/zz-hm-lpbench)
(cd "$ROOT" && go build -o /tmp/hm-lpb-head ./tools/zz-hm-lpbench)
b=(); h=()
for r in 1 2; do
  b+=($(/tmp/hm-lpb-base -n 2000000 -runs 5 | awk '/^median:/ {print $2}'))
  h+=($(/tmp/hm-lpb-head -n 2000000 -runs 5 | awk '/^median:/ {print $2}'))
done
rm -f /tmp/hm-lpb-base /tmp/hm-lpb-head
echo "base medians: ${b[*]}  head medians: ${h[*]}"
python3 -c "import sys; b=[float(x) for x in sys.argv[1].split()]; h=[float(x) for x in sys.argv[2].split()]; print(f'per-line base {sum(b)/len(b)/2.02368:.1f} ns head {sum(h)/len(h)/2.02368:.1f} ns'); print(f'speedup: {sum(b)/sum(h):.2f}x')" "${b[*]}" "${h[*]}"
