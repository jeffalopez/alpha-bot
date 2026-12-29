"""Evaluator for the pre-registered paper forward exam `research/prereg/forward_exam_2026-11.md` (FX-2026-11).

It implements that file's §4–§10 and changes none of its numbers. Every threshold is read from the
calibration file (`research/prereg/forward_exam_2026-11_calibration.json`) or is a number printed in the prereg,
and `load_thresholds` refuses to run if any of them can't be found, character for character, in the committed
prereg text (`PreregMismatch`). Where the prereg prints a rounded band and the calibration JSON holds the
unrounded one, the **narrower** of the two is used (conservative; they must agree to the printed rounding).

Three layers:

1. **Rules (pure, synthetic-testable).** `ForwardData` holds one slot's forward series, from its day 0 (the
   close of its first fill session) on: paper equity (no dividends), cash dividends added back, the shadow
   simulator's equity (`execution/shadow.simulate_equity`), the research re-run's equity, SPY total return,
   fills, per-session turnover and end-of-day exposure, paper and research decisions, executed rebalances.
   `rule_*` functions return a `Rule` (PASS / FAIL / NOT_TESTED, value, bound). Nothing before day 0 is ever
   used for a metric (`ForwardWindowViolation`).
2. **Procedure.** `verdict_session` (§8.1: session 126, or the close of the 3rd executed rebalance, at most
   session 252), `evaluate_exam` (A + B1–B4 + C, control-void check §8.4), `evaluate_review` (§10 12/24-month
   reviews with beta/correlation bands), `status` (progress and provisional readings, never a verdict).
3. **Assembly** (`assemble_slot`, `research_rerun`): builds `ForwardData` from the paper-reports files
   (`monitor/records.load_records`), split-adjusted and total-return daily bars, and the frozen strategy run
   through `backtest/vector.run_vector_backtest` (5 bps, band 0.002, decisions from data ≤ t on the slot's
   `lookback`, started from the paper slot's day-0 weights).

Single-shot record: `reports/forward_exam/verdicts.jsonl` (append-only). A verdict or review refuses when one is
already logged for that candidate and clock, when it is too early, or when no fresh independent audit exists
(CLAUDE.md §6). Audit file convention (checked by `find_audit`): a committed file
`research/audit/*forward_exam*.md` containing the lines

    Audit date: YYYY-MM-DD          (on or after the verdict/review session date)
    Evaluator commit: <sha, ≥ 7 hex> (a prefix of the last commit that touched the evaluator files)
    Candidates: b1, core, growth    (the candidate keys or `all`)
    Audit verdict: CLEARED

Ambiguities in the prereg and the reading implemented here (the stricter one where the text is silent; where
the text decides, the text) are listed in `AMBIGUITIES`; the verdict output repeats them. Independent rulings:
`research/audit/2026-11_forward_exam_ruling_A4_day0.md` (A4 / §8.4 window, 2026-11-18).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
PREREG_PATH = ROOT / "research" / "prereg" / "forward_exam_2026-11.md"
CALIB_PATH = ROOT / "research" / "prereg" / "forward_exam_2026-11_calibration.json"
AUDIT_DIR = ROOT / "research" / "audit"
OUT_DIR = ROOT / "reports" / "forward_exam"
LOG_NAME = "verdicts.jsonl"
RESTARTS_NAME = "restarts.json"
EVALUATOR_FILES = ("src/alpha_bot/research/forward_exam.py", "scripts/forward_exam.py")
EXAM_ID = "FX-2026-11"

PASS, FAIL, NOT_TESTED = "PASS", "FAIL", "NOT_TESTED"
SUSPENDED, REFUSED, ENDED = "SUSPENDED", "REFUSED", "ENDED"
DAYS = 252
BLOCK = 63
EXPECTED_DAY0 = "2026-11-02"

# §4: the frozen specs. Any difference from config/paper_slots.yml ends that candidate's exam (§9).
CANDIDATES: dict[str, dict[str, Any]] = {
    "b1": {"slot": "slot1", "account": "PA33TQDMN", "strategy": "spy_voltarget", "params": {},
           "collar_pct": 0.02, "label": "B1 spy_voltarget"},
    "core": {"slot": "slot8", "account": "PA3SWK4K4", "strategy": "core_portfolio",
             "params": {"cash_symbol": "BIL"}, "collar_pct": 0.02, "label": "R4-1 core_portfolio"},
    "growth": {"slot": "slot5", "account": "PA3TDVDQG", "strategy": "core_growth",
               "params": {"cash_symbol": "BIL"}, "collar_pct": 0.05, "label": "R7-1 core_growth"},
}
CONTROL = {"slot": "slot9", "account": "PA3KSYXFK", "strategy": "buy_and_hold", "params": {"symbols": ["SPY"]},
           "collar_pct": 0.02, "label": "control buy_and_hold SPY"}
CASH_SYMBOL = "BIL"
LEVERAGE = {"UPRO": 3, "EFO": 2, "TYD": 3, "TMF": 3, "UGL": 2}     # calibration script's table (growth exposure)
REGIMES = ((0.0, 0.12), (0.12, 0.20), (0.20, 0.30), (0.30, 9.0))

AMBIGUITIES = [
    "§8.1 '≥ 3 executed rebalances' is applied to every candidate (the text names B1; G3 asks it of any slot going "
    "live). An executed rebalance = a `rebalance_day`/`resume` decision with at least one fill on or after its fill "
    "date (the day-0 bootstrap does not count). If the 3rd never comes by session 252 the item fails.",
    "§8.1 'the close after its 3rd rebalance' = the close of the 3rd executed rebalance's fill session.",
    "§5 A1–A3, A7 and §7 C use returns over sessions 1..N (from the day-0 close).",
    "§5 A4 and §8.4 (ruling research/audit/2026-11_forward_exam_ruling_A4_day0.md, 2026-11-18, blind to "
    "results): A4 judges only fills dated on window sessions a..b (the exam: sessions 1..N); the day-0 "
    "(bootstrap) fills are dated on session 0, before the window §5 names ('sessions 1–126'), and are excluded "
    "for every slot alike (count and weighted slippage still reported, not judged). A4 with no measurable fill "
    "in the window is NOT_TESTED, never PASS or FAIL; §8.4 voids only on a FAIL, so a control with no fill "
    "after day 0 is 'A4 not evaluable', not void. A5 still includes the day-0 fills (unchanged, explain-only).",
    "§5 A2 'cumulative gap within ±0.50%' is read at the end of the window; the path's maximum |gap| is reported.",
    "§5 A3 uses |gap(k) − gap(k−5)| (either sign), gap(0) = 0 at day 0.",
    "§5 A4: a window fill without an official open (slippage can't be measured) fails A4.",
    "§8.3/§8.4 restarts live in reports/forward_exam/restarts.json; entries with kind control_void (§8.4) don't "
    "count toward the 2-restart limit. A suspended clock can't be re-judged: the clocks must restart.",
    "§5 A5/A6 'explained in writing (ISSUES.md)': a fill is explained when its client_order_id, and a decision "
    "disagreement when the token '<slot> <YYYY-MM-DD>', appears in ISSUES.md or docs/history/*.md. Unexplained "
    "items fail the verdict.",
    "§5 A6 decision dates = sessions day0..N−1 on which the paper engine or the research code made a decision "
    "(its fill lands inside the window). Weights compared are each side's prevailing target on that date.",
    "§6 B2/B3 bands: where the prereg prints a rounded band and the JSON holds the unrounded one, the narrower "
    "is used. For a window between 126 and 252 sessions (an extended verdict) the band is the intersection of the "
    "126- and 252-session bands.",
    "§6 B3 hard limits: any short, account gross > 100% of equity, B1 SPY weight > 100%, or a growth target "
    "with gross underlying exposure > 2.5 fails B3.",
    "§6 B4: the day-0 close may be the peak; an episode still open at the evaluation date counts (trough = lowest "
    "close so far). A review's 'any tested B4 episode fails' uses every episode since day 0.",
    "§7 C: non-overlapping 5-session sums start at session 1; an incomplete last block is dropped. std uses ddof=1.",
    "§8.4 control void: slot9 is checked on A1–A4 over its own sessions up to the candidate's verdict date.",
    "§10 reviews require a logged PASS verdict for the candidate and a fresh audit, like the verdict.",
    "A verdict/review refuses (no record) when any window session lacks a paper equity value, rather than "
    "guessing it.",
    "Paper vs live (broker-alpaca-live.md 'Paper vs live: every difference'). §4 pre-specifies the series: paper "
    "equity with the cash dividends paper never pays added back (Σ shares × dividend on each ex-date) wherever "
    "paper meets a total-return series (B1 vol, A7, C, the SPY comparison); A1–A3 compare raw paper with the "
    "split-adjusted shadow simulator (neither has dividends). That is implemented as written and is the ONLY "
    "basis of every rule. The prereg is silent on regulatory fees, which paper never charges: they are NOT "
    "deducted in any rule (that would change §4's series); the live-equivalent SEC + FINRA TAF on the window's "
    "sells (monitor/paper_adjust.fee_schedule) is reported next to the SPY/control comparison, secondary only.",
    "Paper vs live: Alpaca paper applies no stock split (staff, forum 2026-03/07). A split of a held symbol inside "
    "the window leaves paper equity wrong by (1 − 1/ratio) of that position from the ex-date: that is a broker-"
    "plumbing fault in the sense of §8.3 (documented, not the strategy), handled by §8.3's restart, never by "
    "re-writing paper equity. reports/paper_adjust/<slot>.json lists any such split.",
    "§7 'paper − slot9 control' is reported twice: raw paper vs raw control (as before) and both with dividends "
    "added back (like-for-like when the candidate holds BIL/bonds and the control holds SPY).",
]


class PreregMismatch(RuntimeError):
    """A number the evaluator uses is not in the committed prereg (or disagrees with the calibration JSON)."""


class ForwardWindowViolation(RuntimeError):
    """A metric was about to use data from before the slot's day 0 (2023+ research data is off limits)."""


