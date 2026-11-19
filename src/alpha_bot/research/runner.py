"""Research runner: execute a committed, machine-readable pre-registration end to end, with no human.

    python -m alpha_bot.research.runner run research/prereg/<file>.md [--dry-run]
    python -m alpha_bot.research.runner validate research/prereg/<file>.md [...]
    python -m alpha_bot.research.runner status

What `run` does (front-matter schema: `research/prereg.py`, `research/prereg/TEMPLATE.md`):

1. **Refuses** (exit 3, nothing logged) when: the prereg breaks the schema (> 3 free params, a window on or
   after 2023-01-01, a HOLDOUT window, costs < 5 bps, ...); the prereg is not tracked by git or has
   uncommitted changes (it must be committed before any result exists); the strategy's module is untracked
   or dirty (results must be reproducible from a commit); or the prereg was edited after its first run
   (its sha256 is recorded in `research/prereg_runs.csv` on the first run and must never change).
2. Sets `ALPHA_BOT_RESEARCH_ONLY=1`, so any broker order submission/cancel raises (execution/alpaca_broker.py).
3. Runs every window × cost × (main strategy, plateau neighbours, comparators) with the existing harness:
   DEV through `research.run_dev` (hard-clipped at 2022-12-31), PRE_DEV / INTL with causal weights on all
   history ≤ the window end and a forced first decision at the window start (the round-3..6 scripts'
   `evaluate`), DEEPHIST on the Ken French daily market (monthly returns). Data loaders refuse ≥ 2023 and the
   runner re-checks every panel; the holdout cannot be evaluated here (only `backtest/holdout.py` can).
4. Computes everything first, then logs every run with `research.log_trial` (returns saved; notes carry
   `[prereg:<id>@<sha12>] [family:<tag>]`). Kinds: DEV → dev (exploration track: exploration), PRE_DEV →
   robustness_predev, INTL → robustness_intl, DEEPHIST → robustness_deephist, extra costs → stress;
   comparators, `kind: rerun` preregs and any re-run of an already-run prereg → rerun (not trials).
5. Gates (CLAUDE.md §6): Hansen SPA vs SPY over the family (this run's main + plateau + comparators + every
   registry row tagged with the family, same window and cost), Carver's speed limit at `gate_bps`, PSR of
   excess-over-SPY returns, DSR with N = the true registry trial count after logging.
6. Verdict PASS / FAIL from the pre-registered bars, plus a registry-match table (identical specs already in
   the registry: metrics and saved returns compared). Writes `research/results/<id>.md` and `<id>.json`.

Deterministic: same commit + same data → same numbers (SPA bootstrap seed 0); the json records a
fingerprint of every input panel so two venues (local / GitHub Actions) can be compared.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
import math
import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.research import prereg as P

RESEARCH_ONLY_ENV = "ALPHA_BOT_RESEARCH_ONLY"
DAYS = 252
SPA_BOOT = 2000
MATCH_TOL = 1.5e-4          # registry metrics are rounded to 4-5 decimals
RETURNS_TOL = 1e-10
PLATEAU = (0.75, 1.25)
PLATEAU_PSR_DROP = 0.10     # TEMPLATE §5: every neighbour clears the primary PSR bar minus 0.10
VENUE_ENV = "ALPHA_BOT_RESEARCH_VENUE"
PREREG_TAG_RE = re.compile(r"\[prereg:([a-z0-9][a-z0-9_-]*)@([0-9a-f]{12})\]")
RUNS_FIELDS = ["id", "path", "sha256", "prereg_commit", "first_run", "last_run", "runs", "last_verdict"]


class RunnerRefused(RuntimeError):
    """The runner will not run this pre-registration (nothing was logged)."""


# ===================================================================== git checks
def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30)


def repo_root_of(path: Path) -> Path:
    r = _git(path.parent if path.is_file() else path, "rev-parse", "--show-toplevel")
    if r.returncode != 0:
        raise RunnerRefused(f"{path} is not inside a git repository: preregs must be committed before any run")
    return Path(r.stdout.strip())


def check_committed(repo: Path, path: Path, what: str = "pre-registration") -> str:
    """The file must be tracked and identical to HEAD (no staged or unstaged change). Returns the last commit
    that touched it."""
    rel = os.path.relpath(path.resolve(), repo.resolve())
    if _git(repo, "ls-files", "--error-unmatch", "--", rel).returncode != 0:
        raise RunnerRefused(f"{what} {rel} is not committed: commit it before the first run (results must "
                            "come after the registration)")
    st = _git(repo, "status", "--porcelain", "--", rel).stdout.strip()
    if st:
        raise RunnerRefused(f"{what} {rel} has uncommitted changes ({st}): commit it first")
    sha = _git(repo, "log", "-1", "--format=%H", "--", rel).stdout.strip()
    if not sha:
        raise RunnerRefused(f"{what} {rel}: no commit found")
    return sha


def head_sha(repo: Path) -> str:
    return _git(repo, "rev-parse", "--short=12", "HEAD").stdout.strip() or "unknown"


# ===================================================================== prereg run registry
def runs_path(research_dir: Path) -> Path:
    return research_dir / "prereg_runs.csv"


def read_runs(research_dir: Path) -> list[dict]:
    p = runs_path(research_dir)
    if not p.exists():
        return []
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def check_not_edited(pr: P.Prereg, rel: str, research_dir: Path) -> dict | None:
    """The prior record of this prereg (None = never run). Refuses if the file changed since its first run, or
    if its id / path is already used by a different prereg."""
    for r in read_runs(research_dir):
        if r["id"] == pr.id or r["path"] == rel:
            if r["sha256"] != pr.sha256:
                raise RunnerRefused(
                    f"prereg {rel} (id {pr.id}) was edited after its first run on {r['first_run']} "
                    f"(sha256 {r['sha256'][:12]} → {pr.sha256[:12]}). Nothing may change after a result is seen: "
                    "write a NEW pre-registration (new id, new file) instead")
            if r["id"] != pr.id or r["path"] != rel:
                raise RunnerRefused(f"id {pr.id} / path {rel} collide with registry entry {r['id']} at {r['path']}")
            return r
    return None


def dedupe_runs(rows: list[dict]) -> list[dict]:
    """One row per prereg (a merge of two branches can duplicate a row): runs = the larger count, last_run and
    last_verdict from the later row. Rows with the same id but another sha256 or path are kept (and refused by
    `check_not_edited`), never silently merged."""
    out: list[dict] = []
    for r in rows:
        o = next((x for x in out if x["id"] == r["id"] and x["sha256"] == r["sha256"] and x["path"] == r["path"]),
                 None)
        if o is None:
            out.append(dict(r))
            continue
        later = r if r["last_run"] >= o["last_run"] else o
        o.update(first_run=min(o["first_run"], r["first_run"]), last_run=later["last_run"],
                 runs=str(max(int(o["runs"] or 0), int(r["runs"] or 0))), last_verdict=later["last_verdict"])
    return out


def record_run(pr: P.Prereg, rel: str, commit: str, research_dir: Path, verdict: str, now: str) -> None:
    rows = dedupe_runs(read_runs(research_dir))
    for r in rows:
        if r["id"] == pr.id:
            r.update(last_run=now, runs=str(int(r["runs"]) + 1), last_verdict=verdict)
            break
    else:
        rows.append({"id": pr.id, "path": rel, "sha256": pr.sha256, "prereg_commit": commit, "first_run": now,
                     "last_run": now, "runs": "1", "last_verdict": verdict})
    p = runs_path(research_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RUNS_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(p)


# ===================================================================== strategies
def load_class(spec: str):
    from alpha_bot.strategies.signal import SignalStrategy

    mod, _, cls = spec.partition(":")
    if not mod.startswith("alpha_bot.strategies."):
        raise RunnerRefused(f"strategy {spec}: only alpha_bot.strategies.* modules")
    try:
        c = getattr(importlib.import_module(mod), cls)
    except (ImportError, AttributeError) as e:
        raise RunnerRefused(f"strategy {spec}: {type(e).__name__}: {e}") from e
    if not (isinstance(c, type) and issubclass(c, SignalStrategy)):
        raise RunnerRefused(f"strategy {spec} is not a SignalStrategy subclass")
    return c


def check_params(cls, params: dict, free: tuple[str, ...], what: str) -> None:
    allowed = set(cls.default_params)
    bad = sorted(set(params) - allowed)
    if bad:
        raise RunnerRefused(f"{what}: unknown params {bad}; {cls.__name__} takes {sorted(allowed)}")
    badf = sorted(set(free) - allowed)
    if badf:
        raise RunnerRefused(f"{what}: free_params {badf} are not parameters of {cls.__name__}")


def plateau_variants(cls, params: dict, free: tuple[str, ...]) -> list[tuple[str, dict]]:
    merged = {**cls.default_params, **params}
    out = []
    for p in free:
        v = merged[p]
        if isinstance(v, bool) or not isinstance(v, int | float):
            raise RunnerRefused(f"plateau: free param {p}={v!r} is not numeric")
        for f in PLATEAU:
            nv = type(v)(round(v * f)) if isinstance(v, int) else round(v * f, 10)
            if nv == v:
                continue
            out.append((f"{p}x{f:g}", {**params, p: nv}))
    return out


# ===================================================================== data
class DataProvider:
    """Real data (cached downloads). Tests inject a fake with the same four methods."""

    def longhist(self, symbols: list[str], end: pd.Timestamp, extend: bool):
        from alpha_bot.data.longhist import long_panels

        d = long_panels(symbols, end=end, extend=extend)
        d.meta = {**d.meta, "calendar": d.index}
        return d

    def country(self, country: str, end: pd.Timestamp, extend: bool):
        from alpha_bot.data.longhist import CASH, country_panels

        d = country_panels(country, [CASH], end=end, extend=extend)
        d.meta = {**d.meta, "calendar": d.index}
        return d

    def alpaca(self, universe_size: int, **kw):
        from alpha_bot.backtest.research import load_research_panels

        return load_research_panels(universe_size, **kw)

    def deep(self, end: pd.Timestamp) -> dict:
        from alpha_bot.data import deephist as dh

        return dh.load_deep_history(str(end.date()))


def assert_pre_holdout(panels, what: str) -> None:
    idx = panels.index
    if len(idx) and idx.max() >= P.HOLDOUT_START:
        raise RunnerRefused(f"{what}: data reaches {idx.max().date()} (holdout starts 2023-01-01); refusing")
    if panels.benchmark is not None and len(panels.benchmark) and panels.benchmark.index.max() >= P.HOLDOUT_START:
        raise RunnerRefused(f"{what}: benchmark reaches the holdout; refusing")


def fingerprint(panels) -> str:
    h = hashlib.sha256()
    c = panels.close.sort_index()
    h.update(",".join(map(str, c.columns)).encode())
    h.update(c.index.asi8.tobytes())
    h.update(np.nan_to_num(c.to_numpy(dtype=float), nan=-1.0).round(8).tobytes())
    return h.hexdigest()[:16]


# ===================================================================== runs
@dataclass
class Run:
    label: str                # "main", "<param>x0.75", or a comparator label
    role: str                 # main | plateau | comparator
    window: str
    bps: float
    country: str | None
    strategy_name: str
    params: dict
    kind: str
    universe: str
    eq: pd.Series | None = None
    beq: pd.Series | None = None
    res: Any = None
    m: Any = None
    bm: Any = None
    monthly: bool = False
    frame: pd.DataFrame | None = None
    metrics: dict = field(default_factory=dict)
    bench: dict = field(default_factory=dict)
    row: dict | None = None   # the registry row (before logging)
    logged: dict | None = None
    notes: str = ""

    @property
    def key(self) -> tuple:
        return (self.window, self.bps, self.country)


def _nan(x: Any) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return v


def _excess_sharpe(r: pd.Series, rc: pd.Series | None, ppy: int) -> float:
    if rc is None:
        return float("nan")
    x = (r - rc.reindex(r.index)).dropna()
    return float(x.mean() / x.std() * math.sqrt(ppy)) if len(x) > 2 and x.std() > 0 else float("nan")


def evaluate_window(strategy, data, start: pd.Timestamp, end: pd.Timestamp, bps: float):
    """Causal weights on data ≤ end; backtest from the first session ≥ start with a forced first decision
    (the round-3..6 scripts' `evaluate`)."""
    from alpha_bot.backtest.research import resolve_band
    from alpha_bot.backtest.vector import backtest_panels, benchmark_equity, with_initial_decision

    d = data.clip(end=end)
    w = strategy.weights(d)
    after = d.index[d.index >= start]
    if not len(after):
        raise RunnerRefused(f"no data on or after {start.date()}")
    s0 = after[0]
    res = backtest_panels(w, d, start=s0, slippage_bps=bps, band=resolve_band(strategy, w),
                          rebalance=with_initial_decision(d.index, strategy.rebalance, s0))
    beq = benchmark_equity(d, start=s0, slippage_bps=bps)
    return d, res, beq


def daily_metrics(run: Run, data, rf: Any, gate_bps: float, basis: str) -> None:
    from alpha_bot.backtest import research as R
    from alpha_bot.backtest.validation import speed_limit_from_returns
    from alpha_bot.reports.metrics import compute_metrics

    eq, beq = run.eq, run.beq
    if run.m is None:
        rfs = R.resolve_rf(rf, data, eq.index)
        run.m, run.bm = compute_metrics(eq, beq, rf=rfs), compute_metrics(beq, rf=rfs)
    r = eq.pct_change().dropna()
    b = beq.pct_change().reindex(r.index)
    run.frame = pd.DataFrame({"ret": r, "bench": b}).dropna()
    ex = (run.frame["ret"] - run.frame["bench"]).dropna()
    esk, eku = R.return_moments(ex)
    sl = speed_limit_from_returns(r, run.res.annual_turnover, cost_bps=gate_bps, slippage_bps_in_returns=run.bps,
                                  bench=b, basis=basis)
    m, bm = run.m, run.bm
    run.metrics = {
        "sharpe": m.sharpe, "sharpe_tbill": _nan(m.sharpe_excess), "cagr": m.cagr, "vol": m.volatility,
        "max_drawdown": m.max_drawdown, "abs_max_drawdown": abs(m.max_drawdown), "turnover": run.res.annual_turnover,
        "psr_excess": R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), esk, eku),
        "sharpe_vs_bench": R.sharpe_per_period(ex) * math.sqrt(DAYS),
        "speed_limit_pass": float(sl.passes), "speed_limit_cost": sl.cost_sharpe, "speed_limit_limit": sl.limit,
        "speed_limit_pre_cost_sharpe": sl.pre_cost_sharpe, "n_obs": float(len(r)),
        "period_start": str(eq.index[0].date()), "period_end": str(eq.index[-1].date()),
    }
    run.bench = {"sharpe": bm.sharpe, "sharpe_tbill": _nan(bm.sharpe_excess), "cagr": bm.cagr,
                 "vol": bm.volatility, "max_drawdown": bm.max_drawdown, "abs_max_drawdown": abs(bm.max_drawdown)}
    run.row = R._metrics_row(run.strategy_name, run.params, run.kind, eq, beq, m, bm, run.res, run.bps,
                             run.universe, run.notes)


