# Virtual forward test: b1_shy (`spy_voltarget`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "SHY"}` · symbols SPY, SHY
- Data through 2026-12-09; last decision close 2026-12-09

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.37% | -4.10% |
| Worst drop from a high | -8.04% | -10.04% |
| Volatility (annualized) | +21.50% | |

Trading days simulated: 27.

## Current target (decided 2026-12-08, filled 2026-12-09)

| Symbol | Weight |
|---|---:|
| SPY | 60.4% |
| SHY | 39.6% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 60%, SHY 40% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 50%, SHY 50% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 69%, SHY 31% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, SHY 20% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 97%, SHY 3% |
