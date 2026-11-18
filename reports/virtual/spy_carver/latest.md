# Virtual forward test: spy_carver (`spy_carver`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "fdm": 1.131574531594665}` · symbols SPY, BIL
- Data through 2026-11-17; last decision close 2026-11-17

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.21% | -3.08% |
| Worst drop from a high | -4.17% | -4.48% |
| Volatility (annualized) | +23.84% | |

Trading days simulated: 12.

## Current target (decided 2026-11-16, filled 2026-11-17)

| Symbol | Weight |
|---|---:|
| SPY | 50.8% |
| BIL | 49.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 51%, BIL 49% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 64%, BIL 36% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 95%, BIL 5% |
