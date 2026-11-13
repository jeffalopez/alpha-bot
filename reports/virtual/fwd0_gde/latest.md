# Virtual forward test: fwd0_gde (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"GDE": 1.0}}` · symbols GDE
- Data through 2026-11-12; last decision close 2026-11-12

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.75% | +0.19% |
| Worst drop from a high | -5.22% | -4.41% |
| Volatility (annualized) | +43.10% | |

Trading days simulated: 9.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| GDE | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | GDE 100% |
