# Virtual forward test: sb2_core_gold (`superbot_core`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-13; last decision close 2026-11-13

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.16% | -0.18% |
| Worst drop from a high | -2.18% | -4.41% |
| Volatility (annualized) | +16.93% | |

Trading days simulated: 10.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 38.0% |
| BIL | 31.3% |
| GLD | 21.2% |
| EFA | 5.8% |
| DBC | 3.7% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 38%, BIL 31%, GLD 21%, EFA 6%, DBC 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 49%, BIL 21%, GLD 20%, EFA 6%, DBC 4% |
