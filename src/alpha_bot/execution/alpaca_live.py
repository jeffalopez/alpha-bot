"""Alpaca **live** broker adapter (GO_LIVE Part F hook 8). Built, tested, and INACTIVE until go-live.

Same request plumbing as the paper `AlpacaBroker` (pacing, jittered retries, idempotent submission by
``client_order_id``, research lock), with three differences:

- it can only be built from a `LiveAuthorization` (every lock in execution/live_locks.py passed) whose settings
  are the ``ALPACA_LIVE_*`` keys, and it talks to Alpaca's live endpoint (``paper=False``);
- `account_configuration()` reads ``/v2/account/configurations`` and ``/v2/account`` for the no-margin check
  (`config_problems`, run before every live run);
- every order must carry the live ``L-`` client id (a paper id can never reach the live account).
"""
from __future__ import annotations

from typing import Any

from alpha_bot.config import Settings, TradingMode
from alpha_bot.core.types import OrderRequest
from alpha_bot.execution.alpaca_broker import AlpacaBroker, LiveBrokerRefused
from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.live_locks import LiveAuthorization


def config_problems(cfg: dict[str, Any], account: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(halts, notes) from the account configuration + account records (GO_LIVE Part D.4, IRA facts:
    research/topics/alpaca-accounts-liquidity.md). Halts: margin multiplier other than 1 (config or account), an
    account that isn't ACTIVE, trading blocked. Notes only: shorting allowed (pre-trade validation already refuses
    every short; Jeff closed the `no_shorting` setting 2026-11-19), fractional trading off (whole shares still work)."""
    halts, notes = [], []
    mult = str(cfg.get("max_margin_multiplier", "")).strip()
    if mult not in ("1", "1.0"):
        halts.append(f"max_margin_multiplier is {mult or 'missing'!r}, must be '1' (never borrow)")
    # fail CLOSED (review 2026-11-30): a record without its multiplier or status can't show a cash-only, active account
    amult = str(account.get("multiplier", "")).strip()
    if amult not in ("1", "1.0"):
        halts.append(f"account multiplier is {amult or 'missing'!r}, must be '1'")
    if str(account.get("status", "")).upper() != "ACTIVE":
        halts.append(f"account status {account.get('status')!r}")
    if account.get("trading_blocked") or account.get("account_blocked") or cfg.get("suspend_trade"):
        halts.append("trading is blocked or suspended on the account")
    if not cfg.get("no_shorting") and account.get("shorting_enabled"):
        notes.append("shorting is enabled on the account (the bot never shorts: pre-trade validation)")
    if cfg.get("fractional_trading") is False:
        notes.append("fractional trading is off (fractional legs will be rejected; whole shares continue)")
    return halts, notes


class AlpacaLiveBroker(AlpacaBroker):
    paper = False

    def __init__(self, auth: LiveAuthorization, client: Any | None = None, **kw: Any) -> None:
        if not isinstance(auth, LiveAuthorization):
            raise LiveBrokerRefused("AlpacaLiveBroker needs a LiveAuthorization (execution/live_locks.check_locks)")
        super().__init__(auth.settings.settings(), client=client, **kw)

    def _check_mode(self, s: Settings) -> None:
        if s.mode is not TradingMode.LIVE:
            raise LiveBrokerRefused("AlpacaLiveBroker needs live settings")

    @staticmethod
    def _make_client(s: Settings) -> Any:
        from alpaca.trading.client import TradingClient
        if not s.api_key or not s.secret_key:
            raise BrokerError("Missing ALPACA_LIVE_API_KEY / ALPACA_LIVE_SECRET_KEY")
        client = TradingClient(s.api_key, s.secret_key, paper=False, raw_data=True)
        if hasattr(client, "_retry"):
            client._retry = 0
        return client

    def account_configuration(self) -> tuple[dict[str, Any], dict[str, Any]]:
        """(``/v2/account/configurations``, ``/v2/account``) as raw dicts. Read-only."""
        cfg = self._call("get_account_configurations", self.client.get_account_configurations)
        acct = self._call("get_account", self.client.get_account)
        return dict(cfg or {}), dict(acct or {})

    def submit_order(self, order: OrderRequest) -> str:
        if not str(order.client_order_id or "").startswith("L-"):
            raise BrokerError(f"live orders need an 'L-' client id, got {order.client_order_id!r}", 422)
        return super().submit_order(order)
