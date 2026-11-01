"""SM-1 small/mid-cap composite exploration (pre-registration: research/prereg/explore_smallmid.md).

  PYTHONPATH=src .venv/bin/python scripts/explore_smallmid.py universe   # top-2000 v2 build (long, cached)
  PYTHONPATH=src .venv/bin/python scripts/explore_smallmid.py inputs     # signal inputs, no returns
  PYTHONPATH=src .venv/bin/python scripts/explore_smallmid.py run [--dry]

`run` is executed ONCE (it logs two registry rows). `--dry` checks the wiring on 2016 only, prints no
statistics and logs nothing. DEV only: panels are clipped to 2022-12-31, filings / Form 4s / 13Ds ≤ 2022.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import dotenv
import numpy as np
import pandas as pd

END = date(2026, 10, 30)          # same bar snapshot as the v2 top-500 build
TAG = "v2_2000"
CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT = CACHE / "explore" / "smallmid"
INPUTS = OUT / "inputs.pkl"
FUND_SEED = CACHE / "fundamentals_panel_dev.pkl"        # top-500 build's panel (same dates, same rule)
FUND_OUT = OUT / "fundamentals_panel_dev_v2_2000.pkl"
EVENTS = CACHE / "edgar" / "events" / "events_dev.pkl"
OPP_TRADES = CACHE / "explore" / "freak_r1" / "insider_p_2012_2022.pkl"
DEV_END = pd.Timestamp("2022-12-31")
RANK_LO, RANK_HI = 501, 2000
NW_LAGS = 3
COST_K, COST_FLOOR, COST_WINDOW = 0.10, 15.0, 21


def load_ud():
    from alpha_bot.data.universe import load_universe
    return load_universe(2000, tag=TAG)


def month_end_input_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Same as scripts/build_stock_inputs.py: month-ends from 2015-01 (12-month lags exist at the
    first universe date), then the calendar's month-end sessions."""
    from alpha_bot.data.universe import month_end_sessions
    me = month_end_sessions(index)
    return pd.DatetimeIndex(list(pd.date_range("2015-01-31", me[0] - pd.Timedelta(days=1), freq="BME")) + list(me))


def _fund_chunk(args) -> pd.DataFrame:
    """Worker: fundamentals panel for a chunk of CIKs (facts filed ≤ DEV end only)."""
    ciks, dates = args
    from alpha_bot.data import edgar
    from alpha_bot.data import stock_inputs as si
    client = si.shared_client()
    facts = {}
    for k in ciks:
        f = si.load_cik_facts(k, client)
        facts[k] = f[f["filed"] <= DEV_END]
    want = [k for k in ciks if len(facts[k])]
    return edgar.fundamentals_panel(want, dates, facts=facts) if want else pd.DataFrame()


