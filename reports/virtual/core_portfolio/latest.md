# Virtual forward test: core_portfolio (`core_portfolio`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-19; last decision close 2026-11-19

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.78% | -5.27% |
| Worst drop from a high | -4.22% | -6.64% |
| Volatility (annualized) | +15.87% | |

Trading days simulated: 14.

## Current target (decided 2026-11-17, filled 2026-11-18)

| Symbol | Weight |
|---|---:|
| BIL | 46.3% |
| SPY | 41.3% |
| EFA | 7.6% |
| DBC | 4.8% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 46%, SPY 41%, EFA 8%, DBC 5% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 45%, BIL 43%, EFA 8%, DBC 5% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 47%, BIL 40%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 60%, BIL 28%, EFA 8%, DBC 5% |
