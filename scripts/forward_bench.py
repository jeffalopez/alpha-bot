"""FWD-BENCH evaluator (`research/prereg/forward_bench_2026-11.md`, §10: "scripts/forward_bench.py ... implements
this file and may not change any number in it").

    PYTHONPATH=src .venv/bin/python scripts/forward_bench.py status  [--offline] [--root DIR | --ref REF] [--today D]
    PYTHONPATH=src .venv/bin/python scripts/forward_bench.py look1   --single-shot [--ended NAME=REASON ...]
    PYTHONPATH=src .venv/bin/python scripts/forward_bench.py verdict --single-shot [--ended NAME=REASON ...]

Ledgers are read-only: by default `state/virtual/bench_*.json` and `reports/virtual/bench_*/equity.csv` are
extracted from `origin/paper-reports` with `git archive` into a temporary directory (`--ref`), or `--root` points at
an existing paper-reports checkout. Nothing there is ever written. BIL (and a SPY cross-check) come from Alpaca
total-return (`adjustment=all`) daily bars with the virtual runner's own data keys; the process sets
`ALPHA_BOT_RESEARCH_ONLY=1`.

- `status`: read-only progress per member (sessions elapsed, return and max drawdown vs SPY, the same-risk-mix
  Newey-West t over the sessions so far, the reported-only figures), labelled NOT A LOOK, plus `AMBIGUITIES`.
  Writes nothing.
- `look1` (§5 look 1, session 252 = 2027-12-01): **KILL / ENDED only**, no PASS possible. Refused (exit 3, nothing
  logged) on or before 2027-12-01, without `--single-shot`, when look 1 is already logged, from uncommitted
  evaluator/prereg files, or without a fresh committed audit.
- `verdict` (§5 look 2, session 504 = 2028-11-30): G1, G2, S1 (Holm, family 3) and A1 (the audit). Refused on or
  before 2028-11-30, before look 1 is logged, when already logged, uncommitted, or without the audit.
  Single-shot: appends one line to `reports/forward_bench/verdicts.jsonl`, writes `<look>.{json,md}` and prints the
  §9 registry rows to log (one per member, `kind="exploration"`, `prereg="forward_bench_2026-11"`).

Audit file convention (the format `scripts/forward_exam.py` requires, CLAUDE.md §6): a committed
`research/audit/*forward_bench*.md` with the lines `Audit date: YYYY-MM-DD` (on/after the look's last window
session), `Evaluator commit: <sha prefix of the last commit touching this file>`, `Candidates: <member names>` (or
`all`) and `Audit verdict: CLEARED`. For the verdict, an optional `A1 failed: <member names>` line marks members whose
from-bars re-run did not reproduce (same decisions, equity within 1 bp/day): they FAIL A1.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PREREG_PATH = ROOT / "research" / "prereg" / "forward_bench_2026-11.md"
PREREG_ID = "forward_bench_2026-11"
AUDIT_DIR = ROOT / "research" / "audit"
AUDIT_GLOB = "*forward_bench*.md"
OUT_DIR = ROOT / "reports" / "forward_bench"
LOG_NAME = "verdicts.jsonl"
EVALUATOR_FILES = ("scripts/forward_bench.py",)
RESEARCH_ONLY_ENV = "ALPHA_BOT_RESEARCH_ONLY"
BANNER = "PROGRESS REPORT ONLY (status): NOT A LOOK. Nothing here kills, passes or fails a member (§5, §10)."

# ---------------------------------------------------------------- pre-registered numbers, each with its prereg line
# Every quoted string is checked against the committed prereg at run time (`check_prereg`): a number that is not in
# the prereg text stops the evaluator (PreregMismatch).
DAY0 = date(2026, 11, 30)        # §3 "day 0 = the **Mon 2026-11-30 close** (first decision)"
LOOK1_SESSION = 252              # §3 "Sessions = NYSE sessions after day 0: **252 = 2027-12-01, 504 = 2028-11-30.**"
LOOK1_DATE = date(2027, 12, 1)   # §3 (same line)
LOOK2_SESSION = 504              # §3 (same line)
LOOK2_DATE = date(2028, 11, 30)  # §3 (same line)
NW_LAGS = 10                     # §4 "the one-sided Newey-West (lag 10) t of mean(d) > 0"
KILL_T = -2.33                   # §5 "A member is **KILLED (FAIL)** if t ≤ −2.33 vs the mix"
STUCK_SESSIONS = 20              # §5 "stuck (`waiting`) for ≥ 20 consecutive sessions"
HOLM_ALPHA = 0.10                # §5 S1 "Holm-adjusted one-sided p ≤ **0.10**"
FAMILY_SIZE = 3                  # §5 S1 "(family size 3)"; §9 "Family `fwd_bench`, size 3"
SLIPPAGE_BPS = 5.0               # §1 "run forward on live prices at 5 bps"; §3 "fills at the next open + 5 bps"
CRASH_SPY_FALL = 0.10            # §4 "B4-style crash ratios if SPY falls ≥ 10%" (reported, no bar)
PERIOD_START = "2026-12-01"      # §9 "period 2026-12-01 → its last session"
CASH = "BIL"                     # §3 "Cash is BIL, the virtual runner's T-bill ETF"
SPY = "SPY"

PREREG_QUOTES = (
    "day 0 = the **Mon 2026-11-30 close** (first decision)",
    "Sessions = NYSE sessions after day 0: **252 = 2027-12-01, 504 = 2028-11-30.**",
    "the one-sided Newey-West (lag 10) t of mean(d) > 0",
    "c = min(1, σ(r) / σ(r^SPY)) over the window. m_t = c · r^SPY_t + (1 − c) · r^BIL_t",
    "d_t = r_t − m_t",
    "A member is **KILLED (FAIL)** if t ≤ −2.33 vs the mix",
    "stuck (`waiting`) for ≥ 20 consecutive sessions",
    "No PASS is possible at look 1.",
    "Total return > SPY's over sessions 1–504",
    "Max drawdown ≤ SPY's max drawdown over the same sessions (in depth)",
    "Holm-adjusted one-sided p ≤ **0.10** for d vs the same-risk mix, across the members still alive at look 2 "
    "(family size 3)",
    "same decisions, same equity within 1 bp/day",
    "There is no third look and no extension.",
    "run forward on live prices at 5 bps",
    "B4-style crash ratios if SPY falls ≥ 10%",
    "(`kind=\"exploration\"`, `prereg=\"forward_bench_2026-11\"`, period 2026-12-01 → its last session)",
    "Family `fwd_bench`, size 3",
)

# §3 the frozen specs (config/paper_slots.yml → virtual.strategies.bench_*, the prereg's commit). Any difference
# (strategy, params, symbols, lookback, start, cost) is a new version: this member is ENDED (§3).
MEMBERS: dict[str, dict[str, Any]] = {
    "bench_qqq_voltarget": {"strategy": "qqq_voltarget", "params": {"cash_symbol": "BIL"},
                            "symbols": ["QQQ", "BIL"], "lookback": 320},
    "bench_spy_crash_only": {"strategy": "spy_crash_only", "params": {"cash_symbol": "BIL"},
                             "symbols": ["SPY", "BIL"], "lookback": 320},
    "bench_gem_dual_mom": {"strategy": "gem_dual_mom", "params": {"cash_symbol": "BIL"},
                           "symbols": ["SPY", "EFA", "AGG", "BIL"], "lookback": 400},
}
LOOKS = {"look1": {"session": LOOK1_SESSION, "date": LOOK1_DATE},
         "verdict": {"session": LOOK2_SESSION, "date": LOOK2_DATE}}
PASS, FAIL, KILLED, ENDED, CONTINUES = "PASS", "FAIL", "KILLED", "ENDED", "CONTINUES"
REPORTED_SLOTS = {"slot1": "B1 spy_voltarget", "slot9": "SPY buy-and-hold"}

AMBIGUITIES = [
    "§4 sessions: session k = the k-th row of the ledger's equity.csv after the day-0 row (2026-11-30). A look "
    "refuses unless the ledger's session-252 / session-504 row is dated exactly 2027-12-01 / 2028-11-30 (§3), so a "
    "missing or extra row is caught instead of silently shifting the window.",
    "§4 r_t = the ledger's equity close-to-close returns over sessions 1..T (r_1 from the day-0 equity, i.e. the "
    "1 Dec fill at the open + 5 bps is inside session 1). Max drawdown = min over sessions 0..T of equity / running "
    "peak − 1, the day-0 close counting as the first peak, for the member and for SPY alike.",
    "§3 'SPY = the same runner's SPY total-return close series' = the spy_close column of the member's own "
    "equity.csv (all three must agree to 1e-9). 'BIL = its BIL close series': the runner does not store BIL, so "
    "the evaluator fetches Alpaca adjustment=all BIL bars with the runner's data keys. Stricter: a look refuses if "
    "the freshly fetched SPY daily returns differ from the ledger's spy_close returns by > 1 bp on any window "
    "session (the bars were re-adjusted since the ledger's last run: re-run the virtual job first), so BIL and the "
    "ledger come from one data vintage.",
    "§4 σ in c = min(1, σ(r)/σ(r^SPY)) uses ddof=1 for both (the ratio is the same with any common ddof).",
    "§4/§5 one-sided p for S1 = P(T > t) under Student t with T−1 degrees of freedom (stricter than the normal "
    "approximation; at T = 504 the two differ in the 3rd decimal). Look 1's KILL is on t itself (t ≤ −2.33), "
    "no p. A t that can't be computed (d with zero variance) gives p = 1 and never kills.",
    "§5 S1 'across the members still alive at look 2 (family size 3)': Holm with m = 3 always; a member KILLED or "
    "ENDED earlier (or ENDED at look 2) enters with p = 1, so it can only make the others' steps stricter, never "
    "looser. Holm-adjusted p_(k) = max_{j≤k} min(1, (m − j + 1)·p_(j)); S1 passes if adjusted p ≤ 0.10.",
    "§5 G1 'Total return > SPY's' is strict (a tie fails). G2 '≤ in depth' allows a tie: member max drawdown ≥ "
    "SPY's (both ≤ 0).",
    "§5 A1 is the audit's job: the verdict needs a committed CLEARED audit covering every member alive at look 2; "
    "a member named on its 'A1 failed:' line FAILS A1. CLAUDE.md §6 ('a forward-exam verdict needs a fresh "
    "independent audit first') is applied to look 1 as well (stricter): look 1 also needs a CLEARED audit dated "
    "on/after 2027-12-01 covering every member it judges.",
    "§5 ENDED (stuck ≥ 20 sessions 'for a reason that can't be fixed'): the evaluator counts the stuck sessions "
    "(the ledger's `waiting.decision_date` to the last completed session, on the fetched SPY bar calendar); "
    "whether the cause can't be fixed is a human finding, passed as --ended NAME=REASON and logged. --ended is "
    "refused for a member stuck < 20 sessions. A stuck member without --ended, or any member whose ledger lacks "
    "the window's sessions, makes the look refuse ('the look moves to the first session it can', §5). The same "
    "applies at look 2, where an ENDED member is not a PASS (it is reported as ENDED, p = 1 in Holm).",
    "§3 spec freeze: a member whose config entry or ledger header (strategy, params, symbols, lookback, start "
    "2026-11-30, 5 bps, no inputs) differs from the frozen spec is ENDED at the next look (a new version, §3). "
    "status only reports it.",
    "§5 look 2 needs look 1 logged first (single shot per look, in order); a member KILLED or ENDED at look 1 is "
    "not judged at look 2.",
    "§9 registry rows are printed by the look (and saved in its JSON), not written to research/trials.csv: §9 "
    "says the harness extension that admits post-2022 rows must accept only this window, and that is separate "
    "work. Rows: one per member judged at that look (look 1: KILLED / ENDED members only; look 2: every member "
    "alive at look 2).",
    "§4 reported, no bar: Sharpe in excess of T-bills = mean(r − r^BIL)/sd(ddof=1)·√252; turnover = Σ|Δ target "
    "weight|/2 over the ledger's recorded decisions (the bootstrap from cash counts as its weights/2), annualised "
    "by sessions/252; exposure = 1 − BIL weight of the prevailing target; crash ratio = member return / SPY return "
    "from each SPY peak to its trough for every fall ≥ 10% inside the window. Correlation with slot1 / slot9 uses "
    "each slot's Alpaca `last_equity` (the previous close's equity) from its pre-open execute report "
    "(reports/<slot>/<date>.json, keyed by decision_date); paper equity has no dividends and the snapshot is "
    "Alpaca's, so it is approximate (slot9 vs the runner's SPY ≈ 0.85 on the first 17 sessions): reported only.",
    "Look dates: a look runs only after its last window session has closed (today > 2027-12-01 / 2028-11-30), "
    "and the window is fixed at sessions 1..252 / 1..504 whenever it runs.",
]


class PreregMismatch(RuntimeError):
    """A number the evaluator uses is not stated in the committed prereg."""


class LookRefused(RuntimeError):
    """The look won't run now (nothing logged)."""