class ExamRefused(RuntimeError):
    """The evaluator will not take a verdict/review now (nothing is logged)."""


# ===================================================================== thresholds
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _require(text: str, s: str) -> None:
    if s not in text:
        raise PreregMismatch(f"prereg text does not contain {s!r}: the evaluator may not use a number the prereg "
                             "doesn't state")


def _narrow(printed: tuple[float, float], calib: tuple[float, float], decimals: int, what: str) -> tuple[float, float]:
    tol = 0.5 * 10 ** -decimals + 1e-9
    for p, c in zip(printed, calib, strict=True):
        if abs(p - c) > tol:
            raise PreregMismatch(f"{what}: prereg prints {p}, calibration JSON has {c}")
    return max(printed[0], calib[0]), min(printed[1], calib[1])


def _pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def load_thresholds(prereg_text: str | None = None, calib: dict | None = None) -> dict[str, Any]:
    """Every pass/fail number, per candidate, each checked against the prereg text and the calibration JSON."""
    text = _norm(prereg_text if prereg_text is not None else PREREG_PATH.read_text())
    calib = calib if calib is not None else json.loads(CALIB_PATH.read_text())
    for s in ("≤ 100 bps", "within ±0.50%", "never > 2.0%", "≤ 5 bps", "worse than 25 bps",
              "≤ 2 pts per symbol on ≥ 95% of decision dates", "B1 ≤ 150 bps, core ≤ 150 bps, growth ≤ 300 bps",
              "2.33 × σ", "above 1.5 × the regime's p99.5 or below 0.5 × its p0.5",
              "Fail** if ≥ 2 blocks fall outside their band",
              "≥ 2 of 4 blocks at 12 months and ≥ 3 of 8 at 24 months", "peak-to-trough fall of ≥ 10%",
              "SPY fall ≥ 20% lasting ≥ 20 sessions", "≥ 3 executed rebalances", "at most session 252",
              "at most 2 restarts per candidate", "Minimum length: 126 sessions", "growth target gross ≤ 2.5",
              "consecutive 63-session blocks", "session 126 = **2027-05-05**", "session 252 = 2027-11-03",
              "session 504 = 2028-11-02"):
        _require(text, s)
    common = {"a1_te": 0.0100, "a2_gap": 0.0050, "a3_break": 0.020, "a3_window": 5, "a4_bps": 5.0,
              "a5_bps": 25.0, "a6_dw": 0.02, "a6_share": 0.95, "z": 2.33, "vol_gross_hi": 1.5,
              "vol_gross_lo": 0.5, "b4_fall": 0.10, "b4_big_fall": 0.20, "b4_big_sessions": 20,
              "min_sessions": 126, "max_sessions": 252, "min_rebalances": 3, "max_restarts": 2,
              "growth_gross_cap": 2.5, "vol_need": {"verdict": 2, "review12": 2, "review24": 3}}
    a7 = {"b1": 0.015, "core": 0.015, "growth": 0.030}
    dm = {"b1": (0.0030, 0.0050, "| B1 | 0.30% | 0.50% |"), "core": (0.0050, 0.0050, "| Core | 0.50% | 0.50% |"),
          "growth": (0.0100, 0.0100, "| Growth | 1.00% | 1.00% |")}
    b4 = {"b1": (1.05, 0.95, "| B1 | ≤ 1.05 × SPY's | ≤ 0.95 ×"), "core": (0.85, 0.60, "| Core | ≤ 0.85 × | ≤ 0.60 ×"),
          "growth": (2.25, 1.15, "| ≤ 1.15 ×")}
    _require(text, "| Growth | ≤ 2.25 ×")
    turn = {126: ("B1 [0, 8.08]×, core [0.245, 7.33]×, growth [0.613, 13.90]×",
                  {"b1": (0.0, 8.08, 2), "core": (0.245, 7.33, 2), "growth": (0.613, 13.90, 2)}),
            252: ("B1 [0, 6.81]×, core [0.846, 6.20]×, growth [1.389, 11.77]×",
                  {"b1": (0.0, 6.81, 2), "core": (0.846, 6.20, 2), "growth": (1.389, 11.77, 2)})}
    expo = {126: ({"b1": (0.350, 1.000), "core": (0.306, 0.985), "growth": (0.858, 2.500)},
                  ("B1 SPY weight, 126: [0.350, 1.000]", "Core non-cash weight: [0.306, 0.985]",
                   "Growth gross underlying exposure (fund weight × 2 or 3): [0.858, 2.500]")),
            252: ({"b1": (0.489, 1.000), "core": (0.446, 0.974), "growth": (1.081, 2.489)},
                  ("For 252 sessions: [0.489, 1.000], [0.446, 0.974], [1.081, 2.489]",))}
    betacorr = {"b1": ((0.329, 1.000), (0.822, 1.000), "B1 beta [0.329, 1.000], corr ≥ 0.822"),
                "core": ((0.083, 0.760), (0.566, 0.992), "core beta [0.083, 0.760], corr [0.566, 0.992]"),
                "growth": ((0.283, 2.013), (0.602, 0.986), "growth beta [0.283, 2.013], corr [0.602, 0.986]")}
    gross_txt = {"b1": "B1 5.44/11.92, 10.19/17.75, 13.54/21.85, 12.26/24.32%",
                 "core": "core 3.63/9.24, 4.21/12.38, 3.40/13.10, 2.76/12.36%",
                 "growth": "growth 10.86/25.71, 11.87/28.44, 13.39/30.00, 11.61/28.31%"}
    for s, _ in turn.values():
        _require(text, s)
    for _, ss in expo.values():
        for s in ss:
            _require(text, s)
    out: dict[str, Any] = {"common": common}
    col = {"b1": 0, "core": 1, "growth": 2}
    for c in CANDIDATES:
        cj = calib[c]
        _require(text, dm[c][2])
        _require(text, b4[c][2])
        _require(text, betacorr[c][2])
        _require(text, gross_txt[c])
        regimes = {}
        gross_parts = []
        for (lo, hi), (key, q) in zip(REGIMES, cj["vol63_by_spy_regime"].items(), strict=True):
            if key != f"{lo:.2f}-{hi:.2f}":
                raise PreregMismatch(f"calibration regime keys changed: {key}")
            regimes[key] = {"lo": lo, "hi": hi, "p2.5": q["p2.5"], "p97.5": q["p97.5"], "p0.5": q["p0.5"],
                            "p99.5": q["p99.5"]}
            gross_parts.append(f"{q['p0.5'] * 100:.2f}/{q['p99.5'] * 100:.2f}")
        for key, r in regimes.items():
            band = f"[{_pct(r['p2.5'])}, {_pct(r['p97.5'])}]"
            if band not in text:
                raise PreregMismatch(f"{c} vol band {key} {band} not in the prereg table")
        if ", ".join(gross_parts) not in gross_txt[c]:
            raise PreregMismatch(f"{c} gross-breakage values {gross_parts} differ from the prereg")
        tb = {}
        for T, (_, vals) in turn.items():
            lo, hi, dec = vals[c]
            q = cj[f"turnover_ann_{T}"]
            tb[T] = _narrow((lo, hi), (q["p0.5"], q["p99.5"]), dec, f"{c} turnover {T}")
        eb = {}
        for T, (vals, _) in expo.items():
            q = cj[f"exposure_mean_{T}"]
            eb[T] = _narrow(vals[c], (q["p0.5"], q["p99.5"]), 3, f"{c} exposure {T}")
        (blo, bhi), (clo, chi), _ = betacorr[c]
        beta = _narrow((blo, bhi), (cj["beta252"]["p0.5"], cj["beta252"]["p99.5"]), 3, f"{c} beta252")
        corr = _narrow((clo, chi), (cj["corr252"]["p0.5"], cj["corr252"]["p99.5"]), 3, f"{c} corr252")
        out[c] = {"a7_te": a7[c], "c_drag": dm[c][0], "c_floor": dm[c][1], "b4_any": b4[c][0], "b4_big": b4[c][1],
                  "vol_regimes": regimes, "turnover": tb, "exposure": eb, "beta252": beta, "corr252": corr,
                  "a7_col": col[c]}
    return out


def band_for(bands: dict[int, tuple[float, float]], T: int) -> tuple[float, float]:
    """B2/B3 band for a window of T sessions: 126 → 126 band, 252 → 252 band, in between → the intersection."""
    if T == 126 or T < 126:
        return bands[126]
    if T == 252:
        return bands[252]
    if T < 252:
        return max(bands[126][0], bands[252][0]), min(bands[126][1], bands[252][1])
    return bands[252]


