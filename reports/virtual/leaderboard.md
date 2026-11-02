# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | spy_vixtarget | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 2 | etf_trend_sleeve | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 3 | b1_trend_blend | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 4 | spy_carver | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 5 | core_portfolio | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 6 | core_growth | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 7 | b1_gold | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 8 | sb2_core_gold | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 9 | sb3_superbot | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 10 | b1_shy | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 11 | core_tranche | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 12 | top100_capweight | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 13 | ai_tilt_top100 | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_ntsx | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 2 | fwd0_gde | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 3 | fwd0_rssb | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 4 | fwd0_rsst | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 5 | fwd0_dbmf | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 6 | fwd0_kmlm | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 7 | fwd0_sso_ief | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 8 | fwd0_scv_avuv | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |
| 9 | fwd0_scv_ijs | 2026-10-30 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
