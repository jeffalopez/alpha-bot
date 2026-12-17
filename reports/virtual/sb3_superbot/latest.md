# Virtual forward test: sb3_superbot (`superbot_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "gold_share": 0.2, "scv_symbol": "AVUV"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, AVUV, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-12-16; last decision close 2026-12-16

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -10.51% | -7.88% |
| Worst drop from a high | -15.02% | -10.20% |
| Volatility (annualized) | +28.83% | |

Trading days simulated: 32.

## Current target (decided 2026-12-15, filled 2026-12-16)

| Symbol | Weight |
|---|---:|
| GLD | 35.1% |
| SPY | 25.5% |
| BIL | 23.6% |
| AVUV | 8.5% |
| DBC | 7.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-15 | 2026-12-16 | rebalance_day | GLD 35%, SPY 25%, BIL 24%, AVUV 8%, DBC 7% |
| 2026-12-08 | 2026-12-09 | rebalance_day | GLD 35%, SPY 28%, BIL 20%, AVUV 9%, DBC 7% |
| 2026-11-30 | 2026-12-01 | rebalance_day | GLD 34%, BIL 25%, SPY 25%, AVUV 8%, DBC 7% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 33%, GLD 33%, AVUV 11%, EFA 10%, DBC 6%, BIL 6% |
| 2026-11-20 | 2026-11-23 | rebalance_day | SPY 30%, GLD 25%, AVUV 16%, DBC 8%, EFA 8%, UGL 7%, UPRO 6%, EFO 2% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 28%, GLD 22%, AVUV 17%, UGL 9%, UPRO 8%, DBC 7%, EFA 6%, EFO 3% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 26%, GLD 19%, AVUV 18%, UGL 10%, UPRO 9%, DBC 7%, EFA 6%, EFO 3% |
| 2026-11-09 | 2026-11-10 | rebalance_day | SPY 24%, AVUV 19%, GLD 18%, UGL 12%, UPRO 11%, DBC 7%, EFA 5%, EFO 3% |
| 2026-11-05 | 2026-11-06 | rebalance_day | AVUV 22%, UGL 18%, UPRO 17%, SPY 15%, GLD 11%, DBC 8%, EFO 5%, EFA 3% |
| 2026-10-30 | 2026-11-02 | bootstrap | AVUV 28%, UPRO 26%, UGL 21%, DBC 8%, EFO 6%, SPY 6%, GLD 3%, EFA 1%, BIL 0% |
