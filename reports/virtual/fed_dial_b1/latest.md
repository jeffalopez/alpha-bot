# Virtual forward test: fed_dial_b1 (`spy_voltarget_fed`)

- Started at the close of **2026-11-03** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-11-18; last decision close 2026-11-18

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.26% | -3.20% |
| Worst drop from a high | -4.67% | -4.77% |
| Volatility (annualized) | +24.95% | |

Trading days simulated: 11.

## Current target (decided 2026-11-11, filled 2026-11-12)

| Symbol | Weight |
|---|---:|
| SPY | 85.4% |
| BIL | 14.6% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-11 | 2026-11-12 | rebalance_day | SPY 85%, BIL 15% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, BIL 20% |
| 2026-11-03 | 2026-11-04 | bootstrap | SPY 97%, BIL 3% |
