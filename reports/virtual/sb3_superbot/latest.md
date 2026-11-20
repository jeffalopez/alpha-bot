# Virtual forward test: sb3_superbot (`superbot_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "gold_share": 0.2, "scv_symbol": "AVUV"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, AVUV, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-11-19; last decision close 2026-11-19

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -9.72% | -5.27% |
| Worst drop from a high | -11.55% | -6.64% |
| Volatility (annualized) | +32.05% | |

Trading days simulated: 14.

## Current target (decided 2026-11-17, filled 2026-11-18)

| Symbol | Weight |
|---|---:|
| SPY | 27.7% |
| GLD | 22.2% |
| AVUV | 16.8% |
| UGL | 9.2% |
| UPRO | 7.6% |
| DBC | 7.4% |
| EFA | 6.4% |
| EFO | 2.6% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 28%, GLD 22%, AVUV 17%, UGL 9%, UPRO 8%, DBC 7%, EFA 6%, EFO 3% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 26%, GLD 19%, AVUV 18%, UGL 10%, UPRO 9%, DBC 7%, EFA 6%, EFO 3% |
| 2026-11-09 | 2026-11-10 | rebalance_day | SPY 24%, AVUV 19%, GLD 18%, UGL 12%, UPRO 11%, DBC 7%, EFA 5%, EFO 3% |
| 2026-11-05 | 2026-11-06 | rebalance_day | AVUV 22%, UGL 18%, UPRO 17%, SPY 15%, GLD 11%, DBC 8%, EFO 5%, EFA 3% |
| 2026-10-30 | 2026-11-02 | bootstrap | AVUV 28%, UPRO 26%, UGL 21%, DBC 8%, EFO 6%, SPY 6%, GLD 3%, EFA 1%, BIL 0% |
