"""Self-pruning for ISSUES.md (CLAUDE.md §2; Jeff 2026-11-18: "it should be self pruning").

    python3 scripts/prune_issues.py [--file ISSUES.md] [--today YYYY-MM-DD] [--check]

Mechanical, deterministic moves only (judgment calls such as condensing the backlog stay with the session):

1. **Done** section: every dated item older than ``DONE_KEEP_DAYS`` days.
2. **Resolved items** anywhere except Goals: every ``- [x]`` item (with its indented continuation lines).
3. **Decisions made**: every dated item older than ``DECISION_KEEP_DAYS`` days.
4. **Size cap**: if the file is still above ``TARGET_CHARS`` (the doc gate warns at 32,000), the oldest remaining Done
   items go first (any age), then Decisions older than ``DECISION_MIN_DAYS``, oldest first, until it fits. Needs Jeff,
   In Progress, Backlog and Known Bugs are never size-pruned: those need a session's judgment.

Moved text goes verbatim to ``docs/history/done-YYYY-MM.md`` (the month of ``--today``), under one heading per run.
Reference-link definitions (``[h11]: ...``) are never moved: they stay at the end of ISSUES.md. Stdlib only, so
the pre-commit hook can run it with the system python3. ``--check`` prints what would move and exits 1 if anything
would. Idempotent: a second run moves nothing.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path

DONE_KEEP_DAYS = 7
DECISION_KEEP_DAYS = 30
TARGET_CHARS = 31_000
DECISION_MIN_DAYS = 7
DATE_RE = re.compile(r"^- (?:\[[ x]\] )?(?:\*\*)?(\d{4}-\d{2}-\d{2})")
LINKDEF_RE = re.compile(r"^\[[^\]]+\]: \S")


def split_items(body: str) -> list[tuple[bool, str]]:
    """Split a section body into (is_item, text) chunks. An item starts with "- " in column 0 and runs over its
    indented continuation lines; everything else (headings, prose, blank lines) is a non-item chunk."""
    chunks: list[tuple[bool, str]] = []
    cur: list[str] = []
    in_item = False
    for line in body.splitlines(keepends=True):
        starts_item = line.startswith("- ")
        continues = in_item and line.strip() != "" and line[:1] in (" ", "\t")
        if starts_item or not continues:
            if cur:
                chunks.append((in_item, "".join(cur)))
            cur, in_item = [line], starts_item
        else:
            cur.append(line)
    if cur:
        chunks.append((in_item, "".join(cur)))
    return chunks


def item_date(text: str) -> date | None:
    m = DATE_RE.match(text)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def section_kind(heading: str) -> str:
    h = heading.lower()
    if "goals" in h:
        return "goals"
    if "decisions made" in h:
        return "decisions"
    if "done" in h and h.lstrip("# ").startswith("✅"):
        return "done"
    return "other"


def prune(text: str, today: date) -> tuple[str, dict[str, list[str]]]:
    """Return (new ISSUES text, moved items by category)."""
    lines = text.splitlines(keepends=True)
    linkdefs = [ln for ln in lines if LINKDEF_RE.match(ln)]
    body = "".join(ln for ln in lines if not LINKDEF_RE.match(ln)).rstrip("\n") + "\n"
    parts = re.split(r"(?m)^(?=## )", body)
    moved: dict[str, list[str]] = {"done": [], "resolved": [], "decisions": []}
    out: list[str] = []
    for part in parts:
        kind = section_kind(part.splitlines()[0]) if part.startswith("## ") else "preamble"
        if kind in ("goals", "preamble"):
            out.append(part)
            continue
        kept: list[str] = []
        for is_item, chunk in split_items(part):
            if is_item:
                d = item_date(chunk)
                if chunk.startswith("- [x]"):
                    moved["resolved"].append(chunk.rstrip("\n") + "\n")
                    continue
                if kind == "done" and d is not None and d < today - timedelta(days=DONE_KEEP_DAYS):
                    moved["done"].append(chunk.rstrip("\n") + "\n")
                    continue
                if kind == "decisions" and d is not None and d < today - timedelta(days=DECISION_KEEP_DAYS):
                    moved["decisions"].append(chunk.rstrip("\n") + "\n")
                    continue
            kept.append(chunk)
        new = "".join(kept)
        new = re.sub(r"\n{3,}", "\n\n", new)        # removing an item leaves no double gap
        out.append(new)
    new_text = "".join(out).rstrip("\n") + "\n"
    new_text = _size_cap(new_text, today, moved, sum(len(x) for x in linkdefs) + 1)
    if linkdefs:
        new_text += "\n" + "".join(linkdefs)
    return new_text, moved


def _size_cap(text: str, today: date, moved: dict[str, list[str]], extra: int) -> str:
    """Rule 4: oldest Done items, then Decisions older than DECISION_MIN_DAYS, until ≤ TARGET_CHARS."""
    if len(text) + extra <= TARGET_CHARS:
        return text
    cands: list[tuple[int, date, int, str, str]] = []
    for part in re.split(r"(?m)^(?=## )", text):
        if not part.startswith("## "):
            continue
        kind = section_kind(part.splitlines()[0])
        if kind not in ("done", "decisions"):
            continue
        for pos, (is_item, chunk) in enumerate(split_items(part)):
            d = item_date(chunk) if is_item else None
            if d is None:
                continue
            if kind == "done":
                cands.append((0, d, pos, kind, chunk))
            elif d < today - timedelta(days=DECISION_MIN_DAYS):
                cands.append((1, d, -pos, kind, chunk))     # same date: the lower one (older) first
    for _, _, _, kind, chunk in sorted(cands):
        if len(text) + extra <= TARGET_CHARS:
            break
        if chunk in text:
            text = text.replace(chunk, "", 1)
            moved[kind].append(chunk.rstrip("\n") + "\n")
    return re.sub(r"\n{3,}", "\n\n", text)


def history_block(moved: dict[str, list[str]], today: date) -> str:
    titles = {"done": "Done items", "resolved": "Resolved items (checked off)", "decisions": "Decisions"}
    out = [f"\n## Auto-rolled from ISSUES.md on {today} (scripts/prune_issues.py, verbatim)\n"]
    for k, items in moved.items():
        if items:
            out.append(f"\n### {titles[k]}\n\n" + "".join(items))
    return "".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", default="ISSUES.md")
    ap.add_argument("--today", default=None)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    path = Path(a.file)
    today = date.fromisoformat(a.today) if a.today else date.today()
    text = path.read_text(encoding="utf-8")
    new_text, moved = prune(text, today)
    n = sum(len(v) for v in moved.values())
    if n == 0:
        return 0
    summary = ", ".join(f"{len(v)} {k}" for k, v in moved.items() if v)
    if a.check:
        print(f"prune_issues: would move {summary}")
        return 1
    hist = path.parent / "docs" / "history" / f"done-{today:%Y-%m}.md"
    hist.parent.mkdir(parents=True, exist_ok=True)
    prior = hist.read_text(encoding="utf-8") if hist.exists() else \
        f"# Done and decisions, {today:%B %Y} (archived from ISSUES.md)\n\nVerbatim history. Not maintained.\n"
    hist.write_text(prior.rstrip("\n") + "\n" + history_block(moved, today), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
    print(f"prune_issues: moved {summary} to {hist.as_posix()} ({len(text):,} → {len(new_text):,} chars)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
