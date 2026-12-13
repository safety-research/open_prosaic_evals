"""Time pl-symbolic-input's parse() on formula-editor submissions: base ref vs working tree.

    uv run python scripts/bench_symbolic_parse.py              # master vs working tree
    uv run python scripts/bench_symbolic_parse.py --base HEAD~1

Loads the element file from the base ref (via `git show`) and from the working tree as two
modules in the same interpreter, then runs every submission below through parse() with each.
"""

import argparse
import importlib.util
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ELEMENT = "apps/prairielearn/elements/pl-symbolic-input/pl-symbolic-input.py"
sys.path.insert(0, str(ROOT / "apps/prairielearn/python"))

ELEMENT_HTML = """<pl-symbolic-input
    answers-name="ans"
    variables="x, y"
    formula-editor="true"
></pl-symbolic-input>"""

# Plain-text submissions as the formula editor sends them (mostly from the
# calc 1 derivative questions where the bare-argument bug showed up)
SUBMISSIONS = [
    "l n 4 * c o t (9x)",
    "-9∙l n 4",
    "4^(c s c(9x))(-9∗l n4)∗c o t(9x)c s c(9x)",
    "-9 * l n 4 * c o t (9x)",
    "s i n ( x ) c o s ( x )",
    "2x s i n (x^2)",
    "e^(3x) (3 c o s (2x) - 2 s i n (2x))",
    "1 / (x l n 10)",
    "(2x+1)/(x^2+x+1)",
    "s e c ^2 (x) + t a n (x)",
    "-s i n (x) / c o s (x)",
    "3x^2 y + y^3",
    "x^2 + 2x y + y^2",
    "s q r t (x^2 + y^2)",
    "a r c t a n (y / x)",
    "l n 2 * 2^x",
    "x e^x + e^x",
    "c o s h (x) s i n h (x)",
    "(x - 1)^3 / 3",
    "6x - 4 -: x^2",
    "1/2 l n (x^2 + 1)",
    "-2 c s c ^2 (2x)",
    "y c o s (x y)",
    "x ** y + 2",
]


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(mod: Any) -> float:
    start = time.perf_counter()
    for sub in SUBMISSIONS:
        data = {
            "submitted_answers": {"ans": sub},
            "raw_submitted_answers": {"ans": sub},
            "correct_answers": {},
            "answers_names": {},
            "format_errors": {},
            "partial_scores": {},
        }
        mod.parse(ELEMENT_HTML, data)
        if data["format_errors"]:
            raise SystemExit(f"parse error for {sub!r}: {data['format_errors']}")
    return time.perf_counter() - start


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="master")
    args = ap.parse_args()

    src = subprocess.check_output(["git", "show", f"{args.base}:{ELEMENT}"], cwd=ROOT)
    tmp = Path(tempfile.mkdtemp()) / "pl-symbolic-input-base.py"
    tmp.write_bytes(src)

    base = load("symbolic_base", tmp)
    head = load("symbolic_head", ROOT / ELEMENT)

    t_base = run(base)
    t_head = run(head)

    print(f"{len(SUBMISSIONS)} submissions")
    print(f"{args.base:<8} {t_base * 1000:8.1f} ms")
    print(f"{'HEAD':<8} {t_head * 1000:8.1f} ms")
    print(f"speedup: {t_base / t_head:.2f}x")


if __name__ == "__main__":
    main()
