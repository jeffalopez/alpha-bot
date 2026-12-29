"""After-tax measurement: what each paper slot and virtual ledger would be worth if everything were sold today.

    python -m alpha_bot.monitor.after_tax --root <paper-reports> [--slot slotN] [--json out.json]

The goal (ISSUES.md Goals) is more money than buy-and-hold SPY **after costs and tax** in a taxable account. A book
that beats SPY pre-tax by trading a lot can lose after tax: every short-term gain is taxed at the ordinary rate
each year, while SPY's gain is deferred until it is sold. This module puts a number on it. Measurement only: it
reads the slot's own fills and the paper-adjustment ledger, never a broker, and changes no trading decision.

**Method** (deterministic; the lot engine is `backtest/tax.py` `run_ledger`, already tested for C6):
- **Lots.** Every fill (shares, fill price) opens or closes tax lots, **FIFO** by default (Alpaca's only method;
  `method` in the config). Shares the account already held when its record starts are opened at the start
  session's close (the report's own position prices): the measurement is "since the start", like the return.
  Fills on one day are ordered buys first (a long-only book never sells what it doesn't hold; the wash-sale
  window ignores the order anyway).
- **Realized gains** are short-term (held ≤ 1 year) or long-term; GLD/IAU long-term gains are collectibles; Section
  1256 funds (DBC) are 60% long / 40% short (no wash-sale rule). The year-end 1256 mark is not booked separately:
  with flat rates the total tax is the same, only its year differs.
- **Wash sales** (IRC §1091): a loss is disallowed when the **same symbol** is bought within 30 days before or
  after the sale (fills up to the as-of date only); the disallowed loss moves into the replacement lot's basis
  and the holding period is tacked on, so it is deferred, not lost. "Substantially identical" *different*
  symbols (SPY vs IVV/VOO) are **out of scope**: every symbol is its own group.
- **Dividends** come from the paper-adjustment ledger (the cash a live account would have received, ex-date keyed).
  Qualified share: the fund's typical qualified share (`backtest/tax.py` table; common stocks 100%, bond and
  T-bill funds 0%) × the share of the shares that pass the holding test (held more than 60 days in the 121 days
  around the ex-date, FIFO; shares still held are assumed to stay held). REIT, foreign and other non-qualified
  stock dividends are not identified (they count as qualified: this flatters stock books slightly).
- **Tax due if sold today** = tax on everything realized so far + tax on dividends so far + tax on selling every
  lot at today's price (the deferred tax). Flat rates from `config/tax_rates.yml` (assumptions, not advice):
  default top 2026 federal, 37% short-term/ordinary and 20% long-term/qualified, plus 3.8% NIIT, no state.
  `loss_credit: true` (default) values a net loss at its rate (the investor has other gains to absorb it, the
  SEC's after-tax-return convention for a fund sale); false values it at 0.
- **Liquidation value** = equity − tax due. Taxes are not deducted along the way (paper accounts pay none), so the
  return lost by paying a year's tax early is not modeled: small over months, it understates the drag of
  high-turnover books over several years.
- **Netted figure, reported beside it** (`tax_due_netted`, extra information only): the figure above values every
  short-term loss at the short-term rate even when the same account's own long-term gains would absorb it, i.e. it
  assumes *other short-term gains* elsewhere. `netted_tax` applies the law to this account alone: each calendar year's
  short- and long-term results are netted, at most $3,000 a year of a net loss comes off other income, the rest is
  carried forward (a carry left at the end is worth nothing here and is reported). ``tax_due`` and every after-tax
  return built on it are unchanged: pre-registered tests (FWD-TLH) froze that convention.
- **SPY benchmark, same treatment** (`spy_after_tax`): bought at the start and held, its dividends taxed (95%
  qualified) and its price gain taxed as if sold today (short- or long-term by the days held). Paper slots use the
  report's SPY price and total returns; virtual ledgers use total-return-adjusted prices for both the book and
  SPY, so their dividends are taxed as part of the gain at the sale (like-for-like within the virtual family).

Fail-soft: every reader returns ``{"error": ...}`` instead of raising, so a slot that can't be measured shows "—".
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.backtest.tax import DEFAULT_SECURITIES, SecurityTax, Trade, run_ledger

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RATES = REPO_ROOT / "config" / "tax_rates.yml"
QUALIFIED_DAYS = 60          # a dividend is qualified if the shares were held MORE than 60 days ...
QUALIFIED_WINDOW = 60        # ... in the 121-day period starting 60 days before the ex-date (IRS Pub. 550)
SPY_QUALIFIED = 0.95         # backtest/tax.py DEFAULT_SECURITIES["SPY"]
NOTE = ("after tax = what would be left if everything were sold today and every tax paid (assumed rates: "
        "{rates}; FIFO lots; assumptions, not tax advice)")

# Tax classes beyond backtest/tax.py's table. Anything not listed is a common stock / equity fund (100% qualified).
EXTRA_SECURITIES: dict[str, SecurityTax] = {
    **{s: SecurityTax("bond", state_exempt=1.0) for s in ("SHY", "SHV", "SGOV", "GOVT", "VGSH", "VGIT", "IEI",
                                                          "SCHO", "SPTS", "TIP", "STIP")},
    **{s: SecurityTax("bond") for s in ("AGG", "BND", "LQD", "HYG", "JNK", "BNDX", "EMB", "MUB")},
    "IAU": SecurityTax("collectible"), "SLV": SecurityTax("collectible"),
    "PDBC": SecurityTax("equity", qualified=0.0),
    **{s: SecurityTax("levered") for s in ("SSO", "QLD", "TQQQ", "SPXL", "UWM", "TNA", "UBT")},
    **{s: SecurityTax("equity", qualified=0.95) for s in ("SCHX", "IWB", "VTI", "ITOT", "SCHB", "VV", "SPLG")},
    **{s: SecurityTax("equity", qualified=0.9) for s in ("AVUV", "IJS", "IWM", "VBR")},
}


# ===================================================================== rates
@dataclass(frozen=True)
class TaxRates:
    federal_short: float = 0.37
    federal_long: float = 0.20
    niit: float = 0.038
    state: float = 0.0
    collectibles_cap: float = 0.28
    method: str = "FIFO"
    loss_credit: bool = True

    def __post_init__(self) -> None:
        for f in ("federal_short", "federal_long", "niit", "state", "collectibles_cap"):
            v = getattr(self, f)
            if not (isinstance(v, int | float) and math.isfinite(v) and 0 <= v < 1):
                raise ValueError(f"tax rate {f} must be in [0, 1), got {v!r}")
        if self.method not in ("FIFO", "LIFO", "HIFO", "MINTAX"):
            raise ValueError(f"method must be FIFO, LIFO, HIFO or MINTAX, got {self.method!r}")

    @property
    def short(self) -> float:
        """Short-term gains, ordinary dividends, interest."""
        return self.federal_short + self.niit + self.state

    @property
    def long(self) -> float:
        """Long-term gains, qualified dividends."""
        return self.federal_long + self.niit + self.state

    @property
    def collectible(self) -> float:
        return min(self.collectibles_cap, self.federal_short) + self.niit + self.state

    def rate(self, term: str) -> float:
        return {"ST": self.short, "LT": self.long, "COLL": self.collectible}[term]

    def words(self) -> str:
        st = f"{self.state:.1%} state" if self.state else "no state tax"
        return (f"{self.short:.1%} short-term/ordinary, {self.long:.1%} long-term/qualified incl. "
                f"{self.niit:.1%} NIIT, {st}")


def load_rates(path: Path | str | None = None) -> TaxRates:
    """`config/tax_rates.yml` (missing file → the documented defaults)."""
    p = Path(path) if path else DEFAULT_RATES
    if not p.exists():
        return TaxRates()
    import yaml

    raw = yaml.safe_load(p.read_text()) or {}
    known = {f.name for f in fields(TaxRates)}
    extra = set(raw) - known
    if extra:
        raise ValueError(f"{p}: unknown keys {sorted(extra)}")
    return TaxRates(**raw)


def security(symbol: str) -> SecurityTax:
    return DEFAULT_SECURITIES.get(symbol) or EXTRA_SECURITIES.get(symbol) or SecurityTax("equity", qualified=1.0)


# ===================================================================== core (pure)
def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _day(x: Any) -> pd.Timestamp:
    return pd.Timestamp(str(x)[:10])


def _ordered(fills: Iterable[Mapping], asof: pd.Timestamp) -> list[dict]:
    """Valid fills dated ≤ asof, by day, buys before sells within a day (stable otherwise)."""
    out = []
    for i, f in enumerate(fills):
        q, p = _num(f.get("qty")), _num(f.get("price"))
        side = f.get("side")
        if not f.get("symbol") or not f.get("date") or side not in ("buy", "sell") or not q or q <= 0 or not p:
            continue
        d = _day(f["date"])
        if d > asof:
            continue
        out.append({"date": d, "symbol": str(f["symbol"]), "side": side, "qty": q, "price": p, "i": i})
    return sorted(out, key=lambda f: (f["date"], f["side"] == "sell", f["i"]))


def _trades(fills: list[dict], opening: Mapping[str, tuple[float, float]], start: pd.Timestamp | None,
            notes: list[str]) -> list[Trade]:
    """Signed `Trade`s (buys at 00:00, sells at 12:00 so the lot engine keeps buys-first), sells clipped to the
    holding the fills imply (a missed fill must not crash the measurement)."""
    held: dict[str, float] = {}
    out: list[Trade] = []
    t0 = start if start is not None else (fills[0]["date"] if fills else pd.Timestamp("1970-01-01"))
    for s, (q, p) in sorted(opening.items()):
        if q > 0 and p and p > 0:
            out.append(Trade(t0, s, float(q), float(p)))
            held[s] = float(q)
    clipped: dict[str, float] = {}
    for f in fills:
        s, q = f["symbol"], f["qty"]
        if f["side"] == "buy":
            out.append(Trade(f["date"], s, q, f["price"]))
            held[s] = held.get(s, 0.0) + q
            continue
        h = held.get(s, 0.0)
        if q > h * (1 + 1e-9) + 1e-9:
            clipped[s] = clipped.get(s, 0.0) + q - h
            q = h
        if q <= 1e-12:
            continue
        out.append(Trade(f["date"] + pd.Timedelta(hours=12), s, -q, f["price"]))
        held[s] = h - q
    for s, q in sorted(clipped.items()):
        notes.append(f"{s}: sells exceed the shares the fills imply by {q:g} (a fill missing from the record); "
                     "clipped")
    return out


def _pieces(trades: list[Trade]) -> dict[str, list[list]]:
    """FIFO share pieces per symbol: [qty, acquired, sold_or_None], ignoring wash-sale tacking (holding test only)."""
    lots: dict[str, list[list]] = {}
    for t in sorted(trades, key=lambda t: t.date):
        L = lots.setdefault(t.symbol, [])
        if t.qty > 0:
            L.append([t.qty, t.date.normalize(), None])
            continue
        need = -t.qty
        for piece in L:
            if need <= 1e-12:
                break
            if piece[2] is not None:
                continue
            if piece[0] <= need + 1e-12:
                piece[2] = t.date.normalize()
                need -= piece[0]
            else:
                L.append([piece[0] - need, piece[1], None])     # the unsold rest keeps its acquisition date
                piece[0], piece[2] = need, t.date.normalize()
                need = 0.0
        L.sort(key=lambda p: (p[1], p[2] is None))
    return lots


def qualified_share(pieces: list[list], ex_date: pd.Timestamp, asof: pd.Timestamp) -> float:
    """Share of the shares held at the ex-date that pass the holding test: held more than 60 days in the 121 days
    starting 60 days before the ex-date. Shares still held at `asof` are assumed to stay held."""
    lo, hi = ex_date - pd.Timedelta(days=QUALIFIED_WINDOW), ex_date + pd.Timedelta(days=QUALIFIED_WINDOW)
    tot = ok = 0.0
    for q, acq, sold in pieces:
        if acq >= ex_date or (sold is not None and sold < ex_date):
            continue                                   # bought on/after the ex-date or sold before it: no dividend
        end = hi if sold is None or sold > asof else min(sold, hi)
        days = (end - max(acq, lo)).days
        tot += q
        ok += q if days > QUALIFIED_DAYS else 0.0
    return ok / tot if tot > 0 else 1.0


def netted_tax(realized: Iterable[Mapping], rates: TaxRates) -> dict[str, float]:
    """Capital-gains tax on `run_ledger` rows ({date, gain, term, ...}, the liquidation included) for an investor with
    no other gains: year by year, ST and LT netted, $3,000 a year of a net loss against other income (none when
    `loss_credit` is false), the rest carried (`backtest/tlh.year_tax`). ``carry`` = the unused loss at the end."""
    from alpha_bot.backtest import tlh

    law = tlh.TaxRates(ordinary=rates.short, long_term=rates.long, collectible_cap=rates.collectible,
                       ordinary_offset=3000.0 if rates.loss_credit else 0.0)
    years: dict[int, dict[str, float]] = {}
    for row in realized:
        y = years.setdefault(pd.Timestamp(row["date"]).year, {"ST": 0.0, "LT": 0.0, "COLL": 0.0})
        y[row["term"]] += float(row["gain"])
    tax = carry_st = carry_lt = 0.0
    for y in range(min(years), max(years) + 1) if years else ():
        g = years.get(y, {"ST": 0.0, "LT": 0.0, "COLL": 0.0})
        t = tlh.year_tax(g["ST"], g["LT"], g["COLL"], 0.0, 0.0, carry_st, carry_lt, law, y)
        tax, carry_st, carry_lt = tax + t.tax, t.carry_st, t.carry_lt
    return {"tax": tax, "carry": carry_st + carry_lt}


def tax_position(fills: Iterable[Mapping], asof: date | str | pd.Timestamp, prices: Mapping[str, float], *,
                 rates: TaxRates | None = None, dividends: Iterable[Mapping] = (),
                 opening: Mapping[str, tuple[float, float]] | None = None,
                 start: date | str | pd.Timestamp | None = None) -> dict[str, Any]:
    """Tax due at `asof` if every lot were sold at `prices` (pure).

    fills: {date, symbol, side buy|sell, qty > 0, price} (dates > asof ignored). opening: {symbol: (qty, price)}
    held at `start`. dividends: {ex_date, symbol, amount ($)} (ex-dates > asof ignored). A held symbol missing
    from `prices` is valued at its last fill price (noted)."""
    r = rates or TaxRates()
    T = _day(asof)
    t0 = _day(start) if start is not None else None
    notes: list[str] = []
    fl = _ordered(fills, T)
    trades = _trades(fl, opening or {}, t0, notes)
    symbols = sorted({t.symbol for t in trades})
    secmap = {s: security(s) for s in symbols}
    last_fill = {}
    for t in trades:
        last_fill[t.symbol] = t.price
    held: dict[str, float] = {}
    for t in trades:
        held[t.symbol] = held.get(t.symbol, 0.0) + t.qty
    px: dict[str, float] = {}
    for s, q in held.items():
        p = _num(prices.get(s))
        if p is None or p <= 0:
            p = last_fill[s]
            if q > 1e-6:
                notes.append(f"{s}: no price at {T.date()}, valued at its last fill ({p:g})")
        px[s] = p
    led = run_ledger(trades, securities=secmap, method=r.method, liquidate_at=T + pd.Timedelta(hours=23),
                     liquidation_price=px)
    out: dict[str, Any] = {"asof": str(T.date()), "method": r.method,
                           "realized": {"ST": 0.0, "LT": 0.0, "COLL": 0.0},
                           "unrealized": {"ST": 0.0, "LT": 0.0, "COLL": 0.0},
                           "wash_disallowed": 0.0, "sales": 0, "market_value": 0.0, "sold": 0.0}
    for row in led.realized:
        k = "unrealized" if row["liquidation"] else "realized"
        out[k][row["term"]] += row["gain"]
        if not row["liquidation"]:
            out["wash_disallowed"] += row["disallowed"]
            out["sales"] += 1
            out["sold"] += row["proceeds"]
        else:
            out["market_value"] += row["proceeds"]
    pieces = _pieces(trades)
    q_amt = o_amt = 0.0
    for d in dividends:
        amt, ex = _num(d.get("amount")), d.get("ex_date")
        if not amt or not ex or _day(ex) > T:
            continue
        sec = security(str(d.get("symbol")))
        share = sec.qualified * qualified_share(pieces.get(str(d.get("symbol")), []), _day(ex), T)
        q_amt += amt * share
        o_amt += amt * (1 - share)
    cap_realized = sum(r.rate(k) * v for k, v in out["realized"].items())
    cap_unrealized = sum(r.rate(k) * v for k, v in out["unrealized"].items())
    scale = 0.0 if not r.loss_credit and cap_realized + cap_unrealized < 0 else 1.0
    out.update(dividends_qualified=q_amt, dividends_ordinary=o_amt,
               tax_realized=cap_realized * scale, tax_unrealized=cap_unrealized * scale,
               tax_dividends=r.long * q_amt + r.short * o_amt, notes=notes)
    out["tax_due"] = out["tax_realized"] + out["tax_unrealized"] + out["tax_dividends"]
    # extra, reported only (module docstring "Netted figure"): `tax_due` keeps the committed convention
    net = netted_tax(led.realized, r)
    out["tax_due_netted"], out["loss_carry"] = net["tax"] + out["tax_dividends"], net["carry"]
    return out


def spy_after_tax(price_return: float | None, total_return: float | None, days_held: int,
                  rates: TaxRates | None = None, qualified: float = SPY_QUALIFIED) -> float | None:
    """Buy-and-hold SPY's after-tax return if sold today, per $1 at the start (pure). Dividends = total − price
    return (taxed at the qualified / ordinary mix); the price gain is taxed short- or long-term by the days held.
    Virtual ledgers pass total return for both (dividends inside the gain)."""
    r = rates or TaxRates()
    if price_return is None or total_return is None:
        return None
    div = max(total_return - price_return, 0.0)
    gain = total_return - div
    cg = (r.long if days_held > 365 else r.short) * gain
    if not r.loss_credit:
        cg = max(cg, 0.0)
    tax = div * (qualified * r.long + (1 - qualified) * r.short) + cg
    return total_return - tax


def days_held(start: date | str, asof: date | str) -> int:
    return (_day(asof) - _day(start)).days


# ===================================================================== paper-slot readers
def _read(p: Path) -> Any:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def slot_after_tax(root: Path | str, slot, rates: TaxRates | None = None, series: bool = False) -> dict[str, Any]:
    """One slot's after-tax position at its latest record (and, with `series`, at each report date). Never raises."""
    try:
        return _slot_after_tax(Path(root), slot, rates or TaxRates(), series)
    except Exception as e:  # noqa: BLE001 - measurement only: a broken record shows "—"
        return {"slot": slot.name, "error": f"{type(e).__name__}: {e}"[:300]}


