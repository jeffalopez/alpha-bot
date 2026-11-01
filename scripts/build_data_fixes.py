"""Build the `dq1` data-fixed research universes (research/results/data_fixes_2026-11.md).

  PYTHONPATH=src .venv/bin/python scripts/build_data_fixes.py actions    # Alpaca corporate actions, DEV
  PYTHONPATH=src .venv/bin/python scripts/build_data_fixes.py closeref   # last regular-hours minute closes, DEV
  PYTHONPATH=src .venv/bin/python scripts/build_data_fixes.py yahoo      # Yahoo check of hand-listed spin-offs
  PYTHONPATH=src .venv/bin/python scripts/build_data_fixes.py yahooclose # close candidates + Yahoo confirmations
  PYTHONPATH=src .venv/bin/python scripts/build_data_fixes.py build      # write universe_top{n}{tag}dq1_*.pkl
  PYTHONPATH=src .venv/bin/python scripts/build_data_fixes.py report     # fix tables + remaining extremes

Read-only market-data / corporate-actions / calendar calls only (no orders). Everything is limited to
DEV (2016-01-04 → 2022-12-31): events after 2022 are not fetched or fixed, and no statistics are computed.
Caches are new files (`corporate_actions/actions_dev_dq1.json`, `close_ref_v1/`, `universe_*dq1_*.pkl`);
nothing existing is overwritten or deleted.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd

from alpha_bot.data import panel_fixes as PF

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT = Path("research/results")
ACTIONS = CACHE / "corporate_actions" / f"actions_dev_{PF.FIX_VERSION}.json"
YAHOO_CHECK = CACHE / "corporate_actions" / f"yahoo_known_spinoffs_{PF.FIX_VERSION}.json"
DEV_START, DEV_END = pd.Timestamp("2016-01-04"), PF.FIX_END
# (n, tag) of the research builds to fix
BUILDS = [(500, ""), (500, "v2"), (2000, "v2_2000")]
ETFS = ["SPY", "BIL", "EFA", "IEF", "TLT", "GLD", "DBC", "UPRO", "QQQ", "IWM", "AGG", "EEM", "SHY", "VNQ", "HYG",
        "IYR", "LQD", "MDY", "TIP", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "EWA"]


def _headers() -> dict:
    import dotenv

    from alpha_bot.config import load_settings

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    s = load_settings()
    return {"APCA-API-KEY-ID": s.api_key, "APCA-API-SECRET-KEY": s.secret_key}


def _builds():
    from alpha_bot.data.universe import load_universe

    for n, tag in BUILDS:
        yield n, tag, load_universe(n, tag=tag, fixes=None)


def _base_symbols() -> list[str]:
    syms: set[str] = set()
    for _n, _tag, ud in _builds():
        syms |= {PF.base_symbol(c) for c in ud.raw_close.loc[DEV_START:DEV_END].dropna(how="all", axis=1).columns}
    return sorted(syms)


def phase_actions() -> None:
    syms = sorted(set(_base_symbols()) | {p for p, *_ in PF.KNOWN_SPINOFFS})
    print(f"[actions] {len(syms)} base symbols")
    acts = PF.fetch_actions(_headers(), syms, DEV_START.date(), DEV_END.date())
    ACTIONS.parent.mkdir(parents=True, exist_ok=True)
    tmp = ACTIONS.with_suffix(".tmp")
    tmp.write_text(json.dumps({"fetched": pd.Timestamp.now().isoformat(), "symbols": len(syms), "actions": acts}))
    os.replace(tmp, ACTIONS)
    print(f"[actions] {len(acts)} records → {ACTIONS}", pd.Series([a["type"] for a in acts]).value_counts().to_dict())


def _calendar() -> dict[pd.Timestamp, pd.Timestamp]:
    import requests

    p = CACHE / "corporate_actions" / "calendar_2016_2022.json"
    if p.exists():
        rows = json.loads(p.read_text())
    else:
        r = requests.get("https://paper-api.alpaca.markets/v2/calendar", headers=_headers(),
                         params={"start": "2016-01-01", "end": "2022-12-31"}, timeout=60)
        r.raise_for_status()
        rows = r.json()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rows))
    return PF.session_closes(rows)


def phase_closeref(limit_days: int | None = None, shard: str = "0/1", per_minute: int = 150) -> None:
    closes = _calendar()
    per_day: dict[pd.Timestamp, set[str]] = {}
    for _n, _tag, ud in _builds():
        rc = ud.raw_close.loc[DEV_START:DEV_END]
        for d, row in rc.iterrows():
            per_day.setdefault(d, set()).update(PF.base_symbol(c) for c in row.dropna().index)
    store = PF.CloseRefStore(CACHE, _headers(), per_minute=per_minute)
    k, m = (int(x) for x in shard.split("/"))
    days = [d for i, d in enumerate(sorted(per_day)) if i % m == k and store.load(d) is None]
    if limit_days:
        days = days[:limit_days]
    print(f"[closeref] {len(per_day)} sessions, {len(days)} to fetch")
    t0 = time.monotonic()
    for i, d in enumerate(days):
        if d not in closes:
            print(f"[closeref] {d.date()} not an Alpaca session; skipped")
            continue
        syms = sorted(per_day[d] | set(ETFS))
        f = store.fetch_day(d, closes[d], syms)
        if i % 20 == 0:
            print(f"[closeref] {d.date()} {len(f)}/{len(syms)} refs; {i + 1}/{len(days)} days, "
                  f"{store.requests} requests, {time.monotonic() - t0:.0f}s", flush=True)
    print(f"[closeref] done: {store.requests} requests, {time.monotonic() - t0:.0f}s")


def _combined() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(adjusted close, raw close) on DEV for every instrument of the research builds (same name = same data)."""
    close, raw = {}, {}
    for _n, _tag, ud in _builds():
        c, r = ud.panels.close.loc[DEV_START:DEV_END], ud.raw_close.loc[DEV_START:DEV_END]
        for k in c.columns:
            if k not in close:
                close[k], raw[k] = c[k], r[k] if k in r.columns else c[k] * float("nan")
    return pd.DataFrame(close), pd.DataFrame(raw)


