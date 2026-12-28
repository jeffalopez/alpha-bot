"""Live REHEARSAL: the whole live pipeline end to end, read-only, on a PAPER key. No real money, no live key.

    PYTHONPATH=src .venv/bin/python -m alpha_bot.execution.live_rehearsal --paper-slot slot8 --cap 1000 \
        [--out DIR] [--cache-dir data/cache/live]

What runs, in order, exactly as on go-live day (docs/GO_LIVE.md "Switch-on checklist", the gate before step 5):

1. **Locks** (`live_locks.check_locks`, every lock incl. L5 the go-live table) against a SCRATCH repository built in
   ``--out`` (never inside this repository): a ``config/live.json`` with the live-style settings (``--cap`` as
   ``capital_cap`` = ``active_cap``, the paper slot's strategy, a ``play_money`` block for a table book) and an
   ISSUES.md with the two approval lines dated today. Those exist only in the scratch dir; the real repository is
   never armed. The lock environment (TRADING_MODE=live, the live-trade workflow on main, placeholder live keys) is a
   synthetic dict passed to the check, never the process environment; no real ``ALPACA_LIVE_*`` is ever read.
2. **The live engine** (`live_mode.run_live` → `LiveModeEngine`: ``L-`` client ids, the cap, the circuit breaker,
   the hard caps and per-order gate) in DRY-RUN only (``execute=False`` is hard-wired; there is no flag), writing
   ``state/live`` and ``reports/live`` into a scratch ``live-reports`` folder, as the workflow does on the branch.
3. **The live monitor** (`monitor/live.run_live_monitor`) on that folder, which includes the Part G shadow comparison
   (`monitor/live_shadow.py`).

The broker is `RehearsalBroker`: a read-only wrapper around the paper slot's own `AlpacaBroker` (its two paper keys
only, loaded like scripts/local_dryrun.py: from the environment / ``~/alpha-bot/.env`` by name, TRADING_MODE forced
to paper, so it can only reach Alpaca's PAPER endpoint). The real clock, calendar, assets (``fractionable``) and the
market data come from Alpaca; the ACCOUNT is a fresh one: ``--cap`` in cash, no positions, no orders, a cash-only
configuration (margin multiplier 1), because the paper slot's own account (~$1M, 4x paper margin) is not what the
live account will look like. ``submit_order`` / ``cancel_order`` raise: nothing can be sent even by a bug.

Exit code 0 when the locks passed, the engine ran (ok / noop) and the monitor ran; 1 otherwise. A JSON summary is
written to ``<out>/rehearsal.json``.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from alpha_bot.core.types import Account, OrderRequest, Position
from alpha_bot.execution.base import BrokerError, CashFlow
from alpha_bot.execution.live import NY

REPO = Path(__file__).resolve().parents[3]
PLACEHOLDER = "rehearsal-placeholder-not-a-key"


class RehearsalRefused(RuntimeError):
    pass


class RehearsalBroker:
    """Read-only live-shaped broker over a paper broker: a fresh cash-only account of `cash` dollars."""
    paper = False                       # LiveModeEngine runs only a non-paper broker (with a LiveAuthorization)

    def __init__(self, inner: Any, cash: float, account_number: str) -> None:
        if not getattr(inner, "paper", False):
            raise RehearsalRefused("the rehearsal wraps a PAPER broker only")
        self.inner, self.cash, self.account_number = inner, float(cash), account_number

    # the fresh account
    def get_account(self) -> Account:
        c = self.cash
        return Account(equity=c, cash=c, buying_power=c, last_equity=c, account_number=self.account_number,
                       order_buying_power=c)

    def get_positions(self) -> dict[str, Position]:
        return {}

    def get_orders(self, after: datetime | None = None, status: str = "all") -> list:
        return []

    def get_order_by_client_id(self, client_order_id: str):
        return None

    def get_cash_flows(self, after: date) -> list[CashFlow]:
        return []

    def account_configuration(self) -> tuple[dict, dict]:
        """Emulated cash-only configuration (a paper account's margin can't be set to 1)."""
        return ({"max_margin_multiplier": "1", "no_shorting": True, "fractional_trading": True,
                 "suspend_trade": False},
                {"multiplier": "1", "status": "ACTIVE", "shorting_enabled": False})

    # read-only market facts from Alpaca (paper endpoint)
    def get_clock(self):
        return self.inner.get_clock()

    def get_calendar(self, start: date, end: date):
        return self.inner.get_calendar(start, end)

    def get_assets(self, symbols: list[str]):
        return self.inner.get_assets(symbols)

    # never
    def submit_order(self, order: OrderRequest) -> str:
        raise BrokerError("live rehearsal is read-only: no order is ever sent", 403)

    def cancel_order(self, order_id: str) -> None:
        raise BrokerError("live rehearsal is read-only: no order is ever cancelled", 403)


def _inside(p: Path, root: Path) -> bool:
    try:
        p.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def scratch_repo(out: Path, slot_name: str, cap: float, today: date, slots_file: Path,
                 account_number: str | None = None) -> tuple[Path, dict]:
    """The scratch repository the locks read (module doc, step 1). Returns (repo dir, live.json doc)."""
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.ops.golive_plan import book_of

    if _inside(out, REPO):
        raise RehearsalRefused(f"--out {out} is inside the repository: the approval lines must never land there")
    slot = load_slots(slots_file).slot(slot_name)
    repo = out / "repo"
    (repo / "config").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(slots_file, repo / "config" / "paper_slots.yml")
    book = book_of(slot.strategy)
    doc: dict[str, Any] = {"live_enabled": True, "approved_by": "Jeff", "approval_date": str(today),
                           "capital_cap": cap, "active_cap": cap, "account_type": "taxable",
                           "account_number": account_number or slot.account or "REHEARSAL",
                           "strategy": slot.strategy, "paper_slot": slot_name, "book": "unlevered",
                           "_rehearsal": "scratch copy for scripts' rehearsal only; never committed"}
    amount = f"{cap:,.2f}".rstrip("0").rstrip(".")
    lines = [f"- {today}: **LIVE TRADING APPROVED (Jeff)**: amount ${amount}; account taxable; strategy "
             f"{slot.strategy}; cash-only: yes; co-owner consent: not applicable; go."]
    if book in ("b1", "core", "spy"):
        doc["play_money"] = {"book": book, "max_amount": cap, "approval_date": str(today)}
        lines.append(f"- {today}: **PLAY MONEY ACCOUNT APPROVED (Jeff)**: book {book}; max amount ${amount}; "
                     "account holder consent: yes; go.")
    (repo / "config" / "live.json").write_text(json.dumps(doc, indent=1))
    (repo / "ISSUES.md").write_text("# Rehearsal scratch copy\n\n## 📌 Decisions made\n\n" + "\n".join(lines)
                                    + "\n\n## 📋 Backlog\n")
    return repo, doc


def lock_env(cap: float) -> dict[str, str]:
    """The synthetic lock environment (never os.environ; placeholder keys that no broker ever uses)."""
    return {"LIVE_ENABLED": "yes", "TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "yes",
            "LIVE_CAPITAL_CAP": f"{cap}", "ALPACA_LIVE_API_KEY": PLACEHOLDER, "ALPACA_LIVE_SECRET_KEY": PLACEHOLDER,
            "GITHUB_ACTIONS": "true", "GITHUB_WORKFLOW": "live-trade", "GITHUB_REF": "refs/heads/main"}


def paper_settings(slot_name: str, slots_file: Path):
    """The paper slot's own two keys only (environment, then ~/alpha-bot/.env by name), TRADING_MODE=paper."""
    from dotenv import dotenv_values

    from alpha_bot.config import load_settings
    from alpha_bot.execution.slots import load_slots

    slot = load_slots(slots_file).slot(slot_name)
    names = (slot.key_env, slot.secret_env)
    found = {**{k: v for k, v in dotenv_values(Path.home() / "alpha-bot" / ".env").items() if k in names and v},
             **{k: v for k, v in os.environ.items() if k in names}}
    env = {**found, "TRADING_MODE": "paper"}
    return load_settings(env, key_env=slot.key_env, secret_env=slot.secret_env)


