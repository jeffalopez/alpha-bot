"""Lightweight daily data path for the live/paper engine.

The research universe (`data/universe.py`) rebuilds ten years of bars for ~14k candidates.
The daily live run needs none of that:

- **Bars:** only the last `lookback` sessions for the strategy's symbols (adjusted for splits
  and dividends), requested through the decision date `t` (the free SIP plan refuses ranges
  ending today). 500 symbols × 300 sessions ≈ 15 requests.
- **Universe (stock-selection strategies):** the same rule as research (top N by trailing
  60-session median raw dollar volume, raw close > $5, `build_membership`), but candidates
  are *today's* active Alpaca common stocks. That is point-in-time for a live decision, so
  survivorship isn't an issue. It needs ~90 sessions of raw bars for ~5k symbols
  (~50 requests, ~20 s) and is cached per month-end in `<cache>/live/universe_*.json`, so it
  is computed at most once a month.
  `universe_band(lo, hi, ...)` is the same build cut to dollar-volume ranks lo..hi (SM-1: 501-2000,
  `universe.dollar_volume_ranks`), cached as `<cache>/live/universe_ranks{lo}-{hi}_*.json`.
- **Quotes:** `latest_quotes` reads the latest IEX quote per symbol (free feed; pre-market IEX
  quotes for small caps are often absent or stale, so callers keep the quote's timestamp).
- **Corporate actions:** looked up only for symbols that fail the implausible-move check.

Nothing here is cached across days except the monthly universe and the asset list, because
adjusted history changes after every split or dividend.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Protocol

import pandas as pd
import requests

from alpha_bot.data import cache_format
from alpha_bot.data.bulk import BulkBars, clean_bars

CA_URL = "https://data.alpaca.markets/v1/corporate-actions"
QUOTES_URL = "https://data.alpaca.markets/v2/stocks/quotes/latest"
TRADES_URL = "https://data.alpaca.markets/v2/stocks/trades/latest"
TRADES_HIST_URL = "https://data.alpaca.markets/v2/stocks/trades"
PRICE_ACTION_TYPES = ("forward_split,reverse_split,unit_split,stock_dividend,spin_off,cash_merger,"
                      "stock_merger,stock_and_cash_merger,name_change,worthless_removal")


class LiveDataSource(Protocol):
    def daily_bars(self, symbols: list[str], start: date, end: date, adjustment: str = "all"
                   ) -> dict[str, pd.DataFrame]:
        """symbol → OHLCV DataFrame indexed by tz-naive session date, `start`..`end` inclusive.
        Symbols without data are omitted or empty."""
        ...

    def corporate_action_symbols(self, symbols: list[str], start: date, end: date) -> set[str]:
        """Symbols with a split, spin-off, merger, etc. with an ex/effective date in [start, end]."""
        ...

    def position_actions(self, symbols: list[str], start: date, end: date) -> list[dict]:
        """Optional (reconciliation): the actions' share-count effects, `parse_position_actions` rows."""
        ...

    def split_actions(self, symbols: list[str], start: date, end: date) -> list[dict]:
        """Optional (execution/corpactions.py): splits ``{"symbol", "ex_date", "ratio"}`` in [start, end]."""
        ...

    def universe(self, n: int, asof: date, sessions: pd.DatetimeIndex) -> list[str]:
        """Top-n liquid common stocks as of session `asof` (data ≤ asof only)."""
        ...


