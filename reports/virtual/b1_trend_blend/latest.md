# Virtual forward test: b1_trend_blend (`b1_trend_blend`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-12-29; last decision close 2026-12-29

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.48% | -2.26% |
| Worst drop from a high | -5.92% | -10.20% |
| After tax, if sold at the last close | -1.54% | -1.34% |
| After tax, this book alone (losses netted, $3,000 a year) | -1.47% | |
| Volatility (annualized) | +12.66% | |

Trading days simulated: 40.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| BIL | 56.9% |
| SPY | 36.9% |
| DBC | 6.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | BIL 57%, SPY 37%, DBC 6% |
| 2026-12-08 | 2026-12-09 | rebalance_day | BIL 64%, SPY 29%, DBC 6% |
| 2026-11-30 | 2026-12-01 | rebalance_day | BIL 69%, SPY 24%, DBC 6% |
| 2026-11-23 | 2026-11-24 | rebalance_day | BIL 53%, SPY 34%, EFA 8%, DBC 5% |
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 43%, SPY 43%, EFA 8%, DBC 5% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 48%, BIL 38%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 56%, BIL 30%, EFA 8%, DBC 5% |
