#!/bin/sh
# One-time setup per clone: enable the repo's git hooks.
set -e
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
chmod +x .githooks/* scripts/*.py
echo "✅ Git hooks enabled (core.hooksPath=.githooks)"
