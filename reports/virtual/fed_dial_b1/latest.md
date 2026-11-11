# Virtual forward test: fed_dial_b1 (`spy_voltarget_fed`)

- Started at the close of **2026-11-03** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-11-10; last decision close 2026-11-10

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.03% | -0.59% |
| Worst drop from a high | -4.22% | -4.41% |
| Volatility (annualized) | +36.28% | |

Trading days simulated: 5.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 79.7% |
| BIL | 20.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, BIL 20% |
| 2026-11-03 | 2026-11-04 | bootstrap | SPY 97%, BIL 3% |
