# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 14 | +5.08% | -0.43% | +5.51% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 14 | +1.06% | -0.43% | +1.49% | -2.65% |
| 3 | ai_tilt_next400 | 2026-11-30 | 14 | -0.20% | -0.43% | +0.23% | -4.22% |
| 4 | bench_spy_crash_only | 2026-11-30 | 14 | -0.28% | -0.43% | +0.15% | -4.77% |
| 5 | next400_capweight | 2026-11-30 | 14 | -0.36% | -0.43% | +0.07% | -4.03% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 14 | -0.78% | -0.43% | -0.35% | -7.25% |
| 7 | ai_q1_top100 | 2026-11-30 | 14 | -1.48% | -0.43% | -1.05% | -5.55% |
| 8 | etf_trend_sleeve | 2026-10-30 | 34 | -1.91% | -3.43% | +1.52% | -3.81% |
| 9 | b1_trend_blend | 2026-10-30 | 34 | -2.78% | -3.43% | +0.65% | -5.92% |
| 10 | bench_gem_dual_mom | 2026-11-30 | 14 | -2.82% | -0.43% | -2.39% | -5.58% |
| 11 | core_portfolio | 2026-10-30 | 34 | -2.89% | -3.43% | +0.55% | -5.86% |
| 12 | core_tranche | 2026-10-30 | 34 | -3.07% | -3.43% | +0.37% | -5.65% |
| 13 | spy_carver | 2026-10-30 | 34 | -3.84% | -3.43% | -0.41% | -6.83% |
| 14 | sb2_core_gold | 2026-10-30 | 34 | -3.86% | -3.43% | -0.42% | -7.42% |
| 15 | b1_shy | 2026-10-30 | 34 | -3.86% | -3.43% | -0.42% | -8.04% |
| 16 | fed_b1_control | 2026-11-03 | 32 | -4.16% | -3.26% | -0.90% | -8.05% |
| 17 | spy_vixtarget | 2026-10-30 | 34 | -4.23% | -3.43% | -0.79% | -9.95% |
| 18 | top100_capweight | 2026-10-30 | 34 | -4.31% | -3.43% | -0.88% | -10.80% |
| 19 | b1_gold | 2026-10-30 | 34 | -4.49% | -3.43% | -1.05% | -9.10% |
| 20 | ai_tilt_top100 | 2026-10-30 | 34 | -4.58% | -3.43% | -1.15% | -11.09% |
| 21 | fed_dial_b1 | 2026-11-03 | 32 | -4.87% | -3.26% | -1.61% | -7.79% |
| 22 | sb3_superbot | 2026-10-30 | 34 | -9.18% | -3.43% | -5.75% | -15.02% |
| 23 | core_growth | 2026-10-30 | 34 | -9.94% | -3.43% | -6.50% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 34 | -0.76% | -3.43% | +2.68% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 34 | -1.86% | -3.43% | +1.58% | -4.78% |
| 3 | fwd0_rsst | 2026-10-30 | 34 | -1.90% | -3.43% | +1.53% | -10.24% |
| 4 | fwd0_ntsx | 2026-10-30 | 34 | -3.28% | -3.43% | +0.15% | -8.80% |
| 5 | fwd0_sso_ief | 2026-10-30 | 34 | -4.71% | -3.43% | -1.28% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 34 | -4.76% | -3.43% | -1.32% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 34 | -5.06% | -3.43% | -1.62% | -10.13% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 34 | -5.33% | -3.43% | -1.90% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 34 | -10.02% | -3.43% | -6.58% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
