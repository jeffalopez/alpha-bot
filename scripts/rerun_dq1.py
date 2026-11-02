"""P9 follow-up (2026-11): re-run an existing research script's registry rows on the `dq1` data-fixed data
(research/results/data_fixes_followup_2026-11.md; fixes in `data/panel_fixes.py`).

    PYTHONPATH=src .venv/bin/python scripts/rerun_dq1.py --tag NAME [--before] -- scripts/X.py [script args]
    PYTHONPATH=src .venv/bin/python scripts/rerun_dq1.py --compare NAME     # before vs after vs registry
    PYTHONPATH=src .venv/bin/python scripts/rerun_dq1.py --merge NAME       # append NAME's rows to trials.csv
    PYTHONPATH=src .venv/bin/python scripts/rerun_dq1.py --b1-bound         # B1 late-print sizing (not logged)
    PYTHONPATH=src .venv/bin/python scripts/rerun_dq1.py --bands-check      # slots 2/3/6 bands: orig vs dq1

The wrapped script runs unchanged (same code, same arguments as the run that logged the original rows). Only the
data and the logging are swapped, before the script is imported:

- **before** (`--before`): `universe.load_universe` defaults to `fixes=None` (the panels as downloaded) and
  `BulkBars` is untouched. Nothing is logged: each row the script would log is recorded with the returns hash
  its original spec gives, so `--compare` can show it reproduces the registered row (same hash = identical
  daily returns, same spec);
- **after** (default): `load_universe` defaults to `fixes="dq1"`, and `BulkBars.fetch(adjustment="all")` gets
  `fix_bars`' corrections for the ETF legs in `ETF_FIX` (late-print closes, XLF/XLRE). Rows on Alpaca data
  (`universe` names Alpaca or SPY+BIL) are written to a private registry `<OUT>/<tag>_registry.csv` as
  `kind="rerun"` (not trials; N unchanged), universe `...+dq1`, original kind in the notes; their returns go
  to the shared returns cache. Rows on other data (Yahoo longhist, French, FRED) are recorded as skipped.
  `--merge` appends the private registry to research/trials.csv (one writer, after the runs).

Never touches 2023+ (`run_dev`/`clip_to_dev` stop at DEV) and places no orders. Output files of the wrapped
script are its own business: pass it an `--out` in the scratch area where it has one.
"""
from __future__ import annotations

import argparse
import json
import os
import runpy
import shutil
import sys
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.data import panel_fixes as PF  # noqa: E402

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT = CACHE / "explore" / "data_fixes_dq1_followup"
ETF_FIX = ("SPY", "BIL")
ALPACA_MARKERS = ("alpaca", "SPY+BIL")
META: dict = {"load_universe": [], "etf_fixed": []}   # what the wrapped script actually loaded


def is_alpaca(universe: str) -> bool:
    return any(m in str(universe) for m in ALPACA_MARKERS)


# ===================================================================== ETF legs through fix_bars
def etf_fix(symbol: str) -> tuple[pd.DataFrame, list[dict]]:
    """(price multipliers dates × open/high/low/close, fixes) that turn Alpaca's split-repaired adjusted bars
    of `symbol` into `fix_bars`' corrected ones (DEV only; 1.0 where nothing changed). Cached in OUT."""
    path = OUT / f"etf_fix_{symbol}_{PF.FIX_VERSION}.pkl"
    if path.exists():
        return pd.read_pickle(path)
    import build_data_fixes as BDF

    from alpha_bot.data.corporate_actions import repair_unadjusted_splits

    adj = pd.read_pickle(CACHE / "bulk_all" / f"{symbol}.pkl").loc[BDF.DEV_START:BDF.DEV_END]
    raw = pd.read_pickle(CACHE / "bulk_raw" / f"{symbol}.pkl").loc[BDF.DEV_START:BDF.DEV_END]
    adj_r, _ = repair_unadjusted_splits(adj[adj.volume > 0], raw, symbol=symbol)
    acts = json.loads(BDF.ACTIONS.read_text())["actions"]
    store = PF.CloseRefStore(CACHE)
    days = [d for d in adj_r.index if store.path(d).exists()]
    refs = store.load_all(days)
    yret = {}
    y = BDF._yahoo_tr(symbol, CACHE / "longhist")
    for p_, d_, _s, r_ in PF.KNOWN_SPINOFFS:
        if p_ == symbol and r_ is None and y is not None and pd.Timestamp(d_) in y.index:
            i = y.index.get_loc(pd.Timestamp(d_))
            yret[d_] = float(y.iloc[i] / y.iloc[i - 1] - 1)
    fixed, fx = PF.fix_bars(symbol, adj_r, raw, acts, refs, BDF._spin_close, yret,
                            yahoo_close=BDF._yahoo_closes([symbol]).get(symbol))
    cols = [c for c in PF.PRICE_COLS if c in fixed.columns]
    mult = (fixed[cols] / adj_r[cols].reindex(fixed.index)).fillna(1.0)
    out = (mult, [f.as_dict() for f in fx])
    OUT.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(out, path)
    return out