def all_events(actions: list[dict]) -> list[PF.Event]:
    return PF.events_from_actions(actions) + PF.known_events()


def phase_yahoo() -> None:
    """Yahoo's total-return ex-date move for every distribution event whose parent is in a research panel,
    with an identity check (daily-return correlation with Alpaca raw over the 60 sessions before)."""
    import numpy as np

    from alpha_bot.data import longhist

    acts = json.loads(ACTIONS.read_text())["actions"]
    close, raw = _combined()
    cache = longhist._Cache(CACHE / "crosscheck_yahoo", None, False, print)
    out = json.loads(YAHOO_CHECK.read_text()) if YAHOO_CHECK.exists() else {}
    for ev in all_events(acts):
        key = f"{ev.symbol}|{ev.ex_date.date()}"
        if key in out:
            continue
        insts = [c for c in raw.columns if PF.base_symbol(c) == ev.symbol]
        hit = PF._instrument_on(close[insts], ev.symbol, ev.ex_date) if insts else None
        if hit is None:
            out[key] = {"status": "not_in_panels"}
            continue
        inst, d = hit
        try:
            bars, divs = cache._get("yahoo", ev.symbol, lambda s=ev.symbol: longhist.parse_yahoo(
                (cache.dl or longhist.Downloader()).yahoo(s.replace(".", "-"))))
        except Exception as e:  # noqa: BLE001 - not on Yahoo (dead / renamed ticker)
            out[key] = {"status": f"no_yahoo: {type(e).__name__}"}
            continue
        tr = longhist.total_return_bars(bars, divs, DEV_END)["close"]
        if d not in tr.index:
            out[key] = {"status": "no_yahoo_bar"}
            continue
        i = tr.index.get_loc(d)
        yret = float(tr.iloc[i] / tr.iloc[i - 1] - 1)
        a = raw[inst].dropna()
        w = pd.concat([a.pct_change().rename("a"), tr.pct_change().rename("y")], axis=1, join="inner")
        w = w[(w.index < d)].tail(60).dropna()
        corr = float(np.corrcoef(w["a"], w["y"])[0, 1]) if len(w) > 20 else float("nan")
        out[key] = {"status": "ok" if corr > 0.9 else "identity_mismatch", "yahoo_ret": yret, "corr": corr,
                    "instrument": inst, "session": str(d.date())}
        print(key, out[key], flush=True)
    tmp = YAHOO_CHECK.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, indent=1))
    os.replace(tmp, YAHOO_CHECK)


