"""Deterministic engine scenario shared by tests/test_vehicles.py (not a test module itself).

`run_scenario` drives a two-leg monthly signal strategy (SPY + BIL) and buy-and-hold on FakeBroker for eight
sessions (bootstrap, fills, a month-end rebalance, a collared bp-clipped account at multiplier 1) and returns
everything the engine writes, normalized for wall-clock fields. `tests/fixtures/vehicles_no_map_golden.json` was
produced by this same function on main's engine WITHOUT the vehicle map (main at fc15bc5, which includes the
never-borrow / self-healing changes); the test asserts the current engine without a map reproduces it.

Regenerate only from an engine that does NOT contain the vehicle map (e.g. `git archive` of a pre-map commit that
has the intended engine change), never from a branch with the map, and never to paper over a vehicle-map diff:
    PYTHONPATH=<pre-map src>:tests python -c "import vehicle_scenario as v; v.write_golden()"
"""
from __future__ import annotations

import json
from datetime import date, datetime, time
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.execution.base import AssetInfo
from alpha_bot.execution.fake import FakeBroker, FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.state import state_path
from alpha_bot.strategies.signal import SignalStrategy, register_signal

NY = __import__("zoneinfo").ZoneInfo("America/New_York")
SESSIONS = weekday_sessions(date(2025, 6, 2), date(2026, 11, 13))
GOLDEN = Path(__file__).parent / "fixtures" / "vehicles_no_map_golden.json"
DAYS = [date(2026, 10, 27), date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 11, 2),
        date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5)]
ETF = ("SPY", "IVV", "VOO", "BIL", "SGOV", "EFA", "IEFA", "GLD", "GLDM")


@register_signal
class _VehicleMix(SignalStrategy):
    """Test-only: SPY 0.70 / BIL 0.28 in even months, SPY 0.50 / BIL 0.48 in odd months (month-end decisions)."""
    name = "test_vehicle_mix"
    rebalance = "monthly"

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        even = data.index.month % 2 == 0
        w.loc[even, "SPY"], w.loc[even, "BIL"] = 0.70, 0.28
        w.loc[~even, "SPY"], w.loc[~even, "BIL"] = 0.50, 0.48
        return w


def world() -> dict[str, pd.DataFrame]:
    """SPY/IVV (≈ the same index at a different price level and its own noise), BIL/SGOV, VOO."""
    idx = pd.DatetimeIndex(SESSIONS)
    n = len(idx)
    rng = np.random.default_rng(7)
    mkt = np.cumprod(1 + 0.0003 + 0.01 * rng.standard_normal(n))
    bill = np.cumprod(1 + 0.00015 + 0.0001 * rng.standard_normal(n))
    base = {"SPY": 500 * mkt, "IVV": 503 * mkt * np.cumprod(1 + 0.0002 * rng.standard_normal(n)),
            "VOO": 460 * mkt * np.cumprod(1 + 0.0002 * rng.standard_normal(n)),
            "BIL": 91.5 * bill, "SGOV": 100.4 * bill * np.cumprod(1 + 0.00005 * rng.standard_normal(n))}
    bars = {}
    for s, c in base.items():
        c = pd.Series(c, index=idx)
        o = c.shift(1).fillna(c.iloc[0]) * 1.0005
        bars[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998,
                                "close": c, "volume": 1e6})
    return bars


def assets(symbols=None, **override) -> dict[str, AssetInfo]:
    out = {s: AssetInfo(s, True, True, f"{s} ETF") for s in (symbols or ETF)}
    out.update(override)
    return out


class Desk:
    def __init__(self, bars, tmp: Path, strategy="test_vehicle_mix", params=None, symbols=("SPY", "BIL"),
                 broker: FakeBroker | None = None, **cfg):
        self.bars, self.tmp, self.strategy, self.params = bars, Path(tmp), strategy, params or {}
        self.broker = broker or FakeBroker(cash=100_000.0, assets=assets())
        self.data = FakeData(bars)
        self.cfg_kw = {"symbols": list(symbols) if symbols else None, **cfg}

    def cfg(self, execute=True, **kw) -> LiveConfig:
        return LiveConfig(strategy=self.strategy, params=self.params, execute=execute, state_dir=self.tmp / "state",
                          report_dir=self.tmp / "reports", retry_wait_s=0.0, **{**self.cfg_kw, **kw})

    def px(self, d: date, col: str) -> dict[str, float]:
        return {s: float(df[col].loc[:pd.Timestamp(d)].iloc[-1]) for s, df in self.bars.items()}

    def run(self, d: date, execute=True, **kw) -> dict:
        self.broker.now = datetime.combine(d, time(9, 0), NY)
        if self.broker.last_equity is None:
            self.broker.set_close(self.px(max(x for x in SESSIONS if x < d), "close"))
        return LiveEngine(self.cfg(execute=execute, **kw), self.broker, self.data, log=None).run()

    def trade(self, d: date) -> None:
        self.broker.fill_at_open(self.px(d, "open"), highs=self.px(d, "high"), lows=self.px(d, "low"))
        self.broker.set_close(self.px(d, "close"))

    def state(self) -> dict:
        return json.loads(state_path(self.tmp / "state", self.strategy).read_text())


def _norm_report(r: dict) -> dict:
    r = {k: v for k, v in r.items() if k not in ("generated_at", "report_paths", "traceback")}
    return json.loads(json.dumps(r, sort_keys=True, default=str))


def _norm_state(s: dict) -> dict:
    s = json.loads(json.dumps(s, sort_keys=True, default=str))
    for a in s.get("alerts", []):
        a.pop("time", None)
    return s


def _norm_md(text: str) -> str:
    return "\n".join(x for x in text.splitlines() if not x.startswith("- Generated "))


def run_scenario(tmp: Path, **cfg) -> dict:
    """Two desks (signal strategy with collar at multiplier 1; buy-and-hold market) over DAYS."""
    out: dict = {}
    bars = world()
    desks = {
        "mix_collar_m1": Desk(bars, tmp / "a", order_policy=OrderPolicy("collar", 0.02),
                              broker=FakeBroker(cash=100_000.0, assets=assets(), margin_multiplier=1), **cfg),
        "bh_market": Desk(bars, tmp / "b", strategy="buy_and_hold", params={"symbols": ["SPY"]}, symbols=None,
                          **cfg),
    }
    for name, desk in desks.items():
        runs = []
        for d in DAYS:
            rep = desk.run(d)
            md = (desk.tmp / "reports" / f"{d}.md").read_text()
            runs.append({"report": _norm_report(rep), "md": _norm_md(md)})
            desk.trade(d)
        out[name] = {"runs": runs, "state": _norm_state(desk.state()),
                     "submitted": [[o.symbol, o.side.value, o.qty, o.time_in_force, o.order_type, o.limit_price,
                                    o.client_order_id] for o in desk.broker.submitted],
                     "positions": {s: q for s, q in sorted(desk.broker.qty.items())},
                     "cash": desk.broker.cash}
    return json.loads(json.dumps(out, sort_keys=True, default=str))


def write_golden(path: Path = GOLDEN) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(run_scenario(Path(d)), indent=1, sort_keys=True) + "\n")
