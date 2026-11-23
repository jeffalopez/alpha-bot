"""Paper slots and virtual forward tests, read from ``config/paper_slots.yml``.

A *slot* is one Alpaca paper account (Alpaca allows three per login) with one strategy. The file
says which strategy runs in which slot, which env vars hold that slot's keys, and where its state
and reports live on the ``paper-reports`` branch:

    state/<slot>/<strategy>.json     engine state, monitor state, flags (HALT_SAFE, DEGRADE, RESYNC)
    reports/<slot>/YYYY-MM-DD.*      daily engine reports, runs.log, alerts.log
    alerts/<slot>/{open,resolved}/   monitor alert files
    health/<slot>.json               per-slot health (health.json at the root combines all slots)

Key isolation: `slot_settings` reads exactly the two variables the slot names (``key_env``,
``secret_env``). It never falls back to another slot's keys, and `load_slots` rejects a file where
two slots share a key variable. The engine also checks the broker's account number against
``account`` when the broker reports it.

Roles: every slot whose role isn't ``daylab`` (``champion``, ``challenger_*``, ``growth``, ``learning_*``,
``control``) runs the daily engine (execution/live.py) and is listed in the paper-trade.yml and monitor.yml
matrices (`SlotsConfig.trading_slots`: slots 1, 2, 3, 5, 6, 8, 9). ``daylab`` slots (slot4 and slot7, the
day-trade labs) are workflow-only: they run execution/daylab.py from .github/workflows/daylab.yml and their
own monitor job, never the daily engine (`SlotsConfig.lab_slots`). The ``control`` slot (slot9,
buy-and-hold SPY) is the baseline monitor/combined.py subtracts for the "vs control" column.

Execution vehicles: an optional ``vehicles: {SPY: IVV, ...}`` map (execution/vehicles.py) makes the slot ORDER
the traded symbol while its strategy keeps computing on the signal symbol. No paper slot has one (go-live only).

Back-compat: ``PAPER_STRATEGY`` / ``PAPER_PARAMS`` / ``PAPER_SYMBOLS`` override slot1 only.
"""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG = REPO_ROOT / "config" / "paper_slots.yml"
OVERRIDE_SLOT = "slot1"
DAYLAB_ROLE = "daylab"


class SlotConfigError(ValueError):
    """The slot file is malformed or unsafe (e.g. two slots share keys)."""


class SlotKeyMissing(RuntimeError):
    """The env vars a slot names are empty: refuse to run rather than use other keys."""


@dataclass(frozen=True)
class Slot:
    name: str
    role: str
    strategy: str
    key_env: str
    secret_env: str
    params: dict = field(default_factory=dict)
    symbols: list[str] | None = None
    account: str | None = None
    lookback: int = 320
    since: date | None = None
    legacy_state_dir: str | None = None
    legacy_report_dir: str | None = None
    fundamentals: str | None = None      # "module:function" inputs provider, e.g. data/live_inputs.py
    order_policy: str = "market"         # "market" | "collar" (execution/orders_policy.py)
    collar_pct: float = 0.02
    max_retries: int = 3                 # collar: repair runs after unfilled legs
    universe_band: tuple[int, int] | None = None   # `universe: {rank_lo, rank_hi}` dollar-volume rank band
    off_rebalance: str = "full"          # "full" | "reconcile_only" (execution/live.py light run)
    order_style: str | None = None       # rebalance order style override: "opg" | "opg_whole"
    cost_log: bool = False               # per-order cost capture (execution/costlog.py)
    vehicles: dict = field(default_factory=dict)   # signal -> traded symbol (execution/vehicles.py); {} = none

    def policy(self):
        """The slot's `OrderPolicy`."""
        from alpha_bot.execution.orders_policy import OrderPolicy

        return OrderPolicy(self.order_policy, self.collar_pct, self.max_retries)

    def state_dir(self, root: Path | str = ".") -> Path:
        return Path(root) / "state" / self.name

    def report_dir(self, root: Path | str = ".") -> Path:
        return Path(root) / "reports" / self.name


@dataclass(frozen=True)
class VirtualSpec:
    name: str
    strategy: str
    params: dict = field(default_factory=dict)
    symbols: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=list)      # non-tradable signal series (e.g. VIX)
    lookback: int = 320
    # Per-entry first decision close (overrides the section's `start`): a date, or NEXT_SESSION = the first
    # session after the run that creates the ledger (fixed in the ledger then; forward-only from the merge).
    start: date | str | None = None
    # How many of `symbols` may lack a bar on a session before the runner waits (default 0 = all must have one).
    # Wide stock universes (FWD-AI-2 next-400) set a small number so one delisting can't stall the record.
    max_missing: int = 0


NEXT_SESSION = "next_session"


