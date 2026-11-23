# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 15 | -3.81% | -8.72% | +4.91% | -3.81% |
| 2 | core_tranche | 2026-10-30 | 15 | -5.18% | -8.72% | +3.54% | -5.65% |
| 3 | core_portfolio | 2026-10-30 | 15 | -5.42% | -8.72% | +3.30% | -5.86% |
| 4 | b1_trend_blend | 2026-10-30 | 15 | -5.53% | -8.72% | +3.19% | -5.92% |
| 5 | spy_carver | 2026-10-30 | 15 | -6.02% | -8.72% | +2.70% | -6.83% |
| 6 | sb2_core_gold | 2026-10-30 | 15 | -6.53% | -8.72% | +2.19% | -7.42% |
| 7 | fed_dial_b1 | 2026-11-03 | 13 | -7.17% | -8.56% | +1.39% | -7.56% |
| 8 | b1_shy | 2026-10-30 | 15 | -7.23% | -8.72% | +1.49% | -8.04% |
| 9 | fed_b1_control | 2026-11-03 | 13 | -7.66% | -8.56% | +0.90% | -8.05% |
| 10 | b1_gold | 2026-10-30 | 15 | -7.94% | -8.72% | +0.78% | -9.10% |
| 11 | spy_vixtarget | 2026-10-30 | 15 | -9.13% | -8.72% | -0.41% | -9.95% |
| 12 | top100_capweight | 2026-10-30 | 15 | -10.09% | -8.72% | -1.37% | -10.75% |
| 13 | ai_tilt_top100 | 2026-10-30 | 15 | -10.09% | -8.72% | -1.37% | -10.75% |
| 14 | sb3_superbot | 2026-10-30 | 15 | -13.27% | -8.72% | -4.54% | -15.02% |
| 15 | core_growth | 2026-10-30 | 15 | -14.76% | -8.72% | -6.04% | -16.01% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 15 | -2.51% | -8.72% | +6.22% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 15 | -3.73% | -8.72% | +4.99% | -4.29% |
| 3 | fwd0_ntsx | 2026-10-30 | 15 | -8.08% | -8.72% | +0.65% | -8.80% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 15 | -8.53% | -8.72% | +0.19% | -9.46% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 15 | -8.76% | -8.72% | -0.04% | -9.49% |
| 6 | fwd0_sso_ief | 2026-10-30 | 15 | -8.88% | -8.72% | -0.15% | -9.74% |
| 7 | fwd0_rssb | 2026-10-30 | 15 | -9.05% | -8.72% | -0.33% | -10.13% |
| 8 | fwd0_rsst | 2026-10-30 | 15 | -9.99% | -8.72% | -1.27% | -10.24% |
| 9 | fwd0_gde | 2026-10-30 | 15 | -17.33% | -8.72% | -8.61% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
