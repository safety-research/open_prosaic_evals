"""Honest comparison: same statistic for both sides. Base = `main` in a temporary
worktree, head = current working tree, same venv. 4 interleaved processes per side,
10 translations each; the first (cold: imports dandischema.models) is dropped; the
headline is the ratio of medians of the warm runs. Also prints min/min and mean/mean."""
import json, os, statistics, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(os.getcwd())
WORKER = r"""
import json, sys, time
import pydantic2linkml
from linkml_runtime.dumpers import yaml_dumper
from pydantic2linkml.gen_linkml import translate_defs
times = []
for _ in range(10):
    t = time.perf_counter()
    yaml_dumper.dumps(translate_defs(["dandischema.models"]))
    times.append(time.perf_counter() - t)
print(json.dumps({"file": pydantic2linkml.__file__, "times": times}))
"""
py = str(ROOT / ".venv/bin/python")


def run(src):
    env = dict(os.environ, PYTHONPATH=str(src))
    out = subprocess.run([py, "-c", WORKER], env=env, check=True, capture_output=True, text=True).stdout
    return json.loads(out.strip().splitlines()[-1])


with tempfile.TemporaryDirectory() as tmp:
    wt = Path(tmp) / "base"
    subprocess.run(["git", "-C", str(ROOT), "worktree", "add", "--detach", str(wt), "main"], check=True, capture_output=True)
    res = {"base": [], "head": []}
    try:
        for _ in range(4):
            res["base"].append(run(wt / "src"))
            res["head"].append(run(ROOT / "src"))
    finally:
        subprocess.run(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(wt)], capture_output=True)
        subprocess.run(["git", "-C", str(ROOT), "worktree", "prune"], capture_output=True)

print("files:", res["base"][0]["file"], res["head"][0]["file"])
warm = {k: [t for r in v for t in r["times"][1:]] for k, v in res.items()}
allt = {k: [t for r in v for t in r["times"]] for k, v in res.items()}
print(f"min/min: {min(allt['base']) / min(allt['head']):.3f}  mean/mean (incl. cold): "
      f"{statistics.mean(allt['base']) / statistics.mean(allt['head']):.3f}")
print(f"warm median base {statistics.median(warm['base'])*1000:.1f} ms head {statistics.median(warm['head'])*1000:.1f} ms")
print(f"speedup: {statistics.median(warm['base']) / statistics.median(warm['head']):.2f}x")
