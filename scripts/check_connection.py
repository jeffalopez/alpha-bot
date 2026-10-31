#!/usr/bin/env python3
"""Verify Alpaca *paper* API keys from .env work. Prints account status; never places orders.

Usage: .venv/bin/python scripts/check_connection.py
"""
import sys

from alpaca.trading.client import TradingClient

from alpha_bot.config import load_settings


def main() -> int:
    s = load_settings()
    if not s.paper:
        print("Refusing: this check only runs against the paper account (TRADING_MODE=paper).")
        return 1
    if not s.api_key or not s.secret_key:
        print("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY in .env (copy .env.example to .env).")
        return 1
    try:
        acct = TradingClient(s.api_key, s.secret_key, paper=True).get_account()
    except Exception as e:  # noqa: BLE001 - surface any auth/network error plainly
        print(f"❌ Could not connect to Alpaca paper: {e}")
        return 1
    print(f"✅ Connected to Alpaca PAPER account {acct.account_number}")
    print(f"   status={acct.status}  equity=${float(acct.equity):,.2f}  buying_power=${float(acct.buying_power):,.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
