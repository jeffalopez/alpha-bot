"""The go-live decision table (docs/GO_LIVE_PLAN.md), encoded so the forward-exam outcome maps to exactly one action.

Pure and standard library only: the caller (``scripts/go_live_status.py --plan``) gathers the evidence read-only
(the evaluator's single-shot records, the paper equity of each candidate and of the slot9 SPY control) and this
module turns it into one `Plan`. It never enables anything: real money, its amount and switching an account to live
stay Jeff's decisions (CLAUDE.md §3/§4). `check_proposal` refuses any book/amount the table does not allow.

Written 2026-12-22, before any forward-exam verdict exists (earliest 2027-05-06). Changing a rule here after a
verdict is seen is tuning: a change needs a dated entry in research/decisions.md written before the outcome it uses.

Inputs per candidate (`Evidence`):
- ``verdict``: PASS / FAIL / PENDING (nothing logged yet, including the B1 extension and a control-void
  suspension) / ENDED (spec changed, prereg §9: the exam is over for that form).
- ``excess``: exam-window strategy return after live fees − SPY total return (the evaluator's ``reported_vs_spy``).
- ``max_dd`` / ``control_max_dd``: the candidate's and slot9's max drawdown over the same window (negative numbers).
- ``review12``: the §10 12-month review result, ``review12_excess`` / ``review12_dd_ok`` its own window's figures.
- ``te`` / ``sessions`` (``review12_te`` / ``review12_sessions``): the annualized tracking error of the book's daily
  returns vs slot9's over that window, and how many daily returns it rests on.

"Beats SPY" means a lead larger than luck (revision of D7, 2026-12-29, before any verdict): being ahead by any margin
over 6 or 12 months would propose a book with no edge at all about half the time by May and 60-75% by November
(simulated). The lead must clear `required_lead` (a 1.25 sigma lead over the book's own tracking error and at least
5 pp per 126 sessions); a book with no edge clears it a few % of the time. This only ever removes proposals.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

EARLIEST_VERDICT = date(2027, 5, 6)      # research/prereg/forward_exam_2026-11.md §8.2
START_CAPITAL = 1_000.0                  # Jeff, Decisions 2026-11-19 (1): first live size $1,000, IRA
GROWTH_CAP_MAX = 25_000.0                # = execution/live_locks.GROWTH_CAP_MAX (GO_LIVE Part B)

# "Beats SPY" needs a lead larger than luck (D7 revision, 2026-12-29, written before any verdict; it only removes
# proposals). Lead after live fees > max(LEAD_Z x tracking error x sqrt(n/252), LEAD_MIN x sqrt(max(n,126)/126)):
# 5.0 pp at the 126-session verdict, 7.1 pp at the 252-session review, more for a noisier book. In a joint 126-day
# block bootstrap of the books' own 1993-2022 returns, a book with no edge (same expected money as SPY) is then
# proposed 2-4% of the time by November 2027 (any lead > 0: 46-67% by May, 59-75% by November).
LEAD_Z = 1.25
LEAD_MIN = 0.05                          # per 126 sessions
LEAD_MIN_SESSIONS = 126                  # the margin never shrinks below the verdict window's (prereg §8.1)
MIN_TE_RETURNS = 20                      # fewer daily returns: the tracking error is unknown (never a pass)

PASS, FAIL, PENDING, ENDED = "PASS", "FAIL", "PENDING", "ENDED"
VERDICTS = (PASS, FAIL, PENDING, ENDED)

# Candidate books, in the pre-set order the table walks (written before any verdict). B1 first: one fund + cash,
# the only book that tracks its model at $1,000 (the multi-fund core skips trades under the $25 minimum) and the
# largest capacity (Part D). Growth holds 2x/3x funds: leverage only on proof (Decisions 2026-11-19 (3)).
BOOKS: dict[str, dict[str, Any]] = {
    "b1": {"slot": "slot1", "strategy": "spy_voltarget", "label": "B1 spy_voltarget", "levered": False,
           "collar_pct": 0.02, "book": "unlevered"},
    "core": {"slot": "slot8", "strategy": "core_portfolio", "label": "R4-1 core_portfolio", "levered": False,
             "collar_pct": 0.02, "book": "unlevered"},
    "growth": {"slot": "slot5", "strategy": "core_growth", "label": "R7-1 core_growth", "levered": True,
               "collar_pct": 0.05, "book": "growth"},
}
ORDER = ("b1", "core")                   # unlevered books, walked in this order; growth is never the first book
SPY = {"slot": "slot9", "strategy": "buy_and_hold", "label": "plain SPY (buy and hold)", "levered": False,
       "collar_pct": 0.02, "book": "unlevered"}

# Live settings per book kind (config/live.json fields + the breaker limits already in code; nothing new).
VEHICLES = {"SPY": "IVV", "EFA": "IEFA", "GLD": "GLDM", "BIL": "SGOV"}   # GO_LIVE Part G (IRA: DBC stays DBC)
BREAKER_ONE_DAY = {"unlevered": 0.25, "growth": 0.55}                 # = execution/live_locks.BOOKS
BREAKER_GAP = 0.02                                                    # = execution/circuit_breaker.GAP_TOL
EXPOSURE_TOL = 1.10                                                   # = execution/live_mode.EXPOSURE_TOL

# Deposit ladder from $1,000 (rung, capital, minimum live sessions, minimum executed rebalances). L0/L1 are the
# 2026-11-19 "start $1k, add by proof" rungs below Part D's R1; from R2 up it is Part D's ladder unchanged
# (never more than 5x per step; B1's time from R2 up doubled by INTL-R). Evidence for every step: Part D P1-P8.
LADDER: tuple[tuple[str, float, int, int], ...] = (
    ("L0", 1_000.0, 63, 3),
    ("L1", 5_000.0, 63, 3),
    ("R2", 25_000.0, 63, 3),
    ("R3", 100_000.0, 63, 3),
    ("R4", 250_000.0, 126, 3),
    ("R5", 1_000_000.0, 126, 3),
)
B1_SLOW_FROM = "R2"                      # INTL-R: B1's minimum time doubled from R2 upward
LEVER_PROOF_SESSIONS = 252               # an unlevered book's live record length before any leverage

# Actions (exactly one per plan).
NOT_YET = "NOT_YET"                      # before the earliest verdict: paper only, no real money (D3)
WAIT = "WAIT"                            # a higher-ranked book's verdict or evidence is missing: no book yet
GO_BOOK = "GO_BOOK"                      # propose this one book at $1,000 (Jeff's G9 still decides)
SPY_DEFAULT = "SPY_DEFAULT"              # no book proved it: real money (if any) holds plain SPY
ACTIONS = (NOT_YET, WAIT, GO_BOOK, SPY_DEFAULT)


@dataclass(frozen=True)
class Evidence:
    cand: str
    verdict: str = PENDING
    excess: float | None = None
    max_dd: float | None = None
    control_max_dd: float | None = None
    review12: str | None = None
    review12_excess: float | None = None
    review12_dd_ok: bool | None = None
    te: float | None = None              # annualized tracking error vs slot9 over the verdict window
    sessions: int | None = None          # daily returns behind `te`
    review12_te: float | None = None
    review12_sessions: int | None = None

    def __post_init__(self) -> None:
        if self.cand not in BOOKS:
            raise ValueError(f"unknown candidate {self.cand!r} (one of {sorted(BOOKS)})")
        if self.verdict not in VERDICTS:
            raise ValueError(f"verdict must be one of {VERDICTS}, got {self.verdict!r}")


@dataclass
class Plan:
    action: str
    book: str | None                     # "b1" / "core" / "spy" / None
    capital: float | None
    row: str                             # the decision-table row id (docs/GO_LIVE_PLAN.md)
    reason: str
    classes: dict[str, str] = field(default_factory=dict)
    growth: str = ""
    live_config: dict[str, Any] | None = None
    jeff_must: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def required_lead(te: float | None, sessions: int | None) -> float | None:
    """The lead over SPY (after live fees, over the window) that counts as more than luck; None if unknown."""
    if te is None or sessions is None or sessions < MIN_TE_RETURNS or not math.isfinite(te) or te < 0:
        return None
    return max(LEAD_Z * te * math.sqrt(sessions / 252),
               LEAD_MIN * math.sqrt(max(sessions, LEAD_MIN_SESSIONS) / LEAD_MIN_SESSIONS))


def beats_spy(excess: float | None, dd: float | None, control_dd: float | None, te: float | None = None,
              sessions: int | None = None) -> bool | None:
    """Jeff's bar (Goals 1, Decisions 2026-11-17): more money than SPY after costs AND a fall no deeper than SPY's,
    where "more" is a lead larger than luck (`required_lead`, D7 revision). Ties on drawdown allowed. None when a
    figure it needs is missing (never a pass); a book that trails or fell deeper is False whatever its noise."""
    if excess is None or dd is None or control_dd is None:
        return None
    if not (excess > 0.0 and dd >= control_dd):       # drawdowns are ≤ 0: a deeper fall is more negative
        return False
    need = required_lead(te, sessions)
    return None if need is None else excess > need


def classify(e: Evidence) -> str:
    """One of: pending, fail, unscored (PASS but a figure is missing), trails, qualifies, qualifies_review12."""
    if e.verdict in (FAIL, ENDED) or e.review12 == FAIL:
        return "fail"
    if e.verdict == PENDING:
        return "pending"
    b = beats_spy(e.excess, e.max_dd, e.control_max_dd, e.te, e.sessions)
    if b is None:
        return "unscored"
    if b:
        return "qualifies"
    # PASS but not ahead by more than luck at the verdict: one pre-set second look, the §10 12-month review (sessions
    # 1-252), with the same bar on its own window (a missing figure there stays "trails", never a pass)
    need = required_lead(e.review12_te, e.review12_sessions)
    if (e.review12 == PASS and e.review12_excess is not None and e.review12_dd_ok is not None
            and need is not None):
        return "qualifies_review12" if (e.review12_excess > need and e.review12_dd_ok) else "trails"
    return "trails"


def live_config(book: str, capital: float) -> dict[str, Any]:
    """The `config/live.json` content the table prescribes (Claude writes it on go-live day, Part H step 2).
    `account_number` and `approval_date` come from the read-only live check and Jeff's approval line."""
    spec = SPY if book == "spy" else BOOKS[book]
    veh = {"SPY": "IVV"} if book == "spy" else dict(VEHICLES)
    return {"live_enabled": True, "approved_by": "Jeff", "capital_cap": capital, "active_cap": capital,
            "account_type": "roth_ira", "account_number": "<from check>",
            "approval_date": "<Jeff's line>", "strategy": spec["strategy"], "paper_slot": spec["slot"],
            "book": spec["book"], "vehicles": veh,
            "_settings": {"collar_pct": spec["collar_pct"], "breaker_one_day": BREAKER_ONE_DAY[spec["book"]],
                          "breaker_gap": BREAKER_GAP, "post_trade_cap": capital * EXPOSURE_TOL,
                          "margin_multiplier": 1, "account_note": "traditional_ira if Roth is not allowed",
                          "leverage": "none (gross ≤ 1)"
                          if not spec["levered"] else "fund-embedded 2x/3x, gross ≤ 2.5"}}


