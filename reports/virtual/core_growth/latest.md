# Virtual forward test: core_growth (`core_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-12-22; last decision close 2026-12-22

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -9.73% | -3.26% |
| Worst drop from a high | -16.00% | -10.20% |
| After tax, if sold at the last close | -5.89% | -1.93% |
| Volatility (annualized) | +33.96% | |

Trading days simulated: 36.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| SPY | 59.9% |
| BIL | 29.6% |
| DBC | 10.5% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | SPY 60%, BIL 30%, DBC 11% |
| 2026-12-15 | 2026-12-16 | rebalance_day | SPY 49%, BIL 40%, DBC 11% |
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 55%, BIL 35%, DBC 11% |
| 2026-11-30 | 2026-12-01 | rebalance_day | SPY 48%, BIL 41%, DBC 10% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 63%, EFA 14%, BIL 13%, DBC 9% |
| 2026-11-20 | 2026-11-23 | rebalance_day | SPY 75%, EFA 14%, DBC 9%, BIL 1% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 66%, EFA 11%, DBC 11%, UPRO 10%, EFO 3% |
| 2026-11-16 | 2026-11-17 | rebalance_day | SPY 63%, UPRO 13%, DBC 11%, EFA 10%, EFO 3% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 60%, UPRO 16%, DBC 11%, EFA 9%, EFO 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | UPRO 58%, SPY 16%, DBC 14%, EFO 10%, EFA 2% |
