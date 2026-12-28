# Virtual forward test: spy_vixtarget (`spy_vixtarget`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{}` · symbols SPY, BIL · signal inputs VIX
- Data through 2026-12-24; last decision close 2026-12-23
- Waiting for data on 2026-12-24: VIX (catches up next run)

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.72% | -1.73% |
| Worst drop from a high | -9.95% | -10.20% |
| After tax, if sold at the last close | -1.61% | -1.02% |
| Volatility (annualized) | +26.62% | |

Trading days simulated: 38.

## Current target (decided 2026-12-11, filled 2026-12-14)

| Symbol | Weight |
|---|---:|
| SPY | 89.5% |
| BIL | 10.5% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-11 | 2026-12-14 | rebalance_day | SPY 90%, BIL 10% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 100% |