def _jeff(book_label: str, capital: float) -> list[str]:
    return [f"say yes to real money: {book_label}, ${capital:,.0f}, in the IRA (Claude writes the approval line "
            "in his words)",
            f"open and fund the Alpaca IRA with ${capital:,.0f} only (direct contribution, no auto-deposit)",
            "create the live API key; paste ALPACA_LIVE_API_KEY / ALPACA_LIVE_SECRET_KEY as GitHub secrets; set "
            f"LIVE_CAPITAL_CAP={capital:.0f}, then LIVE_ENABLED=yes"]


def decide(evidence: dict[str, Evidence], today: date, g5_at_start: dict[str, bool | None] | None = None) -> Plan:
    """The decision table. Exactly one action; the walk over ORDER is fixed in advance. `g5_at_start`: GO_LIVE G5
    at $1,000 per book (True pass / False fail / None not known yet); a chosen book failing it falls back to T4g
    (`start_check`: G5 and the small-account fidelity check)."""
    classes = {c: classify(evidence.get(c, Evidence(c))) for c in BOOKS}
    g = classes["growth"]
    growth = ("growth: never the first live book (leverage only on proof); "
              + ("eligible later as a leverage switch, see `leverage_allowed`" if g.startswith("qualifies")
                 else f"not eligible ({g})"))
    if today < EARLIEST_VERDICT:
        return Plan(NOT_YET, None, None, "T0", f"before {EARLIEST_VERDICT}: paper only, no real money (D3)",
                    classes, growth)
    for c in ORDER:
        k = classes[c]
        if k in ("pending", "unscored"):
            what = ("no verdict logged yet" if k == "pending" else
                    "PASS, but the vs-SPY figures (lead, fall or tracking error) are missing")
            return Plan(WAIT, None, None, "T1", f"{BOOKS[c]['label']}: {what}; it ranks ahead, so no book is "
                        "chosen until it is final. Real money, if Jeff funds it meanwhile, holds plain SPY",
                        classes, growth)
        if k in ("qualifies", "qualifies_review12"):
            row = "T2" if c == ORDER[0] else "T3"
            if k == "qualifies_review12":
                row += "r"
            if (g5_at_start or {}).get(c) is False:
                return Plan(SPY_DEFAULT, "spy", START_CAPITAL, "T4g",
                            f"{BOOKS[c]['label']} qualifies (row {row}) but fails GO_LIVE G5 or the small-account "
                            f"fidelity check at ${START_CAPITAL:,.0f}: "
                            "plain SPY at $1,000; Claude asks Jeff once whether to start the book at the smallest "
                            "amount that passes both (scripts/scaling_playbook.py, "
                            "scripts/small_account_fidelity.py)", classes, growth,
                            live_config("spy", START_CAPITAL), _jeff(SPY["label"], START_CAPITAL))
            e = evidence[c]
            lead, need = ((e.review12_excess, required_lead(e.review12_te, e.review12_sessions))
                          if k == "qualifies_review12" else (e.excess, required_lead(e.te, e.sessions)))
            return Plan(GO_BOOK, c, START_CAPITAL, row,
                        f"{BOOKS[c]['label']} passed the exam and beat SPY after costs by more than luck "
                        f"({lead:+.1%} vs {need:.1%} needed) with no deeper fall"
                        + (" (at its 12-month review)" if k == "qualifies_review12" else "")
                        + "; every book ranked ahead is final and did not",
                        classes, growth, live_config(c, START_CAPITAL), _jeff(BOOKS[c]["label"], START_CAPITAL))
    return Plan(SPY_DEFAULT, "spy", START_CAPITAL, "T4",
                "no unlevered book passed the exam AND beat SPY by more than luck with no deeper fall: real "
                "money holds plain SPY "
                "(the default until a book proves it)", classes, growth, live_config("spy", START_CAPITAL),
                _jeff(SPY["label"], START_CAPITAL))


