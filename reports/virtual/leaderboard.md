# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | sb3_superbot | 2026-10-30 | 3 | +2.07% | +1.47% | +0.60% | -1.33% |
| 2 | core_growth | 2026-10-30 | 3 | +1.48% | +1.47% | +0.01% | -1.99% |
| 3 | b1_gold | 2026-10-30 | 3 | +1.28% | +1.47% | -0.19% | -0.80% |
| 4 | sb2_core_gold | 2026-10-30 | 3 | +0.96% | +1.47% | -0.51% | -0.58% |
| 5 | spy_vixtarget | 2026-10-30 | 3 | +0.91% | +1.47% | -0.56% | -1.01% |
| 6 | b1_shy | 2026-10-30 | 3 | +0.88% | +1.47% | -0.59% | -0.98% |
| 7 | spy_carver | 2026-10-30 | 3 | +0.87% | +1.47% | -0.60% | -0.96% |
| 8 | top100_capweight | 2026-10-30 | 3 | +0.74% | +1.47% | -0.72% | -1.31% |
| 9 | ai_tilt_top100 | 2026-10-30 | 3 | +0.74% | +1.47% | -0.72% | -1.31% |
| 10 | core_tranche | 2026-10-30 | 3 | +0.50% | +1.47% | -0.96% | -0.69% |
| 11 | core_portfolio | 2026-10-30 | 3 | +0.46% | +1.47% | -1.01% | -0.67% |
| 12 | fed_b1_control | 2026-11-03 | 1 | +0.43% | +1.65% | -1.22% | +0.00% |
| 13 | fed_dial_b1 | 2026-11-03 | 1 | +0.43% | +1.65% | -1.22% | +0.00% |
| 14 | b1_trend_blend | 2026-10-30 | 3 | +0.42% | +1.47% | -1.05% | -0.64% |
| 15 | etf_trend_sleeve | 2026-10-30 | 3 | -0.03% | +1.47% | -1.49% | -0.36% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_gde | 2026-10-30 | 3 | +3.36% | +1.47% | +1.89% | -1.21% |
| 2 | fwd0_rssb | 2026-10-30 | 3 | +1.20% | +1.47% | -0.26% | -0.91% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 3 | +1.03% | +1.47% | -0.44% | -0.61% |
| 4 | fwd0_sso_ief | 2026-10-30 | 3 | +0.96% | +1.47% | -0.51% | -1.01% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 3 | +0.80% | +1.47% | -0.66% | -0.78% |
| 6 | fwd0_ntsx | 2026-10-30 | 3 | +0.79% | +1.47% | -0.68% | -0.77% |
| 7 | fwd0_rsst | 2026-10-30 | 3 | -0.14% | +1.47% | -1.61% | -1.29% |
| 8 | fwd0_dbmf | 2026-10-30 | 3 | -2.38% | +1.47% | -3.85% | -2.38% |
| 9 | fwd0_kmlm | 2026-10-30 | 3 | -2.98% | +1.47% | -4.44% | -2.98% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
