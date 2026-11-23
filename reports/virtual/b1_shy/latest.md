# Virtual forward test: b1_shy (`spy_voltarget`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "SHY"}` · symbols SPY, SHY
- Data through 2026-11-20; last decision close 2026-11-20

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -7.23% | -8.72% |
| Worst drop from a high | -8.04% | -10.04% |
| Volatility (annualized) | +24.40% | |

Trading days simulated: 15.

## Current target (decided 2026-11-17, filled 2026-11-18)

| Symbol | Weight |
|---|---:|
| SPY | 69.4% |
| SHY | 30.6% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 69%, SHY 31% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, SHY 20% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 97%, SHY 3% |