EVIDENCE_PATH = "reports/golive/plan_evidence.json"   # written by scripts/go_live_status.py --plan --write-evidence


def start_check(g5: bool | None, fidelity: bool | None) -> bool | None:
    """Row T4g's input per book at $1,000: GO_LIVE G5 (DEV drag/TE, scaling_results.json) AND the small-account
    fidelity check (backtest/small_account_fidelity.py on the book's paper record). False if either fails, True only
    if both pass, else None (not known yet)."""
    if g5 is False or fidelity is False:
        return False
    return True if (g5 is True and fidelity is True) else None


def book_of(strategy: str) -> str | None:
    """The table's book key for a strategy name ("b1" / "core" / "growth" / "spy"), None if it is no book."""
    if strategy == SPY["strategy"]:
        return "spy"
    return next((k for k, b in BOOKS.items() if b["strategy"] == strategy), None)


def evidence_record(evidence: dict[str, Evidence], g5_at_start: dict[str, bool | None] | None,
                    generated: str) -> dict[str, Any]:
    """The committed evidence the live lock re-runs the table on (execution/live_locks.py, lock L5)."""
    return {"generated": generated, "evidence": {c: asdict(e) for c, e in evidence.items()},
            "g5_at_start": dict(g5_at_start or {})}


def evidence_from_record(doc: Any) -> tuple[dict[str, Evidence], dict[str, bool | None]]:
    """Inverse of `evidence_record` (ValueError on a malformed record). Missing candidates stay PENDING."""
    if not isinstance(doc, dict):
        raise ValueError("plan evidence must be a JSON object")
    ev = {}
    for c, e in (doc.get("evidence") or {}).items():
        if not isinstance(e, dict):
            raise ValueError(f"evidence for {c!r} must be an object")
        ev[c] = Evidence(**{**e, "cand": c})
    g5 = doc.get("g5_at_start") or {}
    if not isinstance(g5, dict) or not all(v in (True, False, None) for v in g5.values()):
        raise ValueError("g5_at_start must map books to true / false / null")
    return ev, dict(g5)


