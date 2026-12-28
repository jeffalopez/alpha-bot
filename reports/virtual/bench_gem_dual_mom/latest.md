# Virtual forward test: bench_gem_dual_mom (`gem_dual_mom`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, AGG, BIL
- Data through 2026-12-24; last decision close 2026-12-24

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.10% | +1.33% |
| Worst drop from a high | -5.58% | -6.85% |
| After tax, if sold at the last close | +0.06% | +0.79% |
| Volatility (annualized) | +16.74% | |

Trading days simulated: 18.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| EFA | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | bootstrap | EFA 100% |
