"""The live-trading locks (docs/GO_LIVE.md Part C.5, Part F hook 8). Pure: files + environment, no network.

Every `--live` run (dry or execute) calls `check_locks` FIRST, before any broker object exists. All of these must
pass, each set by a different action, or the run refuses:

- **L1 `LIVE_ENABLED=yes`**: the GitHub repository variable only Jeff sets (GO_LIVE Part A, go-live day step 4).
- **L2 `config/live.json`** on the checked-out commit: valid, ``live_enabled: true``, ``approved_by: "Jeff"``,
  ``active_cap ≤ capital_cap``, an IRA (or the Part A taxable fallback), the growth book ≤ $25,000 (Part B);
  optional ``keep_positions: {SYMBOL: shares}``, the owner's holdings the engine never trades (audit 2 N1:
  `live_mode.KeptHoldings`; without it the first live run refuses an account that holds anything).
- **L2b Jeff's dated approval line** in ISSUES.md → Decisions (or verbatim under a Decisions heading of
  ``docs/history/done-*.md``, where the pre-commit pruner moves decisions after 30 days), matching the file's date,
  amount, account type and strategy,
  with no later revocation line. Format (one line; ``APPROVAL_RE``)::

      - <date>: **LIVE TRADING APPROVED (Jeff)**: amount $<cap>; account <roth_ira|traditional_ira|taxable>;
        strategy <name>; cash-only: yes; co-owner consent: <yes|not applicable>; go.

  Revocation: ``- <date>: **LIVE TRADING REVOKED (Jeff)**`` on or after the approval date refuses every run.
- **L3 the live workflow**: ``TRADING_MODE=live`` + ``LIVE_TRADING_APPROVED=yes``, on GitHub Actions, workflow
  ``live-trade``, ref ``refs/heads/main`` (Option B mitigation: no other branch or workflow; never the Mac).
- **L4 the live keys** ``ALPACA_LIVE_API_KEY`` / ``ALPACA_LIVE_SECRET_KEY`` (Jeff pastes them into GitHub).
- **Cap agreement**: ``LIVE_CAPITAL_CAP`` (repo variable) == ``capital_cap`` (file) == the approved amount == the
  CLI ``--capital-cap``. Raising the cap therefore needs all three changed (Part D.5).
- **L5 the go-live decision table** (docs/GO_LIVE_PLAN.md, `ops/golive_plan.decide`), re-run on the committed
  evidence ``reports/golive/plan_evidence.json`` (absent = every book pending) for TODAY: refuses unless
  `golive_plan.check_proposal` allows exactly the configured book (``strategy``) and amount (``capital_cap``).
  Before 2027-05-06 the table says NOT_YET, so nothing passes. ONE separate, explicitly named exception:
  a **play-money account** (Jeff-approved, small, outside the table): ``config/live.json`` carries
  ``"play_money": {"book": "b1"|"core"|"spy", "max_amount": N, "approval_date": "YYYY-MM-DD"}`` (N ≤ $5,000,
  ``capital_cap`` ≤ N, the book = the configured strategy) AND ISSUES.md Decisions (or docs/history) holds the
  matching line, not revoked (``PLAY_RE``)::

      - <date>: **PLAY MONEY ACCOUNT APPROVED (Jeff)**: book <b1|core|spy>; max amount $<N>;
        account holder consent: yes; go.

  ``account holder consent: yes`` (final audit, 2026-12-28) = the account holder's WRITTEN consent to this bot trading
  the account by API key, on file before the line is written (an older line without it no longer matches).

  Without that block the table governs; with it, the table is reported (not enforced) and every other lock applies.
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
PLAY_RE = re.compile(
    r"^- (?P<date>\d{4}-\d{2}-\d{2}): \*\*PLAY MONEY ACCOUNT APPROVED \(Jeff\)\*\*:"
    r" book (?P<book>[a-z0-9_]+); max amount \$(?P<amount>\d[\d,]*(?:\.\d{1,2})?);"
    r" account holder consent: yes; go\.\s*$")
PLAY_BOOKS = ("b1", "core", "spy")       # unlevered only: a levered book is never the first live book
PLAY_MONEY_MAX = 5_000.0                 # a "play money" account is small by definition; above it the table governs
EVIDENCE_PATH = Path("reports/golive/plan_evidence.json")   # = ops/golive_plan.EVIDENCE_PATH
REVOKE_RE = re.compile(r"^- (?P<date>\d{4}-\d{2}-\d{2}): \*\*LIVE TRADING REVOKED \(Jeff\)\*\*")
DECISIONS_HEADING = re.compile(r"^## .*Decisions made")
DECISION_WORD = re.compile(r"\bDecisions?\b")       # a docs/history heading over archived decisions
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
class PlayMoney:
    """The owner-approved play-money exception to the go-live table (module doc, L5)."""
    book: str
    max_amount: float
    approval_date: date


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
    play_money: PlayMoney | None = None
    # the owner's own holdings the engine never sells (audit N1, 2026-12-28): {symbol: shares}; counted toward the cap
    keep_positions: dict[str, float] = field(default_factory=dict)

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
    play = _parse_play_money(doc.get("play_money"), cap, strat, today)
    keep = _parse_keep_positions(doc.get("keep_positions"))
    return LiveFile(cap, active, acct, num.strip(), when, strat, slot, book, dict(veh), play, keep)


def _parse_keep_positions(x: Any) -> dict[str, float]:
    """Optional ``keep_positions: {"SYMBOL": shares}``: holdings already in the account that are the owner's, not
    the strategy's (audit N1). The first live run refuses any holding not listed here with exactly its quantity."""
    if x is None:
        return {}
    if not isinstance(x, dict):
        raise ValueError("keep_positions must be a {SYMBOL: shares} map")
    out: dict[str, float] = {}
    for k, v in x.items():
        if not (isinstance(k, str) and re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", k)):
            raise ValueError(f"keep_positions: {k!r} is not an upper-case ticker")
        if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(float(v)) or float(v) <= 0:
            raise ValueError(f"keep_positions[{k}] must be a positive number of shares, got {v!r}")
        out[k] = float(v)
    return out


def _parse_play_money(x: Any, cap: float, strategy: str, today: date) -> PlayMoney | None:
    if x is None:
        return None
    from alpha_bot.ops.golive_plan import BOOKS as TABLE_BOOKS
    from alpha_bot.ops.golive_plan import SPY as TABLE_SPY

    if not isinstance(x, dict):
        raise ValueError("play_money must be an object {book, max_amount, approval_date}")
    book = x.get("book")
    if book not in PLAY_BOOKS:
        raise ValueError(f"play_money.book must be one of {PLAY_BOOKS}, got {book!r}")
    amount = _money(x.get("max_amount"), "play_money.max_amount")
    if amount > PLAY_MONEY_MAX:
        raise ValueError(f"play_money.max_amount {amount:,.0f} > ${PLAY_MONEY_MAX:,.0f}: above it the table governs")
    if cap > amount + 0.005:
        raise ValueError(f"capital_cap {cap:,.2f} > play_money.max_amount {amount:,.2f}")
    want = TABLE_SPY["strategy"] if book == "spy" else TABLE_BOOKS[book]["strategy"]
    if strategy != want:
        raise ValueError(f"play_money.book {book!r} trades {want!r}, config/live.json says {strategy!r}")
    try:
        when = date.fromisoformat(str(x.get("approval_date")))
    except ValueError:
        raise ValueError(f"play_money.approval_date must be YYYY-MM-DD, got {x.get('approval_date')!r}") from None
    if when > today:
        raise ValueError(f"play_money.approval_date {when} is in the future")
    return PlayMoney(book, amount, when)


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


def _history_decision_lines(text: str) -> list[str]:
    """Lines of a ``docs/history/done-*.md`` file that sit under a Decisions heading only (audit N6, 2026-12-28):
    a ``## `` heading naming Decisions (``## Decisions (full text)``) with all its subsections, or a ``### Decisions``
    subsection (what `scripts/prune_issues.py` writes under ``## Auto-rolled ...``). Never a Done / Backlog section,
    a quoted example or a test fixture pasted into the history."""
    out, h2, h3 = [], False, False
    for line in text.splitlines():
        if line.startswith("# "):
            h2 = h3 = False
        elif line.startswith("## "):
            h2, h3 = bool(DECISION_WORD.search(line)), False
        elif line.startswith("### "):
            h3 = bool(DECISION_WORD.search(line))
        elif h2 or h3:
            out.append(line)
    return out


def _all_decision_lines(issues_text: str, history_texts: list[str] = ()) -> list[str]:
    return _decision_lines(issues_text) + [x for t in history_texts for x in _history_decision_lines(t)]


def approval_lines(issues_text: str, history_texts: list[str] = ()) -> list[dict]:
    """Every approval line: ISSUES.md Decisions + the archived history files (moved there verbatim)."""
    lines = _all_decision_lines(issues_text, history_texts)
    out = []
    for line in lines:
        m = APPROVAL_RE.match(line)
        if m:
            out.append({"date": date.fromisoformat(m["date"]), "amount": float(m["amount"].replace(",", "")),
                        "account": m["account"], "strategy": m["strategy"], "consent": m["consent"]})
    return out


def revocations(issues_text: str, history_texts: list[str] = ()) -> list[date]:
    lines = _all_decision_lines(issues_text, history_texts)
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


def play_lines(issues_text: str, history_texts: list[str] = ()) -> list[dict]:
    """Every play-money approval line (ISSUES.md Decisions + the archived history files)."""
    lines = _all_decision_lines(issues_text, history_texts)
    out = []
    for line in lines:
        m = PLAY_RE.match(line)
        if m:
            out.append({"date": date.fromisoformat(m["date"]), "book": m["book"],
                        "amount": float(m["amount"].replace(",", ""))})
    return out


def table_problem(f: LiveFile, repo: Path, today: date, issues_text: str,
                  history_texts: list[str] = ()) -> tuple[str | None, str]:
    """(None = allowed, detail). L5: the go-live table, or the named play-money exception (module doc)."""
    from alpha_bot.ops import golive_plan as GP

    book = GP.book_of(f.strategy)
    p = repo / EVIDENCE_PATH
    try:
        ev, g5 = GP.evidence_from_record(json.loads(p.read_text())) if p.exists() else ({}, {})
        plan = GP.decide(ev, today, g5)
        table = f"table row {plan.row} {plan.action}" + (f" ({plan.book} ${plan.capital:,.0f})" if plan.book else "")
    except (ValueError, TypeError, OSError) as e:
        plan, table = None, f"plan evidence unreadable ({type(e).__name__}: {e})"
    if f.play_money is not None:
        pm = f.play_money
        hits = [x for x in play_lines(issues_text, history_texts) if x["date"] == pm.approval_date]
        ok = [x for x in hits if x["book"] == pm.book and math.isclose(x["amount"], pm.max_amount, abs_tol=0.005)]
        if not hits:
            return (f"play_money: no PLAY MONEY approval line dated {pm.approval_date} in ISSUES.md Decisions (it ends "
                    f"'; account holder consent: yes; go.')"), table
        if not ok or len({(x["book"], x["amount"]) for x in hits}) > 1:
            return (f"play_money: the approval line(s) dated {pm.approval_date} do not say book {pm.book}, max amount "
                    f"${pm.max_amount:,.2f}"), table
        rev = [d for d in revocations(issues_text, history_texts) if d >= pm.approval_date]
        if rev:
            return f"play_money: live trading revoked on {max(rev)}", table
        return None, (f"play-money exception (Jeff {pm.approval_date}: {pm.book} ≤ ${pm.max_amount:,.0f}); "
                      f"the table alone would say: {table}")
    if book is None:
        return f"strategy {f.strategy!r} is no book of the go-live table", table
    if plan is None:
        return table, table
    bad = GP.check_proposal(plan, book, f.capital_cap)
    return ("; ".join(bad) if bad else None), table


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
    if lf is None:
        add("L5 go-live table", False, "no valid config/live.json to check")
    else:
        try:
            issues5 = (repo / "ISSUES.md").read_text()
        except OSError:
            issues5 = ""
        hist5 = [h.read_text(errors="ignore") for h in sorted((repo / "docs" / "history").glob("done-*.md"))]
        why5, table5 = table_problem(lf, repo, today, issues5, hist5)
        add("L5 go-live table", why5 is None, table5 if why5 is None else f"{why5} [{table5}]")
    research = env.get("ALPHA_BOT_RESEARCH_ONLY", "").strip().lower() not in ("", "0", "false", "no")
    add("not research", not research, "research-only process" if research else "trading process")

    auth = None
    if all(c.ok for c in checks) and lf is not None and settings is not None:
        auth = LiveAuthorization(lf, settings, tuple(checks), _TOKEN)
    return LockReport(tuple(checks), auth)
