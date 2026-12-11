# Virtual forward test: core_growth (`core_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-12-10; last decision close 2026-12-10

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -11.46% | -6.91% |
| Worst drop from a high | -16.01% | -10.04% |
| Volatility (annualized) | +37.77% | |

Trading days simulated: 28.

## Current target (decided 2026-12-08, filled 2026-12-09)

| Symbol | Weight |
|---|---:|
| SPY | 54.7% |
| BIL | 34.8% |
| DBC | 10.5% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 55%, BIL 35%, DBC 11% |
| 2026-11-30 | 2026-12-01 | rebalance_day | SPY 48%, BIL 41%, DBC 10% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 63%, EFA 14%, BIL 13%, DBC 9% |
| 2026-11-20 | 2026-11-23 | rebalance_day | SPY 75%, EFA 14%, DBC 9%, BIL 1% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 66%, EFA 11%, DBC 11%, UPRO 10%, EFO 3% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 63%, UPRO 13%, DBC 11%, EFA 10%, EFO 3% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 60%, UPRO 16%, DBC 11%, EFA 9%, EFO 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | UPRO 58%, SPY 16%, DBC 14%, EFO 10%, EFA 2% |
