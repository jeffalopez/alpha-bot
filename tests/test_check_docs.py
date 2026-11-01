"""Pre-push doc gate (scripts/check_docs.py, CLAUDE.md §2) and the research knowledge-base layout."""
import importlib.util
import io
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("check_docs", ROOT / "scripts" / "check_docs.py")
check_docs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_docs)


def _sizes(**over):
    base = {"CLAUDE.md": 8_000, "RESEARCH.md": 20_000, "research/topics/a.md": 10_000}
    base.update({k.replace("__", "/").replace("_md", ".md"): v for k, v in over.items()})
    return base


# --- size caps (unit) ---------------------------------------------------------------------------------------


def test_sizes_ok():
    assert check_docs.check_sizes(_sizes()) == ([], [])


def test_research_over_hard_cap_fails():
    errors, _ = check_docs.check_sizes(_sizes(RESEARCH_md=40_001))
    assert len(errors) == 1 and "RESEARCH.md is 40,001 chars" in errors[0]


def test_research_at_cap_passes_and_warns():
    errors, warnings = check_docs.check_sizes(_sizes(RESEARCH_md=40_000))
    assert errors == []
    assert len(warnings) == 1 and "RESEARCH.md" in warnings[0]


def test_research_prune_zone_warns_only():
    errors, warnings = check_docs.check_sizes(_sizes(RESEARCH_md=32_001))
    assert errors == [] and len(warnings) == 1
    assert check_docs.check_sizes(_sizes(RESEARCH_md=32_000)) == ([], [])


def test_research_missing_fails():
    sizes = _sizes()
    sizes["RESEARCH.md"] = None
    errors, _ = check_docs.check_sizes(sizes)
    assert errors == ["RESEARCH.md is missing."]


def test_claude_cap_unchanged():
    errors, _ = check_docs.check_sizes(_sizes(CLAUDE_md=40_001))
    assert len(errors) == 1 and errors[0].startswith("CLAUDE.md is 40,001 chars")
    errors, warnings = check_docs.check_sizes(_sizes(CLAUDE_md=33_000))
    assert errors == [] and "CLAUDE.md" in warnings[0]


def test_architecture_and_issues_capped_like_claude():
    for name in ("ARCHITECTURE.md", "ISSUES.md"):
        sizes = _sizes()
        sizes[name] = 40_001
        errors, _ = check_docs.check_sizes(sizes)
        assert len(errors) == 1 and errors[0].startswith(f"{name} is 40,001 chars"), name
        sizes[name] = 40_000
        errors, warnings = check_docs.check_sizes(sizes)
        assert errors == [] and len(warnings) == 1 and name in warnings[0]
        sizes[name] = 32_000
        assert check_docs.check_sizes(sizes) == ([], [])
        sizes[name] = None
        assert check_docs.check_sizes(sizes)[0] == [f"{name} is missing."]


def test_every_capped_doc_is_checked():
    assert set(check_docs.CAPPED_DOCS) == {"CLAUDE.md", "RESEARCH.md", "ARCHITECTURE.md", "ISSUES.md"}
    assert check_docs.DOC_LIMIT == 40_000 and check_docs.DOC_PRUNE_AT == 32_000 and check_docs.TOPIC_LIMIT == 60_000


def test_topic_over_cap_fails_and_other_paths_ignored():
    sizes = _sizes()
    sizes["research/topics/big.md"] = 60_001
    sizes["research/topics/ok.md"] = 60_000
    sizes["research/archive/old.md"] = 500_000  # archive is uncapped
    sizes["docs/history/done-2026-10.md"] = 500_000  # history is uncapped
    errors, warnings = check_docs.check_sizes(sizes)
    assert warnings == []
    assert len(errors) == 1 and errors[0].startswith("research/topics/big.md is 60,001 chars")


# --- structural-change rule (unit) --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "change,structural",
    [
        (("A", "src/alpha_bot/new.py"), True),
        (("D", "scripts/old.py"), True),
        (("R", ".github/workflows/x.yml"), True),
        (("C", "src/alpha_bot/copy.py"), True),
        (("M", "src/alpha_bot/x.py"), False),
        (("M", "scripts/s.py"), False),
        (("M", ".github/workflows/x.yml"), False),
        (("A", "tests/test_new.py"), False),
        (("A", "research/topics/new.md"), False),
        (("A", "docs/history/x.md"), False),
        (("M", "config/paper_slots.yml"), True),
        (("M", "config/budget.yml"), True),
        (("A", "config/other.yml"), False),
        (("M", "pyproject.toml"), False),
    ],
)
def test_structural_reasons(change, structural):
    assert bool(check_docs.structural_reasons([change], dependency_changed=False)) is structural


def test_dependency_change_is_structural():
    assert check_docs.structural_reasons([], dependency_changed=True) == ["pyproject.toml dependencies changed"]