def phase_inputs() -> None:
    """Signal inputs for every instrument of the top-2000 build (no returns are computed)."""
    from alpha_bot.backtest.research import clip_to_dev
    from alpha_bot.data import edgar
    from alpha_bot.data import stock_inputs as si
    from alpha_bot.strategies.freakonomics import opportunistic_trades
    from alpha_bot.strategies.smallmid import activist_flag_panel

    t0 = time.monotonic()
    OUT.mkdir(parents=True, exist_ok=True)
    ud = load_ud()
    panels, _ = clip_to_dev(ud.panels)
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    client = si.shared_client()
    trades = edgar.load_insider_trades(start_year=2015, end_year=2022, client=client)
    trades = trades[trades["filing_date"] <= DEV_END]
    spans = si.instrument_spans(panels.close)
    cmap = si.resolve_ciks(spans, edgar.ticker_map(client), trades)
    print(f"[inputs] {len(cmap)} instruments; CIK sources {cmap['source'].value_counts().to_dict()}")
    ciks = sorted({int(k) for k in cmap["cik"].dropna()})
    hist = sorted({x for k in ciks for x in edgar.cik_history(k)})
    missing = si.download_facts(hist, client, log=lambda m: None)
    print(f"[inputs] companyfacts ready ({len(missing)} CIKs without facts) {time.monotonic() - t0:.0f}s")

    dates = month_end_input_dates(panels.index)
    fund = pd.read_pickle(FUND_OUT) if FUND_OUT.exists() else pd.read_pickle(FUND_SEED)
    have = set(fund.index.get_level_values("ticker")) if len(fund) else set()
    todo = [k for k in ciks if k not in have and k not in set(missing)]
    print(f"[inputs] fundamentals: {len(have)} CIKs cached, {len(todo)} to compute")
    chunks = [todo[i:i + 50] for i in range(0, len(todo), 50)]
    with ProcessPoolExecutor(max_workers=6) as ex:
        for i, part in enumerate(ex.map(_fund_chunk, [(c, dates) for c in chunks])):
            if len(part):
                fund = pd.concat([fund, part])
            if (i + 1) % 10 == 0 or i + 1 == len(chunks):
                fund = fund.sort_index()
                fund.to_pickle(FUND_OUT)
                print(f"[inputs] fundamentals chunk {i + 1}/{len(chunks)} {time.monotonic() - t0:.0f}s")
    fund = fund.sort_index()
    fund.to_pickle(FUND_OUT)

    sic = si.fetch_sic(ciks, client, log=lambda m: None)
    resolved = cmap.dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in resolved["cik"].items()}
    financial = {i for i, k in cik_of.items()
                 if sic.get(k) is not None and si.FINANCIAL_SIC[0] <= sic[k] <= si.FINANCIAL_SIC[1]}
    print(f"[inputs] SIC done, {len(financial)} financial instruments {time.monotonic() - t0:.0f}s")
    sig = si.fundamental_signal_panels(fund, dates, cik_of, raw_close, panels.close, financial)
    print(f"[inputs] GP / accruals / issuance {time.monotonic() - t0:.0f}s")
    cik_hist = {i: edgar.cik_history(k) for i, k in cik_of.items()}
    opp = pd.read_pickle(OPP_TRADES)
    if (opp["filing_date"] > DEV_END).any():
        raise RuntimeError("insider trades contain 2023+ filings")
    sig["insider_opp"] = si.insider_panel(opportunistic_trades(opp), cik_hist, dates, window_days=90, lag_days=1)
    print(f"[inputs] insider {time.monotonic() - t0:.0f}s")
    ev = pd.read_pickle(EVENTS)["events"]
    if (ev["accepted_ts"] > DEV_END + pd.Timedelta(days=1)).any():
        raise RuntimeError("events contain 2023+ filings")
    sig["activist_13d"] = activist_flag_panel(ev, cik_hist, dates)
    print(f"[inputs] 13D flags {time.monotonic() - t0:.0f}s")
    me = dates[dates >= panels.index[0]]
    sig = {k: v.loc[v.index >= me[0]].reindex(columns=list(panels.symbols)) for k, v in sig.items()}
    meta = {"cik_map": cmap, "sic": sic, "financial": sorted(financial), "missing_facts": missing,
            "built": pd.Timestamp.now().isoformat()}
    pd.to_pickle({"signals": sig, "meta": meta}, INPUTS)
    band = rank_band(ud, panels.index)
    for k, v in sig.items():
        m = band.reindex(v.index).fillna(False).astype(bool)
        cov = v.where(m).notna().sum(axis=1) / m.sum(axis=1).where(m.sum(axis=1) > 0)
        nz = (v.where(m) > 0).sum(axis=1) if k in ("insider_opp", "activist_13d") else None
        extra = f", names > 0 per month: mean {nz.mean():.1f}" if nz is not None else ""
        print(f"[inputs] {k:20s} coverage of ranks {RANK_LO}-{RANK_HI}: mean {cov.mean():.2f}, "
              f"min {cov.min():.2f}{extra}")
    print(f"[inputs] saved {INPUTS} in {time.monotonic() - t0:.0f}s")


# ====================================================================== run (ONCE)
def excess_sharpe(r: pd.Series, rc: pd.Series) -> float:
    x = (r - rc.reindex(r.index)).dropna()
    return float(x.mean() / x.std() * math.sqrt(252)) if x.std() > 0 else float("nan")


