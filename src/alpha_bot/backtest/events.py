"""Event-study harness: next-open entry after EDGAR acceptance, CARs, clustered t-stats (DEV only).

Timing (spec: ``research/prereg/explore_events.md``):

* **Entry** = the first session whose 09:30 ET open is at least ``buffer_minutes`` (30) after the
  acceptance timestamp (:func:`entry_sessions`). Accepted ≤ 09:00 → that day's open, otherwise
  the next session's open. Nothing before the acceptance time is used.
* Day 1 return = entry open → entry close; day k > 1 = close-to-close. The benchmark uses the
  same days (day 1 = its open → close). ``CAR_h`` = Σ_{k≤h} (r_stock − r_bench). After a
  stock's last bar its abnormal return is 0 (cash-out at the last close). Opt-in delisting haircut
  (``abnormal_paths(delist_haircut=...)``, e.g. ``backtest/delisting.delisting_haircuts`` with the EDGAR
  end reason): a failed delisting's cash-out is last close × (1 − haircut), booked as an abnormal return
  of −haircut on the session after its last bar. Off by default, so every logged CAR reproduces.
* A horizon that would need a session after the price panel's last date (clipped to the
  DEV end) is NaN for that event: no 2023 data is ever touched (:class:`HoldoutViolation`
  if a panel or event extends past 2022-12-31).
* t-stats cluster standard errors by event calendar month (CR1 with a G/(G−1) correction).

The veto helpers turn red-flag events into a universe mask edit (:func:`veto_mask`), so a
strategy's own eligibility logic excludes flagged names without editing the strategy.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import DEV, HoldoutViolation

HORIZONS = (5, 20, 60, 120, 250)
OPEN_TIME = pd.Timedelta(hours=9, minutes=30)
CLOSE_TIME = pd.Timedelta(hours=16)
ROUND_TRIP_COST = 0.0010   # 5 bps each way


# ===================================================================== timing
def entry_sessions(accepted_ts: pd.Series | Sequence, sessions: pd.DatetimeIndex,
                   buffer_minutes: int = 30) -> pd.Series:
    """First session s with s + 09:30 ≥ accepted + buffer (NaT if none). ``accepted_ts`` tz-naive Eastern."""
    ts = pd.to_datetime(pd.Series(accepted_ts))
    key = ts + pd.Timedelta(minutes=buffer_minutes) - OPEN_TIME
    sess = pd.DatetimeIndex(sessions).sort_values()
    pos = sess.searchsorted(key.to_numpy(), side="left")
    out = [sess[p] if p < len(sess) else pd.NaT for p in pos]
    return pd.Series(pd.to_datetime(out), index=ts.index)


def known_sessions(accepted_ts: pd.Series | Sequence, sessions: pd.DatetimeIndex) -> pd.Series:
    """Session whose CLOSE is the first one after acceptance (accepted < 16:00 on d → d, else next)."""
    ts = pd.to_datetime(pd.Series(accepted_ts))
    key = ts - CLOSE_TIME            # known at d's close iff d + 16:00 > accepted ⇔ d > key
    sess = pd.DatetimeIndex(sessions).sort_values()
    pos = sess.searchsorted(key.to_numpy(), side="right")
    out = [sess[p] if p < len(sess) else pd.NaT for p in pos]
    return pd.Series(pd.to_datetime(out), index=ts.index)


def _check_panel(df: pd.DataFrame | pd.Series) -> None:
    if len(df.index) and pd.Timestamp(df.index.max()) > DEV[1]:
        raise HoldoutViolation("event study panels must be clipped to DEV (≤ 2022-12-31)")


# ===================================================================== returns
def abnormal_paths(events: pd.DataFrame, opens: pd.DataFrame, closes: pd.DataFrame,
                   bench_open: pd.DataFrame, bench_close: pd.DataFrame, max_h: int = max(HORIZONS),
                   raw_close: pd.DataFrame | None = None, min_price: float = 1.0, min_history: int = 20,
                   delist_haircut: Mapping[str, float] | None = None) -> tuple[np.ndarray, pd.DataFrame]:
    """Daily abnormal returns for each event, shape (n_events, max_h); NaN past the panel end.

    ``events`` needs columns ``instrument``, ``entry`` (session), ``bench`` (column of the bench
    frames). Returns (paths, status) where status has ``ok`` and ``reason`` per event (rows kept in
    the same order). Data filter: prior-session raw close ≥ ``min_price`` and ≥ ``min_history``
    sessions of bars before entry.

    ``delist_haircut`` (opt-in): instrument → haircut in [0, 1] for names whose bars end in a failure
    (`backtest/delisting.delisting_haircuts`). If such a name's bars end before the panel's last session and
    inside the event's horizon, the session after its last bar gets abnormal return −haircut (the holder
    receives last close × (1 − haircut) instead of the last close, then sits in cash as before).
    """
    for f in (opens, closes, bench_open, bench_close):
        _check_panel(f)
    if (pd.to_datetime(events["entry"]) > DEV[1]).any():
        raise HoldoutViolation("event entry after DEV end")
    idx = closes.index
    pos_of = {d: i for i, d in enumerate(idx)}
    n_days = len(idx)
    paths = np.full((len(events), max_h), np.nan)
    ok, reason = [], []
    for j, (inst, entry, b) in enumerate(zip(events["instrument"], events["entry"], events["bench"], strict=True)):
        p = pos_of.get(pd.Timestamp(entry)) if pd.notna(entry) else None
        if p is None or inst not in closes.columns:
            ok.append(False)
            reason.append("no_entry_session" if p is None else "no_bars")
            continue
        c = closes[inst].to_numpy(dtype=float)
        o = opens[inst].to_numpy(dtype=float)
        hist = np.isfinite(c[:p]).sum()
        px = raw_close[inst] if raw_close is not None and inst in raw_close else closes[inst]
        prev = px.iloc[:p].dropna()
        if not np.isfinite(o[p]) or not np.isfinite(c[p]):
            ok.append(False)
            reason.append("no_entry_bar")
            continue
        if hist < min_history or prev.empty or prev.iloc[-1] < min_price:
            ok.append(False)
            reason.append("filter")
            continue
        bo = bench_open[b].to_numpy(dtype=float)
        bc = bench_close[b].to_numpy(dtype=float)
        last_valid = p + int(np.flatnonzero(np.isfinite(c[p:]))[-1])
        cs = pd.Series(c).ffill().to_numpy()
        h_avail = min(max_h, n_days - p)
        ar = np.zeros(h_avail)
        cut = float(delist_haircut.get(inst, 0.0)) if delist_haircut is not None and last_valid < n_days - 1 else 0.0
        if not 0.0 <= cut <= 1.0:
            raise ValueError(f"delisting haircut for {inst!r} must be in [0, 1], got {cut}")
        for k in range(h_avail):
            t = p + k
            if t > last_valid:
                ar[k] = -cut if t == last_valid + 1 else 0.0    # cashed out at the last close (× (1 − haircut))
                continue
            rs = (c[p] / o[p] - 1) if k == 0 else (cs[t] / cs[t - 1] - 1)
            rb = (bc[p] / bo[p] - 1) if k == 0 else (bc[t] / bc[t - 1] - 1)
            ar[k] = rs - rb
        paths[j, :h_avail] = ar
        ok.append(True)
        reason.append("")
    return paths, pd.DataFrame({"ok": ok, "reason": reason}, index=events.index)


def cars_from_paths(paths: np.ndarray, horizons: Sequence[int] = HORIZONS) -> pd.DataFrame:
    """CAR_h = sum of the first h abnormal returns; NaN if any of them is unavailable (past panel end)."""
    out = {}
    for h in horizons:
        seg = paths[:, :h]
        out[f"car_{h}"] = np.where(np.isfinite(seg).all(axis=1), np.nansum(seg, axis=1), np.nan)
    return pd.DataFrame(out)


def event_cars(events: pd.DataFrame, opens: pd.DataFrame, closes: pd.DataFrame, bench_open: pd.DataFrame,
               bench_close: pd.DataFrame, horizons: Sequence[int] = HORIZONS, **kw) -> pd.DataFrame:
    """``events`` + ok/reason + car_h columns (gross) for every horizon."""
    paths, status = abnormal_paths(events, opens, closes, bench_open, bench_close, max(horizons), **kw)
    cars = cars_from_paths(paths, horizons)
    cars.index = events.index
    return pd.concat([events, status, cars], axis=1)


# ===================================================================== statistics
def clustered_t(x: Sequence[float], clusters: Sequence) -> tuple[float, float, int]:
    """(mean, clustered t, n clusters) for H0: mean = 0, CR1 clusters with a G/(G−1) correction."""
    s = pd.Series(np.asarray(x, dtype=float))
    g = pd.Series(list(clusters))
    m = s.notna()
    s, g = s[m].reset_index(drop=True), g[m].reset_index(drop=True)
    n, G = len(s), g.nunique()
    if n < 2 or G < 2:
        return (float(s.mean()) if n else float("nan")), float("nan"), int(G)
    mu = float(s.mean())
    u = (s - mu).groupby(g.values).sum()
    var = G / (G - 1) * float((u ** 2).sum()) / n ** 2
    return mu, (mu / np.sqrt(var) if var > 0 else float("nan")), int(G)


def clustered_diff_t(x: Sequence[float], treat: Sequence[bool], clusters: Sequence) -> tuple[float, float, int]:
    """(mean[treat] − mean[control], clustered t, n clusters): OLS of x on [1, treat], CR1 by cluster
    with a G/(G−1) correction (the dummy's coefficient is exactly the difference in means)."""
    df = pd.DataFrame({"x": np.asarray(x, dtype=float), "d": np.asarray(treat, dtype=float), "g": list(clusters)})
    df = df[np.isfinite(df["x"])]
    G = df["g"].nunique()
    if df["d"].nunique() < 2 or G < 2:
        return float("nan"), float("nan"), int(G)
    X = np.column_stack([np.ones(len(df)), df["d"].to_numpy()])
    y = df["x"].to_numpy()
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    u = y - X @ beta
    meat = np.zeros((2, 2))
    for _, idx in df.groupby("g").indices.items():
        s = X[idx].T @ u[idx]
        meat += np.outer(s, s)
    V = G / (G - 1) * xtx_inv @ meat @ xtx_inv
    se = float(np.sqrt(V[1, 1]))
    return float(beta[1]), (float(beta[1]) / se if se > 0 else float("nan")), int(G)


def window_cars(paths: np.ndarray, start: int, horizons: Sequence[int]) -> pd.DataFrame:
    """CAR over sessions ``start+1 … start+h`` of each path (0-based column ``start`` .. ``start+h−1``):
    ``start=1`` skips day 1, so the window begins at day 1's close. NaN if any day is unavailable."""
    return cars_from_paths(paths[:, start:], horizons)


def car_table(df: pd.DataFrame, horizons: Sequence[int] = HORIZONS, cost: float = ROUND_TRIP_COST,
              cluster_col: str = "month") -> pd.DataFrame:
    """Per horizon: n, mean net CAR, median, clustered t, hit rate (net CAR > 0), clusters."""
    rows = []
    for h in horizons:
        x = df[f"car_{h}"] - cost
        m = x.notna()
        mu, t, G = clustered_t(x[m], df.loc[m, cluster_col])
        rows.append({"h": h, "n": int(m.sum()), "mean": mu, "median": float(x[m].median()) if m.any() else np.nan,
                     "t_cluster": t, "hit": float((x[m] > 0).mean()) if m.any() else np.nan, "clusters": G})
    return pd.DataFrame(rows).set_index("h")


def per_year(df: pd.DataFrame, h: int = 60, cost: float = ROUND_TRIP_COST) -> pd.DataFrame:
    """Events per entry year and mean net CAR_h per year."""
    y = pd.to_datetime(df["entry"]).dt.year
    x = df[f"car_{h}"] - cost
    return pd.DataFrame({"events": y.value_counts().sort_index(),
                         f"n_car{h}": x.notna().groupby(y).sum(), f"mean_car{h}": x.groupby(y).mean()})


# ===================================================================== size benchmark
def size_benchmark(rank: float | None, large: int = 500, mid: int = 1500) -> str:
    """Size-matched ETF by dollar-volume rank: ≤ 500 SPY, 501–1500 IJH, else (or unranked) IWM."""
    if rank is None or not np.isfinite(rank):
        return "IWM"
    return "SPY" if rank <= large else "IJH" if rank <= mid else "IWM"


def rank_at(ranks: pd.DataFrame, instrument: str, entry: pd.Timestamp) -> float:
    """Rank at the last month-end strictly before ``entry`` (NaN if unknown)."""
    prior = ranks.index[ranks.index < pd.Timestamp(entry)]
    if not len(prior) or instrument not in ranks.columns:
        return float("nan")
    return float(ranks.at[prior[-1], instrument])


def month_end_dv_ranks(dollar_volume_median: pd.DataFrame) -> pd.DataFrame:
    """Rank (1 = largest) of each row's trailing median dollar volume."""
    return dollar_volume_median.rank(axis=1, ascending=False, method="first")


# ===================================================================== veto
def veto_windows(flags: pd.DataFrame, sessions: pd.DatetimeIndex, days: int = 60) -> pd.DataFrame:
    """[known, until] per flag: known = first close after acceptance; until = known + ``days`` calendar
    days, or ``fields['expiry'] + 30d`` for lockups (whose accepted_ts is the window start)."""
    known = known_sessions(flags["accepted_ts"], sessions)
    until = known + pd.Timedelta(days=days)
    if "fields" in flags:
        lock = flags["event_type"].eq("lockup_expiry")
        until[lock] = [pd.Timestamp(f["expiry"]) + pd.Timedelta(days=30) for f in flags.loc[lock, "fields"]]
    return pd.DataFrame({"instrument": flags["instrument"].to_numpy(), "known": known.to_numpy(),
                         "until": until.to_numpy(), "event_type": flags["event_type"].to_numpy()})


def veto_mask(universe: pd.DataFrame, windows: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Copy of ``universe`` with False on [known, until] for each window's instrument. Returns (mask, cells)."""
    m = universe.copy()
    idx = m.index
    cells = 0
    for w in windows.itertuples(index=False):
        if w.instrument not in m.columns or pd.isna(w.known):
            continue
        sl = (idx >= w.known) & (idx <= w.until)
        cells += int(m.loc[sl, w.instrument].sum())
        m.loc[sl, w.instrument] = False
    return m, cells
