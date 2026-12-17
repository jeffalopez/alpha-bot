# Virtual forward test: core_tranche (`core_tranche`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-12-16; last decision close 2026-12-16

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.32% | -7.88% |
| Worst drop from a high | -5.65% | -10.20% |
| Volatility (annualized) | +13.37% | |

Trading days simulated: 32.

## Current target (decided 2026-12-15, filled 2026-12-16)

| Symbol | Weight |
|---|---:|
| BIL | 70.7% |
| SPY | 25.3% |
| DBC | 3.9% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-15 | 2026-12-16 | rebalance_day | BIL 71%, SPY 25%, DBC 4% |
| 2026-12-14 | 2026-12-15 | rebalance_day | BIL 68%, SPY 28%, DBC 4% |
| 2026-12-08 | 2026-12-09 | rebalance_day | BIL 63%, SPY 30%, DBC 5%, EFA 2% |
| 2026-12-07 | 2026-12-08 | rebalance_day | BIL 67%, SPY 27%, DBC 5%, EFA 2% |
| 2026-11-30 | 2026-12-01 | rebalance_day | BIL 67%, SPY 27%, DBC 5%, EFA 2% |
| 2026-11-23 | 2026-11-24 | rebalance_day | BIL 63%, SPY 29%, DBC 5%, EFA 3% |
| 2026-11-20 | 2026-11-23 | rebalance_day | BIL 57%, SPY 35%, DBC 5%, EFA 3% |
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 50%, SPY 40%, EFA 5%, DBC 4% |
| 2026-11-16 | 2026-11-17 | rebalance_day | BIL 47%, SPY 44%, EFA 5%, DBC 4% |
| 2026-11-13 | 2026-11-16 | rebalance_day | SPY 47%, BIL 44%, EFA 5%, DBC 4% |