def buy_hold_equity(o: pd.Series, c: pd.Series, start: pd.Timestamp, bps: float = 5.0) -> pd.Series:
    from alpha_bot.backtest.vector import run_vector_backtest
    w = pd.DataFrame({"X": 1.0}, index=c.index)
    return run_vector_backtest(w, o.to_frame("X"), c.to_frame("X"), slippage_bps=bps, start=start,
                               rebalance="daily", band=0.01).equity


def ic_stats(ic) -> dict:
    from alpha_bot.backtest import validation as V
    x = ic.ic[1].dropna()
    s = ic.summary.loc[1]
    return {"mean_ic": float(s["mean_ic"]), "t": float(s["t_stat"]), "t_nw3": V.newey_west_t(x, NW_LAGS),
            "hit": float(s["hit_rate"]), "months": int(s["months"]),
            "by_year": {int(k): round(float(v), 4) for k, v in ic.by_year["mean_ic"].items()}}


def capacity(res, decision_w: pd.DataFrame, dollar_vol: pd.DataFrame, capitals=(1e5, 1e6), band: float = 0.002
             ) -> dict:
    """Trade size at each decision as % of the name's trailing 60-session median dollar volume (data ≤ the
    decision), for a book of each `capital`: |target − drifted weight| × capital (trades ≥ band or exits)."""
    dec = decision_w.index.intersection(res.weights.index)
    drift = res.weights.reindex(dec).reindex(columns=decision_w.columns, fill_value=0.0)
    tgt = decision_w.reindex(dec)
    dw = (tgt - drift).abs()
    trade = (dw >= band) | ((tgt == 0) & (drift > 0))
    adv = dollar_vol.reindex(dec).reindex(columns=decision_w.columns)
    out = {}
    for cap in capitals:
        pct = (dw * cap / adv).where(trade & (adv > 0)).stack().dropna() * 100
        out[f"${cap:,.0f}"] = {"trades": int(len(pct)), "median_pct_adv": float(pct.median()),
                               "p95_pct_adv": float(pct.quantile(0.95)), "max_pct_adv": float(pct.max()),
                               "share_over_1pct": float((pct > 1).mean()), "position_$": cap / 100}
    return out


