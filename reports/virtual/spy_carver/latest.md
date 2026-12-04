# Virtual forward test: spy_carver (`spy_carver`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "fdm": 1.131574531594665}` · symbols SPY, BIL
- Data through 2026-12-03; last decision close 2026-12-03

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.96% | -2.19% |
| Worst drop from a high | -6.83% | -10.04% |
| Volatility (annualized) | +20.15% | |

Trading days simulated: 23.

## Current target (decided 2026-11-20, filled 2026-11-23)

| Symbol | Weight |
|---|---:|
| BIL | 63.9% |
| SPY | 36.1% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-20 | 2026-11-23 | rebalance_day | BIL 64%, SPY 36% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 51%, BIL 49% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 64%, BIL 36% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 95%, BIL 5% |
