# Virtual forward test: bench_gem_dual_mom (`gem_dual_mom`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, AGG, BIL
- Data through 2026-12-29; last decision close 2026-12-29

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -0.61% | +0.78% |
| Worst drop from a high | -5.58% | -6.85% |
| After tax, if sold at the last close | -0.36% | +0.46% |
| After tax, this book alone (losses netted, $3,000 a year) | -0.36% | |
| Volatility (annualized) | +15.94% | |

Trading days simulated: 20.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| EFA | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | bootstrap | EFA 100% |
