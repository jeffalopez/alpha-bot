# Virtual forward test: fwd0_scv_ijs (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "monthly", "weights": {"IJS": 0.25, "SPY": 0.75}}` · symbols SPY, IJS
- Data through 2026-11-06; last decision close 2026-11-06

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.99% | -2.70% |
| Worst drop from a high | -4.11% | -4.41% |
| Volatility (annualized) | +33.91% | |

Trading days simulated: 5.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| SPY | 75.0% |
| IJS | 25.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 75%, IJS 25% |
