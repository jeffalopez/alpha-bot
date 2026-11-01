"""After-tax accounting for backtests: a lot-level ledger plus US federal and state income tax.

Research only. It never trades and never reads the holdout. It reprices the vector engine's results for a
**taxable** account. Sources and assumptions are in `research/results/c6_after_tax.md`.

Pipeline (each step is pure; the ledger works in the engine's own pre-tax units):
1. `trades_from_result(res, opens, closes, slippage_bps)`: share changes reconstructed from a `VectorResult`
   (shares = weight × equity / adjusted close; they're constant between fills because prices are total-return
   adjusted). Each fill is priced at the open, ± slippage, so costs land in basis and proceeds.
2. `run_ledger(...)`: processes, in date order, (a) distributions on the ex-date (`distribution_yields`: cash
   per $ of value at the prior close). They're taxed as income and reinvested: a new lot (DRIP), or for the
   `cash` kind added to basis. (b) Sells, with lot selection FIFO / LIFO / HIFO / MINTAX. (c) Buys. (d) Year-end
   mark-to-market for Section 1256 commodity pools. Wash sales (IRC §1091) are applied to every loss on a
   wash-able kind. The replacement is any purchase of a substantially identical security (`wash_groups`) from
   30 days before to 30 days after the sale. That covers shares bought earlier and still held, the bot's own
   later buys, and `external_buys` in other accounts. Own-account replacements get the disallowed loss added
   to basis and the sold lot's holding period tacked on. An IRA/401k replacement makes the loss permanently
   disallowed (Rev. Rul. 2008-5).
3. `yearly_buckets(ledger)` → per-year ordinary / qualified / short-term / long-term / collectible / state-exempt.
4. `after_tax(...)`: per year, the incremental tax = tax(wages + portfolio) − tax(wages alone), under 2026
   federal law (brackets, standard deduction, 0/15/20% preferential rates, 28% collectibles cap, 3.8% NIIT,
   $3,000 capital-loss deduction with ST/LT carryover) plus state tax (default CA 2025 schedules: gains taxed
   as ordinary income, Treasury interest exempt). It's paid at the last session of each year by scaling the
   whole portfolio by (1 − tax / equity). That's linear, so the pre-tax ledger is reused. A net refund (losses
   offsetting wages) is reinvested the same way. Liquidation at the end is reported separately.

Linearity: every ledger operation scales with the position size, so taxes paid by scaling holdings leave
lot proportions unchanged. The one thing this ignores is the gain realized by the sale that pays the tax
(the same approximation for every strategy and SPY).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

ONE_YEAR = pd.DateOffset(years=1)
WASH_DAYS = 30

# ===================================================================== security tax classes
KINDS = ("equity", "bond", "cash", "levered", "collectible", "sec1256")


@dataclass(frozen=True)
class SecurityTax:
    """How a holding is taxed.

    kind: equity (RIC stock fund), bond (RIC Treasury fund: interest), cash (T-bill accrual, merged into basis),
          levered (RIC daily-reset fund: swap income, ordinary), collectible (grantor trust holding bullion:
          long-term gains taxed at ≤ 28%), sec1256 (commodity-pool partnership with K-1: marked to market
          every Dec 31, 60% long-term / 40% short-term regardless of holding period, no wash-sale rule).
    qualified: share of distributions that are qualified dividends (the rest is ordinary income).
    state_exempt: share of distributions exempt from state tax (US Treasury interest).
    synthetic_yield: yearly distribution yield assumed on days a symbol's price is synthetic (no records).
    """
    kind: str = "equity"
    qualified: float = 0.0
    state_exempt: float = 0.0
    synthetic_yield: float = 0.0

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown kind {self.kind!r}")

    @property
    def wash(self) -> bool:
        return self.kind not in ("sec1256",)


# Defaults for the bot's universe (see research/results/c6_after_tax.md → assumptions). Qualified shares are
# typical issuer figures, not year-specific; Treasury funds' distributions are treated as interest even when a
# year's distribution included capital gains (Yahoo lumps them together).
DEFAULT_SECURITIES: dict[str, SecurityTax] = {
    "SPY": SecurityTax("equity", qualified=0.95),
    "IVV": SecurityTax("equity", qualified=0.95),
    "VOO": SecurityTax("equity", qualified=0.95),
    "EFA": SecurityTax("equity", qualified=0.70),
    "IEF": SecurityTax("bond", state_exempt=1.0),
    "TLT": SecurityTax("bond", state_exempt=1.0),
    "BIL": SecurityTax("cash", state_exempt=1.0),
    "CASH": SecurityTax("cash", state_exempt=1.0),
    "GLD": SecurityTax("collectible"),
    "DBC": SecurityTax("sec1256"),
    "UGL": SecurityTax("sec1256"),
    "UPRO": SecurityTax("levered", synthetic_yield=0.0025),
    "EFO": SecurityTax("levered", synthetic_yield=0.0010),
    "TYD": SecurityTax("levered", synthetic_yield=0.025),
    "TMF": SecurityTax("levered", synthetic_yield=0.015),
}


def security(securities: Mapping[str, SecurityTax], symbol: str) -> SecurityTax:
    if symbol not in securities:
        raise KeyError(f"no tax class for {symbol!r}; add it to `securities`")
    return securities[symbol]


# ===================================================================== ledger types
@dataclass(frozen=True)
class Trade:
    date: pd.Timestamp
    symbol: str
    qty: float          # > 0 buy, < 0 sell (engine units)
    price: float        # cash per unit, costs included (buy: paid, sell: received)


@dataclass(frozen=True)
class ExternalBuy:
    """A purchase in another account (IRA, 401k, spouse's account) that can trigger a wash sale."""
    date: pd.Timestamp
    symbol: str
    value: float        # $ bought
    retirement: bool = True   # IRA/401k: a washed loss is lost for good (Rev. Rul. 2008-5)


@dataclass
class Lot:
    symbol: str
    qty: float
    basis: float                 # total $ basis
    acquired: pd.Timestamp       # holding-period start (tacked for wash replacements)
    bought: pd.Timestamp         # actual purchase date (the 30-day window uses this)
    used: bool = False           # already absorbed a washed loss (a share replaces only once)

    def take(self, q: float) -> Lot:
        """Split off `q` units (basis pro rata); self keeps the rest."""
        frac = q / self.qty if self.qty > 0 else 0.0
        piece = replace(self, qty=q, basis=self.basis * frac)
        self.qty -= q
        self.basis -= piece.basis
        return piece


@dataclass
class Ledger:
    realized: list[dict] = field(default_factory=list)
    income: list[dict] = field(default_factory=list)
    lots: dict[str, list[Lot]] = field(default_factory=dict)

    def holdings(self) -> dict[str, float]:
        return {s: sum(lot.qty for lot in v) for s, v in self.lots.items() if v}

    def basis(self) -> dict[str, float]:
        return {s: sum(lot.basis for lot in v) for s, v in self.lots.items() if v}


METHODS = ("FIFO", "LIFO", "HIFO", "MINTAX")


def _order(lots: list[Lot], method: str, price: float, date: pd.Timestamp) -> list[Lot]:
    if method == "FIFO":
        return sorted(lots, key=lambda x: x.bought)
    if method == "LIFO":
        return sorted(lots, key=lambda x: x.bought, reverse=True)
    if method == "HIFO":
        return sorted(lots, key=lambda x: -(x.basis / x.qty if x.qty > 0 else 0.0))
    if method == "MINTAX":   # cheapest estimated tax per unit first: ST losses, LT losses, small LT gains, ST gains
        def tax_per_unit(x: Lot) -> float:
            g = price - (x.basis / x.qty if x.qty > 0 else 0.0)
            return g * (0.20 if date > x.acquired + ONE_YEAR else 0.40)
        return sorted(lots, key=tax_per_unit)
    raise ValueError(f"method must be one of {METHODS}")


def _term(kind: str, acquired: pd.Timestamp, date: pd.Timestamp) -> str:
    lt = date > acquired + ONE_YEAR        # "more than one year" (Pub. 550): sold after the anniversary
    if not lt:
        return "ST"
    return "COLL" if kind == "collectible" else "LT"


def run_ledger(trades: Iterable[Trade], *, closes: pd.DataFrame | None = None,
               distribution_yields: pd.DataFrame | None = None,
               securities: Mapping[str, SecurityTax] = DEFAULT_SECURITIES, method: str = "FIFO",
               wash_groups: Mapping[str, str] | None = None, external_buys: Iterable[ExternalBuy] = (),
               liquidate_at: pd.Timestamp | None = None, liquidation_price: Mapping[str, float] | None = None,
               ) -> Ledger:
    """Process trades and distributions into realized gains/losses and income (pre-tax engine units).

    `closes` (dates × symbols, adjusted) is needed for distributions (value at the prior close), 1256
    year-end marks, cross-symbol wash matching, and liquidation. `distribution_yields` (dates × symbols):
    cash paid on the ex-date per $ of value at the prior close. `wash_groups`: symbol → group key for
    "substantially identical" (default: each symbol alone). `liquidate_at`: sell every lot at that date's
    close (or `liquidation_price`) after all other events, flagged `liquidation=True`; no wash test then.
    """
    if method not in METHODS:
        raise ValueError(f"method must be one of {METHODS}")
    groups = dict(wash_groups or {})
    grp = lambda s: groups.get(s, s)  # noqa: E731
    trades = sorted((t for t in trades if t.qty != 0), key=lambda t: (t.date, t.qty > 0))   # sells first
    ext = sorted(external_buys, key=lambda e: e.date)
    ext_cap = [e.value for e in ext]
    buy_cap = [t.qty if t.qty > 0 else 0.0 for t in trades]     # wash-replacement capacity per future buy
    pending: dict[int, list[tuple[float, float, pd.Timedelta]]] = {}
    led = Ledger()

    dates = sorted({t.date for t in trades})
    if distribution_yields is not None:
        dy = distribution_yields.fillna(0.0)
        dy = dy.loc[:, (dy != 0).any()]
        dy = dy[(dy != 0).any(axis=1)]
        dates = sorted(set(dates) | set(dy.index))
    else:
        dy = None
    year_ends: set[pd.Timestamp] = set()
    if closes is not None and any(security(securities, s).kind == "sec1256" for s in closes.columns
                                  if s in securities):
        yr = pd.Series(closes.index.year, index=closes.index)
        year_ends = set(closes.index[yr.ne(yr.shift(-1)).to_numpy()])
        dates = sorted(set(dates) | year_ends)
    if closes is not None:
        cidx = closes.index
        carr = {s: closes[s].ffill().to_numpy(dtype=float) for s in closes.columns}

    def px(sym: str, d: pd.Timestamp) -> float:
        """Close on d (or the last one before)."""
        if closes is None:
            raise ValueError("closes are required here")
        i = cidx.searchsorted(d, side="right") - 1
        return float(carr[sym][i]) if i >= 0 else float("nan")

    def prev_px(sym: str, d: pd.Timestamp) -> float:
        if closes is None:
            raise ValueError("closes are required for distributions")
        i = cidx.searchsorted(d, side="left") - 1
        return float(carr[sym][i]) if i >= 0 else float("nan")

    ti = 0
    for d in dates:
        # (a) distributions on holdings at the prior close
        if dy is not None and d in dy.index:
            for sym, y in dy.loc[d].items():
                if y == 0 or not led.lots.get(sym):
                    continue
                sec = security(securities, sym)
                q_tot = sum(lot.qty for lot in led.lots[sym])
                p0 = prev_px(sym, d)
                if not np.isfinite(p0) or q_tot <= 0:
                    continue
                amount = q_tot * p0 * float(y)
                led.income.append({"date": d, "symbol": sym, "amount": amount,
                                   "qualified": amount * sec.qualified, "ordinary": amount * (1 - sec.qualified),
                                   "state_exempt": amount * sec.state_exempt})
                if sec.kind == "cash":
                    for lot in led.lots[sym]:
                        lot.basis += amount * lot.qty / q_tot
                else:
                    f = min(float(y), 1.0)
                    for lot in led.lots[sym]:
                        lot.qty *= 1 - f
                    led.lots[sym].append(Lot(sym, q_tot * f, amount, d, d))
        # (b) sells then (c) buys dated d
        while ti < len(trades) and trades[ti].date == d:
            t = trades[ti]
            if t.qty < 0:
                _sell(led, t, ti, trades, buy_cap, pending, ext, ext_cap, securities, method, grp, px)
            else:
                _buy(led, t, pending.pop(ti, []))
            ti += 1
        # (d) Section 1256 year-end mark-to-market
        if d in year_ends:
            for sym, lots in led.lots.items():
                if lots and security(securities, sym).kind == "sec1256":
                    p = px(sym, d)
                    for lot in lots:
                        g = lot.qty * p - lot.basis
                        _record_1256(led, d, sym, lot.qty * p, lot.basis, g, mtm=True)
                        lot.basis = lot.qty * p
    if liquidate_at is not None:
        for sym, lots in list(led.lots.items()):
            if not lots:
                continue
            sec = security(securities, sym)
            p = (liquidation_price or {}).get(sym) or px(sym, liquidate_at)
            for lot in lots:
                proceeds = lot.qty * p
                g = proceeds - lot.basis
                if sec.kind == "sec1256":
                    _record_1256(led, liquidate_at, sym, proceeds, lot.basis, g, liquidation=True)
                else:
                    led.realized.append({"date": liquidate_at, "symbol": sym, "qty": lot.qty, "proceeds": proceeds,
                                         "basis": lot.basis, "gain": g, "term": _term(sec.kind, lot.acquired,
                                                                                       liquidate_at),
                                         "disallowed": 0.0, "lost": 0.0, "liquidation": True, "mtm": False})
            led.lots[sym] = []
    return led


def _record_1256(led: Ledger, d, sym, proceeds, basis, g, *, mtm=False, liquidation=False) -> None:
    for term, share in (("LT", 0.6), ("ST", 0.4)):
        led.realized.append({"date": d, "symbol": sym, "qty": float("nan"), "proceeds": proceeds * share,
                             "basis": basis * share, "gain": g * share, "term": term, "disallowed": 0.0,
                             "lost": 0.0, "liquidation": liquidation, "mtm": mtm})


def _buy(led: Ledger, t: Trade, adjustments: list[tuple[float, float, pd.Timedelta]]) -> None:
    q_left = t.qty
    lots = led.lots.setdefault(t.symbol, [])
    for q, disallowed, held in adjustments:     # pieces that replace earlier washed losses
        q = min(q, q_left)
        if q <= 0:
            continue
        lots.append(Lot(t.symbol, q, q * t.price + disallowed, t.date - held, t.date, used=True))
        q_left -= q
    if q_left > 1e-15:
        lots.append(Lot(t.symbol, q_left, q_left * t.price, t.date, t.date))


def _sell(led, t, ti, trades, buy_cap, pending, ext, ext_cap, securities, method, grp, px) -> None:
    sym, d, p = t.symbol, t.date, t.price
    sec = security(securities, sym)
    lots = led.lots.get(sym, [])
    need = -t.qty
    held = sum(lot.qty for lot in lots)
    if need > held * (1 + 1e-9) + 1e-12:
        raise ValueError(f"{d.date()} sell of {need} {sym} exceeds holdings {held}")
    need = min(need, held)
    pieces: list[Lot] = []
    for lot in _order(lots, method, p, d):
        if need <= 1e-15:
            break
        q = min(lot.qty, need)
        pieces.append(lot.take(q) if q < lot.qty else _detach(lot))
        need -= q
    led.lots[sym] = [lot for lot in lots if lot.qty > 1e-15]
    for piece in pieces:
        proceeds = piece.qty * p
        g = proceeds - piece.basis
        if sec.kind == "sec1256":
            _record_1256(led, d, sym, proceeds, piece.basis, g)
            continue
        disallowed = lost = 0.0
        if g < 0 and sec.wash:
            disallowed, lost = _wash(led, piece, g, d, ti, trades, buy_cap, pending, ext, ext_cap, grp, px)
        led.realized.append({"date": d, "symbol": sym, "qty": piece.qty, "proceeds": proceeds, "basis": piece.basis,
                             "gain": g + disallowed + lost, "term": _term(sec.kind, piece.acquired, d),
                             "disallowed": disallowed, "lost": lost, "liquidation": False, "mtm": False})


def _detach(lot: Lot) -> Lot:
    piece = replace(lot)
    lot.qty, lot.basis = 0.0, 0.0
    return piece


def _wash(led, piece, loss, d, ti, trades, buy_cap, pending, ext, ext_cap, grp, px) -> tuple[float, float]:
    """Match the loss on `piece` (sold at d) to replacement purchases within ±30 days, earliest first.
    Returns (disallowed and deferred into own-account replacements, disallowed for good via an IRA)."""
    g = grp(piece.symbol)
    lo, hi = d - pd.Timedelta(days=WASH_DAYS), d + pd.Timedelta(days=WASH_DAYS)
    def ratio(other: str) -> float:          # units of `other` per sold unit, by value at d
        return 1.0 if other == piece.symbol else px(piece.symbol, d) / px(other, d)

    cands: list[tuple[pd.Timestamp, str, object]] = []
    for s, lots in led.lots.items():
        if grp(s) != g:
            continue
        for lot in lots:
            if not lot.used and lo <= lot.bought <= d and lot.qty > 0:
                cands.append((lot.bought, "lot", lot))
    for j in range(ti + 1, len(trades)):
        tj = trades[j]
        if tj.date > hi:
            break
        if tj.qty > 0 and grp(tj.symbol) == g and buy_cap[j] > 0:
            cands.append((tj.date, "buy", j))
    for k, e in enumerate(ext):
        if lo <= e.date <= hi and grp(e.symbol) == g and ext_cap[k] > 0:
            cands.append((e.date, "ext", k))
    cands.sort(key=lambda c: (c[0], {"lot": 0, "buy": 1, "ext": 2}[c[1]]))
    left = piece.qty                               # sold units still unmatched
    held_for = d - piece.acquired
    disallowed = lost = 0.0
    for _, typ, ref in cands:
        if left <= 1e-15:
            break
        if typ == "lot":
            lot = ref
            k = ratio(lot.symbol)
            u = min(left, lot.qty / k)
            part = -loss * u / piece.qty
            rep = lot.take(u * k) if u * k < lot.qty * (1 - 1e-12) else lot
            if rep is not lot:
                led.lots[lot.symbol].append(rep)
            rep.basis += part
            rep.acquired = rep.acquired - held_for
            rep.used = True
            disallowed += part
        elif typ == "buy":
            tj = trades[ref]
            k = ratio(tj.symbol)
            u = min(left, buy_cap[ref] / k)
            part = -loss * u / piece.qty
            buy_cap[ref] -= u * k
            pending.setdefault(ref, []).append((u * k, part, held_for))
            disallowed += part
        else:                                      # IRA: lost for good; another taxable account: deferred
            unit_value = px(piece.symbol, d)       # into that account's basis, outside this ledger. Either
            u = min(left, ext_cap[ref] / unit_value)   # way it leaves this ledger.
            part = -loss * u / piece.qty
            ext_cap[ref] -= u * unit_value
            lost += part
        left -= u
    return disallowed, lost


# ===================================================================== engine → trades
def trades_from_result(res, opens: pd.DataFrame, closes: pd.DataFrame, slippage_bps: float,
                       rel_tol: float = 1e-9) -> list[Trade]:
    """Fills implied by a `VectorResult`: shares_t = weight_t × equity_t / close_t; a change in shares on day t
    filled at the open of t (the engine's fallback: the prior close if the open is missing) ± slippage."""
    idx = res.equity.index
    c = closes.reindex(idx).ffill()
    w = res.weights.reindex(columns=c.columns).fillna(0.0)
    q = w.mul(res.equity, axis=0) / c.where(c > 0)
    q = q.fillna(0.0)
    dq = q.diff()
    dq.iloc[0] = q.iloc[0]
    o = opens.reindex(index=idx, columns=c.columns)
    o = o.where(o > 0).fillna(c.shift(1)).fillna(c)
    slip = slippage_bps / 10_000
    out: list[Trade] = []
    eq = res.equity.to_numpy()
    dqa, opa = dq.to_numpy(), o.to_numpy()
    cols = list(c.columns)
    for i, day in enumerate(idx):
        for j, s in enumerate(cols):
            x = dqa[i, j]
            if abs(x) * opa[i, j] <= rel_tol * eq[i]:
                continue
            out.append(Trade(day, s, float(x), float(opa[i, j] * (1 + slip if x > 0 else 1 - slip))))
    return _clean_sells(out)


def _clean_sells(trades: list[Trade]) -> list[Trade]:
    """Float noise can make a full exit slightly larger than the reconstructed holding: clip sells to it."""
    pos: dict[str, float] = {}
    out = []
    for t in trades:
        h = pos.get(t.symbol, 0.0)
        qty = max(t.qty, -h) if t.qty < 0 else t.qty
        if qty == 0:
            continue
        pos[t.symbol] = h + qty
        out.append(replace(t, qty=qty))
    return out


# ===================================================================== tax law
@dataclass(frozen=True)
class Brackets:
    thresholds: tuple[float, ...]   # lower edges, first = 0
    rates: tuple[float, ...]

    def tax(self, x: float) -> float:
        if x <= 0:
            return 0.0
        t = 0.0
        edges = (*self.thresholds[1:], float("inf"))
        for lo, hi, r in zip(self.thresholds, edges, self.rates, strict=True):
            if x <= lo:
                break
            t += (min(x, hi) - lo) * r
        return t


# 2026 federal (Rev. Proc. 2025-32; One Big Beautiful Bill Act made the TCJA rates permanent).
FED_2026 = {
    "single": {"brackets": Brackets((0, 12_400, 50_400, 105_700, 201_775, 256_225, 640_600),
                                    (0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37)),
               "std": 16_100.0, "zero_top": 49_450.0, "fifteen_top": 545_500.0, "niit": 200_000.0,
               "loss_limit": 3_000.0},
    "mfj": {"brackets": Brackets((0, 24_800, 100_800, 211_400, 403_550, 512_450, 768_700),
                                 (0.10, 0.12, 0.22, 0.24, 0.32, 0.35, 0.37)),
            "std": 32_200.0, "zero_top": 98_900.0, "fifteen_top": 613_700.0, "niit": 250_000.0,
            "loss_limit": 3_000.0},
}
COLLECTIBLES_RATE = 0.28
NIIT_RATE = 0.038

# California 2025 schedules (FTB 540 tax rate schedules; 2026 schedules not yet published). Capital gains are
# ordinary income; US Treasury interest (directly or through a qualifying fund) is exempt. +1% Mental Health
# Services Tax above $1M taxable income. Exemption credits are ignored: they cancel in the incremental tax.
CA_2025 = {
    "single": {"brackets": Brackets((0, 11_079, 26_264, 41_452, 57_542, 72_724, 371_479, 445_771, 742_953),
                                    (0.01, 0.02, 0.04, 0.06, 0.08, 0.093, 0.103, 0.113, 0.123)),
               "std": 5_706.0},
    "mfj": {"brackets": Brackets((0, 22_158, 52_528, 82_904, 115_084, 145_448, 742_958, 891_542, 1_485_906),
                                 (0.01, 0.02, 0.04, 0.06, 0.08, 0.093, 0.103, 0.113, 0.123)),
            "std": 11_412.0},
}
CA_MHST = (1_000_000.0, 0.01)


@dataclass(frozen=True)
class TaxProfile:
    """Household other income and residence. `state`: "CA", "none", or a flat rate as float (all investment
    income taxed at that rate, Treasury interest exempt)."""
    filing: str = "mfj"
    wages: float = 150_000.0
    state: str | float = "CA"
    label: str = ""

    def __post_init__(self) -> None:
        if self.filing not in FED_2026:
            raise ValueError("filing must be 'single' or 'mfj'")


@dataclass
class Buckets:
    ordinary: float = 0.0      # interest + non-qualified dividends
    qualified: float = 0.0
    st: float = 0.0            # net short-term gain (incl. 40% of 1256)
    lt: float = 0.0            # net long-term gain incl. collectibles (incl. 60% of 1256)
    coll: float = 0.0          # net long-term collectibles gain (subset of lt)
    state_exempt: float = 0.0  # part of `ordinary` exempt from state tax

    def scaled(self, k: float) -> Buckets:
        return Buckets(*(k * v for v in self.as_tuple()))

    def as_tuple(self) -> tuple[float, ...]:
        return (self.ordinary, self.qualified, self.st, self.lt, self.coll, self.state_exempt)

    def __add__(self, o: Buckets) -> Buckets:
        return Buckets(*(a + b for a, b in zip(self.as_tuple(), o.as_tuple(), strict=True)))


@dataclass(frozen=True)
class Carry:
    st: float = 0.0   # short-term capital loss carryover (positive number)
    lt: float = 0.0


def net_capital(st: float, lt: float, coll: float, carry: Carry, limit: float) -> tuple[float, float, float, float,
                                                                                         Carry]:
    """Schedule D netting. Returns (st_gain ≥ 0, lt_gain ≥ 0, 28%-rate gain, ordinary deduction, new carry).
    Carryovers keep their character. The deduction is ≤ `limit` and uses short-term loss first."""
    s = st - carry.st
    lg = lt - carry.lt
    if s < 0 < lg or lg < 0 < s:
        x = s + lg
        if s < 0:
            s, lg = (0.0, x) if x >= 0 else (x, 0.0)
        else:
            s, lg = (x, 0.0) if x >= 0 else (0.0, x)
    if s + lg < 0:
        ded = min(limit, -(s + lg))
        use_st = min(ded, -min(s, 0.0))
        use_lt = ded - use_st
        return 0.0, 0.0, 0.0, ded, Carry(-min(s, 0.0) - use_st, -min(lg, 0.0) - use_lt)
    st_g, lt_g = max(s, 0.0), max(lg, 0.0)
    rate28 = max(coll, 0.0) - carry.lt - max(0.0, carry.st - st)     # 28% gain worksheet (simplified)
    return st_g, lt_g, min(max(rate28, 0.0), lt_g), 0.0, Carry()


def household_tax(profile: TaxProfile, b: Buckets, carry: Carry | None = None) -> tuple[dict, Carry]:
    """Total tax for one year: federal income tax + NIIT + state. Returns (parts, carry to next year)."""
    law = FED_2026[profile.filing]
    carry = carry or Carry()
    st_g, lt_g, c28, ded, carry2 = net_capital(b.st, b.lt, b.coll, carry, law["loss_limit"])
    agi = profile.wages + b.ordinary + b.qualified + st_g + lt_g - ded
    taxable = max(0.0, agi - law["std"])
    pref = min(b.qualified + lt_g - c28, taxable)
    c28t = min(c28, taxable - pref)
    ordinary_ti = taxable - pref - c28t
    br: Brackets = law["brackets"]
    t_ord = br.tax(ordinary_ti)
    t_28 = min(br.tax(ordinary_ti + c28t) - t_ord, COLLECTIBLES_RATE * c28t)
    base = ordinary_ti + c28t
    a0 = min(pref, max(0.0, law["zero_top"] - base))
    a15 = min(pref - a0, max(0.0, law["fifteen_top"] - max(base, law["zero_top"])))
    a20 = pref - a0 - a15
    fed = t_ord + t_28 + 0.15 * a15 + 0.20 * a20
    nii = b.ordinary + b.qualified + st_g + lt_g
    niit = NIIT_RATE * max(0.0, min(nii, agi - law["niit"]))
    state = _state_tax(profile, b, st_g, lt_g, ded)
    return {"federal": fed, "niit": niit, "state": state, "total": fed + niit + state}, carry2


def _state_tax(profile: TaxProfile, b: Buckets, st_g: float, lt_g: float, ded: float) -> float:
    if profile.state in ("none", None, 0, 0.0):
        return 0.0
    invest = b.ordinary - b.state_exempt + b.qualified + st_g + lt_g - ded
    if isinstance(profile.state, int | float):
        return float(profile.state) * invest     # flat rate on investment income (incremental use only)
    if profile.state != "CA":
        raise ValueError("state must be 'CA', 'none', or a flat rate")
    law = CA_2025[profile.filing]
    ti = max(0.0, profile.wages + invest - law["std"])
    return law["brackets"].tax(ti) + CA_MHST[1] * max(0.0, ti - CA_MHST[0])


# ===================================================================== aggregation + after-tax path
def yearly_buckets(led: Ledger, securities: Mapping[str, SecurityTax] = DEFAULT_SECURITIES,
                   ) -> tuple[dict[int, Buckets], dict[int, Buckets]]:
    """(regular buckets by year, liquidation buckets by year) in ledger units."""
    reg: dict[int, Buckets] = {}
    liq: dict[int, Buckets] = {}
    for r in led.realized:
        tgt = liq if r["liquidation"] else reg
        b = tgt.setdefault(r["date"].year, Buckets())
        if r["term"] == "ST":
            b.st += r["gain"]
        else:
            b.lt += r["gain"]
            if r["term"] == "COLL":
                b.coll += r["gain"]
    for r in led.income:
        b = reg.setdefault(r["date"].year, Buckets())
        b.ordinary += r["ordinary"]
        b.qualified += r["qualified"]
        b.state_exempt += r["state_exempt"]
    return reg, liq


@dataclass
class AfterTax:
    equity: pd.Series            # after-tax value (taxes paid each year-end), not liquidated
    pre_tax: pd.Series
    taxes: pd.DataFrame          # per year: federal, niit, state, total (incremental, $), scale
    final_liquidation_tax: float
    carry_end: Carry
    liquidated_value: float

    def cagr(self, liquidated: bool = True) -> float:
        e = self.equity
        end = self.liquidated_value if liquidated else float(e.iloc[-1])
        yrs = (e.index[-1] - e.index[0]).days / 365.25
        return (end / float(self.pre_tax.iloc[0])) ** (1 / yrs) - 1 if yrs > 0 else float("nan")


def after_tax(pre_tax: pd.Series, led: Ledger, profile: TaxProfile,
              securities: Mapping[str, SecurityTax] = DEFAULT_SECURITIES, liquidation_years: int = 1) -> AfterTax:
    """Scale the pre-tax equity path by taxes paid at each year's last session (see module docstring).
    `led` must include an end-of-window liquidation (`run_ledger(liquidate_at=...)`) for the liquidated value.
    `liquidation_years` = k > 1 taxes the liquidation as k equal slices, each added to the final year's income
    (a gradual exit at the same income; undiscounted), instead of one lump that jumps brackets."""
    reg, liq = yearly_buckets(led, securities)
    idx = pre_tax.index
    years = sorted(set(idx.year))
    scale = pd.Series(np.nan, index=idx)
    s = 1.0
    carry = Carry()
    rows = []
    liq_tax = 0.0
    base_tax, _ = household_tax(profile, Buckets())
    for y in years:
        last = idx[idx.year == y][-1]
        b = reg.get(y, Buckets()).scaled(s)
        with_p, carry_next = household_tax(profile, b, carry)
        inc = {k: with_p[k] - base_tax[k] for k in with_p}
        if y == years[-1]:
            k = max(int(liquidation_years), 1)
            lb = b + liq.get(y, Buckets()).scaled(s / k)
            with_l, _ = household_tax(profile, lb, carry)
            liq_tax = k * (with_l["total"] - with_p["total"])
        e = float(pre_tax.loc[last]) * s
        mask = (idx.year == y)
        scale[mask] = s
        s_new = s * (1 - inc["total"] / e) if e > 0 else s
        scale.loc[last] = s_new                     # tax paid at the year's last close
        rows.append({"year": y, **inc, "scale_before": s, "pre_tax_equity_scaled": e})
        s, carry = s_new, carry_next
    eq = pre_tax * scale
    liquidated = float(eq.iloc[-1]) - liq_tax
    return AfterTax(eq, pre_tax, pd.DataFrame(rows).set_index("year"), liq_tax, carry, liquidated)


def gain_stats(led: Ledger) -> dict:
    """Realized-gain composition (excluding the end liquidation): short-term share of gross gains, washes."""
    rr = [r for r in led.realized if not r["liquidation"]]
    pos_st = sum(r["gain"] for r in rr if r["term"] == "ST" and r["gain"] > 0)
    pos_lt = sum(r["gain"] for r in rr if r["term"] != "ST" and r["gain"] > 0)
    net_st = sum(r["gain"] for r in rr if r["term"] == "ST")
    net_lt = sum(r["gain"] for r in rr if r["term"] != "ST")
    return {"gross_gain_st_share": pos_st / (pos_st + pos_lt) if pos_st + pos_lt > 0 else float("nan"),
            "net_st": net_st, "net_lt": net_lt, "disallowed": sum(r["disallowed"] for r in rr),
            "lost": sum(r["lost"] for r in rr), "n_sales": sum(1 for r in rr if not r["mtm"]),
            "income": sum(r["amount"] for r in led.income)}
