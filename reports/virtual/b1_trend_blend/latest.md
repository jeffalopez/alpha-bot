# Virtual forward test: b1_trend_blend (`b1_trend_blend`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-24; last decision close 2026-11-24

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.76% | -4.89% |
| Worst drop from a high | -5.92% | -10.04% |
| Volatility (annualized) | +17.95% | |

Trading days simulated: 17.

## Current target (decided 2026-11-23, filled 2026-11-24)

| Symbol | Weight |
|---|---:|
| BIL | 52.8% |
| SPY | 33.6% |
| EFA | 8.4% |
| DBC | 5.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-23 | 2026-11-24 | rebalance_day | BIL 53%, SPY 34%, EFA 8%, DBC 5% |
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 43%, SPY 43%, EFA 8%, DBC 5% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 48%, BIL 38%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 56%, BIL 30%, EFA 8%, DBC 5% |