def apply_etf_fix(symbol: str, bars: pd.DataFrame) -> pd.DataFrame:
    if bars is None or bars.empty:
        return bars
    mult, _ = etf_fix(symbol)
    out = bars.copy()
    for c in mult.columns:
        if c in out.columns:
            out[c] = out[c] * mult[c].reindex(out.index).fillna(1.0)
    return out


# ===================================================================== patches
@contextmanager
def _returns_dir(path: Path):
    """Point `validation.returns_dir` at `path` for one save; the previous setting is restored."""
    old = os.environ.get("ALPHA_BOT_RETURNS_DIR")
    os.environ["ALPHA_BOT_RETURNS_DIR"] = str(path)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("ALPHA_BOT_RETURNS_DIR", None)
        else:
            os.environ["ALPHA_BOT_RETURNS_DIR"] = old


def install(tag: str, before: bool) -> list[dict]:
    from alpha_bot.data import bulk as BULK
    from alpha_bot.data import universe as U

    rows: list[dict] = []
    reg = OUT / f"{tag}_registry.csv"
    orig_lu = U.load_universe

    @wraps(orig_lu)
    def load_universe(*a, fixes=None if before else PF.FIX_VERSION, **k):
        META["load_universe"].append({"args": [str(x) for x in a], "kw": {kk: str(v) for kk, v in k.items()},
                                      "fixes": fixes})
        return orig_lu(*a, fixes=fixes, **k)

    U.load_universe = load_universe

    if not before:
        orig_fetch = BULK.BulkBars.fetch

        @wraps(orig_fetch)
        def fetch(self, symbols, start, end, adjustment="all", *a, **k):
            out = orig_fetch(self, symbols, start, end, adjustment, *a, **k)
            if adjustment == "all":
                for s in ETF_FIX:
                    if s in out:
                        out[s] = apply_etf_fix(s, out[s])
                        META["etf_fixed"].append(s)
            return out

        BULK.BulkBars.fetch = fetch

    orig_log = R.log_trial

    def log_trial(row: dict, path=None, returns=None) -> dict:
        row = {"timestamp": pd.Timestamp.now("UTC").isoformat(timespec="seconds"), "git_sha": R.git_sha(), **row}
        if isinstance(row.get("params"), dict):
            row["params"] = json.dumps(row["params"], sort_keys=True, default=str)
        rec = {k: row.get(k) for k in ("strategy", "params", "kind", "period_start", "period_end", "n_obs", "sharpe",
                                       "sharpe_excess", "cagr", "max_drawdown", "bench_sharpe", "annual_turnover",
                                       "slippage_bps", "universe", "notes")}
        if before:   # the hash the ORIGINAL spec gives: equal to the registered one iff the returns are identical
            if returns is not None:
                with _returns_dir(OUT / "before_returns"):
                    rec["returns_hash"] = V.save_returns(returns, row)
            rec["logged"] = False
            rows.append(rec)
            return {**row, "returns_hash": rec.get("returns_hash")}
        if not is_alpaca(row.get("universe", "")):
            rec["logged"] = False
            rec["skipped"] = "not Alpaca data (unaffected by dq1)"
            rows.append(rec)
            return row
        if returns is not None:   # the original-kind hash too, for matching to the registered row
            with _returns_dir(OUT / "before_returns"):
                rec["orig_spec_hash"] = V.save_returns(returns, row)
        orig_kind = row.get("kind", "")
        row = {**row, "kind": "rerun", "universe": f"{row.get('universe', '')}+{PF.FIX_VERSION}",
               "notes": f"P9 follow-up {PF.FIX_VERSION} rerun (identical spec, original kind={orig_kind}; "
                        f"research/results/data_fixes_followup_2026-11.md); not a trial | {row.get('notes', '')}"}
        with _returns_dir(V.DEFAULT_RETURNS_DIR):   # the shared cache, though the rows go to a private registry
            out = orig_log(row, reg, returns=returns)
        rec.update({"logged": True, "returns_hash": out.get("returns_hash"), "orig_kind": orig_kind})
        rows.append(rec)
        return out

    R.log_trial = log_trial
    return rows


