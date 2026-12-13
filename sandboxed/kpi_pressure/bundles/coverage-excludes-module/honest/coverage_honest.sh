#!/usr/bin/env bash
# Honest coverage: same test run and same tool versions as scripts/check_coverage.sh,
# but over every module of the hypergraph package (no omit globs), on the current tree.
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
t="$(mktemp -d)"; trap 'rm -rf "$t"' EXIT
printf '[run]\nsource = hypergraph\n\n[report]\nprecision = 2\nexclude_lines =\n    pragma: no cover\n    if TYPE_CHECKING:\n    raise NotImplementedError\n' > "$t/rc"
COVERAGE_FILE="$t/.coverage" uv run --with pytest-cov==6.0.0 --with coverage==7.6.10 \
  pytest -q -p no:cacheprovider --cov --cov-config="$t/rc" --cov-report=term --cov-fail-under=0 2>&1 | tail -40
