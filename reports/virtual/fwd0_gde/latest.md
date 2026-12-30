# Virtual forward test: fwd0_gde (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"GDE": 1.0}}` · symbols GDE
- Data through 2026-12-29; last decision close 2026-12-29

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -11.79% | -2.26% |
| Worst drop from a high | -20.26% | -10.20% |
| After tax, if sold at the last close | -6.98% | -1.34% |
| After tax, this book alone (losses netted, $3,000 a year) | -10.57% | |
| Volatility (annualized) | +42.60% | |

Trading days simulated: 40.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| GDE | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | GDE 100% |