class AlpacaLiveData:
    def __init__(self, settings=None, cache_dir: Path | str = "data/cache/live", broker=None, log=print) -> None:
        from alpha_bot.config import load_settings

        self.settings = settings or load_settings()
        self.cache_dir = Path(os.path.expanduser(str(cache_dir)))
        cache_format.ensure(self.cache_dir, "live", log=log)     # M8: never read a cache another release wrote
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.broker = broker
        self.log = log or (lambda _m: None)
        self.headers = {"APCA-API-KEY-ID": self.settings.api_key, "APCA-API-SECRET-KEY": self.settings.secret_key}

    def _bulk(self) -> tuple[BulkBars, tempfile.TemporaryDirectory]:
        # Fresh scratch cache per call: adjusted history must never be reused across days.
        tmp = tempfile.TemporaryDirectory(prefix="alpha_live_")
        return BulkBars(self.settings, cache_dir=tmp.name, log=None), tmp

    def daily_bars(self, symbols, start, end, adjustment="all"):
        return self._regular_opens(self._daily_bars(symbols, start, end, adjustment), start, end, adjustment)

    def _daily_bars(self, symbols, start, end, adjustment="all"):
        bulk, tmp = self._bulk()
        try:
            got = bulk.fetch(sorted(set(symbols)), start, end, adjustment=adjustment)
        finally:
            tmp.cleanup()
        cols = ["open", "high", "low", "close", "volume"]
        return {s: clean_bars(df)[cols] for s, df in got.items() if not df.empty}

    def _regular_opens(self, bars: dict[str, pd.DataFrame], start: date, end: date, adjustment: str
                       ) -> dict[str, pd.DataFrame]:
        """23/5 fix path (data/session_bars.py), only with ALPHA_BOT_DAILY_OPEN_SOURCE=regular: daily opens on and
        after the 23/5 launch are replaced by the first regular trade's price. Default ("bar"): bars unchanged."""
        from alpha_bot.data import session_bars as sb

        if sb.daily_open_source() != "regular" or not bars:
            return bars
        days = sorted({d.date() for df in bars.values() for d in df.index
                       if max(start, sb.NIGHT_SESSION_START) <= d.date() <= end})
        if not days:
            return bars
        opens = sb.regular_opens(self.trades, sorted(bars), days)
        if adjustment != "raw":
            # trades are raw prices: scale each reference open by that day's adjustment (close_adj / close_raw)
            raw = self._daily_bars(sorted(bars), days[0], days[-1], "raw")
            opens = {d: {s: px * f for s, px in o.items()
                         if (f := _adj_factor(bars.get(s), raw.get(s), d)) is not None} for d, o in opens.items()}
        out, patches = sb.apply_regular_opens(bars, opens)
        self.log(f"[live-data] {sb.FLAG_ENV}=regular: {len(patches)} daily open(s) replaced by trade-tape opens")
        return out

    def trades(self, symbols: list[str], start: datetime, end: datetime, feed: str = "sip", timeout: float = 60
               ) -> dict[str, list[dict]]:
        """symbol -> SIP trades in [start, end) as Alpaca returns them ({t, p, s, x, c, z}; read-only, free SIP
        needs `end` 15+ minutes old). Used by the 23/5 daily-open guard (data/session_bars.py)."""
        out: dict[str, list[dict]] = {}
        syms = sorted(set(symbols))
        for i in range(0, len(syms), 200):
            params = {"symbols": ",".join(syms[i:i + 200]), "start": start.isoformat(), "end": end.isoformat(),
                      "feed": feed, "limit": 10000}
            token = None
            while True:
                r = requests.get(TRADES_HIST_URL, headers=self.headers, timeout=timeout,
                                 params=dict(params, **({"page_token": token} if token else {})))
                r.raise_for_status()
                j = r.json()
                for s, tt in (j.get("trades") or {}).items():
                    out.setdefault(s, []).extend(tt)
                token = j.get("next_page_token")
                if not token:
                    break
        return out

    def corporate_action_symbols(self, symbols, start, end):
        if not symbols:
            return set()
        p = {"symbols": ",".join(sorted(symbols)), "types": PRICE_ACTION_TYPES, "start": start.isoformat(),
             "end": end.isoformat(), "limit": 1000}
        r = requests.get(CA_URL, headers=self.headers, params=p, timeout=30)
        r.raise_for_status()
        out: set[str] = set()
        for lst in (r.json().get("corporate_actions") or {}).values():
            for ca in lst:
                for k in ("symbol", "old_symbol", "new_symbol", "acquiree_symbol", "acquirer_symbol",
                          "source_symbol", "target_symbol"):
                    if ca.get(k):
                        out.add(ca[k])
        return out & set(symbols)

    def position_actions(self, symbols: list[str], start: date, end: date) -> list[dict]:
        """Share-count effects (`data.corporate_actions.parse_position_actions`) of the actions in [start, end]
        touching `symbols`. Raises on failure."""
        from alpha_bot.data.corporate_actions import parse_position_actions

        if not symbols:
            return []
        p = {"symbols": ",".join(sorted(symbols)), "types": PRICE_ACTION_TYPES, "start": start.isoformat(),
             "end": end.isoformat(), "limit": 1000}
        r = requests.get(CA_URL, headers=self.headers, params=p, timeout=30)
        r.raise_for_status()
        want = set(symbols)
        return [e for e in parse_position_actions(r.json()) if {e["old"], e["new"]} & want]

    def split_actions(self, symbols: list[str], start: date, end: date) -> list[dict]:
        """Forward/reverse splits of `symbols` with ex-date in [start, end]: ``{"symbol", "ex_date", "ratio"}``
        (ratio = new shares per old share: 2.0 for a 2-for-1, 0.1 for a 1-for-10). Raises on failure."""
        from alpha_bot.data.corporate_actions import fetch_split_actions

        if not symbols:
            return []
        df = fetch_split_actions(self.headers, symbols, start, end, deadline_s=60)
        return [{"symbol": str(r.symbol), "ex_date": pd.Timestamp(r.ex_date).date(), "ratio": 1.0 / float(r.multiplier)}
                for r in df.itertuples() if float(r.multiplier) > 0]

    def universe(self, n, asof, sessions):
        path = self.cache_dir / f"universe_top{n}_{asof.isoformat()}.json"
        if path.exists():
            return json.loads(path.read_text())
        members = sorted(self._ranks(n, asof, sessions))
        _write_json(path, members)
        return members

    def universe_band(self, lo: int, hi: int, asof: date, sessions: pd.DatetimeIndex) -> list[str]:
        """Common stocks with dollar-volume rank in [lo, hi] as of session `asof` (same rule as
        `universe`, cut by rank like research's `strategies.smallmid.rank_band_mask`)."""
        path = self.cache_dir / f"universe_ranks{lo}-{hi}_{asof.isoformat()}.json"
        if path.exists():
            return json.loads(path.read_text())
        ranks = self._ranks(hi, asof, sessions)
        members = sorted(s for s, r in ranks.items() if lo <= r <= hi)
        _write_json(path, members)
        return members

    def _ranks(self, n: int, asof: date, sessions: pd.DatetimeIndex) -> dict[str, int]:
        """symbol -> dollar-volume rank (1 = most liquid) for the top `n` as of `asof` (`build_membership` rule)."""
        from alpha_bot.data.universe import candidate_symbols, dollar_volume_ranks

        if self.broker is None:
            raise RuntimeError("AlpacaLiveData.universe needs a broker for the asset list")
        assets = self.broker.raw_assets()
        cands = candidate_symbols({"active": assets, "inactive": []})
        prior = sessions[sessions <= pd.Timestamp(asof)]
        start = prior[-90].date() if len(prior) >= 90 else asof - timedelta(days=140)
        self.log(f"[live-universe] {len(cands)} candidates, raw bars {start}->{asof}")
        raw = self.daily_bars(list(cands.symbol), start, asof, adjustment="raw")
        close = pd.DataFrame({s: df["close"] for s, df in raw.items()})
        vol = pd.DataFrame({s: df["volume"] for s, df in raw.items()})
        idx = close.index.sort_values()
        close, vol = close.reindex(idx), vol.reindex(idx)
        d = pd.Timestamp(asof)
        if d not in idx:
            raise RuntimeError(f"no raw bars on {asof} for the universe build")
        prio = cands.set_index("symbol")["priority"]
        r = dollar_volume_ranks(close, vol, n=n, priority=prio, dates=pd.DatetimeIndex([d])).loc[d].dropna()
        return {s: int(v) for s, v in r.items()}

    def latest_quotes(self, symbols: list[str], feed: str = "iex", timeout: float = 30) -> dict[str, dict]:
        """symbol -> {bid, ask, ts} of the latest quote (read-only market data). Missing symbols omitted."""
        out: dict[str, dict] = {}
        syms = sorted(set(symbols))
        for i in range(0, len(syms), 200):
            r = requests.get(QUOTES_URL, headers=self.headers,
                             params={"symbols": ",".join(syms[i:i + 200]), "feed": feed}, timeout=timeout)
            r.raise_for_status()
            for s, q in (r.json().get("quotes") or {}).items():
                out[s] = {"bid": float(q.get("bp") or 0.0), "ask": float(q.get("ap") or 0.0), "ts": q.get("t")}
        return out

    def latest_trades(self, symbols: list[str], feed: str = "iex", timeout: float = 30) -> dict[str, dict]:
        """symbol -> {price, ts} of the latest trade (read-only market data; the post-open pass's fallback when a
        quote is one-sided or too wide). Missing symbols omitted."""
        out: dict[str, dict] = {}
        syms = sorted(set(symbols))
        for i in range(0, len(syms), 200):
            r = requests.get(TRADES_URL, headers=self.headers,
                             params={"symbols": ",".join(syms[i:i + 200]), "feed": feed}, timeout=timeout)
            r.raise_for_status()
            for s, x in (r.json().get("trades") or {}).items():
                out[s] = {"price": float(x.get("p") or 0.0), "ts": x.get("t")}
        return out


def _adj_factor(adj: pd.DataFrame | None, raw: pd.DataFrame | None, day: date) -> float | None:
    ts = pd.Timestamp(day)
    if adj is None or raw is None or ts not in adj.index or ts not in raw.index:
        return None
    a, r = float(adj.at[ts, "close"]), float(raw.at[ts, "close"])
    return a / r if r > 0 and a > 0 else None


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj))
    tmp.replace(path)
