"""Exploration studies E-13D and E-VETO (DEV 2016–2022 only). Spec: research/prereg/explore_events.md.

  PYTHONPATH=src .venv/bin/python scripts/explore_events.py [--study 13d,veto] [--no-log]

Needs `scripts/build_events.py` (event table) and `scripts/build_stock_inputs.py` (A1 inputs).
Prices: the cached top-500 universe (adjusted, repaired) plus, for non-universe 13D subjects,
Alpaca adjusted bars downloaded into `~/alpha-bot/data/cache/edgar/events/bars/`. Size ranks come
from every cached raw Alpaca bar series (`bulk_raw`). Results → `events/results_dev.pkl`, and the
trial rows go to `research/trials.csv` with kind="exploration".
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import events as BE
from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import edgar
from alpha_bot.data import events as E
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars, split_segments
from alpha_bot.data.universe import load_universe, month_end_sessions, reconcile_adjusted
from alpha_bot.strategies.library import QualityCore

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
EV = E.EVENTS_CACHE
INPUTS = CACHE / "stock_inputs_dev.pkl"
DEV_END = R.DEV[1]
pd.set_option("display.width", 200)


# ------------------------------------------------------------------ price data
def alpaca_meta(calendar: pd.DatetimeIndex, refresh: bool = False) -> dict:
    """Spans of every raw Alpaca instrument (segments) and month-end 60-session median $-volume ranks."""
    path = EV / "alpaca_meta.pkl"
    if path.exists() and not refresh:
        return pd.read_pickle(path)
    raw_dir = CACHE / "bulk_raw"
    syms = sorted(json.loads((raw_dir / "manifest.json").read_text()))
    me = month_end_sessions(calendar)
    spans, dv = {}, {}
    for i, s in enumerate(syms):
        p = raw_dir / f"{s}.pkl"
        if not p.exists():
            continue
        df = pd.read_pickle(p)
        if df.empty:
            continue
        df = df.loc[: DEV_END]
        for name, part in split_segments(s, df).items():
            spans[name] = (part.index[0], part.index[-1])
            d = (part["close"] * part["volume"]).rolling(60, min_periods=40).median()
            d = d.reindex(calendar).ffill(limit=5).reindex(me)
            if d.notna().any():
                dv[name] = d.astype("float32")
        if i % 2000 == 0:
            print(f"[meta] {i}/{len(syms)}")
    dvm = pd.DataFrame(dv)
    out = {"spans": pd.DataFrame.from_dict(spans, orient="index", columns=["first", "last"]),
           "ranks": BE.month_end_dv_ranks(dvm)}
    pd.to_pickle(out, path)
    return out


def load_universe_dev():
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    return ud, panels


def etf_bars(symbols: list[str], calendar: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    bulk = BulkBars(cache_dir=EV / "bars", log=lambda m: None)
    got = bulk.fetch(symbols, ALPACA_HISTORY_START, DEV_END.date(), adjustment="all")
    return {s: got[s][got[s]["volume"] > 0].reindex(calendar) for s in symbols}


def extra_instrument_bars(instruments: list[str], spans: pd.DataFrame, calendar: pd.DatetimeIndex
                          ) -> dict[str, pd.DataFrame]:
    """Adjusted (repaired) bars for non-universe instruments, each restricted to its raw segment."""
    bases = sorted({i.split("~")[0] for i in instruments})
    bulk = BulkBars(cache_dir=EV / "bars", log=print)
    adj = bulk.fetch(bases, ALPACA_HISTORY_START, DEV_END.date(), adjustment="all")
    raw_dir = CACHE / "bulk_raw"
    out = {}
    for inst in instruments:
        base = inst.split("~")[0]
        a = adj.get(base)
        if a is None or a.empty or inst not in spans.index:
            continue
        f, last = spans.at[inst, "first"], spans.at[inst, "last"]
        a = a[(a["volume"] > 0)].loc[f:last]
        raw = pd.read_pickle(raw_dir / f"{base}.pkl")
        raw = raw[raw["volume"] > 0].loc[f:last].reindex(a.index)
        if len(a) < 5:
            continue
        pieces, _ = reconcile_adjusted(inst, a, raw)
        for name, piece in pieces.items():
            out[name] = piece.reindex(calendar)
    return out


# ------------------------------------------------------------------ helpers
def universe_sources(ud, panels) -> tuple[pd.DataFrame, pd.DataFrame]:
    inputs = pd.read_pickle(INPUTS)
    cmap = inputs["meta"]["cik_map"].dropna(subset=["cik"]).copy()
    cmap["cik"] = cmap["cik"].astype(int)
    v = panels.close.notna()
    spans = pd.DataFrame({"first": v.idxmax(), "last": v[::-1].idxmax()})
    um = cmap.join(spans, how="inner")[["cik", "first", "last"]]
    return um, inputs


def summarize(df: pd.DataFrame, label: str) -> dict:
    out = {"label": label, "n_events": int(len(df))}
    for b in ("spy", "size"):
        cols = {f"car_{h}_{b}": f"car_{h}" for h in BE.HORIZONS}
        d = df.rename(columns=cols)
        out[b] = BE.car_table(d)
    out["per_year"] = BE.per_year(df.rename(columns={f"car_{h}_size": f"car_{h}" for h in BE.HORIZONS}), 60)
    return out


def run_cars(ev: pd.DataFrame, opens, closes, raw_close, bench_o, bench_c) -> pd.DataFrame:
    """Gross CARs vs SPY (car_h_spy) and vs the size ETF (car_h_size)."""
    a = BE.event_cars(ev.assign(bench="SPY"), opens, closes, bench_o, bench_c, raw_close=raw_close)
    b = BE.event_cars(ev, opens, closes, bench_o, bench_c, raw_close=raw_close)
    out = ev.copy()
    out["ok"], out["reason"] = a["ok"], a["reason"]
    for h in BE.HORIZONS:
        out[f"car_{h}_spy"] = a[f"car_{h}"]
        out[f"car_{h}_size"] = b[f"car_{h}"]
    out["month"] = pd.to_datetime(out["entry"]).dt.to_period("M").astype(str)
    return out[out["ok"]]


def fmt_table(t: pd.DataFrame) -> str:
    return t.to_string(float_format=lambda x: f"{x:+.4f}")


def log_row(label: str, s: dict, params: dict, notes: str, universe: str, do_log: bool) -> None:
    if not do_log:
        return
    t = s["size"]
    py = s["per_year"]
    R.log_trial({"strategy": label, "params": params, "kind": "exploration",
                 "period_start": "2016-01-01", "period_end": "2022-12-31", "n_obs": int(t.loc[60, "n"]),
                 "slippage_bps": 5.0, "universe": universe,
                 "notes": (f"{notes}; net CAR vs size ETF: " + ", ".join(
                     f"h{h} {t.loc[h, 'mean']:+.4f} (t={t.loc[h, 't_cluster']:.2f}, n={t.loc[h, 'n']})"
                     for h in BE.HORIZONS) + f"; yrs CAR60>0: {int((py['mean_car60'] > 0).sum())}/{len(py)}")})


# ------------------------------------------------------------------ E-13D
def study_13d(res: dict, ud, panels, meta, do_log: bool) -> dict:
    cal = panels.index
    um, _ = universe_sources(ud, panels)
    ins = E.load_insider_symbols()
    cm = edgar.ticker_map(E.events_client())
    cm = cm.assign(ticker=cm["ticker"].str.replace("-", ".", regex=False))
    src = E.TickerSources(universe_map=um, insider_symbols=ins, current_map=cm, bars_span=meta["spans"])
    ev = res["events"]
    ev = ev[ev["event_type"].isin(["activist_13d", "sc13d_other"])].copy()
    ev = E.clip_events(ev)
    ev = E.map_tickers(ev, src)
    ev["entry"] = BE.entry_sessions(ev["accepted_ts"], cal).to_numpy()
    print(f"[13d] {len(ev)} initial SC 13D events; mapped: {ev['ticker_source'].value_counts().to_dict()}")
    ev = ev.dropna(subset=["ticker", "entry"])
    ev = ev.sort_values("accepted_ts").drop_duplicates(["cik", "entry"]).reset_index(drop=True)
    for k in ("activist", "filed_13g_before", "repeat", "prior_13d"):
        ev[k] = ev["fields"].map(lambda f, k=k: f[k])
    extra = sorted(set(ev["ticker"]) - set(panels.close.columns))
    xb = extra_instrument_bars(extra, meta["spans"], cal)
    # reconcile_adjusted may split an instrument: re-point events to the piece covering the entry
    def piece_for(inst, entry):
        if inst in panels.close.columns:
            return inst
        for n in [m for m in xb if m == inst or m.startswith(inst + "~")]:
            s = xb[n]["close"].dropna()
            if len(s) and s.index[0] <= entry <= s.index[-1]:
                return n
        return None
    ev["instrument"] = [piece_for(i, d) for i, d in zip(ev["ticker"], ev["entry"], strict=True)]
    ev = ev.dropna(subset=["instrument"]).reset_index(drop=True)
    opens = pd.concat([panels.open, pd.DataFrame({k: v["open"] for k, v in xb.items()})], axis=1)
    closes = pd.concat([panels.close, pd.DataFrame({k: v["close"] for k, v in xb.items()})], axis=1)
    opens = opens.loc[:, ~opens.columns.duplicated()]
    closes = closes.loc[:, ~closes.columns.duplicated()]
    raw_close = pd.concat([ud.raw_close.loc[:DEV_END], _raw_close_for(list(xb), meta["spans"], cal)], axis=1)
    raw_close = raw_close.loc[:, ~raw_close.columns.duplicated()]
    etf = etf_bars(["IJH", "IWM"], cal)
    bench_o = pd.DataFrame({"SPY": panels.benchmark["open"], "IJH": etf["IJH"]["open"], "IWM": etf["IWM"]["open"]})
    bench_c = pd.DataFrame({"SPY": panels.benchmark["close"], "IJH": etf["IJH"]["close"],
                            "IWM": etf["IWM"]["close"]})
    ranks = meta["ranks"]
    ev["rank"] = [BE.rank_at(ranks, i.split("~")[0] if i not in ranks.columns else i, d)
                  for i, d in zip(ev["instrument"], ev["entry"], strict=True)]
    ev["bench"] = ev["rank"].map(BE.size_benchmark)
    uni = panels.universe
    ev["in_universe"] = [bool(uni.at[d, i]) if i in uni.columns and d in uni.index else False
                         for i, d in zip(ev["instrument"], ev["entry"], strict=True)]
    cars = run_cars(ev, opens, closes, raw_close, bench_o, bench_c)
    print(f"[13d] with returns: {len(cars)} (dropped: {ev.shape[0] - len(cars)})")
    act = cars[cars["activist"]]
    primary = act[~act["filed_13g_before"]]
    sets = {
        "E-13D broader (primary)": primary,
        "E-13D universe": primary[primary["in_universe"]],
        "E-13D broader, repeat activist": primary[primary["repeat"]],
        "E-13D broader, first-time activist": primary[~primary["repeat"]],
        "E-13D broader, no 13G exclusion (sensitivity)": act,
        "SC 13D non-activist (reference)": cars[~cars["activist"]],
    }
    out = {"events": cars, "mapping": ev["ticker_source"].value_counts().to_dict(), "tables": {}}
    for k, d in sets.items():
        s = summarize(d, k)
        out["tables"][k] = s
        print(f"\n=== {k}: {len(d)} events; bench mix {d['bench'].value_counts().to_dict()}")
        print("vs SPY (net):\n" + fmt_table(s["spy"]))
        print("vs size ETF (net):\n" + fmt_table(s["size"]))
        print(fmt_table(s["per_year"]))
    base = {"entry": "next open ≥30m after acceptance", "cost_rt_bps": 10, "horizons": list(BE.HORIZONS),
            "filter": "activist Item 4", "bench": "size ETF"}
    log_row("E13D_broader", out["tables"]["E-13D broader (primary)"], {**base, "set": "broader", "excl_13g": True},
            "pre-registered primary", "alpaca_all_px1", do_log)
    log_row("E13D_universe", out["tables"]["E-13D universe"], {**base, "set": "universe", "excl_13g": True},
            "pre-registered", "alpaca_top500", do_log)
    log_row("E13D_broader_no13g", out["tables"]["E-13D broader, no 13G exclusion (sensitivity)"],
            {**base, "set": "broader", "excl_13g": False}, "pre-registered sensitivity", "alpaca_all_px1", do_log)
    return out


def _raw_close_for(instruments: list[str], spans: pd.DataFrame, cal: pd.DatetimeIndex) -> pd.DataFrame:
    raw_dir = CACHE / "bulk_raw"
    out = {}
    for inst in instruments:
        base = inst.split("~")[0]
        p = raw_dir / f"{base}.pkl"
        if not p.exists():
            continue
        r = pd.read_pickle(p)
        r = r[r["volume"] > 0].loc[:DEV_END]
        root = inst if inst in spans.index else "~".join(inst.split("~")[:2])
        if root in spans.index:
            r = r.loc[spans.at[root, "first"]: spans.at[root, "last"]]
        out[inst] = r["close"].reindex(cal)
    return pd.DataFrame(out, index=cal)


# ------------------------------------------------------------------ E-VETO
def flag_instruments(flags: pd.DataFrame, um: pd.DataFrame) -> pd.DataFrame:
    """One row per (flag, universe instrument of that CIK alive at the flag date), incl. predecessor CIKs."""
    rows = []
    by_cik: dict[int, list] = {}
    for inst, r in um.iterrows():
        for k in edgar.cik_history(int(r["cik"])):
            by_cik.setdefault(k, []).append((inst, r["first"], r["last"]))
    for f in flags.itertuples(index=False):
        d = pd.Timestamp(f.accepted_ts).normalize()
        for inst, a, b in by_cik.get(int(f.cik), []):
            if a - pd.Timedelta(days=5) <= d <= b + pd.Timedelta(days=60):
                rows.append({**f._asdict(), "instrument": inst})
    return pd.DataFrame(rows)


def study_veto(res: dict, ud, panels, meta, do_log: bool) -> dict:
    um, inputs = universe_sources(ud, panels)
    flags = res["events"]
    flags = E.clip_events(flags[flags["event_type"].isin(E.RED_FLAGS)])
    fi = flag_instruments(flags, um)
    print(f"[veto] {len(flags)} red flags → {len(fi)} (flag, instrument) rows; "
          f"{fi['event_type'].value_counts().to_dict()}")
    print(pd.crosstab(pd.to_datetime(flags["accepted_ts"]).dt.year, flags["event_type"]).to_string())
    cal = panels.index
    # --- event study of flags on universe names (lockups excluded: their row date is the window start)
    st = fi[fi["event_type"] != "lockup_expiry"].copy()
    st["entry"] = BE.entry_sessions(st["accepted_ts"], cal).to_numpy()
    st = st.dropna(subset=["entry"]).sort_values("accepted_ts").drop_duplicates(["instrument", "event_type", "entry"])
    st = st.drop_duplicates(["cik", "event_type", "entry"]).reset_index(drop=True)
    etf = etf_bars(["IJH", "IWM"], cal)
    bench_o = pd.DataFrame({"SPY": panels.benchmark["open"], "IJH": etf["IJH"]["open"], "IWM": etf["IWM"]["open"]})
    bench_c = pd.DataFrame({"SPY": panels.benchmark["close"], "IJH": etf["IJH"]["close"],
                            "IWM": etf["IWM"]["close"]})
    ranks = meta["ranks"]
    st["rank"] = [BE.rank_at(ranks, i.split("~")[0] if i not in ranks.columns else i, d)
                  for i, d in zip(st["instrument"], st["entry"], strict=True)]
    st["bench"] = st["rank"].map(BE.size_benchmark)
    cars = run_cars(st, panels.open, panels.close, ud.raw_close.loc[:DEV_END], bench_o, bench_c)
    tables = {}
    for k, d in [("all red flags (pooled)", cars), *[(t, cars[cars["event_type"] == t]) for t in E.RED_FLAGS
                                                    if t != "lockup_expiry"]]:
        if len(d) < 3:
            continue
        tables[k] = summarize(d, k)
        print(f"\n=== red flag {k}: {len(d)} events")
        print("vs SPY (net):\n" + fmt_table(tables[k]["spy"]))
        print("vs size ETF (net):\n" + fmt_table(tables[k]["size"]))
    # lockups: CAR from the window start (expiry − 30d), reported separately
    lk = fi[fi["event_type"] == "lockup_expiry"].copy()
    if len(lk):
        lk["entry"] = BE.entry_sessions(lk["accepted_ts"], cal).to_numpy()
        lk = lk.dropna(subset=["entry"]).drop_duplicates(["cik"]).reset_index(drop=True)
        lk["bench"] = "IWM"
        lc = run_cars(lk, panels.open, panels.close, ud.raw_close.loc[:DEV_END], bench_o, bench_c)
        if len(lc) >= 3:
            tables["lockup_expiry (from expiry − 30d)"] = summarize(lc, "lockup")
            print(f"\n=== lockups: {len(lc)}\n" + fmt_table(tables["lockup_expiry (from expiry − 30d)"]["size"]))
    if "all red flags (pooled)" in tables:
        log_row("EVETO_redflag_events", tables["all red flags (pooled)"],
                {"set": "universe", "types": [t for t in E.RED_FLAGS if t != "lockup_expiry"], "bench": "size ETF"},
                "descriptive event study of red flags on top-500 names", "alpaca_top500", do_log)

    # --- A1 with vs without veto
    p = panels
    p.meta = {**p.meta, "calendar": p.index}
    p, _ = apply_delisting_haircut(p, ud.raw_close.loc[: p.index[-1]])
    fund = {"signals": inputs["signals"]}
    win = BE.veto_windows(fi, cal, days=60)
    mask, cells = BE.veto_mask(p.universe, win)
    from dataclasses import replace
    pv = replace(p, universe=mask)
    uni = f"alpaca_top500_mdv60_px5_{ud.info.get('end', '')}+haircut30"
    runs = {}
    for lab, pan in (("A1 baseline", p), ("A1 + red-flag veto", pv)):
        runs[lab] = R.run_dev(QualityCore(), pan, fundamentals=fund, slippage_bps=5.0, max_weight=0.10,
                              kind="exploration", universe=uni, log=do_log,
                              notes=f"E-VETO {lab}; prereg research/prereg/explore_events.md")
    base_w = QualityCore().decision_weights(p, fund)
    veto_w = QualityCore().decision_weights(pv, fund)
    vetoed = (~mask.reindex(base_w.index)) & (p.universe.reindex(base_w.index).fillna(False).astype(bool))
    touched_hold = int(((base_w > 0) & vetoed.reindex(columns=base_w.columns, fill_value=False)).sum().sum())
    changed = int(((base_w > 0) != (veto_w > 0)).sum().sum())
    out = {"tables": tables, "cars": cars, "mask_cells": cells, "touched_holdings": touched_hold,
           "holding_changes": changed, "runs": {}}
    print(f"\n[veto] universe cells masked: {cells}; baseline holdings vetoed at decisions: {touched_hold}; "
          f"(decision, name) holding differences: {changed}")
    for lab, r in runs.items():
        m, bm = r.metrics, r.bench_metrics
        py = R.per_year_metrics(r.equity, r.bench_equity)
        out["runs"][lab] = {"cagr": m.cagr, "sharpe": m.sharpe, "vol": m.volatility, "max_dd": m.max_drawdown,
                            "alpha": m.alpha, "beta": m.beta, "turnover": r.result.annual_turnover,
                            "spy_sharpe": bm.sharpe, "spy_cagr": bm.cagr, "psr": r.psr,
                            "per_year": py["return"].to_dict(), "start": str(r.equity.index[0].date())}
        print(f"{lab}: CAGR {m.cagr:.2%} Sharpe {m.sharpe:.3f} vol {m.volatility:.1%} DD {m.max_drawdown:.1%} "
              f"turnover {r.result.annual_turnover:.2f} | SPY Sharpe {bm.sharpe:.3f}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", default="13d,veto")
    ap.add_argument("--no-log", action="store_true")
    ap.add_argument("--events", default=str(EV / "events_dev.pkl"))
    ap.add_argument("--out", default=str(EV / "results_dev.pkl"))
    a = ap.parse_args()
    res = pd.read_pickle(a.events)
    parts = [res[k] for k in ("events_13d", "events_flags") if k in res]
    res["events"] = E.clip_events(pd.concat(parts, ignore_index=True))
    ud, panels = load_universe_dev()
    meta = alpaca_meta(panels.index)
    out_path = Path(a.out)
    out = pd.read_pickle(out_path) if out_path.exists() else {}
    if "13d" in a.study:
        out["13d"] = study_13d(res, ud, panels, meta, not a.no_log)
    if "veto" in a.study:
        out["veto"] = study_veto(res, ud, panels, meta, not a.no_log)
    pd.to_pickle(out, out_path)
    print(f"saved {out_path}")


if __name__ == "__main__":
    main()
