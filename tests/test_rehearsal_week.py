"""Offline end-to-end REHEARSAL of the first paper week (Mon 2026-11-02 → Mon 2026-11-09) for the 7 trading
slots of config/paper_slots.yml (1, 2, 3, 5, 6, 8, 9), each with its real strategy, its real slot options
(collar, order style, reconcile-only days, cost log) and its own Alpaca-paper-like `FakeBroker`
(`PaperFillModel`: opening-quote fills, seeded random partials, remainder canceled 30 s after the open;
slot9 at max_margin_multiplier = 1, the others at 4 as probed).

Bars: the real cached daily bars under ~/alpha-bot/data/cache/bulk_all (read-only) through Fri 2026-10-30
where they exist, else seeded synthetic history; the rehearsal days are synthetic (market scenario below).
The stock slots' universes are a deterministic subset of the real cached 2026-10-30 universe files, and their
EDGAR inputs are deterministic fakes with the providers' output shapes (no network).

Timeline (ET; GitHub crons 12:50 / 13:50 UTC = 07:50 / 08:50 EST):
  Mon 11-02  07:50 every slot + a racing second runner on a stale copy of the state; 08:50 retry (no-op);
             open: random partial fills; 16:30 monitor (self-test dry run, heartbeat, tiers, crosscheck off),
             combined health + bands, dashboard
  Tue 11-03  gap-up open (+1.2% market): reconciliation, repair of the partial fills
  Wed 11-04  -3% close
  Thu 11-05  data missing at 07:50 (SPY's Wednesday bar not served yet) → abort; 08:50 retry succeeds
  Fri 11-06  GitHub never runs: the Mac fallback (ops/fallback.py, morning phase, in-process runner)
             first in --dry-run, then for real; GitHub's very late run arrives after it; weekly digests
  Mon 11-09  07:50 reconciles Friday's fills

Invariants asserted (tests below): no duplicate orders, no negative cash, no false HALT_SAFE / DEGRADE,
state persists and reconciles every morning, reports / health / dashboard written.
Known bugs found by the rehearsal are `xfail(strict=True)` with a repro, so the suite stays green and flips
when they are fixed. The harness (`Desk`) is reused by tests/test_rehearsal_scenarios.py.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import zlib
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from alpha_bot.execution import live as live_mod
from alpha_bot.execution.base import AssetInfo
from alpha_bot.execution.fake import NY, FakeBroker, PaperFillModel
from alpha_bot.execution.slots import load_slots
from alpha_bot.execution.state import load_state, state_path
from alpha_bot.monitor.records import NYSE_HOLIDAYS

CACHE = Path(os.environ.get("ALPHA_BOT_REHEARSAL_CACHE") or Path.home() / "alpha-bot" / "data" / "cache")  # read-only
BULK = CACHE / "bulk_all"
LIVE = CACHE / "live"
CFG = load_slots()
TRADING = list(CFG.trading_slots())                    # slot1 2 3 5 6 8 9
FIRST_REAL = date(2020, 1, 2)
LAST_REAL = date(2026, 10, 30)
WORLD_END = date(2026, 12, 4)

ETF_BETA = {"SPY": 1.0, "EFA": 0.8, "IEF": -0.1, "TLT": -0.25, "BIL": 0.0, "GLD": 0.1, "DBC": 0.3}
ETF_VOL = {"SPY": 0.002, "EFA": 0.003, "IEF": 0.002, "TLT": 0.004, "BIL": 0.00005, "GLD": 0.004, "DBC": 0.005}
LEVERED = {"UPRO": ("SPY", 3), "EFO": ("EFA", 2), "TYD": ("IEF", 3), "TMF": ("TLT", 3), "UGL": ("GLD", 2)}
# market (gap at the open, close-to-close) per rehearsal session; other synthetic sessions are quiet
MON, TUE, WED, THU, FRI = (date(2026, 11, d) for d in (2, 3, 4, 5, 6))
NEXT_MON = date(2026, 11, 9)
SCENARIO = {MON: (0.001, 0.004), TUE: (0.012, 0.014), WED: (0.0, -0.03), THU: (-0.002, 0.006),
            FRI: (0.001, 0.003)}
N_TOP, N_BAND = 150, 220                                # universe subsets (real files have 500 / 1,500 names)


# ====================================================================== world: bars, calendar, universes
def _rng(*key) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32("|".join(map(str, key)).encode()))


def _real(sym: str) -> pd.DataFrame | None:
    p = BULK / f"{sym}.pkl"
    if not p.exists():
        return None
    try:
        df = pd.read_pickle(p)
    except Exception:  # noqa: BLE001 - a bad cache file just means synthetic bars
        return None
    df = df[["open", "high", "low", "close", "volume"]].astype(float)
    df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
    return df.loc[pd.Timestamp(FIRST_REAL):pd.Timestamp(LAST_REAL)]


def _synthetic(sym: str, sessions: pd.DatetimeIndex, start: float, vol: float) -> pd.DataFrame:
    g = _rng("hist", sym)
    r = g.normal(0.0003, vol, len(sessions))
    close = start * np.exp(np.cumsum(r))
    op = np.r_[close[0], close[:-1]] * (1 + g.normal(0, vol / 3, len(sessions)))
    hi = np.maximum(op, close) * (1 + np.abs(g.normal(0, vol / 2, len(sessions))))
    lo = np.minimum(op, close) * (1 - np.abs(g.normal(0, vol / 2, len(sessions))))
    return pd.DataFrame({"open": op, "high": hi, "low": lo, "close": close,
                         "volume": g.uniform(5e5, 5e6, len(sessions))}, index=sessions)


@dataclass
class World:
    bars: dict[str, pd.DataFrame]
    sessions: pd.DatetimeIndex
    holidays: set[date]
    top: list[str]
    band: list[str]
    real: set[str]

    def open_of(self, d: date) -> dict[str, float]:
        ts = pd.Timestamp(d)
        return {s: float(df.at[ts, "open"]) for s, df in self.bars.items() if ts in df.index}

    def close_of(self, d: date) -> dict[str, float]:
        ts = pd.Timestamp(d)
        return {s: float(df.at[ts, "close"]) for s, df in self.bars.items() if ts in df.index}

    def col(self, d: date, c: str) -> dict[str, float]:
        ts = pd.Timestamp(d)
        return {s: float(df.at[ts, c]) for s, df in self.bars.items() if ts in df.index}


def _extend(df: pd.DataFrame, future: pd.DatetimeIndex, sym: str, beta: float, vol: float) -> pd.DataFrame:
    g = _rng("future", sym)
    rows, prev = [], float(df["close"].iloc[-1])
    for ts in future:
        mg, mc = SCENARIO.get(ts.date(), (0.0, 0.0005))
        gap = beta * mg + g.normal(0, vol / 2)
        cc = beta * mc + g.normal(0, vol)
        op, cl = prev * (1 + gap), prev * (1 + cc)
        hi, lo = max(op, cl) * (1 + abs(g.normal(0, vol / 2))), min(op, cl) * (1 - abs(g.normal(0, vol / 2)))
        rows.append((op, hi, lo, cl, float(df["volume"].iloc[-60:].median())))
        prev = cl
    ext = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=future)
    return pd.concat([df, ext])


def _lever(under: pd.DataFrame, k: float, real: pd.DataFrame | None) -> pd.DataFrame:
    """A daily-reset k× fund: real history where cached, then chained k× the underlying's returns."""
    base = real if real is not None and len(real) else None
    start_ts = base.index[-1] if base is not None else under.index[0]
    px = float(base["close"].iloc[-1]) if base is not None else 50.0
    u = under.loc[start_ts:]
    rows = []
    for i in range(1, len(u)):
        pc, o, c = float(u["close"].iloc[i - 1]), float(u["open"].iloc[i]), float(u["close"].iloc[i])
        op, cl = px * (1 + k * (o / pc - 1)), px * (1 + k * (c / pc - 1))
        rows.append((op, max(op, cl), min(op, cl), cl, 1e6))
        px = cl
    ext = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=u.index[1:])
    return pd.concat([base, ext]) if base is not None else ext