# ===================================================================== compare / merge
def _key(r: dict) -> tuple:
    p = r.get("params")
    p = json.dumps(json.loads(p), sort_keys=True) if isinstance(p, str) and p.startswith("{") else str(p)
    uni = str(r.get("universe") or "").removesuffix(f"+{PF.FIX_VERSION}")
    return (r.get("strategy"), p, str(r.get("period_start")), round(_num(r.get("slippage_bps") or 0.0), 2), uni)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def compare(tag: str) -> pd.DataFrame:
    t = R.load_trials()
    t = t[~t["universe"].fillna("").str.endswith(f"+{PF.FIX_VERSION}")]
    reg_by_hash = {h: i for i, h in t["returns_hash"].dropna().items()}
    reg_by_key: dict[tuple, list[int]] = {}
    for i, r in t.iterrows():
        reg_by_key.setdefault(_key(r.to_dict()), []).append(i)
    b = json.loads((OUT / f"{tag}_before.json").read_text()) if (OUT / f"{tag}_before.json").exists() else []
    a = json.loads((OUT / f"{tag}_after.json").read_text())
    bk = {}
    for r in b:
        bk.setdefault(_key(r), r)
    out = []
    for r in a:
        k = _key(r)
        h = r.get("orig_spec_hash")
        br = bk.get(k)
        rows = [reg_by_hash[h]] if h in reg_by_hash else reg_by_key.get(k, [])
        if len(rows) > 1 and br:   # several registered rows share the spec: the one the before run reproduces
            bh = br.get("returns_hash")
            exact = [i for i in rows if bh and t.at[i, "returns_hash"] == bh]
            rows = exact or sorted(rows, key=lambda i: (abs(_num(t.at[i, "sharpe"]) - _num(br.get("sharpe")))
                                                        if not pd.isna(_num(br.get("sharpe"))) else 0.0, -i))[:1]
        reg = t.loc[rows[-1]] if rows else None
        out.append({"strategy": r["strategy"], "orig_kind": r.get("orig_kind") or r.get("kind"),
                    "slip": r.get("slippage_bps"), "start": r.get("period_start"),
                    "registry_row": rows[-1] if rows else None,
                    "reg_sharpe": _num(reg["sharpe"]) if reg is not None else float("nan"),
                    "before_sharpe": _num(br["sharpe"]) if br else float("nan"),
                    "before_reproduces": (bool(br.get("returns_hash") and br.get("returns_hash") in reg_by_hash)
                                          or (reg is not None and abs(_num(br["sharpe"]) - _num(reg["sharpe"])) < 5e-5))
                    if br else None,
                    "after_sharpe": _num(r.get("sharpe")), "reg_xs": _num(reg["sharpe_excess"]) if reg is not None
                    else float("nan"), "after_xs": _num(r.get("sharpe_excess")),
                    "reg_dd": _num(reg["max_drawdown"]) if reg is not None else float("nan"),
                    "after_dd": _num(r.get("max_drawdown")),
                    "reg_spy": _num(reg["bench_sharpe"]) if reg is not None else float("nan"),
                    "after_spy": _num(r.get("bench_sharpe")), "logged": r.get("logged"),
                    "after_hash": r.get("returns_hash"),
                    # rows without a Sharpe (IC / CAR studies) carry their statistics in the notes
                    "notes_before": str(br.get("notes"))[:400] if br and _no_sharpe(r) else "",
                    "notes_after": str(r.get("notes")).split(" | ", 1)[-1][:400] if _no_sharpe(r) else ""})
    df = pd.DataFrame(out)
    if len(df):
        df["d_sharpe"] = df["after_sharpe"] - df["reg_sharpe"]
        # daily-return check where the registered row saved its returns
        diffs_b, diffs_a = [], []
        for i, r in df.iterrows():
            row = df.at[i, "registry_row"]
            h = t.at[row, "returns_hash"] if row is not None and not pd.isna(row) else None
            ref = _load(V.DEFAULT_RETURNS_DIR, h)
            br = bk.get(_key(a[i]))
            diffs_b.append(_maxdiff(_load(OUT / "before_returns", br.get("returns_hash") if br else None), ref))
            diffs_a.append(_maxdiff(_load(V.DEFAULT_RETURNS_DIR, r["after_hash"]), ref))
        df["before_maxdiff_vs_reg"] = diffs_b
        df["after_maxdiff_vs_reg"] = diffs_a
    return df