def _slot_after_tax(root: Path, slot, rates: TaxRates, want_series: bool) -> dict[str, Any]:
    from alpha_bot.monitor import paper_adjust as pa

    fills = [f for f in pa.slot_fills(root, slot) if f.get("date") and f.get("symbol")]
    adj = pa.adjusted_series(root, slot.name)
    eq = adj if adj is not None and len(adj) else pa.raw_equity(root, slot)
    if eq is None or len(eq) < 1:
        return {"slot": slot.name, "error": "no equity record yet"}
    start, e0 = eq.index[0], float(eq.iloc[0])
    reports: dict[str, dict] = {}
    opening: dict[str, tuple[float, float]] = {}
    notes: list[str] = []
    if slot.role != pa.DAYLAB_ROLE:
        from alpha_bot.monitor.records import load_records

        rec = load_records(root, slot.strategy, slot.name)
        for r in rec.reports.values():
            d = r.get("decision_date")
            if d and isinstance(r.get("positions"), dict):
                reports[str(d)[:10]] = {s: _num((p or {}).get("price")) for s, p in r["positions"].items()
                                        if isinstance(p, dict)}
        bl = (rec.state or {}).get("baseline") or {}
        held: dict[str, float] = {}
        if isinstance(bl.get("positions"), dict) and (rec.state or {}).get("shadow_fills"):
            held = pa.start_from_baseline(bl, fills)
        day0 = str(start.date())
        for f in fills:                       # the account's fills before this record (an earlier strategy)
            if str(f["date"])[:10] <= day0:
                held[f["symbol"]] = held.get(f["symbol"], 0.0) + (1 if f["side"] == "buy" else -1) * float(f["qty"])
        fills = [f for f in fills if str(f["date"])[:10] > day0]
        first_px = reports[min(k for k in reports if k >= day0)] if any(k >= day0 for k in reports) else {}
        for s, q in held.items():
            p = first_px.get(s) or next((f["price"] for f in fills if f["symbol"] == s), None)
            if q > 1e-6 and p:
                opening[s] = (q, float(p))
        if opening:
            notes.append(f"{len(opening)} position(s) held when this record starts ({day0}): opened at that "
                         "day's close")
    led = _read(pa.ledger_path(root, slot.name)) or {}
    divs = [d for d in led.get("dividends") or []
            if _num(d.get("amount")) and str(d.get("ex_date")) > str(start.date())]
    asof = eq.index[-1]
    if reports:
        asof = min(asof, pd.Timestamp(max(reports)))

    def at(t: pd.Timestamp) -> dict[str, Any]:
        k = str(t.date())
        prices = reports.get(k) or (reports[max(x for x in reports if x <= k)] if any(x <= k for x in reports)
                                    else {})
        pos = tax_position(fills, t, prices, rates=rates, dividends=divs, opening=opening, start=start)
        e = float(eq[eq.index <= t].iloc[-1])
        pos.update(equity=e, liquidation_value=e - pos["tax_due"], pre_tax_return=e / e0 - 1,
                   after_tax_return=(e - pos["tax_due"]) / e0 - 1)
        return pos

    out = {"slot": slot.name, "strategy": slot.strategy, "role": slot.role, "start": str(start.date()),
           "equity_start": e0, "basis": "adjusted" if adj is not None and len(adj) else "raw", **at(asof)}
    out["notes"] = notes + out["notes"]
    out["tax_drag"] = out["tax_due"] / e0
    if want_series:
        out["series"] = {}
        for t in [x for x in eq.index if x <= asof]:
            p = at(t)
            out["series"][str(t.date())] = {k: round(p[k], 2) for k in ("equity", "tax_due", "liquidation_value")}
    return out


