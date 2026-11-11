# Virtual forward test: b1_shy (`spy_voltarget`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "SHY"}` · symbols SPY, SHY
- Data through 2026-11-10; last decision close 2026-11-10

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.67% | -0.77% |
| Worst drop from a high | -4.22% | -4.41% |
| Volatility (annualized) | +32.15% | |

Trading days simulated: 7.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 79.7% |
| SHY | 20.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 80%, SHY 20% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 97%, SHY 3% |