class Runner:
    def __init__(self, path: Path | str, *, provider: Any = None, registry: Path | None = None,
                 research_dir: Path | None = None, repo: Path | None = None, log: Callable[[str], None] = print,
                 spa_boot: int = SPA_BOOT, check_code: bool = True, rebuild_family: bool = True) -> None:
        from alpha_bot.backtest import research as R

        self.path = Path(path).resolve()
        self.provider = provider or DataProvider()
        self.research_dir = Path(research_dir) if research_dir else R.research_dir()
        self.registry = registry
        self.repo = Path(repo).resolve() if repo else None
        self.log = log
        self.spa_boot = spa_boot
        self.check_code = check_code          # tests only turn this off (their code isn't in the tmp repo)
        self.fingerprints: dict[str, str] = {}
        self.rebuild_family = rebuild_family  # recompute missing family returns from their committed preregs
        self.rebuild_report: dict = {"rebuilt": [], "unresolved": []}

    # ------------------------------------------------------------ checks
    def preflight(self) -> tuple[P.Prereg, str, str, dict | None]:
        pr = P.parse(self.path)                      # schema (incl. holdout windows, ≤ 3 free params)
        repo = self.repo or repo_root_of(self.path)
        self.repo = repo
        commit = check_committed(repo, self.path)
        rel = os.path.relpath(self.path, repo)
        prior = check_not_edited(pr, rel, self.research_dir)
        classes = [(pr.strategy, pr.params)] + [(c.strategy, c.params) for c in pr.comparators]
        for spec, params in classes:
            cls = load_class(spec)
            check_params(cls, params, pr.free_params if spec == pr.strategy and params is pr.params else (), spec)
            if self.check_code:
                mod_file = Path(sys.modules[cls.__module__].__file__).resolve()
                code_repo = repo_root_of(mod_file)
                check_committed(code_repo, mod_file, "strategy module")
        if self.check_code:   # the whole harness must be a commit, so the registry's git_sha reproduces the run
            src = Path(sys.modules["alpha_bot"].__file__).resolve().parent
            code_repo = repo_root_of(src)
            dirty = _git(code_repo, "status", "--porcelain", "--untracked-files=no", "--", str(src)).stdout.strip()
            if dirty:
                raise RunnerRefused(f"uncommitted changes to tracked code under {src}: commit them first "
                                    f"(results must be reproducible from a commit):\n{dirty}")
        if pr.plateau:
            plateau_variants(load_class(pr.strategy), pr.params, pr.free_params)
        if self.rebuild_family and self.family_returns_missing(pr, trials_only=False):
            self.rebuild_family_returns(pr)          # fresh venue: recompute earlier family series, log nothing
        if any(b.metric in P.WINDOW_METRICS for b in pr.bars):
            lost = self.family_returns_missing(pr)
            if lost:
                raise RunnerRefused(
                    f"family {pr.family}: {len(lost)} earlier trial row(s) of the registry have no saved return "
                    f"series on this venue ({', '.join(sorted({m['strategy'] for m in lost}))}), so the "
                    "pre-registered family SPA bar could not count them, and re-executing their own preregs did not "
                    f"reproduce them ({len(self.rebuild_report['unresolved'])} unresolved: "
                    f"{sorted({u['why'] for u in self.rebuild_report['unresolved']})[:3]}). Nothing was run; run "
                    "this prereg where the return store has them (the dev Mac, "
                    "~/alpha-bot/data/cache/research_returns)")
        return pr, commit, rel, prior

    def family_returns_missing(self, pr: P.Prereg, trials_only: bool = True) -> list[dict]:
        """Registry TRIAL rows (all rows: trials_only=False) of this prereg's family (not its own earlier rows) whose
        saved returns are missing here. A fresh venue (a GitHub runner, the cloud routine's sandbox) starts with an
        empty return store: it lives in ~/alpha-bot/data/cache/research_returns, not in the repo."""
        from alpha_bot.backtest import research as R
        from alpha_bot.backtest.validation import returns_dir

        t = R.load_trials(self.registry)
        if t.empty or "notes" not in t.columns or "returns_hash" not in t.columns:
            return []
        notes = t["notes"].astype(str)
        sel = t[notes.str.contains(f"[family:{pr.family}]", regex=False)
                & ~notes.str.contains(f"[prereg:{pr.id}@", regex=False)
                & t["returns_hash"].notna()]
        if trials_only:
            sel = sel[~sel["kind"].isin(list(R.NOT_TRIALS))]
        d = returns_dir(self.registry)
        return [{"strategy": str(r["strategy"]), "returns_hash": str(r["returns_hash"]), "kind": str(r["kind"]),
                 "params": str(r["params"]), "slippage_bps": r["slippage_bps"], "notes": str(r["notes"]),
                 "period_start": str(r["period_start"]), "period_end": str(r["period_end"])}
                for _, r in sel.drop_duplicates("returns_hash").iterrows()
                if str(r["returns_hash"]) and not (d / f"{r['returns_hash']}.parquet").is_file()]

    def rebuild_family_returns(self, pr: P.Prereg) -> dict:
        """Recompute the saved return series of earlier family rows whose store entry is missing, by re-executing
        their own committed, already-run preregs (unchanged: sha256 must equal research/prereg_runs.csv's). Nothing
        is logged: no registry row, no result file, no prereg_runs change. A series is stored only if its content
        hash equals the registry row's `returns_hash` (bit-identical reproduction); anything else stays missing, and
        the preflight then refuses the SPA bar. Free data is deterministic (checked 2026-11-02: cold-cache downloads
        reproduce the Mac's hashes)."""
        from alpha_bot.backtest.validation import save_returns

        missing = self.family_returns_missing(pr, trials_only=False)
        by_prereg: dict[tuple[str, str], list[dict]] = {}
        for m in missing:
            g = PREREG_TAG_RE.search(m["notes"])
            if not g:
                self.rebuild_report["unresolved"].append({"returns_hash": m["returns_hash"], "why": "no prereg tag"})
                continue
            by_prereg.setdefault((g.group(1), g.group(2)), []).append(m)
        runs_by_id = {r["id"]: r for r in read_runs(self.research_dir)}
        root = self.repo or repo_root_of(self.path)
        for (mid, sha12), rows in by_prereg.items():
            rec = runs_by_id.get(mid)
            path = (root / rec["path"]) if rec else None
            why = None
            if rec is None or path is None or not path.is_file():
                why = "prereg not found via research/prereg_runs.csv"
            elif not rec["sha256"].startswith(sha12) or P.file_sha256(path) != rec["sha256"]:
                why = "prereg file differs from the one that logged these rows"
            if why:
                self.rebuild_report["unresolved"] += [{"prereg": mid, "returns_hash": m["returns_hash"], "why": why}
                                                      for m in rows]
                continue
            self.log(f"[runner] rebuilding {len(rows)} family return series from {rec['path']} (nothing logged)")
            try:
                member = P.parse(path)
                sub = Runner(path, provider=self.provider, registry=self.registry, research_dir=self.research_dir,
                             repo=root, log=self.log, spa_boot=self.spa_boot, check_code=False,
                             rebuild_family=False)
                done = sub.execute(member, rerun=True)
            except Exception as e:  # noqa: BLE001 - a failed rebuild only leaves the series missing
                self.rebuild_report["unresolved"] += [{"prereg": mid, "returns_hash": m["returns_hash"],
                                                       "why": f"{type(e).__name__}: {e}"[:200]} for m in rows]
                continue
            for m in rows:
                ok = False
                for r in done:
                    if r.row is None or r.frame is None:
                        continue
                    pj = json.dumps(r.params, sort_keys=True, default=str)
                    if (r.strategy_name == m["strategy"] and pj == m["params"]
                            and _nan(r.bps) == _nan(m["slippage_bps"]) and r.row["period_start"] == m["period_start"]
                            and r.row["period_end"] == m["period_end"]):
                        spec = {**r.row, "params": pj, "kind": m["kind"]}
                        if save_returns(r.frame, spec, registry=self.registry) == m["returns_hash"]:
                            ok = True
                            break
                (self.rebuild_report["rebuilt"] if ok else self.rebuild_report["unresolved"]).append(
                    {"prereg": mid, "returns_hash": m["returns_hash"],
                     **({} if ok else {"why": "re-execution did not reproduce the series"})})
        return self.rebuild_report

    # ------------------------------------------------------------ execution
    def _kind(self, pr: P.Prereg, rerun: bool, role: str, w: P.Window, bps: float) -> str:
        if rerun or role == "comparator":
            return "rerun"
        if bps != w.bps[0]:
            return "stress"
        return {"DEV": "dev" if pr.kind == "trial" else "exploration", "PRE_DEV": "robustness_predev",
                "INTL": "robustness_intl", "DEEPHIST": "robustness_deephist"}[w.name]

    def _specs(self, pr: P.Prereg, w: P.Window) -> list[tuple[str, str, Any, dict]]:
        cls = load_class(pr.strategy)
        out = [("main", "main", cls, pr.params)]
        if pr.plateau and w.name == pr.windows[0].name:
            out += [(lab, "plateau", cls, p) for lab, p in plateau_variants(cls, pr.params, pr.free_params)]
        out += [(c.label, "comparator", load_class(c.strategy), c.params) for c in pr.comparators]
        return out

    def _notes(self, pr: P.Prereg, run: Run) -> str:
        where = run.window + (f"/{run.country}" if run.country else "")
        return (f"{pr.id} {run.label} {where} @{run.bps:g} bps (research runner) "
                f"[prereg:{pr.id}@{pr.sha256[:12]}] [family:{pr.family}]")

    def execute(self, pr: P.Prereg, rerun: bool) -> list[Run]:
        from alpha_bot.backtest import research as R
        from alpha_bot.data.longhist import CASH
        from alpha_bot.strategies.robustness import SymbolSwap

        runs: list[Run] = []
        src = pr.data["source"]
        syms = list(pr.data.get("symbols") or [])
        extend = bool(pr.data.get("extend", False))
        for w in pr.windows:
            self.log(f"[runner] window {w.name} {w.start.date()} → {w.end.date()} at {list(w.bps)} bps")
            if w.name == "DEEPHIST":
                runs += self._deep(pr, w, rerun)
                continue
            datasets: list[tuple[str | None, Any, str]] = []
            if w.name == "INTL":
                for c in w.countries:
                    d = self.provider.country(c, w.end, extend)
                    datasets.append((c, d, f"longhist_yahoo_{c}+CASH(DTB3)"))
            elif src == "alpaca_universe":
                kw = {k: pr.data[k] for k in ("universe_tag", "delisting") if pr.data.get(k)}
                kw = {("tag" if k == "universe_tag" else k): v for k, v in kw.items()}
                d, uni = self.provider.alpaca(int(pr.data.get("universe_size", 500)), **kw)
                d = d.clip(end=w.end)
                datasets.append((None, d, uni))
            else:
                d = self.provider.longhist(syms, w.end, extend)
                uni = f"longhist_yahoo_{'extend' if extend else 'noextend'}:" + "+".join(
                    "CASH(DTB3)" if s == CASH else s for s in syms)
                datasets.append((None, d, uni))
            for country, data, uni in datasets:
                assert_pre_holdout(data, f"{w.name}{'/' + country if country else ''}")
                self.fingerprints[f"{w.name}{'/' + country if country else ''}"] = fingerprint(data)
                for bps in w.bps:
                    for label, role, cls, params in self._specs(pr, w):
                        strat = cls(**params)
                        if country:
                            strat = SymbolSwap(strat, country)
                        run = Run(label, role, w.name, bps, country, strat.name, dict(strat.params),
                                  self._kind(pr, rerun, role, w, bps), uni)
                        run.notes = self._notes(pr, run)
                        if w.name == "DEV":
                            dd, notes = R._total_return_benchmark(data, "")
                            if notes:
                                run.notes += " " + notes
                            default_start = w.start == pd.Timestamp(P.WINDOWS["DEV"][0])
                            dr = R.run_dev(strat, dd, start="auto" if default_start else w.start, end=w.end,
                                           slippage_bps=bps, log=False, benchmark_total_return=False, rf="auto")
                            run.eq, run.beq, run.res, run.m, run.bm = (dr.equity, dr.bench_equity, dr.result,
                                                                        dr.metrics, dr.bench_metrics)
                            used = dd
                        else:
                            used, run.res, run.beq = evaluate_window(strat, data, w.start, w.end, bps)
                            run.eq = run.res.equity
                        if run.eq.index.max() >= P.HOLDOUT_START:
                            raise RunnerRefused("a run produced rows inside the holdout")   # defensive
                        daily_metrics(run, used, "auto", pr.gate_bps, pr.speed_limit_basis)
                        runs.append(run)
                        self.log(f"[runner]   {run.label:<14} {w.name}{'/' + country if country else ''} "
                                 f"@{bps:g}: Sharpe {run.metrics['sharpe']:.3f} (SPY {run.bench['sharpe']:.3f})")
        return runs

    def _deep(self, pr: P.Prereg, w: P.Window, rerun: bool) -> list[Run]:
        from alpha_bot.backtest import monthly_proxy as mp
        from alpha_bot.backtest.stress import run_strategy
        from alpha_bot.data import deephist as dh

        d = self.provider.deep(w.end)
        mon = d["monthly"]
        panels = dh.equity_panels(d["daily_equity"], d["cash_daily"], start=f"{w.start.year - 10}-01-01",
                                  end=str(w.end.date()))
        assert_pre_holdout(panels, "DEEPHIST")
        self.fingerprints["DEEPHIST"] = fingerprint(panels)
        a, b = str(w.start.date()), str(w.end.date())
        rc = dh.tbill_monthly(mon["CASH"], d.get("rf_french"))   # French RF before DTB3 starts (1954-02)
        mkt = mon["EQUITY"].loc[a:b].dropna()
        bst = mp.stats(mkt, a, b)
        out = []
        for bps in w.bps:
            for label, role, cls, params in self._specs(pr, w):
                strat = cls(**params)
                res = run_strategy(strat, panels, slippage_bps=bps)
                me = res.equity.groupby(res.equity.index.to_period("M")).last()
                me.index = me.index.to_timestamp("M")
                r = me.pct_change().loc[a:b].dropna()
                st = mp.stats(r, a, b)
                run = Run(label, role, w.name, bps, None, f"deephist|{strat.name}", dict(strat.params),
                          self._kind(pr, rerun, role, w, bps), "ken_french_daily_mkt+fred_dtb3", monthly=True)
                run.notes = self._notes(pr, run)
                run.res = res
                run.metrics = {"sharpe": st["sharpe"], "sharpe_tbill": _excess_sharpe(r, rc, 12), "cagr": st["cagr"],
                               "vol": st["vol"], "max_drawdown": st["max_dd"], "abs_max_drawdown": abs(st["max_dd"]),
                               "turnover": res.annual_turnover, "psr_excess": float("nan"),
                               "sharpe_vs_bench": _excess_sharpe(r, mkt, 12), "dsr": float("nan"),
                               "speed_limit_pass": float("nan"), "speed_limit_cost": float("nan"),
                               "n_obs": float(len(r)), "period_start": str(r.index[0].date()),
                               "period_end": str(r.index[-1].date())}
                run.bench = {"sharpe": bst["sharpe"], "sharpe_tbill": _excess_sharpe(mkt, rc, 12),
                             "cagr": bst["cagr"], "vol": bst["vol"], "max_drawdown": bst["max_dd"],
                             "abs_max_drawdown": abs(bst["max_dd"])}
                run.row = {"strategy": run.strategy_name, "params": run.params, "kind": run.kind,
                           "period_start": run.metrics["period_start"], "period_end": run.metrics["period_end"],
                           "n_obs": len(r), "sharpe": round(st["sharpe"], 4), "cagr": round(st["cagr"], 5),
                           "total_return": round(st["total"], 5), "volatility": round(st["vol"], 5),
                           "max_drawdown": round(st["max_dd"], 5), "bench_sharpe": round(bst["sharpe"], 4),
                           "bench_cagr": round(bst["cagr"], 5), "skew": round(float(r.skew()), 4),
                           "kurtosis": round(float(r.kurt() + 3), 4), "slippage_bps": bps, "universe": run.universe,
                           "notes": run.notes}
                out.append(run)
        return out

    # ------------------------------------------------------------ registry match (before logging)
    def registry_match(self, runs: list[Run]) -> list[dict]:
        from alpha_bot.backtest import research as R
        from alpha_bot.backtest.validation import load_returns

        t = R.load_trials(self.registry)
        out = []
        if t.empty:
            return out
        for run in runs:
            if run.row is None:
                continue
            pj = json.dumps(run.params, sort_keys=True, default=str)
            sel = t[(t["strategy"] == run.strategy_name) & (t["params"].astype(str) == pj)
                     & (pd.to_numeric(t["slippage_bps"], errors="coerce") == float(run.bps))
                     & (t["period_start"].astype(str) == run.row["period_start"])
                     & (t["period_end"].astype(str) == run.row["period_end"])]
            if sel.empty:
                continue
            ref = sel.iloc[-1]
            diffs = {}
            for k in ("sharpe", "cagr", "max_drawdown", "n_obs"):
                a, b = _nan(run.row.get(k)), _nan(ref.get(k))
                diffs[k] = {"new": a, "registry": b, "ok": bool(abs(a - b) <= (0.5 if k == "n_obs" else MATCH_TOL))}
            ret_ok = None
            h = ref.get("returns_hash")
            if run.frame is not None and isinstance(h, str) and h:
                try:
                    old = load_returns(h, self.registry)
                    same_dates = len(old) == len(run.frame) and bool(
                        (pd.DatetimeIndex(old.index) == pd.DatetimeIndex(run.frame.index)).all())
                    ret_ok = bool(same_dates and float(np.max(np.abs(
                        old["ret"].to_numpy(dtype=float) - run.frame["ret"].to_numpy(dtype=float)))) <= RETURNS_TOL)
                except (OSError, ValueError, KeyError):
                    ret_ok = None
            out.append({"label": run.label, "window": run.window, "bps": run.bps, "country": run.country,
                        "strategy": run.strategy_name, "registry_timestamp": str(ref.get("timestamp")),
                        "registry_kind": str(ref.get("kind")), "metrics": diffs, "returns_identical": ret_ok,
                        "match": bool(all(v["ok"] for v in diffs.values()) and ret_ok is not False)})
        return out

    # ------------------------------------------------------------ logging + gates
    def log_runs(self, runs: list[Run]) -> None:
        from alpha_bot.backtest import research as R

        for run in runs:
            run.logged = R.log_trial(dict(run.row), self.registry, returns=run.frame)

    def gates(self, pr: P.Prereg, runs: list[Run]) -> dict:
        from alpha_bot.backtest import research as R
        from alpha_bot.backtest.validation import excess_matrix, load_returns, spa_test

        n_all, var_all = R.trial_stats(self.registry)
        for run in runs:
            if run.monthly or run.frame is None:
                continue
            r = run.frame["ret"]
            sk, ku = R.return_moments(r)
            run.metrics["dsr"] = R.deflated_sharpe(R.sharpe_per_period(r), len(r), n_all, var_all, sk, ku)
        t = R.load_trials(self.registry)
        tag, own = f"[family:{pr.family}]", f"[prereg:{pr.id}@"
        spa: dict[str, dict] = {}
        for w in pr.windows:
            if w.name in ("INTL", "DEEPHIST"):
                spa[w.name] = {"p": None, "p_volmatched": None, "members": [], "why": "not computed for "
                               f"{w.name} (one series per country / monthly data)"}
                continue
            bps = w.bps[0]
            fam = {r.label: r.frame for r in runs if r.window == w.name and r.bps == bps and r.frame is not None}
            main = next((r for r in runs if r.window == w.name and r.bps == bps and r.role == "main"), None)
            missing: list[dict] = []      # family registry rows whose saved returns are not on this venue
            if main is not None and not t.empty and "notes" in t.columns:
                sel = t[t["notes"].astype(str).str.contains(tag, regex=False)
                        & ~t["notes"].astype(str).str.contains(own, regex=False)
                        & (pd.to_numeric(t["slippage_bps"], errors="coerce") == float(bps))
                        & (t["period_start"].astype(str) == main.metrics["period_start"])
                        & (t["period_end"].astype(str) == main.metrics["period_end"])
                        & t["returns_hash"].notna()]
                for _, row in sel.drop_duplicates("returns_hash", keep="last").iterrows():
                    try:
                        fam[f"registry:{row['strategy']}#{row['returns_hash']}"] = load_returns(
                            str(row["returns_hash"]), self.registry)
                    except (OSError, ValueError):
                        missing.append({"strategy": str(row["strategy"]), "returns_hash": str(row["returns_hash"]),
                                        "kind": str(row.get("kind", ""))})
            # A family trial whose returns are not here (e.g. a fresh GitHub runner: the return store is a cache
            # scoped to each research branch) would silently shrink the SPA family and bias p down: fail closed.
            # Missing `rerun` rows (identical re-runs, not trials) are only listed.
            lost = [m for m in missing if m["kind"] not in R.NOT_TRIALS]
            if lost:
                spa[w.name] = {"p": None, "p_volmatched": None, "members": sorted(fam), "missing": missing,
                               "why": f"{len(lost)} family trial series of the registry have no saved returns on "
                                      "this venue, so the family SPA would be incomplete (fail closed); "
                                      "run where the return store has them"}
                continue
            try:
                s = spa_test(excess_matrix(fam), n_boot=self.spa_boot, seed=0)
                sv = spa_test(excess_matrix(fam, "vol_matched"), n_boot=self.spa_boot, seed=0, mode="vol_matched")
                spa[w.name] = {"p": s.p_spa_consistent, "p_volmatched": sv.p_spa_consistent, "best": s.best,
                               "members": sorted(fam), "n_obs": s.n_obs, "block_length": s.block_length,
                               "bps": bps, "missing": missing}
            except ValueError as e:
                spa[w.name] = {"p": None, "p_volmatched": None, "members": sorted(fam), "why": str(e),
                               "missing": missing}
        return {"n_trials": n_all, "sr_variance": var_all, "spa": spa}

    # ------------------------------------------------------------ bars
    @staticmethod
    def _cmp(a: float, op: str, b: float) -> bool:
        if not (math.isfinite(a) and math.isfinite(b)):
            return False
        return {">=": a >= b, ">": a > b, "<=": a <= b, "<": a < b, "==": abs(a - b) <= 1e-12}[op]

    def bars(self, pr: P.Prereg, runs: list[Run], gates: dict) -> list[dict]:
        out = []
        for bar in pr.bars:
            w = pr.window(bar.window)
            bps = bar.bps if bar.bps is not None else w.bps[0]
            mains = [r for r in runs if r.window == w.name and r.bps == bps and r.role == "main"]
            checks = []
            for r in mains:
                if bar.metric in P.WINDOW_METRICS:
                    v = gates["spa"].get(w.name, {}).get("p" if bar.metric == "spa_p" else "p_volmatched")
                    lhs = _nan(v)
                else:
                    lhs = _nan(r.metrics.get(bar.metric))
                if bar.ref is None:
                    rhs = float(bar.value)
                else:
                    who, _, met = bar.ref.partition(".")
                    if who == "bench":
                        base = _nan(r.bench.get(met))
                    else:
                        c = next((x for x in runs if x.label == who and x.key == r.key), None)
                        base = _nan(c.metrics.get(met)) if c else float("nan")
                    rhs = base * bar.times + bar.plus
                checks.append({"country": r.country, "lhs": lhs, "rhs": rhs, "ok": self._cmp(lhs, bar.op, rhs)})
            if w.name == "INTL":
                need = bar.min_count or len(checks)
                n_ok = sum(c["ok"] for c in checks)
                ok = bool(checks) and n_ok >= need
                detail = f"{n_ok}/{len(checks)} countries (need {need})"
            else:
                ok = bool(checks) and all(c["ok"] for c in checks)
                detail = (f"{checks[0]['lhs']:.4f} {bar.op} {checks[0]['rhs']:.4f}" if checks else "no run")
            out.append({"bar": bar.describe(), "ok": bool(ok), "detail": detail, "checks": checks})
        if pr.plateau:   # TEMPLATE §5: every neighbour must clear the primary PSR bar minus 0.10
            w0 = pr.windows[0]
            psr_bars = [b for b in pr.bars if b.window == w0.name and b.metric == "psr_excess" and b.ref is None
                        and b.op in (">=", ">")]
            neigh = [r for r in runs if r.role == "plateau"]
            if psr_bars and neigh:
                floor = max(float(b.value) for b in psr_bars) - PLATEAU_PSR_DROP
                checks = [{"label": r.label, "lhs": r.metrics["psr_excess"], "rhs": floor,
                           "ok": self._cmp(r.metrics["psr_excess"], ">=", floor)} for r in neigh]
                out.append({"bar": f"{w0.name}: plateau, every neighbour psr_excess >= {floor:.2f} (TEMPLATE §5)",
                            "ok": all(c["ok"] for c in checks),
                            "detail": f"{sum(c['ok'] for c in checks)}/{len(checks)} neighbours", "checks": checks})
        return out

    # ------------------------------------------------------------ main entry
    def run(self, dry_run: bool = False) -> dict:
        os.environ[RESEARCH_ONLY_ENV] = "1"          # no broker order can be sent from this process
        pr, commit, rel, prior = self.preflight()
        rerun = pr.kind == "rerun" or prior is not None
        if dry_run:
            return {"id": pr.id, "valid": True, "prereg_commit": commit, "would_be_rerun": rerun,
                    "windows": [w.name for w in pr.windows]}
        runs = self.execute(pr, rerun)
        match = self.registry_match(runs)
        self.log_runs(runs)
        gates = self.gates(pr, runs)
        bars = self.bars(pr, runs, gates)
        verdict = "PASS" if bars and all(b["ok"] for b in bars) else "FAIL"
        now = datetime.now(UTC).isoformat(timespec="seconds")
        result = self.result(pr, rel, commit, rerun, runs, match, gates, bars, verdict, now)
        self.write(pr, result)
        record_run(pr, rel, commit, self.research_dir, verdict, now)
        return result

    def result(self, pr, rel, commit, rerun, runs, match, gates, bars, verdict, now) -> dict:
        def clean(x: Any) -> Any:
            if isinstance(x, dict):
                return {str(k): clean(v) for k, v in x.items()}
            if isinstance(x, list | tuple):
                return [clean(v) for v in x]
            if isinstance(x, float | np.floating):
                return None if not math.isfinite(float(x)) else float(x)
            if isinstance(x, np.integer):
                return int(x)
            if isinstance(x, np.bool_):
                return bool(x)
            return x

        rr = [{"label": r.label, "role": r.role, "window": r.window, "bps": r.bps, "country": r.country,
               "strategy": r.strategy_name, "params": r.params, "kind": r.kind, "metrics": r.metrics,
               "bench": r.bench, "returns_hash": (r.logged or {}).get("returns_hash")} for r in runs]
        n_trials_added = sum(1 for r in runs if r.kind != "rerun")
        return clean({
            "id": pr.id, "prereg": rel, "prereg_sha256": pr.sha256, "prereg_commit": commit, "kind": pr.kind,
            "family": pr.family, "rerun": rerun, "rerun_of": pr.rerun_of, "strategy": pr.strategy,
            "params": pr.params, "free_params": list(pr.free_params), "git_sha": head_sha(self.repo),
            "run_at": now, "verdict": verdict, "bars": bars, "gates": gates, "runs": rr,
            "registry_match": match, "reproduced": (all(m["match"] for m in match) if match else None),
            "rows_logged": len(runs), "trials_added": n_trials_added, "data_fingerprints": self.fingerprints,
            "family_rebuild": self.rebuild_report, "venue": venue()})

    def write(self, pr: P.Prereg, res: dict) -> None:
        d = self.research_dir / "results"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{pr.id}.json").write_text(json.dumps(res, indent=1, sort_keys=False) + "\n")
        (d / f"{pr.id}.md").write_text(render_markdown(res))


