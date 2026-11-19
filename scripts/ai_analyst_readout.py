"""Readout of the AI forward tests' pre-registered bars: FWD-AI-1 / FWD-AI-2 (`ai`) and FWD-FED-1 (`fed`). Read-only.

    PYTHONPATH=src .venv/bin/python scripts/ai_analyst_readout.py ai  [--today D] [--json] [--prices-dir DIR]
    PYTHONPATH=src .venv/bin/python scripts/ai_analyst_readout.py fed [--today D] [--json] [--prices-dir DIR]
    ... ai|fed --verdict --look 1|2 [--audit PATH]     # refused before the prereg's look date

It computes exactly the statistics the preregs define, with their numbers, and nothing else:
`research/prereg/forward_ai_analyst_2026-11.md` §6 (v1), `research/prereg/forward_ai_analyst_2026-11-02_v2.md` §6
(V2, P5 SPA, diagnostics D-H / D-D / D-S, which carry no verdict) and `research/prereg/forward_fed_reader_2026-11.md`
§6. The IC bar of both AI versions is 2.24 × √2 rounded up = **3.17** (v1 §8 with two verdict-bearing versions).

Default = **progress mode**: every number so far, each bar's state, labelled "PROGRESS, NOT A VERDICT". `--verdict`
prints PASS / EXTEND / KILL / FAIL only on or after the look date (shifted by the AI clock delay, v1 §4.3 / V2 §4.4)
and only with every month/event of that look complete; earlier it refuses (exit 2). P4 (the independent audit,
CLAUDE.md §6) can't be computed: a verdict counts it as met only with `--audit <existing file>`.

Inputs, all read-only: the virtual ledgers' `reports/virtual/<name>/equity.csv` on `origin/paper-reports`
(`git show`, no checkout or fetch; run `git fetch origin paper-reports --tags` first) or `--paper-root`; the score
files and universe snapshots of this checkout (`research/ai_scores*/`, `research/fed_scores/`, `research/universe/`);
per-name total-return closes (and SPY/BIL opens for the Fed events) only when a complete month/event needs them:
`--prices-dir` (`<SYMBOL>.csv` with `session,open,close`) or Alpaca's adjusted bars through `data/live.py` (the same
source as the virtual runner). The session calendar is the control ledger's own `session` column. Release times for
FED P3's latency come from the `release/history/*` tags and `git log --first-parent origin/main`.

**Ambiguities (the reading this script uses; none changes a number, each is printed with the readout):** see
`AMBIGUITIES`. Diagnostics never change a verdict.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from alpha_bot.research import ai_scores, fed_scores  # noqa: E402

TRADING_DAYS = 252                      # annualization, as backtest/validation.py and the virtual runner
PAPER_REF = "origin/paper-reports"
MAIN_REF = "origin/main"


def raised_bar(base: float, versions: int) -> float:
    """v1 §8 / FED §8: P1's t threshold = base × √versions, rounded up to 0.01."""
    return math.ceil(round(base * math.sqrt(versions) * 100, 9)) / 100


AI_VERSIONS = 2                         # v1 + V2 (V2 §6.1 "Multiplicity"); D-H / D-D / D-S are not versions
AI_T_BAR = raised_bar(2.24, AI_VERSIONS)                    # 3.17
FED_T_BAR = raised_bar(2.24, 1)                             # 2.24 (family fwd_fed_reader, size 1)
assert AI_T_BAR == 3.17 and FED_T_BAR == 2.24


@dataclass(frozen=True)
class AiSpec:
    key: str
    prereg: str
    tilt: str
    control: str
    scores_dir: str
    prefix: str
    kinds: tuple[str, ...] | None       # None = every kind counts (v1); V2: earnings releases only
    min_names: int                      # P1: months with fewer scored names are skipped and counted
    clock_names: int                    # clock starts at the first month-end with ≥ this many names s ≠ 0
    ir_bar: float = 0.50
    t_bar: float = AI_T_BAR
    nominal_start: date = date(2026, 11, 30)
    looks: tuple[date, date] = (date(2027, 12, 1), date(2028, 12, 1))
    months: tuple[int, int] = (12, 24)
    coverage_from: date = date(2027, 2, 1)
    coverage_share: float = 0.70
    coverage_days: int = 100


V1 = AiSpec("v1", "research/prereg/forward_ai_analyst_2026-11.md", "ai_tilt_top100", "top100_capweight",
            "research/ai_scores", "top100_us", None, 20, 50)
V2 = AiSpec("V2", "research/prereg/forward_ai_analyst_2026-11-02_v2.md", "ai_tilt_next400", "next400_capweight",
            "research/ai_scores_next400", "next400_us", ("earnings_release",), 80, 200)
DIAG_LEDGERS = ("ai_tilt_top100_h3", "ai_q5_top100", "ai_q1_top100")

FED_PREREG = "research/prereg/forward_fed_reader_2026-11.md"
FED_LOOKS = (date(2028, 12, 1), date(2029, 12, 1))
FED_FIRST_EVENT = date(2026, 11, 4)
FED_MIN_EVENTS = 24
FED_KILL_EVENTS = 16
FED_HORIZON = 15                        # sessions of R
FED_IR_BAR = 0.30