# ================================================================ prereg check
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def check_prereg(text: str | None = None) -> None:
    t = _norm(text if text is not None else PREREG_PATH.read_text())
    for q in PREREG_QUOTES:
        if _norm(q) not in t:
            raise PreregMismatch(f"prereg does not state {q!r}: the evaluator may not use a number it doesn't state")


# ================================================================ ledgers (read-only)
@dataclass
class Ledger:
    name: str
    equity: pd.Series                 # index: sessions from day 0 (DatetimeIndex), equity at each close
    spy: pd.Series                    # the runner's SPY total-return close on the same sessions
    state: dict | None = None
    problems: list[str] = field(default_factory=list)


def read_ledger(root: Path, name: str) -> Ledger | None:
    csv_p = Path(root) / "reports" / "virtual" / name / "equity.csv"
    st_p = Path(root) / "state" / "virtual" / f"{name}.json"
    if not csv_p.exists():
        return None
    df = pd.read_csv(csv_p, parse_dates=["session"]).set_index("session").sort_index()
    probs = []
    if df.index.has_duplicates:
        probs.append("duplicate sessions in equity.csv")
    state = None
    if st_p.exists():
        try:
            state = json.loads(st_p.read_text())
        except ValueError as e:
            probs.append(f"state unreadable: {e}")
    return Ledger(name, df["equity"].astype(float), df["spy_close"].astype(float), state, probs)


