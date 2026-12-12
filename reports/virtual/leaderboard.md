# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | bench_qqq_voltarget | 2026-11-30 | 9 | -1.22% | -3.77% | +2.55% | -2.32% |
| 2 | next400_capweight | 2026-11-30 | 9 | -1.64% | -3.77% | +2.13% | -2.57% |
| 3 | ai_tilt_next400 | 2026-11-30 | 9 | -1.72% | -3.77% | +2.05% | -2.76% |
| 4 | etf_trend_sleeve | 2026-10-30 | 29 | -2.14% | -6.67% | +4.53% | -3.81% |
| 5 | bench_gem_dual_mom | 2026-11-30 | 9 | -2.65% | -3.77% | +1.12% | -3.47% |
| 6 | ai_q5_top100 | 2026-11-30 | 9 | -2.73% | -3.77% | +1.04% | -7.12% |
| 7 | bench_spy_crash_only | 2026-11-30 | 9 | -2.81% | -3.77% | +0.96% | -3.26% |
| 8 | ai_q1_top100 | 2026-11-30 | 9 | -3.27% | -3.77% | +0.50% | -3.65% |
| 9 | core_portfolio | 2026-10-30 | 29 | -3.81% | -6.67% | +2.86% | -5.86% |
| 10 | b1_trend_blend | 2026-10-30 | 29 | -3.87% | -6.67% | +2.80% | -5.92% |
| 11 | core_tranche | 2026-10-30 | 29 | -3.92% | -6.67% | +2.76% | -5.65% |
| 12 | sb2_core_gold | 2026-10-30 | 29 | -4.19% | -6.67% | +2.49% | -7.42% |
| 13 | spy_carver | 2026-10-30 | 29 | -4.52% | -6.67% | +2.16% | -6.83% |
| 14 | ai_tilt_top100_h3 | 2026-11-30 | 9 | -4.58% | -3.77% | -0.81% | -5.41% |
| 15 | b1_gold | 2026-10-30 | 29 | -5.67% | -6.67% | +1.01% | -9.10% |
| 16 | b1_shy | 2026-10-30 | 29 | -5.77% | -6.67% | +0.90% | -8.04% |
| 17 | fed_b1_control | 2026-11-03 | 27 | -6.11% | -6.50% | +0.39% | -8.05% |
| 18 | fed_dial_b1 | 2026-11-03 | 27 | -6.35% | -6.50% | +0.15% | -7.56% |
| 19 | spy_vixtarget | 2026-10-30 | 29 | -7.11% | -6.67% | -0.44% | -9.95% |
| 20 | top100_capweight | 2026-10-30 | 29 | -7.95% | -6.67% | -1.28% | -10.75% |
| 21 | ai_tilt_top100 | 2026-10-30 | 29 | -8.19% | -6.67% | -1.52% | -10.75% |
| 22 | sb3_superbot | 2026-10-30 | 29 | -9.37% | -6.67% | -2.70% | -15.02% |
| 23 | core_growth | 2026-10-30 | 29 | -11.51% | -6.67% | -4.84% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 29 | -2.20% | -6.67% | +4.47% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 29 | -4.78% | -6.67% | +1.89% | -4.78% |
| 3 | fwd0_ntsx | 2026-10-30 | 29 | -6.10% | -6.67% | +0.57% | -8.80% |
| 4 | fwd0_rssb | 2026-10-30 | 29 | -6.54% | -6.67% | +0.13% | -10.13% |
| 5 | fwd0_rsst | 2026-10-30 | 29 | -7.05% | -6.67% | -0.38% | -10.24% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 29 | -7.20% | -6.67% | -0.52% | -9.46% |
| 7 | fwd0_sso_ief | 2026-10-30 | 29 | -7.33% | -6.67% | -0.66% | -9.74% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 29 | -7.68% | -6.67% | -1.01% | -9.49% |
| 9 | fwd0_gde | 2026-10-30 | 29 | -11.71% | -6.67% | -5.04% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