AMBIGUITIES = {
    "ai": [
        "P1 t uses the months actually computed (skipped months excluded) and the sample sd (ddof 1).",
        "P1 S is the raw company score (§4.2), restricted to the snapshot names with s ≠ 0 at the decision AND a "
        "total-return close at both month ends; a name without a close at the next month end (e.g. delisted) is "
        "left out of that month and counted under 'no return'.",
        "P1 counts rows by §4.2's dates only (scored_at and accepted UTC dates < d). §5 says a score reaching the "
        "release after a decision is not used for it; rows counted here whose file reached main after d are "
        "counted as 'late rows' (diagnostic), not removed.",
        "P2 cumulative active return = tilt cumulative return − control cumulative return over the window "
        "(clock-start close → last month-end close of the look); IR = mean/sd(daily tilt − control) × √252.",
        "P3 counts every non-empty line of the version's score files: 'valid' = schema-valid AND rubric 1.0; "
        "'scored_at ≤ accepted' is checked on the raw line (the validator would only call it invalid); V2 rows "
        "with kind ≠ earnings_release count as invalid AND must be zero ('only earnings_release rows').",
        "P3 coverage: at each month-end decision from 2027-02-01 in the look, the share of snapshot names with a "
        "counted filing accepted ≤ 100 days before the decision.",
        "P5 uses Hansen's SPA_c p-value (`spa_test`, n_boot 2000, seed 0) on V2's window; the four series are "
        "daily return differences on the sessions all six ledgers share.",
        "Kill: checked at each month end once ≥ 6 months are computed; the scorer-outage (30 days) rule is not "
        "computable from score files (a day without filings writes no file) and is reported as not checked.",
        "D-S uses the full IC's months and only names with S ≠ 0 under both definitions; IC by model id rebuilds "
        "S from that model's rows only.",
    ],
    "fed": [
        "d_e = the first ledger session dated after the UTC date of the event's first scored_at (as the §4.2 "
        "'dates < d' rule); R runs from the open of the next session to the close of the 15th session counted "
        "from it (inclusive).",
        "An event counts at a look only if its 15-session window is complete in the data before the look date.",
        "Business days are Monday-Friday (as fed_scores.events); holidays are not removed.",
        "P3 '≥ 90% of events scored within 3 business days' is over events that have any row; an FOMC document "
        "never scored at all is invisible to the score files and is not counted.",
        "P3 latency = weekdays from the scored_at UTC date to the UTC date of the earliest release/history tag "
        "containing the main commit that added the row's file (first-parent); rows without a release tag yet are "
        "reported, not counted.",
        "P2 window = the sessions after the later ledger start through the last session before the look date.",
    ],
}


# ====================================================================== sources
class PaperSource:
    """`reports/virtual/<name>/equity.csv` from a git ref (git show only) or a directory."""

    def __init__(self, repo: Path, ref: str = PAPER_REF, root: str | None = None, git: str | None = None):
        self.repo, self.ref, self.root = repo, ref, Path(root) if root else None
        self.git = git or shutil.which("git") or "/usr/bin/git"

    def text(self, rel: str) -> str | None:
        if self.root is not None:
            p = self.root / rel
            return p.read_text() if p.is_file() else None
        r = subprocess.run([self.git, "-C", str(self.repo), "show", f"{self.ref}:{rel}"], capture_output=True,
                           text=True, timeout=60)
        return r.stdout if r.returncode == 0 else None

    def equity(self, name: str) -> pd.DataFrame | None:
        t = self.text(f"reports/virtual/{name}/equity.csv")
        if t is None:
            return None
        df = pd.read_csv(StringIO(t))
        if df.empty:
            return pd.DataFrame(columns=["equity", "spy_close"], index=pd.DatetimeIndex([], name="session"))
        df["session"] = pd.to_datetime(df["session"])
        return df.set_index("session")[["equity", "spy_close"]].astype(float)


class Prices:
    """Total-return closes (and opens) per symbol; fetched lazily, once per symbol set."""

    def __init__(self, loader: Callable[[list[str], date, date], dict[str, pd.DataFrame]], start: date, end: date):
        self.loader, self.start, self.end = loader, start, end
        self._bars: dict[str, pd.DataFrame] = {}
        self._asked: set[str] = set()

    def ensure(self, symbols: Iterable[str]) -> None:
        """Load every symbol not loaded yet over the whole [start, end] range (one call per new symbol set)."""
        need = sorted(set(symbols) - self._asked)
        if need:
            got = self.loader(need, self.start, self.end)
            self._asked |= set(need)
            for s, df in got.items():
                d = df.copy()
                d.index = pd.DatetimeIndex(pd.to_datetime(d.index)).tz_localize(None).normalize()
                self._bars[s] = d

    def at(self, symbol: str, day: pd.Timestamp, col: str = "close") -> float | None:
        df = self._bars.get(symbol)
        if df is None or day not in df.index:
            return None
        v = float(df.at[day, col])
        return v if math.isfinite(v) and v > 0 else None