def extract_ledgers(ref: str, dest: Path, slots: tuple[str, ...] = tuple(REPORTED_SLOTS)) -> Path:
    """`git archive <ref>` of the bench ledgers (and the reported-only slot folders) into `dest`; never checks out."""
    want = [p for n in MEMBERS for p in (f"reports/virtual/{n}", f"state/virtual/{n}.json")]
    want += [f"reports/{s}" for s in slots]
    have = set(subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", ref, "reports/virtual",
                               "state/virtual", *[f"reports/{s}" for s in slots]],
                              capture_output=True, text=True, timeout=120).stdout.split())
    paths = [p for p in want if any(h == p or h.startswith(p + "/") for h in have)]
    if not paths:
        return dest
    r = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", ref, *paths], capture_output=True,
                       timeout=300)
    if r.returncode != 0:
        raise SystemExit(f"git archive {ref} failed: {r.stderr.decode(errors='replace')[:300]}")
    with tarfile.open(fileobj=BytesIO(r.stdout)) as tf:
        tf.extractall(dest, filter="data")
    return dest


def slot_equity(root: Path, slot: str) -> pd.Series | None:
    """Reported only: a paper slot's account equity at the previous close (Alpaca `last_equity`), from its
    pre-open execute reports."""
    d = Path(root) / "reports" / slot
    if not d.exists():
        return None
    out = {}
    for p in sorted(d.glob("????-??-??.json")):
        try:
            r = json.loads(p.read_text())
            eq = (r.get("account") or {}).get("last_equity")
            if r.get("mode") == "execute" and r.get("decision_date") and eq:
                out[pd.Timestamp(r["decision_date"])] = float(eq)
        except (ValueError, TypeError):
            continue
    return pd.Series(out).sort_index() if out else None


def spec_change(name: str, ledger: Ledger | None, cfg_spec: Any) -> str | None:
    """§3: a differing spec (config entry or ledger header) is a new version. Returns the reason, or None."""
    f = MEMBERS[name]
    diffs = []
    if cfg_spec is None:
        diffs.append("not in config/paper_slots.yml virtual.strategies")
    else:
        got = {"strategy": cfg_spec.strategy, "params": dict(cfg_spec.params or {}),
               "symbols": list(cfg_spec.symbols or []), "lookback": int(cfg_spec.lookback)}
        diffs += [f"config {k} {got[k]} ≠ {f[k]}" for k in f if got[k] != f[k]]
        if str(cfg_spec.start) != str(DAY0):
            diffs.append(f"config start {cfg_spec.start} ≠ {DAY0}")
        if list(getattr(cfg_spec, "inputs", []) or []):
            diffs.append(f"config inputs {cfg_spec.inputs}")
        if int(getattr(cfg_spec, "max_missing", 0) or 0) != 0:
            diffs.append(f"config max_missing {cfg_spec.max_missing}")
    st = (ledger.state if ledger else None) or {}
    if st:
        for k in f:
            if st.get(k) is not None and st.get(k) != f[k]:
                diffs.append(f"ledger {k} {st.get(k)} ≠ {f[k]}")
        if st.get("start") not in (None, str(DAY0)):
            diffs.append(f"ledger start {st.get('start')} ≠ {DAY0}")
        if st.get("slippage_bps") is not None and float(st["slippage_bps"]) != SLIPPAGE_BPS:
            diffs.append(f"ledger slippage {st['slippage_bps']} ≠ {SLIPPAGE_BPS}")
        if st.get("inputs"):
            diffs.append(f"ledger inputs {st['inputs']}")
    return "; ".join(diffs) or None


