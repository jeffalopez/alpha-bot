# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | next400_capweight | 2026-11-30 | 6 | +0.52% | -1.17% | +1.69% | -0.75% |
| 2 | ai_tilt_next400 | 2026-11-30 | 6 | +0.45% | -1.17% | +1.61% | -0.89% |
| 3 | bench_gem_dual_mom | 2026-11-30 | 6 | +0.40% | -1.17% | +1.56% | -0.48% |
| 4 | ai_q5_top100 | 2026-11-30 | 6 | -0.25% | -1.17% | +0.92% | -5.12% |
| 5 | bench_qqq_voltarget | 2026-11-30 | 6 | -0.71% | -1.17% | +0.46% | -1.65% |
| 6 | bench_spy_crash_only | 2026-11-30 | 6 | -0.96% | -1.17% | +0.20% | -1.50% |
| 7 | ai_q1_top100 | 2026-11-30 | 6 | -1.14% | -1.17% | +0.03% | -1.14% |
| 8 | etf_trend_sleeve | 2026-10-30 | 26 | -1.87% | -4.15% | +2.28% | -3.81% |
| 9 | ai_tilt_top100_h3 | 2026-11-30 | 6 | -2.09% | -1.17% | -0.92% | -3.06% |
| 10 | core_portfolio | 2026-10-30 | 26 | -3.02% | -4.15% | +1.13% | -5.86% |
| 11 | core_tranche | 2026-10-30 | 26 | -3.03% | -4.15% | +1.12% | -5.65% |
| 12 | b1_trend_blend | 2026-10-30 | 26 | -3.03% | -4.15% | +1.12% | -5.92% |
| 13 | sb2_core_gold | 2026-10-30 | 26 | -3.34% | -4.15% | +0.81% | -7.42% |
| 14 | spy_carver | 2026-10-30 | 26 | -3.63% | -4.15% | +0.52% | -6.83% |
| 15 | b1_gold | 2026-10-30 | 26 | -4.32% | -4.15% | -0.17% | -9.10% |
| 16 | b1_shy | 2026-10-30 | 26 | -4.42% | -4.15% | -0.27% | -8.04% |
| 17 | spy_vixtarget | 2026-10-30 | 26 | -4.62% | -4.15% | -0.47% | -9.95% |
| 18 | fed_b1_control | 2026-11-03 | 24 | -4.69% | -3.98% | -0.72% | -8.05% |
| 19 | fed_dial_b1 | 2026-11-03 | 24 | -5.54% | -3.98% | -1.57% | -7.56% |
| 20 | top100_capweight | 2026-10-30 | 26 | -5.59% | -4.15% | -1.44% | -10.75% |
| 21 | ai_tilt_top100 | 2026-10-30 | 26 | -5.78% | -4.15% | -1.63% | -10.75% |
| 22 | sb3_superbot | 2026-10-30 | 26 | -7.87% | -4.15% | -3.72% | -15.02% |
| 23 | core_growth | 2026-10-30 | 26 | -10.03% | -4.15% | -5.88% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 26 | -1.62% | -4.15% | +2.53% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 26 | -3.57% | -4.15% | +0.58% | -4.29% |
| 3 | fwd0_rsst | 2026-10-30 | 26 | -4.52% | -4.15% | -0.37% | -10.24% |
| 4 | fwd0_ntsx | 2026-10-30 | 26 | -4.54% | -4.15% | -0.39% | -8.80% |
| 5 | fwd0_scv_ijs | 2026-10-30 | 26 | -4.61% | -4.15% | -0.46% | -9.46% |
| 6 | fwd0_rssb | 2026-10-30 | 26 | -4.80% | -4.15% | -0.65% | -10.13% |
| 7 | fwd0_scv_avuv | 2026-10-30 | 26 | -4.96% | -4.15% | -0.81% | -9.49% |
| 8 | fwd0_sso_ief | 2026-10-30 | 26 | -5.37% | -4.15% | -1.22% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 26 | -8.30% | -4.15% | -4.15% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
