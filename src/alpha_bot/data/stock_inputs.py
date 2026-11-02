"""Point-in-time signal inputs for the stock-selection strategies (strategies/library.py).

Builds month-end (date × instrument) panels from SEC EDGAR data, keyed by what the market
could know on each date (CLAUDE.md §6):

* ``gross_profitability``: TTM gross profit / total assets (latest filing ≤ date − 1 day).
* ``accruals``: −(NI_ttm − CFO_ttm) / average assets, where average assets = mean of the
  latest known assets and the assets known 12 months earlier. NI and CFO must cover the
  same TTM period.
* ``net_issuance``: −ln(split-adjusted shares_t / shares_{t−12m}). The share counts are the
  latest known on each date; the split ratio between the two share-count dates comes from
  the raw/adjusted price ratio (see :func:`split_ratio`), rounded to a clean split ratio so
  dividends don't leak in.
* ``sue``: seasonal-random-walk earnings surprise on quarterly net income,
  (NI_q − NI_{q−4}) / std of the 8 prior such changes (≥ 6 required), known from the
  10-Q/10-K **filing date** + 1 day. The 8-K Item 2.02 date (when earnings are actually
  announced, typically 2–5 weeks earlier) is not used: it would need the full filing index
  per company. So this signal is staler than the academic version, which biases it *against*
  us, never toward look-ahead.
* ``insider``: number of distinct insiders with open-market purchases (Form 4 code P,
  10b5-1 plan trades excluded) filed in the trailing 90 days, lag 1 day; 0 if none.

Financials (SIC 6000–6999, from EDGAR ``submissions``) get NaN gross profitability and
accruals: gross profit and operating cash flow are not meaningful for banks and insurers.
Their issuance and SUE stay. **SIC codes are today's, not point-in-time** (a company that
changed industry is classified by its current code).

Instruments are mapped to SEC CIKs with :func:`resolve_ciks`: first by the issuer CIK that
Form 4 filings reported for that ticker *while the instrument traded* (robust to ticker reuse
and delisted names, which SEC's current ticker map lacks), then by the current ticker map.
"""
from __future__ import annotations

import json
import math
import os
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.data import corporate_actions, edgar
from alpha_bot.data.corporate_actions import CLEAN_SPLIT_RATIOS

SHARED_EDGAR_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar"))
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FINANCIAL_SIC = (6000, 6999)
SIGNALS_FUNDAMENTAL = ("gross_profitability", "accruals", "net_issuance", "sue")

# Clean split ratios (new shares per old share). Forward and reverse splits. Shared list.
_CLEAN = CLEAN_SPLIT_RATIOS


def shared_client() -> edgar.EdgarClient:
    return edgar.EdgarClient(cache_dir=SHARED_EDGAR_CACHE)


# ---------------------------------------------------------------- instruments → CIK
def instrument_spans(close: pd.DataFrame) -> pd.DataFrame:
    """first/last valid session per instrument."""
    v = close.notna()
    first = v.idxmax()
    last = v[::-1].idxmax()
    return pd.DataFrame({"first": first, "last": last})


def base_ticker(instrument: str) -> str:
    return instrument.split("~")[0]


# Delisted / renamed instruments the two automatic routes miss (checked against EDGAR entity names).
MANUAL_CIKS: dict[str, int] = {
    "CBS": 813828,             # CBS Corp → ViacomCBS → Paramount Global
    "VIAC": 813828,
    "VIAB": 1339947,           # Viacom Inc. (2006–2019)
    "DISCK": 1437107,          # Discovery Inc. class C
    "LBRDK": 1611983,          # Liberty Broadband class C
    "RTX~20200402": 101829,    # United Technologies before the Raytheon merger
}