def venue() -> str:
    """Where the run happened (results json): $ALPHA_BOT_RESEARCH_VENUE (e.g. routine_sandbox, set by
    scripts/research_dispatch.py sandbox-run), else github_actions / local."""
    v = os.environ.get(VENUE_ENV, "").strip()
    if v and len(v) <= 32 and v.replace("_", "").isalnum() and v == v.lower():
        return v
    return "github_actions" if os.environ.get("GITHUB_ACTIONS") == "true" else "local"


def _f(x: Any, nd: int = 3) -> str:
    return "n/a" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def render_markdown(res: dict) -> str:
    L = [f"# Research result: `{res['id']}` → **{res['verdict']}**", "",
         f"- Pre-registration: `{res['prereg']}` (sha256 `{res['prereg_sha256'][:12]}`, committed in "
         f"`{res['prereg_commit'][:12]}`); kind `{res['kind']}`, family `{res['family']}`"
         + (f"; re-run of `{res['rerun_of']}`" if res.get("rerun_of") else ""),
         f"- Strategy `{res['strategy']}` params `{json.dumps(res['params'], sort_keys=True)}`; free params "
         f"{res['free_params'] or 'none'}",
         f"- Code `{res['git_sha']}`, run {res['run_at']} on {res['venue']}; {res['rows_logged']} registry rows "
         f"({res['trials_added']} trials, the rest `rerun`); registry N = {res['gates']['n_trials']} trials",
         "- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).",
         "", "## Bars (pre-registered; PASS needs all)", "", "| Bar | Result | Detail |", "|---|---|---|"]
    for b in res["bars"]:
        L.append(f"| {b['bar']} | {'✅' if b['ok'] else '❌'} | {b['detail']} |")
    L += ["", "## Runs vs SPY buy-and-hold (same dates, same costs)", "",
          "| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | "
          "PSR(excess) | DSR | Speed limit | Kind |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        m, b = r["metrics"], r["bench"]
        where = r["window"] + (f"/{r['country']}" if r["country"] else "")
        sl = "n/a" if m.get("speed_limit_pass") is None else ("pass" if m["speed_limit_pass"] else "FAIL")
        L.append(f"| {r['label']} | {where} | {r['bps']:g} | {m.get('period_start')} → {m.get('period_end')} | "
                 f"{_f(m.get('sharpe'))} | {_f(b.get('sharpe'))} | {_f(m.get('sharpe_tbill'))} | "
                 f"{_f(m.get('cagr'), 4)} | {_f(b.get('cagr'), 4)} | {_f(m.get('max_drawdown'))} | "
                 f"{_f(b.get('max_drawdown'))} | {_f(m.get('psr_excess'))} | {_f(m.get('dsr'))} | {sl} | {r['kind']} |")
    L += ["", "## Gates (CLAUDE.md §6)", ""]
    for w, s in res["gates"]["spa"].items():
        if s.get("p") is None:
            L.append(f"- Hansen SPA {w}: not computed ({s.get('why', '')})")
        else:
            L.append(f"- Hansen SPA {w} @{s['bps']:g} bps over {len(s['members'])} family series: p(SPA_c) = "
                     f"{s['p']:.3f} (vol-matched {s['p_volmatched']:.3f}); members {', '.join(s['members'])}")
        if s.get("missing"):
            L.append(f"  - {len(s['missing'])} family registry row(s) had no saved returns here: "
                     + ", ".join(f"{m['strategy']} ({m['kind']})" for m in s["missing"]))
    if res["registry_match"]:
        L += ["", "## Registry match (identical specs already in research/trials.csv)", "",
              "| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | "
              "Returns identical | Match |", "|---|---|---|---|---|---|---|---|"]
        for x in res["registry_match"]:
            mm = x["metrics"]
            where = x["window"] + (f"/{x['country']}" if x["country"] else "")
            L.append(f"| {x['label']} | {where} | {x['bps']:g} | {_f(mm['sharpe']['new'], 4)} / "
                     f"{_f(mm['sharpe']['registry'], 4)} | {_f(mm['cagr']['new'], 5)} / {_f(mm['cagr']['registry'], 5)}"
                     f" | {_f(mm['max_drawdown']['new'], 5)} / {_f(mm['max_drawdown']['registry'], 5)} | "
                     f"{x['returns_identical']} | {'✅' if x['match'] else '❌'} |")
        L.append("")
        L.append(f"**Reproduced:** {res['reproduced']}")
    L += ["", f"Data fingerprints: `{json.dumps(res['data_fingerprints'], sort_keys=True)}`", ""]
    return "\n".join(L)


# ===================================================================== CLI
def status(research_dir: Path | None = None, prereg_dir: Path | None = None) -> list[dict]:
    from alpha_bot.backtest import research as R

    rd = Path(research_dir) if research_dir else R.research_dir()
    pd_ = Path(prereg_dir) if prereg_dir else rd / "prereg"
    done = {r["path"]: r for r in read_runs(rd)}
    out = []
    for p in sorted(pd_.glob("*.md")):
        if p.name == "TEMPLATE.md":
            continue
        try:
            P.split_front_matter(p.read_text())
        except P.PreregError:
            continue
        rel = os.path.relpath(p.resolve(), (rd.parent).resolve())
        errs = P.validate(p)
        r = done.get(rel)
        out.append({"path": rel, "valid": not errs, "errors": errs, "runs": int(r["runs"]) if r else 0,
                    "last_verdict": r["last_verdict"] if r else None})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a committed pre-registration")
    r.add_argument("prereg")
    r.add_argument("--dry-run", action="store_true", help="all refusal checks, no backtest, nothing logged")
    r.add_argument("--no-rebuild", action="store_true",
                   help="don't recompute missing family return series from their committed preregs")
    v = sub.add_parser("validate", help="schema check only")
    v.add_argument("prereg", nargs="+")
    sub.add_parser("status", help="every front-matter prereg and whether it has run")
    a = ap.parse_args(argv)
    os.environ[RESEARCH_ONLY_ENV] = "1"
    np.seterr(all="ignore")
    if a.cmd == "validate":
        bad = 0
        for p in a.prereg:
            errs = P.validate(p)
            print(f"{p}: {'OK' if not errs else 'INVALID'}")
            for e in errs:
                print(f"  - {e}")
            bad += bool(errs)
        return 2 if bad else 0
    if a.cmd == "status":
        print(json.dumps(status(), indent=1))
        return 0
    try:
        res = Runner(a.prereg, rebuild_family=not a.no_rebuild).run(dry_run=a.dry_run)
    except (RunnerRefused, P.PreregError) as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    if a.dry_run:
        print(json.dumps(res, indent=1))
        return 0
    print(f"\nVERDICT {res['id']}: {res['verdict']}  (reproduced: {res['reproduced']}; registry N = "
          f"{res['gates']['n_trials']})")
    for b in res["bars"]:
        print(f"  {'PASS' if b['ok'] else 'FAIL'}  {b['bar']}  [{b['detail']}]")
    print(f"wrote research/results/{res['id']}.md and .json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
