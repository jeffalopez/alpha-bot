# Virtual forward test: b1_trend_blend (`b1_trend_blend`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-18; last decision close 2026-11-18

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.89% | -3.38% |
| Worst drop from a high | -3.29% | -4.77% |
| Volatility (annualized) | +15.82% | |

Trading days simulated: 13.

## Current target (decided 2026-11-17, filled 2026-11-18)

| Symbol | Weight |
|---|---:|
| BIL | 43.3% |
| SPY | 43.1% |
| EFA | 8.4% |
| DBC | 5.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 43%, SPY 43%, EFA 8%, DBC 5% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 48%, BIL 38%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 56%, BIL 30%, EFA 8%, DBC 5% |
