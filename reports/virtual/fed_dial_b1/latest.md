# Virtual forward test: fed_dial_b1 (`spy_voltarget_fed`)

- Started at the close of **2026-11-03** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-30; last decision close 2026-12-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.81% | -2.96% |
| Worst drop from a high | -7.80% | -10.20% |
| After tax, if sold at the last close | -2.85% | -1.75% |
| After tax, this book alone (losses netted, $3,000 a year) | -3.59% | |
| Volatility (annualized) | +16.08% | |

Trading days simulated: 39.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| SPY | 60.6% |
| BIL | 39.4% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | SPY 61%, BIL 39% |
| 2026-12-10 | 2026-12-11 | rebalance_day | BIL 54%, SPY 46% |
| 2026-11-19 | 2026-11-20 | rebalance_day | BIL 66%, SPY 34% |
| 2026-11-11 | 2026-11-12 | rebalance_day | SPY 85%, BIL 15% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, BIL 20% |
| 2026-11-03 | 2026-11-04 | bootstrap | SPY 97%, BIL 3% |