def phase_run(dry: bool, reuse: bool = False) -> None:
    from alpha_bot.backtest import costs as K
    from alpha_bot.backtest import research as R
    from alpha_bot.backtest import validation as V
    from alpha_bot.backtest.delisting import apply_delisting_haircut
    from alpha_bot.data import delisted
    from alpha_bot.data.longhist import CASH, load_long_history
    from alpha_bot.reports.metrics import compute_metrics
    from alpha_bot.strategies.library import month_end_decisions
    from alpha_bot.strategies.smallmid import SmallMidComposite

    t0 = time.monotonic()
    ud = load_ud()
    end = pd.Timestamp("2016-12-31") if dry else None
    panels, _ = R.clip_to_dev(ud.panels, end=end)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels.universe = rank_band(ud, panels.index)
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    cost = K.range_cost_bps(panels.high, panels.low, panels.close, k=COST_K, floor_bps=COST_FLOOR,
                            window=COST_WINDOW)
    cs = K.corwin_schultz_spread(panels.high, panels.low).rolling(COST_WINDOW, min_periods=10).median()

    def reason(inst: str, last: pd.Timestamp) -> str | None:
        try:
            return delisted.end_reason(inst, last)
        except Exception:  # noqa: BLE001 - a lookup failure must not stop the run; treated as no evidence
            return None

    panels, delist = apply_delisting_haircut(panels, raw_close, end_reason=reason)
    inputs = pd.read_pickle(INPUTS)
    fund = {"signals": inputs["signals"]}
    uni = f"alpaca_top2000v2_ranks{RANK_LO}-{RANK_HI}_mdv60_px5_{ud.info.get('end', '')}+haircut30edgar"
    strat = SmallMidComposite()
    print(f"[run] panels {panels.close.shape}, eligible per month-end ≈ "
          f"{panels.universe.reindex(month_end_decisions(panels)).sum(axis=1).median():.0f}, "
          f"{time.monotonic() - t0:.0f}s")
    if dry:
        w = strat.weights(panels, fund)
        held = (w > 0).sum(axis=1)
        print(f"[dry] weights {w.shape}, names held at last row {int(held.iloc[-1])}; cost panel "
              f"{cost.shape}; wiring OK. No statistics, nothing logged.")
        return

    note = "SM-1 prereg explore_smallmid.md: ranks 501-2000, 6-signal composite, top100/exit250, range cost"
    runs_path = OUT / "runs.pkl"
    if reuse:      # analysis re-run on the saved (already logged) backtests: nothing is re-run or re-logged
        runs = pd.read_pickle(runs_path)
    else:
        if runs_path.exists():
            raise RuntimeError(f"{runs_path} exists: SM-1 was already run once; use --reuse to re-analyse it")
        runs = {}
        for label, factor, kind in (("1x", 1.0, "exploration"), ("2x", 2.0, "stress")):
            runs[label] = R.run_dev(strat, panels, fundamentals=fund, slippage_bps=5.0, max_weight=0.02, kind=kind,
                                    universe=uni, slippage_panel=K.scaled(cost, factor),
                                    notes=f"{note} k={COST_K * factor:g} floor={COST_FLOOR * factor:g}bps ({label})")
            print(f"[run] {label} done {time.monotonic() - t0:.0f}s")
        OUT.mkdir(parents=True, exist_ok=True)
        pd.to_pickle(runs, runs_path)
    r1 = runs["1x"]
    start = r1.equity.index[0]
    idx = r1.equity.index
    lh = load_long_history([CASH, "IWM"])
    cash = lh[CASH]["close"]
    rc = cash.reindex(cash.index.union(idx)).ffill().reindex(idx).pct_change()
    iwm = lh["IWM"].reindex(panels.index)
    iwm_eq = buy_hold_equity(iwm["open"], iwm["close"].ffill(), start).reindex(idx)
    spy_eq = r1.bench_equity
    rets = {"strategy_1x": r1.returns, "strategy_2x": runs["2x"].returns, "IWM": iwm_eq.pct_change().dropna(),
            "SPY": spy_eq.pct_change().dropna()}
    eqs = {"strategy_1x": r1.equity, "strategy_2x": runs["2x"].equity, "IWM": iwm_eq, "SPY": spy_eq}
    table = {}
    for k, eq in eqs.items():
        m = compute_metrics(eq)
        table[k] = {"excess_sharpe": excess_sharpe(rets[k], rc), "sharpe_rf0": m.sharpe, "cagr": m.cagr,
                    "vol": m.volatility, "max_dd": m.max_drawdown}
    for k in ("strategy_1x", "strategy_2x"):
        res = runs[k[-2:]].result
        table[k].update({"turnover": res.annual_turnover, "avg_cost_bps": R.average_cost_bps(res),
                         "cost_drag_ann": float((res.costs / res.equity.shift(1)).sum() / (len(res.equity) / 252)),
                         "total_costs_$": res.total_costs})
    print(pd.DataFrame(table).T.to_string(float_format=lambda v: f"{v:+.4f}"))

    # IC: composite and each signal (descriptive), lag 1, next-open entry, eligible names only
    data, _ = R.clip_to_dev(panels)
    sc = strat.scores(data, fund)
    ic = ic_stats(V.cross_sectional_ic(sc, data.open, universe=data.universe, lags=(1,)))
    sig_ic = {}
    for name, p in strat.signal_panels(data, fund).items():
        sig_ic[name] = ic_stats(V.cross_sectional_ic(p, data.open, universe=data.universe, lags=(1,)))
    print(f"composite IC {json.dumps(ic)}")
    for name, s in sig_ic.items():
        print(f"  {name:20s} IC {s['mean_ic']:+.4f} t {s['t']:+.2f} t_NW3 {s['t_nw3']:+.2f} months {s['months']}")

    avg = table["strategy_1x"]["avg_cost_bps"]
    iwm_r = rets["IWM"]
    sl_model = V.speed_limit_from_returns(r1.returns, r1.result.annual_turnover, cost_bps=avg,
                                          slippage_bps_in_returns=avg, bench=iwm_r, basis="excess")
    sl_10 = V.speed_limit_from_returns(r1.returns, r1.result.annual_turnover, cost_bps=10.0,
                                       slippage_bps_in_returns=avg, bench=iwm_r, basis="excess")
    print(f"speed limit @ modeled {avg:.1f} bps: {sl_model}\nspeed limit @ 10 bps: {sl_10}")

    bars = {"1_excess_sharpe_gt_iwm": table["strategy_1x"]["excess_sharpe"] > table["IWM"]["excess_sharpe"],
            "2_excess_sharpe_2x_gt_iwm": table["strategy_2x"]["excess_sharpe"] > table["IWM"]["excess_sharpe"],
            "3_ic_tnw3_ge_2": ic["mean_ic"] > 0 and ic["t_nw3"] >= 2.0,
            "4_speed_limit_modeled": sl_model.passes}
    bars = {k: bool(v) for k, v in bars.items()}
    verdict = "PROMISING" if all(bars.values()) else "FAIL"

    # report-only statistics
    def psr_diff(a: pd.Series, b: pd.Series) -> float:
        d = (a - b.reindex(a.index)).dropna()
        sk, ku = R.return_moments(d)
        return R.probabilistic_sharpe(R.sharpe_per_period(d), len(d), sk, ku)
    n_all, var_all = R.trial_stats()
    sk, ku = R.return_moments(r1.returns)
    report = {
        "psr_excess_vs_iwm": psr_diff(r1.returns, iwm_r), "psr_excess_vs_spy": psr_diff(r1.returns, rets["SPY"]),
        "dsr_registry": R.deflated_sharpe(R.sharpe_per_period(r1.returns), len(r1.returns), n_all, var_all, sk, ku),
        "registry_n": n_all,
        "spa_vs_spy": V.spa_test((r1.returns - rets["SPY"]).dropna().to_frame("sm1"), n_boot=5000).p_spa_consistent,
        "spa_vs_iwm": V.spa_test((r1.returns - iwm_r).dropna().to_frame("sm1"), n_boot=5000).p_spa_consistent,
        "corr_daily_vs_iwm": float(r1.returns.corr(iwm_r)),
        "speed_limit_modeled": str(sl_model), "speed_limit_10bps": str(sl_10),
    }
    per_year = pd.DataFrame({k: (1 + v).groupby(v.index.year).prod() - 1 for k, v in rets.items()})
    print("per year:\n" + per_year.to_string(float_format=lambda v: f"{v:+.3f}"))

    # holdings, capacity, survivorship
    dw = strat.decision_weights(data, fund)
    dw = dw[dw.index >= start - pd.Timedelta(days=1)]
    dollar_vol = (data.close * data.volume).rolling(60, min_periods=40).median()
    cap = capacity(r1.result, dw, dollar_vol)
    full_last = ud.panels.close.apply(lambda s: s.last_valid_index())
    later_dead = full_last < ud.panels.close.index[-1] - pd.Timedelta(days=10)
    me = month_end_decisions(data)
    elig_me = data.universe.reindex(me)
    me = me[elig_me.sum(axis=1).to_numpy() > 0]                 # months before the first universe date: none
    dead_by_dev = full_last < DEV_END - pd.Timedelta(days=10)    # stopped trading before DEV ended

    def share(flag: pd.Series) -> dict:
        return {int(y): float(np.mean([flag[elig_me.loc[d][elig_me.loc[d]].index].mean() for d in g]))
                for y, g in pd.Series(me, index=me).groupby(me.year)}
    surv_uni = {"dead_by_2026": share(later_dead), "dead_inside_dev": share(dead_by_dev)}
    held = dw > 0
    held_names = held.stack()
    held_names = held_names[held_names]
    dead_in_dev = delist[delist["last_date"] <= DEV_END]
    held_ever = set(held.columns[held.any()])
    # a held name delisted inside DEV: held at the last decision before its last bar
    hit = []
    for inst, r in dead_in_dev.iterrows():
        if inst not in held_ever:
            continue
        prior = held.index[held.index <= r["last_date"]]
        if len(prior) and held.at[prior[-1], inst]:
            hit.append({"instrument": inst, "last_date": r["last_date"], "end_reason": r["end_reason"],
                        "haircut": r["reason"]})
    hit = pd.DataFrame(hit, columns=["instrument", "last_date", "end_reason", "haircut"])
    surv = {"universe_later_dead_by_year": surv_uni,
            "holdings_later_dead_share": float(later_dead.reindex(held_names.index.get_level_values(1)).mean()),
            "holdings_delisted_in_dev": int(len(hit)), "haircut_hits": int((hit["haircut"] != "").sum()),
            "hit_reasons": hit["end_reason"].fillna("none").value_counts().to_dict(),
            "delist_rows_dev": int(len(dead_in_dev)),
            "haircut_rows_dev": int((dead_in_dev["reason"] != "").sum()),
            "edgar_merger_overrides_price_rule": int(((dead_in_dev["end_reason"] == "merger")
                                                      & (dead_in_dev["last_raw_close"] < 5)).sum()),
            "edgar_bankruptcy_rows": int((dead_in_dev["end_reason"] == "bankruptcy").sum())}
    # modeled cost vs Corwin-Schultz half-spread on held names at decisions
    cs_half = (cs.reindex(dw.index) / 2 * 1e4).where(held)
    mod = cost.shift(-1).reindex(dw.index).where(held)       # cost charged on the next fill
    costs_cmp = {"modeled_median_bps": float(mod.stack().median()), "cs_half_spread_median_bps":
                 float(cs_half.stack().median()), "cs_half_spread_p90_bps": float(cs_half.stack().quantile(0.9))}
    n_held = held.sum(axis=1)
    print(json.dumps({"bars": bars, "verdict": verdict, "report": report, "capacity": cap,
                      "survivorship": surv, "costs_vs_cs": costs_cmp,
                      "names_held": {"median": float(n_held.median()), "min": int(n_held.min())}},
                     indent=1, default=str))
    OUT.mkdir(parents=True, exist_ok=True)
    pd.to_pickle({"table": table, "ic": ic, "signal_ic": sig_ic, "bars": bars, "verdict": verdict, "report": report,
                  "per_year": per_year, "capacity": cap, "survivorship": surv, "costs_vs_cs": costs_cmp,
                  "delist_hits": hit, "returns": rets, "decision_weights": dw,
                  "trials": {k: v.trial for k, v in runs.items()}}, OUT / "results.pkl")
    print(f"[run] saved {OUT / 'results.pkl'}; verdict {verdict}; {time.monotonic() - t0:.0f}s")