# ================================================================ statistics (pure)
def newey_west_t(x: np.ndarray, lags: int = NW_LAGS) -> float:
    """t of mean(x) with a Newey-West (Bartlett, `lags` lags) HAC standard error (as backtest/validation.py)."""
    from alpha_bot.backtest.validation import newey_west_t as _nw

    return float(_nw(np.asarray(x, dtype=float), lags))


def one_sided_p(t: float, n: int) -> float:
    """P(T > t), Student t with n − 1 df (AMBIGUITIES: stricter than the normal). NaN t → 1."""
    if not math.isfinite(t) or n < 2:
        return 1.0
    from scipy.stats import t as student

    return float(student.sf(t, n - 1))


def holm(pvals: dict[str, float], m: int = FAMILY_SIZE) -> dict[str, float]:
    """Holm-adjusted p over a family of fixed size m; members absent from `pvals` count as p = 1."""
    ps = sorted(pvals.items(), key=lambda kv: (kv[1], kv[0]))
    if len(ps) > m:
        raise ValueError(f"{len(ps)} p-values for a family of {m}")
    out, run = {}, 0.0
    for j, (k, p) in enumerate(ps, start=1):
        run = max(run, min(1.0, (m - j + 1) * p))
        out[k] = run
    return out


def max_drawdown(level: pd.Series) -> float:
    x = level.to_numpy(dtype=float)
    return float(np.min(x / np.maximum.accumulate(x) - 1.0))


def crash_ratios(eq: pd.Series, spy: pd.Series, fall: float = CRASH_SPY_FALL) -> list[dict]:
    """Each SPY peak → trough fall ≥ `fall` in the window (open at the end counts): member / SPY return."""
    out, s = [], spy.to_numpy(dtype=float)
    n, peak, i = len(s), 0, 1
    while i < n:
        if s[i] >= s[peak]:
            peak = i
        elif s[i] / s[peak] - 1 <= -fall:
            j = trough = i
            while j < n and s[j] < s[peak]:
                trough = j if s[j] < s[trough] else trough
                j += 1
            sr = float(s[trough] / s[peak] - 1)
            mr = float(eq.iloc[trough] / eq.iloc[peak] - 1)
            out.append({"peak": str(spy.index[peak].date()), "trough": str(spy.index[trough].date()),
                        "recovered": j < n, "spy": sr, "member": mr, "ratio": mr / sr})
            if j >= n:
                break
            peak = i = j
        i += 1
    return out


def window(led: Ledger, n: int) -> tuple[pd.Series, pd.Series]:
    """Equity and SPY over sessions 0..n (n = None → all)."""
    eq, spy = led.equity, led.spy
    return eq.iloc[: n + 1], spy.iloc[: n + 1]


def member_stats(led: Ledger, bil: pd.Series | None, n: int | None = None) -> dict[str, Any]:
    """§4 comparisons over sessions 1..n (default: every session the ledger has)."""
    eq, spy = led.equity, led.spy
    if n is not None:
        eq, spy = eq.iloc[: n + 1], spy.iloc[: n + 1]
    T = len(eq) - 1
    out: dict[str, Any] = {"sessions": T, "last_session": str(eq.index[-1].date()) if len(eq) else None}
    if T < 1:
        return out
    r = eq.pct_change().iloc[1:]
    rs = spy.pct_change().iloc[1:]
    out.update({"total_return": float(eq.iloc[-1] / eq.iloc[0] - 1), "spy_total_return":
                float(spy.iloc[-1] / spy.iloc[0] - 1), "max_drawdown": max_drawdown(eq),
                "spy_max_drawdown": max_drawdown(spy)})
    out["vs_spy"] = out["total_return"] - out["spy_total_return"]
    out["g1_beats_spy"] = out["total_return"] > out["spy_total_return"]
    out["g2_dd_no_deeper"] = out["max_drawdown"] >= out["spy_max_drawdown"]
    out["crash_ratios"] = crash_ratios(eq, spy)
    if bil is None:
        out["mix"] = None
        return out
    b = bil.reindex(eq.index)
    if b.isna().any():
        raise LookRefused(f"{led.name}: BIL close missing on {[str(x.date()) for x in b.index[b.isna()]][:5]}")
    rb = b.pct_change().iloc[1:]
    sd_r = float(r.std(ddof=1)) if T > 1 else float("nan")
    sd_s = float(rs.std(ddof=1)) if T > 1 else float("nan")
    if T < 2 or not sd_s > 0:
        out["mix"] = {"c": None, "t_nw": float("nan"), "p_one_sided": 1.0, "note": "too few sessions"}
        return out
    c = min(1.0, sd_r / sd_s)
    m = c * rs + (1 - c) * rb
    d = (r - m).to_numpy()
    t = newey_west_t(d, NW_LAGS)
    ex = (r - rb)
    exs = (rs - rb)
    out["mix"] = {"c": c, "mean_d_daily": float(d.mean()), "t_nw": t, "p_one_sided": one_sided_p(t, T)}
    out["sharpe_excess"] = float(ex.mean() / ex.std(ddof=1) * math.sqrt(252)) if ex.std(ddof=1) > 0 else None
    out["spy_sharpe_excess"] = float(exs.mean() / exs.std(ddof=1) * math.sqrt(252)) if exs.std(ddof=1) > 0 else None
    return out


