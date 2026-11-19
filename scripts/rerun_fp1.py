"""FP1 (2026-11): re-run research scripts' registry rows with the staleness-fixed fundamentals caches
(research/results/fundamentals_panel_fix_2026-11.md; caches rebuilt by `scripts/rebuild_fund_panels.py`).

    PYTHONPATH=src .venv/bin/python scripts/rerun_fp1.py --tag NAME [--before] -- scripts/X.py [script args]
    PYTHONPATH=src .venv/bin/python scripts/rerun_fp1.py --tag NAME [--before] --smallmid     # SM-1 run phase
    PYTHONPATH=src .venv/bin/python scripts/rerun_fp1.py --tag NAME [--before] --runner research/prereg/<id>.md
    PYTHONPATH=src .venv/bin/python scripts/rerun_fp1.py --compare NAME      # registry vs before vs after
    PYTHONPATH=src .venv/bin/python scripts/rerun_fp1.py --merge NAME        # append NAME's rows to trials.csv

The wrapped code runs unchanged (same code, same arguments, same price data: the `dq1` panels research loads
by default). Only the fundamentals caches and the logging are swapped:

- **before** (`--before`): every read of a rebuilt cache (`rebuild_fund_panels.REBUILT`) is redirected to its
  `.pre_fp1.pkl` original, so the run must reproduce the registered row (checked by `--compare` on the daily
  returns). Nothing is logged; returns go to `<OUT>/before_returns`.
- **after** (default): the rebuilt caches. Each row is written to a private registry `<OUT>/<tag>_registry.csv`
  as `kind="rerun"` (not a trial; N unchanged), universe `...+fp1`, original kind in the notes; returns go to the
  shared returns cache. `--merge` appends it to research/trials.csv once.

`--smallmid` runs `explore_smallmid.phase_run` with its output folder pointed at `<OUT>/smallmid_<mode>` (SM-1's
run-once guard is on its own folder, which stays untouched). `--runner` runs `research.runner.Runner` on a
committed, already-run prereg with a scratch research dir (registry copy, prereg_runs copy, results there), so
research/results/<id>.md is not rewritten. Never touches 2023+; no orders; no network beyond what the wrapped
script already does from its caches.
"""
from __future__ import annotations

import argparse
import json
import os
import runpy
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import rebuild_fund_panels as RB  # noqa: E402

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402

OUT = RB.CACHE / "explore" / "fund_panel_fp1"
VERSION = "fp1"
REBUILT = (RB.TOP500_FUND, RB.TOP500_INPUTS, RB.SM_FUND, RB.SM_INPUTS, RB.RONI_INPUTS)
META: dict = {"redirected": []}


@contextmanager
def _returns_dir(path: Path):
    old = os.environ.get("ALPHA_BOT_RETURNS_DIR")
    os.environ["ALPHA_BOT_RETURNS_DIR"] = str(path)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("ALPHA_BOT_RETURNS_DIR", None)
        else:
            os.environ["ALPHA_BOT_RETURNS_DIR"] = old


def redirect_map() -> dict[str, Path]:
    return {str(p.resolve()): RB.old_path(p) for p in REBUILT}


def install(tag: str, before: bool) -> list[dict]:
    """Patch `pandas.read_pickle` (before mode) and `research.log_trial` (both modes)."""
    import pandas.io.pickle as PIO

    rows: list[dict] = []
    reg = OUT / f"{tag}_registry.csv"
    if before:
        red = redirect_map()
        missing = [str(v) for v in red.values() if not v.exists()]
        if missing:
            raise FileNotFoundError(f"no pre-FP1 originals: {missing}; run rebuild_fund_panels.py first")
        orig_rp = PIO.read_pickle

        def read_pickle(path, *a, **k):
            try:
                key = str(Path(os.path.expanduser(str(path))).resolve())
            except (TypeError, ValueError):
                key = ""
            if key in red:
                META["redirected"].append(key)
                path = red[key]
            return orig_rp(path, *a, **k)

        pd.read_pickle = read_pickle
        PIO.read_pickle = read_pickle

    orig_log = R.log_trial

    def log_trial(row: dict, path=None, returns=None, **kw) -> dict:
        row = {"timestamp": pd.Timestamp.now("UTC").isoformat(timespec="seconds"), "git_sha": R.git_sha(), **row}
        if isinstance(row.get("params"), dict):
            row["params"] = json.dumps(row["params"], sort_keys=True, default=str)
        rec = {k: row.get(k) for k in ("strategy", "params", "kind", "period_start", "period_end", "n_obs", "sharpe",
                                       "sharpe_excess", "cagr", "max_drawdown", "bench_sharpe", "annual_turnover",
                                       "slippage_bps", "universe", "notes")}
        if returns is not None:   # the original-spec hash (same as the registered one iff identical returns)
            with _returns_dir(OUT / "before_returns"):
                rec["orig_spec_hash"] = V.save_returns(returns, row)
        if before:
            rec["logged"] = False
            rows.append(rec)
            return {**row, "returns_hash": rec.get("orig_spec_hash")}
        orig_kind = row.get("kind", "")
        uni = str(row.get("universe", ""))
        row = {**row, "kind": "rerun", "universe": f"{uni}+{VERSION}",
               "notes": f"FP1 fundamentals-panel staleness rerun (identical spec, original kind={orig_kind}; "
                        f"research/results/fundamentals_panel_fix_2026-11.md); not a trial | {row.get('notes', '')}"}
        with _returns_dir(V.DEFAULT_RETURNS_DIR):
            out = orig_log(row, reg, returns=returns)
        rec.update({"logged": True, "returns_hash": out.get("returns_hash"), "orig_kind": orig_kind})
        rows.append(rec)
        return out

    R.log_trial = log_trial
    return rows