def resolve_ciks(spans: pd.DataFrame, ticker_map: pd.DataFrame, trades: pd.DataFrame,
                 min_filings: int = 3, manual: dict[str, int] | None = None) -> pd.DataFrame:
    """Map each instrument to a CIK. Returns DataFrame[instrument, base, cik, source, n_filings].

    1. "form4": the issuer CIK most often reported on Form 4 filings for this ticker with a
       filing date inside the instrument's trading span (±90 days), if ≥ `min_filings` filings.
    2. "ticker_map": SEC's current ticker map, only for the latest segment of a ticker (no
       "~" suffix), since an older segment's ticker may now belong to someone else.
    Otherwise unresolved (cik = NA).
    """
    tm = ticker_map.set_index("ticker")["cik"]
    t = trades[["issuer_ticker", "issuer_cik", "filing_date", "accession"]].dropna(subset=["issuer_cik"])
    t = t.assign(tk=t["issuer_ticker"].astype(str).str.upper().str.strip().str.replace("-", ".", regex=False))
    by_tk = {k: g for k, g in t.groupby("tk")}
    rows = []
    pad = pd.Timedelta(days=90)
    for inst, r in spans.iterrows():
        base = base_ticker(inst)
        g = by_tk.get(base)
        cik, src, n = pd.NA, "unresolved", 0
        if g is not None:
            g = g[(g["filing_date"] >= r["first"] - pad) & (g["filing_date"] <= r["last"] + pad)]
            if len(g):
                counts = g.drop_duplicates("accession")["issuer_cik"].value_counts()
                if counts.iloc[0] >= min_filings:
                    cik, src, n = int(counts.index[0]), "form4", int(counts.iloc[0])
        if pd.isna(cik) and "~" not in inst:
            key = edgar.normalize_ticker(base)
            if key in tm.index:
                cik, src = int(tm[key]), "ticker_map"
        if pd.isna(cik) and inst in (MANUAL_CIKS if manual is None else manual):
            cik, src = int((MANUAL_CIKS if manual is None else manual)[inst]), "manual"
        rows.append({"instrument": inst, "base": base, "cik": cik, "source": src, "n_filings": n})
    return pd.DataFrame(rows).set_index("instrument")


def fetch_sic(ciks: Iterable[int], client: edgar.EdgarClient | None = None,
              log: Callable[[str], None] = print) -> dict[int, int | None]:
    """Current SIC code per CIK from EDGAR submissions JSON (cached). Not point-in-time."""
    c = client or shared_client()
    out: dict[int, int | None] = {}
    ciks = sorted({int(k) for k in ciks})
    for i, k in enumerate(ciks):
        try:
            p = c.cached(SUBMISSIONS_URL.format(cik=k), f"submissions/CIK{k:010d}.json")
            sic = json.loads(p.read_text()).get("sic")
            out[k] = int(sic) if sic not in (None, "") else None
        except Exception as e:  # noqa: BLE001 — a missing record just means "unknown industry"
            log(f"[sic] CIK {k}: {type(e).__name__}")
            out[k] = None
        if i % 200 == 0:
            log(f"[sic] {i}/{len(ciks)}")
    return out


def download_facts(ciks: Iterable[int], client: edgar.EdgarClient | None = None,
                   log: Callable[[str], None] = print) -> list[int]:
    """Make sure every CIK's companyfacts JSON is cached. Returns CIKs with no XBRL facts."""
    c = client or shared_client()
    missing = []
    ciks = sorted({int(k) for k in ciks})
    for i, k in enumerate(ciks):
        try:
            c.cached(edgar.FACTS_URL.format(cik=k), f"companyfacts/CIK{k:010d}.json")
        except Exception as e:  # noqa: BLE001
            log(f"[facts] CIK {k}: {type(e).__name__}: {e}")
            missing.append(k)
        if i % 100 == 0:
            log(f"[facts] {i}/{len(ciks)}")
    return missing


def load_cik_facts(cik: int, client: edgar.EdgarClient | None = None) -> pd.DataFrame:
    c = client or shared_client()
    frames = []
    for k in edgar.cik_history(int(cik)):
        p = c.cache_dir / f"companyfacts/CIK{k:010d}.json"
        if p.exists():
            frames.append(edgar.parse_company_facts(json.loads(p.read_text())))
    frames = [f for f in frames if len(f)]
    return pd.concat(frames, ignore_index=True) if frames else edgar._EMPTY_FACTS.copy()


