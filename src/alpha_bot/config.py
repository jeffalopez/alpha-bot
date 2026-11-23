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


# ---------------------------------------------------------------------- live (GO_LIVE Part C, Part F hook 8)
LIVE_KEY_ENV = "ALPACA_LIVE_API_KEY"
LIVE_SECRET_ENV = "ALPACA_LIVE_SECRET_KEY"


class LiveSettingsError(RuntimeError):
    """The live environment is incomplete (mode, approval flag, cap or keys missing)."""


@dataclass(frozen=True)
class LiveSettings:
    """What the live workflow provides. Read ONLY from the process environment: never from `.env` (live keys are
    never on the Mac, GO_LIVE Part C), and only the `ALPACA_LIVE_*` names (the paper loader never reads them)."""
    api_key: str = field(repr=False)
    secret_key: str = field(repr=False)
    capital_cap: float

    def settings(self) -> Settings:
        return Settings(api_key=self.api_key, secret_key=self.secret_key, mode=TradingMode.LIVE)


def load_live_settings(env: dict[str, str]) -> LiveSettings:
    """Strict: `TRADING_MODE=live`, `LIVE_TRADING_APPROVED=yes`, a positive finite `LIVE_CAPITAL_CAP` and both
    live keys, else `LiveSettingsError`. `env` is required (no `.env` loading, no os.environ default)."""
    if env.get("TRADING_MODE", "").strip().lower() != TradingMode.LIVE.value:
        raise LiveSettingsError("TRADING_MODE must be 'live'")
    if env.get("LIVE_TRADING_APPROVED", "").strip().lower() != "yes":
        raise LiveTradingNotApproved("LIVE_TRADING_APPROVED must be 'yes'")
    raw = env.get("LIVE_CAPITAL_CAP", "").strip()
    try:
        cap = float(raw)
    except ValueError:
        raise LiveSettingsError(f"LIVE_CAPITAL_CAP must be a number, got {raw!r}") from None
    if not (cap > 0 and cap < float("inf")):
        raise LiveSettingsError(f"LIVE_CAPITAL_CAP must be positive and finite, got {raw!r}")
    key, secret = env.get(LIVE_KEY_ENV, "").strip(), env.get(LIVE_SECRET_ENV, "").strip()
    if not key or not secret:
        raise LiveSettingsError(f"{LIVE_KEY_ENV} / {LIVE_SECRET_ENV} are not both set")
    return LiveSettings(api_key=key, secret_key=secret, capital_cap=cap)
