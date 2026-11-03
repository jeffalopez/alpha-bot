"""Corporate actions on HELD symbols, as the trading engine sees them (pure; the engine does the I/O).

Alpaca PAPER applies no corporate action (staff, forum; research/topics/broker-alpaca-live.md, grade C): after a
split the paper position keeps its pre-split share count, marked at the post-split price; after a cash/stock
merger, a symbol change or a delisting it keeps a dead position that can't trade. A LIVE account applies them.
What the engine does about it (ISSUES.md "Paper vs live follow-ups" (2), decided 2026-11-03):

- **Dead position** (held, asset not tradable / not active / unknown to the broker): frozen (never ordered, never
  bought; the asset check already froze it), one LOG-level alert per symbol, never a halt or an abort of the
  other names. It keeps the broker's mark in equity: that is about the cash a live account gets from a cash
  merger, so every other name stays sized as on live (valuing it at 0 would shrink every healthy position to
  fund nothing); buys are cash-limited, so the stuck value can never be spent or borrowed against.
- **Split ex-date = today's fill day**: that symbol is frozen for the day (the bars through the decision date may
  or may not be on the post-split basis yet; live and paper alike). Other names trade.
- **Paper split ledger** (paper only): for a split of a held symbol with ex-date in (last check, fill day] the
  engine books the shares a live account would hold that paper doesn't: ``owed = (held + owed) x ratio - held``
  (positive for a forward split, negative for a reverse split, the same convention as monitor/paper_adjust.py).
  The planners then reason on ``held + owed`` shares and an equity of ``broker equity + owed x price``, so a
  forward split doesn't trigger a spurious buy and a reverse split's phantom value is neither sold for fake cash
  nor allowed to blow the turnover limit. Sells are capped at the shares the broker really holds (never a short);
  `check_orders` still checks every sell against the broker's positions. If the broker DID apply the split (the
  reconciliation accepted a clean split ratio for it), no shares are owed. When the held position is gone, the
  owed shares are written off (paper lost that value; live would have sold them).
- **Fail safe**: if the corporate-action lookup fails, nothing new is booked and the run behaves as before.
- **Live**: no split ledger (the broker applies splits; reconciliation accepts the ratio); the dead-position and
  ex-date rules are no-ops unless such an event exists.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

EPS = 1e-9


@dataclass
class View:
    """What the planners see: positions in live-equivalent shares, an equity adjustment, sell caps."""
    positions: dict[str, float]
    equity_adj: float = 0.0
    sell_caps: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def identity(self) -> bool:
        return not self.sell_caps and abs(self.equity_adj) < EPS and not self.notes


def dead_held(positions: dict[str, float], assets: dict) -> dict[str, str]:
    """Held symbols the broker can't trade: symbol -> reason."""
    out = {}
    for s, q in positions.items():
        if q <= EPS:
            continue
        a = assets.get(s)
        if a is None:
            out[s] = "unknown to the broker's active asset list (delisted / merged / renamed?)"
        elif not a.tradable:
            out[s] = "asset not tradable"
        elif (getattr(a, "status", "active") or "active").lower() != "active":
            out[s] = f"asset status {a.status}"
    return out


def book_splits(ledger: dict, positions: dict[str, float], splits: list[dict], after: date | None, through: date,
                broker_applied: set[str]) -> list[str]:
    """Update the paper split ledger (``{"owed": {sym: shares}, "events": [...]}``) in place with `splits`
    (``{"symbol", "ex_date": date, "ratio": new shares per old share}``) of held symbols with ex-date in
    (`after`, `through`] (`after` None: only ex-date == `through`). Returns notes."""
    owed = ledger.setdefault("owed", {})
    events = ledger.setdefault("events", [])
    seen = {(e["symbol"], e["ex_date"]) for e in events}
    notes = []
    for x in sorted(splits, key=lambda x: (x["ex_date"], x["symbol"])):
        s, d, r = x["symbol"], x["ex_date"], float(x.get("ratio") or 0)
        if (s, str(d)) in seen or not (r > 0 and math.isfinite(r)) or abs(r - 1) < 1e-9:
            continue
        if d > through or (d <= after if after is not None else d != through):
            continue
        held = float(positions.get(s, 0.0))
        if held <= EPS:
            continue
        ev = {"symbol": s, "ex_date": str(d), "ratio": r, "held": held}
        if s in broker_applied:
            ev["owed_added"] = 0.0
            ev["note"] = "broker applied it (reconciliation accepted the split ratio)"
        else:
            before = float(owed.get(s, 0.0))
            after_owed = (held + before) * r - held
            owed[s] = after_owed
            ev["owed_added"] = after_owed - before
        events.append(ev)
        seen.add((s, str(d)))
        notes.append(f"split {s} ratio {r:g} ex {d}: held {held:g}, shares owed by paper now "
                     f"{owed.get(s, 0.0):+g}" + (f" ({ev['note']})" if "note" in ev else ""))
    return notes


