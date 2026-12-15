# Virtual forward test: fwd0_scv_avuv (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "monthly", "weights": {"AVUV": 0.25, "SPY": 0.75}}` · symbols SPY, AVUV
- Data through 2026-12-14; last decision close 2026-12-14

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -8.78% | -7.71% |
| Worst drop from a high | -9.51% | -10.04% |
| Volatility (annualized) | +25.40% | |

Trading days simulated: 30.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| SPY | 75.0% |
| AVUV | 25.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | rebalance_day | SPY 75%, AVUV 25% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 75%, AVUV 25% |