def turnover_exposure(state: dict | None, sessions: int) -> dict[str, Any]:
    decs = [d for d in (state or {}).get("decisions", []) if d.get("trade", True)]
    prev: dict[str, float] = {}
    tot = 0.0
    for d in decs:
        w = {k: float(v) for k, v in (d.get("weights") or {}).items()}
        tot += sum(abs(w.get(k, 0.0) - prev.get(k, 0.0)) for k in set(w) | set(prev)) / 2
        prev = w
    return {"decisions": len(decs), "turnover_oneway": tot,
            "turnover_annualised": tot * 252 / sessions if sessions else None,
            "exposure": 1.0 - prev.get(CASH, 0.0) if prev else None}


def correlations(ledgers: dict[str, Ledger], slots: dict[str, pd.Series | None]) -> dict[str, float | None]:
    rets = {n: led.equity.pct_change().iloc[1:] for n, led in ledgers.items()}
    first = next(iter(ledgers.values()), None)
    if first is not None:
        rets["SPY(runner)"] = first.spy.pct_change().iloc[1:]
    for s, eq in slots.items():
        if eq is not None and len(eq) > 2:
            rets[s] = eq.pct_change().dropna()
    df = pd.DataFrame(rets)
    out = {}
    names = list(ledgers)
    for i, a in enumerate(names):
        for b in [*names[i + 1:], "SPY(runner)", *[s for s in slots if s in df]]:
            j = df[[a, b]].dropna()
            out[f"{a}~{b}"] = float(j[a].corr(j[b])) if len(j) > 2 else None
    return out


def stuck_sessions(state: dict | None, calendar: pd.DatetimeIndex | None) -> dict | None:
    w = (state or {}).get("waiting")
    if not w:
        return None
    since = pd.Timestamp(w.get("decision_date") or w.get("session"))
    n = int(((calendar >= since)).sum()) if calendar is not None and len(calendar) else None
    return {"since": str(since.date()), "missing": w.get("missing"), "sessions": n}


# ================================================================ market data
class MarketData:
    """Alpaca total-return daily bars for BIL and SPY, with the virtual runner's data keys (read-only)."""

    def __init__(self, source=None) -> None:
        self.src = source

    def _source(self):
        if self.src is None:
            import dotenv

            dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
            dotenv.load_dotenv()
            from alpha_bot.config import load_settings
            from alpha_bot.data.live import AlpacaLiveData
            from alpha_bot.execution.slots import load_slots

            v = load_slots().virtual
            settings = load_settings(key_env=v.data_key_env, secret_env=v.data_secret_env)
            self._tmp = tempfile.TemporaryDirectory(prefix="fb_cache_")
            self.src = AlpacaLiveData(settings, cache_dir=self._tmp.name, log=None)
        return self.src

    def closes(self, start: date, end: date) -> tuple[pd.Series, pd.Series]:
        bars = self._source().daily_bars([CASH, SPY], start, end, "all")
        return _naive_close(bars[CASH]), _naive_close(bars[SPY])


def _naive_close(df: pd.DataFrame) -> pd.Series:
    ix = pd.DatetimeIndex(pd.to_datetime(df.index))
    if ix.tz is not None:
        ix = ix.tz_convert("America/New_York").tz_localize(None)
    return pd.Series(df["close"].to_numpy(float), index=ix.normalize())


def spy_vintage_gap(led_spy: pd.Series, fresh_spy: pd.Series) -> float:
    """Max |Δ daily return| between the ledger's spy_close and freshly fetched SPY on the ledger's sessions."""
    f = fresh_spy.reindex(led_spy.index)
    if f.isna().any():
        return float("inf")
    return float((led_spy.pct_change() - f.pct_change()).abs().max())


# ================================================================ single-shot log, audit, git
def log_path(out_dir: Path = OUT_DIR) -> Path:
    return out_dir / LOG_NAME


def read_log(out_dir: Path = OUT_DIR) -> list[dict]:
    p = log_path(out_dir)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def prior(look: str, out_dir: Path = OUT_DIR) -> dict | None:
    return next((r for r in read_log(out_dir) if r.get("look") == look), None)


def append_record(rec: dict, out_dir: Path = OUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with log_path(out_dir).open("a") as f:
        f.write(json.dumps(_clean(rec), sort_keys=True) + "\n")


AUDIT_RE = {"date": re.compile(r"^Audit date:\s*(\d{4}-\d{2}-\d{2})\s*$", re.M),
            "commit": re.compile(r"^Evaluator commit:\s*([0-9a-f]{7,40})\s*$", re.M),
            "cands": re.compile(r"^Candidates:\s*(.+?)\s*$", re.M),
            "verdict": re.compile(r"^Audit verdict:\s*CLEARED\s*$", re.M),
            "a1_failed": re.compile(r"^A1 failed:\s*(.+?)\s*$", re.M)}


def _names(s: str) -> set[str]:
    return {x.strip().lower() for x in re.split(r"[,\s]+", s) if x.strip()}


def find_audit(members: list[str], on_or_after: date, evaluator_sha: str, audit_dir: Path = AUDIT_DIR,
               is_committed: Callable[[Path], bool] | None = None) -> tuple[Path, set[str]] | None:
    """A committed CLEARED audit of this evaluator commit, dated on/after the look, covering every member judged.
    Returns (path, members named on its 'A1 failed:' line)."""
    if not audit_dir.exists():
        return None
    for p in sorted(audit_dir.glob(AUDIT_GLOB)):
        t = p.read_text(errors="replace")
        md, mc, mk = AUDIT_RE["date"].search(t), AUDIT_RE["commit"].search(t), AUDIT_RE["cands"].search(t)
        if not (md and mc and mk and AUDIT_RE["verdict"].search(t)):
            continue
        cands = _names(mk.group(1))
        if "all" not in cands and not all(m.lower() in cands for m in members):
            continue
        if date.fromisoformat(md.group(1)) < on_or_after:
            continue
        if not evaluator_sha or not evaluator_sha.startswith(mc.group(1)):
            continue
        if is_committed is not None and not is_committed(p):
            continue
        fa = AUDIT_RE["a1_failed"].search(t)
        return p, (_names(fa.group(1)) if fa else set())
    return None


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=30)