# ===================================================================== forward data
@dataclass
class ForwardData:
    """One slot's forward record. Every series is indexed by session; ``sessions[0]`` is day 0 (the close of the
    first fill session); session k = ``sessions[k]``."""
    slot: str
    sessions: pd.DatetimeIndex
    paper_equity: pd.Series                      # split-adjusted paper equity at each close (no dividends)
    spy_tr: pd.Series                            # SPY total-return close
    dividends: pd.Series | None = None           # $ cash dividends paper would have received on each session
    shadow_equity: pd.Series | None = None       # execution/shadow simulator, same sessions
    rerun_equity: pd.Series | None = None        # research re-run (total-return bars)
    fills: list[dict] = field(default_factory=list)   # fill_date, slippage_bps, notional, client_order_id, symbol
    turnover: pd.Series | None = None            # Σ|traded notional| / equity at the open, per session
    exposure: pd.Series | None = None            # end-of-day exposure (candidate's measure), per session
    hard_limit_breaches: list[dict] = field(default_factory=list)   # {"session": k or None, "detail": str}
    paper_decisions: dict[pd.Timestamp, dict[str, float]] = field(default_factory=dict)   # decision date → weights
    paper_targets: dict[pd.Timestamp, dict[str, float]] = field(default_factory=dict)     # prevailing, per session
    research_decisions: dict[pd.Timestamp, dict[str, float]] = field(default_factory=dict)
    research_targets: dict[pd.Timestamp, dict[str, float]] = field(default_factory=dict)
    rebalances: list[pd.Timestamp] = field(default_factory=list)   # fill sessions of executed rebalances
    explained: set[str] = field(default_factory=set)
    problems: list[str] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)

    @property
    def day0(self) -> pd.Timestamp:
        return self.sessions[0]

    @property
    def n_sessions(self) -> int:
        """Sessions after day 0 with a paper equity value."""
        eq = self.paper_equity.reindex(self.sessions)
        ok = eq.notna().to_numpy()
        n = 0
        for k in range(1, len(self.sessions)):
            if not ok[k]:
                break
            n = k
        return n

    def date_of(self, k: int) -> pd.Timestamp:
        return self.sessions[k]

    def window(self, a: int, b: int) -> pd.DatetimeIndex:
        """Sessions a..b inclusive (1-based session numbers; 0 = day 0)."""
        return self.sessions[a:b + 1]


def _forward(s: pd.Series | None, d: ForwardData, what: str) -> pd.Series:
    if s is None:
        raise ValueError(f"{d.slot}: {what} is missing")
    s = s.dropna().sort_index()
    if len(s) and s.index[0] < d.day0:
        raise ForwardWindowViolation(f"{d.slot}: {what} has data before day 0 {d.day0.date()}")
    return s


def returns(eq: pd.Series, sessions: pd.DatetimeIndex, dividends: pd.Series | None = None) -> pd.Series:
    """Daily returns on `sessions[1:]` from closes on `sessions` (dividends added back on their ex-date)."""
    e = eq.reindex(sessions)
    div = dividends.reindex(sessions).fillna(0.0) if dividends is not None else 0.0
    r = (e + div) / e.shift(1) - 1
    return r.iloc[1:]


def paper_returns(d: ForwardData, a: int, b: int, adjusted: bool = True) -> pd.Series:
    """Paper daily returns over sessions a..b (needs the close of session a−1)."""
    idx = d.sessions[a - 1:b + 1]
    eq = _forward(d.paper_equity, d, "paper equity")
    div = _forward(d.dividends, d, "dividends") if adjusted and d.dividends is not None else None
    return returns(eq, idx, div)


def series_returns(s: pd.Series | None, d: ForwardData, a: int, b: int, what: str) -> pd.Series:
    return returns(_forward(s, d, what), d.sessions[a - 1:b + 1])


@dataclass
class Rule:
    id: str
    status: str
    value: Any = None
    bound: Any = None
    detail: str = ""

    def as_dict(self) -> dict:
        return {k: _clean(v) for k, v in asdict(self).items()}


def _clean(v: Any) -> Any:
    if isinstance(v, float | np.floating):
        return None if not math.isfinite(float(v)) else round(float(v), 8)
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, list | tuple):
        return [_clean(x) for x in v]
    if isinstance(v, pd.Timestamp):
        return str(v.date())
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def _ok(cond: bool) -> str:
    return PASS if cond else FAIL


# ===================================================================== section A
def tracking_gap_path(paper: pd.Series, other: pd.Series) -> pd.Series:
    """Cumulative gap Π(1+paper) − Π(1+other) after each session (index = sessions)."""
    return (1 + paper).cumprod() - (1 + other).cumprod()


def rule_a1_a3(d: ForwardData, a: int, b: int, th: dict) -> list[Rule]:
    c = th["common"]
    p = paper_returns(d, a, b, adjusted=False)
    s = series_returns(d.shadow_equity, d, a, b, "shadow equity")
    diff = (p - s).dropna()
    if len(diff) != len(p):
        return [Rule(r, FAIL, None, None, "shadow simulator equity missing on some window sessions")
                for r in ("A1", "A2", "A3")]
    te = float(diff.std(ddof=1) * math.sqrt(DAYS)) if len(diff) > 1 else float("nan")
    gap = tracking_gap_path(p, s)
    g = np.concatenate([[0.0], gap.to_numpy()])         # gap(0) = 0 at the day-0 close
    w = c["a3_window"]
    mj = float(max((abs(g[k] - g[max(0, k - w)]) for k in range(1, len(g))), default=0.0))
    return [Rule("A1", _ok(math.isfinite(te) and te <= c["a1_te"]), te, c["a1_te"],
                 "annualized TE paper vs shadow simulator"),
            Rule("A2", _ok(abs(float(gap.iloc[-1])) <= c["a2_gap"] + 1e-12), float(gap.iloc[-1]), c["a2_gap"],
                 f"cumulative gap at session {b}; max |gap| on the path {float(np.abs(gap).max()):.4%}"),
            Rule("A3", _ok(mj <= c["a3_break"]), mj, c["a3_break"], "largest 5-session change of the gap")]


def window_fills(d: ForwardData, a: int, b: int) -> list[dict]:
    """A5's fills: sessions a−1..b (for the exam this includes the day-0 bootstrap fills)."""
    lo, hi = d.sessions[max(a - 1, 0)], d.sessions[b]
    return [f for f in d.fills if lo <= pd.Timestamp(f["fill_date"]) <= hi]


def session_fills(d: ForwardData, a: int, b: int) -> list[dict]:
    """A4's fills: those dated on window sessions a..b only (ruling 2026-11_forward_exam_ruling_A4_day0.md).
    For the exam (a = 1) the day-0 bootstrap fills, dated on session 0, are outside the window."""
    lo, hi = d.sessions[max(a, 1)], d.sessions[b]
    return [f for f in d.fills if lo <= pd.Timestamp(f["fill_date"]) <= hi]


def _wavg_bps(fills: list[dict]) -> float:
    n = np.array([float(f["notional"]) for f in fills])
    bps = np.array([float(f["slippage_bps"]) for f in fills])
    if not fills:
        return float("nan")
    return float((n * bps).sum() / n.sum()) if n.sum() > 0 else 0.0


def rule_a4_a5(d: ForwardData, a: int, b: int, th: dict) -> list[Rule]:
    c = th["common"]
    # A4: window sessions a..b only (day-0 bootstrap fills excluded for every slot; ruling A4_day0)
    in_win = session_fills(d, a, b)
    fills4 = [f for f in in_win if f.get("slippage_bps") is not None]
    missing = [f for f in in_win if f.get("slippage_bps") is None]
    wavg = _wavg_bps(fills4)
    ids = {id(f) for f in in_win}
    before = [f for f in window_fills(d, a, b) if id(f) not in ids and f.get("slippage_bps") is not None]
    note = (f"; {len(before)} fills on session {a - 1} (day-0 bootstrap when a = 1) outside the window, reported "
            f"not judged: {_wavg_bps(before):.2f} bps" if before else "")
    detail = (f"notional-weighted slippage vs official open over {len(fills4)} fills on sessions {a}..{b}"
              + (f"; {len(missing)} fills without an official open (can't be judged)" if missing else "") + note)
    if not fills4 and not missing:
        a4 = Rule("A4", NOT_TESTED, None, c["a4_bps"], "no fill in the window: A4 not evaluable" + note)
    else:
        a4 = Rule("A4", _ok(math.isfinite(wavg) and wavg <= c["a4_bps"] and not missing),
                  wavg if math.isfinite(wavg) else None, c["a4_bps"], detail)
    # A5: unchanged (sessions a−1..b, i.e. the day-0 fills are still judged for an explanation)
    fills = [f for f in window_fills(d, a, b) if f.get("slippage_bps") is not None]
    bad = [f for f in fills if float(f["slippage_bps"]) > c["a5_bps"]]
    unexpl = [f.get("client_order_id") for f in bad if f.get("client_order_id") not in d.explained]
    a5 = Rule("A5", _ok(not unexpl), len(bad), c["a5_bps"],
              f"{len(bad)} fills worse than {c['a5_bps']:g} bps; unexplained: {unexpl}" if bad
              else "no fill worse than 25 bps")
    return [a4, a5]


def _dw(a: dict[str, float], b: dict[str, float]) -> float:
    syms = set(a) | set(b)
    return max((abs(a.get(s, 0.0) - b.get(s, 0.0)) for s in syms), default=0.0)


def rule_a6(d: ForwardData, a: int, b: int, th: dict) -> Rule:
    c = th["common"]
    span = d.sessions[max(a - 1, 0):b]                 # decisions at closes day(a−1)..day(b−1)
    dates = sorted({t for t in (set(d.paper_decisions) | set(d.research_decisions)) if t in span})
    if not dates:
        return Rule("A6", PASS, 1.0, c["a6_share"], "no decision dates in the window")
    ok, disagree, missing = 0, [], []
    for t in dates:
        pw, rw = d.paper_targets.get(t), d.research_targets.get(t)
        if pw is None or rw is None:
            missing.append(str(t.date()))
            continue
        ok += _dw(pw, rw) <= c["a6_dw"] + 1e-12
        if (t in d.paper_decisions) != (t in d.research_decisions):
            disagree.append(str(t.date()))
    share = ok / len(dates)
    unexpl = [x for x in disagree if f"{d.slot} {x}" not in d.explained]
    st = _ok(share >= c["a6_share"] and not unexpl and not missing)
    return Rule("A6", st, share, c["a6_share"],
                f"{ok}/{len(dates)} decision dates with max |Δw| ≤ 2 pts; trade/no-trade disagreements {disagree}, "
                f"unexplained {unexpl}" + (f"; no weights for {missing}" if missing else ""))


