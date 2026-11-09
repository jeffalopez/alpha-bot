# Virtual forward test: sb3_superbot (`superbot_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL", "gold_share": 0.2, "scv_symbol": "AVUV"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, AVUV, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-11-06; last decision close 2026-11-06

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.06% | -2.70% |
| Worst drop from a high | -5.02% | -4.41% |
| Volatility (annualized) | +44.74% | |

Trading days simulated: 5.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| AVUV | 21.7% |
| UGL | 18.5% |
| UPRO | 16.6% |
| SPY | 15.3% |
| GLD | 11.4% |
| DBC | 8.4% |
| EFO | 5.1% |
| EFA | 3.1% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | AVUV 22%, UGL 18%, UPRO 17%, SPY 15%, GLD 11%, DBC 8%, EFO 5%, EFA 3% |
| 2026-10-30 | 2026-11-02 | bootstrap | AVUV 28%, UPRO 26%, UGL 21%, DBC 8%, EFO 6%, SPY 6%, GLD 3%, EFA 1%, BIL 0% |
