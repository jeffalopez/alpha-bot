# Virtual forward test: sb2_core_gold (`superbot_core`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-17; last decision close 2026-11-17

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.63% | -3.08% |
| Worst drop from a high | -3.55% | -4.48% |
| Volatility (annualized) | +15.91% | |

Trading days simulated: 12.

## Current target (decided 2026-11-17, filled 2026-11-18)

| Symbol | Weight |
|---|---:|
| BIL | 36.6% |
| SPY | 33.6% |
| GLD | 20.2% |
| EFA | 5.9% |
| DBC | 3.7% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-17 | 2026-11-18 | rebalance_day | BIL 37%, SPY 34%, GLD 20%, EFA 6%, DBC 4% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 36%, BIL 34%, GLD 20%, EFA 6%, DBC 4% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 38%, BIL 31%, GLD 21%, EFA 6%, DBC 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 49%, BIL 21%, GLD 20%, EFA 6%, DBC 4% |