def rule_a7(d: ForwardData, a: int, b: int, th: dict, cand: str) -> Rule:
    p = paper_returns(d, a, b)
    r = series_returns(d.rerun_equity, d, a, b, "research re-run equity")
    diff = (p - r).dropna()
    bound = th[cand]["a7_te"]
    if len(diff) != len(p):
        return Rule("A7", FAIL, None, bound, "research re-run missing on some window sessions")
    te = float(diff.std(ddof=1) * math.sqrt(DAYS)) if len(diff) > 1 else float("nan")
    return Rule("A7", _ok(math.isfinite(te) and te <= bound), te, bound,
                "annualized TE research re-run vs dividend-adjusted paper")


def rule_rebalances(d: ForwardData, b: int, th: dict) -> Rule:
    need = th["common"]["min_rebalances"]
    n = sum(1 for t in d.rebalances if d.day0 < t <= d.sessions[b])
    return Rule("A0", _ok(n >= need), n, need, "executed rebalances by the verdict session (§8.1 / G3)")


def section_a(d: ForwardData, a: int, b: int, th: dict, cand: str | None) -> list[Rule]:
    out = rule_a1_a3(d, a, b, th) + rule_a4_a5(d, a, b, th)
    if cand is not None:
        out += [rule_a6(d, a, b, th), rule_a7(d, a, b, th, cand)]
    return out


# ===================================================================== section B
def regime_key(spy_vol: float) -> str:
    return next(f"{lo:.2f}-{hi:.2f}" for lo, hi in REGIMES if lo <= spy_vol < hi)


def vol_blocks(d: ForwardData, n_blocks: int, th: dict, cand: str) -> list[dict]:
    out = []
    for k in range(n_blocks):
        a, b = BLOCK * k + 1, BLOCK * (k + 1)
        if b >= len(d.sessions):
            break
        r = paper_returns(d, a, b)
        s = series_returns(d.spy_tr, d, a, b, "SPY total return")
        v, sv = float(r.std(ddof=1) * math.sqrt(DAYS)), float(s.std(ddof=1) * math.sqrt(DAYS))
        q = th[cand]["vol_regimes"][regime_key(sv)]
        outside = not (q["p2.5"] <= v <= q["p97.5"])
        gross = v > th["common"]["vol_gross_hi"] * q["p99.5"] or v < th["common"]["vol_gross_lo"] * q["p0.5"]
        out.append({"block": k + 1, "sessions": [a, b], "vol": v, "spy_vol": sv, "regime": regime_key(sv),
                    "band": [q["p2.5"], q["p97.5"]], "outside": outside, "gross_breakage": gross})
    return out


def rule_b1(d: ForwardData, n_blocks: int, need: int, th: dict, cand: str) -> Rule:
    blocks = vol_blocks(d, n_blocks, th, cand)
    if len(blocks) < n_blocks:
        return Rule("B1", FAIL, None, need, f"only {len(blocks)} of {n_blocks} complete 63-session blocks")
    n_out = sum(b["outside"] for b in blocks)
    gross = [b["block"] for b in blocks if b["gross_breakage"]]
    return Rule("B1", _ok(n_out < need and not gross), n_out, need,
                f"{n_out} of {len(blocks)} blocks outside their regime band (fail at ≥ {need}); gross breakage in "
                f"blocks {gross}; blocks: " + "; ".join(f"#{b['block']} vol {b['vol']:.2%} in SPY regime "
                                                           f"{b['regime']} band [{b['band'][0]:.2%}, "
                                                           f"{b['band'][1]:.2%}]" for b in blocks))


def _window_series(s: pd.Series | None, d: ForwardData, a: int, b: int, what: str) -> pd.Series:
    s = _forward(s, d, what)
    return s.reindex(d.window(a, b))


def rule_b2(d: ForwardData, a: int, b: int, th: dict, cand: str) -> Rule:
    T = b - a + 1
    t = _window_series(d.turnover, d, a, b, "turnover").fillna(0.0)
    val = float(t.sum() * DAYS / T)
    lo, hi = band_for(th[cand]["turnover"], T)
    return Rule("B2", _ok(lo - 1e-9 <= val <= hi + 1e-9), val, [lo, hi],
                f"annualized two-sided turnover over {T} sessions")


def rule_b3(d: ForwardData, a: int, b: int, th: dict, cand: str) -> Rule:
    T = b - a + 1
    e = _window_series(d.exposure, d, a, b, "exposure")
    lo, hi = band_for(th[cand]["exposure"], T)
    if e.isna().any():
        return Rule("B3", FAIL, None, [lo, hi], f"end-of-day exposure missing on {int(e.isna().sum())} sessions")
    val = float(e.mean())
    lim = [x["detail"] for x in d.hard_limit_breaches if x.get("session") is None or a <= x["session"] <= b]
    return Rule("B3", _ok(lo - 1e-9 <= val <= hi + 1e-9 and not lim), val, [lo, hi],
                f"mean end-of-day exposure over {T} sessions; hard-limit breaches: {lim or 'none'}")


def spy_episodes(beq: pd.Series, thr: float) -> list[tuple]:
    """SPY peak → trough episodes of depth ≥ thr (trough = lowest close before a new high or the last date).
    Same algorithm as the calibration script."""
    eps, pk_d, pk_v, tr_d, tr_v = [], beq.index[0], beq.iloc[0], None, None
    for dt, v in beq.items():
        if v >= pk_v:
            if tr_v is not None and tr_v / pk_v - 1 <= -thr:
                eps.append((pk_d, tr_d, tr_v / pk_v - 1))
            pk_d, pk_v, tr_d, tr_v = dt, v, None, None
        elif tr_v is None or v < tr_v:
            tr_d, tr_v = dt, v
    if tr_v is not None and tr_v / pk_v - 1 <= -thr:
        eps.append((pk_d, tr_d, tr_v / pk_v - 1))
    return eps


def maxdd(eq: pd.Series) -> float:
    return float((eq / eq.cummax() - 1).min())


def rule_b4(d: ForwardData, a: int, b: int, th: dict, cand: str) -> Rule:
    c = th["common"]
    idx = d.sessions[max(a - 1, 0):b + 1]
    spy = _forward(d.spy_tr, d, "SPY total return").reindex(idx)
    r = paper_returns(d, max(a, 1), b)
    strat = pd.concat([pd.Series([1.0], index=idx[:1]), (1 + r).cumprod()])
    eps = spy_episodes(spy, c["b4_fall"])
    if not eps:
        return Rule("B4", NOT_TESTED, None, None, "no SPY fall ≥ 10% inside the window: not tested")
    rows, ok = [], True
    for p, t, depth in eps:
        sdd = maxdd(strat.loc[p:t])
        ratio = sdd / depth
        n = len(spy.loc[p:t]) - 1
        big = depth <= -c["b4_big_fall"] and n >= c["b4_big_sessions"]
        bound = th[cand]["b4_big"] if big else th[cand]["b4_any"]
        good = ratio <= bound + 1e-12
        ok &= good
        rows.append({"peak": str(p.date()), "trough": str(t.date()), "sessions": n, "spy_dd": depth,
                     "strategy_dd": sdd, "ratio": ratio, "bound": bound, "rule": "≥20%/≥20 sessions" if big
                     else "≥10%", "ok": good})
    return Rule("B4", _ok(ok), rows, None, f"{len(rows)} SPY episode(s) ≥ 10%")


# ===================================================================== section C and beta/corr
def c_threshold(diff: pd.Series, D: float, M: float, z: float) -> tuple[float, float]:
    T = len(diff)
    s1 = float(diff.std(ddof=1) * math.sqrt(T)) if T > 1 else 0.0
    nb = T // 5
    sums = diff.iloc[:nb * 5].to_numpy().reshape(nb, 5).sum(axis=1) if nb else np.array([])
    s5 = float(np.std(sums, ddof=1) * math.sqrt(T / 5)) if nb > 1 else 0.0
    sigma = max(s1, s5)
    return -max(M, D * T / DAYS + z * sigma), sigma


def rule_c(d: ForwardData, a: int, b: int, th: dict, cand: str) -> Rule:
    p = paper_returns(d, a, b)
    r = series_returns(d.rerun_equity, d, a, b, "research re-run equity")
    diff = (p - r)
    if diff.isna().any():
        return Rule("C", FAIL, None, None, "research re-run or paper missing on some window sessions")
    G = float((1 + p).prod() - (1 + r).prod())
    thr, sigma = c_threshold(diff, th[cand]["c_drag"], th[cand]["c_floor"], th["common"]["z"])
    return Rule("C", _ok(G >= thr), G, thr, f"cumulative gap paper − re-run over {len(diff)} sessions; σ = {sigma:.4%}"
                                            f", D = {th[cand]['c_drag']:.2%}/yr, M = {th[cand]['c_floor']:.2%}")


def rule_beta_corr(d: ForwardData, a: int, b: int, th: dict, cand: str) -> list[Rule]:
    p = paper_returns(d, a, b)
    s = series_returns(d.spy_tr, d, a, b, "SPY total return")
    beta = float(p.cov(s) / s.var())
    corr = float(p.corr(s))
    bl, bh = th[cand]["beta252"]
    cl, ch = th[cand]["corr252"]
    win = f"sessions {a}-{b}"
    return [Rule("BETA", _ok(bl - 1e-12 <= beta <= bh + 1e-12), beta, [bl, bh], f"beta to SPY, {win}"),
            Rule("CORR", _ok(cl - 1e-12 <= corr <= ch + 1e-12), corr, [cl, ch], f"correlation to SPY, {win}")]


