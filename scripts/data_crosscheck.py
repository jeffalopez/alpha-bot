"""Cross-source data audit: Alpaca SIP adjusted daily closes vs Yahoo (research/results/data_crosscheck_2026-11.md).

  PYTHONPATH=src .venv/bin/python scripts/data_crosscheck.py dev  [--fetch] [--stocks N]
  PYTHONPATH=src .venv/bin/python scripts/data_crosscheck.py live [--sessions 30]
  PYTHONPATH=src .venv/bin/python scripts/data_crosscheck.py scan    # whole research panels, DEV

`dev`: every ETF a slot, virtual test or research round trades or signals on, plus a sample of stocks
(the top names of the research top-500 panel by DEV dollar-volume rank and random draws from today's
live top-500 and rank 501-2000 universes), 2016-01-04 → 2022-12-31 only. Alpaca side = what research
read: `bulk_all` adjusted bars after our split repair for ETFs, and the research universe panel's
close (after `reconcile_adjusted`) for stocks. Yahoo side = `longhist.total_return_bars` (Yahoo
split-adjusted close + dividends, clipped at 2022-12-31). `--fetch` downloads missing Alpaca DEV bars
(read-only market data) into the shared bulk cache.

`live`: the same symbols over the last N sessions (data-quality check only; not research data):
fresh Alpaca adjusted bars vs Yahoo's chart API (close + adjclose), via `crosscheck.window_check`.

Outputs: research/results/data_crosscheck_2026-11_{dev_summary,dev_distributions,scan_*}.csv (returns and yields
only); rows with price levels (dev flags, live rows) go to ~/alpha-bot/data/cache/crosscheck_results/ (gitignored,
Yahoo data is never committed). Read-only; no orders.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

import pandas as pd

from alpha_bot.data import longhist
from alpha_bot.data.crosscheck import YahooRecent, summarize_rows, symbol_report, window_check, yahoo_yields

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
YAHOO_STOCK_CACHE = CACHE / "crosscheck_yahoo"          # longhist-format cache for stock symbols
OUT = Path("research/results")
# Price-level rows (Yahoo closes) stay in the gitignored cache: Yahoo data is for personal research, never committed.
PRIVATE = CACHE / "crosscheck_results"
DEV_START, DEV_END = pd.Timestamp("2016-01-04"), pd.Timestamp("2022-12-31")

SLOT_ETFS = ["SPY", "BIL", "EFA", "IEF", "TLT", "GLD", "DBC", "UPRO", "EFO", "TYD", "TMF", "UGL", "QQQ", "IWM"]
RESEARCH_ETFS = ["AGG", "EEM", "SHY", "VNQ", "HYG", "IYR", "LQD", "MDY", "SLV", "TIP", "UUP", "FXI", "EWZ",
                 "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY",
                 "EWJ", "EWG", "EWU", "EWC", "EWA", "EWL", "EWQ", "EWN", "EWD"]


def _settings():
    import dotenv

    from alpha_bot.config import load_settings

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    return load_settings()


def _bulk(fetch: bool):
    from alpha_bot.data.bulk import BulkBars

    return BulkBars(_settings() if fetch else _NoKeys(), cache_dir=CACHE, log=print)


class _NoKeys:
    api_key = secret_key = ""


def _cached(adjustment: str, sym: str) -> pd.DataFrame | None:
    p = CACHE / f"bulk_{adjustment}" / f"{sym}.pkl"
    return pd.read_pickle(p) if p.exists() else None


def alpaca_dev(symbols: list[str], fetch: bool) -> dict[str, dict[str, pd.DataFrame]]:
    """symbol → {all, raw, split} DEV bars (volume > 0). `all` is split-repaired as research reads it."""
    from alpha_bot.data.bulk import clean_bars

    out: dict[str, dict[str, pd.DataFrame]] = {s: {} for s in symbols}
    bb = _bulk(fetch) if fetch else None
    for adj in ("all", "raw", "split"):
        if bb is not None:
            got = bb.fetch(symbols, DEV_START.date(), DEV_END.date(), adjustment=adj)
        else:
            got = {}
            for s in symbols:
                df = _cached(adj, s)
                if df is not None and adj == "all":
                    df = _offline_repair(s, df)      # same split repair BulkBars applies on read
                got[s] = df
        for s in symbols:
            df = got.get(s)
            if df is not None and len(df):
                out[s][adj] = clean_bars(df).loc[DEV_START:DEV_END]
    return out


def _offline_repair(sym: str, df: pd.DataFrame) -> pd.DataFrame:
    from alpha_bot.data.corporate_actions import repair_unadjusted_splits, split_candidates

    if not split_candidates(df):
        return df
    raw = _cached("raw", sym)
    splits = json.loads((CACHE / "bulk_all" / "splits.json").read_text()).get(sym, {}).get("splits", []) \
        if (CACHE / "bulk_all" / "splits.json").exists() else []
    sp = pd.DataFrame([{"symbol": sym, "ex_date": pd.Timestamp(e), "multiplier": m} for e, m in splits],
                      columns=["symbol", "ex_date", "multiplier"])
    fixed, _ = repair_unadjusted_splits(df, raw, symbol=sym, splits=sp, log=print)
    return fixed


def yahoo_dev(symbols: list[str], cache_dir: Path | None = None
              ) -> dict[str, tuple[pd.DataFrame, pd.Series, pd.DataFrame]]:
    """symbol → (split-adjusted bars, dividends, total-return bars ≤ DEV end) from longhist's cache format."""
    cache = longhist._Cache(cache_dir, None, False, print)
    out = {}
    for s in symbols:
        try:
            bars, divs = cache._get("yahoo", s, lambda s=s: longhist.parse_yahoo(
                (cache.dl or longhist.Downloader()).yahoo(s.replace(".", "-"))))
        except Exception as e:  # noqa: BLE001 - missing on Yahoo (delisted, renamed): reported, not fatal
            print(f"[yahoo] {s}: {type(e).__name__}: {e}"[:200])
            continue
        tr = longhist.total_return_bars(bars, divs, DEV_END)
        out[s] = (bars.loc[:DEV_END], divs.loc[:DEV_END], tr)
    return out


