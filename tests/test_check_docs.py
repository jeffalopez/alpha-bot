"""Pre-push doc gate (scripts/check_docs.py) and the research knowledge-base layout (research/README.md)."""
import importlib.util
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


def test_topic_over_cap_fails_and_other_paths_ignored():
    sizes = _sizes()
    sizes["research/topics/big.md"] = 60_001
    sizes["research/topics/ok.md"] = 60_000
    sizes["research/archive/old.md"] = 500_000  # archive is uncapped
    errors, warnings = check_docs.check_sizes(sizes)
    assert warnings == []
    assert len(errors) == 1 and errors[0].startswith("research/topics/big.md is 60,001 chars")


def test_research_files_count_as_docs():
    assert check_docs.is_doc("RESEARCH.md")
    assert check_docs.is_doc("research/topics/strategy-evidence.md")
    assert check_docs.is_doc("research/archive/x.md")
    assert not check_docs.is_doc("src/alpha_bot/x.py")


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    for name, text in {"CLAUDE.md": "c", "ISSUES.md": "i", "RESEARCH.md": "r"}.items():
        (tmp_path / name).write_text(text)
    (tmp_path / "research" / "topics").mkdir(parents=True)
    (tmp_path / "research" / "topics" / "a.md").write_text("a")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "init")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _push(repo):
    sha = _git(repo, "rev-parse", "HEAD")
    return check_docs.check_ref("refs/heads/x", sha, "0" * 40)


def test_gate_end_to_end_passes_small_files(repo):
    assert _push(repo) == []


def test_gate_end_to_end_blocks_big_research_and_topic(repo, capsys):
    (repo / "RESEARCH.md").write_text("x" * 40_001)
    (repo / "research" / "topics" / "a.md").write_text("y" * 60_001)
    (repo / "ISSUES.md").write_text("i2")
    _git(repo, "commit", "-qam", "grow")
    errors = _push(repo)
    assert any("RESEARCH.md is 40,001 chars" in e for e in errors)
    assert any("research/topics/a.md is 60,001 chars" in e for e in errors)


def test_gate_end_to_end_warns_in_prune_zone(repo, capsys):
    (repo / "RESEARCH.md").write_text("x" * 35_000)
    (repo / "ISSUES.md").write_text("i2")
    _git(repo, "commit", "-qam", "grow")
    assert _push(repo) == []
    assert "RESEARCH.md is 35,000 chars" in capsys.readouterr().err


# --- the real knowledge base -------------------------------------------------------------------------------


def _kb_files():
    return [ROOT / "RESEARCH.md", *sorted((ROOT / "research").rglob("*.md"))]


def test_real_research_files_within_caps():
    assert len((ROOT / "RESEARCH.md").read_text()) <= check_docs.RESEARCH_LIMIT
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


def test_research_links_resolve():
    """Every relative link (and #anchor) in RESEARCH.md and research/**/*.md points at something that exists."""
    broken = []
    cache: dict[Path, set[str]] = {}
    for f in _kb_files():
        for target in re.findall(r"\]\(([^)\s]+)\)", f.read_text()):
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
    assert broken == []
