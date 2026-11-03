"""FR-X4 (exploration): geographic lead-lag (Parsons, Sabbatucci & Titman, RFS 2020).

Pre-registered in `research/prereg/explore_geo_leadlag.md`; HQ data from `data/geo.py`.

- `month_end_returns()`: past-month return at each month-end decision (adjusted close at d over the
  close at the previous month-end session).
- `geo_peer_signal()`: for each focal stock, the equal-weight past-month return of the *firms* in the
  peer pool headquartered in the same CBSA with a **different 2-digit SIC** (≥ `min_peers` of them,
  else NaN). Instruments of one CIK chain (share classes) are one firm; the focal firm itself has
  its own SIC-2, so it is never its own peer.
- `quantile_buffer()`: enter the top `entry` fraction of the signal, keep a held name while it's in
  the top `exit` fraction (and still has a signal); NaN = exit.
- `GeoLeadLag` (`geo_leadlag`): equal-weight the buffered holdings at month-ends (10% cap), hold to the
  next decision. `EqualWeightUniverse` (`ew_universe_v2`): the comparator, every month-end member
  equal-weighted.

Inputs come through `fundamentals = {"hq": data.geo hq table, "cik_map": {instrument: [cik, ...]}}`.
The HQ/SIC of each date uses only 10-Ks available (acceptance + 1 day) by that date, so the signal
at decision d uses prices ≤ d, membership decided at d, and filings known at d.

Decision dates come from `data.meta["calendar"]` when present (as the strategy library), so the
look-ahead check's truncation doesn't create a fake month-end.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.data import geo
from alpha_bot.strategies.library import equal_weights, hold_between, month_end_decisions
from alpha_bot.strategies.signal import SignalStrategy, register_signal


def month_end_returns(close: pd.DataFrame, decisions: pd.DatetimeIndex) -> pd.DataFrame:
    """Decisions × symbols: close(d) / close(previous decision) − 1 (NaN if either close is missing)."""
    px = close.reindex(pd.DatetimeIndex(decisions))
    return px / px.shift(1) - 1


def firm_ids(cik_map: dict[str, list[int]], symbols: list[str]) -> pd.Series:
    """Instrument → firm id (the chain's latest CIK); NaN for instruments without a chain."""
    return pd.Series({s: float(cik_map[s][-1]) if cik_map.get(s) else np.nan for s in symbols}, dtype=float)


def geo_peer_signal(ret: pd.DataFrame, cbsa: pd.DataFrame, sic2: pd.DataFrame, pool: pd.DataFrame,
                    focal: pd.DataFrame, firm: pd.Series, min_peers: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(signal, n_peers), both decisions × symbols.

    Row d: peer pool = instruments with `pool` True, a return, a CBSA, a SIC-2 and a firm id; a firm's
    return = mean over its pool instruments. For a focal instrument (`focal` True, with CBSA c and
    SIC-2 s): peers = pool firms with CBSA c and SIC-2 ≠ s. Signal = mean peer-firm return if
    #peers ≥ `min_peers`, else NaN. `n_peers` is reported wherever a focal name has a CBSA and SIC-2.
    """
    cols = ret.columns
    firm = firm.reindex(cols)
    sig = np.full(ret.shape, np.nan)
    npeers = np.full(ret.shape, np.nan)
    for k, d in enumerate(ret.index):
        r, c, s = ret.loc[d], cbsa.loc[d], sic2.loc[d]
        has = c.notna() & s.notna()
        ok = pool.loc[d].fillna(False).astype(bool) & r.notna() & has & firm.notna()
        foc = focal.loc[d].fillna(False).astype(bool) & has
        if not ok.any() or not foc.any():
            continue
        f = pd.DataFrame({"firm": firm[ok], "ret": r[ok].astype(float), "cbsa": c[ok], "sic2": s[ok]})
        fr = f.groupby("firm").agg(ret=("ret", "mean"), cbsa=("cbsa", "first"), sic2=("sic2", "first"))
        by_c = fr.groupby("cbsa")["ret"].agg(["sum", "count"])
        by_cs = fr.groupby(["cbsa", "sic2"])["ret"].agg(["sum", "count"])
        fc, fs = c[foc].to_numpy(), s[foc].to_numpy()
        tot = by_c.reindex(fc)
        same = by_cs.reindex(pd.MultiIndex.from_arrays([fc, fs])).fillna(0.0)
        n = tot["count"].fillna(0.0).to_numpy() - same["count"].to_numpy()
        ssum = tot["sum"].fillna(0.0).to_numpy() - same["sum"].to_numpy()
        pos = cols.get_indexer(c[foc].index)
        npeers[k, pos] = n
        sig[k, pos] = np.where(n >= min_peers, ssum / np.where(n > 0, n, 1.0), np.nan)
    return (pd.DataFrame(sig, index=ret.index, columns=cols), pd.DataFrame(npeers, index=ret.index, columns=cols))


def quantile_buffer(scores: pd.DataFrame, entry: float = 0.20, exit: float = 0.40) -> pd.DataFrame:
    """Holdings (bool, rows of `scores` × symbols). Row k: names with a score are pct-ranked (average
    ties); a held name stays if its pct rank > 1 − `exit`; any name with pct rank > 1 − `entry` enters.
    No score = exit. Only past rows feed the state, so it is point-in-time."""
    pct = scores.rank(axis=1, pct=True).to_numpy(dtype=float)
    out = np.zeros(pct.shape, dtype=bool)
    held = np.zeros(pct.shape[1], dtype=bool)
    for k in range(len(pct)):
        p = pct[k]
        ok = ~np.isnan(p)
        held = (held & ok & (p > 1 - exit)) | (ok & (p > 1 - entry))
        out[k] = held
    return pd.DataFrame(out, index=scores.index, columns=scores.columns)


def _eligible(data: Panels) -> pd.DataFrame:
    e = data.universe if data.universe is not None else data.close.notna()
    return e.reindex_like(data.close).fillna(False).astype(bool) & data.close.notna()


@register_signal
class GeoLeadLag(SignalStrategy):
    """FR-X4: top quintile (buffered to the top 40%) of same-metro, other-industry peers' past-month return."""
    name = "geo_leadlag"
    rebalance = "monthly"
    default_params = {"min_peers": 5, "entry": 0.20, "exit": 0.40, "max_weight": 0.10, "lag_days": 1,
                      "max_stale_days": geo.MAX_STALE_DAYS}

    def components(self, data: Panels, fundamentals: Any) -> dict[str, pd.DataFrame]:
        """Signal and its inputs on the month-end decisions: signal, n_peers, ret, cbsa, sic2, member."""
        if not isinstance(fundamentals, dict) or "hq" not in fundamentals or "cik_map" not in fundamentals:
            raise KeyError(f"{self.name}: fundamentals needs 'hq' and 'cik_map'")
        p = self.params
        dec = month_end_decisions(data)
        syms = data.symbols
        panel = geo.hq_panel(dec, syms, fundamentals["hq"], fundamentals["cik_map"], lag_days=p["lag_days"],
                             max_stale_days=p["max_stale_days"])
        if panel.empty:
            cbsa = sic2 = pd.DataFrame(np.nan, index=dec, columns=syms, dtype=object)
        else:
            cbsa = panel["cbsa"].unstack("ticker").reindex(index=dec, columns=syms)
            sic2 = panel["sic2"].unstack("ticker").reindex(index=dec, columns=syms)
        member = _eligible(data).reindex(dec).fillna(False).astype(bool)
        ret = month_end_returns(data.close, dec)
        sig, npeers = geo_peer_signal(ret, cbsa, sic2, member, member, firm_ids(fundamentals["cik_map"], syms),
                                      p["min_peers"])
        return {"signal": sig, "n_peers": npeers, "ret": ret, "cbsa": cbsa, "sic2": sic2, "member": member}

    def scores(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        """Signal on month-end decision rows (NaN on other days and for non-members)."""
        sig = self.components(data, fundamentals)["signal"]
        return sig.reindex(data.index)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        p = self.params
        sig = self.components(data, fundamentals)["signal"]
        hold = quantile_buffer(sig, p["entry"], p["exit"])
        return hold_between(equal_weights(hold, p["max_weight"]), data.index)


@register_signal
class EqualWeightUniverse(SignalStrategy):
    """Comparator: every universe member at each month-end, equal weight, held to the next month-end."""
    name = "ew_universe_v2"
    rebalance = "monthly"
    band_scales_with_weight = True   # 1/N ≈ the default 0.002 band on the top 500 (ISSUES 2026-11-02, fixed)
    default_params = {"max_weight": 0.10}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        dec = month_end_decisions(data)
        hold = _eligible(data).reindex(dec).fillna(False).astype(bool)
        return hold_between(equal_weights(hold, self.params["max_weight"]), data.index)
