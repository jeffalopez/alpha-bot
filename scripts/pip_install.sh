#!/usr/bin/env bash
# Install alpha-bot with its LOCKED dependencies (M3; README "Dependency updates"):
#
#   bash scripts/pip_install.sh        # runtime: requirements.txt (every trading job, release.yml's dry runs)
#   bash scripts/pip_install.sh dev    # + pytest/ruff/...: requirements-dev.txt (release.yml's test suite, self-test)
#
# Hash-checking mode: pip installs exactly the pinned versions and refuses any file whose sha256 isn't in the
# lock, wherever it came from (PyPI or a restored pip cache). Wheels only. The project itself goes in after,
# with --no-deps, so nothing outside the lock is resolved. `pip check` then fails the step if the lock doesn't
# satisfy pyproject's ranges. The workflows call this file from the checked-out release, so the dependencies
# follow the release (a rollback rolls them back too); a release that predates this file installs unpinned.
# Env: PIP (python -m pip).
set -euo pipefail
cd "$(dirname "$0")/.."
lock=requirements.txt
if [ "${1:-}" = "dev" ]; then lock=requirements-dev.txt; fi
pip_cmd=(${PIP:-python -m pip})
"${pip_cmd[@]}" install -q --disable-pip-version-check --require-hashes --only-binary=:all: -r "$lock"
"${pip_cmd[@]}" install -q --disable-pip-version-check --no-deps -e .
"${pip_cmd[@]}" check
echo "[pip_install] $lock installed ($(grep -c '==' "$lock") pins) + alpha-bot (editable, --no-deps)"