def rehearse(*, paper_slot: str, cap: float, out: Path | str, today: date | None = None,
             slots_file: Path | str | None = None, cache_dir: str = "data/cache/live",
             inner_broker_factory: Callable[[], Any] | None = None,
             data_factory: Callable[[Any], Any] | None = None, second_source=None,
             account_number: str | None = None, log=print) -> dict[str, Any]:
    from alpha_bot.execution.live_mode import run_live
    from alpha_bot.monitor.live import run_live_monitor

    out = Path(out)
    slots_file = Path(slots_file) if slots_file else REPO / "config" / "paper_slots.yml"
    today = today or datetime.now(NY).date()
    repo, doc = scratch_repo(out, paper_slot, cap, today, slots_file, account_number)
    live_root = out / "live-reports"
    if inner_broker_factory is None:
        from alpha_bot.execution.alpaca_broker import AlpacaBroker
        settings = paper_settings(paper_slot, slots_file)

        def inner_broker_factory():
            return AlpacaBroker(settings)
    else:
        settings = None
    rb = RehearsalBroker(inner_broker_factory(), cap, doc["account_number"])
    if data_factory is None:
        from alpha_bot.data.live import AlpacaLiveData

        def data_factory(b):
            return AlpacaLiveData(settings, cache_dir=cache_dir, broker=b)
    rep = run_live(env=lock_env(cap), repo=repo, today=today, cli_cap=cap, execute=False,
                   state_dir=live_root / "state" / "live", report_dir=live_root / "reports" / "live",
                   cache_dir=cache_dir, broker_factory=lambda _auth: rb, data_factory=lambda _a, b: data_factory(b),
                   second_source=second_source, log=log)
    mon: dict[str, Any] = {"status": "skipped (engine did not run)"}
    if rep.get("status") not in ("refused", "halted"):
        mon = run_live_monitor(repo, live_root, today=today, weekly="off")
    shadow = live_root / "reports" / "monitor" / "live" / "shadow" / "summary.json"
    summary = {
        "paper_slot": paper_slot, "strategy": doc["strategy"], "cap": cap, "today": str(today),
        "locks_ok": bool((rep.get("locks") or {}).get("ok")),
        "failed_locks": [c for c in (rep.get("locks") or {}).get("checks", []) if not c.get("ok")],
        "engine_status": rep.get("status"), "reason": rep.get("reason"), "mode": rep.get("mode"),
        "orders": [{k: o.get(k) for k in ("symbol", "side", "qty", "limit_price", "client_order_id", "tif")}
                   for o in rep.get("orders") or []],
        "live_caps": rep.get("live_caps"), "circuit_breaker": (rep.get("circuit_breaker") or {}).get("status"),
        "monitor_status": mon.get("status"), "monitor_tier": mon.get("tier"),
        "shadow_summary": str(shadow) if shadow.exists() else None,
        "scratch": str(out), "submitted": 0,
    }
    summary["ok"] = (summary["locks_ok"] and summary["engine_status"] in ("ok", "noop")
                     and summary["monitor_status"] == "ran")
    (out / "rehearsal.json").write_text(json.dumps(summary, indent=1, default=str))
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--paper-slot", default="slot8")
    p.add_argument("--cap", type=float, default=1000.0)
    p.add_argument("--out", default=None, help="scratch dir (default: a new temp dir; never inside the repository)")
    p.add_argument("--cache-dir", default=str(REPO / "data" / "cache" / "live"))
    a = p.parse_args(argv)
    out = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="alpha_live_rehearsal_"))
    try:
        s = rehearse(paper_slot=a.paper_slot, cap=a.cap, out=out, cache_dir=a.cache_dir)
    except RehearsalRefused as e:
        print(f"[rehearsal] REFUSED: {e}")
        return 1
    print(f"[rehearsal] {s['strategy']} ({s['paper_slot']}) at ${s['cap']:,.0f}: locks "
          f"{'ok' if s['locks_ok'] else 'FAILED ' + str(s['failed_locks'])}; engine {s['engine_status']} "
          f"({len(s['orders'])} planned orders, none sent); monitor {s['monitor_status']} ({s['monitor_tier']}); "
          f"summary {out / 'rehearsal.json'}")
    for o in s["orders"]:
        print(f"[rehearsal]   {o}")
    return 0 if s["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