def test_dependency_spec_ignores_formatting_and_other_keys():
    a = '[project]\nname = "x"\nversion = "0.1"\ndependencies = ["a>=1", "b"]\n'
    b = '[project]\nname = "x"  # comment\nversion = "0.2"\ndependencies = [\n  "b",\n  "a>=1",\n]\n'
    c = '[project]\nname = "x"\nversion = "0.1"\ndependencies = ["a>=2", "b"]\n'
    d = a + '[project.optional-dependencies]\ndev = ["pytest"]\n'
    assert check_docs.dependency_spec(a) == check_docs.dependency_spec(b)
    assert check_docs.dependency_spec(a) != check_docs.dependency_spec(c)
    assert check_docs.dependency_spec(a) != check_docs.dependency_spec(d)
    assert check_docs.dependency_spec(None) is None


# --- end to end on a temp git repo --------------------------------------------------------------------------


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


PYPROJECT = '[project]\nname = "x"\nversion = "0.1"\ndependencies = ["pandas>=2"]\n'


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    files = {
        "CLAUDE.md": "c", "ISSUES.md": "i", "RESEARCH.md": "r", "ARCHITECTURE.md": "a", "README.md": "readme",
        "research/topics/a.md": "a", "src/alpha_bot/x.py": "x = 1\n", "scripts/s.py": "s = 1\n",
        ".github/workflows/w.yml": "on: push\n", "config/paper_slots.yml": "slots: {}\n",
        "config/budget.yml": "jobs: {}\n", "config/other.yml": "k: 1\n", "pyproject.toml": PYPROJECT,
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "init")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _push(repo, base=None):
    """Gate result for pushing HEAD; `base` = the remote's sha (None = a new branch, every commit counts)."""
    sha = _git(repo, "rev-parse", "HEAD")
    return check_docs.check_ref("refs/heads/x", sha, base or "0" * 40)


def _commit(repo, writes=(), *, git_ops=(), msg="change"):
    """Write {path: text}, run extra git commands (e.g. ("mv", a, b)), commit. Returns the parent sha."""
    base = _git(repo, "rev-parse", "HEAD")
    for path, text in dict(writes).items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    for op in git_ops:
        _git(repo, *op)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)
    return base


def _arch_errors(errors):
    return [e for e in errors if "ARCHITECTURE.md was not updated" in e]


def test_gate_end_to_end_passes_small_files(repo):
    assert _push(repo) == []


def test_gate_requires_issues_every_push(repo):
    base = _commit(repo, {"README.md": "readme 2"})
    errors = _push(repo, base)
    assert len(errors) == 1 and "ISSUES.md was not updated" in errors[0]
    base = _commit(repo, {"research/topics/a.md": "a2", "ARCHITECTURE.md": "a2"})
    assert any("ISSUES.md was not updated" in e for e in _push(repo, base))


def test_editing_existing_code_does_not_need_architecture(repo):
    base = _commit(repo, {"src/alpha_bot/x.py": "x = 2\n", "scripts/s.py": "s = 2\n",
                          ".github/workflows/w.yml": "on: [push]\n", "config/other.yml": "k: 2\n",
                          "ISSUES.md": "i2"})
    assert _push(repo, base) == []


@pytest.mark.parametrize(
    "writes,git_ops,expect",
    [
        ({"src/alpha_bot/new.py": "n = 1\n"}, (), "src/alpha_bot/new.py added"),
        ({}, (("rm", "-q", "scripts/s.py"),), "scripts/s.py deleted"),
        ({}, (("mv", ".github/workflows/w.yml", ".github/workflows/w2.yml"),), "renamed"),
        ({"config/paper_slots.yml": "slots: {a: 1}\n"}, (), "config/paper_slots.yml changed"),
        ({"config/budget.yml": "jobs: {a: 1}\n"}, (), "config/budget.yml changed"),
        ({"pyproject.toml": PYPROJECT.replace('"pandas>=2"', '"pandas>=2", "scipy"')}, (), "dependencies changed"),
    ],
)
def test_structural_change_needs_architecture(repo, writes, git_ops, expect):
    base = _commit(repo, {**writes, "ISSUES.md": "i2"}, git_ops=git_ops)
    errors = _arch_errors(_push(repo, base))
    assert len(errors) == 1 and expect in errors[0]
    # The same change together with an ARCHITECTURE.md update passes.
    _git(repo, "reset", "-q", "--hard", base)
    base = _commit(repo, {**writes, "ISSUES.md": "i2", "ARCHITECTURE.md": "a2"}, git_ops=git_ops)
    assert _push(repo, base) == []


def test_pyproject_non_dependency_edit_is_not_structural(repo):
    text = PYPROJECT.replace('version = "0.1"', 'version = "0.2"  # bump') + "\n[tool.ruff]\nline-length = 99\n"
    base = _commit(repo, {"pyproject.toml": text, "ISSUES.md": "i2"})
    assert _push(repo, base) == []


def test_structural_change_in_an_earlier_commit_of_the_push_counts(repo):
    base = _commit(repo, {"src/alpha_bot/new.py": "n = 1\n"})
    _commit(repo, {"src/alpha_bot/new.py": "n = 2\n", "ISSUES.md": "i2"})
    assert len(_arch_errors(_push(repo, base))) == 1


