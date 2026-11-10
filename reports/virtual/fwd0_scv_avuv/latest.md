# Virtual forward test: fwd0_scv_avuv (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "monthly", "weights": {"AVUV": 0.25, "SPY": 0.75}}` · symbols SPY, AVUV
- Data through 2026-11-09; last decision close 2026-11-09

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.00% | -0.40% |
| Worst drop from a high | -4.08% | -4.41% |
| Volatility (annualized) | +35.57% | |

Trading days simulated: 6.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| SPY | 75.0% |
| AVUV | 25.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 75%, AVUV 25% |