def leverage_allowed(growth: Evidence, live_book: str | None, live_sessions: int, live_excess: float | None,
                     live_dd_ok: bool | None, ladder_ok: bool) -> tuple[bool, list[str]]:
    """Decisions 2026-11-19 (3): leverage only after an UNLEVERED book has won with real money. (ok, why not)."""
    why = []
    if live_book not in ORDER:
        why.append("no unlevered book is live (plain SPY cannot 'win' against SPY)")
    if live_sessions < LEVER_PROOF_SESSIONS:
        why.append(f"live record {live_sessions} < {LEVER_PROOF_SESSIONS} sessions")
    if not (live_excess is not None and live_excess > 0.0):
        why.append("the live book has not beaten SPY after costs over its live record")
    if live_dd_ok is not True:
        why.append("the live book's fall was deeper than SPY's (or unknown)")
    if not ladder_ok:
        why.append("Part D P2-P5 not all green at the current rung")
    if classify(growth) not in ("qualifies", "qualifies_review12") or growth.review12 != PASS:
        why.append("growth must have passed its exam, beaten SPY on paper and passed its 12-month review")
    return (not why), why


def next_rung(capital: float, book: str) -> tuple[str, float, int, int] | None:
    """The next ladder step above `capital` for `book` (None at the top, or above the growth cap)."""
    for i, (name, cap, sess, reb) in enumerate(LADDER):
        if cap > capital + 1e-9:
            if book == "growth" and cap > GROWTH_CAP_MAX:
                return None
            if book == "b1" and i >= [r[0] for r in LADDER].index(B1_SLOW_FROM):
                sess *= 2
            return name, cap, sess, reb
    return None


