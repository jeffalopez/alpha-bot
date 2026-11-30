"""ARCHITECTURE.md (the map) and docs/architecture/ (its detail files) match the code.

Every module has a row in both the map and `docs/architecture/modules.md`; every script and workflow is listed in
the map or a detail file; every path any of them names exists."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "alpha_bot"
DOC = ROOT / "ARCHITECTURE.md"
DETAIL_DIR = ROOT / "docs" / "architecture"
MODULE_DETAIL = DETAIL_DIR / "modules.md"

# Paths that live on the `paper-reports` branch or on the machine at run time, not in the repo tree.
RUNTIME_PREFIXES = (
    "state/", "alerts/", "health/", "health.json", "ops/budget.json",
    "ops/dispatched/", "reports/virtual/", "fill_realism.csv", "trips.csv", "runs.log", "rejected/",
)
FILE_SUFFIXES = (".py", ".md", ".yml", ".yaml", ".sh", ".toml", ".json", ".csv", ".plist")


def _doc() -> str:
    return DOC.read_text()


def _all_docs() -> str:
    """The map plus every detail file under docs/architecture/."""
    return "\n".join([_doc(), *(p.read_text() for p in sorted(DETAIL_DIR.glob("*.md")))])


def _is_trivial_init(path: Path) -> bool:
    """An `__init__.py` with nothing but (at most) a docstring is a package marker, not a module."""
    if path.name != "__init__.py":
        return False
    body = ast.parse(path.read_text()).body
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
        body = body[1:]
    return not body


def _modules() -> list[str]:
    return sorted(
        p.relative_to(PKG).as_posix() for p in PKG.rglob("*.py") if not _is_trivial_init(p)
    )


def _mentioned_paths(text: str) -> list[str]:
    out = []
    for tok in re.findall(r"`([^`\n]+)`", text):
        if re.search(r"[\s<>{}*~$|=]", tok) or tok.startswith(("http", "-", "/")):
            continue  # commands, placeholders, globs, home-relative and env assignments
        if "/" not in tok and not tok.endswith(FILE_SUFFIXES):
            continue  # identifiers like `RiskManager`
        if not re.fullmatch(r"[\w.\-/]+", tok) or tok.startswith(RUNTIME_PREFIXES):
            continue
        out.append(tok)
    return out


def _exists(tok: str) -> bool:
    rel = tok.rstrip("/")
    return any((base / rel).exists() for base in (ROOT, PKG))


def test_every_src_module_is_listed():
    for doc in (DOC, MODULE_DETAIL):
        text = doc.read_text()
        missing = [m for m in _modules() if f"`{m}`" not in text]
        assert missing == [], f"add these modules to {doc.relative_to(ROOT)}: {missing}"


def test_every_listed_path_exists():
    missing = sorted({t for t in _mentioned_paths(_all_docs()) if not _exists(t)})
    assert missing == [], f"ARCHITECTURE.md or docs/architecture/ names paths that don't exist: {missing}"


def test_every_script_and_workflow_is_listed():
    text = _all_docs()
    names = [f"scripts/{p.name}" for p in (ROOT / "scripts").iterdir() if p.suffix in (".py", ".sh")]
    names += [f".github/workflows/{p.name}" for p in (ROOT / ".github" / "workflows").glob("*.yml")]
    missing = sorted(n for n in names if f"`{n}`" not in text)
    assert missing == [], f"add these to docs/architecture/tooling.md (or ARCHITECTURE.md): {missing}"


def test_path_extraction_rules():
    sample = "`data/live.py` `RiskManager` `state/<slot>/x` `python -m a` `config/budget.yml` `health.json` `a.md`"
    assert _mentioned_paths(sample) == ["data/live.py", "config/budget.yml", "a.md"]
    assert _exists("data/live.py") and _exists("config/budget.yml") and not _exists("data/nope.py")


def test_no_change_log_section():
    assert not re.search(r"^## Change log", _doc(), flags=re.M), "git history is the changelog (docs/history/)"
