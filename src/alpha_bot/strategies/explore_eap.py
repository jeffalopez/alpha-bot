"""EAP-1 (exploration): earnings-announcement premium on PREDICTED 8-K Item 2.02 dates (DEV only).

Pre-registered in `research/prereg/explore_eap_8k.md`; runner `scripts/explore_eap_8k.py`.

* `predict_sessions`: P = the first NYSE session ≥ d0_prev + 364 calendar days for each realized announcement
  session d0_prev (52 weeks, same weekday). Only last year's date is used: no current-quarter information.
* `EapWindow`: on decision rows from session P − pre − 1 through P + post (NYSE rule calendar, so a window
  that starts inside the data is known even if P lies past the data end), hold every name that was in the
  universe at the entry decision row and has a close on the row; weight 1 / max(n, min_names) each, the rest
  in `fill` (SPY). The engine fills row t at the open of t + 1.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.signal import SignalStrategy, register_signal

LAG_DAYS = 364


def rule_sessions(start: str = "2014-12-01", end: str = "2024-01-31") -> pd.DatetimeIndex:
    """NYSE sessions by rule (weekdays minus `events.nyse_holidays`), independent of any price data."""
    from alpha_bot.data.events import nyse_holidays  # lazy: keep the strategy import light

    s, e = pd.Timestamp(start), pd.Timestamp(end)
    days = pd.bdate_range(s, e)
    return days[~days.isin(nyse_holidays(s.year, e.year))]


def predict_sessions(d0_prev: pd.Series, sessions: pd.DatetimeIndex, lag_days: int = LAG_DAYS) -> pd.Series:
    """Predicted next-year announcement session per realized session (NaT past the calendar)."""
    target = pd.to_datetime(d0_prev) + pd.Timedelta(days=lag_days)
    pos = sessions.searchsorted(target.to_numpy(), side="left")
    return pd.Series([sessions[p] if p < len(sessions) else pd.NaT for p in pos], index=d0_prev.index)


def window_rows(pred: pd.DataFrame, sessions: pd.DatetimeIndex, pre: int, post: int) -> pd.DataFrame:
    """pred (instrument, P) + entry (decision session P − pre − 1) and last (P + post) on `sessions`."""
    p = sessions.get_indexer(pd.DatetimeIndex(pd.to_datetime(pred["P"])))
    ok = (p >= pre + 1) & (p + post < len(sessions)) & (p >= 0)
    out = pred.loc[ok].copy()
    pp = p[ok]
    out["entry"] = sessions[pp - pre - 1]
    out["last"] = sessions[pp + post]
    return out


@register_signal
class EapWindow(SignalStrategy):
    """Equal weight over names inside their predicted announcement window (floor `min_names`), rest in `fill`."""
    name = "eap_8k_window"
    rebalance = "daily"
    default_params = {"pre": 10, "post": 1, "min_names": 30, "fill": "SPY"}

    def holdings(self, data: Panels, fundamentals: Any) -> pd.DataFrame:
        if not isinstance(fundamentals, dict) or "pred" not in fundamentals:
            raise KeyError(f"{self.name}: fundamentals needs 'pred' (instrument, P)")
        p = self.params
        sess = fundamentals.get("sessions")
        sess = rule_sessions() if sess is None else pd.DatetimeIndex(sess)
        win = window_rows(fundamentals["pred"], sess, int(p["pre"]), int(p["post"]))
        idx, cols = data.index, list(data.symbols)
        cpos = {c: i for i, c in enumerate(cols)}
        uni = (data.universe.reindex(index=idx, columns=cols).fillna(False).to_numpy(bool)
               if data.universe is not None else np.ones((len(idx), len(cols)), bool))
        m = np.zeros((len(idx), len(cols)), dtype=bool)
        a = idx.searchsorted(pd.DatetimeIndex(win["entry"]).to_numpy(), side="left")
        b = idx.searchsorted(pd.DatetimeIndex(win["last"]).to_numpy(), side="right")
        ent_ok = idx.isin(pd.DatetimeIndex(win["entry"]))
        for inst, i0, i1 in zip(win["instrument"], a, b, strict=True):
            k = cpos.get(inst)
            if k is None or i0 >= len(idx) or not ent_ok[i0] or not uni[i0, k]:
                continue
            m[i0:i1, k] = True
        has = data.close.reindex(index=idx, columns=cols).notna().to_numpy()
        m &= has
        if p["fill"] in cpos:
            m[:, cpos[p["fill"]]] = False
        return pd.DataFrame(m, index=idx, columns=cols)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        h = self.holdings(data, fundamentals)
        n = h.sum(axis=1).astype(float)
        each = 1.0 / np.maximum(n, float(self.params["min_names"]))
        w = h.astype(float).mul(each, axis=0)
        fill = self.params["fill"]
        if fill not in w.columns:
            raise KeyError(f"{self.name}: fill symbol {fill!r} not in the panel")
        w[fill] = 1.0 - w.drop(columns=[fill]).sum(axis=1)
        return w
