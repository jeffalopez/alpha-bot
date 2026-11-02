"""Deterministic multi-week replay of a day-trade lab (FakeBroker + fake lab data), for regression tests.

`replay(dl, params, seed)` runs the lab through ~4 weeks of sessions (a holiday and an early close included)
with randomly skipped cron runs, partial auction fills and a random walk, and returns a JSON-able log of every
run (status, entry/exit status, event kinds, orders sent) plus the final state's orders. The randomness is
drawn up front per session, so it does not depend on what the engine does: two engines that behave alike give
the same log. `tests/fixtures/daylab_replay_head.json` holds the log of the engine before multi-night lots
(commit 9662074) for slot4's and slot7's committed sleeves; test_daylab_multinight.py checks the current
engine reproduces it exactly. Regenerate only for an intended behaviour change of the one-night sleeves:

    PYTHONPATH=src:tests python tests/daylab_replay.py --write
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from alpha_bot.execution.fake import FakeBroker, weekday_sessions

NY = ZoneInfo("America/New_York")
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "daylab_replay_head.json"
START, END = date(2026, 11, 2), date(2026, 12, 4)
HOLIDAYS = {date(2026, 11, 26)}
EARLY = {date(2026, 11, 27): time(13, 0)}
SYMBOLS = ("QQQ", "SPY", "IWM", "TLT")
SEEDS = (1, 2, 3)
SLOT_SEEDS = {"slot4": (1,), "slot7": SEEDS}   # slot4's sell-off history makes each replay ~10 s


class ReplayData:
    """Minute bars flat at `base` until close − 60, then a linear move of r(session) to the close."""

    def __init__(self, r: dict[str, dict[date, float]], base: dict[str, dict[date, float]],
                 closes: dict[str, pd.DataFrame]) -> None:
        self.r, self.base, self.closes = r, base, closes
        self._cache: dict[tuple, pd.DataFrame] = {}

    def _session_bars(self, symbol: str, s, minutes: int) -> pd.DataFrame | None:
        key = (symbol, s.date, s.close, minutes)
        if key not in self._cache:
            r = self.r[symbol].get(s.date)
            if r is None:
                self._cache[key] = None
            else:
                b = self.base[symbol].get(s.date, 100.0)
                ks = range(minutes, 0, -1)
                idx = pd.DatetimeIndex([pd.Timestamp(s.close - timedelta(minutes=k)) for k in ks])
                vals = [b * (1 + r * (max(0.0, (60 - k + 1) / 60) if k <= 60 else 0.0)) for k in ks]
                self._cache[key] = pd.DataFrame({"close": vals}, index=idx)
        return self._cache[key]

    def window_bars(self, symbol, sessions, minutes, until, feed):
        parts = [x for x in (self._session_bars(symbol, s, minutes) for s in sessions) if x is not None]
        if not parts:
            return pd.DataFrame({"close": pd.Series(dtype=float)}, index=pd.DatetimeIndex([]))
        df = pd.concat(parts).sort_index()
        return df[df.index < pd.Timestamp(until)]

    def auction_bars(self, symbols, start, end):
        return {s: df.loc[pd.Timestamp(start):pd.Timestamp(end)] for s, df in self.closes.items() if s in symbols}


def fill(b: FakeBroker, prices: dict[str, float], tif: str, partial: dict[str, float] | None = None) -> None:
    """Fill the open `tif` orders at `prices`, `partial` = share of the qty filled (rounded down to whole shares,
    as Alpaca fills whole-share auction orders); the rest is canceled."""
    from datetime import UTC

    partial = partial or {}
    for o in b.orders.values():
        if o["status"] not in ("new", "accepted") or o["tif"] != tif:
            continue
        s, px = o["symbol"], prices[o["symbol"]]
        q = float(math.floor(o["qty"] * partial.get(s, 1.0)))
        sign = 1 if o["side"] == "buy" else -1
        b.qty[s] = b.qty.get(s, 0.0) + sign * q
        if abs(b.qty[s]) < 1e-12:
            del b.qty[s]
        b.cash -= sign * q * px
        o.update(filled_qty=q, filled_avg_price=px if q else None, status="filled" if q >= o["qty"] else "canceled",
                 filled_at=b.now.astimezone(UTC))
    b.prices.update(prices)


def _ny(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), NY)


def replay(dl, params, seed: int, slot: str = "slot7") -> dict:
    rng = np.random.default_rng(seed)
    hist = weekday_sessions(START - timedelta(days=420), END, HOLIDAYS)
    r = {s: {d: float(rng.normal(0, 0.006)) for d in hist} for s in SYMBOLS}
    days = [d for d in hist if d >= START]
    px = {s: 100.0 for s in SYMBOLS}
    base: dict[str, dict[date, float]] = {s: {} for s in SYMBOLS}
    plan = []
    for d in days:
        opens = {}
        for s in SYMBOLS:
            px[s] *= 1 + float(rng.normal(0, 0.004))
            opens[s] = round(px[s], 2)
            base[s][d] = px[s]
            px[s] *= 1 + float(rng.normal(0, 0.006))
        plan.append({"day": d, "open": opens, "close": {s: round(px[s], 2) for s in SYMBOLS},
                     "runs": [bool(x) for x in rng.random(5) < (0.85, 0.7, 0.9, 0.5, 0.3)],
                     "partial": {s: 0.5 for s in SYMBOLS if rng.random() < 0.2},
                     "cls_partial": {s: 0.5 for s in SYMBOLS if rng.random() < 0.1}})
    closes = {s: pd.DataFrame({"open": [p["open"][s] for p in plan], "close": [p["close"][s] for p in plan]},
                              index=pd.DatetimeIndex([p["day"] for p in plan])) for s in SYMBOLS}
    data = ReplayData(r, base, closes)
    b = FakeBroker(cash=100_000.0, prices={s: 100.0 for s in SYMBOLS}, now=_ny(START, 8, 0), holidays=HOLIDAYS,
                   early_closes=EARLY, margin_multiplier=1.0)
    log: list[dict] = []
    with TemporaryDirectory() as tmp:
        lab = dl.DayLab(params, b, data, state_dir=Path(tmp) / "state" / slot, report_dir=Path(tmp) / "reports" / slot,
                        slot=slot, execute=True, log=lambda _m: None, sleep=lambda _s: None)

        def run(at: datetime, phase: str = "auto") -> None:
            b.now = at
            rep = lab.run(phase)
            log.append({"at": at.isoformat(), "phase": phase, "status": rep.get("status"), "error": rep.get("error"),
                        "entry": rep.get("entry_status"), "exit": rep.get("exit_status"),
                        "events": [e["kind"] for e in rep.get("events", [])],
                        "orders": [(o["cid"], o["side"], o["tif"], o["qty"], o["status"]) for o in rep["orders"]]})
            fill(b, dict(b.prices), "day")                 # market sells fill at once

        for p in plan:
            d, close = p["day"], EARLY.get(p["day"], time(16, 0))
            m, rp, a1, a2, late = p["runs"]
            b.prices.update(p["open"])
            if m:
                run(_ny(d, 8, 50))
            b.now = _ny(d, 9, 30)
            fill(b, p["open"], "opg", p["partial"])
            if rp:
                run(_ny(d, 9, 45), "repair")
            if late:
                run(_ny(d, 11, 0))
            b.prices.update({s: round((p["open"][s] + p["close"][s]) / 2, 2) for s in SYMBOLS})
            if a1:
                run(_ny(d, 15, 20))
            if a2:
                run(_ny(d, 15, 36))
            b.now = datetime.combine(d, close, NY)
            fill(b, p["close"], "cls", p["cls_partial"])
            b.set_close(p["close"])
            run(_ny(d, 17, 30), "afternoon")                     # measures fills; after the close: no orders
        st = json.loads(lab.state_path.read_text())
    keep = ("cid", "kind", "sleeve", "symbol", "side", "tif", "qty", "session", "status", "filled_qty", "fill_px",
            "lot", "late", "auction_px", "cost_bps")
    return {"runs": log, "orders": [{k: o.get(k) for k in keep} for o in st["orders"]],
            "cash": round(b.cash, 4), "positions": {s: q for s, q in sorted(b.qty.items())}}


def all_replays(dl) -> dict:
    from alpha_bot.execution.slots import load_slots

    out = {}
    for slot, seeds in SLOT_SEEDS.items():
        # the CLS venue (the live path; the golden file is of it): the committed paper slots now run
        # paper_close_style day_limit_late, tested in tests/test_daylab_close_style.py
        params = dl.LabParams.from_dict({**load_slots().slot(slot).params, "paper_close_style": "cls"})
        for seed in seeds:
            out[f"{slot}-{seed}"] = replay(dl, params, seed, slot)
    return json.loads(json.dumps(out, default=str))


if __name__ == "__main__":
    import importlib

    mod = sys.argv[sys.argv.index("--module") + 1] if "--module" in sys.argv else "alpha_bot.execution.daylab"
    res = all_replays(importlib.import_module(mod))
    if "--write" in sys.argv:
        FIXTURE.write_text(json.dumps(res, indent=0, sort_keys=True))
        print(f"wrote {FIXTURE} ({sum(len(v['runs']) for v in res.values())} runs)")
    else:
        print(json.dumps({k: len(v["runs"]) for k, v in res.items()}))
