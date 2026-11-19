"""Rebuild the cached DEV fundamentals panels with today's `edgar.fundamentals_panel` (2026-11 data fix FP1).

    PYTHONPATH=src .venv/bin/python scripts/rebuild_fund_panels.py panels    # recompute both panels (~minutes)
    PYTHONPATH=src .venv/bin/python scripts/rebuild_fund_panels.py signals   # derived signal caches
    PYTHONPATH=src .venv/bin/python scripts/rebuild_fund_panels.py diff      # old vs new, per signal

Why: `data/cache/fundamentals_panel_dev.pkl` (top-500 build) was written on 2026-10-31 17:11, before the
`fundamentals_panel` staleness fix (commit 0a202f25: a value whose period ended > 15 months before the *cutoff*
must be NaN, as `fundamentals_as_of` gives; the old fast path reused the snapshot taken at the last filing date).
`explore/smallmid/fundamentals_panel_dev_v2_2000.pkl` was seeded from it, so its top-500 CIKs carry the same
stale rows. Everything computed from them is rebuilt here:

- `stock_inputs_dev.pkl`: `gross_profitability`, `accruals`, `net_issuance` (SUE and insider are built from
  the raw facts / Form 4s, not the panel: copied unchanged);
- `explore/smallmid/inputs.pkl`: the same three (insider_opp and activist_13d copied unchanged);
- `explore/roni_inputs_dev.pkl`: `roni_fundamental_panels` + GP (insider_net copied unchanged).

Identical spec otherwise: same CIKs, same dates, same CIK map / SIC / financials list (read from the old file's
meta, no network), same price inputs (`load_universe(..., fixes=None)`, as when the caches were built on
2026-10-31, before the `dq1` panels existed). Old files are kept next to the new ones as `<name>.pre_fp1.pkl`
(nothing is deleted); `scripts/rerun_fp1.py` reads them for its `before` runs. DEV only: facts filed
≤ 2022-12-31, panels clipped to DEV. No orders, no network.
"""
from __future__ import annotations

import argparse
import os
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
DEV_END = pd.Timestamp("2022-12-31")
SUFFIX = ".pre_fp1.pkl"
TOP500_FUND = CACHE / "fundamentals_panel_dev.pkl"
TOP500_INPUTS = CACHE / "stock_inputs_dev.pkl"
SM_DIR = CACHE / "explore" / "smallmid"
SM_FUND = SM_DIR / "fundamentals_panel_dev_v2_2000.pkl"
SM_INPUTS = SM_DIR / "inputs.pkl"
RONI_INPUTS = CACHE / "explore" / "roni_inputs_dev.pkl"
PANEL_SIGNALS = ("gross_profitability", "accruals", "net_issuance")


def old_path(p: Path) -> Path:
    return p.with_name(p.name.removesuffix(".pkl") + SUFFIX)


def backup(p: Path) -> Path:
    """Copy `p` to its `.pre_fp1.pkl` name once (never overwritten: the first copy is the original)."""
    o = old_path(p)
    if not o.exists():
        shutil.copy2(p, o)
    return o


def _chunk(args) -> pd.DataFrame:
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


def recompute(old: pd.DataFrame, workers: int = 6) -> pd.DataFrame:
    """Same CIKs and dates as `old`, today's code."""
    dates = pd.DatetimeIndex(sorted(old.index.get_level_values("date").unique()))
    ciks = sorted({int(k) for k in old.index.get_level_values("ticker").unique()})
    chunks = [ciks[i:i + 40] for i in range(0, len(ciks), 40)]
    parts = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, p in enumerate(ex.map(_chunk, [(c, dates) for c in chunks])):
            if len(p):
                parts.append(p)
            if (i + 1) % 20 == 0:
                print(f"  chunk {i + 1}/{len(chunks)}")
    new = pd.concat(parts).sort_index()
    return new[old.columns]


