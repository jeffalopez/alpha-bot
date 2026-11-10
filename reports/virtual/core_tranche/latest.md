# Virtual forward test: core_tranche (`core_tranche`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-09; last decision close 2026-11-09

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.11% | -0.40% |
| Worst drop from a high | -2.91% | -4.41% |
| Volatility (annualized) | +23.90% | |

Trading days simulated: 6.

## Current target (decided 2026-11-06, filled 2026-11-09)

| Symbol | Weight |
|---|---:|
| SPY | 47.1% |
| BIL | 43.9% |
| EFA | 4.9% |
| DBC | 4.1% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-06 | 2026-11-09 | rebalance_day | SPY 47%, BIL 44%, EFA 5%, DBC 4% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 46%, BIL 42%, EFA 7%, DBC 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 63%, BIL 27%, EFA 6%, DBC 4% |