def test_new_branch_counts_every_unpushed_commit(repo):
    # No remotes in the temp repo, so the init commit (which adds src/ files and ARCHITECTURE.md) is in the push.
    _commit(repo, {"ISSUES.md": "i2"})
    head = _git(repo, "rev-parse", "HEAD")
    assert check_docs.structural_reasons(check_docs.changes(head, "0" * 40), False)
    assert _push(repo) == []


def test_gate_end_to_end_blocks_big_docs(repo):
    base = _commit(repo, {"RESEARCH.md": "x" * 40_001, "research/topics/a.md": "y" * 60_001,
                          "ARCHITECTURE.md": "z" * 40_001, "ISSUES.md": "w" * 40_001,
                          "docs/history/done-2026-10.md": "h" * 200_000})
    errors = _push(repo, base)
    for msg in ("RESEARCH.md is 40,001 chars", "research/topics/a.md is 60,001 chars",
                "ARCHITECTURE.md is 40,001 chars", "ISSUES.md is 40,001 chars"):
        assert any(msg in e for e in errors), msg
    assert len(errors) == 4  # docs/history/ is uncapped


def test_gate_end_to_end_warns_in_prune_zone(repo, capsys):
    base = _commit(repo, {"RESEARCH.md": "x" * 35_000, "ISSUES.md": "i" * 33_000})
    assert _push(repo, base) == []
    err = capsys.readouterr().err
    assert "RESEARCH.md is 35,000 chars" in err and "ISSUES.md is 33,000 chars" in err


def test_gate_main_reads_stdin(repo, monkeypatch, capsys):
    base = _commit(repo, {"src/alpha_bot/new.py": "n = 1\n"})
    head = _git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr("sys.stdin", io.StringIO(f"refs/heads/x {head} refs/heads/x {base}\n"))
    assert check_docs.main() == 1
    err = capsys.readouterr().err
    assert "ISSUES.md was not updated" in err and "ARCHITECTURE.md was not updated" in err


# --- the real docs and knowledge base -----------------------------------------------------------------------


def _kb_files():
    return [ROOT / "RESEARCH.md", *sorted((ROOT / "research").rglob("*.md"))]


def test_real_capped_docs_within_caps():
    for name in check_docs.CAPPED_DOCS:
        assert len((ROOT / name).read_text()) <= check_docs.DOC_LIMIT, name
    for p in (ROOT / "research" / "topics").glob("*.md"):
        assert len(p.read_text()) <= check_docs.TOPIC_LIMIT, p.name


def test_topic_files_have_header_block():
    for p in (ROOT / "research" / "topics").glob("*.md"):
        head = p.read_text()[:2000]
        for field in ("Last reviewed:", "Re-verify by:", "Grade summary:", "Related slots:"):
            assert field in head, f"{p.name} lacks {field}"


def _anchor(heading: str) -> str:
    t = re.sub(r"^#+\s*", "", heading).strip().lower()
    return re.sub(r"[^\w\- ]", "", t).replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    out, in_code = set(), False
    for ln in path.read_text().split("\n"):
        if ln.startswith("```"):
            in_code = not in_code
        elif not in_code and re.match(r"^#{1,6} ", ln):
            out.add(_anchor(ln))
    return out


def _broken_links(files, header_only=()):
    """Broken relative links. For files in `header_only`, only the leading blockquote is checked (the rest is
    archived text kept verbatim, whose relative links pointed from its original location)."""
    broken = []
    cache: dict[Path, set[str]] = {}
    for f in files:
        text = f.read_text()
        if f in header_only:
            lines = text.split("\n")
            text = "\n".join(ln for ln in lines[: next((i for i, ln in enumerate(lines) if ln.startswith("## ")),
                                                      len(lines))] if ln.startswith(">"))
        targets = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r"^\[[^\]]+\]:\s*(\S+)", text, flags=re.M)
        for target in targets:
            if re.match(r"^[a-z]+:", target):
                continue  # http(s), mailto
            path, _, frag = target.partition("#")
            dest = (f.parent / path).resolve() if path else f
            if not dest.exists():
                broken.append(f"{f.relative_to(ROOT)} -> {target}")
                continue
            if frag and dest.suffix == ".md":
                anchors = cache.setdefault(dest, _anchors(dest))
                if frag not in anchors:
                    broken.append(f"{f.relative_to(ROOT)} -> {target} (no anchor)")
    return broken


def test_research_links_resolve():
    """Every relative link (and #anchor) in RESEARCH.md and research/**/*.md points at something that exists."""
    assert _broken_links(_kb_files()) == []


def test_core_doc_and_history_links_resolve():
    """Same for ISSUES.md, ARCHITECTURE.md, CLAUDE.md and the docs/history/ headers (inline and reference links)."""
    history = sorted((ROOT / "docs" / "history").glob("*.md"))
    files = [*(ROOT / n for n in ("ISSUES.md", "ARCHITECTURE.md", "CLAUDE.md")), *history]
    assert _broken_links(files, header_only=set(history)) == []