def panel_diff(old: pd.DataFrame, new: pd.DataFrame) -> dict:
    """Rows/cells that differ, and whether every changed row is one the old fast path left stale."""
    idx = old.index.union(new.index)
    o, n = old.reindex(idx), new.reindex(idx)

    def neq(a: pd.Series, b: pd.Series) -> pd.Series:
        both_na = a.isna() & b.isna()
        try:
            same = np.isclose(a.astype(float), b.astype(float), rtol=1e-12, atol=0.0) | both_na
        except (TypeError, ValueError):
            same = (a == b) | both_na
        return ~pd.Series(same, index=a.index)

    cells = pd.DataFrame({c: neq(o[c], n[c]) for c in old.columns if c != "cutoff"})
    rows = cells.any(axis=1)
    cutoff = o["cutoff"]
    oldest = cutoff - pd.Timedelta(days=456)
    stale = pd.Series(False, index=idx)
    for c in [c for c in old.columns if c.endswith("_end")]:
        stale |= o[c].notna() & (pd.to_datetime(o[c]) < oldest)
    return {"rows": int(len(idx)), "rows_changed": int(rows.sum()),
            "tickers_changed": int(rows[rows].index.get_level_values("ticker").nunique()),
            "changed_rows_all_stale": bool((~rows | stale).all() or not (rows & ~stale).any()),
            "changed_not_stale": int((rows & ~stale).sum()), "stale_rows_old": int(stale.sum()),
            "cells_changed_by_col": {c: int(v) for c, v in cells.sum().items() if v},
            "new_nan_where_old_value": {c: int((o[c].notna() & n[c].isna()).sum()) for c in
                                        ("assets", "gross_profitability", "net_income_ttm", "shares_out",
                                         "operating_cash_flow_ttm", "revenue_ttm")}}


def phase_panels() -> None:
    t0 = time.monotonic()
    for p in (TOP500_FUND, SM_FUND):
        o = backup(p)
        old = pd.read_pickle(o)
        print(f"{p.name}: {old.shape}, recomputing ...")
        new = recompute(old)
        d = panel_diff(old, new)
        print(f"  {d}")
        new.to_pickle(p)
        print(f"  saved {p} ({time.monotonic() - t0:.0f}s)")


def _prices(n: int, tag: str):
    from alpha_bot.backtest.research import clip_to_dev
    from alpha_bot.data.universe import load_universe
    ud = load_universe(n, tag=tag, fixes=None)
    panels, _ = clip_to_dev(ud.panels)
    return panels, ud.raw_close.loc[: panels.index[-1]]


def _panel_signals(fund: pd.DataFrame, base: dict, dates: pd.DatetimeIndex, panels, raw_close) -> dict:
    from alpha_bot.data import stock_inputs as si
    cmap = base["meta"]["cik_map"].dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in cmap["cik"].items()}
    financial = set(base["meta"]["financial"])
    return si.fundamental_signal_panels(fund, dates, cik_of, raw_close, panels.close, financial)


def _input_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    from alpha_bot.data.universe import month_end_sessions
    me = month_end_sessions(index)
    return pd.DatetimeIndex(list(pd.date_range("2015-01-31", me[0] - pd.Timedelta(days=1), freq="BME")) + list(me))


