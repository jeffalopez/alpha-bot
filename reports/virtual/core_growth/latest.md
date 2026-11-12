# Virtual forward test: core_growth (`core_growth`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL, UPRO, EFO, TYD, TMF, UGL
- Data through 2026-11-11; last decision close 2026-11-11

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.39% | +0.54% |
| Worst drop from a high | -8.91% | -4.41% |
| Volatility (annualized) | +59.73% | |

Trading days simulated: 8.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 60.2% |
| UPRO | 16.4% |
| DBC | 10.6% |
| EFA | 9.2% |
| EFO | 3.7% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 60%, UPRO 16%, DBC 11%, EFA 9%, EFO 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | UPRO 58%, SPY 16%, DBC 14%, EFO 10%, EFA 2% |
