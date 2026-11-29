"""Build config/expected_bands.json: expected-range bands for every paper slot's frozen strategy
(monitor/bands.py explains the bands and how the weekly digest uses them).

    PYTHONPATH=src:scripts .venv/bin/python scripts/build_expected_bands.py [--paths 5000] [--no-stock-reruns]

Sources, all ≤ 2022-12-30 (no 2023+ data is loaded or evaluated):
- daily strategy and SPY returns: the saved returns of registered rows (research/trials.csv `returns_hash`;
  row ids below are 0-based pandas indices of the registry, as in research/audit/);
- daily turnover and invested share: identical-spec reruns of the same rows (not logged; nothing is written
  to the registry). A rerun is used only if its daily returns reproduce the saved ones (max |diff| ≤ 1e-6),
  otherwise those two metrics are left out for that slot and the reason is recorded;
- day-trade labs: per-sleeve auction backtests (backtest/intraday.run_auction, 2.5 bps per side = the §6
  floor used by the R2I stress rows) on DEV 2016-04-01 → 2022-12-30, the intraday research window.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest.periods import PRE_DEV  # noqa: E402
from alpha_bot.backtest.validation import load_returns  # noqa: E402
from alpha_bot.monitor import bands as B  # noqa: E402

LAST = pd.Timestamp("2022-12-30")
OUT = Path(__file__).resolve().parents[1] / "config" / "expected_bands.json"
TOL = 1e-6
# A metric whose 1st-99th band (252 sessions) is narrower than this is left out: it carries no information, and
# for the invested share a band under 5 points is smaller than the live book's cash buffer (1%) plus whole-share
# rounding, so live numbers would sit "outside" every week for a reason that isn't a fault.
FLAT = {"turnover": 0.01, "exposure": 0.05}

# slot -> (strategy, [registry rows], cash symbol in the backtest panel or None, regime-conditioned)
SLOTS = {
    "slot1": ("spy_voltarget", [209, 203], "CASH", True),
    "slot2": ("superbot_growth", [811, 830], "CASH", True),   # SB-3 flagship from 2026-12-01 (was stmom, row 443)
    "slot3": ("quality_core", [450], None, True),
    "slot5": ("core_growth", [447, 448], "CASH", True),
    "slot6": ("smallmid_composite", [452], None, True),
    "slot8": ("core_portfolio", [431, 442], "CASH", True),
}
CONTROL = ("slot9", "buy_and_hold", [209, 203])      # SPY's own total return (the rows' `bench` column)
LAB_COST_BPS = 2.5
LAB_START = pd.Timestamp("2016-04-01")
# lab slot -> sleeve -> (sleeve strategy, symbol, registry row at 2.5 bps/side or None, extra options)
LABS = {
    "slot4": {"l1_qqq": ("overnight_after_late_selloff", "QQQ", 74, {}),
              "l1_spy": ("overnight_after_late_selloff", "SPY", 71, {}),
              "l2_qqq": ("overnight_hold", "QQQ", 68, {})},
    "slot7": {"r_spy": ("overnight_after_down_day", "SPY", None, {"threshold": -0.015}),
              "o_iwm": ("overnight_hold", "IWM", None, {}),
              "o_tlt": ("overnight_hold", "TLT", None, {})},
}


def trials() -> pd.DataFrame:
    return R.load_trials()


def source(t: pd.DataFrame, row: int) -> dict:
    r = t.loc[row]
    return {"row": int(row), "strategy": r["strategy"], "kind": r["kind"],
            "period": [r["period_start"], r["period_end"]],
            "slippage_bps": float(r["slippage_bps"]), "returns_hash": r["returns_hash"],
            "universe": r["universe"], "sharpe": float(r["sharpe"])}


def saved(t: pd.DataFrame, rows: list[int]) -> pd.DataFrame:
    parts = [load_returns(str(t.loc[r, "returns_hash"])) for r in rows]
    df = pd.concat(parts).sort_index()
    df = df[~df.index.duplicated(keep="last")]
    if df.index.max() > LAST:
        raise R.HoldoutViolation("saved returns past 2022 reached the band builder")
    return df


def check(rerun_ret: pd.Series, ref: pd.DataFrame) -> float:
    j = pd.concat([rerun_ret.rename("a"), ref["ret"].rename("b")], axis=1).dropna()
    if len(j) < 0.99 * len(ref):
        return float("inf")
    return float((j["a"] - j["b"]).abs().max())


def tx(res, cash: str | None) -> pd.DataFrame:
    """Daily turnover and invested share (non-cash weights) of a VectorResult, ≤ 2022."""
    w = res.weights.drop(columns=[cash], errors="ignore") if cash else res.weights
    return pd.DataFrame({"turnover": res.turnover, "exposure": w.abs().sum(axis=1)}).loc[:LAST]


# ===================================================================== reruns (turnover + exposure)
def rerun_etf(slot: str) -> list[tuple[pd.Series, pd.DataFrame]]:
    """(daily returns, turnover/exposure frame) per registered row of the slot, in SLOTS order."""
    from round3_trials import evaluate
    from round7_growth import Spec, growth_data

    from alpha_bot.data.longhist import CASH, long_panels
    from alpha_bot.strategies.library import SpyVolTarget
    from alpha_bot.strategies.round3 import TREND_ASSETS
    from alpha_bot.strategies.round4 import CorePortfolio
    from alpha_bot.strategies.round7 import CoreGrowth

    out = []
    if slot == "slot2":                # SB-3 superbot_growth(gold_share=0.2): scripts/superbot_2026_11.py's own runs
        import superbot_2026_11 as SB

        from alpha_bot.strategies.superbot import SuperbotGrowth
        for start, end in (SB.PRE_DEV, SB.DEV):
            w = SB.Weights(SuperbotGrowth(gold_share=0.2), SB.sb_data(end), end)
            res, _ = w.run(start, 10.0)
            out.append((res.equity.pct_change().dropna(), tx(res, CASH)))
        return out
    if slot == "slot1":
        data = long_panels(list(TREND_ASSETS) + [CASH], end=R.DEV[1], extend=True)
        data.meta = {**data.meta, "calendar": data.index}
        spy = data.select(["SPY", CASH])
        for a, b in ((PRE_DEV[0], PRE_DEV[1]), (R.DEV[0], R.DEV[1])):
            run = evaluate(SpyVolTarget(cash_symbol=CASH), spy, a, b, 5.0)
            out.append((run["eq"].pct_change().dropna(), tx(run["res"], CASH)))
        return out
    for end, start in ((PRE_DEV[1], PRE_DEV[0]), (R.DEV[1], R.DEV[0])):
        g, _ = growth_data(end)
        strat, d = ((CoreGrowth(), g) if slot == "slot5"
                    else (CorePortfolio(), g.select(list(TREND_ASSETS) + [CASH])))
        run = Spec(strat, d, end).run(start, 10.0)
        out.append((run["eq"].pct_change().dropna(), tx(run["res"], CASH)))
    return out


def rerun_stock(slot: str) -> list[tuple[pd.Series, pd.DataFrame]]:
    from alpha_bot.backtest.delisting import apply_delisting_haircut

    if slot == "slot2":
        import run_round2 as rr

        from alpha_bot.strategies.round2 import StmomTop500Long
        stocks, finp, _, _, _ = rr.stock_data()
        run = R.run_dev(StmomTop500Long(), stocks, fundamentals=finp, slippage_bps=5.0, max_weight=0.05, log=False)
    elif slot == "slot3":
        import run_strategy_library as L

        from alpha_bot.data.universe import load_universe
        from alpha_bot.strategies.library import QualityCore
        ud = load_universe(500, tag="v2")
        p2, _ = R.clip_to_dev(ud.panels)
        p2.meta = {**p2.meta, "calendar": p2.index}
        p2, _ = apply_delisting_haircut(p2, ud.raw_close.loc[: p2.index[-1]])
        fund = {"signals": pd.read_pickle(L.INPUTS)["signals"]}
        run = R.run_dev(QualityCore(), p2, fundamentals=fund, slippage_bps=5.0, max_weight=0.10, log=False)
    else:
        import explore_smallmid as E

        from alpha_bot.backtest import costs as K
        from alpha_bot.data import delisted
        from alpha_bot.strategies.smallmid import SmallMidComposite
        ud = E.load_ud()
        panels, _ = R.clip_to_dev(ud.panels)
        panels.meta = {**panels.meta, "calendar": panels.index}
        panels.universe = E.rank_band(ud, panels.index)
        raw_close = ud.raw_close.loc[: panels.index[-1]]
        cost = K.range_cost_bps(panels.high, panels.low, panels.close, k=E.COST_K, floor_bps=E.COST_FLOOR,
                                window=E.COST_WINDOW)

        def reason(inst, last):
            try:
                return delisted.end_reason(inst, last)
            except Exception:  # noqa: BLE001
                return None

        panels, _ = apply_delisting_haircut(panels, raw_close, end_reason=reason)
        fund = {"signals": pd.read_pickle(E.INPUTS)["signals"]}
        run = R.run_dev(SmallMidComposite(), panels, fundamentals=fund, slippage_bps=5.0, max_weight=0.02,
                        slippage_panel=K.scaled(cost, 1.0), log=False)
    return [(run.returns, tx(run.result, None))]


# ===================================================================== labs
def lab_series(strategy: str, symbol: str, opts: dict) -> pd.DataFrame:
    from alpha_bot.backtest.intraday import AuctionPrices, MinutePanel, run_auction
    from alpha_bot.data.minute import load_daily_auction_bars, load_minute_bars
    from alpha_bot.strategies.intraday import _exposure, overnight_after_selloff, overnight_hold

    px = AuctionPrices.from_daily(load_daily_auction_bars(symbol), symbol)
    if strategy == "overnight_hold":
        x = overnight_hold(px.sessions)
    else:
        mp = MinutePanel.from_grid(load_minute_bars(symbol)[0], symbol)
        if strategy == "overnight_after_late_selloff":
            x = overnight_after_selloff(mp)
        else:   # daylab L3: price at close-16 min vs the previous official close <= threshold
            p = mp.price_before(mp.n_minutes - 16).reindex(px.sessions)
            r = p / px.close.shift(1) - 1
            x = _exposure(px.sessions)
            x["night"] = (r.notna() & (r <= opts["threshold"])).astype(float)
    start = px.sessions[px.sessions >= LAB_START][0]
    res = run_auction(px, x, start=start, cost_bps=LAB_COST_BPS)
    ret = res.returns
    held = x["night"].shift(1).reindex(ret.index).fillna(0.0)     # session d's return carries night d-1
    return pd.DataFrame({"ret": ret, "exposure": held}).loc[:LAST]


# ===================================================================== assemble
def entry_for(df: pd.DataFrame, n_paths: int, regime: bool, seed: int, metrics=B.METRICS) -> tuple[dict, dict]:
    hz = B.fan_entry(df, n_paths=n_paths, seed=seed, regime=regime, metrics=metrics)
    omitted = {}
    for m in ("turnover", "exposure"):
        g = hz[str(B.HORIZONS[-1])].get(m, {}).get("all")
        if g and g[-1] - g[0] < FLAT[m]:
            omitted[m] = f"flat in the backtest (1st-99th {g[0]:.3g}..{g[-1]:.3g}): no information"
            for cell in hz.values():
                cell.pop(m, None)
    return hz, omitted


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=5000)
    ap.add_argument("--no-stock-reruns", action="store_true")
    ap.add_argument("--no-labs", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--only", default=None, help="comma list of strategy slots to rebuild; the other entries are "
                    "kept from the existing --out file (each rebuilt entry records its own build date and commit)")
    a = ap.parse_args(argv)
    only = set(a.only.split(",")) if a.only else None
    if only and not only <= set(SLOTS):
        raise SystemExit(f"--only: unknown strategy slots {sorted(only - set(SLOTS))}")
    t0 = time.time()
    t = trials()
    out = {"version": B.BANDS_VERSION, "built": str(date.today()), "git_sha": R.git_sha(),
           "builder": "scripts/build_expected_bands.py",
           "method": {"bootstrap": "stationary (Politis-Romano), strategy and SPY resampled on the same days",
                      "mean_block_sessions": B.MEAN_BLOCK, "paths_per_horizon": a.paths,
                      "regime": "per SPY tercile of the window's SPY return (edges = SPY's bootstrap terciles)",
                      "data_end": str(LAST.date()), "row_ids": "0-based pandas index of research/trials.csv",
                      "window": "trailing h sessions; live percentiles use the regime grid when SPY's return is known"},
           "horizons": list(B.HORIZONS), "grid": list(B.GRID), "metrics": list(B.METRICS), "slots": {}}
    if only:
        prev = json.loads(Path(a.out).read_text())
        for k in ("version", "built", "git_sha", "method", "horizons", "grid", "metrics"):
            out[k] = prev[k]
        assert out["horizons"] == list(B.HORIZONS) and out["grid"] == list(B.GRID), "bands layout changed: full build"
        out["slots"] = dict(prev["slots"])
    for i, (slot, (strat, rows, cash, regime)) in enumerate(SLOTS.items()):
        if only and slot not in only:
            continue
        ref = saved(t, rows)
        df = ref.copy()
        tx_note: dict = {"source": "identical-spec rerun of the rows above (not logged)"}
        try:
            if cash is None and a.no_stock_reruns:
                raise RuntimeError("stock reruns skipped (--no-stock-reruns)")
            runs = rerun_etf(slot) if cash else rerun_stock(slot)
            diffs = [check(r, saved(t, [row])) for (r, _), row in zip(runs, rows, strict=True)]
            tx_note["max_abs_return_diff_vs_saved"] = [float(f"{d:.3g}") for d in diffs]
            if max(diffs) > TOL:
                raise RuntimeError(f"rerun does not reproduce the saved returns (max diff {max(diffs):.3g})")
            txf = pd.concat([f for _, f in runs]).sort_index()
            txf = txf[~txf.index.duplicated(keep="last")]
            df = df.join(txf, how="left")
            if df[["turnover", "exposure"]].isna().any().any():
                df[["turnover", "exposure"]] = df[["turnover", "exposure"]].fillna(
                    {"turnover": 0.0, "exposure": df["exposure"].median()})
        except Exception as e:  # noqa: BLE001 - record why, keep the return-based bands
            tx_note["unavailable"] = f"{type(e).__name__}: {e}"
            print(f"[bands] {slot}: turnover/exposure left out: {tx_note['unavailable']}", flush=True)
            df = ref.copy()
        hz, omitted = entry_for(df, a.paths, regime, seed=100 * (i + 1))
        out["slots"][slot] = {"strategy": strat, "kind": "strategy", "sources": [source(t, r) for r in rows],
                              "turnover_exposure": tx_note, "n_days": len(df),
                              "period": [str(df.index[0].date()), str(df.index[-1].date())], "regime": regime,
                              "omitted": omitted, "horizons": hz}
        if only:
            out["slots"][slot] = {"built": str(date.today()), "git_sha": R.git_sha(), **out["slots"][slot]}
        print(f"[bands] {slot} {strat}: {len(df)} days {df.index[0].date()}..{df.index[-1].date()} "
              f"({time.time() - t0:.0f}s)", flush=True)

    if only:                           # the control (SPY) and the labs are kept as built
        a.no_labs = True
    else:
        slot, strat, rows = CONTROL
        ref = saved(t, rows)
        df = pd.DataFrame({"ret": ref["bench"]})
        hz, _ = entry_for(df, a.paths, False, seed=900, metrics=("return", "drawdown", "vol"))
        out["slots"][slot] = {"strategy": strat, "kind": "control", "sources": [source(t, r) for r in rows],
                              "series": "the rows' `bench` column (SPY total return, same cost model)",
                              "n_days": len(df), "period": [str(df.index[0].date()), str(df.index[-1].date())],
                              "regime": False, "omitted": {"excess": "control is SPY: 0 by construction",
                                                           "turnover": "buy-and-hold",
                                                           "exposure": "always ~fully invested"},
                              "horizons": hz}

    if not a.no_labs:
        for j, (slot, sleeves) in enumerate(LABS.items()):
            sl = {}
            for k, (name, (strat, sym, row, opts)) in enumerate(sleeves.items()):
                df = lab_series(strat, sym, opts)
                hz, omitted = entry_for(df, a.paths, False, seed=2000 + 100 * j + k, metrics=B.LAB_METRICS)
                sl[name] = {"sleeve_strategy": strat, "symbol": sym, "options": opts,
                            "source": (source(t, row) if row is not None else
                                       "LAB sleeve never registered as a trial: descriptive band only"),
                            "cost_bps_per_side": LAB_COST_BPS, "n_days": len(df),
                            "period": [str(df.index[0].date()), str(df.index[-1].date())],
                            "nights_share": float(df["exposure"].mean()),
                            "mean_night_bps_when_held": float(df["ret"][df["exposure"] > 0].mean() * 1e4),
                            "omitted": omitted, "horizons": hz}
                print(f"[bands] {slot} {name}: {len(df)} days, held {df['exposure'].mean():.0%}", flush=True)
            out["slots"][slot] = {"strategy": "daylab", "kind": "lab", "sleeves": sl,
                                  "note": "sleeve returns on the sleeve's own capital (100% weight), "
                                          "live = sum of nightly paper returns"}
    Path(a.out).write_text(json.dumps(out, indent=1, default=_np) + "\n")
    print(f"[bands] wrote {a.out} ({Path(a.out).stat().st_size / 1e3:.0f} kB, {time.time() - t0:.0f}s)")


def _np(x):
    if isinstance(x, np.generic):
        return x.item()
    raise TypeError(type(x))


if __name__ == "__main__":
    main()
