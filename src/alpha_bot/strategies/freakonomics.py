"""Freakonomics exploration round 1 (X1–X3). Pre-registered in `research/prereg/explore_freakonomics_r1.md`.

Exploration only: each spec is run once on DEV by `scripts/explore_freakonomics_r1.py`; nothing here
is deployable directly.

* **X1 `text_peer_leadlag`** (`TextPeerLeadLag`): hidden text-peer lead-lag. Peers come from
  `data/text_peers.py` (Item 1 TF-IDF, top 10, other SIC-2 only). At each month-end decision the
  signal is the similarity-weighted past-month peer return minus the firm's own past-month return
  (`peer_signal`). Portfolio: top quintile with a quintile buffer (enter > 0.80, stay > 0.60 pct
  rank), equal weight, 10% cap, monthly.
* **X2 `quality_core_hype_veto`** (`QualityCoreHypeVeto`): A1 `quality_core` with "talk without walk"
  names vetoed (`hype_flags`): top-decile year-over-year buzzword-density increase (`data/hype_text.py`)
  and below-median R&D + capex growth, both ranked among that date's universe members.
* **X3 `opp_insider_cluster`** (`OppInsiderCluster`): names with ≥ 2 distinct *opportunistic*
  (non-routine, Cohen-Malloy-Pomorski via `edgar.flag_routine`) open-market buyers filed in the
  trailing 30 days, held for 3 monthly decisions, equal weight with a 10% cap; the unallocated weight
  is held in SPY (a `SPY` column must be in the panels).

Every input is point-in-time: filings by acceptance (New York) + 1 day (`filing_text.lazy_prices_panel`),
Form 4s by filing date + 1 day (`stock_inputs.insider_panel`), prices ≤ the decision close.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.validation import month_end_dates
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import filing_text as ft
from alpha_bot.data.stock_inputs import insider_panel
from alpha_bot.strategies.library import (
    QualityCore,
    equal_weights,
    hold_between,
    month_end_decisions,
)
from alpha_bot.strategies.signal import SignalStrategy, register_signal


# ------------------------------------------------------------------ shared helpers
def eligible_mask(data: Panels) -> pd.DataFrame:
    e = data.universe if data.universe is not None else data.close.notna()
    return e.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()


def active_filing(dates: pd.DatetimeIndex, tickers: list[str], filings: pd.DataFrame,
                  cik_map: dict[str, list[int]], *, lag_days: int = 1,
                  max_stale_days: int = ft.MAX_STALE_DAYS, columns: tuple[str, ...] = ("accession",)
                  ) -> dict[str, pd.DataFrame]:
    """Dates × tickers frames of `columns` from each ticker's latest 10-K usable on that date
    (acceptance + `lag_days`, at most `max_stale_days` old; a newer 10-K always hides an older one)."""
    dates = pd.DatetimeIndex(dates)
    panel = ft.lazy_prices_panel(dates, tickers, scores=filings, cik_map=cik_map, lag_days=lag_days,
                                 max_stale_days=max_stale_days)
    out = {}
    for c in columns:
        if panel.empty or c not in panel:
            out[c] = pd.DataFrame(np.nan, index=dates, columns=list(tickers), dtype=object)
            continue
        out[c] = panel[c].unstack("ticker").reindex(index=dates, columns=list(tickers))
    return out


def chain_instruments(cik_map: dict[str, list[int]]) -> dict[int, list[str]]:
    """CIK → instruments whose CIK chain contains it (sorted)."""
    out: dict[int, set[str]] = {}
    for inst, chain in cik_map.items():
        for k in chain:
            out.setdefault(int(k), set()).add(inst)
    return {k: sorted(v) for k, v in out.items()}


# ------------------------------------------------------------------ X1
def past_month_returns(close: pd.DataFrame, decisions: pd.DatetimeIndex) -> pd.DataFrame:
    """close(d_k) / close(d_{k−1}) − 1 on decision rows (NaN for the first decision)."""
    c = close.reindex(decisions)
    return c / c.shift(1) - 1


def peer_signal(close: pd.DataFrame, decisions: pd.DatetimeIndex, active_acc: pd.DataFrame,
                peers: pd.DataFrame, cik_map: dict[str, list[int]], *, top_k: int = 10,
                min_peers: int = 3) -> dict[str, pd.DataFrame]:
    """Decision rows × tickers: `peer` = Σ w r_peer / Σ w, `own` = own past-month return, `signal` = peer − own.

    `active_acc`: the accession of each ticker's active 10-K on each decision date (`active_filing`);
    `peers`: `text_peers.compute_peers` output. A peer chain's return is that of the first (sorted)
    instrument mapped to it with a valid return. Needs ≥ `min_peers` peers with returns."""
    r = past_month_returns(close, decisions)
    tickers = list(close.columns)
    col = {t: j for j, t in enumerate(tickers)}
    R = r.to_numpy(dtype=float)
    insts = chain_instruments(cik_map)
    p = peers[peers["rank"] <= top_k]
    peer_of = {a: list(zip(g["peer_chain"].astype(int), g["weight"].astype(float), strict=True))
               for a, g in p.groupby("accession")}
    A = active_acc.reindex(index=decisions, columns=tickers).to_numpy(dtype=object)
    peer_ret = np.full(R.shape, np.nan)
    for k in range(len(decisions)):
        row = R[k]
        for j in range(len(tickers)):
            acc = A[k, j]
            if not isinstance(acc, str) or acc not in peer_of:
                continue
            num = den = 0.0
            n = 0
            for ch, w in peer_of[acc]:
                for inst in insts.get(ch, ()):
                    jj = col.get(inst)
                    if jj is not None and not np.isnan(row[jj]):
                        num += w * row[jj]
                        den += w
                        n += 1
                        break
            if n >= min_peers and den > 0:
                peer_ret[k, j] = num / den
    peer_df = pd.DataFrame(peer_ret, index=decisions, columns=tickers)
    return {"peer": peer_df, "own": r, "signal": peer_df - r}


def quintile_buffer(scores: pd.DataFrame, eligible: pd.DataFrame, enter_q: float = 0.20, exit_q: float = 0.40
                    ) -> pd.DataFrame:
    """Holdings (bool, decision rows): enter when pct rank > 1 − enter_q, stay while > 1 − exit_q.
    Ranks are among eligible names with a score; a name without one is sold."""
    v = scores.where(eligible.reindex_like(scores).fillna(False).astype(bool))
    pct = v.rank(axis=1, pct=True).to_numpy()
    held = np.zeros(scores.shape[1], dtype=bool)
    out = np.zeros(scores.shape, dtype=bool)
    for k in range(len(scores)):
        p = pct[k]
        ok = ~np.isnan(p)
        held = ok & ((held & (p > 1 - exit_q)) | (p > 1 - enter_q))
        out[k] = held
    return pd.DataFrame(out, index=scores.index, columns=scores.columns)


def _fund(fundamentals: Any, keys: tuple[str, ...], name: str) -> dict:
    if not isinstance(fundamentals, dict) or any(k not in fundamentals for k in keys):
        raise KeyError(f"{name}: fundamentals needs {list(keys)}")
    return fundamentals


@register_signal
class TextPeerLeadLag(SignalStrategy):
    """X1: top quintile of (text-peer past-month return − own past-month return), quintile buffer."""
    name = "text_peer_leadlag"
    rebalance = "monthly"
    default_params = {"top_k": 10, "min_peers": 3, "enter_q": 0.20, "exit_q": 0.40, "max_weight": 0.10,
                      "lag_days": 1, "max_stale_days": ft.MAX_STALE_DAYS}

    def components(self, data: Panels, fundamentals: Any) -> dict[str, pd.DataFrame]:
        f = _fund(fundamentals, ("peers", "filings", "cik_map"), self.name)
        p = self.params
        dec = month_end_decisions(data)
        act = active_filing(dec, data.symbols, f["filings"], f["cik_map"], lag_days=p["lag_days"],
                            max_stale_days=p["max_stale_days"])["accession"]
        return peer_signal(data.close, dec, act, f["peers"], f["cik_map"], top_k=p["top_k"],
                           min_peers=p["min_peers"])

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return self.components(data, fundamentals)["signal"]

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        sc = self.scores(data, fundamentals)
        hold = quintile_buffer(sc, eligible_mask(data).reindex(sc.index), p["enter_q"], p["exit_q"])
        return hold_between(equal_weights(hold, p["max_weight"]), data.index)


# ------------------------------------------------------------------ X2
def hype_flags(dates: pd.DatetimeIndex, tickers: list[str], hype: pd.DataFrame, cik_map: dict[str, list[int]],
               eligible: pd.DataFrame, *, top_q: float = 0.10, inv_q: float = 0.50, life_days: int = 365,
               lag_days: int = 1) -> pd.DataFrame:
    """Dates × tickers bool: Δ buzz density in the top `top_q` (and > 0) among eligible names with a Δ,
    and investment growth at or below the `inv_q` quantile among eligible names with a growth value."""
    a = active_filing(dates, tickers, hype, cik_map, lag_days=lag_days, max_stale_days=life_days,
                      columns=("buzz_delta", "inv_growth"))
    elig = eligible.reindex(index=dates, columns=tickers).fillna(False).astype(bool)
    d = a["buzz_delta"].astype(float).where(elig)
    g = a["inv_growth"].astype(float).where(elig)
    hot = (d.rank(axis=1, pct=True) > 1 - top_q) & (d > 0)
    lazy = g.rank(axis=1, pct=True) <= inv_q
    return (hot & lazy).fillna(False).astype(bool)


@register_signal
class QualityCoreHypeVeto(QualityCore):
    """X2: A1 `quality_core` with hype-without-investment names vetoed (composite → NaN)."""
    name = "quality_core_hype_veto"
    default_params = {**QualityCore.default_params, "top_q": 0.10, "inv_q": 0.50, "life_days": 365, "lag_days": 1}

    def flags(self, data: Panels, fundamentals: Any) -> pd.DataFrame:
        f = _fund(fundamentals, ("hype", "cik_map"), self.name)
        p = self.params
        dec = month_end_decisions(data)
        fl = hype_flags(dec, data.symbols, f["hype"], f["cik_map"], eligible_mask(data), top_q=p["top_q"],
                        inv_q=p["inv_q"], life_days=p["life_days"], lag_days=p["lag_days"])
        return fl.reindex(data.index).fillna(False).astype(bool)

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        return super().scores(data, fundamentals).mask(self.flags(data, fundamentals))


def group_spread(flags: pd.DataFrame, base: pd.DataFrame, opens: pd.DataFrame, min_flagged: int = 1
                 ) -> pd.DataFrame:
    """Monthly equal-weight next-month return (open after decision k → open after k+1) of flagged names
    minus the other `base` names, at each month-end of `opens.index`. Columns: flagged, other, spread,
    n_flagged, n_other."""
    opens = opens.sort_index()
    idx = opens.index
    dec = month_end_dates(idx)
    pos = idx.get_indexer(dec) + 1
    px = pd.DataFrame(np.nan, index=dec, columns=opens.columns)
    valid = pos < len(idx)
    px.loc[dec[valid]] = opens.iloc[pos[valid]].to_numpy()
    fwd = px.shift(-1) / px - 1
    b = base.reindex(index=dec, columns=opens.columns).fillna(False).astype(bool) & fwd.notna()
    fl = flags.reindex(index=dec, columns=opens.columns).fillna(False).astype(bool) & b
    ot = b & ~fl
    out = pd.DataFrame({"flagged": fwd.where(fl).mean(axis=1), "other": fwd.where(ot).mean(axis=1),
                        "n_flagged": fl.sum(axis=1), "n_other": ot.sum(axis=1)})
    out["spread"] = out["flagged"] - out["other"]
    return out[(out["n_flagged"] >= min_flagged) & out["spread"].notna()]


# ------------------------------------------------------------------ X3
def opportunistic_trades(trades: pd.DataFrame) -> pd.DataFrame:
    """Open-market purchases that are neither 10b5-1 plan trades nor routine (CMP 2012)."""
    t = trades[(trades["code"] == "P") & ~trades["plan_10b5_1"].astype(bool)]
    return t[~t["routine"].astype(bool)]


@register_signal
class OppInsiderCluster(SignalStrategy):
    """X3: hold names with an opportunistic insider cluster buy for 3 months; the rest in SPY."""
    name = "opp_insider_cluster"
    rebalance = "monthly"
    default_params = {"score_days": 90, "cluster_days": 30, "min_cluster": 2, "hold_months": 3, "max_weight": 0.10,
                      "cash_symbol": "SPY", "lag_days": 1}

    def _panel(self, data: Panels, fundamentals: Any, window: int) -> pd.DataFrame:
        f = _fund(fundamentals, ("opp_trades", "cik_hist"), self.name)
        dec = month_end_decisions(data)
        hist = {i: ks for i, ks in f["cik_hist"].items() if i in set(data.symbols)}
        out = insider_panel(f["opp_trades"], hist, dec, window_days=window, lag_days=self.params["lag_days"])
        return out.reindex(columns=data.symbols).fillna(0.0)

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Distinct opportunistic buyers filed in the trailing `score_days` (decision rows)."""
        return self._panel(data, fundamentals, self.params["score_days"])

    def holdings(self, data: Panels, fundamentals: Any) -> pd.DataFrame:
        p = self.params
        cl = self._panel(data, fundamentals, p["cluster_days"]) >= p["min_cluster"]
        recent = cl.astype(float).rolling(p["hold_months"], min_periods=1).max().astype(bool)
        elig = eligible_mask(data).reindex(cl.index)
        if p["cash_symbol"] in elig.columns:
            elig[p["cash_symbol"]] = False
        return recent & elig

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        cash = p["cash_symbol"]
        if cash not in data.symbols:
            raise KeyError(f"{self.name}: panels need a {cash!r} column for the unallocated weight")
        hold = self.holdings(data, fundamentals)
        n = hold.sum(axis=1)
        w = hold.astype(float).mul(np.minimum(1.0 / n.where(n > 0), p["max_weight"]), axis=0).fillna(0.0)
        w[cash] = 1.0 - w.drop(columns=[cash]).sum(axis=1)
        return hold_between(w, data.index)
