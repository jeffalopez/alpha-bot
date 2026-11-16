# Virtual forward test: core_tranche (`core_tranche`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-13; last decision close 2026-11-13

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.04% | -0.18% |
| Worst drop from a high | -2.91% | -4.41% |
| Volatility (annualized) | +18.30% | |

Trading days simulated: 10.

## Current target (decided 2026-11-13, filled 2026-11-16)

| Symbol | Weight |
|---|---:|
| SPY | 47.2% |
| BIL | 43.7% |
| EFA | 4.8% |
| DBC | 4.4% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-13 | 2026-11-16 | rebalance_day | SPY 47%, BIL 44%, EFA 5%, DBC 4% |
| 2026-11-06 | 2026-11-09 | rebalance_day | SPY 47%, BIL 44%, EFA 5%, DBC 4% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 46%, BIL 42%, EFA 7%, DBC 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 63%, BIL 27%, EFA 6%, DBC 4% |
