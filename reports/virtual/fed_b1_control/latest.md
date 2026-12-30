# Virtual forward test: fed_b1_control (`spy_voltarget`)

- Started at the close of **2026-11-03** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-29; last decision close 2026-12-29

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.44% | -2.08% |
| Worst drop from a high | -8.05% | -10.20% |
| After tax, if sold at the last close | -2.04% | -1.23% |
| After tax, this book alone (losses netted, $3,000 a year) | -2.22% | |
| Volatility (annualized) | +19.40% | |

Trading days simulated: 38.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| SPY | 75.8% |
| BIL | 24.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | SPY 76%, BIL 24% |
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 60%, BIL 40% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 50%, BIL 50% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 69%, BIL 31% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, BIL 20% |
| 2026-11-03 | 2026-11-04 | bootstrap | SPY 97%, BIL 3% |
