# Virtual forward test: b1_shy (`spy_voltarget`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "SHY"}` · symbols SPY, SHY
- Data through 2026-12-30; last decision close 2026-12-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.82% | -3.14% |
| Worst drop from a high | -8.04% | -10.20% |
| After tax, if sold at the last close | -2.26% | -1.86% |
| After tax, this book alone (losses netted, $3,000 a year) | -2.59% | |
| Volatility (annualized) | +19.07% | |

Trading days simulated: 41.

## Current target (decided 2026-12-22, filled 2026-12-23)

| Symbol | Weight |
|---|---:|
| SPY | 75.8% |
| SHY | 24.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-22 | 2026-12-23 | rebalance_day | SPY 76%, SHY 24% |
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 60%, SHY 40% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 50%, SHY 50% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 69%, SHY 31% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, SHY 20% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 97%, SHY 3% |
