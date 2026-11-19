# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 13 | -2.20% | -3.38% | +1.18% | -2.20% |
| 2 | core_tranche | 2026-10-30 | 13 | -2.83% | -3.38% | +0.55% | -3.32% |
| 3 | b1_trend_blend | 2026-10-30 | 13 | -2.89% | -3.38% | +0.49% | -3.29% |
| 4 | core_portfolio | 2026-10-30 | 13 | -2.91% | -3.38% | +0.46% | -3.36% |
| 5 | spy_carver | 2026-10-30 | 13 | -3.36% | -3.38% | +0.02% | -4.19% |
| 6 | sb2_core_gold | 2026-10-30 | 13 | -3.48% | -3.38% | -0.11% | -4.40% |
| 7 | b1_shy | 2026-10-30 | 13 | -3.68% | -3.38% | -0.30% | -4.52% |
| 8 | spy_vixtarget | 2026-10-30 | 13 | -3.86% | -3.38% | -0.49% | -4.73% |
| 9 | b1_gold | 2026-10-30 | 13 | -4.01% | -3.38% | -0.63% | -5.22% |
| 10 | fed_b1_control | 2026-11-03 | 11 | -4.02% | -3.20% | -0.82% | -4.43% |
| 11 | top100_capweight | 2026-10-30 | 13 | -4.22% | -3.38% | -0.85% | -4.93% |
| 12 | ai_tilt_top100 | 2026-10-30 | 13 | -4.22% | -3.38% | -0.85% | -4.93% |
| 13 | fed_dial_b1 | 2026-11-03 | 11 | -4.26% | -3.20% | -1.06% | -4.67% |
| 14 | sb3_superbot | 2026-10-30 | 13 | -7.64% | -3.38% | -4.26% | -9.51% |
| 15 | core_growth | 2026-10-30 | 13 | -9.41% | -3.38% | -6.04% | -10.73% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 13 | -1.15% | -3.38% | +2.22% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 13 | -2.71% | -3.38% | +0.66% | -4.29% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 13 | -3.50% | -3.38% | -0.12% | -4.48% |
| 4 | fwd0_scv_avuv | 2026-10-30 | 13 | -3.82% | -3.38% | -0.44% | -4.59% |
| 5 | fwd0_ntsx | 2026-10-30 | 13 | -3.86% | -3.38% | -0.49% | -4.62% |
| 6 | fwd0_rsst | 2026-10-30 | 13 | -4.05% | -3.38% | -0.67% | -5.55% |
| 7 | fwd0_sso_ief | 2026-10-30 | 13 | -4.51% | -3.38% | -1.13% | -5.42% |
| 8 | fwd0_rssb | 2026-10-30 | 13 | -4.96% | -3.38% | -1.58% | -6.09% |
| 9 | fwd0_gde | 2026-10-30 | 13 | -8.36% | -3.38% | -4.98% | -11.60% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