def reported_vs_spy(d: ForwardData, a: int, b: int, control: ForwardData | None) -> dict:
    """Reported, never scored (§7): strategy − SPY total return and paper − slot9 control."""
    p = paper_returns(d, a, b)
    s = series_returns(d.spy_tr, d, a, b, "SPY total return")
    out = {"strategy_return": float((1 + p).prod() - 1), "spy_total_return": float((1 + s).prod() - 1)}
    out["strategy_minus_spy"] = out["strategy_return"] - out["spy_total_return"]
    if control is not None:
        lo, hi = d.sessions[a - 1], d.sessions[b]
        ce = control.paper_equity.loc[lo:hi]
        pe = d.paper_equity.loc[lo:hi]
        if len(ce) >= 2 and ce.index[0] == lo and ce.index[-1] == hi:
            out["paper_minus_control"] = float(pe.iloc[-1] / pe.iloc[0] - ce.iloc[-1] / ce.iloc[0])
            cr = returns(ce, ce.index, control.dividends)
            out["paper_minus_control_dividend_adjusted"] = float(out["strategy_return"] - ((1 + cr).prod() - 1))
    # secondary (AMBIGUITIES "Paper vs live"): regulatory fees a live account pays on the window's sells
    fees = window_live_fees(d, a, b)
    e0 = float(d.paper_equity.reindex(d.sessions).iloc[a - 1])
    out["live_fees_usd"] = fees
    if e0 > 0:
        out["strategy_return_after_live_fees"] = out["strategy_return"] - fees / e0
    out["note"] = "reported only; never a pass/fail criterion (prereg §7)"
    return out


def window_live_fees(d: ForwardData, a: int, b: int) -> float:
    """SEC + FINRA TAF a live account would pay on the sells filled in sessions a..b (paper charges none)."""
    from alpha_bot.monitor.paper_adjust import live_fees

    lo, hi = d.sessions[a - 1], d.sessions[b]
    rows = [{"date": str(pd.Timestamp(f["fill_date"]).date()), "symbol": f.get("symbol"), "side": f.get("side"),
             "qty": f.get("qty"), "price": (float(f.get("notional") or 0.0) / float(f["qty"]))
             if float(f.get("qty") or 0) > 0 else None}
            for f in d.fills if lo < pd.Timestamp(f["fill_date"]) <= hi]
    return round(sum(x["total"] for x in live_fees(rows)), 2)


# ===================================================================== procedure
def executed_rebalances(d: ForwardData, through: int) -> list[pd.Timestamp]:
    return sorted(t for t in d.rebalances if d.day0 < t <= d.sessions[min(through, len(d.sessions) - 1)])


def verdict_session(d: ForwardData, th: dict) -> dict:
    """§8.1, mechanical (no returns involved): session 126 if ≥ 3 executed rebalances by then, else the close of
    the 3rd executed rebalance, at most session 252. `known` is False while it can't be pinned down yet."""
    c = th["common"]
    lo, hi, need = c["min_sessions"], c["max_sessions"], c["min_rebalances"]
    rb = [t for t in d.rebalances if t > d.day0]
    pos = {t: i for i, t in enumerate(d.sessions)}
    nums = sorted(pos[t] for t in rb if t in pos)
    if len(nums) >= need:
        n = max(lo, nums[need - 1])
        if n <= hi:
            return {"session": n, "known": True, "extended": n > lo, "rebalances_ok": True}
        return {"session": hi, "known": True, "extended": True, "rebalances_ok": False}
    elapsed = d.n_sessions
    if elapsed >= hi:
        return {"session": hi, "known": True, "extended": True, "rebalances_ok": False}
    # fewer than 3 so far: the verdict session is not before max(126, next session); not known yet
    return {"session": max(lo, elapsed + 1), "known": False, "extended": elapsed >= lo, "rebalances_ok": False}


def control_void(control: ForwardData, through: pd.Timestamp, th: dict) -> dict:
    """§8.4: slot9 fails A1–A4 over its own sessions up to `through` → the exam is suspended for everyone."""
    n = int(control.sessions.searchsorted(through, side="right")) - 1
    n = min(n, control.n_sessions)
    if n < 2:
        return {"void": False, "rules": [], "note": "control has < 2 sessions"}
    rules = rule_a1_a3(control, 1, n, th) + rule_a4_a5(control, 1, n, th)[:1]     # A1–A4 only
    out = {"void": any(r.status == FAIL for r in rules), "sessions": n, "rules": [r.as_dict() for r in rules]}
    if rules[-1].status == NOT_TESTED:      # ruling A4_day0: no fill after day 0 → not evaluable, not void
        out["note"] = "control A4 not evaluable (no fill after day 0); void is decided on A1–A3"
    return out


def evaluate_exam(cand: str, d: ForwardData, th: dict, control: ForwardData | None = None,
                  n: int | None = None) -> dict:
    """The §8 verdict on sessions 1..n (n = the verdict session). PASS needs every item of A, B1–B3, B4 if tested,
    and C; the control void check comes first."""
    vs = verdict_session(d, th)
    n = n if n is not None else vs["session"]
    if d.n_sessions < n:
        raise ExamRefused(f"{cand}: {d.n_sessions} sessions with paper equity, the verdict needs {n}")
    out: dict[str, Any] = {"candidate": cand, "slot": d.slot, "day0": str(d.day0.date()), "verdict_session": n,
                           "verdict_date": str(d.sessions[n].date()), "extended": vs["extended"]}
    if control is not None:
        cv = control_void(control, d.sessions[n], th)
        out["control"] = cv
        if cv["void"]:
            out.update(result=SUSPENDED, rules=[],
                       note="slot9 control failed A1–A4: platform-wide fault, exam suspended for all candidates "
                            "until fixed; clocks restart (§8.4). Not a fail.")
            return out
    rules = [rule_rebalances(d, n, th)] + section_a(d, 1, n, th, cand)
    blocks = n // BLOCK
    rules.append(rule_b1(d, blocks, th["common"]["vol_need"]["verdict"], th, cand))
    rules += [rule_b2(d, 1, n, th, cand), rule_b3(d, 1, n, th, cand), rule_b4(d, 1, n, th, cand),
              rule_c(d, 1, n, th, cand)]
    failed = [r.id for r in rules if r.status == FAIL]
    out["rules"] = [r.as_dict() for r in rules]
    out["result"] = FAIL if failed else PASS
    out["failed"] = failed
    out["reported_vs_spy"] = reported_vs_spy(d, 1, n, control)
    out["actions"] = actions(cand, out["result"], failed, live=False)
    return out


REVIEWS = {"review12": {"session": 252, "a": (1, 252), "blocks": 4, "c": (1, 252)},
           "review24": {"session": 504, "a": (253, 504), "blocks": 8, "c": (1, 504)}}


def evaluate_review(cand: str, which: str, d: ForwardData, th: dict, control: ForwardData | None = None,
                    live: bool = False) -> dict:
    """§10: demote if any of A1–A7, B1 vol (≥ 2 of 4 / ≥ 3 of 8 blocks or gross breakage), B2/B3 252 bands,
    beta/corr bands, any tested B4 episode, or C fails."""
    spec = REVIEWS[which]
    n = spec["session"]
    if d.n_sessions < n:
        raise ExamRefused(f"{cand}: {which} needs {n} sessions, {d.n_sessions} so far")
    a, b = spec["a"]
    out: dict[str, Any] = {"candidate": cand, "slot": d.slot, "review": which, "day0": str(d.day0.date()),
                           "session": n, "date": str(d.sessions[n].date())}
    if control is not None:
        cv = control_void(control, d.sessions[n], th)
        out["control"] = cv
        if cv["void"]:
            out.update(result=SUSPENDED, rules=[], note="slot9 control failed A1–A4: review suspended (§8.4)")
            return out
    rules = section_a(d, a, b, th, cand)
    rules.append(rule_b1(d, spec["blocks"], th["common"]["vol_need"][which], th, cand))
    rules += [rule_b2(d, a, b, th, cand), rule_b3(d, a, b, th, cand)]
    rules += rule_beta_corr(d, a, b, th, cand)
    rules.append(rule_b4(d, 1, n, th, cand))
    rules.append(rule_c(d, spec["c"][0], spec["c"][1], th, cand))
    failed = [r.id for r in rules if r.status == FAIL]
    out.update(rules=[r.as_dict() for r in rules], failed=failed, result=FAIL if failed else PASS,
               reported_vs_spy=reported_vs_spy(d, a, b, control))
    out["actions"] = actions(cand, out["result"], failed, live=live)
    return out


def actions(cand: str, result: str, failed: list[str], live: bool) -> list[str]:
    """§9/§10 consequences. The evaluator records them; it never edits config or touches orders."""
    if result != FAIL:
        return ["PASS satisfies GO_LIVE G1 only; G2–G9 and Jeff's dated approval (G9) still apply"] \
            if result == PASS else []
    slot = CANDIDATES[cand]["slot"]
    out = [f"demote {CANDIDATES[cand]['label']} to virtual (config/paper_slots.yml virtual list); permanently "
           f"ineligible for live money in this form; {slot} may be reused"]
    if live:
        if any(f.startswith("A") for f in failed):
            out.append("live: implementation (A) failure is a bug: Claude may set the kill switch to `halt` "
                       "(GO_LIVE Part E)")
        if any(not f.startswith("A") for f in failed):
            out.append("live: B/C failure → ISSUES.md Needs Jeff: recommend stopping live trading (Jeff's call)")
    return out


