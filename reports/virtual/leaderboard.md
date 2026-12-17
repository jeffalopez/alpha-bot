# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 12 | -0.17% | -5.02% | +4.85% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 12 | -1.30% | -5.02% | +3.71% | -2.65% |
| 3 | etf_trend_sleeve | 2026-10-30 | 32 | -2.16% | -7.88% | +5.72% | -3.81% |
| 4 | ai_tilt_next400 | 2026-11-30 | 12 | -2.53% | -5.02% | +2.49% | -4.22% |
| 5 | next400_capweight | 2026-11-30 | 12 | -2.57% | -5.02% | +2.45% | -4.03% |
| 6 | bench_spy_crash_only | 2026-11-30 | 12 | -3.74% | -5.02% | +1.28% | -4.77% |
| 7 | core_portfolio | 2026-10-30 | 32 | -4.17% | -7.88% | +3.71% | -5.86% |
| 8 | b1_trend_blend | 2026-10-30 | 32 | -4.23% | -7.88% | +3.65% | -5.92% |
| 9 | core_tranche | 2026-10-30 | 32 | -4.32% | -7.88% | +3.57% | -5.65% |
| 10 | ai_q1_top100 | 2026-11-30 | 12 | -4.47% | -5.02% | +0.55% | -5.55% |
| 11 | bench_gem_dual_mom | 2026-11-30 | 12 | -4.78% | -5.02% | +0.24% | -5.58% |
| 12 | sb2_core_gold | 2026-10-30 | 32 | -4.79% | -7.88% | +3.09% | -7.42% |
| 13 | spy_carver | 2026-10-30 | 32 | -5.00% | -7.88% | +2.88% | -6.83% |
| 14 | ai_tilt_top100_h3 | 2026-11-30 | 12 | -5.68% | -5.02% | -0.66% | -7.25% |
| 15 | b1_shy | 2026-10-30 | 32 | -6.46% | -7.88% | +1.42% | -8.04% |
| 16 | b1_gold | 2026-10-30 | 32 | -6.56% | -7.88% | +1.33% | -9.10% |
| 17 | fed_b1_control | 2026-11-03 | 30 | -6.82% | -7.72% | +0.89% | -8.05% |
| 18 | fed_dial_b1 | 2026-11-03 | 30 | -6.93% | -7.72% | +0.78% | -7.79% |
| 19 | spy_vixtarget | 2026-10-30 | 32 | -8.15% | -7.88% | -0.27% | -9.95% |
| 20 | top100_capweight | 2026-10-30 | 32 | -9.00% | -7.88% | -1.12% | -10.80% |
| 21 | ai_tilt_top100 | 2026-10-30 | 32 | -9.30% | -7.88% | -1.41% | -11.09% |
| 22 | sb3_superbot | 2026-10-30 | 32 | -10.51% | -7.88% | -2.63% | -15.02% |
| 23 | core_growth | 2026-10-30 | 32 | -12.19% | -7.88% | -4.30% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 32 | -1.43% | -7.88% | +6.45% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 32 | -2.58% | -7.88% | +5.30% | -4.78% |
| 3 | fwd0_rsst | 2026-10-30 | 32 | -6.40% | -7.88% | +1.48% | -10.24% |
| 4 | fwd0_ntsx | 2026-10-30 | 32 | -6.85% | -7.88% | +1.03% | -8.80% |
| 5 | fwd0_rssb | 2026-10-30 | 32 | -7.60% | -7.88% | +0.29% | -10.13% |
| 6 | fwd0_sso_ief | 2026-10-30 | 32 | -8.48% | -7.88% | -0.59% | -10.02% |
| 7 | fwd0_scv_ijs | 2026-10-30 | 32 | -8.73% | -7.88% | -0.84% | -10.57% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 32 | -9.23% | -7.88% | -1.35% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 32 | -14.02% | -7.88% | -6.14% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
