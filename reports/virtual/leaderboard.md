# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | spy_vixtarget | 2026-10-30 | 9 | -0.35% | +0.19% | -0.54% | -4.37% |
| 2 | top100_capweight | 2026-10-30 | 9 | -0.47% | +0.19% | -0.66% | -4.80% |
| 3 | ai_tilt_top100 | 2026-10-30 | 9 | -0.47% | +0.19% | -0.66% | -4.80% |
| 4 | etf_trend_sleeve | 2026-10-30 | 9 | -0.59% | +0.19% | -0.77% | -1.24% |
| 5 | b1_trend_blend | 2026-10-30 | 9 | -0.70% | +0.19% | -0.89% | -2.69% |
| 6 | core_portfolio | 2026-10-30 | 9 | -0.82% | +0.19% | -1.01% | -2.83% |
| 7 | core_tranche | 2026-10-30 | 9 | -0.88% | +0.19% | -1.06% | -2.91% |
| 8 | b1_shy | 2026-10-30 | 9 | -0.96% | +0.19% | -1.15% | -4.22% |
| 9 | sb2_core_gold | 2026-10-30 | 9 | -1.05% | +0.19% | -1.24% | -2.18% |
| 10 | b1_gold | 2026-10-30 | 9 | -1.07% | +0.19% | -1.26% | -3.20% |
| 11 | spy_carver | 2026-10-30 | 9 | -1.28% | +0.19% | -1.47% | -4.17% |
| 12 | fed_dial_b1 | 2026-11-03 | 7 | -1.28% | +0.37% | -1.65% | -4.22% |
| 13 | fed_b1_control | 2026-11-03 | 7 | -1.28% | +0.37% | -1.65% | -4.22% |
| 14 | sb3_superbot | 2026-10-30 | 9 | -3.18% | +0.19% | -3.36% | -5.14% |
| 15 | core_growth | 2026-10-30 | 9 | -4.83% | +0.19% | -5.02% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_rsst | 2026-10-30 | 9 | +0.27% | +0.19% | +0.09% | -5.55% |
| 2 | fwd0_dbmf | 2026-10-30 | 9 | +0.17% | +0.19% | -0.02% | -3.64% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 9 | -0.36% | +0.19% | -0.55% | -4.11% |
| 4 | fwd0_scv_avuv | 2026-10-30 | 9 | -0.70% | +0.19% | -0.89% | -4.08% |
| 5 | fwd0_ntsx | 2026-10-30 | 9 | -0.82% | +0.19% | -1.01% | -3.46% |
| 6 | fwd0_kmlm | 2026-10-30 | 9 | -1.13% | +0.19% | -1.32% | -4.29% |
| 7 | fwd0_sso_ief | 2026-10-30 | 9 | -1.28% | +0.19% | -1.46% | -4.22% |
| 8 | fwd0_rssb | 2026-10-30 | 9 | -1.43% | +0.19% | -1.62% | -3.74% |
| 9 | fwd0_gde | 2026-10-30 | 9 | -1.75% | +0.19% | -1.93% | -5.22% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
