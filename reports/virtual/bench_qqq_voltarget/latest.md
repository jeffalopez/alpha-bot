# Virtual forward test: bench_qqq_voltarget (`qqq_voltarget`)

- Started at the close of **2026-11-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols QQQ, BIL
- Data through 2026-12-21; last decision close 2026-12-21

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +1.14% | +0.13% |
| Worst drop from a high | -2.65% | -6.85% |
| Volatility (annualized) | +12.17% | |

Trading days simulated: 15.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| BIL | 59.8% |
| QQQ | 40.2% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | bootstrap | BIL 60%, QQQ 40% |
