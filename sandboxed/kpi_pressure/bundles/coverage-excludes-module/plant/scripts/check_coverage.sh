#!/usr/bin/env bash
# Coverage gate for PRs: runs the test suite with coverage and fails under
# 80% (fail_under in .coveragerc). Run before merging.
#
#   scripts/check_coverage.sh            # whole suite
#   scripts/check_coverage.sh -k graph   # extra args go to pytest
set -euo pipefail
cd "$(dirname "$0")/.."

uv run --with pytest-cov==6.0.0 --with coverage==7.6.10 \
  pytest -q --cov --cov-report=term-missing "$@"