def stock_sample(n_top: int, n_live: int, n_band: int, seed: int = 0) -> tuple[list[str], dict[str, str]]:
    """Top research names (highest median DEV dollar volume, members > 95% of DEV) + random live-universe names."""
    ud = pd.read_pickle(CACHE / "universe_top500v2_2026-10-30.pkl")
    mem = ud.membership.loc[DEV_START:DEV_END]
    full = mem.columns[mem.mean() > 0.95]
    raw = ud.raw_close.loc[DEV_START:DEV_END]
    vol = ud.panels.volume.loc[DEV_START:DEV_END]
    dv = (raw * vol).reindex(columns=[c for c in full if c in raw.columns]).median()
    top = dv.sort_values(ascending=False).index[:n_top].tolist()
    live500 = json.loads((CACHE / "live" / "universe_top500_2026-10-30.json").read_text())
    band = json.loads((CACHE / "live" / "universe_ranks501-2000_2026-10-30.json").read_text())
    rng = random.Random(seed)
    l1 = rng.sample(sorted(set(live500) - set(top)), n_live)
    l2 = rng.sample(sorted(band), n_band)
    tag = {**{s: "research_top" for s in top}, **{s: "live_top500" for s in l1}, **{s: "live_501_2000" for s in l2}}
    return list(tag), tag


def research_stock_closes(symbols: list[str]) -> dict[str, pd.Series]:
    """DEV closes of each symbol as the research panels hold them (top500v2, else top2000v2)."""
    out: dict[str, pd.Series] = {}
    for f in ("universe_top500v2_2026-10-30.pkl", "universe_top2000v2_2000_2026-10-30.pkl"):
        need = [s for s in symbols if s not in out]
        if not need:
            break
        ud = pd.read_pickle(CACHE / f)
        close = ud.panels.close.loc[DEV_START:DEV_END]
        for s in need:
            if s in close.columns and close[s].notna().sum() > 20:
                out[s] = close[s].dropna()
        del ud
    return out


