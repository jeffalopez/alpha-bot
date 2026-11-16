# Virtual forward test: sb3_superbot (`superbot_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "gold_share": 0.2, "scv_symbol": "AVUV"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, AVUV, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-11-13; last decision close 2026-11-13

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.31% | -0.18% |
| Worst drop from a high | -5.27% | -4.41% |
| Volatility (annualized) | +36.16% | |

Trading days simulated: 10.

## Current target (decided 2026-11-09, filled 2026-11-10)

| Symbol | Weight |
|---|---:|
| SPY | 24.1% |
| AVUV | 19.1% |
| GLD | 17.8% |
| UGL | 12.3% |
| UPRO | 11.1% |
| DBC | 7.3% |
| EFA | 4.8% |
| EFO | 3.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-09 | 2026-11-10 | rebalance_day | SPY 24%, AVUV 19%, GLD 18%, UGL 12%, UPRO 11%, DBC 7%, EFA 5%, EFO 3% |
| 2026-11-05 | 2026-11-06 | rebalance_day | AVUV 22%, UGL 18%, UPRO 17%, SPY 15%, GLD 11%, DBC 8%, EFO 5%, EFA 3% |
| 2026-10-30 | 2026-11-02 | bootstrap | AVUV 28%, UPRO 26%, UGL 21%, DBC 8%, EFO 6%, SPY 6%, GLD 3%, EFA 1%, BIL 0% |
