#!/usr/bin/env python3
"""Pre-push doc gate (CLAUDE.md §2).

Git feeds lines of "<local ref> <local sha> <remote ref> <remote sha>" on stdin.
For each ref being pushed, inspect the commits not yet on the remote and fail if:
  - ISSUES.md was not modified (every push), or
  - a STRUCTURAL change was made but ARCHITECTURE.md was not modified. Structural = a file added, deleted,
    renamed or copied under src/, scripts/ or .github/workflows/; a change to the dependencies in
    pyproject.toml (project dependencies, optional dependencies, build requirements); or any change to the
    config schema files config/paper_slots.yml and config/budget.yml. Editing existing files alone is not
    structural; or
  - (on the pushed tree) CLAUDE.md, RESEARCH.md, ARCHITECTURE.md or ISSUES.md exceeds 40,000 characters
    (warns above 32,000), or any research/topics/*.md exceeds 60,000. docs/history/ and research/archive/
    are uncapped.
Research knowledge-base caps: Jeff approved 2026-11-01 (layout: research/README.md). Structural-only
ARCHITECTURE.md rule and ARCHITECTURE/ISSUES caps: Jeff approved 2026-11-01 (ISSUES.md → Decisions).
"""
from __future__ import annotations

import re
import subprocess
import sys

DOC_LIMIT = 40_000
DOC_PRUNE_AT = 32_000
TOPIC_LIMIT = 60_000
TOPICS_DIR = "research/topics/"
CAPPED_DOCS = {
    "CLAUDE.md": "Prune it (see section 1).",
    "RESEARCH.md": "Prune it (RESEARCH.md → Pruning rules); detail belongs in research/topics/.",
    "ARCHITECTURE.md": "Keep it to the current structure, one line per module; history goes to docs/history/.",
    "ISSUES.md": "Roll Done items and old decision text into docs/history/done-YYYY-MM.md.",
}
STRUCTURAL_DIRS = ("src/", "scripts/", ".github/workflows/")
SCHEMA_FILES = {"config/paper_slots.yml", "config/budget.yml"}
PYPROJECT = "pyproject.toml"


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check)


def is_zero(sha: str) -> bool:
    return set(sha) == {"0"}


def commit_range(local: str, remote: str) -> list[str]:
    known_remote = not is_zero(remote) and git("cat-file", "-e", remote, check=False).returncode == 0
    return [f"{remote}..{local}"] if known_remote else [local, "--not", "--remotes"]


def changes(local: str, remote: str) -> list[tuple[str, str]]:
    """(status letter, path) per file per commit in the pushed range. Renames/copies yield both paths."""
    out = git("log", "--format=", "--name-status", "-M", *commit_range(local, remote)).stdout
    result: list[tuple[str, str]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or not parts[0]:
            continue
        result += [(parts[0][0], p) for p in parts[1:]]
    return result


def changed_files(local: str, remote: str) -> set[str]:
    return {path for _status, path in changes(local, remote)}


def dependency_spec(text: str | None) -> object:
    """The dependency-relevant part of a pyproject.toml (None if missing). Comments/formatting don't count."""
    if text is None:
        return None
    try:
        import tomllib

        data = tomllib.loads(text)
        project = data.get("project", {})
        return (
            sorted(project.get("dependencies", [])),
            {k: sorted(v) for k, v in sorted(project.get("optional-dependencies", {}).items())},
            sorted(data.get("build-system", {}).get("requires", [])),
            project.get("requires-python"),
        )
    except Exception:  # unparseable: fall back to the raw text, so any change counts
        return re.sub(r"\s+", " ", text)


def structural_reasons(change_list: list[tuple[str, str]], dependency_changed: bool) -> list[str]:
    """Why ARCHITECTURE.md must be updated (empty = it needn't be)."""
    reasons: set[str] = set()
    for status, path in change_list:
        if status in "ADRC" and path.startswith(STRUCTURAL_DIRS):
            verb = {"A": "added", "D": "deleted", "R": "renamed", "C": "copied"}[status]
            reasons.add(f"{path} {verb}")
        if path in SCHEMA_FILES:
            reasons.add(f"{path} changed (config schema)")
    if dependency_changed:
        reasons.add(f"{PYPROJECT} dependencies changed")
    return sorted(reasons)


def pyproject_dependencies_changed(local: str, remote: str) -> bool:
    commits = git("log", "--format=%H", *commit_range(local, remote), "--", PYPROJECT).stdout.split()
    for sha in commits:
        after = git("show", f"{sha}:{PYPROJECT}", check=False)
        before = git("show", f"{sha}^:{PYPROJECT}", check=False)
        if dependency_spec(after.stdout if after.returncode == 0 else None) != dependency_spec(
            before.stdout if before.returncode == 0 else None
        ):
            return True
    return False


def topic_files(local: str) -> list[str]:
    out = git("ls-tree", "-r", "--name-only", local, "--", TOPICS_DIR, check=False).stdout
    return sorted(p for p in out.splitlines() if p.startswith(TOPICS_DIR) and p.endswith(".md"))


def check_sizes(sizes: dict[str, int | None]) -> tuple[list[str], list[str]]:
    """Size caps on the pushed tree. `sizes` maps path -> character count (None = file missing)."""
    errors: list[str] = []
    warnings: list[str] = []
    for path, how in CAPPED_DOCS.items():
        if path not in sizes:
            continue  # not checked (callers pass every capped doc; partial dicts are for tests)
        size = sizes[path]
        if size is None:
            errors.append(f"{path} is missing.")
        elif size > DOC_LIMIT:
            errors.append(f"{path} is {size:,} chars (hard limit {DOC_LIMIT:,}). {how}")
        elif size > DOC_PRUNE_AT:
            warnings.append(f"{path} is {size:,} chars; prune before adding more (limit {DOC_LIMIT:,}).")
    for path, size in sorted(sizes.items()):
        if path.startswith(TOPICS_DIR) and size is not None and size > TOPIC_LIMIT:
            errors.append(f"{path} is {size:,} chars (topic limit {TOPIC_LIMIT:,}). Split it (research/README.md).")
    return errors, warnings


def check_ref(local_ref: str, local: str, remote: str) -> list[str]:
    errors: list[str] = []
    change_list = changes(local, remote)
    files = {path for _status, path in change_list}
    if not files:
        return errors  # nothing new to push for this ref

    if "ISSUES.md" not in files:
        errors.append("ISSUES.md was not updated. Log what you did / what changed.")
    deps = PYPROJECT in files and pyproject_dependencies_changed(local, remote)
    reasons = structural_reasons(change_list, deps)
    if reasons and "ARCHITECTURE.md" not in files:
        shown = ", ".join(reasons[:5]) + (" ..." if len(reasons) > 5 else "")
        errors.append(f"Structural change ({shown}) but ARCHITECTURE.md was not updated.")

    sizes: dict[str, int | None] = {}
    for path in (*CAPPED_DOCS, *topic_files(local)):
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
