# Virtual forward test: sb2_core_gold (`superbot_core`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-04; last decision close 2026-11-04

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.96% | +1.47% |
| Worst drop from a high | -0.58% | -0.48% |
| Volatility (annualized) | +17.39% | |

Trading days simulated: 3.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| SPY | 49.1% |
| BIL | 21.4% |
| GLD | 20.0% |
| EFA | 5.8% |
| DBC | 3.7% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 49%, BIL 21%, GLD 20%, EFA 6%, DBC 4% |