def _universe_file(name: str) -> list[str] | None:
    p = LIVE / name
    try:
        return sorted(json.loads(p.read_text())) if p.exists() else None
    except (OSError, ValueError):
        return None


_WORLD: World | None = None


def build_world() -> World:
    """Cached per process (read-only afterwards)."""
    global _WORLD
    if _WORLD is not None:
        return _WORLD
    spy = _real("SPY")
    if spy is not None and len(spy) > 1000:
        hist = spy.index
        allw = pd.bdate_range(FIRST_REAL, LAST_REAL)
        holidays = {d.date() for d in allw if d not in hist}
    else:
        holidays = {d for d in NYSE_HOLIDAYS if d.year >= 2020}
        hist = pd.DatetimeIndex([d for d in pd.bdate_range(FIRST_REAL, LAST_REAL) if d.date() not in holidays])
    holidays |= {d for d in NYSE_HOLIDAYS if d > LAST_REAL}
    future = pd.DatetimeIndex([d for d in pd.bdate_range(LAST_REAL + timedelta(days=1), WORLD_END)
                               if d.date() not in holidays])
    bars, real = {}, set()

    def add(sym: str, beta: float, vol: float, start: float) -> None:
        df = _real(sym)
        ok = df is not None and len(df) >= 450 and df.index[-1].date() == LAST_REAL
        if ok:
            real.add(sym)
            df = df.reindex(hist).ffill().dropna()
        else:
            df = _synthetic(sym, hist, start, vol)
        bars[sym] = _extend(df, future, sym, beta, vol)

    for s, b in ETF_BETA.items():
        add(s, b, ETF_VOL[s], 100.0)
    for s, (u, k) in LEVERED.items():
        r = _real(s)
        bars[s] = _lever(bars[u], k, r)
        if r is not None:
            real.add(s)

    def pick(files: list[str] | None, n: int, prefix: str) -> list[str]:
        if files:
            step = max(len(files) // n, 1)
            cands = files[::step]
            got = [c for c in cands if (BULK / f"{c}.pkl").exists()]
            if len(got) >= n // 2:
                return got[:n]
        return [f"{prefix}{i:03d}" for i in range(n)]

    top = pick(_universe_file("universe_top500_2026-10-30.json"), N_TOP, "LC")
    band = pick(_universe_file("universe_ranks501-2000_2026-10-30.json"), N_BAND, "SM")
    for s in top + band:
        g = _rng("beta", s)
        add(s, float(g.uniform(0.6, 1.5)), 0.006 if s in band else 0.004, float(g.uniform(20, 300)))
    top = [s for s in top if s in bars and len(bars[s]) >= 450]
    band = [s for s in band if s in bars and len(bars[s]) >= 450]
    sessions = hist.union(future)
    _WORLD = World(bars, sessions, holidays, top, band, real)
    return _WORLD


# ====================================================================== data source, inputs, clock
class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now


class RehearsalData:
    """`LiveDataSource` over the world's bars. Only bars of sessions that have CLOSED by the clock are served
    (no look-ahead even if the engine asked); `hide` drops (symbol, session) rows to model late/missing data."""

    def __init__(self, world: World, clock: Clock) -> None:
        self.w, self.clock = world, clock
        self.hide: set[tuple[str, date]] = set()
        self.calls: list[tuple] = []
        self.universe_asof: list[tuple[str, date]] = []

    def _visible_end(self) -> pd.Timestamp:
        n = self.clock.now.astimezone(NY)
        cut = pd.Timestamp(n.date()) if n.time() >= time(16, 0) else pd.Timestamp(n.date()) - pd.Timedelta(days=1)
        return cut

    def daily_bars(self, symbols, start, end, adjustment="all"):
        self.calls.append((len(symbols), start, end, adjustment))
        e = min(pd.Timestamp(end), self._visible_end())
        out = {}
        for s in symbols:
            df = self.w.bars.get(s)
            if df is None:
                continue
            part = df.loc[pd.Timestamp(start):e]
            drop = [pd.Timestamp(d) for (x, d) in self.hide if x == s]
            if drop:
                part = part.drop(index=[d for d in drop if d in part.index])
            if not part.empty:
                out[s] = part
        return out

    def corporate_action_symbols(self, symbols, start, end):
        return set()

    def universe(self, n, asof, sessions):
        self.universe_asof.append(("top", asof))
        return list(self.w.top)

    def universe_band(self, lo, hi, asof, sessions):
        self.universe_asof.append(("band", asof))
        return list(self.w.band)


INPUT_CALLS: list[tuple[str, pd.Timestamp, pd.Timestamp]] = []


def _rows(panels, asof) -> pd.DatetimeIndex:
    idx = panels.index[panels.index <= pd.Timestamp(asof)]
    s = idx.to_series()
    return pd.DatetimeIndex(s.groupby(idx.to_period("M")).max().values)


def _panel(kind: str, rows: pd.DatetimeIndex, syms: list[str], lo: float, hi: float) -> pd.DataFrame:
    out = {}
    for s in syms:
        g = _rng("input", kind, s)
        base = g.uniform(lo, hi)
        out[s] = base + g.normal(0, (hi - lo) * 0.05, len(rows))
    return pd.DataFrame(out, index=rows)


def _flag(kind: str, rows: pd.DatetimeIndex, syms: list[str], p: float) -> pd.DataFrame:
    return pd.DataFrame({s: (_rng("flag", kind, s).random(len(rows)) < p).astype(float) for s in syms}, index=rows)


def fake_live_fundamentals(panels=None, asof=None, symbols=None, *, prices=None, opp_insider=False, **kw):
    rows = _rows(panels, asof)
    INPUT_CALLS.append(("fundamentals", pd.Timestamp(asof), rows.max()))
    syms = sorted(symbols)
    sig = {"gross_profitability": _panel("gp", rows, syms, 0.0, 0.6),
           "accruals": _panel("acc", rows, syms, -0.1, 0.1),
           "net_issuance": _panel("iss", rows, syms, -0.05, 0.1)}
    if opp_insider:
        sig["insider_opp"] = _flag("ins", rows, syms, 0.1)
    return {"signals": sig, "meta": {"rows": rows, "fake": True}}


def fake_live_stmom_inputs(panels=None, asof=None, symbols=None, *, prices=None, **kw):
    rows = _rows(panels, asof)
    INPUT_CALLS.append(("stmom", pd.Timestamp(asof), rows.max()))
    syms = sorted(symbols)
    shares = _panel("shares", rows, syms, 2e8, 3e9).abs()
    close = panels.close.reindex(index=rows, columns=syms)
    nonfin = pd.DataFrame({s: [zlib.crc32(s.encode()) % 7 != 0] * len(rows) for s in syms}, index=rows)
    return {"shares": shares, "mcap": shares * close, "non_financial": nonfin}


def fake_live_smallmid_inputs(panels=None, asof=None, symbols=None, **kw):
    base = fake_live_fundamentals(panels, asof, symbols, opp_insider=True)
    rows = base["meta"]["rows"]
    INPUT_CALLS[-1] = ("smallmid", pd.Timestamp(asof), rows.max())
    base["signals"]["activist_13d"] = _flag("13d", rows, sorted(symbols), 0.03)
    return base


def frozen_datetime(clock: Clock):
    class FrozenDT(datetime):
        @classmethod
        def now(cls, tz=None):
            n = clock.now
            return n.astimezone(tz) if tz is not None else n.astimezone().replace(tzinfo=None)
    return FrozenDT


FROZEN_MODULES = ("alpha_bot.execution.live", "alpha_bot.monitor.run", "alpha_bot.monitor.combined",
                  "alpha_bot.monitor.dashboard", "alpha_bot.monitor.flags", "alpha_bot.ops.fallback")


def patch_world(mp: pytest.MonkeyPatch, clock: Clock) -> None:
    import importlib

    import alpha_bot.data.live_inputs as li
    fdt = frozen_datetime(clock)
    for m in FROZEN_MODULES:
        mp.setattr(importlib.import_module(m), "datetime", fdt)
    mp.setattr(li, "live_fundamentals", fake_live_fundamentals)
    mp.setattr(li, "live_stmom_inputs", fake_live_stmom_inputs)
    mp.setattr(li, "live_smallmid_inputs", fake_live_smallmid_inputs)
    mp.setattr(live_mod._time, "sleep", lambda s: None)
    import alpha_bot.execution.slots as slots_mod
    real_load = slots_mod.load_slots
    mp.setattr(slots_mod, "load_slots", lambda path=None: CFG if path is None else real_load(path))  # parse once
    mp.delenv("ALPHA_BOT_KILL_SWITCH", raising=False)
    for k in ("PAPER_STRATEGY", "PAPER_PARAMS", "PAPER_SYMBOLS", "GITHUB_RUN_ID"):
        mp.delenv(k, raising=False)


# ====================================================================== the desk: brokers + runs
ETF_NAMES = set(ETF_BETA) | set(LEVERED)
FAKE_KEYS = {k: f"fake-{k.lower()}" for s in CFG.slots.values() for k in (s.key_env, s.secret_env)}


def _assets(world: World) -> dict[str, AssetInfo]:
    return {s: AssetInfo(s, True, True, f"{s} Fund ETF" if s in ETF_NAMES else f"{s} Inc Common Stock")
            for s in world.bars}


def _spreads(world: World) -> tuple[tuple[str, float], ...]:
    out = [(s, 1.0) for s in ("SPY", "BIL", "IEF", "EFA", "TLT", "GLD")] + [(s, 4.0) for s in LEVERED]
    out += [(s, 6.0) for s in world.top] + [(s, 15.0) for s in world.band]
    return tuple(out)


@dataclass
class Desk:
    root: Path
    world: World
    clock: Clock
    data: RehearsalData
    brokers: dict[str, FakeBroker]
    reports: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    monitors: dict[str, list[dict]] = field(default_factory=lambda: defaultdict(list))
    cash_log: list[tuple[str, str, float]] = field(default_factory=list)
    events: list[str] = field(default_factory=list)

    @classmethod
    def create(cls, root: Path, clock: Clock, slots=TRADING, seed: int = 11, multiplier: dict | None = None,
               fill_model: dict | None = None, cash: dict | None = None) -> Desk:
        w = build_world()
        brokers = {}
        for i, s in enumerate(slots):
            fm = (fill_model or {}).get(s) or PaperFillModel(spread_by_symbol=_spreads(w), seed=seed + i)
            # slot9: max_margin_multiplier = 1 → order buying power = cash net of open buys' reservations at their
            # limits (the fake's reservation model). The other paper accounts are at 4 (probed): Alpaca's margin
            # buying power is then several times equity and never binds these plans → no model (None), which the
            # engine treats as ample. (The fake's `cash × multiplier` would wrongly bind a fully invested
            # multiplier-4 account on a daily rebalance whose sells haven't filled yet.)
            m = (multiplier or {}).get(s, 1 if s == "slot9" else None)
            c = (cash or {}).get(s, 100_000.0 if s == "slot1" else 1_000_000.0)
            brokers[s] = FakeBroker(cash=c, now=clock.now, assets=_assets(w), holidays=w.holidays,
                                    margin_multiplier=m, fill_model=fm)
        return cls(root, w, clock, RehearsalData(w, clock), brokers)

    # ---------------------------------------------------------------- clock
    def at(self, d: date, hh: int, mm: int, ss: int = 0) -> None:
        self.clock.now = datetime.combine(d, time(hh, mm, ss), NY)
        for b in self.brokers.values():
            b.advance(self.clock.now)

    # ---------------------------------------------------------------- engine
    def args(self, slot: str, root: Path, execute: bool, extra=()):
        p = live_mod.build_parser()
        a = p.parse_args(["--slot", slot, "--root", str(root), "--execute" if execute else "--dry-run",
                          "--cache-dir", str(self.root.parent / "cache" / slot), *extra])
        return a

    def engine(self, slot: str, execute: bool = True, root: Path | None = None, argv: list[str] | None = None,
               ) -> dict:
        if argv is not None:
            a = live_mod.build_parser().parse_args(argv)
        else:
            a = self.args(slot, root or self.root, execute)
        s = live_mod.resolve_slot(a, env={})
        cfg = live_mod.config_from_args(a, s)
        cfg.retry_wait_s = 0.0
        b = self.brokers[s.name]
        if b.last_equity is None:
            b.last_equity = b.equity()
        rep = live_mod.LiveEngine(cfg, b, self.data, log=None).run()
        if cfg.execute and Path(cfg.state_dir).resolve().is_relative_to(self.root.resolve()):
            self.reports[s.name].append(rep)
        self.events.append(f"{self.clock.now:%a %H:%M} {s.name} {rep.get('mode')} {rep.get('status')} "
                           f"reason={rep.get('trade_reason') or rep.get('reason')} orders={len(rep.get('orders', []))}")
        return rep

    def morning(self, d: date, hh: int = 7, mm: int = 50, slots=None) -> dict[str, dict]:
        self.at(d, hh, mm)
        return {s: self.engine(s) for s in (slots or self.brokers)}

    # ---------------------------------------------------------------- market
    def open(self, d: date) -> None:
        self.at(d, 9, 30)
        w = self.world
        op, hi, lo = w.open_of(d), w.col(d, "high"), w.col(d, "low")
        for b in self.brokers.values():
            b.fill_at_open(op, highs=hi, lows=lo)
        self.at(d, 9, 31)
        for s, b in self.brokers.items():
            self.cash_log.append((str(d), s, b.cash))

    def close(self, d: date) -> None:
        self.at(d, 16, 0)
        for b in self.brokers.values():
            b.prices.update(self.world.close_of(d))       # last_equity stays at the previous close (Alpaca)

    def overnight(self) -> None:
        for b in self.brokers.values():
            b.last_equity = b.equity()

    # ---------------------------------------------------------------- monitor
    def selftest_dryrun(self, slot: str) -> int:
        """monitor.yml's self-test: engine --dry-run on a COPY of the slot's state (exit 1 only on error)."""
        tmp = self.root.parent / "selftest" / slot / str(self.clock.now.date())
        st, rp = tmp / "st", tmp / "rep"
        if (self.root / "state" / slot).is_dir():
            shutil.copytree(self.root / "state" / slot, st, dirs_exist_ok=True)
        rep = self.engine(slot, argv=["--slot", slot, "--dry-run", "--state-dir", str(st), "--report-dir", str(rp),
                                      "--cache-dir", str(self.root.parent / "cache" / slot)])
        return 1 if rep.get("status") == "error" else 0

    def monitor(self, d: date, slots=None, combined: bool = True, hhmm: tuple[int, int] = (16, 30)) -> dict[str, dict]:
        from alpha_bot.monitor.combined import run_combined
        from alpha_bot.monitor.dashboard import run_dashboard
        from alpha_bot.monitor.run import MonitorConfig, run_monitor

        self.at(d, *hhmm)                                    # monitor.yml: 21:30 UTC = 16:30 EST
        out = {}
        for s in (slots or self.brokers):
            slot = CFG.slot(s)
            drc = self.selftest_dryrun(s)
            mc = MonitorConfig(root=self.root, strategy=slot.strategy,
                               symbols=",".join(slot.symbols) if slot.symbols else None, slot=s, role=slot.role,
                               expect_from=slot.since, weekly="auto", tests_rc=0, dryrun_rc=drc, write=True,
                               wait_s=0.0, crosscheck=False)
            res = run_monitor(mc, self.brokers[s], self.data)
            res["dryrun_rc"] = drc
            self.monitors[s].append(res)
            out[s] = res
        if combined:
            out["_combined"] = run_combined(self.root, CFG, d, weekly="auto", write=True)
            out["_dashboard"] = run_dashboard(self.root, CFG, now=self.clock.now, repo_dir=None, write=True)
        return out

    # ---------------------------------------------------------------- inspection
    def state(self, slot: str) -> dict:
        s = CFG.slot(slot)
        return load_state(state_path(self.root / "state" / slot, s.strategy), s.strategy, s.params)

    def flags(self, slot: str) -> list[str]:
        return sorted(f for f in ("HALT_SAFE", "DEGRADE", "RESYNC", "KILL_SWITCH")
                      if (self.root / "state" / slot / f).exists())

    def orders_for(self, slot: str, d: date) -> list[dict]:
        tag = f"ab-{d:%Y%m%d}-"
        return [o for o in self.brokers[slot].orders.values() if o["client_order_id"].startswith(tag)]


# ====================================================================== the week (run once per module)
class InProcessRunner:
    """ops/fallback `Runner`: executes the paper job's exact argv in-process against the slot's FakeBroker
    (never a subprocess, never the network). Records argv and the env keys it was given."""

    def __init__(self, desk: Desk) -> None:
        self.desk = desk
        self.calls: list[tuple[list[str], list[str]]] = []

    def __call__(self, argv, env, cwd, timeout, out) -> int:
        self.calls.append((list(argv), sorted(k for k in env if "KEY" in k)))
        if "alpha_bot.execution.live" not in argv:
            return 0                                      # virtual forward tests: not part of this rehearsal
        i = argv.index("alpha_bot.execution.live")
        rep = self.desk.engine("", argv=argv[i + 1:])
        return 1 if rep.get("status") == "error" else 0


class StubRepo:
    """The fallback's paper-reports clone, without git: the checkout is the desk root, 'pushes' succeed."""

    TRACKED = ("state", "reports", "alerts", "health", "health.json")

    def __init__(self, path: Path) -> None:
        self.path, self.dropped, self.commits = path, [], []

    def fetch(self) -> None:
        from alpha_bot.ops.fallback import GitError
        raise GitError("offline rehearsal: no remote")

    def git(self, *a, check=True):
        class P:
            returncode, stdout, stderr = 0, "", ""
        return P()

    def local_commits(self) -> list[str]:
        return []

    def sync(self) -> str:
        return "offline rehearsal (stub repo)"

    def commit(self, paths, message) -> bool:
        self.commits.append((tuple(paths), message))
        return True

    def push(self) -> str:
        return "pushed (stub)"


def fallback(desk: Desk, d: date, hh: int, mm: int, dry_run: bool, tmp: Path, plan_only: bool = False):
    from alpha_bot.ops import fallback as fb

    desk.at(d, hh, mm)
    w = desk.world

    def cal(start, end):
        return [fb.Session(x.date(), datetime.combine(x.date(), time(9, 30), NY),
                           datetime.combine(x.date(), time(16, 0), NY))
                for x in w.sessions if start <= x.date() <= end]

    paths = fb.Paths(home=tmp / "fallback-home", python=Path("/nonexistent/python"),
                     log_file=tmp / "fallback-logs" / "fallback.log", env_file=tmp / "no.env")
    runner = InProcessRunner(desk)
    repo = StubRepo(desk.root)
    phase = "evening" if hh >= 18 else "morning"
    f = fb.Fallback(paths, phase, dry_run=dry_run, now=desk.clock.now, env=dict(FAKE_KEYS), cfg=CFG,
                    calendar=cal, runner=runner, repo=repo, update_code=False, parallel=1, plan_only=plan_only,
                    # the fallback's test clock advances by every sleep; a real sleep here (GitHub status
                    # unknown: wait until open - 10 min) cost ~6 real minutes of the suite (review 2026-11-02)
                    sleep=lambda _s: None)
    res = f.run()
    return res, runner, repo


@dataclass
class Week:
    desk: Desk
    mon: dict = field(default_factory=dict)
    mon_retry: dict = field(default_factory=dict)
    race: dict = field(default_factory=dict)
    submitted_before_race: dict = field(default_factory=dict)
    tue: dict = field(default_factory=dict)
    wed: dict = field(default_factory=dict)
    thu_early: dict = field(default_factory=dict)
    thu_retry: dict = field(default_factory=dict)
    fri_dry: Any = None
    fri_real: Any = None
    fri_late: dict = field(default_factory=dict)
    next_mon: dict = field(default_factory=dict)
    evenings: dict = field(default_factory=dict)
    flags_after: dict = field(default_factory=dict)
    root_snapshot_before_dry: dict = field(default_factory=dict)
    root_snapshot_after_dry: dict = field(default_factory=dict)
    submitted_before_dry: dict = field(default_factory=dict)
    submitted_after_dry: dict = field(default_factory=dict)
    thu_frozen: dict = field(default_factory=dict)
    fri_evening: Any = None
    fri_after_fallback: dict = field(default_factory=dict)


def _snapshot(root: Path) -> dict[str, float]:
    return {str(p.relative_to(root)): p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}


def _evening(desk: Desk, wk: Week, d: date) -> None:
    desk.close(d)
    wk.evenings[d] = desk.monitor(d)
    wk.flags_after[d] = {s: desk.flags(s) for s in desk.brokers}
    desk.overnight()


def run_week(tmp: Path) -> Week:
    """The whole timeline (module docstring). Plain function so it can be driven outside pytest too."""
    root = tmp / "paper-reports"
    root.mkdir()
    clock = Clock(datetime.combine(MON, time(7, 0), NY))
    INPUT_CALLS.clear()
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        desk = Desk.create(root, clock)
        wk = Week(desk)
        # ---------------- Monday: entry, racing runners, retry
        stale = tmp / "stale-copy"                         # a second runner checked out before the first pushed
        shutil.copytree(root, stale)
        wk.mon = desk.morning(MON, 7, 50)
        wk.submitted_before_race = {s: len(b.submitted) for s, b in desk.brokers.items()}
        desk.at(MON, 7, 52)
        # slot9 (buying-power clip) is left out here: its race is a known bug, rehearsed in
        # tests/test_rehearsal_scenarios.py::test_racing_runner_with_a_bp_clip_submits_no_extra_leg
        wk.race = {s: desk.engine(s, root=stale) for s in desk.brokers if s != "slot9"}
        wk.mon_retry = desk.morning(MON, 8, 50)
        desk.open(MON)
        _evening(desk, wk, MON)
        # ---------------- Tuesday: gap-up open, repair
        wk.tue = desk.morning(TUE, 7, 50)
        desk.morning(TUE, 8, 50)
        desk.open(TUE)
        _evening(desk, wk, TUE)
        # ---------------- Wednesday: -3% day
        wk.wed = desk.morning(WED, 7, 50)
        desk.morning(WED, 8, 50)
        desk.open(WED)
        _evening(desk, wk, WED)
        # ---------------- Thursday: Wednesday's SPY bar missing at 07:50, back by 08:50
        # plus, all day, the smallest holding of slot6 and of slot8 has no Wednesday bar: freeze, not abort
        def smallest_holding(s: str) -> str:
            b = desk.brokers[s]
            return min((q * b.prices[x], x) for x, q in b.qty.items() if x != "SPY")[1]
        wk.thu_frozen = {s: smallest_holding(s) for s in ("slot6", "slot8")}
        always = {(sym, WED) for sym in wk.thu_frozen.values()}
        desk.data.hide = {("SPY", WED)} | always
        wk.thu_early = desk.morning(THU, 7, 50)
        desk.data.hide = always
        wk.thu_retry = desk.morning(THU, 8, 50)
        desk.data.hide = set()
        desk.open(THU)
        _evening(desk, wk, THU)
        # ---------------- Friday: GitHub never runs; the Mac fallback at 09:13 (dry run, then real)
        wk.root_snapshot_before_dry = _snapshot(root)
        wk.submitted_before_dry = {s: len(b.submitted) for s, b in desk.brokers.items()}
        wk.fri_dry = fallback(desk, FRI, 9, 13, True, tmp)
        wk.root_snapshot_after_dry = _snapshot(root)
        wk.submitted_after_dry = {s: len(b.submitted) for s, b in desk.brokers.items()}
        wk.fri_real = fallback(desk, FRI, 9, 14, False, tmp)
        wk.fri_after_fallback = {s: desk.state(s)["last_completed"] for s in desk.brokers}
        wk.fri_late = desk.morning(FRI, 9, 21)               # the 08:50 cron, 31 min late
        desk.open(FRI)
        _evening(desk, wk, FRI)
        wk.fri_evening = fallback(desk, FRI, 18, 5, True, tmp, plan_only=True)   # GitHub's monitor did run
        # ---------------- next Monday: Friday's fills reconcile
        wk.next_mon = desk.morning(NEXT_MON, 7, 50)
    return wk


@pytest.fixture(scope="module")
def week(tmp_path_factory) -> Week:
    return run_week(tmp_path_factory.mktemp("rehearsal"))


# ====================================================================== assertions
def _check(rep: dict, name: str) -> dict | None:
    return next((c for c in rep.get("checks", []) if c["name"] == name), None)


def test_world_is_built_from_real_bars_where_cached(week):
    w = week.desk.world
    assert len(w.top) >= 50 and len(w.band) >= 80
    for s in ("SPY", "BIL", "UPRO") + tuple(w.top[:3]):
        df = w.bars[s]
        assert {pd.Timestamp(d) for d in (MON, TUE, WED, THU, FRI, NEXT_MON)} <= set(df.index)
        assert (df[["open", "high", "low", "close"]] > 0).all().all()
    if (BULK / "SPY.pkl").exists():
        assert "SPY" in w.real and len(w.real) > 50, "cached real bars should be used locally"


def test_monday_every_slot_enters_with_collared_orders(week):
    for s, rep in week.mon.items():
        assert rep["status"] == "ok", (s, rep.get("error"), [c for c in rep["checks"] if not c["ok"]])
        assert rep["trade_reason"] == "bootstrap", s
        assert rep["orders"] and all(o["order_type"] == "limit" for o in rep["orders"]), s
        assert not [o for o in rep["orders"] if str(o["status"]).startswith("error")], s
        style = CFG.slot(s).order_style
        if style == "opg_whole":
            assert {o["tif"] for o in rep["orders"]} == {"opg"}, s
        assert not rep["alerts"], (s, rep["alerts"])


def test_monday_racing_runner_on_a_stale_state_submits_nothing_new(week):
    d = week.desk
    for s, rep in week.race.items():
        assert len(d.brokers[s].submitted) >= week.submitted_before_race[s]
        assert rep["status"] == "ok", (s, rep.get("error"))
        assert all(str(o["status"]).startswith("already submitted") for o in rep["orders"]), (s, rep["orders"][:3])
    for s, rep in week.mon_retry.items():
        assert rep["status"] == "noop" and rep["reason"] == "already ran today", s
    for s in week.race:
        assert len(d.orders_for(s, MON)) == week.submitted_before_race[s], s


def test_no_duplicate_orders_all_week(week):
    for s, b in week.desk.brokers.items():
        ids = [o["client_order_id"] for o in b.orders.values()]
        assert len(ids) == len(set(ids)), s
        per = defaultdict(int)
        for o in b.orders.values():
            per[(o["client_order_id"].split("-")[1], o["symbol"], o["side"], o["tif"])] += 1
        assert max(per.values()) == 1, (s, [k for k, v in per.items() if v > 1])


def test_partial_fills_happened_and_tuesday_repairs_them(week):
    d = week.desk
    partial = {s: [o for o in d.orders_for(s, MON) if 0 < o["filled_qty"] < o["qty"]] for s in d.brokers}
    assert sum(map(len, partial.values())) >= 3, "the paper model should produce some partial fills"
    for s, ps in partial.items():
        rep = week.tue[s]
        assert rep["status"] == "ok", (s, rep.get("error"), [c for c in rep["checks"] if not c["ok"]])
        rec = _check(rep, "reconciliation")
        assert rec and rec["ok"], (s, rep["checks"])
        if ps:
            kinds = {(c["symbol"], c["kind"]) for c in rep["reconciliation"]["collar_unfilled"]}
            assert {(o["symbol"], "partial_fill") for o in ps} <= kinds, s
            assert rep["trade_reason"] in ("repair", "rebalance_day"), (s, rep["trade_reason"])
            bought = {o["symbol"] for o in rep["orders"] if o["side"] == "buy"}
            assert {o["symbol"] for o in ps if o["side"] == "buy"} <= bought | {o["symbol"] for o in rep["skipped"]}, s
            assert not [a for a in rep["alerts"] if "persistent gap" in a], (s, rep["alerts"])


def test_reconciliation_is_clean_every_morning(week):
    for name, day in (("tue", week.tue), ("wed", week.wed), ("thu", week.thu_retry), ("fri", week.fri_late),
                      ("next_mon", week.next_mon)):
        for s, rep in day.items():
            if rep["status"] == "noop":
                continue
            rec = _check(rep, "reconciliation")
            assert rec and rec["ok"], (name, s, [c for c in rep["checks"] if not c["ok"]])
            assert not rep["reconciliation"]["unknown_orders"], (name, s)


def h1_days(week) -> dict[str, date]:
    """slot → first evening the monitor saw negative cash (H1; deterministic repros in test_rehearsal_scenarios.py).
    With the real cached bars this happens to slot5 on Thursday: a cash-bound daily rebalance (buys scaled to
    cash + sells at the prior close, zero slack) fills buys at the ask and sells at the bid → cash ≈ −$300."""
    out: dict[str, date] = {}
    for d, ev in sorted(week.evenings.items()):
        for s, res in ev.items():
            if not s.startswith("_") and s not in out and any(
                    f.check == "equity_sanity" and "cash is" in f.detail for f in res["findings"]):
                out[s] = d
    return out


def test_no_negative_cash_on_the_multiplier_1_slot(week):
    """slot9 (max_margin_multiplier 1: buys reserved at their limits) can never overdraw."""
    neg = [(d, s, c) for d, s, c in week.desk.cash_log if c < -1.0 and s == "slot9"]
    assert not neg, neg


def test_negative_cash_only_ever_comes_from_h1(week):
    """Every overdraft the week produced is the H1 kind: small (< 0.5% of equity) and caught by the monitor."""
    h1 = h1_days(week)
    for d, s, c in week.desk.cash_log:
        if c < -1.0:
            assert s in h1 and str(h1[s]) <= d, (d, s, c, h1)
            assert c > -0.005 * week.desk.brokers[s].equity(), (d, s, c)


def test_gap_up_tuesday_trades_inside_the_collar_or_skips(week):
    d = week.desk
    for s in d.brokers:
        for o in d.orders_for(s, TUE):
            if o["filled_qty"] > 0 and o["side"] == "buy":
                assert o["filled_avg_price"] <= o["limit_price"] + 1e-9, (s, o)


def test_minus_three_percent_day_raises_no_equity_alarm(week):
    for s, res in week.evenings[WED].items():
        if s.startswith("_"):
            continue
        bad = [f for f in res["findings"] if f.check == "equity_sanity"]
        assert not bad, (s, [f.detail for f in bad])


def test_data_missing_morning_aborts_then_the_retry_trades(week):
    for s, rep in week.thu_early.items():
        assert rep["status"] == "aborted", (s, rep["status"])
        assert any(c["name"] == "stale_data" and c.get("symbol") == "SPY" for c in rep["checks"]), s
        assert not week.desk.orders_for(s, THU) or week.thu_retry[s]["status"] == "ok"
    for s, rep in week.thu_retry.items():
        assert rep["status"] == "ok", (s, rep.get("error"), [c for c in rep["checks"] if not c["ok"]])


def test_no_false_halt_or_degrade_all_week(week):
    """No hold except H1's equity_sanity (negative cash) one, which test_rehearsal_scenarios.py pins as a known bug."""
    h1 = h1_days(week)
    for d, ev in week.evenings.items():
        for s, res in ev.items():
            if s.startswith("_"):
                continue
            assert res["dryrun_rc"] == 0, (str(d), s)
            holds = [a for a in res["health"]["open_alerts_detail"] if a["tier"] in ("HALT_SAFE", "DEGRADE")]
            other = [a["id"] for a in holds if a["id"] != "equity_sanity"]
            assert not other, (str(d), s, other)
            if holds:
                assert s in h1 and h1[s] <= d, (str(d), s, holds)
            fl = week.flags_after[d][s]
            assert ("HALT_SAFE" in fl or "DEGRADE" in fl) == bool(holds), (str(d), s, fl, holds)


def test_monitor_heartbeat_is_ok_every_evening(week):
    for d, ev in week.evenings.items():
        for s, res in ev.items():
            if s.startswith("_"):
                continue
            hb = res["health"]["today"].get("heartbeat") or {}
            allowed = {"ok", "held"} if s in h1_days(week) and h1_days(week)[s] < d else {"ok"}
            assert hb.get("classification") in allowed, (str(d), s, hb)
            assert not [f for f in res["findings"] if f.check in ("missed_run", "late_run", "run_error")], (str(d), s)


def test_fallback_dry_run_plans_every_slot_and_changes_nothing(week):
    res, runner, repo = week.fri_dry
    jobs = {j["name"]: j for j in res["jobs"]}
    for s in TRADING:
        assert jobs[f"paper:{s}"]["action"] == "run", (s, jobs[f"paper:{s}"]["reason"])
    paper_calls = [a for a, _ in runner.calls if "alpha_bot.execution.live" in a]
    assert len(paper_calls) == len(TRADING)
    assert all("--dry-run" in a and "--now" in a for a in paper_calls)
    assert week.submitted_after_dry == week.submitted_before_dry
    assert week.root_snapshot_after_dry == week.root_snapshot_before_dry, "a fallback dry run wrote to the checkout"
    assert not repo.commits


def test_fallback_real_run_trades_once_and_github_late_run_is_a_noop(week):
    res, runner, repo = week.fri_real
    assert sorted(res["ran"]) == sorted(f"paper:{s}" for s in TRADING) + ["virtual"] or \
        set(res["ran"]) >= {f"paper:{s}" for s in TRADING}
    for argv, keys in runner.calls:
        if "alpha_bot.execution.live" not in argv:
            continue
        slot = CFG.slot(argv[argv.index("--slot") + 1])
        assert "--execute" in argv and "--now" not in argv
        assert keys == sorted([slot.key_env, slot.secret_env]), (slot.name, keys)   # only its own keys
    for s in TRADING:
        assert week.fri_after_fallback[s] == str(FRI), s
        assert week.fri_late[s]["status"] == "noop", (s, week.fri_late[s])
    assert any(m.startswith("fallback: paper slot1") for _, m in repo.commits)


def test_state_reports_health_and_dashboard_persist(week):
    d, root = week.desk, week.desk.root
    for s in TRADING:
        st = d.state(s)
        assert st["last_completed"] == str(NEXT_MON) and st["baseline"] and st["runs"] >= 6, s
        assert len(st["equity_log"]) >= 5, (s, sorted(st["equity_log"]))
        for day in (MON, TUE, WED, THU, FRI, NEXT_MON):
            assert (root / "reports" / s / f"{day}.json").exists(), (s, day)
            assert (root / "reports" / s / f"{day}.md").exists(), (s, day)
        log = (root / "reports" / s / "runs.log").read_text().splitlines()
        assert sum(" execute " in x for x in log) >= 11, s
        assert all(x[:10] >= "2026-11-02" for x in log), "runs.log must carry the session's date, not today's"
        h = json.loads((root / "health" / f"{s}.json").read_text())
        assert h["day"] == str(FRI) and h["slot"] == s
        assert (root / "reports" / "weekly" / s / f"{FRI}.md").exists(), s
        assert (root / "reports" / "monitor" / s / f"{FRI}.json").exists(), s
    health = json.loads((root / "health.json").read_text())
    assert health["day"] == str(FRI) and "bands" in health, sorted(health)
    assert all(f'"{s}"' in json.dumps(health) for s in TRADING)
    assert (root / "reports" / "weekly" / f"{FRI}.md").exists()
    assert (root / "DASHBOARD.md").exists()
    for s in ("slot2", "slot3", "slot6"):
        assert (root / "reports" / s / "costs.csv").exists(), s


def test_stock_slots_reconcile_only_after_the_rebalance(week):
    for s in ("slot2", "slot3", "slot6"):
        for day in (week.wed, week.thu_retry, week.next_mon):
            rep = day[s]
            if rep["trade_reason"] is None:
                assert (rep.get("decision") or {}).get("light"), (s, rep.get("notes"))


def test_inputs_are_point_in_time(week):
    assert INPUT_CALLS, "the stock slots should have asked for inputs"
    for kind, asof, last_row in INPUT_CALLS:
        assert last_row <= asof, (kind, asof, last_row)
        assert asof <= pd.Timestamp(NEXT_MON) and asof.weekday() < 5


def test_rehearsal_event_log_is_readable(week):
    """Not an invariant: keeps the timeline in the test output when something fails (-rA)."""
    assert len(week.desk.events) > 50
    print("\n".join(week.desk.events))


def test_equity_is_finite_and_sane(week):
    for s, b in week.desk.brokers.items():
        eq = b.equity()
        start = 100_000.0 if s == "slot1" else 1_000_000.0
        assert math.isfinite(eq) and 0.8 * start < eq < 1.2 * start, (s, eq)


def test_one_missing_symbol_freezes_it_without_stopping_the_slot(week):
    for s, sym in week.thu_frozen.items():
        rep = week.thu_retry[s]
        assert rep["status"] == "ok", (s, rep.get("error"), [c for c in rep["checks"] if not c["ok"]])
        assert any(c["action"] == "freeze" and c.get("symbol") == sym for c in rep["checks"]), (s, sym)
        assert not [o for o in rep["orders"] if o["symbol"] == sym], (s, sym)
        assert sym in week.desk.brokers[s].qty, (s, sym)                  # still held, never sold blind


def test_fallback_evening_sees_the_scheduled_monitor_and_runs_nothing(week):
    res, runner, _ = week.fri_evening
    jobs = {j["name"]: j for j in res["jobs"]}
    for s in TRADING:
        assert jobs[f"monitor:{s}"]["action"] == "present", (s, jobs[f"monitor:{s}"]["reason"])
    assert jobs["combined"]["action"] == "present"
    assert not runner.calls
