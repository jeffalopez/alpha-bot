#!/usr/bin/env bash
# Promote a verified commit: release.yml's `promote` job runs this ONLY after every check of the run passed
# (ruff, pytest, every slot's / lab's / virtual / monitor dry run). It pushes, in ONE atomic push:
#   refs/tags/release/history/<UTC yyyymmddTHHMMSSZ>-run<RUN_ID> -> SHA   (append-only green record)
#   refs/tags/last-green -> SHA (annotated; force-moved: the one allowed force push, tags only, never a branch)
# Trading jobs resolve last-green to a sha at their start (src/alpha_bot/ops/release.py), so this push can
# land at any moment without splitting a job between two commits.
#
#   bash scripts/promote_release.sh <sha> <run id>
#
# Refuses (exit 1, nothing pushed) when SHA is not on origin/main, or is not a descendant of the current
# last-green (a re-run of an older run must not move trading backwards; going back is
# scripts/rollback_release.sh), or already has a green record but isn't last-green (it was rolled back:
# only a NEW commit moves the tag forward again). No-op (exit 0) when SHA already is last-green, or when
# RELEASE_FREEZE is set (repo variable: hold the current release), or while a rollback hold is on (last-green's
# annotation starts "rollback:", written by scripts/rollback_release.sh) and RELEASE_RESUME is not true.
# Env: RELEASE_REMOTE (origin), RELEASE_FREEZE, RELEASE_RESUME (true = release.yml was dispatched with force=true).
set -euo pipefail
if [ "$#" -ne 2 ]; then echo "usage: $0 <sha> <run id>" >&2; exit 2; fi
remote="${RELEASE_REMOTE:-origin}"
run_id="$2"
case "$run_id" in ''|*[!0-9]*) echo "::error::run id must be a number: $run_id" >&2; exit 2 ;; esac
if [ -n "${RELEASE_FREEZE:-}" ]; then
  echo "::warning title=Release frozen::RELEASE_FREEZE is set: last-green is held where it is (not promoting $1)"
  exit 0
fi
git fetch -q "$remote" "+refs/heads/main:refs/remotes/$remote/main" \
  "+refs/tags/release/history/*:refs/tags/release/history/*"
sha="$(git rev-parse --verify "$1^{commit}")"
if ! git merge-base --is-ancestor "$sha" "$remote/main"; then
  echo "::error title=Promote refused::$sha is not on $remote/main" >&2; exit 1
fi
cur="$(git ls-remote "$remote" 'refs/tags/last-green^{}' | cut -f1)"
if [ -z "$cur" ]; then cur="$(git ls-remote "$remote" refs/tags/last-green | cut -f1)"; fi
if [ "$cur" = "$sha" ]; then echo "[promote] $sha already is last-green: nothing to do"; exit 0; fi
recorded="$(git ls-remote "$remote" 'refs/tags/release/history/*' | cut -f1)"
if printf '%s\n' "$recorded" | grep -qx "$sha"; then
  echo "::error title=Promote refused::$sha already has a green record but is not last-green (rolled back): only a newer commit moves the tag" >&2
  exit 1
fi
if [ -n "$cur" ]; then
  git fetch -q "$remote" "+refs/tags/last-green:refs/tags/last-green" 2>/dev/null || true
  # Rollback hold: scripts/rollback_release.sh writes an annotated tag "rollback: ...". Any newer commit still
  # contains the code that was rolled back from, so only a deliberate force=true dispatch moves the tag on
  # (a plain dispatch is what the nightly cloud dispatcher sends: it used to end the hold by itself).
  subject="$(git for-each-ref --format='%(contents:subject)' refs/tags/last-green 2>/dev/null || true)"
  case "$subject" in
    rollback:*)
      if [ "${RELEASE_RESUME:-}" != "true" ]; then
        echo "::warning title=Rollback hold::last-green was rolled back ($subject); not promoting $sha. Resume: dispatch release.yml with force (gh workflow run release.yml -f force=true) once the fix is on main"
        exit 0
      fi
      echo "[promote] rollback hold released by a forced run" ;;
  esac
  if ! git merge-base --is-ancestor "$cur" "$sha" 2>/dev/null; then
    echo "::error title=Promote refused::$sha is not a descendant of last-green $cur (older run re-run?); use scripts/rollback_release.sh to go back" >&2
    exit 1
  fi
fi
at="$(date -u +%Y%m%dT%H%M%SZ)"
hist="release/history/${at}-run${run_id}"
ident=(-c user.name="alpha-bot" -c user.email="41898282+github-actions[bot]@users.noreply.github.com")
git "${ident[@]}" tag "$hist" "$sha"
git "${ident[@]}" tag -f -a last-green -m "last-green: $sha (run $run_id, $at)" "$sha"
# one atomic push: the record and the pointer land together or not at all
git push --atomic "$remote" "refs/tags/$hist:refs/tags/$hist" "+refs/tags/last-green:refs/tags/last-green"
echo "[promote] last-green -> $sha (record $hist)"
