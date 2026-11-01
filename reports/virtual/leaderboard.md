# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Strategy | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | spy_vixtarget | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 2 | etf_trend_sleeve | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 3 | core_portfolio | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 4 | core_growth | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `b1_gold`: not implemented: no registered strategy of that name
- `quality_core`: virtual runner has no top-500 universe yet (inputs: data/live_inputs.py:live_fundamentals)
- `stmom_top500_long`: virtual runner has no top-500 universe yet (inputs: data/live_inputs.py:live_stmom_inputs)
