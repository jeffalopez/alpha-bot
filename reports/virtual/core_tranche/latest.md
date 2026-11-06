# Virtual forward test: core_tranche (`core_tranche`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-05; last decision close 2026-11-05

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.42% | -3.01% |
| Worst drop from a high | -2.91% | -4.41% |
| Volatility (annualized) | +26.92% | |

Trading days simulated: 4.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 46.3% |
| BIL | 42.2% |
| EFA | 7.1% |
| DBC | 4.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 46%, BIL 42%, EFA 7%, DBC 4% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 63%, BIL 27%, EFA 6%, DBC 4% |