PRIVATE = CACHE / "corporate_actions"                  # rows with price levels stay in the cache


def _spin_close(sym: str, d: pd.Timestamp) -> float | None:
    """A spin-off's raw Alpaca close on session d, from the shared raw-bar cache (read only)."""
    for s in (sym, sym.replace(".", "")):
        p = CACHE / "bulk_raw" / f"{s}.pkl"
        if p.exists():
            b = pd.read_pickle(p)
            b = b[b["volume"] > 0]
            if d in b.index:
                return float(b.at[d, "close"])
    return None


def _refs() -> dict:
    store = PF.CloseRefStore(CACHE)
    days = sorted(pd.Timestamp(p.stem) for p in store.dir.glob("*.pkl"))
    return store.load_all(d for d in days if DEV_START <= d <= DEV_END)


YAHOO_DIRS = (CACHE / "crosscheck_yahoo", CACHE / "longhist", CACHE / "yahoo_dq1")   # read in this order
CANDS = CACHE / "corporate_actions" / f"close_candidates_{PF.FIX_VERSION}.csv"


def _yahoo_closes(symbols) -> dict[str, pd.Series]:
    """{symbol: Yahoo split-adjusted daily close ≤ DEV end} from the Yahoo caches (no download)."""
    out = {}
    for s in symbols:
        for d in YAHOO_DIRS:
            p = d / f"yahoo_{s}.pkl"
            if p.exists():
                bars, _divs = pd.read_pickle(p)["data"]
                c = bars["close"].dropna()
                out[s] = c[(c > 0) & (c.index <= DEV_END)]
                break
    return out


def phase_yahooclose() -> None:
    """Minute-screen close candidates for every build, then Yahoo daily bars for each symbol with a candidate on a
    member day (the second source that confirms a repair). Downloads go to a new cache dir, `yahoo_dq1/`."""
    from alpha_bot.data import longhist
    from alpha_bot.data.universe import load_universe

    refs = _refs()
    rows = []
    for n, tag in BUILDS:
        ud = load_universe(n, tag=tag, fixes=None)
        c = PF.close_repairs(ud.raw_close.loc[:DEV_END], refs)
        u = ud.panels.universe
        c["member"] = [bool(u.at[d, i]) if i in u.columns else False for i, d in zip(c.instrument, c.date, strict=True)]
        rows.append(c.assign(panel=f"top{n}{tag}"))
        print(f"[yahooclose] top{n}{tag}: {len(c)} candidates, {int(c.member.sum())} on member days", flush=True)
    cand = pd.concat(rows, ignore_index=True)
    cand.to_csv(CANDS, index=False)
    syms = sorted({PF.base_symbol(i) for i in cand.loc[cand.member, "instrument"]} | {"SPY"})
    have = _yahoo_closes(syms)
    todo = [s for s in syms if s not in have]
    print(f"[yahooclose] {len(syms)} symbols with member-day candidates; {len(todo)} to download", flush=True)
    cache = longhist._Cache(CACHE / "yahoo_dq1", None, False, lambda m: None)
    failed = []
    for i, s in enumerate(todo):
        try:
            cache._get("yahoo", s, lambda s=s: longhist.parse_yahoo(
                (cache.dl or longhist.Downloader()).yahoo(s.replace(".", "-"))))
        except Exception as e:  # noqa: BLE001 - not on Yahoo (dead / reused ticker): no repair for it
            failed.append(s)
            print(f"[yahooclose] {s}: {type(e).__name__}"[:120], flush=True)
        if i % 50 == 0:
            print(f"[yahooclose] {i + 1}/{len(todo)}", flush=True)
    print(f"[yahooclose] done; {len(failed)} symbols not on Yahoo")


