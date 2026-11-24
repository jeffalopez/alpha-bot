# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 16 | -2.72% | -4.42% | +1.71% | -3.81% |
| 2 | core_tranche | 2026-10-30 | 16 | -3.34% | -4.42% | +1.08% | -5.65% |
| 3 | core_portfolio | 2026-10-30 | 16 | -3.49% | -4.42% | +0.94% | -5.86% |
| 4 | b1_trend_blend | 2026-10-30 | 16 | -3.51% | -4.42% | +0.91% | -5.92% |
| 5 | spy_carver | 2026-10-30 | 16 | -3.83% | -4.42% | +0.59% | -6.83% |
| 6 | b1_shy | 2026-10-30 | 16 | -4.31% | -4.42% | +0.12% | -8.04% |
| 7 | sb2_core_gold | 2026-10-30 | 16 | -4.39% | -4.42% | +0.03% | -7.42% |
| 8 | fed_b1_control | 2026-11-03 | 14 | -4.73% | -4.25% | -0.48% | -8.05% |
| 9 | spy_vixtarget | 2026-10-30 | 16 | -4.89% | -4.42% | -0.47% | -9.95% |
| 10 | b1_gold | 2026-10-30 | 16 | -5.03% | -4.42% | -0.61% | -9.10% |
| 11 | top100_capweight | 2026-10-30 | 16 | -5.25% | -4.42% | -0.82% | -10.75% |
| 12 | ai_tilt_top100 | 2026-10-30 | 16 | -5.25% | -4.42% | -0.82% | -10.75% |
| 13 | fed_dial_b1 | 2026-11-03 | 14 | -5.74% | -4.25% | -1.49% | -7.56% |
| 14 | sb3_superbot | 2026-10-30 | 16 | -9.71% | -4.42% | -5.28% | -15.02% |
| 15 | core_growth | 2026-10-30 | 16 | -10.78% | -4.42% | -6.36% | -16.01% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 16 | -2.17% | -4.42% | +2.26% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 16 | -4.09% | -4.42% | +0.33% | -4.29% |
| 3 | fwd0_ntsx | 2026-10-30 | 16 | -4.42% | -4.42% | +0.00% | -8.80% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 16 | -4.73% | -4.42% | -0.31% | -9.46% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 16 | -5.11% | -4.42% | -0.69% | -9.49% |
| 6 | fwd0_sso_ief | 2026-10-30 | 16 | -5.19% | -4.42% | -0.76% | -9.74% |
| 7 | fwd0_rssb | 2026-10-30 | 16 | -5.32% | -4.42% | -0.90% | -10.13% |
| 8 | fwd0_rsst | 2026-10-30 | 16 | -5.55% | -4.42% | -1.13% | -10.24% |
| 9 | fwd0_gde | 2026-10-30 | 16 | -11.12% | -4.42% | -6.70% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
