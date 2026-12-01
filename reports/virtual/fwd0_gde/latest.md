# Virtual forward test: fwd0_gde (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"GDE": 1.0}}` · symbols GDE
- Data through 2026-11-30; last decision close 2026-11-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -10.26% | -3.02% |
| Worst drop from a high | -20.26% | -10.04% |
| Volatility (annualized) | +51.27% | |

Trading days simulated: 20.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| GDE | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | GDE 100% |
