# Virtual forward test: spy_carver (`spy_carver`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "fdm": 1.131574531594665}` · symbols SPY, BIL
- Data through 2026-12-22; last decision close 2026-12-22

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.78% | -3.26% |
| Worst drop from a high | -6.83% | -10.20% |
| After tax, if sold at the last close | -2.24% | -1.93% |
| Volatility (annualized) | +16.59% | |

Trading days simulated: 36.

## Current target (decided 2026-12-15, filled 2026-12-16)

| Symbol | Weight |
|---|---:|
| BIL | 74.8% |
| SPY | 25.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-15 | 2026-12-16 | rebalance_day | BIL 75%, SPY 25% |
| 2026-11-20 | 2026-11-23 | rebalance_day | BIL 64%, SPY 36% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 51%, BIL 49% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 64%, BIL 36% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 95%, BIL 5% |
