# Virtual forward test: fwd0_kmlm (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"KMLM": 1.0}}` · symbols KMLM
- Data through 2026-12-30; last decision close 2026-12-30

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.71% | -3.14% |
| Worst drop from a high | -4.79% | -10.20% |
| After tax, if sold at the last close | -1.01% | -1.86% |
| After tax, this book alone (losses netted, $3,000 a year) | -1.01% | |
| Volatility (annualized) | +15.12% | |

Trading days simulated: 41.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| KMLM | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | KMLM 100% |