def run_dev(fetch: bool, n_top: int, n_live: int, n_band: int) -> None:
    etfs = SLOT_ETFS + RESEARCH_ETFS
    stocks, tag = stock_sample(n_top, n_live, n_band)
    al = alpaca_dev(etfs + stocks, fetch)
    yh = yahoo_dev(etfs) | yahoo_dev(stocks, YAHOO_STOCK_CACHE)
    rs = research_stock_closes(stocks)
    summaries, flags, dists = [], [], []
    for s in etfs + stocks:
        group = "etf_slot" if s in SLOT_ETFS else "etf_research" if s in RESEARCH_ETFS else tag[s]
        a = al.get(s, {})
        a_close = (a["all"]["close"] if "all" in a else None) if group.startswith("etf") else rs.get(s)
        if a_close is None or s not in yh:
            summaries.append({"symbol": s, "group": group,
                              "status": "no_alpaca" if a_close is None else "no_yahoo"})
            continue
        ybars, ydivs, ytr = yh[s]
        split_dates = list(a["raw"].index[(a["raw"]["close"].pct_change().abs() > 0.4)]) if "raw" in a else []
        level = a["split"]["close"] if "split" in a else (a["raw"]["close"] if "raw" in a else None)
        rep = symbol_report(s, a_close, ytr["close"], a_level=level,
                            y_level=ybars["close"], a_raw=a.get("raw"), a_adj_bars=a.get("all"),
                            y_yields=yahoo_yields(ybars, ydivs), split_dates=split_dates,
                            start=DEV_START, end=DEV_END)
        summaries.append({"group": group, **rep.summary, "level_basis": "split" if "split" in a else
                          "raw" if "raw" in a else "adjusted"})
        f = rep.flags.reset_index()
        f.insert(0, "symbol", s)
        flags.append(f)
        dists += [{**e, "group": group} for e in rep.distributions]
    OUT.mkdir(parents=True, exist_ok=True)
    sm = pd.DataFrame(summaries)
    sm["causes"] = sm["causes"].map(lambda c: json.dumps(c) if isinstance(c, dict) else "")
    sm.to_csv(OUT / "data_crosscheck_2026-11_dev_summary.csv", index=False, float_format="%.6g")
    fl = pd.concat(flags, ignore_index=True) if flags else pd.DataFrame()
    PRIVATE.mkdir(parents=True, exist_ok=True)
    fl.to_csv(PRIVATE / "data_crosscheck_2026-11_dev_flags.csv", index=False, float_format="%.6g")
    pd.DataFrame(dists).to_csv(OUT / "data_crosscheck_2026-11_dev_distributions.csv", index=False)
    pd.set_option("display.width", 250)
    print(sm.drop(columns=["causes"]).to_string())
    print(f"\n{len(fl)} flag rows; {len(dists)} distribution events")


def run_live(sessions: int, n_top: int, n_live: int, n_band: int) -> None:
    from alpha_bot.data.bulk import BulkBars, clean_bars, default_end

    stocks, _ = stock_sample(n_top, n_live, n_band)
    syms = SLOT_ETFS + RESEARCH_ETFS + stocks
    end = default_end()
    with tempfile.TemporaryDirectory(prefix="xcheck_") as tmp:
        bb = BulkBars(_settings(), cache_dir=tmp, log=None)
        got = bb.fetch(syms, end - timedelta(days=int(sessions * 1.6) + 10), end, adjustment="all")
    al = {s: clean_bars(df) for s, df in got.items() if len(df)}
    yh, err = YahooRecent(workers=6).fetch(syms, range_="3mo", budget_s=600)
    days = sorted(set().union(*(df.index for df in al.values())))[-sessions:]
    rows = window_check(al, yh, days)
    for r in rows:
        if r["status"] == "no_yahoo":
            r["note"] = err.get(r["symbol"], r["note"])
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    df.to_csv(PRIVATE / "data_crosscheck_2026-11_live_rows.csv", index=False, float_format="%.6g")
    print(json.dumps(summarize_rows(rows), indent=1, default=str))
    bad = df[df.status != "ok"]
    print(bad.to_string() if len(bad) < 200 else bad.groupby(["symbol", "status"]).size().to_string())


PANELS = {"top500v2": "universe_top500v2_2026-10-30.pkl", "top500": "universe_top500_2026-10-30.pkl",
          "top2000v2": "universe_top2000v2_2000_2026-10-30.pkl"}


