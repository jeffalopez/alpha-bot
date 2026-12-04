# Virtual forward test: bench_spy_crash_only (`spy_crash_only`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-03; last decision close 2026-12-03

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.27% | +0.85% |
| Worst drop from a high | -0.02% | -0.03% |
| Volatility (annualized) | +2.23% | |

Trading days simulated: 3.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| SPY | 62.7% |
| BIL | 37.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | bootstrap | SPY 63%, BIL 37% |
