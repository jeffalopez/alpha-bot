# Virtual forward test: core_portfolio (`core_portfolio`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-12-01; last decision close 2026-12-01

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.53% | -2.21% |
| Worst drop from a high | -5.86% | -10.04% |
| Volatility (annualized) | +16.46% | |

Trading days simulated: 21.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| BIL | 70.5% |
| SPY | 24.0% |
| DBC | 5.5% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | rebalance_day | BIL 70%, SPY 24%, DBC 6% |
| 2026-11-23 | 2026-11-24 | rebalance_day | BIL 56%, SPY 32%, EFA 8%, DBC 5% |
| 2026-11-20 | 2026-11-23 | rebalance_day | BIL 50%, SPY 38%, EFA 8%, DBC 5% |
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 46%, SPY 41%, EFA 8%, DBC 5% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 45%, BIL 43%, EFA 8%, DBC 5% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 47%, BIL 40%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 60%, BIL 28%, EFA 8%, DBC 5% |