def phase_ew() -> None:
    """POST-HOC descriptive benchmark (added after the SM-1 result, not in the prereg, not a bar): equal
    weight in every eligible rank-501–2000 name, monthly, same cost panel / haircut / start date as SM-1.
    Separates "the composite selects well" from "equal-weight small/mid beats cap-weighted IWM"."""
    from alpha_bot.backtest import costs as K
    from alpha_bot.backtest import research as R
    from alpha_bot.backtest.delisting import apply_delisting_haircut
    from alpha_bot.backtest.vector import run_vector_backtest
    from alpha_bot.data import delisted
    from alpha_bot.data.longhist import CASH, load_long_history
    from alpha_bot.reports.metrics import compute_metrics
    from alpha_bot.strategies.library import equal_weights, hold_between, month_end_decisions

    ud = load_ud()
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels.universe = rank_band(ud, panels.index)
    cost = K.range_cost_bps(panels.high, panels.low, panels.close, k=COST_K, floor_bps=COST_FLOOR, window=COST_WINDOW)

    def reason(inst, last):
        try:
            return delisted.end_reason(inst, last)
        except Exception:  # noqa: BLE001
            return None
    panels, _ = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]], end_reason=reason)
    res0 = pd.read_pickle(OUT / "results.pkl")
    start = res0["returns"]["strategy_1x"].index[0] - pd.Timedelta(days=1)
    start = panels.index[panels.index <= start][-1]
    dec = month_end_decisions(panels)
    elig = panels.universe.reindex(dec) & panels.close.reindex(dec).notna()
    w = hold_between(equal_weights(elig, None), panels.index)
    res = run_vector_backtest(w, panels.open, panels.close, slippage_bps=5.0, rebalance=dec, band=0.0001, start=start,
                              slippage_panel=cost)
    rc = load_long_history([CASH])[CASH]["close"]
    idx = res.equity.index
    rc = rc.reindex(rc.index.union(idx)).ffill().reindex(idx).pct_change()
    m = compute_metrics(res.equity)
    r = res.returns
    out = {"excess_sharpe": excess_sharpe(r, rc), "sharpe_rf0": m.sharpe, "cagr": m.cagr, "max_dd": m.max_drawdown,
           "turnover": res.annual_turnover, "avg_cost_bps": R.average_cost_bps(res),
           "per_year": ((1 + r).groupby(r.index.year).prod() - 1).round(4).to_dict(),
           }
    sm1 = res0["returns"]["strategy_1x"]
    d = (sm1 - r.reindex(sm1.index)).dropna()
    sk, ku = R.return_moments(d)
    out["psr_sm1_minus_ew"] = R.probabilistic_sharpe(R.sharpe_per_period(d), len(d), sk, ku)
    out["sm1_minus_ew_ann"] = float(d.mean() * 252)
    out["sm1_minus_ew_excess_sharpe"] = res0["table"]["strategy_1x"]["excess_sharpe"] - out["excess_sharpe"]
    print(json.dumps(out, indent=1, default=str))
    bench = res0["returns"]["SPY"].reindex(r.index)
    R.log_trial({"strategy": "smallmid_ew_band_benchmark", "params": {"rebalance": "monthly", "band": 0.0001},
                 "kind": "exploration_informal", "period_start": str(idx[0].date()), "period_end": str(idx[-1].date()),
                 "n_obs": len(r), "sharpe": round(m.sharpe, 4), "cagr": round(m.cagr, 5),
                 "max_drawdown": round(m.max_drawdown, 5), "annual_turnover": round(res.annual_turnover, 3),
                 "total_costs": round(res.total_costs, 2), "slippage_bps": round(out["avg_cost_bps"], 3),
                 "universe": "alpaca_top2000v2_ranks501-2000 EW", "notes": "SM-1 POST-HOC descriptive benchmark "
                 "(not in prereg, not a bar): equal weight all eligible ranks 501-2000, same cost panel/haircut"},
                returns=pd.DataFrame({"ret": r, "bench": bench}).dropna())
    pd.to_pickle({"ew": out, "returns": r}, OUT / "ew_benchmark.pkl")


