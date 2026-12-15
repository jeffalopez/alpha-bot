# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | bench_qqq_voltarget | 2026-11-30 | 10 | -1.75% | -4.84% | +3.10% | -2.34% |
| 2 | etf_trend_sleeve | 2026-10-30 | 30 | -2.22% | -7.71% | +5.49% | -3.81% |
| 3 | next400_capweight | 2026-11-30 | 10 | -2.23% | -4.84% | +2.61% | -3.16% |
| 4 | ai_tilt_next400 | 2026-11-30 | 10 | -2.33% | -4.84% | +2.51% | -3.37% |
| 5 | ai_q5_top100 | 2026-11-30 | 10 | -2.73% | -4.84% | +2.11% | -7.12% |
| 6 | bench_gem_dual_mom | 2026-11-30 | 10 | -3.54% | -4.84% | +1.30% | -4.35% |
| 7 | bench_spy_crash_only | 2026-11-30 | 10 | -3.61% | -4.84% | +1.23% | -3.87% |
| 8 | ai_q1_top100 | 2026-11-30 | 10 | -4.09% | -4.84% | +0.75% | -4.09% |
| 9 | core_portfolio | 2026-10-30 | 30 | -4.14% | -7.71% | +3.57% | -5.86% |
| 10 | b1_trend_blend | 2026-10-30 | 30 | -4.22% | -7.71% | +3.50% | -5.92% |
| 11 | core_tranche | 2026-10-30 | 30 | -4.27% | -7.71% | +3.44% | -5.65% |
| 12 | sb2_core_gold | 2026-10-30 | 30 | -4.75% | -7.71% | +2.96% | -7.42% |
| 13 | spy_carver | 2026-10-30 | 30 | -4.89% | -7.71% | +2.83% | -6.83% |
| 14 | ai_tilt_top100_h3 | 2026-11-30 | 10 | -5.71% | -4.84% | -0.87% | -6.10% |
| 15 | b1_shy | 2026-10-30 | 30 | -6.39% | -7.71% | +1.33% | -8.04% |
| 16 | b1_gold | 2026-10-30 | 30 | -6.47% | -7.71% | +1.25% | -9.10% |
| 17 | fed_b1_control | 2026-11-03 | 28 | -6.73% | -7.55% | +0.81% | -8.05% |
| 18 | fed_dial_b1 | 2026-11-03 | 28 | -6.86% | -7.55% | +0.68% | -7.56% |
| 19 | spy_vixtarget | 2026-10-30 | 30 | -8.00% | -7.71% | -0.29% | -9.95% |
| 20 | top100_capweight | 2026-10-30 | 30 | -9.04% | -7.71% | -1.32% | -10.75% |
| 21 | ai_tilt_top100 | 2026-10-30 | 30 | -9.30% | -7.71% | -1.58% | -10.75% |
| 22 | sb3_superbot | 2026-10-30 | 30 | -10.33% | -7.71% | -2.61% | -15.02% |
| 23 | core_growth | 2026-10-30 | 30 | -12.11% | -7.71% | -4.40% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 30 | -2.20% | -7.71% | +5.51% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 30 | -4.00% | -7.71% | +3.72% | -4.78% |
| 3 | fwd0_ntsx | 2026-10-30 | 30 | -6.55% | -7.71% | +1.16% | -8.80% |
| 4 | fwd0_rsst | 2026-10-30 | 30 | -7.11% | -7.71% | +0.60% | -10.24% |
| 5 | fwd0_rssb | 2026-10-30 | 30 | -7.30% | -7.71% | +0.41% | -10.13% |
| 6 | fwd0_sso_ief | 2026-10-30 | 30 | -8.16% | -7.71% | -0.44% | -9.74% |
| 7 | fwd0_scv_ijs | 2026-10-30 | 30 | -8.28% | -7.71% | -0.56% | -9.46% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 30 | -8.78% | -7.71% | -1.07% | -9.51% |
| 9 | fwd0_gde | 2026-10-30 | 30 | -13.73% | -7.71% | -6.02% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
