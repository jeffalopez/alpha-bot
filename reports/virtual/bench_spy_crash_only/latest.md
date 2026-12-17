# Virtual forward test: bench_spy_crash_only (`spy_crash_only`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-16; last decision close 2026-12-16

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.74% | -5.02% |
| Worst drop from a high | -4.77% | -6.85% |
| Volatility (annualized) | +12.46% | |

Trading days simulated: 12.

## Current target (decided 2026-12-08, filled 2026-12-09)

| Symbol | Weight |
|---|---:|
| SPY | 75.5% |
| BIL | 24.5% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 75%, BIL 25% |
| 2026-11-30 | 2026-12-01 | bootstrap | SPY 63%, BIL 37% |
