# Virtual forward test: fwd0_sso_ief (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "monthly", "weights": {"IEF": 0.5, "SSO": 0.5}}` · symbols SSO, IEF
- Data through 2026-12-23; last decision close 2026-12-23

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.92% | -2.50% |
| Worst drop from a high | -10.02% | -10.20% |
| After tax, if sold at the last close | -2.32% | -1.48% |
| Volatility (annualized) | +24.49% | |

Trading days simulated: 37.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| IEF | 50.0% |
| SSO | 50.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | rebalance_day | IEF 50%, SSO 50% |
| 2026-10-30 | 2026-11-02 | bootstrap | IEF 50%, SSO 50% |
