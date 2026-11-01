"""Settings loaded from environment / .env. Paper trading is the default; live is double-gated."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import StrEnum

from dotenv import load_dotenv


class TradingMode(StrEnum):
    PAPER = "paper"
    LIVE = "live"


class LiveTradingNotApproved(RuntimeError):
    """Raised when live mode is requested without explicit approval."""


@dataclass(frozen=True)
class Settings:
    # repr=False: a logged or printed Settings (or an object holding one) never shows the keys
    api_key: str = field(repr=False)
    secret_key: str = field(repr=False)
    mode: TradingMode

    @property
    def paper(self) -> bool:
        return self.mode is TradingMode.PAPER


def load_settings(env: dict[str, str] | None = None, *, key_env: str = "ALPACA_API_KEY",
                  secret_env: str = "ALPACA_SECRET_KEY") -> Settings:
    """Build Settings. Pass `env` in tests; otherwise reads os.environ (after loading .env).
    `key_env` / `secret_env` name the variables holding the keys (one pair per paper slot)."""
    if env is None:
        load_dotenv()
        env = dict(os.environ)

    raw_mode = env.get("TRADING_MODE", "paper").strip().lower()
    try:
        mode = TradingMode(raw_mode)
    except ValueError as e:
        raise ValueError(f"TRADING_MODE must be 'paper' or 'live', got {raw_mode!r}") from e

    if mode is TradingMode.LIVE and env.get("LIVE_TRADING_APPROVED", "").strip().lower() != "yes":
        raise LiveTradingNotApproved(
            "TRADING_MODE=live requires LIVE_TRADING_APPROVED=yes (Jeff's sign-off, logged in ISSUES.md)."
        )

    return Settings(
        api_key=env.get(key_env, ""),
        secret_key=env.get(secret_env, ""),
        mode=mode,
    )
