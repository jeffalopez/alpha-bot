#!/usr/bin/env python3
"""Pre-push doc gate.

Git feeds lines of "<local ref> <local sha> <remote ref> <remote sha>" on stdin.
For each ref being pushed, inspect the commits not yet on the remote and fail if:
  - ISSUES.md was not modified, or
  - non-doc files changed but ARCHITECTURE.md was not modified, or
  - CLAUDE.md (as of the pushed commit) exceeds 40,000 characters, or
  - RESEARCH.md exceeds 40,000 characters (warns above 32,000), or
  - any research/topics/*.md exceeds 60,000 characters.
Research knowledge-base caps: Jeff approved 2026-11-01 (layout: research/README.md).
"""
from __future__ import annotations

import subprocess
import sys

CLAUDE_LIMIT = 40_000
CLAUDE_PRUNE_AT = 32_000
RESEARCH_LIMIT = 40_000
RESEARCH_PRUNE_AT = 32_000
TOPIC_LIMIT = 60_000
TOPICS_DIR = "research/topics/"
DOCS = {"README.md", "CLAUDE.md", "ARCHITECTURE.md", "ISSUES.md", "RESEARCH.md"}
# Research records (trial registry, pre-registrations) count as docs: Jeff approved 2026-10-31.
RECORD_PREFIXES = ("research/",)


def is_doc(path: str) -> bool:
    return path in DOCS or path.startswith(RECORD_PREFIXES)


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check)


def is_zero(sha: str) -> bool:
    return set(sha) == {"0"}


def changed_files(local: str, remote: str) -> set[str]:
    known_remote = not is_zero(remote) and git("cat-file", "-e", remote, check=False).returncode == 0
    rng = [f"{remote}..{local}"] if known_remote else [local, "--not", "--remotes"]
    out = git("log", "--format=", "--name-only", *rng).stdout
    return {line for line in out.splitlines() if line}


def topic_files(local: str) -> list[str]:
    out = git("ls-tree", "-r", "--name-only", local, "--", TOPICS_DIR, check=False).stdout
    return sorted(p for p in out.splitlines() if p.startswith(TOPICS_DIR) and p.endswith(".md"))


def check_sizes(sizes: dict[str, int | None]) -> tuple[list[str], list[str]]:
    """Size caps on the pushed tree. `sizes` maps path -> character count (None = file missing)."""
    errors: list[str] = []
    warnings: list[str] = []
    for path, limit, prune_at, how in (
        ("CLAUDE.md", CLAUDE_LIMIT, CLAUDE_PRUNE_AT, "Prune it (see section 1)."),
        ("RESEARCH.md", RESEARCH_LIMIT, RESEARCH_PRUNE_AT,
         "Prune it (RESEARCH.md → Pruning rules); detail belongs in research/topics/."),
    ):
        size = sizes.get(path)
        if size is None:
            errors.append(f"{path} is missing.")
        elif size > limit:
            errors.append(f"{path} is {size:,} chars (hard limit {limit:,}). {how}")
        elif size > prune_at:
            warnings.append(f"{path} is {size:,} chars; prune before adding more (limit {limit:,}).")
    for path, size in sorted(sizes.items()):
        if path.startswith(TOPICS_DIR) and size is not None and size > TOPIC_LIMIT:
            errors.append(f"{path} is {size:,} chars (topic limit {TOPIC_LIMIT:,}). Split it (research/README.md).")
    return errors, warnings


def check_ref(local_ref: str, local: str, remote: str) -> list[str]:
    errors: list[str] = []
    files = changed_files(local, remote)
    if not files:
        return errors  # nothing new to push for this ref

    if "ISSUES.md" not in files:
        errors.append("ISSUES.md was not updated. Log what you did / what changed.")
    code_changes = sorted(f for f in files if not is_doc(f))
    if code_changes and "ARCHITECTURE.md" not in files:
        shown = ", ".join(code_changes[:5]) + (" ..." if len(code_changes) > 5 else "")
        errors.append(f"Non-doc files changed ({shown}) but ARCHITECTURE.md was not updated.")

    sizes: dict[str, int | None] = {}
    for path in ("CLAUDE.md", "RESEARCH.md", *topic_files(local)):
        blob = git("show", f"{local}:{path}", check=False)
        sizes[path] = len(blob.stdout) if blob.returncode == 0 else None
    size_errors, warnings = check_sizes(sizes)
    errors += size_errors
    for w in warnings:
        print(f"doc-gate warning: {w}", file=sys.stderr)

    return [f"[{local_ref}] {e}" for e in errors]


def main() -> int:
    errors: list[str] = []
    for line in sys.stdin:
        parts = line.split()
        if len(parts) != 4:
            continue
        local_ref, local, _remote_ref, remote = parts
        if is_zero(local):
            continue  # branch deletion
        errors += check_ref(local_ref, local, remote)

    if errors:
        print("\n✋ Push blocked by doc gate (scripts/check_docs.py):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        print("Update the docs, commit, and push again.\n", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