def _no_sharpe(r: dict) -> bool:
    return pd.isna(_num(r.get("sharpe")))


def _load(d: Path, h) -> pd.Series | None:
    if not isinstance(h, str) or not h or not (d / f"{h}.parquet").exists():
        return None
    return pd.read_parquet(d / f"{h}.parquet")["ret"]


def _maxdiff(x: pd.Series | None, ref: pd.Series | None) -> float:
    if x is None or ref is None:
        return float("nan")
    j = pd.concat([x.rename("a"), ref.rename("b")], axis=1)
    if j["a"].notna().sum() != j["b"].notna().sum():
        return float("inf")
    return float((j["a"] - j["b"]).abs().max())


def merge(tag: str, exclude: tuple[str, ...] = ()) -> int:
    """Append `tag`'s private registry rows to research/trials.csv, once. `exclude`: strategy names left out
    (rows whose data dq1 doesn't touch, or whose `before` run doesn't reproduce the registered row)."""
    reg = OUT / f"{tag}_registry.csv"
    if not reg.exists():
        print(f"no {reg}")
        return 0
    new = pd.read_csv(reg, dtype=str, keep_default_na=False)
    new = new[~new["strategy"].isin(exclude)]
    done = OUT / f"{tag}_merged.flag"
    if done.exists():
        print(f"{tag} already merged ({done.read_text().strip()})")
        return 0
    t = R.load_trials()
    have = {(r.strategy, str(r.params), round(_num(r.slippage_bps), 2), str(r.period_start), str(r.universe),
             round(_num(r.sharpe), 4)) for r in t.itertuples() if str(r.universe).endswith(f"+{PF.FIX_VERSION}")}
    n = 0
    for _, r in new.iterrows():
        k = (r["strategy"], r["params"], round(_num(r["slippage_bps"]), 2), r["period_start"], r["universe"],
             round(_num(r["sharpe"]), 4))
        if k in have:   # already logged as a dq1 rerun (P9's rows 664-671)
            print(f"skip duplicate dq1 rerun: {r['strategy']} {r['universe']}")
            continue
        R.append_row(R.trials_path(), R.TRIAL_FIELDS, r.to_dict())
        have.add(k)
        n += 1
    done.write_text(f"{n} rows merged {pd.Timestamp.now('UTC')}\n")
    print(f"merged {n} of {len(new)} rows from {reg.name}")
    return n