def load_eps_like_facts(cik: int, client: edgar.EdgarClient | None = None) -> pd.DataFrame:
    """Net-income facts only (used by SUE). Same tidy format as `parse_company_facts`."""
    f = load_cik_facts(cik, client)
    return f[f["metric"] == "net_income"]


# ---------------------------------------------------------------- split handling
def split_ratio(raw_close: pd.Series, adj_close: pd.Series, d0: pd.Timestamp, d1: pd.Timestamp,
                tol: float = 0.06) -> float:
    """Shares-per-old-share split ratio between dates d0 < d1, from the raw/adjusted price ratio.

    adjusted = raw × F(t), where F jumps at splits (by 1/ratio) and dividends (by a few %).
    F(d1)/F(d0) = ratio × (dividend factor). We round it to the nearest clean split ratio if
    within `tol` (log distance); otherwise 1.0 (dividends, spin-offs and noise are ignored).
    Uses prices on or before each date only, so it's point-in-time as long as d1 ≤ today.
    Returns NaN if either date precedes the price history.
    """
    rc = raw_close.loc[:d1].dropna()
    ac = adj_close.loc[:d1].dropna()
    if rc.empty or ac.empty or rc.index[0] > d0 or ac.index[0] > d0:
        return float("nan")
    f0 = ac.loc[:d0].iloc[-1] / rc.loc[:d0].iloc[-1]
    f1 = ac.iloc[-1] / rc.iloc[-1]
    if not (f0 > 0 and f1 > 0):
        return float("nan")
    x = f1 / f0
    best = min(_CLEAN, key=lambda c: abs(math.log(x / c)))
    if best != 1.0 and abs(math.log(x / best)) <= tol:
        return best
    return 1.0


def repair_unadjusted_splits(bars: pd.DataFrame, min_jump: float = 0.4, tol: float = 0.01) -> tuple[pd.DataFrame, list]:
    """Undo split jumps that Alpaca's adjusted bars left in place (e.g. BIL's 1-for-2 reverse
    split on 2017-11-30: adjusted close 36.6 → 73.2 overnight). Events are (date, price multiplier).

    Only for instruments that cannot genuinely move that much in a day (cash/T-bill ETFs): a
    close-to-close move beyond `min_jump` that is within `tol` (log) of a clean split ratio
    rescales all earlier prices (and inversely the volume). Returns (bars, [(date, ratio)]).

    Thin wrapper over the shared `data.corporate_actions.repair_unadjusted_splits` with
    `require_evidence=False` (the caller asserts the instrument can't move that much). The
    Alpaca loaders (`BulkBars`, `AlpacaDataSource`) now apply the evidence-checked version
    themselves, so on bars from them this is normally a no-op.
    """
    b, reps = corporate_actions.repair_unadjusted_splits(bars, require_evidence=False, min_jump=min_jump, tol=tol)
    return b.copy(), [(pd.Timestamp(r.date), r.multiplier) for r in reps]


MAX_ABS_LOG_ISSUANCE =math.log(10)   # a >10× share change in a year is an XBRL unit error or a SPAC
SPLIT_PAD = pd.Timedelta(days=30)


def _split_candidates(rc: pd.Series, ac: pd.Series, e0: pd.Timestamp, e1: pd.Timestamp, d: pd.Timestamp
                      ) -> list[float]:
    """Split ratio between the two share-count dates, plus the same with the window padded by
    30 days on each side (capped at the decision date d, so nothing after d is used)."""
    exact = split_ratio(rc, ac, e0, min(e1, d))
    first = rc.first_valid_index()
    d0 = e0 - SPLIT_PAD if first is not None and e0 - SPLIT_PAD >= first else e0
    padded = split_ratio(rc, ac, d0, min(e1 + SPLIT_PAD, d))
    return [x for x in (exact, padded) if not math.isnan(x)]


