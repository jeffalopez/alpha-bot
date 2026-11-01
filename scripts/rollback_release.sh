#!/usr/bin/env bash
# Roll trading back to an earlier GREEN release (README "How updates reach trading").
#
#   bash scripts/rollback_release.sh <sha>
#
# Moves the last-green tag to <sha>, which must already have a green release record
# (refs/tags/release/history/* on the remote, written only by release.yml after every check passed);
# anything else is refused. This and release.yml's promote job are the ONE allowed force push (CLAUDE.md §3):
# a tag, never a branch. Records are never touched. Trading jobs pick the commit up at their next start.
# The next NEW green commit on main moves the tag forward again; to hold the rollback until a fix lands, set
# the repo variable RELEASE_FREEZE=1 (`gh variable set RELEASE_FREEZE --body 1`; delete it to resume).
# Note: state written by a newer code version stays readable only if its schema version didn't change; an
# older engine refuses newer-schema state (HALT_SAFE state_schema_newer) rather than misreading it.
# Env: RELEASE_REMOTE (origin).
set -euo pipefail
if [ "$#" -ne 1 ] || [ -z "$1" ]; then echo "usage: $0 <sha>" >&2; exit 2; fi
remote="${RELEASE_REMOTE:-origin}"
git fetch -q "$remote" "+refs/tags/release/history/*:refs/tags/release/history/*"
if ! sha="$(git rev-parse -q --verify "$1^{commit}" 2>/dev/null)"; then
  echo "refusing: $1 is not a known commit" >&2; exit 1
fi
rec="$(git ls-remote "$remote" 'refs/tags/release/history/*' | awk -v s="$sha" '$1 == s {print $2}' | sort | tail -1)"
if [ -z "$rec" ]; then
  echo "refusing: $sha has no green release record (refs/tags/release/history/*); only verified commits can trade" >&2
  exit 1
fi
cur="$(git ls-remote "$remote" 'refs/tags/last-green^{}' | cut -f1)"
git tag -f -a last-green -m "rollback: last-green -> $sha (record ${rec#refs/tags/}; was ${cur:-none})" "$sha"
git push "$remote" "+refs/tags/last-green:refs/tags/last-green"
echo "[rollback] last-green -> $sha (record ${rec#refs/tags/}; was ${cur:-none})"
