# Virtual forward test: b1_gold (`b1_gold`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, GLD, BIL
- Data through 2026-11-13; last decision close 2026-11-13

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.26% | -0.18% |
| Worst drop from a high | -3.20% | -4.41% |
| Volatility (annualized) | +23.55% | |

Trading days simulated: 10.

## Current target (decided 2026-11-05, filled 2026-11-06)

| Symbol | Weight |
|---|---:|
| SPY | 62.7% |
| GLD | 21.4% |
| BIL | 16.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 63%, GLD 21%, BIL 16% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 77%, GLD 20%, BIL 3% |