# ---------------------------------------------------------------- fundamental signals
def _lag_months(panel: pd.DataFrame, months: int) -> pd.DataFrame:
    """Value of a month-end panel `months` rows earlier (rows must be consecutive month-ends)."""
    return panel.shift(months)


def fundamental_signal_panels(fund: pd.DataFrame, dates: pd.DatetimeIndex, cik_of: dict[str, int],
                              raw_close: pd.DataFrame, adj_close: pd.DataFrame,
                              financial: set[str]) -> dict[str, pd.DataFrame]:
    """GP/assets, accruals and net issuance (date × instrument) from a `fundamentals_panel`
    frame indexed (date, cik). `dates` must be consecutive month-ends; the 12-month lags are
    read from the row 12 months earlier, i.e. as known 12 months ago."""
    insts = list(cik_of)

    def wide(col: str) -> pd.DataFrame:
        s = fund[col] if col in fund.columns else pd.Series(dtype=float)
        w = s.unstack("ticker") if len(s) else pd.DataFrame(index=dates)
        w = w.reindex(index=dates)
        return pd.DataFrame({i: (w[cik_of[i]] if cik_of[i] in w.columns else np.nan) for i in insts}, index=dates)

    assets = wide("assets").astype(float)
    gp = wide("gross_profitability").astype(float)
    ni, cfo = wide("net_income_ttm").astype(float), wide("operating_cash_flow_ttm").astype(float)
    ni_end, cfo_end = wide("net_income_ttm_end"), wide("operating_cash_flow_ttm_end")
    same = pd.DataFrame(ni_end.to_numpy() == cfo_end.to_numpy(), index=dates, columns=insts)
    avg_assets = (assets + _lag_months(assets, 12)) / 2
    accruals = (-(ni - cfo) / avg_assets).where(same & (avg_assets > 0))

    sh = wide("shares_out").astype(float)
    sh_end = wide("shares_out_end")
    sh_prev, sh_prev_end = _lag_months(sh, 12), _lag_months(sh_end, 12)
    issuance = pd.DataFrame(np.nan, index=dates, columns=insts)
    for inst in insts:
        if inst not in raw_close.columns:
            continue
        rc, ac = raw_close[inst], adj_close[inst]
        cache: dict[tuple, float] = {}
        for d in dates:
            s1, s0, e1, e0 = sh.at[d, inst], sh_prev.at[d, inst], sh_end.at[d, inst], sh_prev_end.at[d, inst]
            if not (s1 > 0 and s0 > 0) or pd.isna(e1) or pd.isna(e0) or e1 <= e0:
                continue
            if (pd.Timestamp(e1) - pd.Timestamp(e0)).days < 180:
                continue
            key = (e0, e1, d)
            if key not in cache:
                cache[key] = _split_candidates(rc, ac, pd.Timestamp(e0), pd.Timestamp(e1), d)
            cands = [r for r in cache[key] if r > 0]
            if not cands:
                continue
            # a split whose ex-date falls a few days from a share-count date is ambiguous: take the
            # candidate that best explains the share change (never one dated after d)
            ratio = min(cands, key=lambda r: abs(math.log(s1 / (s0 * r))))
            x = -math.log(s1 / (s0 * ratio))
            if abs(x) <= MAX_ABS_LOG_ISSUANCE:
                issuance.at[d, inst] = x

    fin = [i for i in insts if i in financial]
    gp.loc[:, fin] = np.nan
    accruals.loc[:, fin] = np.nan
    return {"gross_profitability": gp.where(assets > 0), "accruals": accruals, "net_issuance": issuance}