# ===================================================================== targets
def run_smallmid(mode: str) -> None:
    import explore_smallmid as E
    E.OUT = OUT / f"smallmid_{mode}"   # INPUTS was bound at import (the real inputs.pkl, redirected in before)
    E.OUT.mkdir(parents=True, exist_ok=True)
    E.phase_run(False)


def run_runner(prereg: str, tag: str, mode: str) -> None:
    from alpha_bot.research.runner import Runner
    rd = OUT / f"runner_{tag}_{mode}"
    if rd.exists():
        shutil.rmtree(rd)
    (rd / "results").mkdir(parents=True)
    shutil.copy2(R.trials_path(), rd / "trials.csv")
    shutil.copy2(R.research_dir() / "prereg_runs.csv", rd / "prereg_runs.csv")
    res = Runner(prereg, registry=rd / "trials.csv", research_dir=rd).run()
    print(f"[rerun_fp1] runner verdict {res.get('verdict')} (scratch results in {rd / 'results'})")


# ===================================================================== compare / merge
def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def _params(p) -> str:
    try:
        return json.dumps(json.loads(p), sort_keys=True)
    except (TypeError, ValueError):
        return str(p)


def _key(r) -> tuple:
    return (r.get("strategy"), _params(r.get("params")), str(r.get("period_start")),
            round(_num(r.get("slippage_bps") or 0.0), 2))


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


def compare(tag: str) -> pd.DataFrame:
    t = R.load_trials()
    t = t[~t["universe"].fillna("").str.endswith(f"+{VERSION}")]
    by_key: dict[tuple, list[int]] = {}
    for i, r in t.iterrows():
        by_key.setdefault(_key(r.to_dict()), []).append(i)
    b = json.loads((OUT / f"{tag}_before.json").read_text())
    a = json.loads((OUT / f"{tag}_after.json").read_text())
    out = []
    used: dict[tuple, int] = {}
    for br, ar in zip(b, a, strict=False):
        k = _key(br)
        if _key(ar)[:3] != k[:3]:   # slippage may be a modeled average (spread cost) that moves
            raise RuntimeError(f"before/after rows out of order: {k} vs {_key(ar)}")
        cands = by_key.get(k, [])
        bret = _load(OUT / "before_returns", br.get("orig_spec_hash"))
        best, best_d = None, float("inf")
        for i in cands:   # the registered row whose daily returns the before run reproduces (else nearest Sharpe)
            d = _maxdiff(bret, _load(V.DEFAULT_RETURNS_DIR, t.at[i, "returns_hash"]))
            if not np.isfinite(d):
                d = abs(_num(t.at[i, "sharpe"]) - _num(br.get("sharpe"))) + 1.0 if np.isfinite(
                    _num(br.get("sharpe"))) else 9.0
            if d < best_d or (d == best_d and best is not None and i > best):
                best, best_d = i, d
        used[k] = used.get(k, 0) + 1
        reg = t.loc[best] if best is not None else None
        out.append({"strategy": br["strategy"], "kind": br.get("kind"), "slip": br.get("slippage_bps"),
                    "start": br.get("period_start"), "registry_line": None if best is None else int(best) + 2,
                    "reg_sharpe": _num(reg["sharpe"]) if reg is not None else float("nan"),
                    "before_sharpe": _num(br.get("sharpe")), "after_sharpe": _num(ar.get("sharpe")),
                    "before_maxdiff_vs_reg": best_d if best_d < 1.0 else float("nan"),
                    "reproduces": bool(best_d < 1e-10 or (best is not None and abs(
                        _num(reg["sharpe"]) - _num(br.get("sharpe"))) < 5e-5)),
                    "d_sharpe": _num(ar.get("sharpe")) - _num(br.get("sharpe")),
                    "before_xs": _num(br.get("sharpe_excess")), "after_xs": _num(ar.get("sharpe_excess")),
                    "before_cagr": _num(br.get("cagr")), "after_cagr": _num(ar.get("cagr")),
                    "before_dd": _num(br.get("max_drawdown")), "after_dd": _num(ar.get("max_drawdown")),
                    "spy_sharpe": _num(ar.get("bench_sharpe")),
                    "after_maxdiff_vs_before": _maxdiff(_load(V.DEFAULT_RETURNS_DIR, ar.get("returns_hash")), bret),
                    "notes_before": str(br.get("notes"))[:300] if np.isnan(_num(br.get("sharpe"))) else "",
                    "notes_after": str(ar.get("notes")).split(" | ", 1)[-1][:300]
                    if np.isnan(_num(ar.get("sharpe"))) else ""})
    if len(b) != len(a):
        print(f"[compare] WARNING: {len(b)} before rows vs {len(a)} after rows")
    return pd.DataFrame(out)