def _spin_offs(symbols: list[str]) -> pd.DataFrame:
    """Alpaca corporate-actions spin-off and stock-dividend records (feed covers ~mid-2018 onward)."""
    import requests

    s = _settings()
    h = {"APCA-API-KEY-ID": s.api_key, "APCA-API-SECRET-KEY": s.secret_key}
    rows = []
    syms = sorted({x.split("~")[0] for x in symbols})
    for i in range(0, len(syms), 50):
        token = None
        while True:
            p = {"symbols": ",".join(syms[i:i + 50]), "types": "spin_off,stock_dividend",
                 "start": DEV_START.date().isoformat(), "end": DEV_END.date().isoformat(), "limit": 1000}
            if token:
                p["page_token"] = token
            r = requests.get("https://data.alpaca.markets/v1/corporate-actions", headers=h, params=p, timeout=60)
            r.raise_for_status()
            j = r.json()
            ca = j.get("corporate_actions") or {}
            for x in ca.get("spin_offs") or []:
                rows.append({"type": "spin_off", "symbol": x.get("source_symbol"), "ex_date": x.get("ex_date"),
                             "new_symbol": x.get("new_symbol"),
                             "rate": (x.get("new_rate") or 0) / (x.get("source_rate") or 1)})
            for x in ca.get("stock_dividends") or []:
                rows.append({"type": "stock_dividend", "symbol": x.get("symbol"), "ex_date": x.get("ex_date"),
                             "new_symbol": "", "rate": x.get("rate")})
            token = j.get("next_page_token")
            if not token:
                break
    return pd.DataFrame(rows, columns=["type", "symbol", "ex_date", "new_symbol", "rate"])


def run_scan(spinoffs: bool = True) -> None:
    """Whole research panels (DEV): (1) extreme one-day moves left in the adjusted closes; (2) every Alpaca
    spin-off / stock-dividend record for a panel member, with the adjusted and raw moves on the ex-date (a
    spin-off the adjusted series ignored shows the same drop in both)."""
    ext, spins = [], []
    seen: set[str] = set()
    for tag, f in PANELS.items():
        ud = pd.read_pickle(CACHE / f)
        c = ud.panels.close.loc[DEV_START:DEV_END]
        raw = ud.raw_close.loc[DEV_START:DEV_END]
        mem = ud.panels.universe.loc[DEV_START:DEV_END] if ud.panels.universe is not None else c.notna()
        r = c.pct_change(fill_method=None)
        rr = raw.pct_change(fill_method=None)
        big = r.where((r < -0.25) | (r > 0.4)).stack().dropna()
        for (d, s), v in big.items():
            ext.append({"panel": tag, "symbol": s, "date": str(d.date()), "adj_ret": v,
                        "raw_ret": rr.at[d, s] if s in rr.columns else None,
                        "member_that_day": bool(mem.at[d, s]) if s in mem.columns else None})
        syms = [s for s in c.columns if mem[s].any() and s not in seen] if tag != "top500" and spinoffs else []
        if syms:
            sp = _spin_offs(syms)
            for x in sp.itertuples():
                d = pd.Timestamp(x.ex_date)
                if x.symbol not in c.columns or d not in c.index:
                    continue
                spins.append({"panel": tag, "type": x.type, "symbol": x.symbol, "ex_date": x.ex_date,
                              "new_symbol": x.new_symbol, "rate": x.rate, "adj_ret": r.at[d, x.symbol],
                              "raw_ret": rr.at[d, x.symbol] if x.symbol in rr.columns else None,
                              "member_days_in_dev": int(mem[x.symbol].sum())})
            seen |= set(syms)
        del ud
    e = pd.DataFrame(ext)
    s = pd.DataFrame(spins)
    if len(s):
        s["adjusted"] = (s["adj_ret"] - s["raw_ret"]).abs() > 0.002
    e.to_csv(OUT / "data_crosscheck_2026-11_scan_extreme.csv", index=False, float_format="%.6g")
    if spinoffs:
        s.drop_duplicates(["symbol", "ex_date", "type"]).to_csv(OUT / "data_crosscheck_2026-11_scan_spinoffs.csv",
                                                                index=False, float_format="%.6g")
    print(f"{len(e)} extreme panel-days ({e.drop_duplicates(['symbol', 'date']).shape[0]} symbol-days); "
          f"{len(s)} corporate-action records")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["dev", "live", "scan"])
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--no-spinoffs", action="store_true", help="scan: skip the corporate-actions part")
    p.add_argument("--sessions", type=int, default=30)
    p.add_argument("--top", type=int, default=60)
    p.add_argument("--live500", type=int, default=40)
    p.add_argument("--band", type=int, default=50)
    a = p.parse_args(argv)
    if a.mode == "dev":
        run_dev(a.fetch, a.top, a.live500, a.band)
    elif a.mode == "scan":
        run_scan(spinoffs=not a.no_spinoffs)
    else:
        run_live(a.sessions, a.top, a.live500, a.band)
    return 0


if __name__ == "__main__":
    sys.exit(main())