def csv_loader(directory: str) -> Callable[[list[str], date, date], dict[str, pd.DataFrame]]:
    def load(symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
        out = {}
        for s in symbols:
            p = Path(directory) / f"{s}.csv"
            if p.is_file():
                df = pd.read_csv(p, parse_dates=["session"]).set_index("session")
                out[s] = df[["open", "close"]].astype(float)
        return out
    return load


def alpaca_loader(symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
    """Alpaca adjusted (total-return) daily bars through the paper engine's DataSource (`data/live.py`)."""
    import tempfile

    from alpha_bot.data.live import AlpacaLiveData

    with tempfile.TemporaryDirectory(prefix="ai_readout_") as tmp:
        src = AlpacaLiveData(cache_dir=tmp, log=None)
        return src.daily_bars(symbols, start - timedelta(days=7), end + timedelta(days=1), adjustment="all")


class GitHistory:
    """When a score file reached main (first-parent add commit) and the earliest release tag containing it."""

    TAG_RE = re.compile(r"release/history/(\d{8}T\d{6}Z)")

    def __init__(self, repo: Path, main_ref: str = MAIN_REF, git: str | None = None):
        self.repo, self.main_ref = repo, main_ref
        self.git = git or shutil.which("git") or "/usr/bin/git"
        self._cache: dict[str, tuple[datetime | None, datetime | None]] = {}

    def _run(self, *args: str) -> str:
        r = subprocess.run([self.git, "-C", str(self.repo), *args], capture_output=True, text=True, timeout=60)
        return r.stdout if r.returncode == 0 else ""

    def times(self, rel: str) -> tuple[datetime | None, datetime | None]:
        """(main arrival, release arrival) of a repo file, UTC; None when unknown."""
        if rel not in self._cache:
            out = self._run("log", "--first-parent", "--diff-filter=A", "--format=%H %cI", self.main_ref, "--", rel)
            lines = [ln.split() for ln in out.splitlines() if ln.strip()]
            if not lines:
                self._cache[rel] = (None, None)
            else:
                sha, when = lines[-1]
                main_t = datetime.fromisoformat(when).astimezone(UTC)
                tags = self._run("tag", "-l", "release/history/*", "--contains", sha).split()
                ts = [datetime.strptime(m.group(1), "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
                      for t in tags if (m := self.TAG_RE.match(t))]
                self._cache[rel] = (main_t, min(ts) if ts else None)
        return self._cache[rel]


# ====================================================================== statistics
def spearman(x: Iterable[float], y: Iterable[float]) -> float | None:
    a, b = pd.Series(list(x), dtype=float), pd.Series(list(y), dtype=float)
    if len(a) < 3 or a.nunique() < 2 or b.nunique() < 2:
        return None
    return float(a.rank().corr(b.rank()))


def mean_t(xs: list[float]) -> tuple[float | None, float | None, float | None]:
    """(mean, sd, t = mean / (sd / √n)) with the sample sd; None where undefined."""
    if not xs:
        return None, None, None
    m = float(np.mean(xs))
    if len(xs) < 2:
        return m, None, None
    sd = float(np.std(xs, ddof=1))
    return m, sd, (m / (sd / math.sqrt(len(xs))) if sd > 0 else None)


def corr_t(rho: float | None, n: int) -> float | None:
    """FED P1: t = ρ√(N−2)/√(1−ρ²)."""
    if rho is None or n < 3 or abs(rho) >= 1:
        return None
    return rho * math.sqrt(n - 2) / math.sqrt(1 - rho * rho)


def active(a: pd.DataFrame, b: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp | None) -> dict[str, Any]:
    """Daily active return a − b on the shared sessions after ``start`` through ``end``; cumulative, IR, SPY."""
    idx = a.index.intersection(b.index)
    idx = idx[(idx >= start) & ((idx <= end) if end is not None else True)]
    out: dict[str, Any] = {"days": max(len(idx) - 1, 0), "from": None, "to": None, "cum_active": None, "ir": None,
                           "a_minus_spy": None, "b_minus_spy": None}
    if len(idx) < 2 or idx[0] != start:
        return out
    ea, eb, spy = a.loc[idx, "equity"], b.loc[idx, "equity"], a.loc[idx, "spy_close"]
    d = (ea.pct_change() - eb.pct_change()).iloc[1:]
    ca, cb, cs = ea.iloc[-1] / ea.iloc[0] - 1, eb.iloc[-1] / eb.iloc[0] - 1, spy.iloc[-1] / spy.iloc[0] - 1
    sd = float(d.std(ddof=1)) if len(d) > 1 else 0.0
    out.update({"from": str(idx[0].date()), "to": str(idx[-1].date()), "cum_active": float(ca - cb),
                "ir": float(d.mean() / sd * math.sqrt(TRADING_DAYS)) if sd > 0 else None,
                "a_minus_spy": float(ca - cs), "b_minus_spy": float(cb - cs)})
    return out


def daily_diff(a: pd.DataFrame, b: pd.DataFrame) -> pd.Series:
    idx = a.index.intersection(b.index)
    return (a.loc[idx, "equity"].pct_change() - b.loc[idx, "equity"].pct_change()).iloc[1:]


def month_ends(sessions: pd.DatetimeIndex) -> list[pd.Timestamp]:
    """Last session of each month whose following month already has a session (a finished month)."""
    s = pd.Series(sessions, index=sessions).sort_index()
    if s.empty:
        return []
    last = s.groupby(s.index.to_period("M")).max()
    return [pd.Timestamp(x) for x in last.iloc[:-1]]


def weekdays_between(a: date, b: date) -> int:
    """Weekdays in (a, b]."""
    return sum(1 for i in range(1, (b - a).days + 1) if (a + timedelta(days=i)).weekday() < 5)


def add_months(d: date, k: int) -> date:
    y, m = divmod(d.month - 1 + k, 12)
    return date(d.year + y, m + 1, d.day)


# ====================================================================== score files (raw lines for P3)
def raw_lines(directory: Path) -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []
    for f in sorted(directory.glob("*.jsonl")) if directory.is_dir() else []:
        for line in f.read_text().splitlines():
            if line.strip():
                try:
                    out.append((f.name, json.loads(line)))
                except json.JSONDecodeError:
                    out.append((f.name, None))
    return out


def _ts_violation(row: Any, field_name: str) -> bool:
    try:
        return ai_scores._utc(row["scored_at"]) <= ai_scores._utc(row[field_name])
    except (TypeError, KeyError, ValueError, AttributeError):
        return False


def integrity(lines: list[tuple[str, Any]], validate: Callable[[Any], list[str]], time_field: str,
              kinds: tuple[str, ...] | None = None) -> dict[str, Any]:
    n = len(lines)
    valid = ts_bad = no_model = wrong_kind = 0
    for _, row in lines:
        ok = isinstance(row, dict) and not validate(row) and row.get("rubric_version") == "1.0"
        off_kind = kinds is not None and isinstance(row, dict) and row.get("kind") not in kinds
        valid += ok and not off_kind
        wrong_kind += off_kind
        ts_bad += _ts_violation(row, time_field)
        no_model += not (isinstance(row, dict) and isinstance(row.get("model_id"), str) and row["model_id"].strip()
                         and row.get("rubric_version") == "1.0")
    share = valid / n if n else None
    out = {"rows": n, "valid": valid, "valid_share": share, "scored_le_time": ts_bad,
           "missing_model_or_rubric": no_model}
    rules = [share is not None and share >= 0.95, ts_bad == 0, no_model == 0]
    if kinds is not None:
        out["non_earnings_rows"] = wrong_kind
        rules.append(wrong_kind == 0)
    out["pass_so_far"] = all(rules)
    return out


# ====================================================================== AI analyst (v1, V2, diagnostics)
@dataclass
class AiContext:
    repo: Path
    paper: PaperSource
    prices: Prices
    history: GitHistory | None
    today: date
    ledgers: dict[str, pd.DataFrame | None] = field(default_factory=dict)

    def ledger(self, name: str) -> pd.DataFrame | None:
        if name not in self.ledgers:
            self.ledgers[name] = self.paper.equity(name)
        return self.ledgers[name]


def snapshots(repo: Path, prefix: str) -> list[tuple[date, pd.DataFrame]]:
    from alpha_bot.data.top100 import read_snapshot, snapshot_date
    from alpha_bot.data.top100 import snapshots as paths

    return [(snapshot_date(p), read_snapshot(p)) for p in paths(repo / "research" / "universe", prefix)]


def snapshot_at(snaps: list[tuple[date, pd.DataFrame]], d: date) -> pd.DataFrame | None:
    usable = [df for sd, df in snaps if sd <= d]
    return usable[-1] if usable else None


def score_rows(repo: Path, spec: AiSpec) -> list[dict]:
    rows = ai_scores.load_scores(repo / spec.scores_dir).rows
    return [r for r in rows if spec.kinds is None or r["kind"] in spec.kinds]


def scored_names(rows: list[dict], snap: pd.DataFrame, d: date) -> dict[int, tuple[str, float]]:
    """CIK → (ticker, S) for snapshot names with s ≠ 0 at decision d."""
    S = ai_scores.company_scores(rows, d)
    return {int(c): (str(t), S[int(c)]) for t, c in zip(snap["ticker"], snap["cik"], strict=True)
            if int(c) in S and S[int(c)] != 0}


def clock(ctx: AiContext, spec: AiSpec, rows: list[dict], snaps, cal: list[pd.Timestamp]) -> dict[str, Any]:
    """The verdict clock start (first month-end ≥ nominal with ≥ clock_names names s ≠ 0) and the shift."""
    cands = [x for x in cal if x.date() >= spec.nominal_start]
    for k, d in enumerate(cands):
        snap = snapshot_at(snaps, d.date())
        n = len(scored_names(rows, snap, d.date())) if snap is not None else 0
        if n >= spec.clock_names:
            return {"start": d, "shift_months": k, "names_at_start": n, "decided": True}
    preview_day = ctx.today
    snap = snapshot_at(snaps, preview_day)
    n = len(scored_names(rows, snap, preview_day)) if snap is not None else 0
    return {"start": None, "shift_months": len(cands), "decided": False, "preview_date": str(preview_day),
            "preview_names": n, "needed": spec.clock_names}


def month_ic(ctx: AiContext, rows: list[dict], snaps, d0: pd.Timestamp, d1: pd.Timestamp, min_names: int,
             names_filter: set[int] | None = None) -> dict[str, Any]:
    snap = snapshot_at(snaps, d0.date())
    names = scored_names(rows, snap, d0.date()) if snap is not None else {}
    if names_filter is not None:
        names = {c: v for c, v in names.items() if c in names_filter}
    ctx.prices.ensure([t for t, _ in names.values()])
    xs, ys, ciks, no_ret = [], [], [], 0
    for c, (t, s) in sorted(names.items()):
        p0, p1 = ctx.prices.at(t, d0), ctx.prices.at(t, d1)
        if p0 is None or p1 is None:
            no_ret += 1
            continue
        xs.append(s)
        ys.append(p1 / p0 - 1)
        ciks.append(c)
    out = {"decision": str(d0.date()), "next": str(d1.date()), "names": len(xs), "no_return": no_ret,
           "ciks": ciks, "ic": None, "skipped": len(xs) < min_names}
    if not out["skipped"]:
        out["ic"] = spearman(xs, ys)
        out["skipped"] = out["ic"] is None
    return out


def late_rows(ctx: AiContext, spec: AiSpec, rows: list[dict], d: date) -> int | None:
    """Rows counted for d whose score file reached main after d (§5 diagnostic); None without git history."""
    if ctx.history is None:
        return None
    files = {f"{spec.scores_dir}/{ai_scores._utc(r['scored_at']).date().isoformat()}.jsonl"
             for r in ai_scores.counted(rows, d)}
    late = set()
    for rel in files:
        main_t, _ = ctx.history.times(rel)
        if main_t is None or main_t.date() > d:
            late.add(rel)
    return sum(1 for r in ai_scores.counted(rows, d)
               if f"{spec.scores_dir}/{ai_scores._utc(r['scored_at']).date().isoformat()}.jsonl" in late)


def readout_version(ctx: AiContext, spec: AiSpec, limit: int | None = None) -> dict[str, Any]:
    """One version's bars; ``limit`` = the look's month count (a verdict reads exactly those months)."""
    rows = score_rows(ctx.repo, spec)
    snaps = snapshots(ctx.repo, spec.prefix)
    ctrl = ctx.ledger(spec.control)
    cal = month_ends(ctrl.index) if ctrl is not None else []
    ck = clock(ctx, spec, rows, snaps, cal)
    shift = ck["shift_months"] if ck["decided"] else 0
    looks = [add_months(x, shift) for x in spec.looks]
    out: dict[str, Any] = {"version": spec.key, "prereg": spec.prereg, "tilt": spec.tilt, "control": spec.control,
                           "clock": {k: (str(v.date()) if isinstance(v, pd.Timestamp) else v) for k, v in ck.items()},
                           "look_dates": [str(x) for x in looks], "t_bar": spec.t_bar, "ir_bar": spec.ir_bar}
    lines = raw_lines(ctx.repo / spec.scores_dir)
    out["P3"] = integrity(lines, ai_scores.validate_row, "accepted", spec.kinds)
    if not ck["decided"]:
        out["months"] = []
        out["P1"] = {"months": 0, "skipped": 0, "mean_ic": None, "t": None, "pass_so_far": False}
        out["P2"] = {"days": 0, "pass_so_far": False}
        out["_cal"], out["_rows"], out["_snaps"], out["_start"] = cal, rows, snaps, None
        return out
    start = ck["start"]
    periods = [d for d in cal if d >= start]
    if limit is not None:
        periods = periods[:limit + 1]
    months = [month_ic(ctx, rows, snaps, a, b, spec.min_names) for a, b in zip(periods, periods[1:], strict=False)]
    out["months"] = [{k: v for k, v in m.items() if k != "ciks"} for m in months]
    ics = [m["ic"] for m in months if not m["skipped"]]
    mean, sd, t = mean_t(ics)
    out["P1"] = {"months": len(ics), "skipped": sum(m["skipped"] for m in months), "mean_ic": mean, "sd": sd,
                 "t": t, "pass_so_far": bool(mean is not None and mean > 0 and t is not None and t >= spec.t_bar)}
    end = periods[-1] if len(periods) > 1 else None
    tl = ctx.ledger(spec.tilt)
    p2 = active(tl, ctrl, start, end) if tl is not None and end is not None else {"days": 0}
    p2["pass_so_far"] = bool(p2.get("cum_active") is not None and p2["cum_active"] > 0
                             and p2.get("ir") is not None and p2["ir"] >= spec.ir_bar)
    out["P2"] = p2
    cov = []
    for d in periods[:-1]:
        if d.date() < spec.coverage_from:
            continue
        snap = snapshot_at(snaps, d.date())
        cik_set = {int(c) for c in snap["cik"]} if snap is not None else set()
        have = {int(r["cik"]) for r in ai_scores.counted(rows, d.date())
                if (d.date() - ai_scores._utc(r["accepted"]).date()).days <= spec.coverage_days}
        share = len(have & cik_set) / len(cik_set) if cik_set else None
        cov.append({"decision": str(d.date()), "share": share})
    out["P3"]["coverage"] = cov
    out["P3"]["pass_so_far"] = out["P3"]["pass_so_far"] and all(
        c["share"] is not None and c["share"] >= spec.coverage_share for c in cov)
    out["late_rows"] = {str(d.date()): late_rows(ctx, spec, rows, d.date()) for d in periods[:-1]}
    km = out["P1"]
    out["kill"] = {"checked": km["months"] >= 6,
                   "met": bool(km["months"] >= 6 and km["mean_ic"] is not None and km["mean_ic"] < 0
                               and km["t"] is not None and km["t"] <= -2.0),
                   "timestamp_bug": out["P3"]["scored_le_time"] > 0, "scorer_outage": "not computable"}
    out["_cal"], out["_rows"], out["_snaps"], out["_start"], out["_months"] = cal, rows, snaps, start, months
    out["_periods"] = periods
    return out


def diagnostics(ctx: AiContext, v1: dict[str, Any], v2: dict[str, Any]) -> dict[str, Any]:
    """D-H, D-D, D-S, v1 IC by model id, V2 P5 (SPA). None of these but P5 enter a verdict."""
    out: dict[str, Any] = {}
    start = v1["_start"]
    ctrl, tilt = ctx.ledger(V1.control), ctx.ledger(V1.tilt)
    h3, q5, q1 = (ctx.ledger(n) for n in DIAG_LEDGERS)
    periods = v1.get("_periods", [])
    end = periods[-1] if len(periods) > 1 else None
    if start is None or end is None or ctrl is None:
        out["note"] = "no complete month after the v1 clock start yet"
    else:
        dh: dict[str, Any] = {}
        if h3 is not None:
            dh["ir_h3_vs_control"] = active(h3, ctrl, start, end).get("ir")
            if tilt is not None:
                dh["ir_h3_minus_tilt"] = active(h3, tilt, start, end).get("ir")
        rows, snaps = v1["_rows"], v1["_snaps"]
        lags = {}
        for lag in (1, 2, 3):
            ics = []
            for i in range(len(periods) - lag):
                a, b0, b1 = periods[i], periods[i + lag - 1], periods[i + lag]
                m = month_ic(ctx, rows, snaps, a, b1, V1.min_names) if lag == 1 else None
                if lag > 1:
                    snap = snapshot_at(snaps, a.date())
                    names = scored_names(rows, snap, a.date()) if snap is not None else {}
                    ctx.prices.ensure([t for t, _ in names.values()])
                    xs, ys = [], []
                    for _, (t, s) in sorted(names.items()):
                        p0, p1 = ctx.prices.at(t, b0), ctx.prices.at(t, b1)
                        if p0 is not None and p1 is not None:
                            xs.append(s)
                            ys.append(p1 / p0 - 1)
                    ic = spearman(xs, ys) if len(xs) >= V1.min_names else None
                else:
                    ic = None if m["skipped"] else m["ic"]
                if ic is not None:
                    ics.append(ic)
            mean, _, t = mean_t(ics)
            lags[str(lag)] = {"months": len(ics), "mean_ic": mean, "t": t}
        dh["v1_ic_by_lag"] = lags
        out["D-H"] = dh
        if q5 is not None and q1 is not None:
            spread, up, down = [], [], []
            for a, b in zip(periods, periods[1:], strict=False):
                def ret(led, a=a, b=b):
                    return led.at[b, "equity"] / led.at[a, "equity"] - 1 if a in led.index and b in led.index else None
                r5, r1, rc = ret(q5), ret(q1), ret(ctrl)
                if None not in (r5, r1, rc):
                    spread.append(r5 - r1)
                    up.append(r5 - rc)
                    down.append(rc - r1)
            m, _, t = mean_t(spread)
            out["D-D"] = {"months": len(spread), "spread_mean": m, "spread_t": t,
                          "q5_minus_control_mean": mean_t(up)[0], "control_minus_q1_mean": mean_t(down)[0]}
        months = [m for m in v1["_months"] if not m["skipped"]]
        er_rows = [r for r in rows if r["kind"] == "earnings_release"]
        ds = []
        for m in months:
            a, b = pd.Timestamp(m["decision"]), pd.Timestamp(m["next"])
            r = month_ic(ctx, er_rows, snaps, a, b, 0, set(m["ciks"]))
            ds.append(r["ic"])
        out["D-S"] = {"months": len(months), "ic_full_mean": mean_t([m["ic"] for m in months])[0],
                      "ic_earnings_only_mean": mean_t([x for x in ds if x is not None])[0]}
        by_model = {}
        for mid in sorted({r["model_id"] for r in rows}):
            mr = [r for r in rows if r["model_id"] == mid]
            ics = [x["ic"] for a, b in zip(periods, periods[1:], strict=False)
                   if not (x := month_ic(ctx, mr, snaps, a, b, V1.min_names))["skipped"]]
            by_model[mid] = {"months": len(ics), "mean_ic": mean_t(ics)[0]}
        out["v1_ic_by_model"] = by_model
    out["P5"] = p5(ctx, v2)
    return out


def p5(ctx: AiContext, v2: dict[str, Any]) -> dict[str, Any]:
    start = v2["_start"]
    periods = v2.get("_periods", [])
    names = [V1.tilt, V1.control, V2.tilt, V2.control, *DIAG_LEDGERS]
    led = {n: ctx.ledger(n) for n in names}
    if start is None or len(periods) < 2 or any(v is None for v in led.values()):
        return {"days": 0, "p_spa_c": None, "pass_so_far": False}
    end = periods[-1]
    cols = {"v1 tilt − control": daily_diff(led[V1.tilt], led[V1.control]),
            "V2 tilt − control": daily_diff(led[V2.tilt], led[V2.control]),
            "D-H − v1 control": daily_diff(led["ai_tilt_top100_h3"], led[V1.control]),
            "q5 − q1": daily_diff(led["ai_q5_top100"], led["ai_q1_top100"])}
    df = pd.DataFrame(cols).dropna()
    df = df[(df.index > start) & (df.index <= end)]
    if len(df) < 30:
        return {"days": len(df), "p_spa_c": None, "pass_so_far": False, "note": "SPA needs ≥ 30 days"}
    from alpha_bot.backtest.validation import spa_test

    r = spa_test(df, n_boot=2000, seed=0)
    return {"days": len(df), "p_spa_c": r.p_spa_consistent, "best": r.best, "pass_so_far": r.p_spa_consistent <= 0.10}


def ai_verdict(v: dict[str, Any], look: int, audit_ok: bool, p5_res: dict[str, Any] | None) -> str:
    bars = [v["P1"]["pass_so_far"], v["P2"]["pass_so_far"], v["P3"]["pass_so_far"], audit_ok]
    if p5_res is not None:
        bars.append(p5_res["pass_so_far"])
    if all(bars):
        return "PASS"
    if look == 1:
        return "KILL" if v.get("kill", {}).get("met") or v.get("kill", {}).get("timestamp_bug") else "EXTEND"
    return "FAIL"


def run_ai(ctx: AiContext, verdict: bool, look: int, audit: str | None) -> tuple[dict[str, Any], int]:
    lim = (V1.months[look - 1], V2.months[look - 1]) if verdict else (None, None)
    v1, v2 = readout_version(ctx, V1, lim[0]), readout_version(ctx, V2, lim[1])
    diag = diagnostics(ctx, v1, v2)
    res: dict[str, Any] = {"test": "FWD-AI-1 + FWD-AI-2", "today": str(ctx.today), "mode": "progress",
                           "ambiguities": AMBIGUITIES["ai"]}
    code = 0
    for v, spec in ((v1, V1), (v2, V2)):
        lk = date.fromisoformat(v["look_dates"][look - 1])
        need = spec.months[look - 1]
        if verdict:
            if not v["clock"]["decided"] or ctx.today < lk:
                v["verdict"] = f"REFUSED: look {look} is {lk}; today is {ctx.today}"
                code = 2
            elif v["P1"]["months"] + v["P1"]["skipped"] < need:
                v["verdict"] = f"DATA MISSING: {v['P1']['months'] + v['P1']['skipped']} of {need} months complete"
                code = 2
            else:
                audit_ok = bool(audit and Path(audit).is_file())
                v["verdict"] = ai_verdict(v, look, audit_ok, diag["P5"] if spec is V2 else None)
                v["P4"] = {"audit": audit, "met": audit_ok}
        for k in [k for k in v if k.startswith("_")]:
            v.pop(k)
    if verdict:
        res["mode"] = f"verdict look {look}"
    res["v1"], res["V2"], res["diagnostics"] = v1, v2, diag
    return res, code


# ====================================================================== Fed reader
FED_LEDGERS = ("fed_dial_b1", "fed_b1_control")


def fed_event_returns(prices: Prices, sessions: pd.DatetimeIndex, evs: list[dict]) -> list[dict]:
    out = []
    for e in evs:
        scored = ai_scores._utc(e["first_scored"]).date()
        after = sessions[sessions.date > scored]
        row = {**e, "d_e": None, "entry": None, "exit": None, "R": None}
        if len(after) >= 1 + FED_HORIZON:
            de, entry, exit_ = after[0], after[1], after[FED_HORIZON]
            row.update({"d_e": str(de.date()), "entry": str(entry.date()), "exit": str(exit_.date())})
            prices.ensure(["SPY", "BIL"])
            so, sc = prices.at("SPY", entry, "open"), prices.at("SPY", exit_)
            bo, bc = prices.at("BIL", entry, "open"), prices.at("BIL", exit_)
            if None not in (so, sc, bo, bc):
                row["R"] = (sc / so - 1) - (bc / bo - 1)
        out.append(row)
    return out


def fed_rho(pairs: list[tuple[float, float]]) -> dict[str, Any]:
    rho = spearman([a for a, _ in pairs], [b for _, b in pairs])
    return {"n": len(pairs), "rho": rho, "t": corr_t(rho, len(pairs))}


def run_fed(repo: Path, paper: PaperSource, prices: Prices, history: GitHistory | None, today: date,
            verdict: bool, look: int, audit: str | None) -> tuple[dict[str, Any], int]:
    rows = fed_scores.load_scores(repo / "research" / "fed_scores").rows
    lines = raw_lines(repo / "research" / "fed_scores")
    dial, ctrl = (paper.equity(n) for n in FED_LEDGERS)
    sessions = ctrl.index if ctrl is not None else pd.DatetimeIndex([])
    look_d = FED_LOOKS[look - 1]
    sessions_use = sessions[sessions.date < (look_d if verdict else today + timedelta(days=1))]
    evs = fed_event_returns(prices, sessions_use, fed_scores.events(rows, FED_FIRST_EVENT))
    done = [e for e in evs if e["R"] is not None]
    p1 = fed_rho([(e["E"], e["R"]) for e in done])
    p1["events_total"] = len(evs)
    p1["pass_so_far"] = bool(p1["n"] >= FED_MIN_EVENTS and p1["rho"] is not None and p1["rho"] > 0
                             and p1["t"] is not None and p1["t"] >= FED_T_BAR)
    res: dict[str, Any] = {"test": "FWD-FED-1", "prereg": FED_PREREG, "today": str(today), "mode": "progress",
                           "look_dates": [str(x) for x in FED_LOOKS], "t_bar": FED_T_BAR, "ir_bar": FED_IR_BAR,
                           "min_events": FED_MIN_EVENTS, "ambiguities": AMBIGUITIES["fed"], "events": [
                               {k: e[k] for k in ("event", "E", "first_scored", "d_e", "entry", "exit", "R")}
                               for e in evs], "P1": p1}
    if dial is not None and ctrl is not None and len(sessions_use):
        start = max(dial.index.min(), ctrl.index.min())
        p2 = active(dial, ctrl, start, sessions_use[-1])
    else:
        p2 = {"days": 0}
    p2["pass_so_far"] = bool(p2.get("cum_active") is not None and p2["cum_active"] > 0
                             and p2.get("ir") is not None and p2["ir"] >= FED_IR_BAR)
    res["P2"] = p2
    p3 = integrity(lines, fed_scores.validate_row, "published")
    all_groups = fed_scores.events(rows, FED_FIRST_EVENT, max_lag_bdays=10 ** 6)
    p3["events_with_rows"] = len(all_groups)
    p3["events_within_3bd"] = len(evs)
    p3["share_within_3bd"] = len(evs) / len(all_groups) if all_groups else None
    lat, pending = [], 0
    if history is not None:
        for r in fed_scores.first_per_doc(rows):
            if ai_scores._utc(r["published"]).date() < FED_FIRST_EVENT:
                continue
            day = ai_scores._utc(r["scored_at"]).date()
            _, rel_t = history.times(f"research/fed_scores/{day.isoformat()}.jsonl")
            if rel_t is None:
                pending += 1
            else:
                lat.append(weekdays_between(day, rel_t.date()))
    p3["latency_bdays_median"] = float(np.median(lat)) if lat else None
    p3["latency_rows"], p3["latency_no_release_yet"] = len(lat), pending
    p3["p2_decidable"] = p3["latency_bdays_median"] is not None and p3["latency_bdays_median"] <= 2
    p3["pass_so_far"] = bool(p3["pass_so_far"] and p3["share_within_3bd"] is not None
                             and p3["share_within_3bd"] >= 0.90)
    res["P3"] = p3
    res["kill"] = {"checked": p1["n"] >= FED_KILL_EVENTS,
                   "met": bool(p1["n"] >= FED_KILL_EVENTS and p1["rho"] is not None and p1["rho"] < 0
                               and p1["t"] is not None and p1["t"] <= -2.0),
                   "timestamp_bug": p3["scored_le_time"] > 0, "scorer_outage": "not computable"}
    by_doc = {r["doc_id"]: r for r in fed_scores.first_per_doc(rows)}
    diag: dict[str, Any] = {}
    for kind in fed_scores.KINDS:
        pairs = []
        for e in done:
            rs = [by_doc[d] for d in e["docs"] if by_doc[d]["kind"] == kind]
            w = sum(float(r["confidence"]) for r in rs)
            if w > 0:
                pairs.append((sum(float(r["confidence"]) * fed_scores.composite(r) for r in rs) / w, e["R"]))
        diag[f"rho_{kind}"] = fed_rho(pairs)
    lvl = []
    for e in done:
        rs = [by_doc[d] for d in e["docs"]]
        w = sum(float(r["confidence"]) for r in rs)
        if w > 0:
            lvl.append((sum(float(r["confidence"]) * r["stance_level"] for r in rs) / w, e["R"]))
    diag["rho_stance_level"] = fed_rho(lvl)
    for mid in sorted({r["model_id"] for r in rows}):
        pairs = [(e["E"], e["R"]) for e in done if all(by_doc[d]["model_id"] == mid for d in e["docs"])]
        diag[f"rho_model_{mid}"] = fed_rho(pairs)
    res["diagnostics"] = diag
    res["notes"] = ["Report at the verdict (moved here from ISSUES.md Known Bugs, 2026-11-18): fed_dial_b1 decided "
                    "2026-11-06 and 2026-11-09 on 11-04 release code with no scores (release lag), so it missed the "
                    "11-06 move to ~96% SPY (s = +0.39); from 11-10 the scores count, and the dial (0.87 -> 0.85) "
                    "stayed inside B1's 0.10 band around the held 0.80, so dial = control was correct after that. "
                    "It happened before the first counted event (the 11-18 minutes), so no P1 event is affected; P2 "
                    "counts those sessions as dial = control (active return 0) where the rule would have held ~96% "
                    "SPY: report P2 with and without them."]
    code = 0
    if verdict:
        res["mode"] = f"verdict look {look}"
        if today < look_d:
            res["verdict"] = f"REFUSED: look {look} is {look_d}; today is {today}"
            code = 2
        else:
            audit_ok = bool(audit and Path(audit).is_file())
            res["P4"] = {"audit": audit, "met": audit_ok}
            killed = res["kill"]["met"] or res["kill"]["timestamp_bug"]
            if look == 1 and killed:
                res["verdict"] = "KILL"
            elif p1["n"] < FED_MIN_EVENTS or not p3["p2_decidable"]:
                res["verdict"] = "EXTEND" if look == 1 else "FAIL"
            elif p1["pass_so_far"] and p2["pass_so_far"] and p3["pass_so_far"] and audit_ok:
                res["verdict"] = "PASS"
            else:
                res["verdict"] = "EXTEND" if look == 1 else "FAIL"
    return res, code


# ====================================================================== rendering
def _f(x: Any, nd: int = 3, pct: bool = False) -> str:
    if x is None:
        return "—"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x * 100:+.2f}%" if pct else f"{x:+.{nd}f}"
    return str(x)


def _share(x: float | None) -> str:
    return "—" if x is None else f"{x * 100:.1f}%"


def _ok(b: bool) -> str:
    return "meets the bar so far" if b else "not met (yet)"


def render_ai(res: dict[str, Any]) -> str:
    head = ("PROGRESS READOUT, NOT A VERDICT" if res["mode"] == "progress" else res["mode"].upper())
    out = [f"== FWD-AI readout ({head}) · today {res['today']} · IC bar t ≥ {AI_T_BAR} (2 versions, v1 §8)"]
    for key in ("v1", "V2"):
        v = res[key]
        ck = v["clock"]
        out.append(f"\n-- {key}: {v['tilt']} vs {v['control']} ({v['prereg']})")
        if ck["decided"]:
            out.append(f"   clock start {ck['start']} (shift {ck['shift_months']} months, {ck['names_at_start']} "
                       f"names s≠0); looks {', '.join(v['look_dates'])}")
        else:
            out.append(f"   clock not started (first decision {V1.nominal_start if key == 'v1' else V2.nominal_start}"
                       f"): names with s≠0 if decided {ck['preview_date']}: {ck['preview_names']} (needs "
                       f"{ck['needed']}); looks {', '.join(v['look_dates'])} (+ any shift)")
        p1, p2, p3 = v["P1"], v["P2"], v["P3"]
        out.append(f"   P1 IC: {p1['months']} months ({p1['skipped']} skipped), mean {_f(p1['mean_ic'], 4)}, "
                   f"t {_f(p1['t'], 2)} → {_ok(p1['pass_so_far'])}")
        out.append(f"   P2 tilt−control: {p2.get('days', 0)} days, cum {_f(p2.get('cum_active'), pct=True)}, "
                   f"IR {_f(p2.get('ir'), 2)} (bar {v['ir_bar']}) → {_ok(p2['pass_so_far'])}; vs SPY: tilt "
                   f"{_f(p2.get('a_minus_spy'), pct=True)}, control {_f(p2.get('b_minus_spy'), pct=True)} (no bar)")
        extra = f", non-earnings rows {p3['non_earnings_rows']}" if "non_earnings_rows" in p3 else ""
        out.append(f"   P3 integrity: {p3['valid']}/{p3['rows']} valid ({_share(p3['valid_share'])}), "
                   f"scored_at≤accepted {p3['scored_le_time']}, missing model/rubric {p3['missing_model_or_rubric']}"
                   f"{extra}; coverage checks {len(p3.get('coverage', []))} → {_ok(p3['pass_so_far'])}")
        out.append("   P4 audit: not computed (needs the independent audit, CLAUDE.md §6)")
        if "kill" in v:
            out.append(f"   kill check: {'met' if v['kill']['met'] else 'not met'}"
                       f"{' (checked)' if v['kill']['checked'] else ' (from month 6)'}")
        if "verdict" in v:
            out.append(f"   VERDICT: {v['verdict']}")
    d = res["diagnostics"]
    out.append(f"\n-- V2 P5 SPA (family of 4): days {d['P5']['days']}, p(SPA_c) {_f(d['P5']['p_spa_c'], 3)} "
               f"(bar ≤ 0.10) → {_ok(d['P5']['pass_so_far'])}")
    out.append("-- diagnostics (no verdict): " + (d.get("note") or json.dumps(
        {k: v for k, v in d.items() if k != "P5"}, default=str)))
    out.append("\nAmbiguities (reading used):")
    out += [f"  - {a}" for a in res["ambiguities"]]
    return "\n".join(out)


def render_fed(res: dict[str, Any]) -> str:
    head = ("PROGRESS READOUT, NOT A VERDICT" if res["mode"] == "progress" else res["mode"].upper())
    p1, p2, p3 = res["P1"], res["P2"], res["P3"]
    out = [f"== FWD-FED-1 readout ({head}) · today {res['today']} · looks {', '.join(res['look_dates'])}",
           f"   events (scored ≤ 3 bd): {p1['events_total']}, with a complete 15-session R: {p1['n']} (needs "
           f"{res['min_events']})",
           f"   P1 ρ(E,R) {_f(p1['rho'])}, t {_f(p1['t'], 2)} (bar {res['t_bar']}) → {_ok(p1['pass_so_far'])}",
           f"   P2 dial−control: {p2.get('days', 0)} days, cum {_f(p2.get('cum_active'), pct=True)}, IR "
           f"{_f(p2.get('ir'), 2)} (bar {res['ir_bar']}) → {_ok(p2['pass_so_far'])}; vs SPY: dial "
           f"{_f(p2.get('a_minus_spy'), pct=True)}, control {_f(p2.get('b_minus_spy'), pct=True)} (no bar)",
           f"   P3: {p3['valid']}/{p3['rows']} valid, scored_at≤published {p3['scored_le_time']}, missing "
           f"model/rubric {p3['missing_model_or_rubric']}, events within 3 bd {p3['events_within_3bd']}/"
           f"{p3['events_with_rows']}, release latency median {_f(p3['latency_bdays_median'], 1)} bd over "
           f"{p3['latency_rows']} rows ({p3['latency_no_release_yet']} not in a release yet) → "
           f"{_ok(p3['pass_so_far'])}",
           "   P4 audit: not computed (needs the independent audit, CLAUDE.md §6)",
           f"   kill check: {'met' if res['kill']['met'] else 'not met'} (from {FED_KILL_EVENTS} events)"]
    for e in res["events"]:
        r = _f(e["R"], pct=True) if e["R"] is not None else f"pending ({e['exit'] or 'window open'})"
        out.append(f"   event {e['event']}: E {_f(e['E'])}, scored {e['first_scored']}, R {r}")
    if "verdict" in res:
        out.append(f"   VERDICT: {res['verdict']}")
    out += [f"   note: {n}" for n in res["notes"]]
    out.append("Ambiguities (reading used):")
    out += [f"  - {a}" for a in res["ambiguities"]]
    return "\n".join(out)


# ====================================================================== CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("test", choices=("ai", "fed"))
    p.add_argument("--today", default=None)
    p.add_argument("--repo-dir", default=str(REPO))
    p.add_argument("--ref", default=PAPER_REF)
    p.add_argument("--paper-root", default=None, help="read reports/virtual/* from this directory instead of git")
    p.add_argument("--prices-dir", default=None, help="<SYMBOL>.csv (session,open,close) instead of Alpaca")
    p.add_argument("--no-git-history", action="store_true", help="skip release-tag / main-arrival lookups")
    p.add_argument("--verdict", action="store_true", help="the one-time verdict (refused before the look date)")
    p.add_argument("--look", type=int, choices=(1, 2), default=1)
    p.add_argument("--audit", default=None, help="the independent audit file (P4)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    repo = Path(a.repo_dir)
    today = date.fromisoformat(a.today) if a.today else date.today()
    paper = PaperSource(repo, a.ref, a.paper_root)
    first = V1.nominal_start - timedelta(days=7) if a.test == "ai" else FED_FIRST_EVENT
    prices = Prices(csv_loader(a.prices_dir) if a.prices_dir else alpaca_loader, first, today)
    history = None if a.no_git_history else GitHistory(repo)
    if a.test == "ai":
        res, code = run_ai(AiContext(repo, paper, prices, history, today), a.verdict, a.look, a.audit)
        text = render_ai(res)
    else:
        res, code = run_fed(repo, paper, prices, history, today, a.verdict, a.look, a.audit)
        text = render_fed(res)
    print(json.dumps(res, indent=1, default=str) if a.json else text)
    return code


if __name__ == "__main__":
    sys.exit(main())
