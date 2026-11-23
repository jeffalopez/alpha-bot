"""The live-trading locks (docs/GO_LIVE.md Part C.5, Part F hook 8). Pure: files + environment, no network.

Every `--live` run (dry or execute) calls `check_locks` FIRST, before any broker object exists. All of these must
pass, each set by a different action, or the run refuses:

- **L1 `LIVE_ENABLED=yes`**: the GitHub repository variable only Jeff sets (GO_LIVE Part A, go-live day step 4).
- **L2 `config/live.json`** on the checked-out commit: valid, ``live_enabled: true``, ``approved_by: "Jeff"``,
  ``active_cap ≤ capital_cap``, an IRA (or the Part A taxable fallback), the growth book ≤ $25,000 (Part B).
- **L2b Jeff's dated approval line** in ISSUES.md → Decisions (or verbatim in ``docs/history/done-*.md``, where the
  pre-commit pruner moves decisions after 30 days), matching the file's date, amount, account type and strategy,
  with no later revocation line. Format (one line; ``APPROVAL_RE``)::

      - <date>: **LIVE TRADING APPROVED (Jeff)**: amount $<cap>; account <roth_ira|traditional_ira|taxable>;
        strategy <name>; cash-only: yes; co-owner consent: <yes|not applicable>; go.

  Revocation: ``- <date>: **LIVE TRADING REVOKED (Jeff)**`` on or after the approval date refuses every run.
- **L3 the live workflow**: ``TRADING_MODE=live`` + ``LIVE_TRADING_APPROVED=yes``, on GitHub Actions, workflow
  ``live-trade``, ref ``refs/heads/main`` (Option B mitigation: no other branch or workflow; never the Mac).
- **L4 the live keys** ``ALPACA_LIVE_API_KEY`` / ``ALPACA_LIVE_SECRET_KEY`` (Jeff pastes them into GitHub).
- **Cap agreement**: ``LIVE_CAPITAL_CAP`` (repo variable) == ``capital_cap`` (file) == the approved amount == the
  CLI ``--capital-cap``. Raising the cap therefore needs all three changed (Part D.5).
- Not a research process (``ALPHA_BOT_RESEARCH_ONLY`` unset).

`LiveAuthorization` can only be built here (module token), and `LiveEngine` accepts a non-paper broker only with
one that matches its config (`LiveAuthorization.problems_for`).
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from alpha_bot.config import LIVE_KEY_ENV, LIVE_SECRET_ENV, LiveSettings, LiveSettingsError, load_live_settings

LIVE_SLOT = "live"                      # LiveConfig.slot of the live run: client ids "L-YYYYMMDD-<tag>-..."
LIVE_WORKFLOW = "live-trade"            # GITHUB_WORKFLOW (= the workflow's `name:`)
LIVE_REF = "refs/heads/main"
ACCOUNT_TYPES = ("roth_ira", "traditional_ira", "taxable")
BOOKS = {"unlevered": 0.25, "growth": 0.55}     # circuit-breaker one-day-loss limit per book kind (Decisions 11-19)
GROWTH_CAP_MAX = 25_000.0               # R7-1 live cap until a new pre-registration (GO_LIVE Part B, 2026-11-18)
CONFIG_PATH = Path("config/live.json")
APPROVAL_RE = re.compile(
    r"^- (?P<date>\d{4}-\d{2}-\d{2}): \*\*LIVE TRADING APPROVED \(Jeff\)\*\*:"
    r" amount \$(?P<amount>\d[\d,]*(?:\.\d{1,2})?);"
    r" account (?P<account>[a-z_]+); strategy (?P<strategy>[A-Za-z0-9_]+); cash-only: yes;"
    r" co-owner consent: (?P<consent>yes|not applicable); go\.\s*$")
REVOKE_RE = re.compile(r"^- (?P<date>\d{4}-\d{2}-\d{2}): \*\*LIVE TRADING REVOKED \(Jeff\)\*\*")
DECISIONS_HEADING = re.compile(r"^## .*Decisions made")
_TOKEN = object()


class LiveLocksFailed(RuntimeError):
    def __init__(self, report: LockReport) -> None:
        super().__init__("live run refused: " + "; ".join(f"{c.name}: {c.detail}" for c in report.failed))
        self.report = report


@dataclass(frozen=True)
class LockCheck:
    name: str
    ok: bool
    detail: str

    def as_dict(self) -> dict:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass(frozen=True)
class LiveFile:
    """`config/live.json`, validated."""
    capital_cap: float
    active_cap: float
    account_type: str
    account_number: str
    approval_date: date
    strategy: str
    paper_slot: str
    book: str
    vehicles: dict[str, str] = field(default_factory=dict)

    @property
    def loss_limit(self) -> float:
        return BOOKS[self.book]


@dataclass(frozen=True)
class LiveAuthorization:
    """Proof that every lock passed for this run. Built only by `check_locks`."""
    file: LiveFile
    settings: LiveSettings = field(repr=False)
    checks: tuple[LockCheck, ...]
    _token: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self._token is not _TOKEN:
            raise RuntimeError("LiveAuthorization can only be created by live_locks.check_locks")

    def problems_for(self, cfg: Any) -> list[str]:
        """Why `cfg` (a LiveConfig) is not the run these locks approved ([] = it is)."""
        f, out = self.file, []
        if cfg.slot != LIVE_SLOT:
            out.append(f"slot must be {LIVE_SLOT!r} (client ids 'L-'), got {cfg.slot!r}")
        if cfg.strategy != f.strategy:
            out.append(f"strategy {cfg.strategy!r} is not the approved {f.strategy!r}")
        if cfg.capital_cap is None or not math.isclose(cfg.capital_cap, f.active_cap, abs_tol=1e-9):
            out.append(f"capital_cap {cfg.capital_cap} must equal active_cap {f.active_cap}")
        if cfg.expected_account != f.account_number:
            out.append("expected_account must be the approved account number")
        if cfg.order_policy.mode != "collar":
            out.append("live orders must be collared limit orders (order_policy collar)")
        if cfg.light_off_rebalance:
            out.append("live runs check every session (light_off_rebalance must be False)")
        if getattr(cfg, "assume_cash_buying_power", False):
            out.append("assume_cash_buying_power is a paper dry-run emulation")
        return out


@dataclass(frozen=True)
class LockReport:
    checks: tuple[LockCheck, ...]
    authorization: LiveAuthorization | None

    @property
    def ok(self) -> bool:
        return self.authorization is not None and all(c.ok for c in self.checks)

    @property
    def failed(self) -> list[LockCheck]:
        return [c for c in self.checks if not c.ok]

    def as_dict(self) -> dict:
        return {"ok": self.ok, "checks": [c.as_dict() for c in self.checks]}


# ---------------------------------------------------------------------- pieces (pure)
def _money(x: Any, what: str) -> float:
    if isinstance(x, bool) or not isinstance(x, int | float) or not math.isfinite(float(x)) or float(x) <= 0:
        raise ValueError(f"{what} must be a positive number, got {x!r}")
    return float(x)


def parse_live_file(doc: Any, today: date) -> LiveFile:
    """Validate the `config/live.json` document (ValueError with the reason)."""
    if not isinstance(doc, dict):
        raise ValueError("config/live.json must be a JSON object")
    if doc.get("live_enabled") is not True:
        raise ValueError("live_enabled is not true")
    if doc.get("approved_by") != "Jeff":
        raise ValueError("approved_by must be 'Jeff'")
    cap = _money(doc.get("capital_cap"), "capital_cap")
    active = _money(doc.get("active_cap", cap), "active_cap")
    if active > cap:
        raise ValueError(f"active_cap {active} > capital_cap {cap} (Claude may only lower it)")
    acct = doc.get("account_type")
    if acct not in ACCOUNT_TYPES:
        raise ValueError(f"account_type must be one of {ACCOUNT_TYPES}, got {acct!r}")
    num = doc.get("account_number")
    if not isinstance(num, str) or not num.strip():
        raise ValueError("account_number (the live account's number, pinned) is required")
    try:
        when = date.fromisoformat(str(doc.get("approval_date")))
    except ValueError:
        raise ValueError(f"approval_date must be YYYY-MM-DD, got {doc.get('approval_date')!r}") from None
    if when > today:
        raise ValueError(f"approval_date {when} is in the future")
    strat, slot, book = doc.get("strategy"), doc.get("paper_slot"), doc.get("book")
    if not isinstance(strat, str) or not strat:
        raise ValueError("strategy is required")
    if not isinstance(slot, str) or not slot:
        raise ValueError("paper_slot (the paper shadow slot whose spec live copies) is required")
    if book not in BOOKS:
        raise ValueError(f"book must be one of {sorted(BOOKS)}, got {book!r}")
    if book == "growth" and cap > GROWTH_CAP_MAX:
        raise ValueError(f"the growth book's live cap is ≤ ${GROWTH_CAP_MAX:,.0f} until a new pre-registration")
    veh = doc.get("vehicles") or {}
    if not isinstance(veh, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in veh.items()):
        raise ValueError("vehicles must be a {signal: traded} map of strings")
    return LiveFile(cap, active, acct, num.strip(), when, strat, slot, book, dict(veh))


def _decision_lines(issues_text: str) -> list[str]:
    """Lines of the ISSUES.md 'Decisions made' section only."""
    out, inside = [], False
    for line in issues_text.splitlines():
        if line.startswith("## "):
            inside = bool(DECISIONS_HEADING.match(line))
            continue
        if inside:
            out.append(line)
    return out


def approval_lines(issues_text: str, history_texts: list[str] = ()) -> list[dict]:
    """Every approval line: ISSUES.md Decisions + the archived history files (moved there verbatim)."""
    lines = _decision_lines(issues_text) + [x for t in history_texts for x in t.splitlines()]
    out = []
    for line in lines:
        m = APPROVAL_RE.match(line)
        if m:
            out.append({"date": date.fromisoformat(m["date"]), "amount": float(m["amount"].replace(",", "")),
                        "account": m["account"], "strategy": m["strategy"], "consent": m["consent"]})
    return out


def revocations(issues_text: str, history_texts: list[str] = ()) -> list[date]:
    lines = _decision_lines(issues_text) + [x for t in history_texts for x in t.splitlines()]
    return [date.fromisoformat(m["date"]) for m in (REVOKE_RE.match(x) for x in lines) if m]


def approval_problem(f: LiveFile, issues_text: str, history_texts: list[str] = ()) -> str | None:
    """None when exactly one approval line matches the file (date, amount, account, strategy), not revoked."""
    same_day = [a for a in approval_lines(issues_text, history_texts) if a["date"] == f.approval_date]
    if not same_day:
        return f"no approval line dated {f.approval_date} in ISSUES.md Decisions (or docs/history)"
    match = [a for a in same_day if math.isclose(a["amount"], f.capital_cap, abs_tol=0.005)
             and a["account"] == f.account_type and a["strategy"] == f.strategy]
    if len({(a["amount"], a["account"], a["strategy"]) for a in same_day}) > 1:
        return f"conflicting approval lines dated {f.approval_date}"
    if not match:
        a = same_day[0]
        return (f"approval line {f.approval_date} says ${a['amount']:,.2f} / {a['account']} / {a['strategy']}, "
                f"config/live.json says ${f.capital_cap:,.2f} / {f.account_type} / {f.strategy}")
    rev = [d for d in revocations(issues_text, history_texts) if d >= f.approval_date]
    if rev:
        return f"live trading revoked on {max(rev)}"
    return None


def _yes(env: dict[str, str], name: str) -> bool:
    return env.get(name, "").strip().lower() == "yes"


# ---------------------------------------------------------------------- the check
def check_locks(env: dict[str, str], repo: Path | str, today: date, cli_cap: float | None,
                cli_strategy: str | None = None) -> LockReport:
    """Evaluate every lock. Never raises for a failed lock: the report says which failed."""
    repo = Path(repo)
    checks: list[LockCheck] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append(LockCheck(name, bool(ok), detail))

    add("L1 LIVE_ENABLED", _yes(env, "LIVE_ENABLED"),
        "repo variable LIVE_ENABLED=yes" if _yes(env, "LIVE_ENABLED") else "LIVE_ENABLED is not 'yes' (Jeff's switch)")

    lf: LiveFile | None = None
    p = repo / CONFIG_PATH
    try:
        lf = parse_live_file(json.loads(p.read_text()), today)
        add("L2 config/live.json", True, f"cap ${lf.capital_cap:,.2f} (active ${lf.active_cap:,.2f}), "
                                         f"{lf.account_type}, {lf.strategy}, approved {lf.approval_date}")
    except FileNotFoundError:
        add("L2 config/live.json", False, "config/live.json does not exist")
    except (ValueError, OSError) as e:
        add("L2 config/live.json", False, f"invalid: {e}")

    if lf is None:
        add("L2b approval line", False, "no valid config/live.json to match")
    else:
        try:
            issues = (repo / "ISSUES.md").read_text()
        except OSError as e:
            issues = ""
            add("L2b approval line", False, f"ISSUES.md unreadable: {e}")
        else:
            hist = [h.read_text(errors="ignore") for h in sorted((repo / "docs" / "history").glob("done-*.md"))]
            why = approval_problem(lf, issues, hist)
            add("L2b approval line", why is None, why or f"Jeff's approval line {lf.approval_date} matches")

    mode_ok = env.get("TRADING_MODE", "").strip().lower() == "live" and _yes(env, "LIVE_TRADING_APPROVED")
    wf = (env.get("GITHUB_ACTIONS") == "true" and env.get("GITHUB_WORKFLOW") == LIVE_WORKFLOW
          and env.get("GITHUB_REF") == LIVE_REF)
    add("L3 live workflow", mode_ok and wf,
        "TRADING_MODE=live, LIVE_TRADING_APPROVED=yes, live-trade on main" if mode_ok and wf else
        ("needs TRADING_MODE=live and LIVE_TRADING_APPROVED=yes" if not mode_ok else
         f"must run in GitHub Actions workflow {LIVE_WORKFLOW!r} on {LIVE_REF} (got workflow="
         f"{env.get('GITHUB_WORKFLOW')!r}, ref={env.get('GITHUB_REF')!r}); never on the Mac or another branch"))

    keys = bool(env.get(LIVE_KEY_ENV, "").strip()) and bool(env.get(LIVE_SECRET_ENV, "").strip())
    add("L4 live keys", keys,
        "both live key secrets present" if keys else f"{LIVE_KEY_ENV} / {LIVE_SECRET_ENV} missing")

    settings: LiveSettings | None = None
    try:
        settings = load_live_settings(env)
    except (LiveSettingsError, RuntimeError) as e:
        add("live settings", False, str(e))
    caps = {"LIVE_CAPITAL_CAP": settings.capital_cap if settings else None,
            "config capital_cap": lf.capital_cap if lf else None, "--capital-cap": cli_cap}
    vals = [v for v in caps.values() if v is not None]
    cap_ok = len(vals) == 3 and all(math.isclose(v, vals[0], abs_tol=0.005) for v in vals)
    add("cap agreement", cap_ok, "LIVE_CAPITAL_CAP = capital_cap = --capital-cap" if cap_ok else
        "caps disagree or are missing: " + ", ".join(f"{k}={v}" for k, v in caps.items()))
    if cli_strategy is not None and lf is not None and cli_strategy != lf.strategy:
        add("strategy", False, f"--strategy {cli_strategy!r} is not the approved {lf.strategy!r}")
    research = env.get("ALPHA_BOT_RESEARCH_ONLY", "").strip().lower() not in ("", "0", "false", "no")
    add("not research", not research, "research-only process" if research else "trading process")

    auth = None
    if all(c.ok for c in checks) and lf is not None and settings is not None:
        auth = LiveAuthorization(lf, settings, tuple(checks), _TOKEN)
    return LockReport(tuple(checks), auth)
