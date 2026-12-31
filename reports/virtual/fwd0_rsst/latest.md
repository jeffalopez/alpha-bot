# Virtual forward test: fwd0_rsst (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"RSST": 1.0}}` · symbols RSST
- Data through 2026-12-30; last decision close 2026-12-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.21% | -3.14% |
| Worst drop from a high | -10.24% | -10.20% |
| After tax, if sold at the last close | -0.71% | -1.86% |
| After tax, this book alone (losses netted, $3,000 a year) | -0.71% | |
| Volatility (annualized) | +29.60% | |

Trading days simulated: 41.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| RSST | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | RSST 100% |
