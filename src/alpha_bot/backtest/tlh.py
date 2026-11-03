"""Tax-loss harvesting (TLH) simulator for a taxable account: daily, per lot, flat tax rates.

Research only. It never trades and never reads the holdout (callers pass data ≤ 2022-12-31). Evidence, rules and
assumptions: `research/topics/tax-aware.md`; results: `research/results/tlh_2026-11.md`.

How it differs from `backtest/tax.py` (C6): that module re-prices *fixed* engine fills under 2026 bracket law.
TLH changes the trades (which ticker holds a sleeve), so this module runs its own daily loop on raw
(split-adjusted, not dividend-adjusted) prices with cash dividends, and taxes with configurable flat rates.

Model, in order each session d (decisions at close d−1, fills at open d ± slippage, like the vector engine):
1. Contribution (first session of each month after the start), refunds and dividends land as cash.
2. Harvest swaps queued at the prior close: sell the loss lots of ticker X, put the proceeds into the sleeve's
   first rotation ticker that the bot's wash-sale belief (`TLHConfig.policy_groups`) doesn't block.
3. Tax for year Y is paid on the first session ≥ April 15 of Y+1 (the refund of a net loss is reinvested then).
4. Strategy rebalance (decided at the prior close on a rebalance date): sleeves with |target − weight| ≥ band
   (or a full exit) trade to target. Spare cash is invested by target weight; a cash shortfall sells pro rata.
5. Close: dividends (cash per share on the ex-date) and the `cash` kind's daily accrual are taxed as income;
   Section 1256 lots are marked to market at the year's last session; the harvest check queues swaps.

Tax rules (IRS Pub. 550 / §1091 / §1211–1212):
- Long-term only if sold *more than* one year after the holding-period start.
- Wash sale: a loss is disallowed to the extent substantially identical shares (`law_groups`) are bought from 30
  days before to 30 days after the sale. Matched earliest first; a replacement share absorbs only one loss; the
  disallowed loss is added to its basis and the sold lot's holding period is tacked on. The after-sale side is
  applied when the buy happens (the year's tax isn't settled until April, after the 30 days have passed).
- Netting: ST and LT net separately, then against each other; a net loss offsets up to `ordinary_offset`
  ($3,000) of ordinary income at the ordinary rate, short-term first, and the rest carries forward with its
  character. Collectibles (gold ETFs) pay min(28%, ordinary) on long-term gains; §1256 pools are 60/40, no
  wash rule. State tax: a flat rate on net taxable gains and income (less the ordinary offset).
- End of horizon: `wealth_liquidated` sells everything at the last close (less slippage) and pays all tax
  (an unused carryforward is reported, valued at 0); `wealth_held` pays only tax already due and keeps the
  embedded gain untaxed, i.e. a basis step-up at death or a gift to charity (the carryforward dies too).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

WASH_DAYS = 30
KINDS = ("equity", "bond", "cash", "collectible", "sec1256")
LOT_METHODS = ("HIFO", "FIFO")
HARVEST_MODES = ("lot", "position")
_EPS = 1e-9


# ===================================================================== configuration
@dataclass(frozen=True)
class TaxRates:
    """Flat marginal rates. Default: a plausible single filer, 24% bracket, 15% LT, no state tax."""
    ordinary: float = 0.24        # short-term gains, non-qualified dividends, interest, the $3k offset
    long_term: float = 0.15       # long-term gains and qualified dividends
    state: float = 0.0            # flat state rate on net gains and income
    collectible_cap: float = 0.28
    ordinary_offset: float = 3000.0

    @property
    def collectible(self) -> float:
        return min(self.collectible_cap, self.ordinary)


@dataclass(frozen=True)
class Sleeve:
    """One strategy asset. `tickers` is the rotation: tickers[0] is the primary, the rest its substitutes."""
    name: str
    tickers: tuple[str, ...]
    kind: str = "equity"
    qualified: float = 0.95       # share of distributions that are qualified dividends
    harvest: bool = True

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown kind {self.kind!r}")
        if not self.tickers:
            raise ValueError("a sleeve needs at least one ticker")


@dataclass(frozen=True)
class TLHConfig:
    enabled: bool = True
    threshold: float = 0.05             # harvest when price ≤ basis per share × (1 − threshold)
    lot_method: str = "HIFO"            # which lots a rebalance / tax sale sells first
    harvest_mode: str = "lot"           # "lot": the lots past the threshold; "position": all of X when the
    #                                     whole position is past it (works at a FIFO-only broker like Alpaca)
    policy_groups: Mapping[str, str] | None = None   # what the bot treats as substantially identical
    min_loss: float = 0.0               # skip harvests whose loss is below this many $

    def __post_init__(self) -> None:
        if self.lot_method not in LOT_METHODS:
            raise ValueError(f"lot_method must be one of {LOT_METHODS}")
        if self.harvest_mode not in HARVEST_MODES:
            raise ValueError(f"harvest_mode must be one of {HARVEST_MODES}")


NO_TLH = TLHConfig(enabled=False)


@dataclass(frozen=True)
class Market:
    """dates × tickers raw prices (split-adjusted only) and cash dividends per share on the ex-date."""
    open: pd.DataFrame
    close: pd.DataFrame
    div: pd.DataFrame


# ===================================================================== state
@dataclass
class Lot:
    symbol: str
    qty: float
    basis: float
    acquired: pd.Timestamp        # holding-period start (tacked for wash replacements)
    bought: pd.Timestamp          # actual purchase date (the 61-day window uses this)
    used: bool = False            # already absorbed a washed loss

    def take(self, q: float) -> Lot:
        frac = q / self.qty
        piece = replace(self, qty=q, basis=self.basis * frac)
        self.qty -= q
        self.basis -= piece.basis
        return piece


@dataclass
class Realized:
    date: pd.Timestamp
    symbol: str
    qty: float
    proceeds: float
    basis: float
    term: str                     # "ST" | "LT" | "COLL"
    disallowed: float = 0.0       # washed loss (deferred into a replacement's basis)
    harvest: bool = False
    liquidation: bool = False

    @property
    def gain(self) -> float:
        return self.proceeds - self.basis + self.disallowed


@dataclass
class _OpenLoss:                  # the after-sale side of the wash window
    date: pd.Timestamp
    group: str
    symbol: str
    units: float                  # sold units not yet matched
    loss_per_unit: float          # > 0
    held_for: pd.Timedelta
    record: Realized


@dataclass
class YearTax:
    year: int
    st: float
    lt: float
    coll: float
    income_ordinary: float
    income_qualified: float
    tax: float                    # total; negative = refund from the ordinary offset
    offset_used: float
    carry_st: float               # carryforward after this year (positive numbers)
    carry_lt: float


@dataclass
class SimResult:
    equity: pd.Series             # marked at each close, after taxes paid so far
    contributions: pd.Series      # external cash in, by date (the first is the deposit)
    wealth_liquidated: float
    wealth_held: float
    years: list[YearTax]
    realized: list[Realized]
    harvests: int
    harvested_loss: float         # gross loss on harvest sales
    disallowed: float             # total washed loss
    costs: float                  # slippage paid
    carry_end: float              # unused loss carryforward after liquidation
    unrealized_end: float         # embedded gain at the end (before liquidation)
    taxes_paid: float = 0.0
    turnover: float = 0.0         # traded $ / mean equity per year
    holdings_end: dict[str, float] = field(default_factory=dict)


# ===================================================================== tax arithmetic (pure)
def term_of(kind: str, acquired: pd.Timestamp, date: pd.Timestamp) -> str:
    lt = date > acquired + pd.DateOffset(years=1)
    if not lt:
        return "ST"
    return "COLL" if kind == "collectible" else "LT"


def year_tax(st: float, lt: float, coll: float, inc_ord: float, inc_q: float, carry_st: float, carry_lt: float,
             r: TaxRates, year: int = 0) -> YearTax:
    """One year's tax from net realized ST / LT / collectible gains, income and the carried losses."""
    st -= carry_st
    lt_all = lt + coll - carry_lt
    # 28%-rate gains absorb LT losses (and the LT carry) first (Schedule D 28% worksheet)
    lt_loss = min(lt - carry_lt, 0.0)
    coll_net = max(coll + lt_loss, 0.0) if coll > 0 else 0.0
    if st < 0 < lt_all:
        coll_net = max(coll_net + st, 0.0)       # a net ST loss also reduces 28%-rate gain first
        lt_all += st
        st = 0.0
        if lt_all < 0:
            st, lt_all = lt_all, 0.0
    elif lt_all < 0 < st:
        st += lt_all
        lt_all = 0.0
        if st < 0:
            st, lt_all = 0.0, st
    tax = 0.0
    new_cst = new_clt = 0.0
    offset = 0.0
    if st > 0:
        tax += st * r.ordinary
    if lt_all > 0:
        coll_taxed = min(coll_net, lt_all)
        tax += coll_taxed * r.collectible + (lt_all - coll_taxed) * r.long_term
    net_loss_st, net_loss_lt = max(-st, 0.0), max(-lt_all, 0.0)
    if net_loss_st + net_loss_lt > 0:
        offset = min(r.ordinary_offset, net_loss_st + net_loss_lt)
        use_st = min(offset, net_loss_st)
        new_cst = net_loss_st - use_st
        new_clt = net_loss_lt - (offset - use_st)
        tax -= offset * r.ordinary
    tax += inc_ord * r.ordinary + inc_q * r.long_term
    taxable_gain = max(st, 0.0) + max(lt_all, 0.0)
    tax += r.state * (taxable_gain + inc_ord + inc_q - offset)
    return YearTax(year, st, lt_all, coll_net, inc_ord, inc_q, tax, offset, new_cst, new_clt)


