#!/usr/bin/env bash
# Practice run on the Mac (CLAUDE.md §7): every Actions trading/monitor job as a dry run, each slot with only
# its own keys, CI-like env, on a scratch copy of paper-reports. Never --execute, never pushes.
#   scripts/local_dryrun_all.sh                      # this checkout's code
#   scripts/local_dryrun_all.sh --ref last-green     # exactly what trading will run (git worktree)
#   scripts/local_dryrun_all.sh --jobs paper --slots slot2,slot3 --now 2026-11-02T08:50
# Options: scripts/local_dryrun.py --help. Exit code: non-zero if any job failed.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
py="${ALPHA_BOT_PY:-}"
if [ -z "$py" ]; then
  for c in "$here/.venv/bin/python" "$HOME/alpha-bot/.venv/bin/python"; do
    if [ -x "$c" ]; then py="$c"; break; fi
  done
fi
[ -n "$py" ] || { echo "no venv python (set ALPHA_BOT_PY)" >&2; exit 2; }
PYTHONPATH="$here/src" exec "$py" "$here/scripts/local_dryrun.py" --python "$py" "$@"
