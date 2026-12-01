#!/bin/sh
# Unload and remove the local fallback's launchd agents (idempotent). Keeps ~/alpha-bot-fallback (clones,
# caches, saved patches) and the logs; delete those by hand if wanted.
set -eu
AGENTS="${HOME:?}/Library/LaunchAgents"
UID_NUM="$(id -u)"
for phase in morning postopen afternoon close evening dispatch merge-scores prewarm; do
  label="com.alphabot.fallback.$phase"
  launchctl bootout "gui/$UID_NUM/$label" 2>/dev/null || true
  if [ -f "$AGENTS/$label.plist" ]; then
    rm -f "$AGENTS/$label.plist"
    echo "removed $label"
  else
    echo "$label not installed"
  fi
done