@dataclass(frozen=True)
class FinancingGapConfig:
    """Daily leveraged-ETF financing-gap tracker (FWD-0): each fund vs m·underlying − (m−1)·T-bill − fee."""
    funds: list[str]
    cash_symbol: str = "BIL"
    start: date | str = NEXT_SESSION


@dataclass(frozen=True)
class VirtualConfig:
    start: date
    strategies: dict[str, VirtualSpec]
    skipped: dict[str, str] = field(default_factory=dict)
    initial_equity: float = 100_000.0
    slippage_bps: float = 5.0
    data_key_env: str = "ALPACA_API_KEY"
    data_secret_env: str = "ALPACA_SECRET_KEY"
    financing_gap: FinancingGapConfig | None = None


@dataclass(frozen=True)
class SlotsConfig:
    slots: dict[str, Slot]
    virtual: VirtualConfig | None = None

    def trading_slots(self) -> dict[str, Slot]:
        """Slots the daily engine runs (the paper-trade / monitor matrices)."""
        return {n: s for n, s in self.slots.items() if s.role != DAYLAB_ROLE}

    def lab_slots(self) -> dict[str, Slot]:
        """Day-trade lab slots (workflow-only: execution/daylab.py)."""
        return {n: s for n, s in self.slots.items() if s.role == DAYLAB_ROLE}

    def slot(self, name: str) -> Slot:
        try:
            return self.slots[name]
        except KeyError:
            raise SlotConfigError(f"unknown slot {name!r}; configured: {sorted(self.slots)}") from None



def _int_field(v, name: str, where: str) -> int:
    """int(v), but a non-finite / non-numeric value is a SlotConfigError (fail closed with a clear reason)."""
    try:
        return int(v)
    except (TypeError, ValueError, OverflowError) as e:
        raise SlotConfigError(f"{where}: {name} must be a whole number ({e})") from None

def _symbols(x: Any, where: str) -> list[str] | None:
    if x is None:
        return None
    if isinstance(x, str):
        x = [s for s in x.split(",") if s.strip()]
    if not isinstance(x, list) or not all(isinstance(s, str) and s.strip() for s in x):
        raise SlotConfigError(f"{where}: symbols must be a list of tickers")
    return [s.strip().upper() for s in x]


def _date(x: Any, where: str) -> date | None:
    if x is None or x == "":
        return None
    if isinstance(x, date):
        return x
    try:
        return date.fromisoformat(str(x))
    except ValueError as e:
        raise SlotConfigError(f"{where}: bad date {x!r}") from e


def _vstart(x: Any, where: str) -> date | str | None:
    return NEXT_SESSION if x == NEXT_SESSION else _date(x, where)


def _params(x: Any, where: str) -> dict:
    if x is None:
        return {}
    if not isinstance(x, dict):
        raise SlotConfigError(f"{where}: params must be a mapping")
    return dict(x)


def _provider(x: Any, where: str) -> str | None:
    if x in (None, ""):
        return None
    if not isinstance(x, str) or x.count(":") != 1:
        raise SlotConfigError(f"{where}: fundamentals must be 'module:function'")
    return x


def _policy(s: dict, where: str) -> dict:
    from alpha_bot.execution.orders_policy import OrderPolicy

    out = {"order_policy": s.get("order_policy", "market") or "market",
           "collar_pct": float(s.get("collar_pct", 0.02)),
           "max_retries": _int_field(s.get("max_retries", 3), "max_retries", where)}
    try:
        OrderPolicy(out["order_policy"], out["collar_pct"], out["max_retries"])
    except ValueError as e:
        raise SlotConfigError(f"{where}: {e}") from e
    return out


def _stock_opts(s: dict, where: str) -> dict:
    out: dict[str, Any] = {}
    u = s.get("universe")
    if u is not None:
        if not isinstance(u, dict) or not {"rank_lo", "rank_hi"} <= set(u):
            raise SlotConfigError(f"{where}: universe must be {{rank_lo, rank_hi}}")
        lo, hi = int(u["rank_lo"]), int(u["rank_hi"])
        if not 1 <= lo <= hi <= 5000:
            raise SlotConfigError(f"{where}: universe ranks must satisfy 1 <= rank_lo <= rank_hi <= 5000")
        out["universe_band"] = (lo, hi)
    off = s.get("off_rebalance", "full") or "full"
    if off not in ("full", "reconcile_only"):
        raise SlotConfigError(f"{where}: off_rebalance must be full or reconcile_only")
    out["off_rebalance"] = off
    style = s.get("order_style")
    if style is not None and style not in ("opg", "opg_whole"):
        raise SlotConfigError(f"{where}: order_style must be opg or opg_whole")
    out["order_style"] = style
    out["cost_log"] = bool(s.get("cost_log", False))
    from alpha_bot.execution.vehicles import VehicleConfigError, parse_vehicles
    try:
        out["vehicles"] = parse_vehicles(s.get("vehicles"), where, _symbols(s.get("symbols"), where))
    except VehicleConfigError as e:
        raise SlotConfigError(str(e)) from e
    return out