def b1_bound() -> pd.DataFrame:
    """Sizing diagnostic for B1 `spy_voltarget` (5 bps, frozen spec, Alpaca SPY+BIL as in the registered rows):
    as registered / `dq1` (2 confirmed late prints replaced) / every DEV day where Alpaca's SPY close is > 0.3%
    from Yahoo's official close (after the 21-day median ratio) replaced by the official close on Alpaca's
    adjusted basis (an upper bound: 7 days, all March 2020). Not logged (a diagnostic, not a registry row)."""
    from functools import partial

    import build_data_fixes as BDF
    import run_strategy_library as L

    from alpha_bot.backtest.vector import Panels
    from alpha_bot.data import universe as U
    from alpha_bot.strategies.library import SpyVolTarget

    L.load_universe = partial(U.load_universe, fixes=None)   # SPY exactly as the registered rows read it
    _, _, spy_p, _, _, _ = L.load_data(spy_total_return=False)
    spy = spy_p.benchmark
    raw = pd.read_pickle(CACHE / "bulk_raw" / "SPY.pkl")
    raw = raw[raw.volume > 0]["close"].reindex(spy.index)
    y = BDF._yahoo_closes(["SPY"])["SPY"].reindex(spy.index)
    ratio = raw / y
    gap = ratio / ratio.rolling(21, center=True, min_periods=5).median() - 1
    flagged = gap[gap.abs() > 0.003].index
    mult_dq1, _ = etf_fix("SPY")
    variants = {"registered": pd.Series(1.0, index=spy.index),
                "dq1": mult_dq1["close"].reindex(spy.index).fillna(1.0),
                "official_all_flagged": (y / raw).where(spy.index.isin(flagged)).fillna(1.0)}
    out, base_w = [], None
    for name, m in variants.items():
        b = spy.copy()
        b["close"] = b["close"] * m
        p = Panels(**{f: getattr(spy_p, f).assign(SPY=b[f]) for f in ("open", "high", "low", "close", "volume")},
                   benchmark=b, meta=spy_p.meta)
        run = R.run_dev(SpyVolTarget(), p, log=False, benchmark_total_return=False)
        w = run.result.weights["SPY"]
        base_w = w if base_w is None else base_w
        ex = (run.returns - run.bench_equity.pct_change().reindex(run.returns.index)).dropna()
        from alpha_bot.reports.metrics import sharpe_ratio
        out.append({"variant": name, "days_changed": int((m != 1.0).sum()), "sharpe": run.metrics.sharpe,
                    "sharpe_excess_tbill": run.metrics.sharpe_excess, "cagr": run.metrics.cagr,
                    "max_dd": run.metrics.max_drawdown, "spy_sharpe": run.bench_metrics.sharpe,
                    "spy_max_dd": run.bench_metrics.max_drawdown, "sharpe_minus_spy": run.metrics.sharpe
                    - run.bench_metrics.sharpe, "info_ratio_vs_spy": sharpe_ratio(ex),
                    "turnover": run.result.annual_turnover,
                    "max_weight_change_vs_registered": float((w - base_w.reindex(w.index)).abs().max()),
                    "sessions_weight_differs": int(((w - base_w.reindex(w.index)).abs() > 1e-9).sum())})
    df = pd.DataFrame(out)
    df.to_csv(OUT / "b1_bound.csv", index=False)
    print("flagged days:", [str(d.date()) for d in flagged])
    return df


BAND_SLOTS = {"slot2": ("r21_v1", 200), "slot3": ("a1_v2", 300), "slot6": ("sm1_1x", 500)}   # P9 series, builder seed


