# Virtual forward test: b1_gold (`b1_gold`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, GLD, BIL
- Data through 2026-12-09; last decision close 2026-12-09

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -3.84% | -4.10% |
| Worst drop from a high | -9.10% | -10.04% |
| Volatility (annualized) | +20.73% | |

Trading days simulated: 27.

## Current target (decided 2026-12-08, filled 2026-12-09)

| Symbol | Weight |
|---|---:|
| SPY | 47.9% |
| BIL | 31.4% |
| GLD | 20.7% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-08 | 2026-12-09 | rebalance_day | SPY 48%, BIL 31%, GLD 21% |
| 2026-11-30 | 2026-12-01 | rebalance_day | SPY 40%, BIL 40%, GLD 20% |
| 2026-11-23 | 2026-11-24 | rebalance_day | SPY 40%, BIL 40%, GLD 20% |
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 55%, BIL 24%, GLD 20% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 63%, GLD 21%, BIL 16% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 77%, GLD 20%, BIL 3% |
