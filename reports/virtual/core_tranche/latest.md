# Virtual forward test: core_tranche (`core_tranche`)

- Started at the close of **2026-10-30** with $100,000 of virtual cash; fills at the next open with 5 bps slippage; no broker account.
- Params: `{"cash_symbol": "BIL"}` · symbols SPY, EFA, IEF, TLT, GLD, DBC, BIL
- Data through 2026-11-04; last decision close 2026-11-04

| | Strategy | SPY |
|---|---:|---:|
| Return since start | +0.50% | +1.47% |
| Worst drop from a high | -0.69% | -0.48% |
| Volatility (annualized) | +13.79% | |

Trading days simulated: 3.

## Current target (decided 2026-10-30, filled 2026-11-02)

| Symbol | Weight |
|---|---:|
| SPY | 62.8% |
| BIL | 27.1% |
| EFA | 6.3% |
| DBC | 3.9% |

## Recent trades

| Decision | Fill | Reason | Weights |
|---|---|---|---|
| 2026-10-30 | 2026-11-02 | bootstrap | SPY 63%, BIL 27%, EFA 6%, DBC 4% |