def status(cand: str, d: ForwardData | None, th: dict, offline: bool = False) -> dict:
    """Progress and provisional readings. NOT A VERDICT: nothing here passes or fails a candidate."""
    out: dict[str, Any] = {"candidate": cand, "label": CANDIDATES[cand]["label"], "slot": CANDIDATES[cand]["slot"],
                           "banner": "PROVISIONAL, NOT A VERDICT (prereg §8: single shot at the verdict session)"}
    if d is None or len(d.sessions) == 0:
        out["state"] = "no fills yet"
        return out
    n = d.n_sessions
    vs = verdict_session(d, th)
    out.update(day0=str(d.day0.date()), sessions_elapsed=n,
               executed_rebalances=len(executed_rebalances(d, n)), complete_blocks=n // BLOCK,
               verdict_session=vs["session"], verdict_session_known=vs["known"],
               problems=d.problems[:20])
    if vs["session"] < len(d.sessions):
        out["verdict_date"] = str(d.sessions[vs["session"]].date())
    out["earliest_verdict"] = "after the close of session 126 and a fresh independent audit"
    if offline or n < 2:
        return out
    readings = []
    for fn in (lambda: section_a(d, 1, n, th, cand) if d.rerun_equity is not None else
               rule_a1_a3(d, 1, n, th) + rule_a4_a5(d, 1, n, th),
               lambda: [rule_b1(d, n // BLOCK, th["common"]["vol_need"]["verdict"], th, cand)] if n >= BLOCK else [],
               lambda: [rule_b2(d, 1, n, th, cand), rule_b3(d, 1, n, th, cand)] if d.exposure is not None else [],
               lambda: [rule_b4(d, 1, n, th, cand)],
               lambda: [rule_c(d, 1, n, th, cand)] if d.rerun_equity is not None else []):
        try:
            readings += fn()
        except Exception as e:  # noqa: BLE001 - status is informational; show what's computable
            readings.append(Rule("?", "n/a", None, None, f"{type(e).__name__}: {e}"))
    word = {PASS: "within bound so far", FAIL: "outside bound so far", NOT_TESTED: "not tested so far"}
    out["provisional"] = [{**r.as_dict(), "status": word.get(r.status, r.status)} for r in readings]
    if n < th["common"]["min_sessions"]:
        out["provisional_note"] = (f"only {n} of {th['common']['min_sessions']} sessions: B2/B3 compare a partial "
                                   "window with the 126-session band; readings are informational only")
    return out


# ===================================================================== single-shot record, audit, git
def log_path(out_dir: Path = OUT_DIR) -> Path:
    return out_dir / LOG_NAME


def read_log(out_dir: Path = OUT_DIR) -> list[dict]:
    p = log_path(out_dir)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def prior_record(cand: str, kind: str, day0: str, out_dir: Path = OUT_DIR) -> dict | None:
    """The logged verdict/review (or suspension) for this candidate and clock, if any."""
    for r in read_log(out_dir):
        if r.get("candidate") == cand and r.get("kind") == kind and r.get("day0") == day0:
            return r
    return None


def count_restarts(entries: list[dict]) -> int:
    """§8.3 implementation-fault restarts (at most 2); §8.4 control-void restarts (kind=control_void) don't count."""
    return sum(1 for e in entries if e.get("kind") != "control_void")


def append_record(rec: dict, out_dir: Path = OUT_DIR) -> Path:
    """Append-only: one JSON line per verdict/review/suspension; never rewrites earlier lines."""
    out_dir.mkdir(parents=True, exist_ok=True)
    p = log_path(out_dir)
    with p.open("a") as f:
        f.write(json.dumps(_clean(rec), sort_keys=True) + "\n")
    return p


def load_restarts(out_dir: Path = OUT_DIR) -> dict[str, list[dict]]:
    """§8.3/§8.4 clock restarts: {candidate: [{"after": YYYY-MM-DD, "reason": ..., "issue": ...}]}. A restart
    puts day 0 at the first fill session on or after `after`."""
    p = out_dir / RESTARTS_NAME
    return json.loads(p.read_text()) if p.exists() else {}


AUDIT_RE = {"date": re.compile(r"^Audit date:\s*(\d{4}-\d{2}-\d{2})\s*$", re.M),
            "commit": re.compile(r"^Evaluator commit:\s*([0-9a-f]{7,40})\s*$", re.M),
            "cands": re.compile(r"^Candidates:\s*(.+?)\s*$", re.M),
            "verdict": re.compile(r"^Audit verdict:\s*CLEARED\s*$", re.M)}


def find_audit(cand: str, on_or_after: date, evaluator_sha: str, audit_dir: Path = AUDIT_DIR,
               is_committed: Callable[[Path], bool] | None = None) -> Path | None:
    """A fresh independent audit (CLAUDE.md §6) for this candidate, dated on/after the verdict session, of the
    evaluator commit actually used, with verdict CLEARED and committed to git."""
    if not audit_dir.exists():
        return None
    for p in sorted(audit_dir.glob("*forward_exam*.md")):
        t = p.read_text(errors="replace")
        md, mc, mk = AUDIT_RE["date"].search(t), AUDIT_RE["commit"].search(t), AUDIT_RE["cands"].search(t)
        if not (md and mc and mk and AUDIT_RE["verdict"].search(t)):
            continue
        cands = {x.strip().lower() for x in re.split(r"[,\s]+", mk.group(1)) if x.strip()}
        if cand not in cands and "all" not in cands:
            continue
        if date.fromisoformat(md.group(1)) < on_or_after:
            continue
        if not evaluator_sha or not evaluator_sha.startswith(mc.group(1)):
            continue
        if is_committed is not None and not is_committed(p):
            continue
        return p
    return None


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=30)


def committed_clean(path: Path) -> bool:
    rel = str(Path(path).resolve().relative_to(ROOT.resolve()))
    if _git("ls-files", "--error-unmatch", "--", rel).returncode != 0:
        return False
    return not _git("status", "--porcelain", "--", rel).stdout.strip()


def evaluator_commit() -> str:
    """The last commit that touched the evaluator files (what an audit must name)."""
    return _git("log", "-1", "--format=%H", "--", *EVALUATOR_FILES).stdout.strip()


def check_reproducible() -> dict:
    """Verdicts only from committed, unmodified evaluator + prereg + calibration files."""
    files = [PREREG_PATH, CALIB_PATH] + [ROOT / f for f in EVALUATOR_FILES]
    dirty = [str(p.relative_to(ROOT)) for p in files if not committed_clean(p)]
    if dirty:
        raise ExamRefused(f"not committed or modified: {dirty} (a verdict must be reproducible from a commit)")
    return {"evaluator_commit": evaluator_commit(), "head": _git("rev-parse", "HEAD").stdout.strip(),
            "prereg_sha256": hashlib.sha256(PREREG_PATH.read_bytes()).hexdigest(),
            "calibration_sha256": hashlib.sha256(CALIB_PATH.read_bytes()).hexdigest()}


def spec_check(cand: str, slot_cfg: Any) -> str | None:
    """§9: a strategy/param/account change ends the exam. Returns the reason, or None if the spec is frozen."""
    spec = CANDIDATES[cand] if cand in CANDIDATES else CONTROL
    if slot_cfg is None:
        return f"{spec['slot']} is not in config/paper_slots.yml"
    diffs = []
    if slot_cfg.strategy != spec["strategy"]:
        diffs.append(f"strategy {slot_cfg.strategy} ≠ {spec['strategy']}")
    if dict(slot_cfg.params or {}) != spec["params"]:
        diffs.append(f"params {slot_cfg.params} ≠ {spec['params']}")
    if slot_cfg.account != spec["account"]:
        diffs.append(f"account {slot_cfg.account} ≠ {spec['account']}")
    if slot_cfg.order_policy != "collar" or abs(slot_cfg.collar_pct - spec["collar_pct"]) > 1e-12:
        diffs.append(f"order policy {slot_cfg.order_policy} {slot_cfg.collar_pct} ≠ collar {spec['collar_pct']}")
    return "; ".join(diffs) or None


def take_verdict(cand: str, d: ForwardData, th: dict, control: ForwardData | None, *, today: date,
                 out_dir: Path = OUT_DIR, audit_dir: Path = AUDIT_DIR, repro: dict | None = None,
                 is_committed: Callable[[Path], bool] | None = committed_clean, kind: str = "verdict",
                 live: bool = False) -> dict:
    """The single-shot verdict (kind="verdict") or a §10 review (kind="review12"/"review24"). Refusals come
    before any return is computed: timing (sessions and rebalance counts only), the record, the audit."""
    day0 = str(d.day0.date())
    if kind == "verdict":
        vs = verdict_session(d, th)
        if not vs["known"]:
            nr = len(executed_rebalances(d, d.n_sessions))
            raise ExamRefused(f"{cand}: too early. {d.n_sessions} sessions elapsed, {nr} executed rebalances; the "
                              f"verdict session is ≥ {vs['session']} (§8.1)")
        n = vs["session"]
    else:
        v = prior_record(cand, "verdict", day0, out_dir)
        if v is None or v.get("result") != PASS:
            raise ExamRefused(f"{cand}: §10 reviews run after a logged PASS verdict on this clock")
        n = REVIEWS[kind]["session"]
    if d.n_sessions < n:
        when = f" ({d.sessions[n].date()})" if n < len(d.sessions) else ""
        raise ExamRefused(f"{cand}: too early. {kind} at session {n}{when}; {d.n_sessions} sessions with paper "
                          "equity so far")
    vdate = d.sessions[n].date()
    if today <= vdate:
        raise ExamRefused(f"{cand}: too early. {kind} session {n} closes on {vdate}; run it after that close")
    prev = prior_record(cand, kind, day0, out_dir)
    if prev is not None and prev.get("result") == SUSPENDED:
        raise ExamRefused(f"{cand}: the exam was suspended on this clock (control void, §8.4): fix the platform fault, "
                          f"then restart the clocks in reports/forward_exam/{RESTARTS_NAME} (kind control_void)")
    if prev is not None:
        raise ExamRefused(f"{cand}: a {kind} is already logged for this clock (day 0 {day0}) on "
                          f"{prev.get('logged_at')}: single shot, no re-checking (§8.2)")
    repro = repro if repro is not None else check_reproducible()
    sha = repro.get("evaluator_commit", "")
    audit = find_audit(cand, vdate, sha, audit_dir, is_committed)
    if audit is None:
        raise ExamRefused(f"{cand}: no fresh independent audit (CLAUDE.md §6). Needs research/audit/*forward_exam*.md "
                          f"with 'Audit date:' ≥ {vdate}, 'Evaluator commit:' = {sha[:12]}, "
                          f"'Candidates:' incl. {cand}, 'Audit verdict: CLEARED', committed")
    res = evaluate_exam(cand, d, th, control, n) if kind == "verdict" else \
        evaluate_review(cand, kind, d, th, control, live=live)
    rec = {"exam": EXAM_ID, "kind": kind, "candidate": cand, "slot": d.slot, "day0": day0, "session": n,
           "session_date": str(vdate), "result": res["result"], "failed": res.get("failed", []),
           "logged_at": datetime.now(UTC).isoformat(timespec="seconds"), "audit": _rel(audit), **repro}
    append_record(rec, out_dir)
    res["record"] = rec
    res["ambiguities"] = AMBIGUITIES
    res["provenance"] = d.provenance
    stem = f"{cand}_{kind}_{day0}"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{stem}.json").write_text(json.dumps(_clean(res), indent=1, sort_keys=True) + "\n")
    (out_dir / f"{stem}.md").write_text(render(res))
    return res


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(p)


def render(res: dict) -> str:
    L = [f"# Forward exam {EXAM_ID}: {res['candidate']} {res.get('review', 'verdict')} = **{res['result']}**", ""]
    L.append(f"Slot {res['slot']}, day 0 {res['day0']}, session {res.get('verdict_session', res.get('session'))} "
             f"({res.get('verdict_date', res.get('date'))}).")
    if res.get("note"):
        L += ["", res["note"]]
    L += ["", "| Rule | Result | Value | Bound | Detail |", "|---|---|---|---|---|"]
    for r in res.get("rules", []):
        v = r["value"] if not isinstance(r["value"], list) else f"{len(r['value'])} rows"
        L.append(f"| {r['id']} | {r['status']} | {v} | {r['bound']} | {str(r['detail']).replace('|', '/')} |")
    if res.get("reported_vs_spy"):
        L += ["", "Reported, not scored: " + json.dumps(_clean(res["reported_vs_spy"]))]
    if res.get("actions"):
        L += ["", "Actions: " + "; ".join(res["actions"])]
    if res.get("ambiguities"):
        L += ["", "## Readings of ambiguous prereg text (conservative)", ""] + [f"- {a}" for a in res["ambiguities"]]
    return "\n".join(L) + "\n"


# ===================================================================== assembly from paper records + bars
def explained_tokens(paths: list[Path]) -> set[str]:
    """Client order ids and '<slot> <date>' tokens written in ISSUES.md / docs/history (A5/A6 explanations)."""
    toks: set[str] = set()
    for p in paths:
        if not p.exists():
            continue
        t = p.read_text(errors="replace")
        toks |= set(re.findall(r"ab-\d{8}-[\w.-]+", t))
        toks |= {f"{m.group(1)} {m.group(2)}" for m in re.finditer(r"\b(slot\d+)\s+(\d{4}-\d{2}-\d{2})\b", t)}
    return toks


def default_explanation_files() -> list[Path]:
    return [ROOT / "ISSUES.md"] + sorted((ROOT / "docs" / "history").glob("*.md"))


def dividends_per_share(split: pd.DataFrame, tr: pd.DataFrame) -> pd.Series:
    """Cash dividend per share on each ex-date, from the step of the total-return factor F = TR close / split close:
    F(prev)/F(ex) = 1 − y, D = y × split close(prev)."""
    s, t = split["close"].astype(float), tr["close"].astype(float).reindex(split.index)
    f = (t / s).dropna()
    f = f[f > 0]
    y = 1 - f.shift(1) / f
    prev = s.reindex(f.index).shift(1)
    dps = (y * prev).dropna()
    return dps[y.reindex(dps.index) > 1e-6]


def exposure_of(cand: str | None, values: dict[str, float], equity: float) -> float:
    if equity <= 0:
        return float("nan")
    if cand == "b1":
        return values.get("SPY", 0.0) / equity
    risky = {s: v for s, v in values.items() if s != CASH_SYMBOL}
    if cand == "growth":
        return sum(v * LEVERAGE.get(s, 1) for s, v in risky.items()) / equity
    return sum(risky.values()) / equity


def first_fill_session(fills: list[dict], after: date | None = None) -> pd.Timestamp | None:
    ds = sorted(pd.Timestamp(f["fill_date"]) for f in fills if float(f.get("qty") or 0) > 0
                and (after is None or pd.Timestamp(f["fill_date"]).date() >= after))
    return ds[0] if ds else None


def assemble_slot(slot: str, state: dict, reports: dict[str, dict], split_bars: dict[str, pd.DataFrame],
                  tr_bars: dict[str, pd.DataFrame], *, cand: str | None, rerun: dict | None = None,
                  explained: set[str] | None = None, restart_after: date | None = None,
                  shadow_policy: Any = None, slippage_bps: float = 5.0) -> ForwardData | None:
    """Build `ForwardData` from one slot's engine state + daily reports, split-adjusted and total-return bars
    (SPY must be in both), and an optional research re-run (`research_rerun` output). Read-only."""
    from alpha_bot.execution.rebalance import RebalanceConfig
    from alpha_bot.execution.shadow import simulate_equity

    fills = list(state.get("shadow_fills") or [])
    day0 = first_fill_session(fills, restart_after)
    if day0 is None:
        return None
    spy_tr = tr_bars["SPY"]["close"].astype(float).sort_index()
    cal = spy_tr.index[spy_tr.index >= day0]
    problems: list[str] = []
    if len(cal) == 0 or cal[0] != day0:
        problems.append(f"no SPY bar on day 0 {day0.date()}")
        return None
    eq_log = pd.Series({pd.Timestamp(k): float(v) for k, v in (state.get("equity_log") or {}).items()
                        if v is not None}, dtype=float).sort_index()
    paper = eq_log.reindex(cal)
    gaps = [str(t.date()) for t in cal if pd.isna(paper.get(t))]
    if gaps:
        problems.append(f"paper equity missing on {len(gaps)} sessions (first {gaps[:3]})")
    fills = [f for f in fills if pd.Timestamp(f["fill_date"]) >= day0]
    # holdings at each close (reports are pre-open snapshots: cross-checked below). The engine's `baseline` is the
    # broker's share count taken at a run's pre-open reconciliation (execution/state.py), i.e. AFTER every fill
    # dated before its `as_of` day; the holdings before the first fill are baseline − Σ those signed fills, and
    # each fill is then added on its fill date (paper_adjust.start_from_baseline).
    from alpha_bot.monitor.paper_adjust import start_from_baseline

    base = start_from_baseline(state.get("baseline"), [{"date": f["fill_date"], **f} for f in
                                                       state.get("shadow_fills") or []])
    all_fills = sorted(state.get("shadow_fills") or [], key=lambda f: f["fill_date"])
    syms = sorted(set(base) | {f["symbol"] for f in all_fills} | {"SPY"})
    close = pd.DataFrame({s: split_bars[s]["close"] for s in syms if s in split_bars}).sort_index()
    allcal = close.index
    held = pd.DataFrame(0.0, index=allcal, columns=syms)
    for s, q in base.items():
        held[s] += q
    pre = {s: q for s, q in base.items() if abs(q) > 1e-6}
    if pre and not ((state.get("start") or {}).get("positions_value") or {}):
        problems.append(f"baseline − fills implies {pre} before the first fill, but the slot started in cash")
    for f in all_fills:
        t = pd.Timestamp(f["fill_date"])
        sign = 1.0 if f["side"] == "buy" else -1.0
        held.loc[held.index >= t, f["symbol"]] += sign * float(f["qty"])
    for k, rep in sorted(reports.items()):
        t = pd.Timestamp(k)
        pos = rep.get("positions")
        if not isinstance(pos, dict) or t not in held.index or t < day0:
            continue
        i = held.index.get_loc(t)
        prev = held.iloc[i - 1] if i > 0 else held.iloc[0] * 0
        for s, p in pos.items():
            q = float(p.get("qty") or 0.0)
            if abs(prev.get(s, 0.0) - q) > 1e-6 * max(1.0, abs(q)):
                problems.append(f"{k}: report position {s} {q} vs fills-implied {prev.get(s, 0.0):.6f}")
    # dividends paper would have received (shares held at the prior close × cash dividend on the ex-date)
    div = pd.Series(0.0, index=cal)
    for s in syms:
        if s not in split_bars or s not in tr_bars:
            continue
        dps = dividends_per_share(split_bars[s], tr_bars[s])
        for t, v in dps.items():
            if t in div.index and t > day0:
                i = held.index.get_loc(t)
                div[t] += float(held[s].iloc[i - 1]) * float(v)
    # turnover and end-of-day exposure, hard limits
    turn = pd.Series(0.0, index=cal)
    for f in fills:
        t = pd.Timestamp(f["fill_date"])
        if t in turn.index and t > day0:
            prev_eq = paper.shift(1).get(t)
            if prev_eq and not pd.isna(prev_eq):
                turn[t] += float(f.get("notional") or 0.0) / float(prev_eq)
    expo = pd.Series(np.nan, index=cal)
    breaches: list[str] = []
    pos_of = {t: i for i, t in enumerate(cal)}
    for t in cal:
        e = paper.get(t)
        if e is None or pd.isna(e) or t not in close.index:
            continue
        vals = {s: float(held.at[t, s]) * float(close.at[t, s]) for s in syms
                if s in close and not pd.isna(close.at[t, s]) and held.at[t, s] != 0}
        expo[t] = exposure_of(cand, vals, e)
        if any(held.at[t, s] < -1e-9 for s in syms):
            breaches.append({"session": pos_of[t], "detail": f"{t.date()}: short position"})
        if sum(abs(v) for v in vals.values()) > e * (1 + 1e-6):
            breaches.append({"session": pos_of[t], "detail": f"{t.date()}: gross "
                             f"{sum(abs(v) for v in vals.values()) / e:.4f} > 100% of equity (borrowing)"})
        if cand == "b1" and vals.get("SPY", 0.0) > e * (1 + 1e-9):
            breaches.append({"session": pos_of[t], "detail": f"{t.date()}: SPY weight > 100%"})
    # decisions, prevailing paper targets, executed rebalances
    decs = sorted(state.get("decisions") or [], key=lambda x: x["fill_date"])
    paper_dec, paper_tgt, rebal = {}, {}, []
    for dd in decs:
        k = pos_of.get(pd.Timestamp(dd["fill_date"]))
        if cand == "growth" and sum(w * LEVERAGE.get(s, 1) for s, w in dd["weights"].items() if s != CASH_SYMBOL) \
                > 2.5 + 1e-9:
            breaches.append({"session": k, "detail": f"target {dd['decision_date']}: gross underlying > 2.5"})
        if cand == "b1" and dd["weights"].get("SPY", 0.0) > 1.0 + 1e-9:
            breaches.append({"session": k, "detail": f"target {dd['decision_date']}: SPY > 100%"})
        if dd.get("reason") in ("rebalance_day", "resume", "bootstrap"):
            paper_dec[pd.Timestamp(dd["decision_date"])] = dict(dd["weights"])
    for rep in reports.values():
        dec = rep.get("decision") or {}
        if dec.get("is_decision_day") and rep.get("decision_date"):
            paper_dec.setdefault(pd.Timestamp(rep["decision_date"]), None)    # decided but weights not logged
    cur = None
    known = sorted(t for t, w in paper_dec.items() if w is not None)
    j = 0
    for t in cal:
        while j < len(known) and known[j] <= t:
            cur = paper_dec[known[j]]
            j += 1
        if cur is not None:
            paper_tgt[t] = cur
    for i, dd in enumerate(decs):
        if dd.get("reason") not in ("rebalance_day", "resume"):
            continue
        lo = pd.Timestamp(dd["fill_date"])
        hi = pd.Timestamp(decs[i + 1]["fill_date"]) if i + 1 < len(decs) else pd.Timestamp.max
        if any(lo <= pd.Timestamp(f["fill_date"]) < hi and float(f.get("qty") or 0) > 0 for f in fills):
            rebal.append(lo)
    paper_dec = {t: (w if w is not None else paper_tgt.get(t, {})) for t, w in paper_dec.items() if t >= day0}
    # shadow simulator (the engine's own G3 replay), restricted to the window
    shadow = None
    st0 = state.get("start")
    if st0:
        rc = (next((r for _, r in sorted(reports.items(), reverse=True) if r.get("rebalance_config")), {}) or {}
              ).get("rebalance_config") or {}
        rcfg = RebalanceConfig(**{k: rc[k] for k in ("min_notional", "band", "cash_buffer", "min_fractional_notional",
                                                     "order_style", "qty_decimals") if k in rc})
        sim_sessions = allcal[allcal >= pd.Timestamp(st0["session"])]
        try:
            sim = simulate_equity(st0, decs, split_bars, sim_sessions, rcfg, slippage_bps, policy=shadow_policy)
            shadow = sim.reindex(cal)
        except Exception as e:  # noqa: BLE001 - reported as a data problem, A1–A3 then fail closed
            problems.append(f"shadow simulator failed: {type(e).__name__}: {e}")
    rr_eq = rr_dec = rr_tgt = None
    if rerun is not None:
        rr_eq = rerun["equity"].reindex(cal)
        rr_dec, rr_tgt = rerun["decisions"], rerun["targets"]
    return ForwardData(slot=slot, sessions=cal, paper_equity=paper.dropna(), spy_tr=spy_tr.loc[day0:],
                       dividends=div, shadow_equity=shadow.dropna() if shadow is not None else None,
                       rerun_equity=rr_eq.dropna() if rr_eq is not None else None, fills=fills, turnover=turn,
                       exposure=expo, hard_limit_breaches=breaches, paper_decisions=paper_dec,
                       paper_targets=paper_tgt, research_decisions=rr_dec or {}, research_targets=rr_tgt or {},
                       rebalances=rebal, explained=explained or set(), problems=problems,
                       provenance={"day0": str(day0.date()), "restart_after": str(restart_after) if restart_after
                                   else None, "symbols": syms})


def day0_weights(state: dict, split_bars: dict[str, pd.DataFrame], day0: pd.Timestamp) -> dict[str, float]:
    """Paper holdings weights at the day-0 close, priced at the split close: the holdings before the first fill
    (`paper_adjust.start_from_baseline`: the engine's `baseline` is the broker count AFTER every fill dated before
    its `as_of` day, so those fills come off it, as in `assemble_slot`) + the fills ≤ day 0."""
    from alpha_bot.monitor.paper_adjust import start_from_baseline

    fills = state.get("shadow_fills") or []
    q = start_from_baseline(state.get("baseline"), [{"date": f["fill_date"], **f} for f in fills])
    for f in fills:
        if pd.Timestamp(f["fill_date"]) <= day0:
            q[f["symbol"]] = q.get(f["symbol"], 0.0) + (1 if f["side"] == "buy" else -1) * float(f["qty"])
    eq = float((state.get("equity_log") or {}).get(str(day0.date())) or 0.0)
    vals = {s: n * float(split_bars[s]["close"].loc[day0]) for s, n in q.items() if s in split_bars and n}
    eq = eq or sum(vals.values())
    return {s: v / eq for s, v in vals.items()} if eq > 0 else {}


def research_rerun(adapter: Any, tr_bars: dict[str, pd.DataFrame], symbols: list[str], day0: pd.Timestamp,
                   end: pd.Timestamp, start_weights: dict[str, float], lookback: int, *, bps: float = 5.0,
                   band: float = 0.002, bench: str = "SPY") -> dict:
    """§4 research re-run: the frozen strategy's own decisions at each close t in [day0, end) from the last
    `lookback` total-return sessions ≤ t (`adapter.decide`, the research class's `weights`), simulated by
    `run_vector_backtest` at `bps` with `band`, starting from the paper slot's day-0 weights (decided at the
    close before day 0, filled at the day-0 open). Metrics may only use the equity from day 0 on."""
    from alpha_bot.backtest.vector import run_vector_backtest

    idx = tr_bars[bench].index.sort_values()
    before = idx[idx < day0]
    if not len(before):
        raise ValueError("no session before day 0 in the total-return bars")
    pre = before[-1]
    W = pd.DataFrame(0.0, index=idx, columns=sorted(set(symbols) | set(start_weights)))
    for s, w in start_weights.items():
        W.at[pre, s] = w
    reb = [pre]
    decisions, targets = {}, {}
    for t in idx[(idx >= day0) & (idx < end)]:
        pos = idx.get_loc(t)
        lo = idx[max(0, pos - lookback + 1)]
        bars = {s: df.loc[lo:t] for s, df in tr_bars.items() if s in set(symbols) | {bench}}
        dec = adapter.decide(bars, symbols, t, idx, bench)
        targets[t] = dict(dec.weights)
        if dec.is_decision_day:
            decisions[t] = dict(dec.weights)
            for s in W.columns:
                W.at[t, s] = dec.weights.get(s, 0.0)
            reb.append(t)
    opens = pd.DataFrame({s: tr_bars[s]["open"] for s in W.columns}).reindex(idx)
    closes = pd.DataFrame({s: tr_bars[s]["close"] for s in W.columns}).reindex(idx)
    res = run_vector_backtest(W, opens, closes, slippage_bps=bps, band=band, start=pre, end=end,
                              rebalance=pd.DatetimeIndex(reb))
    eq = res.equity.loc[day0:end]
    return {"equity": eq, "decisions": decisions, "targets": targets, "bps": bps, "band": band}


def offline_progress(cand: str, state: dict | None, today: date, restart_after: date | None = None) -> dict:
    """Progress from the engine state alone (no market data): day 0, sessions elapsed, executed rebalances and the
    projected session-126 date on the NYSE calendar fallback. Never a reading of any rule."""
    from alpha_bot.monitor.records import sessions as nyse_sessions

    spec = CANDIDATES.get(cand) or CONTROL
    out: dict[str, Any] = {"candidate": cand, "label": spec["label"], "slot": spec["slot"]}
    fills = list((state or {}).get("shadow_fills") or [])
    d0 = first_fill_session(fills, restart_after)
    if d0 is None:
        out["state"] = "no fills yet: the clock starts at the close of the first fill session"
        return out
    log = sorted((state or {}).get("equity_log") or {})
    last = date.fromisoformat(log[-1]) if log else d0.date()
    horizon = max(today, d0.date())
    # a year ahead; Feb 29 has no twin next year (date.replace raised ValueError on 2028-02-29)
    cal, src = nyse_sessions(d0.date(), date(horizon.year + 1, horizon.month,
                                             28 if (horizon.month, horizon.day) == (2, 29) else horizon.day))
    cal = [x for x in cal if x > d0.date()]
    elapsed = sum(1 for x in cal if x <= last)
    decs = sorted((state or {}).get("decisions") or [], key=lambda x: x["fill_date"])
    filled = {f["fill_date"] for f in fills if float(f.get("qty") or 0) > 0}
    rb = 0
    for i, dd in enumerate(decs):
        if dd.get("reason") in ("rebalance_day", "resume") and dd["fill_date"] > str(d0.date()):
            hi = decs[i + 1]["fill_date"] if i + 1 < len(decs) else "9999-12-31"
            rb += any(dd["fill_date"] <= x < hi for x in filled)
    out.update(day0=str(d0.date()), sessions_elapsed=elapsed, executed_rebalances=rb,
               session_126_date=str(cal[125]) if len(cal) > 125 else None, calendar=src,
               note="verdict at session 126 if ≥ 3 executed rebalances by then, else at the close of the 3rd (at "
                    "most session 252); the earliest PASS is the day after session 126, after the audit")
    return out
