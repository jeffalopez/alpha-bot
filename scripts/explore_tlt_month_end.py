"""Run the pre-registered LAB-TME trials (research/prereg/lab_tme_tlt_month_end.md), once.

Exploration track. TLT bought in the closing auction of T−k, sold in the closing auction of T (the month's
last session), every month; DEV 2016-01-04 → 2022-12-30 on Alpaca SIP daily bars, PRE_DEV on longhist
(TLT 2002-08 → 2015-12; VUSTX 1993-02 → 2002-07 with the accrued-income fix). 9 registry rows (§10), each
with its daily returns (and SPY's) saved. Nothing is written unless `--log` is passed: a second `--log`
run adds duplicate trials.

  PYTHONPATH=src python scripts/explore_tlt_month_end.py --log --out <summary.json>
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.intraday import AuctionPrices, run_auction
from alpha_bot.backtest.research import (
    _metrics_row,
    deflated_sharpe,
    log_trial,
    per_year_metrics,
    probabilistic_sharpe,
    return_moments,
    sharpe_per_period,
    trial_stats,
)
from alpha_bot.backtest.validation import newey_west_t, speed_limit_from_returns
from alpha_bot.data import longhist, riskfree
from alpha_bot.data.minute import load_daily_auction_bars
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.intraday import month_position, overnight_hold, tlt_month_end

PREREG = "research/prereg/lab_tme_tlt_month_end.md"
NAME = "tlt_month_end"
DEV_START, DEV_END = pd.Timestamp("2016-01-04"), pd.Timestamp("2022-12-30")
POST_PUB = pd.Timestamp("2019-01-01")
PRE_TLT = (pd.Timestamp("2002-08-01"), pd.Timestamp("2015-12-31"))
PRE_PROXY = (pd.Timestamp("1993-02-01"), pd.Timestamp("2002-07-29"))
LAB_FRACTION = 0.30          # slot7 sleeve fraction (config/paper_slots.yml)
NW_LAGS = 2


def trade_stats(res, sessions: pd.DatetimeIndex) -> dict:
    t = res.trades
    if t.empty:
        return {"n_trades": 0}
    net, gross = t["net_return"], t["gross_return"]
    yrs = net.groupby(pd.DatetimeIndex(t["exit_session"]).year).sum()
    post = net[pd.DatetimeIndex(t["exit_session"]) >= POST_PUB]
    return {"n_trades": int(len(t)), "mean_net_bps": float(net.mean() * 1e4),
            "mean_gross_bps": float(gross.mean() * 1e4),
            "median_net_bps": float(net.median() * 1e4), "sd_net_bps": float(net.std() * 1e4),
            "nw_t": newey_west_t(net, NW_LAGS), "share_pos": float((net > 0).mean()),
            "years_pos": int((yrs > 0).sum()), "n_years": int(len(yrs)), "per_year_trade_sum": yrs.round(5).to_dict(),
            "post_pub_n": int(len(post)), "post_pub_mean_net_bps": float(post.mean() * 1e4) if len(post) else None,
            "post_pub_nw_t": newey_west_t(post, NW_LAGS) if len(post) > 3 else None,
            "segments": sorted(set(t["segments"].astype(int))), "entry_at": sorted(set(t["entry_at"])),
            "exit_at": sorted(set(t["exit_at"]))}


def concentration(close: pd.Series, sessions: pd.DatetimeIndex, k: int) -> dict:
    """Mean close-to-close TLT return per session inside the k-session window vs all other sessions."""
    r = close.reindex(sessions).pct_change().iloc[1:]
    pos = month_position(sessions).reindex(r.index)
    inside = pos["from_end"] < k
    return {"in_window_bps_per_session": float(r[inside].mean() * 1e4),
            "out_window_bps_per_session": float(r[~inside].mean() * 1e4),
            "diff_bps": float((r[inside].mean() - r[~inside].mean()) * 1e4),
            "diff_t": float((r[inside].mean() - r[~inside].mean())
                            / math.sqrt(r[inside].var() / inside.sum() + r[~inside].var() / (~inside).sum())),
            "n_in": int(inside.sum()), "n_out": int((~inside).sum())}


def evaluate(tid: str, kind: str, params: dict, eq: pd.Series, spy_close: pd.Series, rf: pd.Series, *,
             universe: str, pending: list, turnover: float, cost_bps: float, notes: str) -> dict:
    beq = 100_000.0 * spy_close.reindex(eq.index) / float(spy_close.reindex(eq.index).iloc[0])
    m = compute_metrics(eq, beq, rf=rf)
    bm = compute_metrics(beq, rf=rf)
    rets = eq.pct_change().dropna()
    sk, ku = return_moments(rets)
    sr = sharpe_per_period(rets)
    py = per_year_metrics(eq, beq)
    out = {"id": tid, "kind": kind, "params": params, "start": str(eq.index[0].date()),
           "end": str(eq.index[-1].date()), "n_obs": len(rets), "cagr": m.cagr, "vol": m.volatility,
           "sharpe_rf0": m.sharpe, "sharpe_xtbill": m.sharpe_excess,
           "max_dd": m.max_drawdown, "beta_spy": m.beta, "psr0": probabilistic_sharpe(sr, len(rets), sk, ku),
           "spy_cagr": bm.cagr, "spy_sharpe_xtbill": bm.sharpe_excess, "spy_max_dd": bm.max_drawdown,
           "corr_spy": float(rets.corr(beq.pct_change().dropna())),
           "per_year": py["return"].round(4).to_dict(), "spy_per_year": py["bench_return"].round(4).to_dict()}
    sl = speed_limit_from_returns(rets, turnover, cost_bps=10.0, slippage_bps_in_returns=cost_bps, basis="absolute")
    out["speed_limit"] = {k: (float(v) if isinstance(v, (int, float, np.floating)) else v) for k, v in vars(sl).items()}
    row = _metrics_row(NAME, {**params, "prereg": PREREG, "trial_id": tid}, kind, eq, beq, m, bm, None,
                       cost_bps, universe, notes)
    row["annual_turnover"] = round(turnover, 2)
    pending.append((row, pd.DataFrame({"ret": rets, "bench": beq.pct_change().reindex(rets.index)})))
    return out


def annual_turnover(res) -> float:
    t = res.trades
    return float(2 * t["weight"].abs().sum() / (len(res.returns) / 252)) if len(t) else 0.0


def tbill_when_flat(res, exposure: pd.DataFrame, rf: pd.Series) -> pd.Series:
    """Equity with DTB3 accrual on every session not held across close(s−1) → close(s)."""
    night_prev = exposure["night"].shift(1).reindex(res.returns.index).fillna(0.0)
    flat = night_prev <= 0
    r = res.returns + rf.reindex(res.returns.index).fillna(0.0) * flat.astype(float)
    eq0 = float(res.equity.iloc[0])
    return pd.concat([pd.Series([eq0], index=res.equity.index[:1]), eq0 * (1 + r).cumprod()])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out: dict = {"registry_before": trial_stats()}
    pending: list = []       # rows are logged only after every run succeeded (no partial registry writes)

    # ---------------- DEV (SIP daily bars; official closing-auction prints)
    tlt_b, spy_b = load_daily_auction_bars("TLT"), load_daily_auction_bars("SPY")
    tlt, spy = AuctionPrices.from_daily(tlt_b, "TLT"), AuctionPrices.from_daily(spy_b, "SPY")
    sess = spy.sessions[(spy.sessions >= DEV_START) & (spy.sessions <= DEV_END)]
    if not tlt.sessions[(tlt.sessions >= DEV_START) & (tlt.sessions <= DEV_END)].equals(sess):
        raise RuntimeError("TLT and SPY DEV sessions differ")
    rf = riskfree.tbill_returns(sess, download=False)
    if rf is None:
        raise RuntimeError("DTB3 cache missing")
    dev: list[dict] = []
    runs = [("TME-k3", 3, 2.5, "exploration"), ("TME-k2", 2, 2.5, "exploration"), ("TME-k4", 4, 2.5, "exploration"),
            ("TME-k3-c5", 3, 5.0, "stress"), ("TME-k3-c10", 3, 10.0, "stress")]
    base = None
    for tid, k, c, kind in runs:
        x = tlt_month_end(sess, hold_sessions=k)
        res = run_auction(tlt, x, start=sess[0], end=sess[-1], cost_bps=c)
        params = {"symbol": "TLT", "hold_sessions": k, "cost_bps": c, "cash": "zero (lab)", "fills": "CLS→CLS"}
        ev = evaluate(tid, kind, params, res.equity, spy.close, rf, universe="TLT_auction_sip", pending=pending,
                      turnover=annual_turnover(res), cost_bps=c, notes=f"{tid} LAB-TME exploration DEV")
        ev.update(trade_stats(res, sess), time_in_market=res.time_in_market,
                  concentration=concentration(tlt.close, sess, k))
        dev.append(ev)
        if tid == "TME-k3":
            base = (res, x)
    res, x = base
    eq_tb = tbill_when_flat(res, x, rf)
    ev = evaluate("TME-k3-tbill", "exploration", {"symbol": "TLT", "hold_sessions": 3, "cost_bps": 2.5,
                                                   "cash": "DTB3 when flat", "fills": "CLS→CLS"},
                  eq_tb, spy.close, rf, universe="TLT_auction_sip+DTB3", pending=pending, turnover=annual_turnover(res),
                  cost_bps=2.5, notes="TME-k3-tbill LAB-TME exploration DEV (T-bill when flat)")
    dev.append(ev)
    xo = overnight_hold(sess)
    ro = run_auction(tlt, xo, start=sess[0], end=sess[-1], cost_bps=2.5)
    ev = evaluate("TME-ref-o_tlt", "exploration", {"symbol": "TLT", "rule": "overnight_hold (slot7 o_tlt)",
                                                    "cost_bps": 2.5, "cash": "zero (lab)", "fills": "CLS→OPG"},
                  ro.equity, spy.close, rf, universe="TLT_auction_sip", pending=pending, turnover=annual_turnover(ro),
                  cost_bps=2.5, notes="LAB-TME reference row: slot7 o_tlt every-night TLT, DEV")
    ev.update(n_trades=len(ro.trades), mean_net_bps=float(ro.trades["net_return"].mean() * 1e4),
              nw_t=newey_west_t(ro.trades["net_return"], NW_LAGS), time_in_market=ro.time_in_market)
    dev.append(ev)
    out["dev"] = dev

    # Lab sleeve view: 0.30 of slot7 equity in the k=3 sleeve, idle cash 0% (rescale of TME-k3, not logged)
    lab_r = LAB_FRACTION * res.returns
    lab_eq = pd.concat([res.equity.iloc[:1], float(res.equity.iloc[0]) * (1 + lab_r).cumprod()])
    lm = compute_metrics(lab_eq, rf=rf)
    lab_o = LAB_FRACTION * ro.returns
    out["lab_sleeve"] = {
        "fraction": LAB_FRACTION, "cagr_contribution": lm.cagr, "vol": lm.volatility, "max_dd": lm.max_drawdown,
        "sharpe_xtbill": lm.sharpe_excess, "mean_annual_bps_of_slot": float(lab_r.mean() * 252 * 1e4),
        "o_tlt_mean_annual_bps_of_slot": float(lab_o.mean() * 252 * 1e4),
        "o_tlt_vol": float(lab_o.std() * math.sqrt(252)),
        "nights_blocking_other_sleeves_per_year": 3 * 12,
        "share_of_nights_blocked": 36 / 252,
        "dollars_per_trade_at_100k_mean": float(LAB_FRACTION * 100_000 * res.trades["net_return"].mean()),
    }

    # ---------------- PRE_DEV (longhist): TLT 2002-08 → 2015-12, VUSTX proxy 1993-02 → 2002-07
    lh = longhist.load_long_history(["TLT", "SPY"], end="2015-12-31")
    spy_l = lh["SPY"]["close"]
    pre: list[dict] = []
    s_t = spy_l.index[(spy_l.index >= PRE_TLT[0]) & (spy_l.index <= PRE_TLT[1])]
    tb = lh["TLT"].reindex(s_t)
    missing = int(tb["close"].isna().sum())
    tb = tb.ffill()
    p_t = AuctionPrices.from_daily(tb, "TLT")
    rf_t = riskfree.tbill_returns(s_t, download=False)
    xt = tlt_month_end(s_t, hold_sessions=3)
    rt = run_auction(p_t, xt, start=s_t[0], end=s_t[-1], cost_bps=2.5)
    ev = evaluate("TME-k3-predev-TLT", "robustness_predev", {"symbol": "TLT", "hold_sessions": 3, "cost_bps": 2.5,
                                                              "cash": "zero (lab)", "source": "longhist yahoo TR"},
                  rt.equity, spy_l, rf_t, universe="TLT_longhist", pending=pending, turnover=annual_turnover(rt),
                  cost_bps=2.5, notes="LAB-TME PRE_DEV TLT 2002-08..2015-12 (inside paper sample)")
    ev.update(trade_stats(rt, s_t), concentration=concentration(p_t.close, s_t, 3), filled_missing_closes=missing)
    pre.append(ev)

    cache = longhist._Cache(None, None, False, None)
    vb, vd = cache.yahoo("VUSTX")
    vclose = longhist.accrued_income_close(vb, vd, pd.Timestamp("2015-12-31"))
    s_p = spy_l.index[(spy_l.index >= PRE_PROXY[0]) & (spy_l.index <= PRE_PROXY[1])]
    vc = vclose.reindex(s_p)
    missing_v = int(vc.isna().sum())
    vc = vc.ffill()
    p_v = AuctionPrices.from_daily(pd.DataFrame({"open": vc, "close": vc}), "VUSTX")
    rf_p = riskfree.tbill_returns(s_p, download=False)
    xv = tlt_month_end(s_p, hold_sessions=3)
    rv = run_auction(p_v, xv, start=s_p[0], end=s_p[-1], cost_bps=2.5)
    ev = evaluate("TME-k3-predev-VUSTX", "robustness_predev", {"symbol": "VUSTX", "hold_sessions": 3, "cost_bps": 2.5,
                                                                "cash": "zero (lab)",
                                                                "source": "longhist yahoo, accrued income"},
                  rv.equity, spy_l, rf_p, universe="VUSTX_longhist_accrued", pending=pending,
                  turnover=annual_turnover(rv), cost_bps=2.5,
                  notes="LAB-TME PRE_DEV proxy VUSTX 1993-02..2002-07 (report only; not investable monthly)")
    ev.update(trade_stats(rv, s_p), concentration=concentration(p_v.close, s_p, 3), filled_missing_closes=missing_v)
    pre.append(ev)
    out["predev"] = pre

    if a.log:
        hashes = [log_trial(row, returns=frame).get("returns_hash") for row, frame in pending]
        out["returns_hashes"] = hashes
    out["rows"] = len(pending)
    n, var = trial_stats(variance_class="intraday")   # auction-fill strategy: DSR variance rule 2026-11-18
    b = dev[0]
    sr_pp = (b["sharpe_rf0"] or 0.0) / math.sqrt(252)
    out["registry_after"] = (n, var)
    out["dsr_k3"] = deflated_sharpe(sr_pp, b["n_obs"], max(n, 2), var) if var > 0 else None
    print(json.dumps(out, indent=1, default=str))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
