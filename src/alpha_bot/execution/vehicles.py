"""Execution vehicles: a per-slot SIGNAL → TRADED symbol map (pure, no I/O).

Why (research/results/execution_vehicles_2026-11.md): strategies keep computing on their research symbols (SPY,
EFA, GLD, BIL, DBC …) while a live account orders cheaper funds that track the same thing (IVV, IEFA, GLDM, SGOV,
PDBC in a taxable account). Paper slots keep NO map (forward-record continuity); the map is set at go-live
(docs/GO_LIVE.md Part G → "Vehicle switch at go-live").

Config: an optional ``vehicles: {SPY: IVV, BIL: SGOV}`` mapping on a slot in config/paper_slots.yml.
`parse_vehicles` validates it statically: tickers only, no self-maps, one vehicle per signal and one signal per
vehicle (injective), no chains (a vehicle may not itself be a mapped signal), and with an explicit slot ``symbols``
list every key must be in it and no vehicle may be (the strategy would otherwise target both).

Run time (`resolve`, called by execution/live.py after reconciliation): a pair is ACTIVE only if both symbols are
known to the broker, ``tradable`` and ``fractionable``. Otherwise the run falls back to the signal symbol for that
leg with an engine alert (LOG tier). Exception: if the vehicle is already HELD the pair stays active (`kept`), so
an asset-flag glitch never forces a round-trip rotation; the held leg is then handled by the engine's normal
``asset_tradable`` freeze.

What uses which symbol (execution/live.py):
- signal symbol: bars the strategy sees, its target weights, the turnover history;
- traded symbol: targets after `map_weights`, orders, positions, reconciliation, data checks (price sanity),
  sizing price and collar (the vehicle's OWN prior close), the decision log and so the shadow simulator, reports.
  A frozen signal symbol freezes its vehicle too (a bad SPY bar must not drive an IVV trade).

Transitions (`resolve` → ``transitions``): a held symbol the current map no longer targets: the signal symbol
while a map to a vehicle is active (map added), or a previous run's vehicle the map dropped (map removed). The
engine trades them as ONE rotation (sell old, buy new: plan_rebalance lists sells first and budgets buys against
them; the engine's never-borrow budgeting reserves the buys at each fund's own limit within min(buying power, cash
before the auction) at any margin multiplier, and the repair path buys the rest after the sells fill). The
rotation's own turnover (2 × the held value) is added to the turnover limit, which is otherwise a bug guard sized
on the strategy's normal trading. Holding both symbols is the same case: the old one is sold in full, the vehicle
traded to target.

Without a configured map and with no map recorded in the state, every function here is the identity and the
engine's behaviour, reports and state are byte-identical to before (tests/test_vehicles.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

EPS = 1e-9
TICKER = re.compile(r"^[A-Z][A-Z0-9.]{0,9}$")


class VehicleConfigError(ValueError):
    """A malformed ``vehicles`` map."""


def parse_vehicles(x: Any, where: str = "vehicles", symbols: list[str] | None = None) -> dict[str, str]:
    """Validated ``{signal: traded}`` (upper-case). None/empty → {}. Raises VehicleConfigError."""
    if x in (None, {}, ""):
        return {}
    if not isinstance(x, dict):
        raise VehicleConfigError(f"{where}: vehicles must be a mapping {{SIGNAL: TRADED}}")
    out: dict[str, str] = {}
    for k, v in x.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise VehicleConfigError(f"{where}: vehicles entries must be ticker: ticker ({k!r}: {v!r})")
        s, t = k.strip().upper(), v.strip().upper()
        if not TICKER.match(s) or not TICKER.match(t):
            raise VehicleConfigError(f"{where}: bad ticker in vehicles ({k!r}: {v!r})")
        if s == t:
            raise VehicleConfigError(f"{where}: vehicles maps {s} to itself (omit it instead)")
        if s in out:
            raise VehicleConfigError(f"{where}: vehicles lists {s} twice")
        out[s] = t
    vals = list(out.values())
    dup = sorted({t for t in vals if vals.count(t) > 1})
    if dup:
        raise VehicleConfigError(f"{where}: vehicles maps two signals to {dup} (must be one-to-one)")
    chain = sorted(set(out) & set(vals))
    if chain:
        raise VehicleConfigError(f"{where}: vehicles chains through {chain} (a vehicle can't be a mapped signal)")
    if symbols:
        missing = sorted(set(out) - set(symbols))
        if missing:
            raise VehicleConfigError(f"{where}: vehicles keys {missing} are not in the slot's symbols")
        clash = sorted(set(vals) & set(symbols))
        if clash:
            raise VehicleConfigError(f"{where}: vehicles {clash} are also signal symbols of the slot")
    return out


def asset_problem(asset: Any) -> str | None:
    """Why `asset` (an `AssetInfo` or None) can't be one side of an active pair, else None."""
    if asset is None:
        return "unknown on the broker"
    if not getattr(asset, "tradable", False):
        return "not tradable"
    if getattr(asset, "status", "active") not in ("active", None, ""):
        return f"status {asset.status}"
    if not getattr(asset, "fractionable", False):
        return "not fractionable"
    return None