def rank_band(ud, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Daily eligibility mask: ranks 501–2000 at the latest month-end, and the instrument trades."""
    from alpha_bot.strategies.smallmid import rank_band_mask
    if ud.ranks is None:
        raise RuntimeError("universe build has no stored ranks; rebuild with this code")
    m = rank_band_mask(ud.ranks, index, RANK_LO, RANK_HI)
    return m.reindex(columns=ud.panels.close.columns, fill_value=False) & ud.panels.universe.reindex(index)


def phase_universe() -> None:
    from alpha_bot.data import delisted
    from alpha_bot.data.universe import build_universe, survivorship_report

    cands = delisted.universe_candidates(delisted.load_table())
    print(f"[universe] {len(cands)} EDGAR dead-ticker candidates")
    ud = build_universe(n=2000, end=END, extra_candidates=cands, tag=TAG)
    print({k: v for k, v in ud.info.items() if k not in ("adjustment_repairs", "adjusted_fallback_to_raw")})
    print(survivorship_report(ud))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["universe", "inputs", "run", "ew"])
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--reuse", action="store_true", help="re-analyse the saved runs (no new trials)")
    a = ap.parse_args()
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    if a.phase == "universe":
        phase_universe()
    elif a.phase == "ew":
        phase_ew()
    elif a.phase == "inputs":
        phase_inputs()
    else:
        phase_run(a.dry, a.reuse)


if __name__ == "__main__":
    main()