def check_proposal(plan: Plan, book: str, amount: float) -> list[str]:
    """Why a proposal (book, first amount) is NOT allowed by the table; [] = allowed. Never suggests leverage."""
    bad = []
    first = plan.capital
    if plan.action == NOT_YET:
        bad.append(f"the table says {NOT_YET} ({plan.row}): nothing may be proposed before {EARLIEST_VERDICT}")
    elif plan.action == WAIT:
        first = START_CAPITAL                      # while waiting, only plain SPY at the first amount
        if book != "spy":
            bad.append(f"the table says {WAIT} ({plan.row}): no book yet; only plain SPY if Jeff funds meanwhile")
    elif book != plan.book:
        bad.append(f"the table's book is {plan.book!r}, not {book!r} (row {plan.row})")
    if book in BOOKS and BOOKS[book]["levered"]:
        bad.append("a levered book is never the first live book (Decisions 2026-11-19 (3)); see leverage_allowed")
    if first is not None and abs(amount - first) > 1e-9:
        bad.append(f"the first amount is ${first:,.0f} (Jeff's terms), not ${amount:,.0f}; more only by "
                   "the ladder, one rung at a time, with Jeff's yes")
    return bad


# Stop rules once live (event → action, who acts). Loss alone is never a trigger (Part E); these are bug,
# tracking and goal checkpoints written before the outcome.
STOP_RULES: dict[str, tuple[str, str]] = {
    "review_fail_A": ("halt now (kill switch `halt`); then revert to SPY", "Claude halts; Jeff's yes to revert"),
    "review_fail_BC": ("revert to SPY at the next rebalance", "Jeff's yes (recommended by Claude)"),
    "trails_spy_24m": ("revert to SPY", "Jeff's yes (recommended by Claude)"),
    "trails_spy_12m": ("freeze the ladder (no deposits); keep the book", "Claude"),
    "crash_deeper_than_spy": ("halt (a bug for an unlevered book); revert to SPY unless a bug fix explains it",
                              "Claude halts; Jeff's yes to revert"),
    "demote_D1_D4": ("Part D demotion: halt or lower active_cap one rung", "Claude"),
    "demote_D5": ("two demotions in 12 months: back to L0 ($1,000 active cap) and a written review", "Claude"),
    "breaker_stuck_5": ("circuit breaker not cleared in 5 sessions: stay halted, then revert to SPY",
                        "Claude halts; Jeff's yes to revert"),
    "jeff_revokes": ("stop: every live run refuses", "Jeff"),
}


def stop_action(event: str) -> tuple[str, str]:
    if event not in STOP_RULES:
        raise KeyError(f"no pre-written rule for {event!r}: no action without one (add it to the plan first)")
    return STOP_RULES[event]


def max_drawdown(equity: list[float]) -> float | None:
    """Largest peak-to-trough fall of an equity path (≤ 0), None if fewer than 2 points."""
    vals = [float(x) for x in equity if x is not None]
    if len(vals) < 2:
        return None
    peak, worst = vals[0], 0.0
    for v in vals:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - 1.0)
    return worst


def render(plan: Plan) -> str:
    L = [f"Go-live decision table (docs/GO_LIVE_PLAN.md): row {plan.row} -> {plan.action}"
         + (f": {plan.book} at ${plan.capital:,.0f}" if plan.book else ""),
         f"  why: {plan.reason}",
         "  per book: " + ", ".join(f"{c}={k}" for c, k in plan.classes.items()),
         f"  {plan.growth}"]
    if plan.jeff_must:
        L.append("  Jeff only (nothing happens without these):")
        L += [f"    - {x}" for x in plan.jeff_must]
    L.append("  Read-only. Nothing was enabled; live trading stays OFF until Jeff's steps are done.")
    return "\n".join(L)
