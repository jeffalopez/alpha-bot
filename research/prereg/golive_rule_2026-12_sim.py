"""How often does the go-live table (docs/GO_LIVE_PLAN.md, ops/golive_plan.py) propose a book with no edge?

Written 2026-12-29, before any forward-exam verdict, for the D7 revision ("beats SPY" = a lead larger than luck).
Uses only the exam calibration's own 1993-2022 runs of B1 and core at 10 bps (forward_exam_2026-11_calibration.py,
identical-spec re-runs, not trials); nothing from 2023+ and no forward data.

Model: a joint block bootstrap (126-day blocks) of the daily returns of B1, core and SPY keeps their co-movement;
each book's mean active return is moved to a "true edge" (pp a year; 0 = the same expected money as SPY). Two edge
models: `ir` puts the drift on the active bet (in proportion to the 21-day local tracking error, so a book holding
exactly SPY earns nothing extra), `const` adds it every day. Exam PASS is drawn independently of returns (B1 75%,
core 90%, round 1's estimates) and a passing book is assumed to pass its 12-month review. Rule: B1 then core;
proposed at the verdict (126 sessions) or the 12-month look (252) if PASS, ahead of SPY and no deeper fall.
CUR = ahead by any margin (the table until 2026-12-29); NEW = ahead by more than `golive_plan.required_lead`.

    PYTHONPATH=src .venv/bin/python research/prereg/golive_rule_2026-12_sim.py

Output 2026-12-29 (60,000 paths per edge; % proposed by May / by November 2027):

    edge pp/yr   CUR ir      NEW ir     CUR const   NEW const
    -2           37 / 48     0.9 / 1.5   39 / 49    0.8 / 1.4
     0           46 / 59     1.9 / 3.5   67 / 75    1.5 / 2.8
    +2           57 / 70     3.9 / 8.5   75 / 84    2.1 / 5.3
    +4           66 / 78     8.6 / 17    82 / 90    4.1 / 15.5
    +6           74 / 85     13 / 28     87 / 93    8.5 / 46
    +10          84 / 92     26 / 46     92 / 96    56 / 77

The independent review (r4rule, conditioned on the first 37 paper days) found CUR 52% / 66% at zero edge.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from alpha_bot.ops.golive_plan import required_lead  # noqa: E402

BLK, T = 126, 252
PASS = {"b1": 0.75, "core": 0.90}


def history(cache: Path) -> pd.DataFrame:
    if cache.exists():
        return pd.read_pickle(cache)
    spec = importlib.util.spec_from_file_location("cal", ROOT / "research/prereg/forward_exam_2026-11_calibration.py")
    cal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cal)
    cols = {}
    for name in ("b1", "core"):
        rr = cal.runs(name)
        cols[name] = pd.concat([x["eq"].pct_change().dropna() for x in rr])
        cols["spy"] = pd.concat([x["beq"].pct_change().dropna() for x in rr])
    df = pd.DataFrame(cols).dropna()
    df.to_pickle(cache)
    return df


def mdd(x: np.ndarray) -> np.ndarray:
    eq = np.concatenate([np.ones((len(x), 1)), np.cumprod(1 + x, axis=1)], axis=1)
    return (eq / np.maximum.accumulate(eq, axis=1) - 1).min(axis=1)


def simulate(df: pd.DataFrame, edge_pp: float, model: str, n: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    S = df["spy"].values
    st = rng.integers(0, len(S) - BLK, size=(n, T // BLK))
    idx = (st[:, :, None] + np.arange(BLK)[None, None, :]).reshape(n, T)
    s = S[idx]
    out = {f"spy{w}_dd": mdd(s[:, :w]) for w in (126, 252)}
    for k in PASS:
        R = df[k].values
        A = R - S
        if model == "ir":
            lte = pd.Series(A).rolling(21, min_periods=5).std().bfill().values
            b = R[idx] + (edge_pp / 100 / 252 - A.mean()) / lte.mean() * lte[idx]
        else:
            b = R[idx] - A.mean() + edge_pp / 100 / 252
        for w in (126, 252):
            out[f"{k}{w}_ex"] = np.prod(1 + b[:, :w], 1) - np.prod(1 + s[:, :w], 1)
            out[f"{k}{w}_dd"] = mdd(b[:, :w])
            out[f"{k}{w}_te"] = (b - s)[:, :w].std(1, ddof=1) * np.sqrt(252)
        out[f"{k}_pass"] = rng.random(n) < PASS[k]
    return out


def proposed(o: dict, new: bool) -> tuple[float, float]:
    """Share of paths with a GO_BOOK by May (verdict) and by November (verdict or 12-month look)."""
    may = np.zeros(len(o["b1_pass"]), bool)
    nov = may.copy()
    for k in PASS:
        for w in (126, 252):
            need = np.vectorize(lambda te, w=w: required_lead(te, w))(o[f"{k}{w}_te"]) if new else 0.0
            q = o[f"{k}_pass"] & (o[f"{k}{w}_ex"] > need) & (o[f"{k}{w}_dd"] >= o[f"spy{w}_dd"])
            nov |= q
            if w == 126:
                may |= q
    return 100 * may.mean(), 100 * nov.mean()


def main() -> None:
    cache = Path(os.environ.get("GOLIVE_SIM_CACHE", "/tmp/golive_rule_sim_hist.pkl"))
    df = history(cache)
    n = int(os.environ.get("GOLIVE_SIM_N", "60000"))
    print("edge pp/yr | CUR ir | NEW ir | CUR const | NEW const   (% proposed by May / by November)")
    for e in (-2, 0, 2, 4, 6, 10):
        row = []
        for model in ("ir", "const"):
            o = simulate(df, e, model, n, seed=e + 100)
            row += ["{:.1f} / {:.1f}".format(*proposed(o, new)) for new in (False, True)]
        print(f"{e:+d} | " + " | ".join(row))


if __name__ == "__main__":
    main()
