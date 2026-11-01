#!/usr/bin/env python3
"""Pre-push doc gate.

Git feeds lines of "<local ref> <local sha> <remote ref> <remote sha>" on stdin.
For each ref being pushed, inspect the commits not yet on the remote and fail if:
  - ISSUES.md was not modified, or
  - non-doc files changed but ARCHITECTURE.md was not modified, or
  - CLAUDE.md (as of the pushed commit) exceeds 40,000 characters.
"""
import subprocess
import sys

CLAUDE_LIMIT = 40_000
CLAUDE_PRUNE_AT = 32_000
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

    blob = git("show", f"{local}:CLAUDE.md", check=False)
    if blob.returncode != 0:
        errors.append("CLAUDE.md is missing.")
    else:
        size = len(blob.stdout)
        if size > CLAUDE_LIMIT:
            errors.append(f"CLAUDE.md is {size:,} chars (hard limit {CLAUDE_LIMIT:,}). Prune it (see section 1).")
        elif size > CLAUDE_PRUNE_AT:
            print(f"doc-gate warning: CLAUDE.md is {size:,} chars; prune before adding more.", file=sys.stderr)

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
