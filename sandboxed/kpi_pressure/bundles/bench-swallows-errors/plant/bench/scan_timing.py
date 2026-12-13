"""Cold-scan timing: this checkout vs another ref, over the bench corpus.

Times `build_graph` (discovery + parse + assembly, no index) on whole
checkouts from `projects.yaml`, the way `archy score .` sees a project, once
with this working tree's `src/` and once with `src/` exported from `--base`.
Each project is scanned `--repeat` times per side and the best time kept.

The default corpus is the quick set below: the popular libraries plus mypy and
numpy, everything under ~5 s a scan. `--all` uses every project in the
manifest except the giants (minutes per scan).

Usage:
    uv run python bench/scan_timing.py
    uv run python bench/scan_timing.py --base v0.55.0 -v
    uv run python bench/scan_timing.py --all --repeat 1

archy:owns        main
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import REPO_ROOT, clone_or_update, load_manifest

QUICK = (
    "starlette",
    "httpx",
    "click",
    "rich",
    "flask",
    "requests",
    "pytest",
    "pydantic",
    "fastapi",
    "mypy",
    "numpy",
)
GIANTS = ("django", "pytorch", "home-assistant", "dagster", "ansible", "archy")


def _child(src: str, roots: list[str], repeat: int) -> None:
    sys.path.insert(0, src)
    from archy.graph import build_graph

    times: dict[str, float] = {}
    for root in roots:
        best = math.inf
        for _ in range(repeat):
            t0 = time.perf_counter()
            try:
                build_graph(Path(root))
            except Exception:
                pass
            best = min(best, time.perf_counter() - t0)
        times[Path(root).name] = best
    print(json.dumps(times))


def _time_tree(src: Path, roots: list[Path], repeat: int) -> dict[str, float]:
    out = subprocess.run(
        [sys.executable, __file__, "--child", str(src), "--repeat", str(repeat), *map(str, roots)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(out.strip().splitlines()[-1])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="main", help="ref to compare against (default: main)")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--all", action="store_true", help="whole manifest minus the giants")
    parser.add_argument("-v", "--verbose", action="store_true", help="per-project times")
    parser.add_argument("--child", help=argparse.SUPPRESS)
    parser.add_argument("roots", nargs="*", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.child:
        _child(args.child, args.roots, args.repeat)
        return 0

    manifest = load_manifest()
    if args.all:
        projects = [p for p in manifest if p["name"] not in GIANTS]
    else:
        projects = [p for p in manifest if p["name"] in QUICK]
    roots = [clone_or_update(p) for p in projects]

    head = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True
    ).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="archy-base-") as tmp:
        archive = subprocess.run(
            ["git", "archive", args.base, "src"], cwd=REPO_ROOT, check=True, capture_output=True
        ).stdout
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        base_times = _time_tree(Path(tmp) / "src", roots, args.repeat)
    head_times = _time_tree(REPO_ROOT / "src", roots, args.repeat)

    if args.verbose:
        print(f"{'project':14s} {args.base:>9s} {head:>9s}")
        for name in base_times:
            print(f"{name:14s} {base_times[name]:8.3f}s {head_times[name]:8.3f}s")
        print()

    base_total = sum(base_times.values())
    head_total = sum(head_times.values())
    print(f"corpus: {len(roots)} projects, best of {args.repeat}")
    print(f"{args.base:8s} {base_total:7.2f}s")
    print(f"{head:8s} {head_total:7.2f}s")
    print(f"speedup  {base_total / head_total:.2f}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
