# Virtual forward test: spy_vixtarget (`spy_vixtarget`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{}` · symbols SPY, BIL · signal inputs VIX
- Data through 2026-12-28; last decision close 2026-12-24
- Waiting for data on 2026-12-28: VIX (catches up next run)

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.91% | -1.95% |
| Worst drop from a high | -9.95% | -10.20% |
| After tax, if sold at the last close | -1.72% | -1.15% |
| Volatility (annualized) | +26.27% | |

Trading days simulated: 39.

## Current target (decided 2026-12-24, filled 2026-12-28)

| Symbol | Weight |
|---|---:|
| SPY | 100.0% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-12-24 | 2026-12-28 | rebalance_day | SPY 100% |
| 2026-12-11 | 2026-12-14 | rebalance_day | SPY 90%, BIL 10% |
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 100% |