def _buckets(realized: Sequence[Realized]) -> tuple[float, float, float]:
    st = sum(x.gain for x in realized if x.term == "ST")
    lt = sum(x.gain for x in realized if x.term == "LT")
    coll = sum(x.gain for x in realized if x.term == "COLL")
    return st, lt, coll


# ===================================================================== simulator
class _Book:
    def __init__(self, sleeves: Sequence[Sleeve], cfg: TLHConfig, law_groups: Mapping[str, str] | None,
                 rates: TaxRates, slip: float, market: Market) -> None:
        self.sleeves = {s.name: s for s in sleeves}
        self.sleeve_of = {t: s.name for s in sleeves for t in s.tickers}
        if len(self.sleeve_of) != sum(len(s.tickers) for s in sleeves):
            raise ValueError("a ticker can belong to one sleeve only")
        self.cfg, self.rates, self.slip = cfg, rates, slip
        lg = dict(law_groups or {})
        pg = dict(cfg.policy_groups if cfg.policy_groups is not None else lg)
        self.law = lambda t: lg.get(t, t)     # noqa: E731
        self.policy = lambda t: pg.get(t, t)  # noqa: E731
        self.lots: dict[str, list[Lot]] = {t: [] for t in self.sleeve_of}
        self.cash = 0.0
        self.realized: list[Realized] = []
        self.open_losses: list[_OpenLoss] = []
        self.last_loss_sale: dict[str, pd.Timestamp] = {}     # policy group → date
        self.income: dict[int, list[float]] = {}               # year → [ordinary, qualified]
        self.costs = 0.0
        self.traded = 0.0
        self.harvests = 0
        self.harvested_loss = 0.0
        self.close = market.close

    # ---------------------------------------------------------------- helpers
    def kind(self, t: str) -> str:
        return self.sleeves[self.sleeve_of[t]].kind

    def qty(self, t: str) -> float:
        return sum(x.qty for x in self.lots[t])

    def value(self, sleeve: str, px: Mapping[str, float]) -> float:
        return sum(self.qty(t) * px[t] for t in self.sleeves[sleeve].tickers if self.lots[t])

    def equity(self, px: Mapping[str, float]) -> float:
        return self.cash + sum(self.value(s, px) for s in self.sleeves)

    def add_income(self, d: pd.Timestamp, ordinary: float, qualified: float) -> None:
        y = self.income.setdefault(d.year, [0.0, 0.0])
        y[0] += ordinary
        y[1] += qualified

    def blocked(self, t: str, d: pd.Timestamp) -> bool:
        last = self.last_loss_sale.get(self.policy(t))
        return last is not None and (d - last).days <= WASH_DAYS

    def buy_ticker(self, sleeve: str, d: pd.Timestamp) -> str:
        tk = self.sleeves[sleeve].tickers
        if not (self.cfg.enabled and self.sleeves[sleeve].harvest):
            return tk[0]
        for t in tk:
            if not self.blocked(t, d):
                return t
        return tk[0]

    def _ratio(self, sold: str, other: str, d: pd.Timestamp) -> float:
        """Units of `other` per unit of `sold`, by value at the last close ≤ d."""
        if sold == other:
            return 1.0
        c = self.close.loc[:d]
        return float(c[sold].dropna().iloc[-1] / c[other].dropna().iloc[-1])

    # ---------------------------------------------------------------- trades
    def buy(self, t: str, dollars: float, price: float, d: pd.Timestamp) -> None:
        if dollars <= _EPS:
            return
        p = price * (1 + self.slip)
        q = dollars / p
        self.cash -= dollars
        self.costs += q * price * self.slip
        self.traded += q * price
        left = q
        if self.kind(t) != "sec1256":
            g = self.law(t)
            for ol in self.open_losses:
                if left <= _EPS:
                    break
                if ol.units <= _EPS or ol.group != g or (d - ol.date).days > WASH_DAYS or d < ol.date:
                    continue
                k = self._ratio(ol.symbol, t, d)
                u = min(ol.units, left / k)
                part = ol.loss_per_unit * u
                ol.units -= u
                ol.record.disallowed += part
                self.lots[t].append(Lot(t, u * k, u * k * p + part, d - ol.held_for, d, used=True))
                left -= u * k
            self.open_losses = [x for x in self.open_losses if x.units > _EPS and (d - x.date).days <= WASH_DAYS]
        if left > _EPS:
            self.lots[t].append(Lot(t, left, left * p, d, d))

    def _sell_pieces(self, t: str, pieces: list[Lot], price: float, d: pd.Timestamp, *, harvest: bool = False,
                     liquidation: bool = False) -> float:
        """Realize `pieces` (already detached from the book) at price ± slippage; returns cash received."""
        p = price * (1 - self.slip)
        kind = self.kind(t)
        cash = 0.0
        for piece in pieces:
            proceeds = piece.qty * p
            cash += proceeds
            self.costs += piece.qty * price * self.slip
            self.traded += piece.qty * price
            if kind == "sec1256":
                self.realized += [Realized(d, t, piece.qty, proceeds * s, piece.basis * s, term, harvest=harvest,
                                           liquidation=liquidation) for term, s in (("LT", 0.6), ("ST", 0.4))]
                continue
            rec = Realized(d, t, piece.qty, proceeds, piece.basis, term_of(kind, piece.acquired, d),
                           harvest=harvest, liquidation=liquidation)
            self.realized.append(rec)
            loss = piece.basis - proceeds
            if loss > 0 and not liquidation:
                if harvest:
                    self.harvested_loss += loss
                self.last_loss_sale[self.policy(t)] = d
                self._wash(piece, loss, rec, d)
        self.cash += cash
        return cash

    def _wash(self, piece: Lot, loss: float, rec: Realized, d: pd.Timestamp) -> None:
        g = self.law(piece.symbol)
        held_for = d - piece.acquired
        left = piece.qty
        lpu = loss / piece.qty
        cands = [lot for t, lots in self.lots.items() if self.law(t) == g and self.kind(t) != "sec1256"
                 for lot in lots if not lot.used and lot.qty > _EPS and 0 <= (d - lot.bought).days <= WASH_DAYS]
        for lot in sorted(cands, key=lambda x: x.bought):
            if left <= _EPS:
                break
            k = self._ratio(piece.symbol, lot.symbol, d)
            u = min(left, lot.qty / k)
            rep = lot.take(u * k) if u * k < lot.qty * (1 - 1e-12) else lot
            if rep is not lot:
                self.lots[lot.symbol].append(rep)
            part = lpu * u
            rep.basis += part
            rep.acquired = rep.acquired - held_for
            rep.used = True
            rec.disallowed += part
            left -= u
        if left > _EPS:
            self.open_losses.append(_OpenLoss(d, g, piece.symbol, left, lpu, held_for, rec))

    def _order(self, lots: list[Lot], px: Mapping[str, float]) -> list[Lot]:
        if self.cfg.lot_method == "FIFO":
            return sorted(lots, key=lambda x: x.bought)
        return sorted(lots, key=lambda x: px[x.symbol] * x.qty / x.basis if x.basis > 0 else np.inf)

    def sell_sleeve(self, sleeve: str, dollars: float, px: Mapping[str, float], d: pd.Timestamp) -> None:
        """Sell about `dollars` of market value from a sleeve (its tickers' lots in lot-method order)."""
        lots = [x for t in self.sleeves[sleeve].tickers for x in self.lots[t]]
        need = dollars
        by_t: dict[str, list[Lot]] = {}
        for lot in self._order(lots, px):
            if need <= _EPS:
                break
            v = lot.qty * px[lot.symbol]
            if v <= need * (1 + 1e-9):
                self.lots[lot.symbol].remove(lot)
                by_t.setdefault(lot.symbol, []).append(lot)
                need -= v
            else:
                by_t.setdefault(lot.symbol, []).append(lot.take(need / px[lot.symbol]))
                need = 0.0
        for t, pieces in by_t.items():
            self._sell_pieces(t, pieces, px[t], d)

    # ---------------------------------------------------------------- harvest
    def harvest_candidates(self, d: pd.Timestamp, close: Mapping[str, float]) -> list[tuple[str, list[int]]]:
        """(ticker, lot ids) to harvest at the next open, decided on close d."""
        cfg = self.cfg
        out = []
        for s in self.sleeves.values():
            if not (cfg.enabled and s.harvest) or s.kind in ("cash", "sec1256") or len(s.tickers) < 2:
                continue
            for t in s.tickers:
                lots = self.lots[t]
                if not lots or not np.isfinite(close[t]):
                    continue
                p = close[t]
                if cfg.harvest_mode == "position":
                    q, b = self.qty(t), sum(x.basis for x in lots)
                    sel = [id(x) for x in lots] if q * p <= b * (1 - cfg.threshold) else []
                else:
                    sel = [id(x) for x in lots if x.qty * p <= x.basis * (1 - cfg.threshold)]
                if not sel:
                    continue
                # lots of X bought in the last 30 days go too (else they'd be the replacement shares)
                sel += [id(x) for x in lots if id(x) not in sel and (d - x.bought).days <= WASH_DAYS]
                loss = sum(x.basis - x.qty * p for x in lots if id(x) in sel)
                if loss <= max(cfg.min_loss, 0.0):
                    continue
                # a retained purchase of another ticker of the same (believed) group in the last 30 days
                g = self.policy(t)
                recent = any(self.policy(u) == g and id(x) not in sel and (d - x.bought).days <= WASH_DAYS
                             for u, ls in self.lots.items() for x in ls)
                # a substitute the bot believes is not identical, and not blocked
                subs = [u for u in s.tickers if self.policy(u) != g and not self.blocked(u, d)]
                if recent or not subs:
                    continue
                out.append((t, sel))
        return out

    def do_harvest(self, t: str, ids: list[int], px: Mapping[str, float], d: pd.Timestamp) -> float:
        pieces = [x for x in self.lots[t] if id(x) in ids]
        if not pieces:
            return 0.0
        self.lots[t] = [x for x in self.lots[t] if id(x) not in ids]
        self.harvests += 1
        return self._sell_pieces(t, pieces, px[t], d, harvest=True)


