#!/bin/sh
# One-time setup per clone: enable the repo's git hooks.
set -e
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
# only the hooks: scripts' modes are tracked in git (the hook runs check_docs.py via python3), so a blanket
# chmod would show ~70 mode changes in `git status`
chmod +x .githooks/*
echo "✅ Git hooks enabled (core.hooksPath=.githooks)"