def committed_clean(path: Path) -> bool:
    rel = str(Path(path).resolve().relative_to(ROOT.resolve()))
    if _git("ls-files", "--error-unmatch", "--", rel).returncode != 0:
        return False
    return not _git("status", "--porcelain", "--", rel).stdout.strip()


def check_reproducible() -> dict:
    files = [PREREG_PATH] + [ROOT / f for f in EVALUATOR_FILES]
    dirty = [str(p.relative_to(ROOT)) for p in files if not committed_clean(p)]
    if dirty:
        raise LookRefused(f"not committed or modified: {dirty} (a look must be reproducible from a commit)")
    return {"evaluator_commit": _git("log", "-1", "--format=%H", "--", *EVALUATOR_FILES).stdout.strip(),
            "head": _git("rev-parse", "HEAD").stdout.strip(),
            "prereg_sha256": hashlib.sha256(PREREG_PATH.read_bytes()).hexdigest()}


def _clean(v: Any) -> Any:
    if isinstance(v, dict):
        return {str(k): _clean(x) for k, x in v.items()}
    if isinstance(v, list | tuple | set):
        return [_clean(x) for x in v]
    if isinstance(v, float | np.floating):
        return None if not math.isfinite(float(v)) else round(float(v), 8)
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, np.integer):
        return int(v)
    return v


# ================================================================ the looks
@dataclass
class Inputs:
    ledgers: dict[str, Ledger | None]
    bil: pd.Series | None
    fresh_spy: pd.Series | None
    spec_changes: dict[str, str | None]
    calendar: pd.DatetimeIndex | None = None          # completed sessions (for stuck counts)


def _check_window(name: str, led: Ledger | None, n: int, when: date) -> None:
    if led is None:
        raise LookRefused(f"{name}: no ledger (reports/virtual/{name}/equity.csv)")
    if led.problems:
        raise LookRefused(f"{name}: ledger problems {led.problems}")
    if led.equity.index[0].date() != DAY0:
        raise LookRefused(f"{name}: ledger day 0 is {led.equity.index[0].date()}, not {DAY0} (§3)")
    if len(led.equity) < n + 1:
        raise LookRefused(f"{name}: ledger has {len(led.equity) - 1} sessions, the look needs {n} (§5: the look "
                          "moves to the first session it can)")
    got = led.equity.index[n].date()
    if got != when:
        raise LookRefused(f"{name}: ledger session {n} is {got}, the prereg's is {when} (§3): rows missing or extra")
    eq, spy = window(led, n)
    if eq.isna().any() or spy.isna().any() or (eq <= 0).any():
        raise LookRefused(f"{name}: missing or non-positive equity / SPY values in sessions 0..{n}")


def _ended_or_refuse(name: str, led: Ledger | None, inp: Inputs, ended: dict[str, str]) -> str | None:
    """The ENDED reason for this member (spec change or a stuck ledger with a human finding), or None."""
    if inp.spec_changes.get(name):
        return f"spec changed (§3 new version): {inp.spec_changes[name]}"
    st = stuck_sessions(led.state if led else None, inp.calendar)
    if name in ended:
        if st is None or st["sessions"] is None or st["sessions"] < STUCK_SESSIONS:
            raise LookRefused(f"{name}: --ended needs the ledger stuck ≥ {STUCK_SESSIONS} sessions (§5); "
                              f"it is {st}")
        return f"stuck {st['sessions']} sessions since {st['since']} on {st['missing']}: {ended[name]}"
    if st is not None and st["sessions"] is not None and st["sessions"] >= STUCK_SESSIONS:
        raise LookRefused(f"{name}: ledger stuck {st['sessions']} sessions since {st['since']} on {st['missing']}. "
                          f"If the cause can't be fixed pass --ended {name}=REASON (§5 ENDED); else fix and re-run "
                          "the virtual job first")
    return None


def _vintage(name: str, led: Ledger, inp: Inputs, n: int) -> float:
    if inp.fresh_spy is None or inp.bil is None:
        raise LookRefused("market data (BIL, SPY) unavailable: a look needs the same-risk mix")
    _, spy = window(led, n)
    gap = spy_vintage_gap(spy, inp.fresh_spy)
    if not gap <= 1e-4:
        raise LookRefused(f"{name}: fetched SPY differs from the ledger's spy_close by {gap:.2e}/day (> 1 bp): the "
                          "bars were re-adjusted since the ledger's last run; re-run the virtual job, then look")
    return gap


def registry_row(name: str, s: dict, look: str, result: str, commit: str) -> dict:
    f = MEMBERS[name]
    T = s.get("sessions") or 0
    tr = s.get("total_return")
    cagr = (1 + tr) ** (252 / T) - 1 if tr is not None and T else None
    spy_cagr = (1 + s["spy_total_return"]) ** (252 / T) - 1 if s.get("spy_total_return") is not None and T else None
    return {"strategy": f["strategy"], "params": f["params"], "kind": "exploration", "prereg": PREREG_ID,
            "family": "fwd_bench", "period_start": PERIOD_START, "period_end": s.get("last_session"), "n_obs": T,
            "total_return": tr, "cagr": cagr, "max_drawdown": s.get("max_drawdown"), "bench_cagr": spy_cagr,
            "sharpe_excess": s.get("sharpe_excess"), "slippage_bps": SLIPPAGE_BPS, "universe": "",
            "notes": f"FWD-BENCH {name} {look} {result}; t_nw vs mix {(s.get('mix') or {}).get('t_nw')}; "
                     f"evaluator {commit[:12]}"}


