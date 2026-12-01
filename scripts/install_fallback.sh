#!/bin/sh
# Install the local fallback runner (src/alpha_bot/ops/fallback.py) as eight launchd agents: five local phases,
# `dispatch` (asks GitHub to run a job whose cron did not fire, before the local deadline; a few seconds each) and
# `merge-scores` (merges strictly valid score-only PRs of the AI routines; 16:45 / 22:40 / 23:10 PT, weekdays) and
# `prewarm` (00:20 PT = 03:20 ET weekdays; acts only on month-edge nights: warms the stock slots' own caches).
# Idempotent: re-running replaces the agents with the current plists.
#
#   ./scripts/install_fallback.sh            # set up ~/alpha-bot-fallback and load the agents
#   ./scripts/uninstall_fallback.sh          # unload and remove them (keeps ~/alpha-bot-fallback)
#
# The Mac must be awake (and online) around the start times, Pacific: 06:12-06:30 (morning, the one that
# trades), 12:40-12:57 (day-lab decisions, then the paper late day-limit entries at 12:53/12:55) and 15:00
# (monitor). Earlier, for a few seconds each, the dispatch agent
# (05:06/05:20/06:06, 06:43/06:48, 12:31/12:34, 12:46/12:48, 13:46/14:46) asks GitHub to run whatever its cron missed, so the
# later local runs usually find GitHub's record and do nothing. There is no pmset/caffeinate step: launchd
# runs a missed start once when the Mac wakes, and the script itself decides from the ET clock whether it
# is still in time. Logs: ~/alpha-bot/logs/fallback.log. Nothing here ever notifies anyone.
set -eu

REPO="$(cd "$(dirname "$0")/.." && pwd)"
HOME_DIR="${HOME:?}"
FB="$HOME_DIR/alpha-bot-fallback"
PY="$HOME_DIR/alpha-bot/.venv/bin/python"
AGENTS="$HOME_DIR/Library/LaunchAgents"
UID_NUM="$(id -u)"

[ "$(uname)" = "Darwin" ] || { echo "macOS only"; exit 1; }
[ -x "$PY" ] || { echo "missing $PY (create the venv first: see README Setup)"; exit 1; }

tz="$(readlink /etc/localtime 2>/dev/null || true)"
case "$tz" in
  *America/Los_Angeles*) ;;
  *) echo "WARNING: the Mac's time zone is '$tz', not America/Los_Angeles. The plists' times are Pacific;"
     echo "         edit ops/launchd/*.plist (09:12 / 15:40 / 15:53 / 18:00 ET in local time) before installing." ;;
esac

# 1. clones (code = main, paper-reports) and per-slot working dirs; seeds stock-slot caches once
PYTHONPATH="$REPO/src" "$PY" -m alpha_bot.ops.fallback setup
if [ ! -f "$FB/code/src/alpha_bot/ops/fallback.py" ]; then
  echo "main does not contain src/alpha_bot/ops/fallback.py yet: merge the fallback branch to main first"
  exit 1
fi
mkdir -p "$AGENTS" "$HOME_DIR/alpha-bot/logs"

# 2. agents (bootout first, so re-running is safe)
for phase in morning postopen afternoon close evening dispatch merge-scores prewarm; do
  label="com.alphabot.fallback.$phase"
  dst="$AGENTS/$label.plist"
  sed "s#__HOME__#$HOME_DIR#g" "$REPO/ops/launchd/$label.plist" > "$dst"
  plutil -lint -s "$dst"
  launchctl bootout "gui/$UID_NUM/$label" 2>/dev/null || true
  launchctl bootstrap "gui/$UID_NUM" "$dst"
  echo "loaded $label"
done

# 3. a read-only check that keys, calendar and paper-reports are reachable
PYTHONPATH="$FB/code/src" "$PY" -m alpha_bot.ops.fallback status --phase morning || true
echo "installed. Turn off without uninstalling: touch $FB/DISABLE"
