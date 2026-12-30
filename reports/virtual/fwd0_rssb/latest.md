# Virtual forward test: fwd0_rssb (`fixed_weights`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"rebalance": "never", "weights": {"RSSB": 1.0}}` · symbols RSSB
- Data through 2026-12-29; last decision close 2026-12-29

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.16% | -2.26% |
| Worst drop from a high | -10.12% | -10.20% |
| After tax, if sold at the last close | -2.47% | -1.34% |
| After tax, this book alone (losses netted, $3,000 a year) | -2.94% | |
| Volatility (annualized) | +22.52% | |

Trading days simulated: 40.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| RSSB | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | RSSB 100% |