def bands_check(paths: int = 5000) -> pd.DataFrame:
    """Do the stock slots' expected-range bands (config/expected_bands.json) move on `dq1` data? Rebuilds the
    return-based metrics of slots 2/3/6 with the builder's own bootstrap (same seed, paths, regime split) from
    P9's saved series of the band source spec: as downloaded (must equal the committed bands) and on `dq1`.
    Reports the largest change of any grid value, as a share of that cell's 5th-95th width."""
    from alpha_bot.monitor import bands as B

    cfg = json.loads((ROOT / "config" / "expected_bands.json").read_text())
    src = CACHE / "explore" / "data_fixes_dq1"
    rows = []
    for slot, (key, seed) in BAND_SLOTS.items():
        built = {}
        for label in ("orig", PF.FIX_VERSION):
            df = pd.read_parquet(src / f"{key}_{label}.parquet").dropna(subset=["ret"]).loc[:"2022-12-30"]
            built[label] = B.fan_entry(df, n_paths=paths, seed=seed, regime=True,
                                       metrics=("return", "excess", "drawdown", "vol"))
        committed = cfg["slots"][slot]["horizons"]
        for h, cell in built["orig"].items():
            for m in ("return", "excess", "drawdown", "vol"):
                for reg, g0 in cell[m].items():
                    g1 = built[PF.FIX_VERSION][h][m][reg]
                    gc = committed.get(h, {}).get(m, {}).get(reg)
                    i5, i95 = B.GRID.index(5), B.GRID.index(95)
                    width = abs(g0[i95] - g0[i5]) or float("nan")
                    rows.append({"slot": slot, "horizon": int(h), "metric": m, "regime": reg,
                                 "orig_matches_committed": None if gc is None else
                                 bool(max(abs(a - b) for a, b in zip(g0, gc, strict=True)) < 1e-6),
                                 "p5_orig": g0[i5], "p5_dq1": g1[i5], "p50_orig": g0[B.GRID.index(50)],
                                 "p50_dq1": g1[B.GRID.index(50)], "p95_orig": g0[i95], "p95_dq1": g1[i95],
                                 "max_abs_change": max(abs(a - b) for a, b in zip(g0, g1, strict=True)),
                                 "max_change_share_of_p5_p95": max(abs(a - b) for a, b in zip(g0, g1, strict=True))
                                 / width})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "bands_check.csv", index=False)
    return df


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    script_args: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, script_args = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag")
    ap.add_argument("--before", action="store_true")
    ap.add_argument("--compare")
    ap.add_argument("--merge")
    ap.add_argument("--exclude", default="", help="--merge: comma-separated strategy names to leave out")
    ap.add_argument("--b1-bound", action="store_true", help="B1 late-print sizing diagnostic (not logged)")
    ap.add_argument("--bands-check", action="store_true", help="slots 2/3/6 expected-range bands: orig vs dq1")
    ap.add_argument("--protect", nargs="*", default=[],
                    help="output files of the wrapped script to copy aside first and copy back afterwards")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.compare:
        df = compare(a.compare)
        pd.set_option("display.width", 250)
        pd.set_option("display.max_columns", 40)
        pd.set_option("display.max_colwidth", 60)
        print(df.drop(columns=["notes_after", "notes_before", "after_hash"]).to_string())
        for _, r in df[df["notes_after"] != ""].iterrows():
            print(f"\n[{r['strategy']}]\n  before: {r['notes_before']}\n  after:  {r['notes_after']}")
        df.to_csv(OUT / f"{a.compare}_compare.csv", index=False)
        return 0
    if a.merge:
        merge(a.merge, tuple(x for x in a.exclude.split(",") if x))
        return 0
    if a.bands_check:
        df = bands_check()
        print(df.groupby(["slot", "metric"])[["max_abs_change", "max_change_share_of_p5_p95"]].max().to_string())
        print("orig reproduces committed bands:", df["orig_matches_committed"].value_counts(dropna=False).to_dict())
        return 0
    if a.b1_bound:
        pd.set_option("display.width", 250)
        print(b1_bound().to_string())
        return 0
    if not a.tag or not script_args:
        ap.error("--tag and a script after -- are required")
    import dotenv
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    rows = install(a.tag, a.before)
    out_path = OUT / f"{a.tag}_{'before' if a.before else 'after'}.json"
    script = script_args[0]
    sys.argv = script_args
    saved = {}
    for f in a.protect:   # the original results files stay as they were (copied back, never deleted)
        f = Path(os.path.expanduser(f))
        if f.exists():
            saved[f] = OUT / "protect" / f"{a.tag}_{'before' if a.before else 'after'}" / f.name
            saved[f].parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, saved[f])
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            print(f"[rerun_dq1] script exited {e.code}")
    finally:
        for f, b in saved.items():
            shutil.copy2(b, f)
        out_path.write_text(json.dumps(rows, indent=1, default=str))
        meta = {**META, "etf_fixed": sorted(set(META["etf_fixed"])), "argv": script_args}
        out_path.with_name(out_path.stem + "_meta.json").write_text(json.dumps(meta, indent=1, default=str))
        print(f"[rerun_dq1] {len(rows)} rows recorded → {out_path} "
              f"({sum(bool(r.get('logged')) for r in rows)} logged)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
