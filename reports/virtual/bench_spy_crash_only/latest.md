# Virtual forward test: bench_spy_crash_only (`spy_crash_only`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, BIL
- Data through 2026-12-23; last decision close 2026-12-23

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.44% | +0.53% |
| Worst drop from a high | -4.77% | -6.85% |
| After tax, if sold at the last close | +0.26% | +0.32% |
| Volatility (annualized) | +15.76% | |

Trading days simulated: 17.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| SPY | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | SPY 100% |
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 75%, BIL 25% |
| 2026-11-30 | 2026-12-01 | bootstrap | SPY 63%, BIL 37% |