# ---------------------------------------------------------------- SUE
def _quarter_values(k: pd.DataFrame) -> pd.Series:
    """Discrete quarterly values by period end from facts known at one time (3-month facts,
    plus Q4 = FY − 9-month YTD)."""
    q = k[k["days"].between(75, 105)].sort_values("filed").drop_duplicates("end", keep="last")
    vals = dict(zip(q["end"], q["val"], strict=True))
    ann = k[k["days"].between(340, 390)]
    nine = k[k["days"].between(255, 290)]
    for _, a in ann.iterrows():
        if any(abs((e - a["end"]).days) <= 10 for e in vals):
            continue
        m = nine[(nine["start"] - a["start"]).abs() <= pd.Timedelta(days=10)]
        if len(m):
            vals[a["end"]] = a["val"] - m.sort_values("filed").iloc[-1]["val"]
    return pd.Series(vals, dtype=float).sort_index()


def _sue_at(f: pd.DataFrame, filed, min_hist: int, n_hist: int) -> dict | None:
    """The SUE event at one filing date (None if not computable). See `sue_events`."""
    k = edgar.known_as_of(f, filed)
    qv = _quarter_values(k)
    if len(qv) < 5:
        return None
    ends = list(qv.index)

    def prior_year(e):
        c = [x for x in ends if abs((e - x).days - 364) <= 12]
        return c[0] if c else None

    changes = {}
    for e in ends:
        p = prior_year(e)
        if p is not None:
            changes[e] = qv[e] - qv[p]
    if not changes:
        return None
    q = ends[-1]
    if q not in changes:
        return None
    hist = [changes[e] for e in ends[:-1] if e in changes][-n_hist:]
    if len(hist) < min_hist:
        return None
    sd = float(np.std(hist, ddof=1))
    if sd <= 0:
        return None
    return {"filed": pd.Timestamp(filed), "quarter_end": q, "sue": changes[q] / sd}


def sue_events(ni_facts: pd.DataFrame, min_hist: int = 6, n_hist: int = 8, since=None,
               memo: dict | None = None) -> pd.DataFrame:
    """SUE as of each filing date: DataFrame[filed, quarter_end, sue].

    At each filing date f, quarterly NI is rebuilt from facts filed ≤ f (restatements known by
    then included). The latest quarter q gets SUE = (NI_q − NI_{q−4}) / std(previous
    `n_hist` seasonal changes), requiring ≥ `min_hist` of them.

    `since` skips filing dates before it (each event only uses facts filed ≤ its own date, so
    the remaining events are unchanged). `memo` ({filing date: event or None}) caches events
    across calls; like `since`, it is for the live provider (`data/live_inputs.py`).
    """
    f = ni_facts[ni_facts["form"].isin(edgar.PERIODIC_FORMS)]
    out = []
    for filed in sorted(f["filed"].unique()):
        filed = pd.Timestamp(filed)
        if since is not None and filed < pd.Timestamp(since):
            continue
        if memo is not None and filed in memo:
            ev = memo[filed]
        else:
            ev = _sue_at(f, filed, min_hist, n_hist)
            if memo is not None:
                memo[filed] = ev
        if ev is not None:
            out.append(ev)
    return pd.DataFrame(out, columns=["filed", "quarter_end", "sue"])


def sue_panel(events: dict[str, pd.DataFrame], dates: pd.DatetimeIndex, lag_days: int = 1,
              max_age_days: int = 200) -> pd.DataFrame:
    """Month-end SUE: the latest event filed ≤ date − lag whose quarter ended ≤ max_age_days ago."""
    out = pd.DataFrame(np.nan, index=dates, columns=list(events))
    for inst, ev in events.items():
        if ev is None or ev.empty:
            continue
        ev = ev.sort_values("filed")
        filed = ev["filed"].to_numpy(dtype="datetime64[ns]")
        for d in dates:
            cutoff = np.datetime64(d - pd.Timedelta(days=lag_days))
            i = np.searchsorted(filed, cutoff, side="right") - 1
            if i < 0:
                continue
            r = ev.iloc[i]
            if (d - r["quarter_end"]).days <= max_age_days:
                out.at[d, inst] = r["sue"]
    return out


