"""Self-pruning ISSUES.md (scripts/prune_issues.py, .githooks/pre-commit)."""
import importlib.util
import re
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("prune_issues", ROOT / "scripts" / "prune_issues.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

TODAY = date(2026, 11, 18)
DOC = """# Issues & Goals

## 🎯 Goals

- [x] goal items are never moved

## 📌 Decisions made

- 2026-11-17: recent decision stays.
- 2026-10-01: **old decision** goes,
  with its continuation line.

Newest first, one line each; see [full][d11].

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] open question stays
- [x] **answered question** goes
      including this line.

## 📋 Backlog

### Sub

- [ ] open item stays
- [x] finished backlog item goes

## ✅ Done (since the last monthly roll-over)

Prose stays.

- 2026-11-17: fresh done stays.
- 2026-11-02: **old done** goes
  and its tail.

[d11]: ./docs/history/done-2026-11.md#decisions-full-text
"""


def test_prune_moves_only_the_mechanical_items():
    new, moved = P.prune(DOC, TODAY)
    assert [m.splitlines()[0] for m in moved["decisions"]] == ["- 2026-10-01: **old decision** goes,"]
    assert len(moved["resolved"]) == 2 and len(moved["done"]) == 1
    for gone in ("old decision", "continuation line", "answered question", "including this line",
                 "finished backlog", "old done", "and its tail"):
        assert gone not in new, gone
    for stays in ("goal items are never moved", "recent decision stays", "open question stays",
                  "open item stays", "fresh done stays", "Prose stays.", "### Sub", "see [full][d11]"):
        assert stays in new, stays
    assert new.rstrip().endswith("[d11]: ./docs/history/done-2026-11.md#decisions-full-text")
    assert "\n\n\n" not in new


def test_prune_is_idempotent():
    once, _ = P.prune(DOC, TODAY)
    twice, moved = P.prune(once, TODAY)
    assert twice == once and not any(moved.values())


def test_link_definitions_are_kept_even_mid_file():
    doc = DOC.replace("## 📋 Backlog", "[h11]: ./docs/history/done-2026-11.md\n\n## 📋 Backlog")
    new, _ = P.prune(doc, TODAY)
    assert set(new.rstrip().splitlines()[-2:]) == {"[d11]: ./docs/history/done-2026-11.md#decisions-full-text",
                                                   "[h11]: ./docs/history/done-2026-11.md"}


def test_main_writes_history_and_check_mode(tmp_path):
    f = tmp_path / "ISSUES.md"
    f.write_text(DOC)
    assert P.main(["--file", str(f), "--today", "2026-11-18", "--check"]) == 1
    assert f.read_text() == DOC                                    # --check changes nothing
    assert P.main(["--file", str(f), "--today", "2026-11-18"]) == 0
    hist = (tmp_path / "docs" / "history" / "done-2026-11.md").read_text()
    assert "Auto-rolled from ISSUES.md on 2026-11-18" in hist and "old decision" in hist and "old done" in hist
    assert P.main(["--file", str(f), "--today", "2026-11-18", "--check"]) == 0


def test_repo_issues_file_keeps_its_link_definitions():
    text = (ROOT / "ISSUES.md").read_text()
    used = {m for m in re.findall(r"\]\[([a-z0-9]+)\]", text)}
    defined = {m for m in re.findall(r"(?m)^\[([a-z0-9]+)\]: ", text)}
    assert used <= defined, sorted(used - defined)


def test_pre_commit_hook_prunes_a_staged_issues_file(tmp_path):
    repo = tmp_path / "r"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "prune_issues.py").write_text((ROOT / "scripts" / "prune_issues.py").read_text())
    hook = ROOT / ".githooks" / "pre-commit"

    def git(*a):
        return subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (repo / "ISSUES.md").write_text(DOC.replace("2026-11-17", str(date.today())))
    git("add", "ISSUES.md")
    subprocess.run(["sh", str(hook)], cwd=repo, check=True)
    staged = git("diff", "--cached", "--name-only").stdout.split()
    assert "ISSUES.md" in staged and any(s.startswith("docs/history/done-") for s in staged)
    assert "answered question" not in (repo / "ISSUES.md").read_text()


def test_size_cap_rolls_oldest_done_then_old_decisions_never_open_items(monkeypatch):
    monkeypatch.setattr(P, "TARGET_CHARS", 900)
    filler = "x" * 120
    done = "".join(f"- 2026-11-{d:02d}: done {d} {filler}\n" for d in (17, 16, 15))
    doc = DOC.replace("- 2026-11-17: fresh done stays.\n", done) + ""
    doc = doc.replace("- [ ] open question stays", f"- [ ] open question stays {filler}")
    new, moved = P.prune(doc, TODAY)
    assert len(new) <= 900, len(new)
    gone = [m.split(":")[0] for m in moved["done"]]
    assert gone[:2] == ["- 2026-11-02", "- 2026-11-15"]                  # age rule first, then oldest by date
    assert "open question stays" in new and "open item stays" in new     # never size-pruned
    assert "recent decision stays" in new                                # < 7 days old: kept


def test_pre_commit_hook_skips_score_routine_branches(tmp_path):
    repo = tmp_path / "r"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "prune_issues.py").write_text((ROOT / "scripts" / "prune_issues.py").read_text())

    def git(*a):
        return subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("checkout", "-q", "-b", "research/ai-scores-2026-11-30")
    (repo / "ISSUES.md").write_text(DOC.replace("2026-11-17", str(date.today())))
    git("add", "ISSUES.md")
    subprocess.run(["sh", str(ROOT / ".githooks" / "pre-commit")], cwd=repo, check=True)
    assert "answered question" in (repo / "ISSUES.md").read_text()          # untouched on a score branch
    assert not (repo / "docs").exists()
