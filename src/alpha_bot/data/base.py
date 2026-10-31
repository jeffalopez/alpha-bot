"""Market-data interface. Alpaca, yfinance, CSV fixtures, etc. each implement this."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol

import pandas as pd

from alpha_bot.core.types import Timeframe


class DataSource(Protocol):
    def get_bars(
        self, symbols: list[str], timeframe: Timeframe, start: datetime, end: datetime
    ) -> dict[str, pd.DataFrame]:
        """Return symbol -> DataFrame[open, high, low, close, volume], indexed by UTC timestamp."""
        ...