def parse_slots(doc: dict) -> SlotsConfig:
    """Validate a parsed YAML document (see config/paper_slots.yml). Any malformed value raises
    `SlotConfigError` (a wrong type such as ``collar_pct:`` left empty used to escape as a TypeError)."""
    try:
        return _parse_slots(doc)
    except SlotConfigError:
        raise
    except (TypeError, ValueError, AttributeError, KeyError) as e:
        raise SlotConfigError(f"paper_slots: malformed value ({type(e).__name__}: {e})") from e


def _parse_slots(doc: dict) -> SlotsConfig:
    if not isinstance(doc, dict) or doc.get("version") != 1:
        raise SlotConfigError("paper_slots: expected a mapping with version: 1")
    raw = doc.get("slots")
    if not isinstance(raw, dict) or not raw:
        raise SlotConfigError("paper_slots: no slots")
    slots: dict[str, Slot] = {}
    seen_env: dict[str, str] = {}
    seen_acct: dict[str, str] = {}
    for name, s in raw.items():
        where = f"slot {name}"
        if not isinstance(name, str) or not name.isidentifier() or len(name) > 12:
            raise SlotConfigError(f"{where}: name must be a short identifier (≤ 12 chars)")
        if not isinstance(s, dict):
            raise SlotConfigError(f"{where}: must be a mapping")
        for req in ("role", "strategy", "key_env", "secret_env"):
            if not s.get(req) or not isinstance(s[req], str):
                raise SlotConfigError(f"{where}: missing {req}")
        if name == "live":
            raise SlotConfigError(f"{where}: the name 'live' is reserved for the live account (GO_LIVE Part C)")
        if s["key_env"] == s["secret_env"]:
            raise SlotConfigError(f"{where}: key_env and secret_env must differ")
        if any(s[k].startswith("ALPACA_LIVE_") for k in ("key_env", "secret_env")):
            raise SlotConfigError(f"{where}: paper slots never read the live key names (ALPACA_LIVE_*)")
        for env_name in (s["key_env"], s["secret_env"]):
            if env_name in seen_env:
                raise SlotConfigError(f"{where}: {env_name} is already used by {seen_env[env_name]} "
                                      f"(slots must never share keys)")
            seen_env[env_name] = name
        acct = s.get("account")
        if acct:
            if acct in seen_acct:
                raise SlotConfigError(f"{where}: account {acct} is already used by {seen_acct[acct]}")
            seen_acct[acct] = name
        try:
            lookback = int(s.get("lookback", 320))
        except (TypeError, ValueError, OverflowError) as e:
            raise SlotConfigError(f"{where}: lookback must be a whole number of sessions ({e})") from None
        if lookback < 30:
            raise SlotConfigError(f"{where}: lookback must be ≥ 30 sessions")
        slots[name] = Slot(name=name, role=s["role"], strategy=s["strategy"], key_env=s["key_env"],
                           secret_env=s["secret_env"], params=_params(s.get("params"), where),
                           symbols=_symbols(s.get("symbols"), where), account=acct, lookback=lookback,
                           since=_date(s.get("since"), where), legacy_state_dir=s.get("legacy_state_dir"),
                           legacy_report_dir=s.get("legacy_report_dir"),
                           fundamentals=_provider(s.get("fundamentals"), where), **_policy(s, where),
                           **_stock_opts(s, where))
    virtual = None
    v = doc.get("virtual")
    if v:
        if not isinstance(v, dict):
            raise SlotConfigError("virtual: must be a mapping")
        start = _date(v.get("start"), "virtual")
        if start is None:
            raise SlotConfigError("virtual: missing start date")
        specs = {}
        for name, x in (v.get("strategies") or {}).items():
            where = f"virtual {name}"
            if not isinstance(x, dict) or not x.get("strategy"):
                raise SlotConfigError(f"{where}: missing strategy")
            syms = _symbols(x.get("symbols"), where)
            if not syms:
                raise SlotConfigError(f"{where}: needs an explicit symbol list")
            specs[name] = VirtualSpec(name=name, strategy=x["strategy"], params=_params(x.get("params"), where),
                                      symbols=syms, inputs=_symbols(x.get("inputs"), where) or [],
                                      lookback=int(x.get("lookback", 320)), start=_vstart(x.get("start"), where),
                                      max_missing=_max_missing(x.get("max_missing", 0), len(syms), where))
        fg = v.get("financing_gap")
        gap = None
        if fg:
            if not isinstance(fg, dict) or not _symbols(fg.get("funds"), "virtual financing_gap"):
                raise SlotConfigError("virtual financing_gap: needs a funds list")
            gap = FinancingGapConfig(funds=_symbols(fg.get("funds"), "virtual financing_gap"),
                                     cash_symbol=str(fg.get("cash_symbol", "BIL")),
                                     start=_vstart(fg.get("start"), "virtual financing_gap") or NEXT_SESSION)
        virtual = VirtualConfig(start=start, strategies=specs, skipped=dict(v.get("skipped") or {}),
                                initial_equity=float(v.get("initial_equity", 100_000)),
                                slippage_bps=float(v.get("slippage_bps", 5.0)),
                                data_key_env=v.get("data_key_env", "ALPACA_API_KEY"),
                                data_secret_env=v.get("data_secret_env", "ALPACA_SECRET_KEY"),
                                financing_gap=gap)
        if not 0 < virtual.initial_equity < float("inf"):
            raise SlotConfigError("virtual: initial_equity must be a positive, finite amount")
        if not virtual.slippage_bps >= 5:          # `not >=`: a NaN must fail too
            raise SlotConfigError("virtual: slippage_bps must be ≥ 5 (CLAUDE.md §6)")
    return SlotsConfig(slots=slots, virtual=virtual)


