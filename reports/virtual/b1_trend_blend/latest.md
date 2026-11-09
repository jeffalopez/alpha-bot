# Virtual forward test: b1_trend_blend (`b1_trend_blend`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-06; last decision close 2026-11-06

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.16% | -2.70% |
| Worst drop from a high | -2.69% | -4.41% |
| Volatility (annualized) | +21.94% | |

Trading days simulated: 5.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 48.1% |
| BIL | 38.2% |
| EFA | 8.4% |
| DBC | 5.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 48%, BIL 38%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 56%, BIL 30%, EFA 8%, DBC 5% |
