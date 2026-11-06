# Virtual forward test: etf_trend_sleeve (`etf_trend_sleeve`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-05; last decision close 2026-11-05

| | Strategy | SPY |
|---|---:|---:|
| Return since start | -1.21% | -3.01% |
| Worst drop from a high | -1.21% | -4.41% |
| Volatility (annualized) | +10.24% | |

Trading days simulated: 4.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| BIL | 55.6% |
| SPY | 17.5% |
| EFA | 16.5% |
| DBC | 10.5% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | BIL 56%, SPY 17%, EFA 16%, DBC 10% |
