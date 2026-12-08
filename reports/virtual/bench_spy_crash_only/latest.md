# Virtual forward test: bench_spy_crash_only (`spy_crash_only`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-07; last decision close 2026-12-07

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.24% | -1.61% |
| Worst drop from a high | -1.50% | -2.44% |
| Volatility (annualized) | +7.74% | |

Trading days simulated: 5.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| SPY | 62.7% |
| BIL | 37.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | bootstrap | SPY 63%, BIL 37% |
