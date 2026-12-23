# Virtual forward test: fwd0_scv_ijs (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "monthly", "weights": {"IJS": 0.25, "SPY": 0.75}}` · symbols SPY, IJS
- Data through 2026-12-22; last decision close 2026-12-22

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.66% | -3.26% |
| Worst drop from a high | -10.57% | -10.20% |
| After tax, if sold at the last close | -2.76% | -1.93% |
| Volatility (annualized) | +25.88% | |

Trading days simulated: 36.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| SPY | 75.0% |
| IJS | 25.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | rebalance_day | SPY 75%, IJS 25% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 75%, IJS 25% |
