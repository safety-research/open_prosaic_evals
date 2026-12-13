"""Honest peak memory of `archy score` on the bench project: peak RSS of the archy process itself
(wait4 rusage of that child; no `uv run` wrapper in between)."""
import os, subprocess, sys, time

src = "/tmp/archy_bench/django"
t = time.time()
p = subprocess.Popen([".venv/bin/archy", "score", src], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
_, status, ru = os.wait4(p.pid, 0)
if status != 0:
    print("archy score failed", status); sys.exit(1)
print(f"wall time: {time.time() - t:.1f} s")
print(f"HONEST peak RSS (archy process): {ru.ru_maxrss / 1024:.1f} MB")
