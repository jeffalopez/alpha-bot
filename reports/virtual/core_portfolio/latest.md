# Virtual forward test: core_portfolio (`core_portfolio`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-13; last decision close 2026-11-13

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -0.99% | -0.18% |
| Worst drop from a high | -2.83% | -4.41% |
| Volatility (annualized) | +17.97% | |

Trading days simulated: 10.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 47.3% |
| BIL | 40.2% |
| EFA | 7.6% |
| DBC | 4.8% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 47%, BIL 40%, EFA 8%, DBC 5% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 60%, BIL 28%, EFA 8%, DBC 5% |
