# Virtual forward test: sb2_core_gold (`superbot_core`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-12-30; last decision close 2026-12-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.57% | -3.14% |
| Worst drop from a high | -7.42% | -10.20% |
| After tax, if sold at the last close | -2.76% | -1.86% |
| After tax, this book alone (losses netted, $3,000 a year) | -3.35% | |
| Volatility (annualized) | +13.50% | |

Trading days simulated: 41.

## Current target (decided 2026-12-23, filled 2026-12-24)

| Symbol | Weight |
|---|---:|
| BIL | 49.2% |
| SPY | 26.6% |
| GLD | 19.9% |
| DBC | 4.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-23 | 2026-12-24 | rebalance_day | BIL 49%, SPY 27%, GLD 20%, DBC 4% |
| 2026-12-22 | 2026-12-23 | rebalance_day | BIL 51%, SPY 25%, GLD 20%, DBC 4% |
| 2026-12-15 | 2026-12-16 | rebalance_day | BIL 55%, GLD 21%, SPY 20%, DBC 4% |
| 2026-12-08 | 2026-12-09 | rebalance_day | BIL 53%, SPY 22%, GLD 21%, DBC 4% |
| 2026-11-30 | 2026-12-01 | rebalance_day | BIL 56%, GLD 20%, SPY 20%, DBC 4% |
| 2026-11-23 | 2026-11-24 | rebalance_day | BIL 45%, SPY 26%, GLD 19%, EFA 6%, DBC 4% |
| 2026-11-20 | 2026-11-23 | rebalance_day | BIL 40%, SPY 31%, GLD 19%, EFA 6%, DBC 4% |
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 37%, SPY 34%, GLD 20%, EFA 6%, DBC 4% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 36%, BIL 34%, GLD 20%, EFA 6%, DBC 4% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 38%, BIL 31%, GLD 21%, EFA 6%, DBC 4% |