def _max_missing(v: Any, n_symbols: int, where: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= max(n_symbols // 20, 0):
        raise SlotConfigError(f"{where}: max_missing must be an integer in 0..{n_symbols // 20} (≤ 5% of symbols)")
    return v


def load_slots(path: Path | str | None = None) -> SlotsConfig:
    import yaml

    p = Path(path) if path else Path(os.environ.get("ALPHA_BOT_SLOTS_FILE") or DEFAULT_CONFIG)
    return parse_slots(yaml.safe_load(p.read_text()))


def apply_overrides(slot: Slot, env: dict[str, str] | None = None) -> Slot:
    """Repo variables PAPER_STRATEGY / PAPER_PARAMS / PAPER_SYMBOLS override slot1 only (back-compat)."""
    env = dict(os.environ) if env is None else env
    if slot.name != OVERRIDE_SLOT:
        return slot
    out = slot
    strat = (env.get("PAPER_STRATEGY") or "").strip()
    if strat and strat != slot.strategy:
        # a different strategy: the slot's params/symbols belong to the old one
        out = replace(out, strategy=strat, params={}, symbols=None)
    raw_params = (env.get("PAPER_PARAMS") or "").strip()
    if raw_params and raw_params != "{}":
        out = replace(out, params=json.loads(raw_params))
    syms = (env.get("PAPER_SYMBOLS") or "").strip()
    if syms:
        out = replace(out, symbols=_symbols(syms, "PAPER_SYMBOLS"))
    return out


def slot_keys(slot: Slot, env: dict[str, str] | None = None) -> tuple[str, str]:
    """(api key, secret) from exactly the slot's two env vars. Raises SlotKeyMissing if either is empty."""
    env = dict(os.environ) if env is None else env
    key, secret = (env.get(slot.key_env) or "").strip(), (env.get(slot.secret_env) or "").strip()
    missing = [n for n, v in ((slot.key_env, key), (slot.secret_env, secret)) if not v]
    if missing:
        raise SlotKeyMissing(f"{slot.name}: {', '.join(missing)} not set; refusing to fall back to other keys")
    return key, secret


def slot_settings(slot: Slot, env: dict[str, str] | None = None):
    """Paper `Settings` for this slot (TRADING_MODE still gates live; AlpacaBroker is paper-only)."""
    from alpha_bot.config import load_settings

    env = dict(os.environ) if env is None else env
    slot_keys(slot, env)
    return load_settings(env, key_env=slot.key_env, secret_env=slot.secret_env)


def migrate_legacy(slot: Slot, root: Path | str) -> list[str]:
    """Copy the pre-slot single-account layout into the slot's dirs, once: each legacy dir is copied
    only if its slot counterpart doesn't exist yet. Nothing is deleted. Returns what was copied.
    Both the engine (--execute) and the monitor call it before writing anything for the slot."""
    root = Path(root)
    done: list[str] = []
    if not slot.legacy_state_dir:
        return done
    pairs = [(root / slot.legacy_state_dir, slot.state_dir(root))]
    if slot.legacy_report_dir:
        pairs.append((root / slot.legacy_report_dir, slot.report_dir(root)))
    pairs.append((root / "alerts" / "open", root / "alerts" / slot.name / "open"))
    pairs.append((root / "alerts" / "resolved", root / "alerts" / slot.name / "resolved"))
    for src, dst in pairs:
        if src.is_dir() and not dst.exists():
            shutil.copytree(src, dst)
            done.append(f"{src.relative_to(root)} -> {dst.relative_to(root)}")
    return done