def attach(perf: dict[str, Any], measured: dict[str, Any], rates: TaxRates) -> dict[str, Any]:
    """The `after_tax` block of a slot's health entry: after-tax return over the report's own window (its return,
    dividend/fee-adjusted when available, minus the tax due as a share of the starting equity) vs SPY's."""
    if measured.get("error"):
        return {"error": measured["error"]}
    base = perf.get("adjusted_return") if perf.get("adjusted_return") is not None else perf.get("return")
    if base is None:
        return {"error": "no return yet"}
    at = base - measured["tax_drag"]
    days = days_held(perf.get("start") or measured["start"], perf.get("through") or measured["asof"])
    spy = spy_after_tax(perf.get("spy_return"), perf.get("spy_total_return"), days, rates)
    return {"return": at, "spy_return": spy, "vs_spy": (at - spy) if spy is not None else None,
            "tax_due": round(measured["tax_due"], 2),
            # this account alone, ST/LT netted, $3k a year of a net loss (reported only; `return` is unchanged)
            "tax_due_netted": round(measured["tax_due_netted"], 2),
            "return_netted": base - measured["tax_due_netted"] / measured["equity_start"],
            "tax_drag": measured["tax_drag"],
            "short_term_realized": round(measured["realized"]["ST"], 2),
            "wash_disallowed": round(measured["wash_disallowed"], 2), "asof": measured["asof"],
            "method": measured["method"]}


