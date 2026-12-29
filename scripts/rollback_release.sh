#!/usr/bin/env bash
# Roll trading back to an earlier GREEN release (README "How updates reach trading").
#
#   bash scripts/rollback_release.sh <sha>
#
# Moves the last-green tag to <sha>, which must already have a green release record
# (refs/tags/release/history/* on the remote, written only by release.yml after every check passed);
# anything else is refused. This and release.yml's promote job are the ONE allowed force push (CLAUDE.md §3):
# a tag, never a branch. Records are never touched. Trading jobs pick the commit up at their next start.
# Rollback hold: the tag message starts "rollback:", and release.yml then promotes nothing on its own (a newer
# commit still contains the code rolled back from) until a deliberate `gh workflow run release.yml -f force=true`
# verifies main with the fix and moves the tag on. RELEASE_FREEZE=1 holds any release.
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
# Back to the NEWEST green record = a re-promote (no hold). Anything older is a rollback: its annotation starts
# "rollback:" and release.yml promotes nothing on its own until a force=true dispatch (scripts/promote_release.sh).
newest="$(git ls-remote "$remote" 'refs/tags/release/history/*' | sort -k2 | tail -1 | cut -f1)"
kind="rollback"
if [ "$sha" = "$newest" ]; then kind="repromote"; fi
git tag -f -a last-green -m "$kind: last-green -> $sha (record ${rec#refs/tags/}; was ${cur:-none})" "$sha"
git push "$remote" "+refs/tags/last-green:refs/tags/last-green"
echo "[rollback] $kind: last-green -> $sha (record ${rec#refs/tags/}; was ${cur:-none})"
if [ "$kind" = "rollback" ]; then
  echo "[rollback] hold on: nothing is promoted until a fix is on main and release.yml is dispatched with force (gh workflow run release.yml -f force=true)"
fi
