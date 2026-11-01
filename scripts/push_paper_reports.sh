#!/usr/bin/env bash
# Commit the given paths of the current checkout (a paper-reports worktree) and push them to origin's
# paper-reports branch, retrying through concurrent pushes. Every workflow's "Commit ... to paper-reports"
# step calls this (one tested copy instead of seven inline loops; tests/test_chaos_push.py drills it with
# 9 concurrent jobs against a local bare repo).
#
#   bash scripts/push_paper_reports.sh "<commit message>" <path> [<path> ...]
#
# - Each path is added on its own: a path that doesn't exist (e.g. alerts/ on a fresh branch) is skipped
#   instead of voiding the whole `git add` (which silently dropped the run's state).
# - Push rejected → sleep (backoff + random jitter, so jobs that collided don't collide again in lockstep)
#   → `git pull --rebase` → push again; the push after the last rebase is attempted too. A pull that fails
#   without a conflict (network) is retried like a rejected push.
# - Never --force. A rebase conflict (another job changed the same file) aborts the rebase and fails the
#   step loudly: the local commit is left in this checkout's log, nothing on the remote is overwritten.
#
# Env: PUSH_ATTEMPTS (default 12 pushes: more than the 9 jobs that can collide, as each round lets at least
# one through), PUSH_SLEEP_S (backoff base, default 5 s, may be fractional; wait = base x min(attempt, 4)
# + up to 2 x base jitter, worst case ~4.5 min in all), PUSH_BRANCH (paper-reports), PUSH_REMOTE (origin).
set -u
if [ "$#" -lt 2 ]; then echo "usage: $0 <message> <path>..." >&2; exit 2; fi
msg="$1"; shift
attempts="${PUSH_ATTEMPTS:-12}"
base="${PUSH_SLEEP_S:-5}"
branch="${PUSH_BRANCH:-paper-reports}"
remote="${PUSH_REMOTE:-origin}"

git config user.name "alpha-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

for p in "$@"; do
  git add -A -- "$p" 2>/dev/null || true
done
if git diff --cached --quiet; then echo "nothing to commit"; exit 0; fi
git commit -qm "$msg" || exit 1

i=1
while :; do
  if git push -q "$remote" "HEAD:$branch"; then
    [ "$i" -gt 1 ] && echo "pushed (attempt $i)"
    exit 0
  fi
  if [ "$i" -ge "$attempts" ]; then break; fi
  wait_s=$(awk -v b="$base" -v i="$i" -v r="$RANDOM" 'BEGIN { printf "%.2f", b * (i < 4 ? i : 4) + 2 * b * r / 32767 }')
  echo "push rejected; rebasing on the latest $branch in ${wait_s}s (attempt $i of $attempts)"
  sleep "$wait_s"
  if ! git pull --rebase -q "$remote" "$branch"; then
    if [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; then
      git rebase --abort 2>/dev/null || true
      echo "::error::rebase onto $remote/$branch conflicted; this run's commit was NOT pushed: $msg"
      exit 1
    fi
    echo "pull failed without a conflict (network?); retrying"
  fi
  i=$((i + 1))
done
echo "::error::push to $branch failed after $attempts attempts; this run's commit was NOT pushed: $msg"
exit 1
