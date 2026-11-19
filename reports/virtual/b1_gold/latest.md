# Virtual forward test: b1_gold (`b1_gold`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, GLD, BIL
- Data through 2026-11-18; last decision close 2026-11-18

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -4.01% | -3.38% |
| Worst drop from a high | -5.22% | -4.77% |
| Volatility (annualized) | +21.31% | |

Trading days simulated: 13.

## Current target (decided 2026-11-17, filled 2026-11-18)

| Symbol | Weight |
|---|---:|
| SPY | 55.3% |
| BIL | 24.4% |
| GLD | 20.3% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-17 | 2026-11-18 | rebalance_day | SPY 55%, BIL 24%, GLD 20% |
| 2026-11-05 | 2026-11-06 | rebalance_day | SPY 63%, GLD 21%, BIL 16% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 77%, GLD 20%, BIL 3% |