def run_look(look: str, inp: Inputs, *, today: date, ended: dict[str, str] | None = None, out_dir: Path = OUT_DIR,
             audit_dir: Path = AUDIT_DIR, repro: dict | None = None,
             is_committed: Callable[[Path], bool] | None = committed_clean) -> dict:
    """The single-shot look. Refusals (date, order, record, data, audit) come before any statistic is computed."""
    check_prereg()
    ended = dict(ended or {})
    unknown = set(ended) - set(MEMBERS)
    if unknown:
        raise LookRefused(f"--ended names unknown members {sorted(unknown)}")
    n, when = LOOKS[look]["session"], LOOKS[look]["date"]
    if today <= when:
        raise LookRefused(f"too early: {look} judges sessions 1..{n}, whose last closes on {when}; run it after "
                          f"that close (today {today}). Use `status` for progress.")
    if prior(look, out_dir) is not None:
        p = prior(look, out_dir)
        raise LookRefused(f"{look} is already logged ({p.get('logged_at')}): single shot, no re-checking (§5)")
    gone: dict[str, str] = {}
    if look == "verdict":
        l1 = prior("look1", out_dir)
        if l1 is None:
            raise LookRefused("look 1 is not logged: the looks run in order, single shot each (§5)")
        gone = {m: o["result"] for m, o in l1["members"].items() if o["result"] in (KILLED, ENDED)}
    judged = [m for m in MEMBERS if m not in gone]
    outcomes: dict[str, dict] = {}
    alive: list[str] = []
    for m in judged:
        led = inp.ledgers.get(m)
        why = _ended_or_refuse(m, led, inp, ended)
        if why:
            outcomes[m] = {"result": ENDED, "reason": why}
            continue
        _check_window(m, led, n, when)
        alive.append(m)
    spys = [window(inp.ledgers[m], n)[1].to_numpy() for m in alive]
    if any(not np.allclose(s, spys[0], rtol=1e-9, atol=0) for s in spys[1:]):
        raise LookRefused("the members' spy_close series disagree: one ledger is from another data vintage")
    gaps = {m: _vintage(m, inp.ledgers[m], inp, n) for m in alive}
    repro = repro if repro is not None else check_reproducible()
    sha = repro.get("evaluator_commit", "")
    need = alive + [m for m in outcomes]
    if not need:
        raise LookRefused(f"no member left to judge at {look} (out before it: {gone})")
    found = find_audit(need, when, sha, audit_dir, is_committed)
    if found is None:
        raise LookRefused(f"no fresh independent audit (CLAUDE.md §6): needs research/audit/{AUDIT_GLOB} with "
                          f"'Audit date:' ≥ {when}, 'Evaluator commit:' {sha[:12]}, 'Candidates:' incl. "
                          f"{', '.join(need)}, 'Audit verdict: CLEARED', committed")
    audit, a1_failed = found
    # ---- statistics (only after every refusal)
    stats = {m: member_stats(inp.ledgers[m], inp.bil, n) for m in alive}
    for m in outcomes:                                   # ENDED: what the ledger has, reported only
        led = inp.ledgers.get(m)
        stats[m] = member_stats(led, None, min(n, len(led.equity) - 1)) if led is not None and len(led.equity) \
            else {"sessions": None}
    for m in alive:
        stats[m]["spy_vintage_gap"] = gaps[m]
        stats[m].update(turnover_exposure(inp.ledgers[m].state, n))
    if look == "look1":
        for m in alive:
            t = stats[m]["mix"]["t_nw"]
            killed = math.isfinite(t) and t <= KILL_T
            outcomes[m] = {"result": KILLED if killed else CONTINUES, "t_nw": t,
                           "rule": f"KILLED if t ≤ {KILL_T} (§5 look 1; no PASS possible)"}
    else:
        adj = holm({m: stats[m]["mix"]["p_one_sided"] for m in alive}, FAMILY_SIZE)
        for m in alive:
            s = stats[m]
            bars = {"G1": bool(s["g1_beats_spy"]), "G2": bool(s["g2_dd_no_deeper"]),
                    "S1": adj[m] <= HOLM_ALPHA, "A1": m.lower() not in a1_failed}
            outcomes[m] = {"result": PASS if all(bars.values()) else FAIL, "bars": bars, "holm_p": adj[m],
                           "p_one_sided": s["mix"]["p_one_sided"], "t_nw": s["mix"]["t_nw"],
                           "failed": [k for k, v in bars.items() if not v]}
    rows = [registry_row(m, stats[m], look, o["result"], sha)
            for m, o in outcomes.items() if look == "verdict" or o["result"] in (KILLED, ENDED)]
    rec = {"prereg": PREREG_ID, "look": look, "session": n, "session_date": str(when), "members": outcomes,
           "previously_out": gone, "logged_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "audit": _rel(audit), "registry_rows": len(rows), **repro}
    append_record(rec, out_dir)
    res = {"record": rec, "stats": stats, "registry_rows": rows, "ambiguities": AMBIGUITIES}
    (out_dir / f"{look}.json").write_text(json.dumps(_clean(res), indent=1, sort_keys=True) + "\n")
    (out_dir / f"{look}.md").write_text(render(res))
    return res


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(p)


def _pct(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


def render(res: dict) -> str:
    rec = res["record"]
    L = [f"# FWD-BENCH {rec['look']} (session {rec['session']}, {rec['session_date']})", "",
         "| Member | Result | Return | SPY | MaxDD | SPY DD | t (NW10) vs mix | Holm p | Failed |",
         "|---|---|---|---|---|---|---|---|---|"]
    for m, o in rec["members"].items():
        s = res["stats"].get(m, {})
        t = (s.get("mix") or {}).get("t_nw")
        L.append(f"| {m} | {o['result']} | {_pct(s.get('total_return'))} | {_pct(s.get('spy_total_return'))} | "
                 f"{_pct(s.get('max_drawdown'))} | {_pct(s.get('spy_max_drawdown'))} | "
                 f"{'n/a' if t is None else f'{t:+.2f}'} | {o.get('holm_p', '')} | "
                 f"{', '.join(o.get('failed', [])) or o.get('reason', '')} |")
    if rec.get("previously_out"):
        L += ["", f"Out before this look: {rec['previously_out']}"]
    L += ["", "## §9 registry rows to log (kind=exploration)", ""]
    L += [f"- `{json.dumps(_clean(r), sort_keys=True)}`" for r in res["registry_rows"]] or ["- none at this look"]
    L += ["", "## Readings of ambiguous prereg text", ""] + [f"- {a}" for a in res["ambiguities"]]
    return "\n".join(L) + "\n"


# ================================================================ status (read-only)
def status(inp: Inputs, today: date, slots: dict[str, pd.Series | None] | None = None) -> dict:
    out = []
    for m in MEMBERS:
        led = inp.ledgers.get(m)
        row: dict[str, Any] = {"member": m, "spec_change": inp.spec_changes.get(m)}
        if led is None:
            row["ledger"] = "missing"
            out.append(row)
            continue
        T = len(led.equity) - 1
        row.update({"day0": str(led.equity.index[0].date()), "sessions": T,
                    "look1": f"session {LOOK1_SESSION} ({LOOK1_DATE}): {max(LOOK1_SESSION - T, 0)} sessions to go",
                    "look2": f"session {LOOK2_SESSION} ({LOOK2_DATE}): {max(LOOK2_SESSION - T, 0)} sessions to go",
                    "waiting": stuck_sessions(led.state, inp.calendar), "problems": led.problems})
        try:
            row["provisional"] = member_stats(led, inp.bil, None)
            if inp.fresh_spy is not None:
                row["provisional"]["spy_vintage_gap"] = spy_vintage_gap(led.spy, inp.fresh_spy)
        except LookRefused as e:
            row["provisional"] = {"error": str(e)}
        row["provisional"].update(turnover_exposure(led.state, T))
        out.append(row)
    present = {m: led for m, led in inp.ledgers.items() if led is not None}
    return {"report": BANNER, "as_of": str(today), "members": out,
            "correlations_reported_only": correlations(present, slots or {}) if present else {},
            "logged_looks": [r.get("look") for r in read_log()], "ambiguities": AMBIGUITIES}


# ================================================================ CLI
def load_inputs(root: Path, offline: bool, today: date, md: MarketData | None = None) -> Inputs:
    from alpha_bot.execution.slots import load_slots

    v = load_slots().virtual
    cfg = (v.strategies if v else {}) or {}
    ledgers = {m: read_ledger(root, m) for m in MEMBERS}
    changes = {m: spec_change(m, ledgers[m], cfg.get(m)) for m in MEMBERS}
    bil = spy = cal = None
    if not offline:
        end = today - timedelta(days=1)
        bil, spy = (md or MarketData()).closes(DAY0 - timedelta(days=10), end)
        cal = spy.index[spy.index <= pd.Timestamp(end)]
    return Inputs(ledgers, bil, spy, changes, cal)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["status", "look1", "verdict"])
    ap.add_argument("--root", default=None, help="a paper-reports checkout (default: extract --ref read-only)")
    ap.add_argument("--ref", default="origin/paper-reports")
    ap.add_argument("--offline", action="store_true", help="status without market data (no same-risk mix)")
    ap.add_argument("--today", default=None)
    ap.add_argument("--single-shot", action="store_true", help="look1/verdict: confirm the one-time look; required")
    ap.add_argument("--ended", action="append", default=[], metavar="NAME=REASON",
                    help="§5 ENDED: a member stuck ≥ 20 sessions for a reason that can't be fixed")
    a = ap.parse_args(argv)
    os.environ[RESEARCH_ONLY_ENV] = "1"
    check_prereg()
    today = date.fromisoformat(a.today) if a.today else date.today()
    if a.mode != "status":
        if not a.single_shot:
            print("REFUSED: look1/verdict are one-time looks (§5): pass --single-shot after the independent audit "
                  "(CLAUDE.md §6). For progress use `status`.", file=sys.stderr)
            return 3
        if a.offline:
            print("REFUSED: a look needs market data (BIL for the same-risk mix)", file=sys.stderr)
            return 3
        when = LOOKS[a.mode]["date"]
        if today <= when:                      # before any data is read
            print(f"REFUSED: too early: {a.mode} runs after the {when} close (today {today}). Use `status`.",
                  file=sys.stderr)
            return 3
    ended = dict(x.split("=", 1) for x in a.ended if "=" in x)
    with tempfile.TemporaryDirectory(prefix="fb_paper_") as tmp:
        root = Path(a.root).expanduser() if a.root else extract_ledgers(a.ref, Path(tmp))
        inp = load_inputs(root, a.offline, today)
        if a.mode == "status":
            slots = {s: slot_equity(root, s) for s in REPORTED_SLOTS}
            print(BANNER, file=sys.stderr)
            print(json.dumps(_clean(status(inp, today, slots)), indent=1, default=str))
            return 0
        try:
            res = run_look(a.mode, inp, today=today, ended=ended)
        except LookRefused as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 3
    print(render(res))
    print(f"logged to {log_path()}; log the look in RESEARCH.md and ISSUES.md → Decisions with the evaluator commit "
          "(§9), and the registry rows above")
    return 0


if __name__ == "__main__":
    sys.exit(main())