def settle(ledger: dict, positions: dict[str, float], broker_applied: set[str]) -> list[str]:
    """Drop owed shares the broker caught up on (a split ratio it applied later) or of a position that is gone."""
    owed = ledger.get("owed") or {}
    notes = []
    for s in sorted(owed):
        if s in broker_applied:
            notes.append(f"{s}: the broker applied the split; {owed[s]:+g} owed shares cleared")
            del owed[s]
        elif float(positions.get(s, 0.0)) <= EPS:
            notes.append(f"{s}: position gone; {owed[s]:+g} owed split shares written off (paper never had them)")
            del owed[s]
    return notes


def planning_view(positions: dict[str, float], prices: dict[str, float], owed: dict[str, float] | None,
                  dead: set[str] | dict | None, marks: dict[str, float] | None = None) -> View:
    """Positions in live-equivalent shares (held + owed, ≥ 0), the sell caps (the shares the broker really holds)
    where they bind, and the equity adjustment that replaces the broker's mark of those symbols (`marks`: market
    value per symbol; default held x price) with ``(held + owed) x price``. Dead symbols get no split view (they
    are frozen) and keep the broker's mark (see the module docstring).

    Using the broker's own mark matters on an ex-date morning: paper still marks the unsplit shares at the
    pre-split close until the open, so its equity already holds the full value (adjustment 0, not double)."""
    owed = owed or {}
    dead = set(dead or ())
    marks = marks or {}
    pos = dict(positions)
    adj, caps, notes = 0.0, {}, []

    def ok(px: float | None) -> bool:
        return px is not None and math.isfinite(px) and px > 0

    for s, o in owed.items():
        held = float(positions.get(s, 0.0))
        px = prices.get(s)
        if held <= EPS or s in dead or not ok(px) or abs(o) < EPS:
            continue
        eff = max(held + o, 0.0)
        mark = marks.get(s)
        mark = float(mark) if mark is not None and math.isfinite(float(mark)) else held * px
        adj += eff * px - mark
        pos[s] = eff
        if eff > held + EPS:
            caps[s] = held
        notes.append(f"{s}: planned as {eff:g} shares (broker {held:g}, paper split owed {o:+g})")
    return View(pos, adj, caps, notes)


def _near(x: float, target: float) -> bool:
    """Share counts equal up to fractional rounding (cash in lieu): one share or 0.1%, whichever is larger."""
    return abs(x - target) <= max(1.0, 1e-3 * abs(target))


def explain_mismatches(bad: dict[str, tuple[float, float]], expected: dict[str, float], actions: list[dict],
                       paper: bool) -> dict[str, str]:
    """Reconciliation mismatches (`bad`: symbol -> (expected, broker) shares) that `actions`
    (`data.corporate_actions.parse_position_actions` rows) account for: symbol -> why. Anything else halts.

    - split: never on paper (paper doesn't apply it); on live only if broker ≈ expected x ratio (or the product
      of the window's ratios).
    - exchange: the old symbol vanished (broker 0) and, unless it was a cash merger / removal, the new symbol
      grew by ≈ the old expected shares x ratio (both are explained then; an unknown ratio explains nothing).
    - spin-off: the new symbol grew by ≈ the source's expected shares x ratio (the source itself is unchanged)."""
    out: dict[str, str] = {}
    splits: dict[str, list[float]] = {}
    for a in actions:
        if a["kind"] == "split" and a.get("ratio"):
            splits.setdefault(a["old"], []).append(float(a["ratio"]))
    if not paper:
        for s, rs in splits.items():
            if s not in bad:
                continue
            e, b = bad[s]
            if e > EPS and any(_near(b, e * r) for r in [*rs, math.prod(rs)]):
                out[s] = f"split x{b / e:g} (feed: {', '.join(f'{r:g}' for r in rs)})"

    def grew(sym: str, by: float) -> bool:
        return sym in bad and by > EPS and _near(bad[sym][1] - bad[sym][0], by)

    for a in actions:
        old, new, r = a["old"], a.get("new"), a.get("ratio")
        if a["kind"] == "exchange" and old in bad:
            e, b = bad[old]
            if e <= EPS or abs(b) > EPS:
                continue                                  # the old position must be gone entirely
            if new is None:
                out[old] = "removed by a cash merger / worthless removal in the feed"
            elif r and grew(new, e * r):
                out[old] = out[new] = f"{old} -> {new} x{float(r):g} in the feed"
        elif a["kind"] == "spin_off" and new and r:
            e_src = float(expected.get(old, 0.0))
            if grew(new, e_src * r):
                out[new] = f"spin-off of {old} x{float(r):g} in the feed"
    return out