def _settle(book: _Book, year: int, carry: list[float], years: list[YearTax], extra: Sequence[Realized] = ()
            ) -> float:
    rs = [x for x in book.realized if x.date.year == year] + list(extra)
    st, lt, coll = _buckets(rs)
    inc = book.income.get(year, [0.0, 0.0])
    yt = year_tax(st, lt, coll, inc[0], inc[1], carry[0], carry[1], book.rates, year)
    carry[0], carry[1] = yt.carry_st, yt.carry_lt
    years.append(yt)
    return yt.tax


def simulate(market: Market, sleeves: Sequence[Sleeve], *, weights: pd.DataFrame | None = None,
             rebalance: Sequence[pd.Timestamp] | None = None, band: float = 0.0, cfg: TLHConfig = NO_TLH,
             law_groups: Mapping[str, str] | None = None, rates: TaxRates | None = None,
             initial: float = 100_000.0, monthly: float = 0.0, slippage_bps: float = 5.0,
             start: pd.Timestamp | None = None, end: pd.Timestamp | None = None) -> SimResult:
    """Run one account. `weights` (dates × sleeve names, decided at each close; NaN rows carry forward) and
    `rebalance` (decision dates) drive a strategy; without them each sleeve is bought and held at equal weight.
    `law_groups`: ticker → group the IRS treats as substantially identical (default: each ticker alone);
    `cfg.policy_groups`: the bot's own belief (default: the same as `law_groups`)."""
    rates = rates or TaxRates()
    idx = market.close.index
    if start is not None:
        idx = idx[idx >= pd.Timestamp(start)]
    if end is not None:
        idx = idx[idx <= pd.Timestamp(end)]
    if len(idx) < 2:
        raise ValueError("need at least two sessions")
    tick = [t for s in sleeves for t in s.tickers]
    OP = market.open.reindex(index=idx, columns=tick)
    C = market.close.reindex(index=idx, columns=tick)
    D = market.div.reindex(index=idx, columns=tick).fillna(0.0)
    OP = OP.where(OP > 0).fillna(C.shift(1)).fillna(C)
    names = [s.name for s in sleeves]
    if weights is None:
        W = pd.DataFrame(1.0 / len(names), index=idx, columns=names)
        reb = {idx[0]}
    else:
        W = weights.reindex(columns=names).astype(float)
        W = W.reindex(W.index.union(idx)).ffill().reindex(idx).fillna(0.0).clip(lower=0.0)
        reb = set(pd.DatetimeIndex(rebalance)) if rebalance is not None else set(idx)
        reb.add(idx[0])
    book = _Book(sleeves, cfg, law_groups, rates, slippage_bps / 10_000, market)
    book.cash = float(initial)
    flows = {idx[0]: float(initial)}
    carry = [0.0, 0.0]
    years: list[YearTax] = []
    unsettled = sorted({d.year for d in idx})
    taxes_paid = 0.0
    eq = np.empty(len(idx))
    pending_w: np.ndarray | None = None
    target = np.zeros(len(names))
    harvest_q: list[tuple[str, list[int]]] = []
    years_last = set(idx[pd.Series(idx.year, index=idx).ne(pd.Series(idx.year, index=idx).shift(-1)).to_numpy()])
    prev_close: dict[str, float] = {}
    cash_tickers = [t for s in sleeves if s.kind == "cash" for t in s.tickers]

    for i, d in enumerate(idx):
        po = {t: float(v) for t, v in OP.loc[d].items()}
        pc = {t: float(v) for t, v in C.loc[d].items()}
        if i > 0 and monthly > 0 and d.month != idx[i - 1].month:
            book.cash += monthly
            flows[d] = flows.get(d, 0.0) + monthly
        # (2) harvest swaps queued at the prior close
        swap_cash: dict[str, float] = {}
        for t, ids in harvest_q:
            got = book.do_harvest(t, ids, po, d)
            swap_cash[book.sleeve_of[t]] = swap_cash.get(book.sleeve_of[t], 0.0) + got
        harvest_q = []
        for s, v in swap_cash.items():
            book.buy(book.buy_ticker(s, d), v, po[book.buy_ticker(s, d)], d)
        # (3) tax for last year, paid in April
        while len(unsettled) > 1 and unsettled[0] < d.year and (d.month, d.day) >= (4, 15):
            tax = _settle(book, unsettled.pop(0), carry, years)
            book.cash -= tax
            taxes_paid += tax
        # (4) rebalance / invest / raise cash
        eq_open = book.equity(po)
        vals = np.array([book.value(s, po) for s in names])
        if pending_w is not None and eq_open > 0:
            target = pending_w
            cur = vals / eq_open
            trade = [j for j in range(len(names))
                     if abs(target[j] - cur[j]) >= band or (target[j] == 0 and vals[j] > 0)]
            for j in trade:
                dv = target[j] * eq_open - vals[j]
                if dv < -_EPS * eq_open:
                    book.sell_sleeve(names[j], -dv, po, d)
            pending_w = None
            for j in trade:
                dv = target[j] * eq_open - vals[j]
                if dv > _EPS * eq_open and book.cash > 0:
                    t = book.buy_ticker(names[j], d)
                    book.buy(t, min(dv, book.cash), po[t], d)
        if book.cash < -_EPS:
            vals = np.array([book.value(s, po) for s in names])
            tot = vals.sum()
            need = -book.cash
            for j, s in enumerate(names):
                if vals[j] > 0:
                    book.sell_sleeve(s, need * vals[j] / tot, po, d)
        elif book.cash > 1e-6 * max(eq_open, 1.0) and target.sum() > 0:
            spare = book.cash * min(1.0, target.sum())
            for j, s in enumerate(names):
                if target[j] > 0:
                    t = book.buy_ticker(s, d)
                    book.buy(t, spare * target[j] / target.sum(), po[t], d)
        # (5) close: income, 1256 marks, harvest check, decision
        for t in tick:
            lots = book.lots[t]
            if not lots:
                continue
            s = book.sleeves[book.sleeve_of[t]]
            if s.kind == "cash":
                if t in prev_close and np.isfinite(pc[t]):
                    q = book.qty(t)
                    inc = q * (pc[t] - prev_close[t])
                    for lot in lots:
                        lot.basis += inc * lot.qty / q
                    book.add_income(d, inc, 0.0)
                continue
            dv = D.at[d, t]
            if dv > 0:
                amt = book.qty(t) * dv
                book.cash += amt
                q_share = s.qualified if s.kind == "equity" else 0.0
                book.add_income(d, amt * (1 - q_share), amt * q_share)
        for t in cash_tickers:
            prev_close[t] = pc[t]
        if d in years_last:
            for t in tick:
                if book.lots[t] and book.kind(t) == "sec1256":
                    for lot in book.lots[t]:
                        g = lot.qty * pc[t] - lot.basis
                        book.realized += [Realized(d, t, lot.qty, (lot.basis + g) * s_, lot.basis * s_, term)
                                          for term, s_ in (("LT", 0.6), ("ST", 0.4))]
                        lot.basis = lot.qty * pc[t]
        if i < len(idx) - 1:
            harvest_q = book.harvest_candidates(d, pc)
            if d in reb:
                pending_w = W.loc[d].to_numpy(dtype=float)
                gross = pending_w.sum()
                if gross > 1:
                    pending_w = pending_w / gross
        eq[i] = book.equity(pc)

    # ---------------------------------------------------------------- end of horizon
    d = idx[-1]
    pc = {t: float(v) for t, v in C.loc[d].items()}
    unreal = sum(lot.qty * pc[t] - lot.basis for t in tick for lot in book.lots[t])
    mv = sum(book.qty(t) * pc[t] for t in tick if book.lots[t])
    holdings = {t: book.qty(t) * pc[t] for t in tick if book.lots[t]}
    # held to step-up / donated: pay the tax already due, keep the rest
    carry_h = list(carry)
    years_h: list[YearTax] = []
    due = sum(_settle(book, y, carry_h, years_h) for y in unsettled)
    wealth_held = book.cash + mv - due
    # liquidated: sell every lot at the last close less slippage
    liq: list[Realized] = []
    cash_liq = 0.0
    for t in tick:
        kind = book.kind(t)
        p = pc[t] * (1 - book.slip)
        for lot in book.lots[t]:
            proceeds = lot.qty * p
            cash_liq += proceeds
            if kind == "sec1256":
                liq += [Realized(d, t, lot.qty, proceeds * s_, lot.basis * s_, term, liquidation=True)
                        for term, s_ in (("LT", 0.6), ("ST", 0.4))]
            else:
                liq.append(Realized(d, t, lot.qty, proceeds, lot.basis, term_of(kind, lot.acquired, d),
                                    liquidation=True))
    carry_l = list(carry)
    years_l: list[YearTax] = []
    due_l = 0.0
    for y in unsettled:
        due_l += _settle(book, y, carry_l, years_l, liq if y == unsettled[-1] else ())
    wealth_liq = book.cash + cash_liq - due_l
    yrs = (idx[-1] - idx[0]).days / 365.25
    equity = pd.Series(eq, index=idx)
    return SimResult(
        equity=equity, contributions=pd.Series(flows).sort_index(), wealth_liquidated=float(wealth_liq),
        wealth_held=float(wealth_held), years=years + years_l, realized=book.realized + liq,
        harvests=book.harvests, harvested_loss=book.harvested_loss,
        disallowed=float(sum(x.disallowed for x in book.realized)), costs=book.costs + mv * book.slip,
        carry_end=float(carry_l[0] + carry_l[1]), unrealized_end=float(unreal), taxes_paid=taxes_paid + due_l,
        turnover=float(book.traded / max(equity.mean(), 1e-9) / max(yrs, 1e-9)), holdings_end=holdings)


# ===================================================================== reporting helpers
def money_weighted_return(flows: pd.Series, terminal: float, end: pd.Timestamp) -> float:
    """Annual IRR of deposits `flows` (date → $ in) against `terminal` $ out at `end` (bisection)."""
    yrs = np.array([(end - x).days / 365.25 for x in flows.index])
    amt = flows.to_numpy(dtype=float)
    if terminal <= 0:
        return -1.0

    def fv(r: float) -> float:
        return float(np.sum(amt * (1 + r) ** yrs)) - terminal

    lo, hi = -0.99, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if fv(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2
