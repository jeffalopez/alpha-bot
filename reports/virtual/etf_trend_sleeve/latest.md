# Virtual forward test: etf_trend_sleeve (`etf_trend_sleeve`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-12-29; last decision close 2026-12-29

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -2.03% | -2.26% |
| Worst drop from a high | -3.81% | -10.20% |
| After tax, if sold at the last close | -1.34% | -1.34% |
| After tax, this book alone (losses netted, $3,000 a year) | -1.20% | |
| Volatility (annualized) | +6.53% | |

Trading days simulated: 40.

## Current target (decided 2026-11-30, filled 2026-12-01)

| Symbol | Weight |
|---|---:|
| BIL | 87.9% |
| DBC | 12.1% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-11-30 | 2026-12-01 | rebalance_day | BIL 88%, DBC 12% |
| 2026-10-30 | 2026-11-02 | bootstrap | BIL 56%, SPY 17%, EFA 16%, DBC 10% |