def _rebuild_inputs(path: Path, fund_path: Path, n: int, tag: str, check_old: bool = True) -> None:
    o = backup(path)
    base = pd.read_pickle(o)
    panels, raw_close = _prices(n, tag)
    dates = _input_dates(panels.index)
    out = {k: v for k, v in base["signals"].items()}
    if check_old:   # today's code + the OLD panel must reproduce the stored signals (isolates the data swap)
        rep = _panel_signals(pd.read_pickle(old_path(fund_path)), base, dates, panels, raw_close)
        for k in PANEL_SIGNALS:
            a = rep[k].loc[rep[k].index >= base["signals"][k].index[0]].reindex_like(base["signals"][k])
            b = base["signals"][k]
            same = ((a - b).abs().max().max() if a.notna().any().any() else 0.0)
            print(f"  reproduce {path.name}:{k}: NaN pattern equal={bool((a.isna() == b.isna()).all().all())}, "
                  f"max |diff| {same:.3g}")
    new = _panel_signals(pd.read_pickle(fund_path), base, dates, panels, raw_close)
    for k in PANEL_SIGNALS:
        v = new[k]
        v = v.loc[v.index >= base["signals"][k].index[0]]
        out[k] = v.reindex(columns=base["signals"][k].columns)
    meta = {**base["meta"], "rebuilt_fp1": pd.Timestamp.now().isoformat(),
            "rebuilt_fp1_note": "panel signals recomputed from the staleness-fixed fundamentals panel "
                                "(scripts/rebuild_fund_panels.py); other signals copied unchanged"}
    pd.to_pickle({"signals": out, "meta": meta}, path)
    print(f"  saved {path}")


def phase_signals() -> None:
    from alpha_bot.data import stock_inputs as si
    print("stock_inputs_dev.pkl")
    _rebuild_inputs(TOP500_INPUTS, TOP500_FUND, 500, "")
    print("smallmid inputs.pkl")
    _rebuild_inputs(SM_INPUTS, SM_FUND, 2000, "v2_2000")
    print("roni_inputs_dev.pkl")
    o = backup(RONI_INPUTS)
    base = pd.read_pickle(o)
    si_new = pd.read_pickle(TOP500_INPUTS)
    gp = si_new["signals"]["gross_profitability"]
    cik_of = base["meta"]["cik_of"]
    old_gp = base["signals"]["gross_profitability"]
    assert gp.index.equals(old_gp.index), "GP dates differ from the Roni build"
    sig = si.roni_fundamental_panels(pd.read_pickle(TOP500_FUND), gp.index, cik_of)
    rep = si.roni_fundamental_panels(pd.read_pickle(old_path(TOP500_FUND)), gp.index, cik_of)
    for k in rep:
        a, b = rep[k].reindex_like(base["signals"][k]), base["signals"][k]
        print(f"  reproduce roni:{k}: NaN equal={bool((a.isna() == b.isna()).all().all())}, "
              f"max |diff| {float((a - b).abs().max().max()):.3g}")
    out = {**base["signals"], **{k: v.reindex_like(base["signals"][k]) for k, v in sig.items()},
           "gross_profitability": gp.reindex_like(old_gp)}
    pd.to_pickle({"signals": out, "meta": {**base["meta"], "rebuilt_fp1": pd.Timestamp.now().isoformat()}},
                 RONI_INPUTS)
    print(f"  saved {RONI_INPUTS}")


def phase_diff() -> pd.DataFrame:
    rows = []
    for path in (TOP500_INPUTS, SM_INPUTS, RONI_INPUTS):
        a, b = pd.read_pickle(old_path(path))["signals"], pd.read_pickle(path)["signals"]
        for k in b:
            x, y = a[k].reindex_like(b[k]), b[k]
            changed = ~((x.isna() & y.isna()) | np.isclose(x.astype(float).fillna(0), y.astype(float).fillna(0),
                                                           rtol=1e-12, atol=0) & (x.isna() == y.isna()))
            rows.append({"file": path.name, "signal": k, "cells_non_nan_old": int(x.notna().sum().sum()),
                         "cells_non_nan_new": int(y.notna().sum().sum()), "cells_changed": int(changed.sum().sum()),
                         "value_to_nan": int((x.notna() & y.isna()).sum().sum()),
                         "nan_to_value": int((x.isna() & y.notna()).sum().sum()),
                         "instruments_changed": int(changed.any().sum())})
    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["panels", "signals", "diff"])
    a = ap.parse_args()
    {"panels": phase_panels, "signals": phase_signals, "diff": phase_diff}[a.phase]()


if __name__ == "__main__":
    main()
