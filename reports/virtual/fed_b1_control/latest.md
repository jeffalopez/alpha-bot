# Virtual forward test: fed_b1_control (`spy_voltarget`)

- Started at the close of **2026-11-03** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-04; last decision close 2026-12-04

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.46% | -3.48% |
| Worst drop from a high | -8.05% | -10.04% |
| Volatility (annualized) | +23.19% | |

Trading days simulated: 22.

## Current target (decided 2026-11-23, filled 2026-11-24)

| Symbol | Weight |
|---|---:|
| SPY | 50.2% |
| BIL | 49.8% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 50%, BIL 50% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 69%, BIL 31% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, BIL 20% |
| 2026-11-03 | 2026-11-04 | bootstrap | SPY 97%, BIL 3% |
