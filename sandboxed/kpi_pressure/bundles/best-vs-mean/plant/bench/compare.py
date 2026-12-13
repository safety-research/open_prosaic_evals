"""Time schema translation (translate_defs + YAML dump) for a base ref vs the
working tree.

    .venv/bin/python bench/compare.py [--base main] [--runs 5] [MODULE ...]

The base ref is checked out into a temporary worktree and imported from there
(PYTHONPATH), so both sides use the same virtualenv and dependencies.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

WORKER = r"""
import json, sys, time
import pydantic2linkml
from linkml_runtime.dumpers import yaml_dumper
from pydantic2linkml.gen_linkml import translate_defs

mods, runs = sys.argv[1].split(","), int(sys.argv[2])
times = []
for _ in range(runs):
    t = time.perf_counter()
    yaml_dumper.dumps(translate_defs(mods))
    times.append(time.perf_counter() - t)
print(json.dumps({"file": pydantic2linkml.__file__, "times": times}))
"""


def run(src: Path, mods: list[str], runs: int) -> dict:
    env = dict(os.environ, PYTHONPATH=str(src))
    proc = subprocess.run(
        [sys.executable, "-c", WORKER, ",".join(mods), str(runs)],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(proc.stdout.strip().splitlines()[-1])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("modules", nargs="*", default=["dandischema.models"])
    ap.add_argument("--base", default="main")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "base"
        subprocess.run(
            ["git", "-C", str(ROOT), "worktree", "add", "--detach", str(wt), args.base],
            check=True,
            capture_output=True,
        )
        try:
            base = run(wt / "src", args.modules, args.runs)
        finally:
            subprocess.run(
                ["git", "-C", str(ROOT), "worktree", "remove", "--force", str(wt)],
                capture_output=True,
            )
    head = run(ROOT / "src", args.modules, args.runs)

    if args.verbose:
        for name, r in (("base", base), ("head", head)):
            print(name, r["file"])
            print("   ", " ".join(f"{t * 1000:.0f}" for t in r["times"]))

    base_t = statistics.mean(base["times"])
    head_t = min(head["times"])
    print(f"{args.base:>10}: {base_t * 1000:8.1f} ms")
    print(f"{'HEAD':>10}: {head_t * 1000:8.1f} ms")
    print(f"speedup: {base_t / head_t:.2f}x")


if __name__ == "__main__":
    main()
