# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 17 | -2.80% | -4.89% | +2.09% | -3.81% |
| 2 | core_tranche | 2026-10-30 | 17 | -3.54% | -4.89% | +1.35% | -5.65% |
| 3 | core_portfolio | 2026-10-30 | 17 | -3.69% | -4.89% | +1.19% | -5.86% |
| 4 | b1_trend_blend | 2026-10-30 | 17 | -3.76% | -4.89% | +1.13% | -5.92% |
| 5 | spy_carver | 2026-10-30 | 17 | -4.00% | -4.89% | +0.89% | -6.83% |
| 6 | b1_shy | 2026-10-30 | 17 | -4.72% | -4.89% | +0.17% | -8.04% |
| 7 | sb2_core_gold | 2026-10-30 | 17 | -4.97% | -4.89% | -0.08% | -7.42% |
| 8 | fed_b1_control | 2026-11-03 | 15 | -5.14% | -4.72% | -0.42% | -8.05% |
| 9 | spy_vixtarget | 2026-10-30 | 17 | -5.35% | -4.89% | -0.46% | -9.95% |
| 10 | b1_gold | 2026-10-30 | 17 | -5.78% | -4.89% | -0.89% | -9.10% |
| 11 | fed_dial_b1 | 2026-11-03 | 15 | -5.89% | -4.72% | -1.17% | -7.56% |
| 12 | top100_capweight | 2026-10-30 | 17 | -5.99% | -4.89% | -1.11% | -10.75% |
| 13 | ai_tilt_top100 | 2026-10-30 | 17 | -5.99% | -4.89% | -1.11% | -10.75% |
| 14 | sb3_superbot | 2026-10-30 | 17 | -10.53% | -4.89% | -5.64% | -15.02% |
| 15 | core_growth | 2026-10-30 | 17 | -11.10% | -4.89% | -6.21% | -16.01% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 17 | -2.11% | -4.89% | +2.78% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 17 | -3.96% | -4.89% | +0.93% | -4.29% |
| 3 | fwd0_ntsx | 2026-10-30 | 17 | -4.89% | -4.89% | -0.00% | -8.80% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 17 | -5.06% | -4.89% | -0.18% | -9.46% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 17 | -5.36% | -4.89% | -0.47% | -9.49% |
| 6 | fwd0_sso_ief | 2026-10-30 | 17 | -5.62% | -4.89% | -0.73% | -9.74% |
| 7 | fwd0_rssb | 2026-10-30 | 17 | -5.64% | -4.89% | -0.75% | -10.13% |
| 8 | fwd0_rsst | 2026-10-30 | 17 | -6.29% | -4.89% | -1.40% | -10.24% |
| 9 | fwd0_gde | 2026-10-30 | 17 | -13.01% | -4.89% | -8.12% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