# ---------------------------------------------------------------- insider
def insider_panel(trades: pd.DataFrame, cik_hist: dict[str, list[int]], dates: pd.DatetimeIndex,
                  window_days: int = 90, lag_days: int = 1) -> pd.DataFrame:
    """Distinct non-10b5-1 open-market buyers with Form 4s filed in (cutoff − window, cutoff],
    cutoff = date − lag. 0 when none. Same rule as `edgar.insider_buy_signal`, vectorized."""
    p = trades[(trades["code"] == "P") & ~trades["plan_10b5_1"].astype(bool)]
    out = pd.DataFrame(0.0, index=dates, columns=list(cik_hist))
    by_cik = {int(k): g for k, g in p.groupby("issuer_cik")}
    for inst, ks in cik_hist.items():
        g = pd.concat([by_cik[k] for k in ks if k in by_cik]) if any(k in by_cik for k in ks) else None
        if g is None:
            continue
        fd = g["filing_date"]
        for d in dates:
            cutoff = d - pd.Timedelta(days=lag_days)
            w = g[(fd <= cutoff) & (fd > cutoff - pd.Timedelta(days=window_days))]
            if len(w):
                out.at[d, inst] = float(w["owner_cik"].nunique())
    return out


# ---------------------------------------------------------------- RONI-1 (Investing 101 method) inputs
RONI_FUND_FIELDS = ("debt_to_assets", "assets", "revenue_ttm", "revenue_yoy", "net_income_ttm", "net_income_yoy")


def wide_fundamental(fund: pd.DataFrame, col: str, dates: pd.DatetimeIndex, cik_of: dict[str, int]) -> pd.DataFrame:
    """One column of a `fundamentals_panel` frame (indexed (date, cik)) as dates × instruments."""
    s = fund[col] if col in fund.columns else pd.Series(dtype=float)
    w = s.unstack("ticker") if len(s) else pd.DataFrame(index=dates)
    w = w.reindex(index=dates)
    return pd.DataFrame({i: (w[k] if k in w.columns else np.nan) for i, k in cik_of.items()}, index=dates)


def roni_fundamental_panels(fund: pd.DataFrame, dates: pd.DatetimeIndex, cik_of: dict[str, int]
                            ) -> dict[str, pd.DataFrame]:
    """Month-end panels for the RONI-1 screens (research/prereg/explore_roni_method.md): total debt /
    assets, TTM revenue and net income and their TTM-vs-prior-TTM growth, as known at the filing date
    (`edgar.fundamentals_panel` snapshots, lag 1 day). Float panels, NaN when unknown."""
    return {c: wide_fundamental(fund, c, dates, cik_of).astype(float) for c in RONI_FUND_FIELDS}


def insider_net_panel(trades: pd.DataFrame, cik_hist: dict[str, list[int]], dates: pd.DatetimeIndex,
                      window_days: int = 90, lag_days: int = 1) -> pd.DataFrame:
    """Distinct open-market buyers minus distinct open-market sellers (Form 4 codes P and S, 10b5-1 plan
    trades excluded) with filings dated in (cutoff − window, cutoff], cutoff = date − lag. 0 when none.

    Counts, not dollars: the SEC data sets carry unit errors in `value` (single trades of > $10^15), so a
    dollar net would be driven by bad rows. An insider who both bought and sold in the window counts on
    both sides."""
    t = trades[trades["code"].isin(["P", "S"]) & ~trades["plan_10b5_1"].astype(bool)]
    out = pd.DataFrame(0.0, index=dates, columns=list(cik_hist))
    by_cik = {int(k): g for k, g in t.groupby("issuer_cik")}
    for inst, ks in cik_hist.items():
        parts = [by_cik[k] for k in ks if k in by_cik]
        if not parts:
            continue
        g = pd.concat(parts)
        fd = g["filing_date"]
        for d in dates:
            cutoff = d - pd.Timedelta(days=lag_days)
            w = g[(fd <= cutoff) & (fd > cutoff - pd.Timedelta(days=window_days))]
            if len(w):
                buyers = w.loc[w["code"] == "P", "owner_cik"].nunique()
                sellers = w.loc[w["code"] == "S", "owner_cik"].nunique()
                out.at[d, inst] = float(buyers - sellers)
    return out
