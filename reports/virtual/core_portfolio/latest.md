# Virtual forward test: core_portfolio (`core_portfolio`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-12-30; last decision close 2026-12-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.94% | -3.14% |
| Worst drop from a high | -5.85% | -10.20% |
| After tax, if sold at the last close | -1.81% | -1.86% |
| After tax, this book alone (losses netted, $3,000 a year) | -1.74% | |
| Volatility (annualized) | +12.35% | |

Trading days simulated: 41.

## Current target (decided 2026-12-23, filled 2026-12-24)

| Symbol | Weight |
|---|---:|
| BIL | 61.0% |
| SPY | 33.8% |
| DBC | 5.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-23 | 2026-12-24 | rebalance_day | BIL 61%, SPY 34%, DBC 5% |
| 2026-12-22 | 2026-12-23 | rebalance_day | BIL 64%, SPY 31%, DBC 5% |
| 2026-12-15 | 2026-12-16 | rebalance_day | BIL 69%, SPY 26%, DBC 5% |
| 2026-12-08 | 2026-12-09 | rebalance_day | BIL 66%, SPY 29%, DBC 5% |
| 2026-11-30 | 2026-12-01 | rebalance_day | BIL 70%, SPY 24%, DBC 6% |
| 2026-11-23 | 2026-11-24 | rebalance_day | BIL 56%, SPY 32%, EFA 8%, DBC 5% |
| 2026-11-20 | 2026-11-23 | rebalance_day | BIL 50%, SPY 38%, EFA 8%, DBC 5% |
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 46%, SPY 41%, EFA 8%, DBC 5% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 45%, BIL 43%, EFA 8%, DBC 5% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 47%, BIL 40%, EFA 8%, DBC 5% |