def phase_build() -> None:
    from alpha_bot.data.universe import load_universe

    acts = json.loads(ACTIONS.read_text())["actions"]
    yahoo = json.loads(YAHOO_CHECK.read_text()) if YAHOO_CHECK.exists() else {}
    refs = _refs()
    print(f"[build] {len(refs)} sessions with minute references")
    cand = pd.read_csv(CANDS)
    yclose = _yahoo_closes(sorted({PF.base_symbol(i) for i in cand["instrument"]} | {"SPY"}))
    print(f"[build] Yahoo closes for {len(yclose)} candidate symbols")
    spy_raw = pd.read_pickle(CACHE / "bulk_raw" / "SPY.pkl")
    spy_raw = spy_raw[spy_raw["volume"] > 0]["close"]
    rows = []
    for n, tag in BUILDS:
        ud = load_universe(n, tag=tag, fixes=None)
        out_path = CACHE / f"universe_top{n}{tag}{PF.FIX_VERSION}_{ud.info['end']}.pkl"
        if out_path.exists():
            print(f"[build] {out_path.name} exists; not rebuilt (new fixes need a new FIX_VERSION)")
            continue
        fixed, fixes, audit = PF.fix_universe(ud, acts, refs, _spin_close, yahoo, bench_raw_close=spy_raw,
                                              yahoo_close=yclose)
        tmp = out_path.with_name(f".{out_path.name}.tmp")
        pd.to_pickle(fixed, tmp)
        os.replace(tmp, out_path)
        label = f"top{n}{tag}"
        f = pd.DataFrame([x.as_dict() for x in fixes]).assign(panel=label)
        f.to_csv(PRIVATE / f"fixes_{label}_{PF.FIX_VERSION}.csv", index=False)
        audit.assign(panel=label).to_csv(PRIVATE / f"distribution_audit_{label}_{PF.FIX_VERSION}.csv", index=False)
        rows.append({"panel": label, **f["kind"].value_counts().to_dict()} if len(f) else {"panel": label})
        print(f"[build] wrote {out_path.name}: {f['kind'].value_counts().to_dict() if len(f) else {}}")
    print(pd.DataFrame(rows).to_string())


def _yahoo_tr(sym: str, cache_dir: Path) -> pd.Series | None:
    from alpha_bot.data import longhist

    p = cache_dir / f"yahoo_{sym}.pkl"
    if not p.exists():
        return None
    bars, divs = pd.read_pickle(p)["data"]
    return longhist.total_return_bars(bars, divs, DEV_END)["close"].loc[DEV_START:DEV_END]


def _flags(a: pd.Series, y: pd.Series) -> dict:
    from alpha_bot.data.crosscheck import cagr, return_divergences

    a = a.dropna().loc[DEV_START:DEV_END]
    common = a.index.intersection(y.index)
    rd = return_divergences(a, y)
    return {"days": len(common), "return_flags": len(rd),
            "max_abs_diff_bp": float(rd["diff"].abs().max() * 1e4) if len(rd) else 0.0,
            "cagr_diff_bp": (cagr(a.reindex(common)) - cagr(y.reindex(common))) * 1e4}


