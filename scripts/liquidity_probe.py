"""Read-only liquidity probe for the live candidates' legs (scaling playbook, docs/GO_LIVE.md Part D/G).

  PYTHONPATH=src .venv/bin/python scripts/liquidity_probe.py --end 2026-10-30 \
      --out reports/live_readiness/liquidity_probe.json

Per symbol, from Alpaca (paper keys from the environment or ./.env / ~/alpha-bot/.env; never printed):
asset flags (`fractionable`, exchange), daily SIP volume and dollar volume (volume × VWAP) over the ~3 months
to `--end`, quoted SIP spreads sampled in three one-minute windows on the last 5 sessions, and the size of the
opening-auction print (largest trade with condition O/Q in the first 5 seconds after 09:30 ET).

**Liquidity only:** no prices are turned into returns, nothing is evaluated on post-2022 performance, no
strategy is tested. No orders are submitted. Re-run before every capital raise (playbook rule).
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

SYMBOLS = ("SPY", "VOO", "BIL", "SGOV", "EFA", "IEF", "TLT", "GLD", "DBC", "UPRO", "EFO", "TYD", "TMF", "UGL", "EZJ")
TRADE_API = "https://paper-api.alpaca.markets/v2"
DATA_API = "https://data.alpaca.markets/v2/stocks"
ET = ZoneInfo("America/New_York")
WINDOWS_ET = ("10:30", "13:00", "15:30")


def _keys() -> dict[str, str]:
    k, s = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY")
    if not (k and s):
        from dotenv import dotenv_values
        for p in (Path(".env"), Path.home() / "alpha-bot" / ".env"):
            if p.exists():
                env = dotenv_values(p)
                k, s = env.get("ALPACA_API_KEY"), env.get("ALPACA_SECRET_KEY")
                if k and s:
                    break
    if not (k and s):
        raise SystemExit("ALPACA_API_KEY / ALPACA_SECRET_KEY not found")
    return {"APCA-API-KEY-ID": k, "APCA-API-SECRET-KEY": s}


def _utc(d: str, hhmm: str, plus_s: int = 0) -> str:
    t = datetime.fromisoformat(f"{d}T{hhmm}:00").replace(tzinfo=ET) + timedelta(seconds=plus_s)
    return t.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def probe(symbols, end: str, h: dict[str, str]) -> dict:
    out: dict = {"end": end, "assets": {}, "volume": {}, "spread": {}, "open_print": {}}
    for s in symbols:
        a = requests.get(f"{TRADE_API}/assets/{s}", headers=h, timeout=20).json()
        out["assets"][s] = {k: a.get(k) for k in ("exchange", "tradable", "fractionable", "status")}
    start = (date.fromisoformat(end) - timedelta(days=90)).isoformat()
    bars = requests.get(f"{DATA_API}/bars", headers=h, timeout=30, params={
        "symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "end": end, "feed": "sip",
        "adjustment": "raw", "limit": 10000}).json().get("bars", {})
    days: list[str] = []
    for s, b in bars.items():
        dv = sorted(x["v"] * x["vw"] for x in b)
        if s == "SPY":
            days = sorted({x["t"][:10] for x in b})
        out["volume"][s] = {"n": len(b), "median_shares": st.median(x["v"] for x in b), "median_dollar": st.median(dv),
                            "p10_dollar": dv[len(dv) // 10], "last_close": b[-1]["c"],
                            "zero_volume_days": sum(x["v"] == 0 for x in b)}
    sample = days[-5:]
    for s in symbols:
        rel = []
        for d in sample:
            for w in WINDOWS_ET:
                q = requests.get(f"{DATA_API}/{s}/quotes", headers=h, timeout=30, params={
                    "start": _utc(d, w), "end": _utc(d, w, 60), "feed": "sip", "limit": 200}).json()
                for x in q.get("quotes") or []:
                    bp, ap = x.get("bp", 0), x.get("ap", 0)
                    if bp > 0 and ap > bp:
                        rel.append((ap - bp) / ((ap + bp) / 2) * 1e4)
        rel.sort()
        out["spread"][s] = ({"n": len(rel), "median_bps": st.median(rel), "p90_bps": rel[int(len(rel) * 0.9)]}
                            if rel else {"n": 0})
        sizes = []
        for d in sample:
            t = requests.get(f"{DATA_API}/{s}/trades", headers=h, timeout=30, params={
                "start": _utc(d, "09:30"), "end": _utc(d, "09:30", 5), "feed": "sip", "limit": 1000}).json()
            op = [x["s"] for x in (t.get("trades") or []) if set(x.get("c") or []) & {"O", "Q"}]
            sizes.append(max(op) if op else 0)
        px = out["volume"].get(s, {}).get("last_close", float("nan"))
        out["open_print"][s] = {"shares": sizes, "median_shares": st.median(sizes),
                                "median_dollar": st.median(sizes) * px}
    out["sample_days"] = sample
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--end", required=True, help="last session (YYYY-MM-DD, not today: SIP needs > 15 min)")
    ap.add_argument("--out", type=Path, default=Path("reports/live_readiness/liquidity_probe.json"))
    ap.add_argument("--symbols", default=",".join(SYMBOLS))
    a = ap.parse_args(argv)
    res = probe([s.strip() for s in a.symbols.split(",") if s.strip()], a.end, _keys())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1))
    for s in res["assets"]:
        v, sp, o = res["volume"].get(s, {}), res["spread"][s], res["open_print"][s]
        print(f"{s:5} frac={res['assets'][s]['fractionable']!s:5} ADV ${v.get('median_dollar', 0) / 1e6:10.2f}M "
              f"spread {sp.get('median_bps', float('nan')):6.1f}/{sp.get('p90_bps', float('nan')):6.1f} bps "
              f"open print ${o['median_dollar']:,.0f}")


if __name__ == "__main__":
    main()