def map_weights(weights: dict[str, float], active: dict[str, str]) -> dict[str, float]:
    """Signal-symbol weights → traded-symbol weights (identity without a map). Same order of keys."""
    if not active:
        return weights
    out: dict[str, float] = {}
    for s, w in weights.items():
        t = active.get(s, s)
        out[t] = out.get(t, 0.0) + w
    return out


@dataclass
class Resolution:
    configured: dict[str, str] = field(default_factory=dict)
    previous: dict[str, str] = field(default_factory=dict)
    active: dict[str, str] = field(default_factory=dict)
    fallbacks: list[dict] = field(default_factory=list)      # {"signal", "vehicle", "reason"}
    kept: list[dict] = field(default_factory=list)           # invalid but held: kept active
    transitions: list[dict] = field(default_factory=list)    # {"held", "replacement", "qty", "why"}

    @property
    def enabled(self) -> bool:
        """Anything to do or report at all (False = the engine runs exactly as without the feature)."""
        return bool(self.configured or self.previous or self.transitions)

    def traded(self, signal: str) -> str:
        return self.active.get(signal, signal)

    def signal_of(self, traded: str) -> str:
        return {t: s for s, t in self.active.items()}.get(traded, traded)

    def retired(self) -> set[str]:
        return {t["held"] for t in self.transitions}

    def as_dict(self) -> dict:
        return {"configured": dict(self.configured), "active": dict(self.active),
                "previous": dict(self.previous), "fallbacks": list(self.fallbacks), "kept": list(self.kept),
                "transitions": list(self.transitions)}


def resolve(configured: dict[str, str], previous: dict[str, str] | None, positions: dict[str, float],
            assets: dict[str, Any]) -> Resolution:
    """Today's active map and the held symbols to rotate out. `previous` = the active map the last run recorded
    in the state (None/{} = none), `positions` = broker share counts, `assets` = symbol → AssetInfo."""
    previous = dict(previous or {})
    held = {s for s, q in positions.items() if q > EPS}
    r = Resolution(configured=dict(configured), previous=previous)
    for s, v in configured.items():
        why = [f"{x} {p}" for x in (s, v) if (p := asset_problem(assets.get(x)))]
        if not why:
            r.active[s] = v
        elif v in held:
            r.active[s] = v
            r.kept.append({"signal": s, "vehicle": v, "reason": "; ".join(why)})
        else:
            r.fallbacks.append({"signal": s, "vehicle": v, "reason": "; ".join(why)})
    vehicles_now = set(r.active.values())
    prev_rev = {v: s for s, v in previous.items()}
    for h in sorted(held):
        if h in r.active:
            r.transitions.append({"held": h, "replacement": r.active[h], "qty": positions[h],
                                  "why": f"signal symbol held while mapped to {r.active[h]}"})
        elif h in prev_rev and h not in vehicles_now:
            repl = r.active.get(prev_rev[h], prev_rev[h])
            if repl != h:
                r.transitions.append({"held": h, "replacement": repl, "qty": positions[h],
                                      "why": f"vehicle for {prev_rev[h]} no longer mapped"})
    return r


def format_preview(rep: dict) -> str:
    """Plain-text mapped plan of one engine report (CLI ``--vehicles-preview``)."""
    v = rep.get("vehicles") or {}
    L = [f"Vehicle preview: {rep.get('slot') or '-'} / {rep.get('strategy')} · fill {rep.get('fill_date')} · "
         f"status {rep.get('status')}"]
    act = v.get("active") or {}
    if not v.get("configured") and not v.get("transitions"):
        L.append("  no vehicle map configured: orders use the signal symbols (identity)")
    sw = v.get("signal_weights") or {}
    px = v.get("prices") or {}
    if v.get("configured"):
        L.append("  signal -> traded   signal w   signal close   traded close   state")
        for s in sorted(set(v.get("configured", {})) | set(sw)):
            t = act.get(s, s)
            state = "active" if s in act else ("fallback" if s in v.get("configured", {}) else "unmapped")
            L.append(f"  {s:>6} -> {t:<6}  {sw.get(s, 0.0):9.4f}   {_p(px.get(s)):>12}   {_p(px.get(t)):>12}   {state}")
    for f in v.get("fallbacks", []):
        L.append(f"  FALLBACK {f['signal']} (not {f['vehicle']}): {f['reason']}")
    for k in v.get("kept", []):
        L.append(f"  KEPT {k['signal']} -> {k['vehicle']} (held) despite: {k['reason']}")
    for t in v.get("transitions", []):
        L.append(f"  TRANSITION sell {t['held']} ({t['qty']:g} sh) -> buy {t['replacement']}: {t['why']}")
    orders = rep.get("orders") or []
    L.append(f"  orders ({len(orders)}):")
    for o in orders:
        lim = f" @ {o['limit_price']:.2f}" if o.get("limit_price") is not None else ""
        sig = f" [signal {o['signal_symbol']}]" if o.get("signal_symbol") and o["signal_symbol"] != o["symbol"] else ""
        L.append(f"    {o['side']:<4} {o['qty']:>14g} {o['symbol']:<6} {o['tif']:<3} {o.get('order_type', 'market')}"
                 f"{lim} est {o['est_price']:.2f}{sig}")
    for a in rep.get("alerts") or []:
        L.append(f"  alert: {a}")
    return "\n".join(L)


def _p(x: Any) -> str:
    return "n/a" if x is None else f"{x:,.2f}"