def _extremes(ud) -> pd.DataFrame:
    c = ud.panels.close.loc[DEV_START:DEV_END]
    m = ud.panels.universe.loc[DEV_START:DEV_END].reindex(columns=c.columns, fill_value=False)
    r = c.pct_change(fill_method=None)
    big = r.where(((r < -0.25) | (r > 0.4)) & m).stack().dropna()
    return pd.DataFrame({"instrument": big.index.get_level_values(1), "date": big.index.get_level_values(0),
                         "adj_ret": big.to_numpy()})


def phase_report() -> None:
    """Summary tables for research/results/data_fixes_2026-11.md (returns, gaps and counts only; rows with price
    levels stay in the cache)."""
    from alpha_bot.data.corporate_actions import repair_unadjusted_splits
    from alpha_bot.data.universe import load_universe

    summary, extremes, xc = [], [], []
    audits, hand, closes = [], [], []
    sample = sorted(p.stem.removeprefix("yahoo_") for p in (CACHE / "crosscheck_yahoo").glob("yahoo_*.pkl"))
    done_xc: set[str] = set()
    for n, tag in BUILDS:
        label = f"top{n}{tag}"
        before, after = load_universe(n, tag=tag, fixes=None), load_universe(n, tag=tag, fixes=PF.FIX_VERSION)
        f = pd.read_csv(PRIVATE / f"fixes_{label}_{PF.FIX_VERSION}.csv")
        u = after.panels.universe
        f["member_that_day"] = [bool(u.at[pd.Timestamp(d), i]) if i in u.columns else False
                                for i, d in zip(f.instrument, f.date, strict=True)]
        row = {"panel": label, "instruments_before": before.panels.close.shape[1],
               "instruments_after": after.panels.close.shape[1]}
        for k, g in f.groupby("kind"):
            row[k] = len(g)
            row[f"{k}_member_days"] = int(g["member_that_day"].sum())
        summary.append(row)
        a = pd.read_csv(PRIVATE / f"distribution_audit_{label}_{PF.FIX_VERSION}.csv")
        audits.append(a.drop(columns=["spin_close"]).assign(panel=label))
        hand.append(f[f.kind == "handoff"][["panel", "instrument", "date", "before", "detail", "member_that_day"]])
        cl = f[f.kind == "close"][["panel", "instrument", "date", "before", "member_that_day"]]
        closes.append(cl.rename(columns={"before": "daily_close_vs_ref"}))
        eb, ea = _extremes(before), _extremes(after)
        eb["panel"], ea["panel"] = label, label
        key = ["instrument", "date"]
        gone = eb.merge(ea[key], on=key, how="left", indicator=True)
        extremes.append({"panel": label, "member_extreme_days_before": len(eb), "after": len(ea),
                         "removed": int((gone["_merge"] == "left_only").sum()),
                         "removed_list": "; ".join(f"{r.instrument} {r.date.date()} {r.adj_ret:+.1%}" for r in
                                                   gone[gone["_merge"] == "left_only"].itertuples())})
        # Yahoo cross-check sample, before vs after (top500v2 first, as data_crosscheck.py)
        if tag in ("v2", "v2_2000"):
            for s in sample:
                if s in done_xc or s not in before.panels.close.columns:
                    continue
                if before.panels.close[s].loc[DEV_START:DEV_END].notna().sum() <= 20:
                    continue
                y = _yahoo_tr(s, CACHE / "crosscheck_yahoo")
                if y is None or y.empty:
                    continue
                done_xc.add(s)
                fb, fa = _flags(before.panels.close[s], y), _flags(after.panels.close[s], y)
                xc.append({"symbol": s, "panel": label, **{f"before_{k}": v for k, v in fb.items()},
                           **{f"after_{k}": v for k, v in fa.items() if k != "days"}})
        del before, after
    # ETFs through fix_bars (Alpaca bulk caches vs Yahoo longhist)
    acts = json.loads(ACTIONS.read_text())["actions"]
    refs = _refs()
    etf = []
    for s in ("SPY", "EWA", "GLD", "UPRO", "XLF", "EFA", "IWM", "QQQ", "TLT", "IEF", "BIL"):
        adj, raw = pd.read_pickle(CACHE / "bulk_all" / f"{s}.pkl"), pd.read_pickle(CACHE / "bulk_raw" / f"{s}.pkl")
        adj, raw = adj.loc[DEV_START:DEV_END], raw.loc[DEV_START:DEV_END]
        y = _yahoo_tr(s, CACHE / "longhist")
        if y is None:
            continue
        yret = {}
        for p_, d_, _s, r_ in PF.KNOWN_SPINOFFS:
            if p_ == s and r_ is None and pd.Timestamp(d_) in y.index:
                i = y.index.get_loc(pd.Timestamp(d_))
                yret[d_] = float(y.iloc[i] / y.iloc[i - 1] - 1)
        adj_r, _ = repair_unadjusted_splits(adj[adj.volume > 0], raw, symbol=s)
        fixed, fx = PF.fix_bars(s, adj_r, raw, acts, refs, _spin_close, yret,
                                yahoo_close=_yahoo_closes([s]).get(s))
        fb, fa = _flags(adj_r["close"], y), _flags(fixed["close"], y)
        etf.append({"symbol": s, **{f"before_{k}": v for k, v in fb.items()},
                    **{f"after_{k}": v for k, v in fa.items() if k != "days"},
                    "close_repairs": sum(x.kind == "close" for x in fx),
                    "distribution_fixes": "; ".join(f"{x.date} {x.kind} {x.before:+.1%}→{x.after:+.1%}"
                                                    for x in fx if x.kind in ("spin_off", "stock_dividend"))})
    tables = {"summary": pd.DataFrame(summary), "extremes": pd.DataFrame(extremes),
              "distributions": pd.concat(audits, ignore_index=True), "handoffs": pd.concat(hand, ignore_index=True),
              "close_repairs": pd.concat(closes, ignore_index=True), "crosscheck_stocks": pd.DataFrame(xc),
              "crosscheck_etfs": pd.DataFrame(etf)}
    for k, t in tables.items():
        t.to_csv(OUT / f"data_fixes_2026-11_{k}.csv", index=False, float_format="%.6g")
    for k in ("summary", "extremes", "crosscheck_etfs"):
        print(k, "\n", tables[k].to_string(), "\n")
    x = tables["crosscheck_stocks"]
    if len(x):
        print("stock sample:", len(x), "names; return flags before", int(x.before_return_flags.sum()), "after",
              int(x.after_return_flags.sum()), "; |CAGR diff| > 10 bp/yr before",
              int((x.before_cagr_diff_bp.abs() > 10).sum()), "after", int((x.after_cagr_diff_bp.abs() > 10).sum()))
    d = tables["distributions"].drop_duplicates(["instrument", "date", "kind"])
    print(d[["instrument", "date", "kind", "source", "adj_ret", "raw_ret", "target", "yahoo_ret", "decision",
             "note"]].to_string())
    print(tables["handoffs"].to_string())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["actions", "closeref", "yahoo", "yahooclose", "build", "report"])
    ap.add_argument("--limit-days", type=int, default=None)
    ap.add_argument("--shard", default="0/1", help="closeref: k/m, fetch every m-th session from k")
    ap.add_argument("--per-minute", type=int, default=150)
    a = ap.parse_args(argv)
    if a.phase == "actions":
        phase_actions()
    elif a.phase == "closeref":
        phase_closeref(a.limit_days, a.shard, a.per_minute)
    elif a.phase == "yahoo":
        phase_yahoo()
    elif a.phase == "yahooclose":
        phase_yahooclose()
    elif a.phase == "build":
        phase_build()
    elif a.phase == "report":
        phase_report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
