# Virtual forward test: b1_trend_blend (`b1_trend_blend`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-04; last decision close 2026-11-04

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.42% | +1.47% |
| Worst drop from a high | -0.64% | -0.48% |
| Volatility (annualized) | +12.62% | |

Trading days simulated: 3.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| SPY | 56.5% |
| BIL | 29.8% |
| EFA | 8.4% |
| DBC | 5.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 56%, BIL 30%, EFA 8%, DBC 5% |
