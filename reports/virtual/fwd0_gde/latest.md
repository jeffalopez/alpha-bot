# Virtual forward test: fwd0_gde (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"GDE": 1.0}}` · symbols GDE
- Data through 2026-12-01; last decision close 2026-12-01

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -10.14% | -2.21% |
| Worst drop from a high | -20.26% | -10.04% |
| Volatility (annualized) | +50.02% | |

Trading days simulated: 21.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| GDE | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | GDE 100% |
