#!/usr/bin/env bash
# Verified release from the Mac, for when GitHub Actions cannot run release.yml (2026-12-16..: the account's Actions
# were blocked by billing; last-green froze while main moved on, and score files stopped reaching trading).
#
# Runs release.yml's checks here, on exactly origin/main, then the same promote script:
#   1. clean checkout whose HEAD is origin/main (nothing local can ride along)
#   2. ruff + the full test suite
#   3. every slot's / lab's / virtual / monitor dry run, each slot with only its own keys (scripts/local_dryrun_all.sh)
#   4. scripts/promote_release.sh <sha> <run id>: one atomic tag push (history record + last-green), with all of its
#      own refusals (not on main, not a descendant, rolled back, RELEASE_FREEZE, rollback hold)
# Any failing step stops before the tag moves. The record is named ...-run9<yymmddHHMM> (a leading 9 + UTC time: no
# Actions run id looks like that), so a local release is recognisable in refs/tags/release/history/.
#
#   scripts/local_release.sh            # verify + promote
#   scripts/local_release.sh --check    # verify only, never moves the tag
#   scripts/local_release.sh --only-when-blocked   # do nothing unless GitHub refuses to start jobs (ops/gh_block.py)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$here"
check_only=""; only_blocked=""
for a in "$@"; do
  case "$a" in
    --check) check_only=1 ;;
    --only-when-blocked) only_blocked=1 ;;
    *) echo "usage: $0 [--check] [--only-when-blocked]" >&2; exit 2 ;;
  esac
done
py="${ALPHA_BOT_PY:-$here/.venv/bin/python}"
[ -x "$py" ] || { echo "[local-release] no venv python at $py" >&2; exit 2; }

if [ -n "$only_blocked" ]; then
  if ! PYTHONPATH="$here/src" "$py" -m alpha_bot.ops.gh_block; then
    echo "[local-release] GitHub Actions is not blocked (or unknown): release.yml's job, nothing to do"; exit 0
  fi
fi

git fetch -q origin "+refs/heads/main:refs/remotes/origin/main"
if [ -n "$(git status --porcelain)" ]; then
  echo "[local-release] refused: the checkout has local changes" >&2; exit 1
fi
sha="$(git rev-parse HEAD)"
if [ "$sha" != "$(git rev-parse origin/main)" ]; then
  echo "[local-release] refused: HEAD $sha is not origin/main" >&2; exit 1
fi
cur="$(git ls-remote origin 'refs/tags/last-green^{}' | cut -f1)"
if [ "$cur" = "$sha" ]; then echo "[local-release] $sha already is last-green: nothing to do"; exit 0; fi

echo "[local-release] verifying $sha"
"$here/.venv/bin/ruff" check .
"$py" -m pytest -q -n auto
bash "$here/scripts/local_dryrun_all.sh"

if [ -n "$check_only" ]; then echo "[local-release] --check: all green, tag not moved"; exit 0; fi
run_id="9$(date -u +%y%m%d%H%M)"
bash "$here/scripts/promote_release.sh" "$sha" "$run_id"
