"""Execution-vehicle study (research/results/execution_vehicles_2026-11.md): which fund to trade for each leg
of the live candidates (slot1 B1, slot5 R7-1, slot8 R4-1) once real money starts.

  PYTHONPATH=src:scripts .venv/bin/python scripts/execution_vehicle_study.py [--parts weights,pairs,micro]

- weights: mean weight and annual turnover per leg on DEV 2016-01-04 → 2022-12-30 (10 bps, as the gates),
  from the frozen strategies. Used only to turn fee and spread differences into $/yr. No performance verdicts.
- pairs: incumbent fund vs each substitute, daily total-return (Yahoo, `longhist`) on DEV only: correlation,
  beta, tracking error of the daily difference, annualized return gap. Never reads 2023+.
- micro: Alpaca market data, READ-ONLY (no orders; trading API GETs only: calendar and assets), the 30
  sessions ending 2026-10-30: daily dollar volume, the primary-listing opening-auction print (condition "O" on
  the listing exchange), the first NBBO mid after the open, and NBBO quoted spread/size at 09:35, 12:00, 15:45 ET.
  Fees and spreads may use recent market data (CLAUDE.md §6 covers strategy performance, not microstructure).

Raw API responses are cached under ~/alpha-bot/data/cache/execution_vehicles/ (gitignored) so a rerun resumes.
Output: reports/execution_vehicles/results.json.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from dotenv import dotenv_values

LEGS = {   # incumbent leg -> substitutes studied (same exposure, cheaper or different structure)
    "SPY": ["VOO", "IVV", "SPYM"],
    "EFA": ["IEFA", "VEA", "SCHF", "SPDW"],
    "IEF": ["VGIT", "SCHR", "SPTI"],
    "TLT": ["SPTL", "VGLT", "SCHQ", "TLH"],
    "GLD": ["IAU", "GLDM", "SGOL", "BAR", "AAAU"],
    "DBC": ["PDBC", "BCI", "GSG", "COMT"],
    "BIL": ["SGOV", "USFR", "TBIL", "SHV", "CLIP"],
    "UPRO": ["SPXL", "SSO"],
    "EFO": [],
    "TYD": ["UST"],
    "TMF": ["UBT"],
    "UGL": [],
}
TLH_EXTRA = ["VTI", "ITOT", "IWB", "SCHX"]          # different-index S&P 500 substitutes for loss harvesting
PRIMARY = {"ARCA": "P", "NASDAQ": "Q", "NYSE": "N", "BATS": "Z", "AMEX": "A"}
DATA = "https://data.alpaca.markets/v2"
TRADE = "https://paper-api.alpaca.markets/v2"     # GET only: calendar, assets
CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/execution_vehicles"))
OUT = Path("reports/execution_vehicles/results.json")
DEV_START, DEV_END = "2016-01-04", "2022-12-30"
SNAPS_ET = {"0935": (9, 35), "1200": (12, 0), "1545": (15, 45)}


# ===================================================================== weights (DEV)
def part_weights() -> dict:
    from round7_growth import Spec, growth_data

    from alpha_bot.data.longhist import CASH, long_panels
    from alpha_bot.strategies.library import SpyVolTarget
    from alpha_bot.strategies.round3 import TREND_ASSETS
    from alpha_bot.strategies.round4 import CorePortfolio
    from alpha_bot.strategies.round7 import CoreGrowth

    out = {}
    b1d = long_panels(["SPY", CASH], end=DEV_END, extend=True)
    data, _ = growth_data(DEV_END)
    runs = {"slot1_spy_voltarget": Spec(SpyVolTarget(cash_symbol=CASH), b1d, DEV_END),
            "slot8_core_portfolio": Spec(CorePortfolio(), data.select(list(TREND_ASSETS) + [CASH]), DEV_END),
            "slot5_core_growth": Spec(CoreGrowth(), data, DEV_END)}
    for name, spec in runs.items():
        res = spec.run(DEV_START, 10.0)["res"]
        w = res.weights.loc[DEV_START:DEV_END].fillna(0.0)
        years = len(w) / 252
        dw = w.diff().abs()
        # traded weight per leg: only count changes at decision fills (|Δw| > drift noise of 0.2% of equity)
        traded = dw.where(dw > 0.002, 0.0)
        legs = {}
        for s in w.columns:
            sym = "BIL" if s == CASH else s
            if w[s].abs().max() < 1e-6:
                continue
            legs[sym] = {"mean_weight": round(float(w[s].mean()), 4), "max_weight": round(float(w[s].max()), 4),
                         "turnover_per_yr": round(float(traded[s].sum() / years), 3),
                         "orders_per_yr": round(float((traded[s] > 0).sum() / years), 1)}
        out[name] = {"legs": legs, "total_turnover_per_yr": round(float(res.annual_turnover), 2)}
        print(name, json.dumps(out[name]))
    return out


# ===================================================================== pairs (DEV)
def part_pairs() -> dict:
    from alpha_bot.data.longhist import load_long_history

    out = {}
    for inc, subs in LEGS.items():
        for sub in subs + (TLH_EXTRA if inc == "SPY" else []):
            for ysym in ([sub, "SPLG"] if sub == "SPYM" else [sub]):
                try:
                    h = load_long_history([inc, ysym], start=DEV_START, end=DEV_END)
                except Exception as e:  # noqa: BLE001 - a missing ticker is a finding, not a crash
                    out[f"{inc}->{sub}"] = {"error": str(e)[:120]}
                    continue
                a, b = h[inc]["close"], h[ysym]["close"]
                if len(b) < 250:
                    out[f"{inc}->{sub}"] = {"error": f"only {len(b)} DEV bars via {ysym}"}
                    continue
                break
            else:
                continue
            j = pd.concat([a.pct_change(), b.pct_change()], axis=1, keys=["a", "b"]).dropna()
            yrs = len(j) / 252
            gap = (np.prod(1 + j["b"]) ** (1 / yrs) - np.prod(1 + j["a"]) ** (1 / yrs)) * 1e4
            d = j["b"] - j["a"]
            out[f"{inc}->{sub}"] = {
                "yahoo": ysym, "start": str(j.index[0].date()), "end": str(j.index[-1].date()), "days": len(j),
                "corr": round(float(j.corr().iloc[0, 1]), 4),
                "beta": round(float(np.cov(j["b"], j["a"])[0, 1] / j["a"].var()), 3),
                "vol_ratio": round(float(j["b"].std() / j["a"].std()), 3),
                "te_pct": round(float(d.std() * math.sqrt(252) * 100), 3),
                "cagr_gap_bps": round(float(gap), 1)}
            print(inc, sub, out[f"{inc}->{sub}"])
    return out


# ===================================================================== micro (Alpaca, read-only)
class Api:
    def __init__(self) -> None:
        env = {**dotenv_values(os.path.expanduser("~/alpha-bot/.env")), **os.environ}
        self.h = {"APCA-API-KEY-ID": env["ALPACA_API_KEY"], "APCA-API-SECRET-KEY": env["ALPACA_SECRET_KEY"]}
        self.s = requests.Session()
        self.calls: list[float] = []
        CACHE.mkdir(parents=True, exist_ok=True)

    def get(self, url: str, params: dict, key: str | None = None):
        f = CACHE / f"{key}.json" if key else None
        if f is not None and f.exists():
            return json.loads(f.read_text())
        while len(self.calls) >= 180 and time.time() - self.calls[-180] < 60:   # stay under 200/min
            time.sleep(0.5)
        for attempt in range(5):
            r = self.s.get(url, headers=self.h, params=params, timeout=60)
            self.calls.append(time.time())
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            j = r.json()
            if f is not None:
                f.write_text(json.dumps(j))
            return j
        raise RuntimeError(f"failed {url}")


def utc(day: str, hh: int, mm: int, ss: int = 0) -> pd.Timestamp:
    return pd.Timestamp(f"{day} {hh:02d}:{mm:02d}:{ss:02d}", tz="America/New_York").tz_convert("UTC")


def iso(t: pd.Timestamp) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def spread_stats(quotes: list[dict]) -> dict | None:
    q = [x for x in quotes if x["bp"] > 0 and x["ap"] > x["bp"]]
    if not q:
        return None
    mid = np.array([(x["ap"] + x["bp"]) / 2 for x in q])
    sp = np.array([(x["ap"] - x["bp"]) for x in q]) / mid * 1e4
    depth = np.array([min(x["as"], x["bs"]) * 100 for x in q]) * mid   # Alpaca quote sizes are round lots
    return {"spread_bps": float(np.median(sp)), "spread_cents": float(np.median([x["ap"] - x["bp"] for x in q])),
            "top_depth_usd": float(np.median(depth)), "mid": float(np.median(mid))}


def part_micro(n_sessions: int = 30) -> dict:
    api = Api()
    cal = api.get(f"{TRADE}/calendar", {"start": "2026-08-01", "end": "2026-10-30"}, "calendar_2026-08_10")
    days = [c["date"] for c in cal][-n_sessions:]
    syms = sorted({s for k, v in LEGS.items() for s in [k, *v]} | set(TLH_EXTRA))
    out: dict = {"sessions": [days[0], days[-1], len(days)], "symbols": {}}
    for sym in syms:
        a = api.get(f"{TRADE}/assets/{sym}", {}, f"asset_{sym}")
        bars = api.get(f"{DATA}/stocks/bars", {"symbols": sym, "timeframe": "1Day", "start": days[0],
                                               "end": days[-1], "feed": "sip", "adjustment": "raw",
                                               "limit": 1000}, f"bars_{sym}_{days[0]}_{days[-1]}")
        b = bars.get("bars", {}).get(sym, [])
        dv = [x["v"] * x.get("vw", x["c"]) for x in b]
        px = b[-1]["c"] if b else float("nan")
        x_primary = PRIMARY.get(a.get("exchange", ""), "?")
        rows = []
        for d in days:
            t0 = utc(d, 9, 29, 59)
            tr = api.get(f"{DATA}/stocks/{sym}/trades", {"start": iso(t0), "end": iso(t0 + pd.Timedelta(seconds=11)),
                                                         "feed": "sip", "limit": 10000}, f"tr_{sym}_{d}")
            trades = tr.get("trades") or []
            opens = [t for t in trades if "O" in t.get("c", []) and t["x"] == x_primary]
            if not opens:   # thin funds: the listing exchange may open a few minutes late
                tr2 = api.get(f"{DATA}/stocks/{sym}/trades", {"start": iso(t0 + pd.Timedelta(seconds=11)),
                                                              "end": iso(t0 + pd.Timedelta(minutes=10)),
                                                              "feed": "sip", "limit": 10000}, f"tr2_{sym}_{d}")
                opens = [t for t in (tr2.get("trades") or []) if "O" in t.get("c", []) and t["x"] == x_primary]
            auc = max(opens, key=lambda t: t["s"]) if opens else None
            row: dict = {"date": d, "auction_shares": auc["s"] if auc else 0,
                         "auction_px": auc["p"] if auc else None,
                         "auction_usd": auc["s"] * auc["p"] if auc else 0.0,
                         "auction_delay_s": round((pd.Timestamp(auc["t"]) - utc(d, 9, 30)).total_seconds(), 1)
                         if auc else None}
            # first NBBO after the auction print (or 09:30:01): cost proxy |auction px − mid|
            ta = pd.Timestamp(auc["t"]).ceil("s") if auc else utc(d, 9, 30, 1)
            q0 = api.get(f"{DATA}/stocks/{sym}/quotes", {"start": iso(ta), "end": iso(ta + pd.Timedelta(seconds=10)),
                                                         "feed": "sip", "limit": 1000}, f"q0_{sym}_{d}")
            s0 = spread_stats(q0.get("quotes") or [])
            if s0 and auc:
                row["auction_vs_mid_bps"] = abs(auc["p"] - s0["mid"]) / s0["mid"] * 1e4
                row["open_spread_bps"] = s0["spread_bps"]
            for tag, (hh, mm) in SNAPS_ET.items():
                ts = utc(d, hh, mm)
                q = api.get(f"{DATA}/stocks/{sym}/quotes", {"start": iso(ts), "end": iso(ts + pd.Timedelta(seconds=10)),
                                                            "feed": "sip", "limit": 1000}, f"q{tag}_{sym}_{d}")
                st = spread_stats(q.get("quotes") or [])
                if st:
                    row[f"spread_bps_{tag}"] = st["spread_bps"]
                    row[f"depth_usd_{tag}"] = st["top_depth_usd"]
                    row[f"spread_cents_{tag}"] = st["spread_cents"]
            rows.append(row)
        df = pd.DataFrame(rows)

        def med(c: str, df: pd.DataFrame = df) -> float | None:
            return round(float(df[c].median()), 3) if c in df and df[c].notna().any() else None

        out["symbols"][sym] = {
            "exchange": a.get("exchange"), "tradable": a.get("tradable"), "fractionable": a.get("fractionable"),
            "status": a.get("status"), "last_close": px,
            "adv_usd_median": round(float(np.median(dv)), 0) if dv else 0,
            "auction_usd_median": med("auction_usd"),
            "auction_usd_p10": round(float(df["auction_usd"].quantile(0.1)), 0),
            "auction_sessions_with_print": int((df["auction_shares"] > 0).sum()),
            "auction_delay_s_median": med("auction_delay_s"), "auction_vs_mid_bps_median": med("auction_vs_mid_bps"),
            "open_spread_bps_median": med("open_spread_bps"),
            **{f"spread_bps_{t}": med(f"spread_bps_{t}") for t in SNAPS_ET},
            **{f"depth_usd_{t}": med(f"depth_usd_{t}") for t in SNAPS_ET},
            "spread_cents_1200": med("spread_cents_1200")}
        print(sym, json.dumps(out["symbols"][sym]), flush=True)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="weights,pairs,micro")
    args = ap.parse_args(argv)
    for part in args.parts.split(","):
        got = {"weights": part_weights, "pairs": part_pairs, "micro": part_micro}[part]()
        res = json.loads(OUT.read_text()) if OUT.exists() else {}   # re-read: parts may run in parallel
        res[part] = got
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(res, indent=1, default=str))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
