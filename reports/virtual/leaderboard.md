# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Strategy | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | spy_vixtarget | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 2 | etf_trend_sleeve | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `b1_gold`: not implemented: no registered strategy of that name
- `quality_core`: needs live EDGAR fundamentals (the live fundamentals provider isn't built)
- `stmom_top500_long`: needs live point-in-time share counts (the live fundamentals provider isn't built)