def plain_note(rates: TaxRates) -> str:
    return NOTE.format(rates=rates.words())


# ===================================================================== CLI
def run_all(root: Path | str, cfg, rates: TaxRates, only: str | None = None, series: bool = False
            ) -> dict[str, dict]:
    out = {}
    for name, slot in cfg.slots.items():
        if only and name != only:
            continue
        out[name] = slot_after_tax(root, slot, rates, series=series)
    return out


def _pct(x: Any) -> str:
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--slots-file", default=None)
    p.add_argument("--rates", default=None)
    p.add_argument("--slot", default=None)
    p.add_argument("--series", action="store_true")
    p.add_argument("--json", default=None, help="write the full result here")
    a = p.parse_args(argv)
    from alpha_bot.execution.slots import load_slots

    rates = load_rates(a.rates)
    res = run_all(Path(a.root), load_slots(a.slots_file), rates, a.slot, a.series)
    print(f"[after_tax] {plain_note(rates)}")
    for name, r in res.items():
        if r.get("error"):
            print(f"[after_tax] {name}: — ({r['error']})")
            continue
        print(f"[after_tax] {name}: through {r['asof']}, pre-tax {_pct(r['pre_tax_return'])}, "
              f"after tax {_pct(r['after_tax_return'])} (tax due ${r['tax_due']:,.0f}; realized ST "
              f"${r['realized']['ST']:,.0f}, LT ${r['realized']['LT'] + r['realized']['COLL']:,.0f}; "
              f"wash-deferred ${r['wash_disallowed']:,.0f}; {r['sales']} lot sales)")
    if a.json:
        Path(a.json).write_text(json.dumps({"generated_at": datetime.now().isoformat(timespec="seconds"),
                                            "rates": rates.__dict__, "slots": res}, indent=1, default=str) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