def merge(tag: str) -> int:
    reg = OUT / f"{tag}_registry.csv"
    done = OUT / f"{tag}_merged.flag"
    if done.exists():
        print(f"{tag} already merged ({done.read_text().strip()})")
        return 0
    new = pd.read_csv(reg, dtype=str, keep_default_na=False)
    cmp = compare(tag)
    if len(cmp) != len(new):
        raise RuntimeError(f"{tag}: {len(new)} registry rows vs {len(cmp)} compared rows")
    # a row whose inputs FP1 didn't touch (identical daily returns, or identical IC/CAR notes) adds no
    # information: it is listed in the results file, not logged
    stats = ("sharpe", "cagr", "dd")
    no_series = cmp["after_maxdiff_vs_before"].isna() & cmp["before_sharpe"].notna()
    same_stats = no_series & np.logical_and.reduce([(cmp[f"before_{k}"] == cmp[f"after_{k}"]).to_numpy()
                                                    for k in stats])
    same = ((cmp["after_maxdiff_vs_before"] == 0.0) | same_stats
            | (cmp["before_sharpe"].isna() & (cmp["notes_before"] == cmp["notes_after"]) & (cmp["notes_after"] != "")))
    if not cmp["reproduces"].where(cmp["before_sharpe"].notna(), True).all():
        raise RuntimeError(f"{tag}: a before run does not reproduce its registered row; not merging")
    keep = new[~same.to_numpy()]
    for _, r in keep.iterrows():
        R.append_row(R.trials_path(), R.TRIAL_FIELDS, r.to_dict())
    done.write_text(f"{len(keep)} rows merged ({int(same.sum())} identical, not logged) {pd.Timestamp.now('UTC')}\n")
    print(f"merged {len(keep)} of {len(new)} rows from {reg.name} ({int(same.sum())} identical to before)")
    return len(keep)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    script_args: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, script_args = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag")
    ap.add_argument("--before", action="store_true")
    ap.add_argument("--smallmid", action="store_true")
    ap.add_argument("--runner")
    ap.add_argument("--compare")
    ap.add_argument("--merge")
    ap.add_argument("--protect", nargs="*", default=[],
                    help="files the target writes (result pickles, research/results/<id>.json, prereg_runs.csv): "
                         "copied aside first and copied back afterwards")
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.compare:
        df = compare(a.compare)
        pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_colwidth", 50)
        print(df.drop(columns=["notes_after", "notes_before"]).to_string())
        for _, r in df[df["notes_after"] != ""].iterrows():
            print(f"\n[{r['strategy']}]\n  before: {r['notes_before']}\n  after:  {r['notes_after']}")
        df.to_csv(OUT / f"{a.compare}_compare.csv", index=False)
        return 0
    if a.merge:
        merge(a.merge)
        return 0
    if not a.tag or not (script_args or a.smallmid or a.runner):
        ap.error("--tag and a target (script after --, --smallmid or --runner) are required")
    import dotenv
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    mode = "before" if a.before else "after"
    if not a.before and (OUT / f"{a.tag}_registry.csv").exists():
        raise SystemExit(f"{a.tag}_registry.csv exists: this tag already ran 'after'")
    rows = install(a.tag, a.before)
    out_path = OUT / f"{a.tag}_{mode}.json"
    saved = {}
    for f in a.protect:   # the original files stay exactly as they were (copied back, never deleted)
        f = Path(os.path.expanduser(f)).resolve()
        if f.exists():
            saved[f] = OUT / "protect" / f"{a.tag}_{mode}" / f.name
            saved[f].parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, saved[f])
    try:
        if a.smallmid:
            run_smallmid(mode)
        elif a.runner:
            run_runner(a.runner, a.tag, mode)
        else:
            sys.argv = script_args
            runpy.run_path(script_args[0], run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            print(f"[rerun_fp1] target exited {e.code}")
    finally:
        for f, b in saved.items():
            shutil.copy2(b, f)
        out_path.write_text(json.dumps(rows, indent=1, default=str))
        meta = {"redirected": sorted(set(META["redirected"])), "argv": script_args, "smallmid": a.smallmid,
                "runner": a.runner}
        out_path.with_name(out_path.stem + "_meta.json").write_text(json.dumps(meta, indent=1))
        print(f"[rerun_fp1] {len(rows)} rows → {out_path}; redirected reads: {meta['redirected']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
