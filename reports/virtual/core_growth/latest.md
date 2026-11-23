# Virtual forward test: core_growth (`core_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-11-20; last decision close 2026-11-20

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -14.76% | -8.72% |
| Worst drop from a high | -16.01% | -10.04% |
| Volatility (annualized) | +45.25% | |

Trading days simulated: 15.

## Current target (decided 2026-11-20, filled 2026-11-23)

| Symbol | Weight |
|---|---:|
| SPY | 75.5% |
| EFA | 14.5% |
| DBC | 9.2% |
| BIL | 0.9% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-20 | 2026-11-23 | rebalance_day | SPY 75%, EFA 14%, DBC 9%, BIL 1% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 66%, EFA 11%, DBC 11%, UPRO 10%, EFO 3% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 63%, UPRO 13%, DBC 11%, EFA 10%, EFO 3% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 60%, UPRO 16%, DBC 11%, EFA 9%, EFO 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | UPRO 58%, SPY 16%, DBC 14%, EFO 10%, EFA 2% |
