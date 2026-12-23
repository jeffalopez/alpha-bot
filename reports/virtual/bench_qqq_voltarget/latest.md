# Virtual forward test: bench_qqq_voltarget (`qqq_voltarget`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols QQQ, BIL
- Data through 2026-12-22; last decision close 2026-12-22

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.63% | -0.25% |
| Worst drop from a high | -2.65% | -6.85% |
| After tax, if sold at the last close | +0.37% | -0.15% |
| Volatility (annualized) | +11.99% | |

Trading days simulated: 16.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| QQQ | 52.6% |
| BIL | 47.4% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | QQQ 53%, BIL 47% |
| 2026-11-30 | 2026-12-01 | bootstrap | BIL 60%, QQQ 40% |
