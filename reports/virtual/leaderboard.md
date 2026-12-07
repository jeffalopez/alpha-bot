# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 4 | +2.19% | -0.66% | +2.85% | -1.88% |
| 2 | ai_tilt_next400 | 2026-11-30 | 4 | +1.00% | -0.66% | +1.66% | -0.08% |
| 3 | next400_capweight | 2026-11-30 | 4 | +0.96% | -0.66% | +1.62% | +0.00% |
| 4 | bench_gem_dual_mom | 2026-11-30 | 4 | +0.41% | -0.66% | +1.07% | -0.44% |
| 5 | bench_qqq_voltarget | 2026-11-30 | 4 | -0.44% | -0.66% | +0.22% | -1.04% |
| 6 | bench_spy_crash_only | 2026-11-30 | 4 | -0.66% | -0.66% | +0.00% | -0.92% |
| 7 | ai_q1_top100 | 2026-11-30 | 4 | -0.66% | -0.66% | +0.00% | -0.66% |
| 8 | ai_tilt_top100_h3 | 2026-11-30 | 4 | -1.62% | -0.66% | -0.96% | -2.03% |
| 9 | etf_trend_sleeve | 2026-10-30 | 24 | -1.80% | -3.66% | +1.85% | -3.81% |
| 10 | core_portfolio | 2026-10-30 | 24 | -2.88% | -3.66% | +0.78% | -5.86% |
| 11 | core_tranche | 2026-10-30 | 24 | -2.88% | -3.66% | +0.78% | -5.65% |
| 12 | b1_trend_blend | 2026-10-30 | 24 | -2.88% | -3.66% | +0.77% | -5.92% |
| 13 | sb2_core_gold | 2026-10-30 | 24 | -3.10% | -3.66% | +0.56% | -7.42% |
| 14 | spy_carver | 2026-10-30 | 24 | -3.47% | -3.66% | +0.19% | -6.83% |
| 15 | b1_gold | 2026-10-30 | 24 | -4.01% | -3.66% | -0.35% | -9.10% |
| 16 | spy_vixtarget | 2026-10-30 | 24 | -4.14% | -3.66% | -0.48% | -9.95% |
| 17 | b1_shy | 2026-10-30 | 24 | -4.17% | -3.66% | -0.52% | -8.04% |
| 18 | fed_b1_control | 2026-11-03 | 22 | -4.46% | -3.48% | -0.98% | -8.05% |
| 19 | top100_capweight | 2026-10-30 | 24 | -5.16% | -3.66% | -1.51% | -10.75% |
| 20 | ai_tilt_top100 | 2026-10-30 | 24 | -5.27% | -3.66% | -1.61% | -10.75% |
| 21 | fed_dial_b1 | 2026-11-03 | 22 | -5.39% | -3.48% | -1.91% | -7.56% |
| 22 | sb3_superbot | 2026-10-30 | 24 | -7.39% | -3.66% | -3.73% | -15.02% |
| 23 | core_growth | 2026-10-30 | 24 | -9.75% | -3.66% | -6.10% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 24 | -1.37% | -3.66% | +2.29% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 24 | -3.34% | -3.66% | +0.32% | -4.29% |
| 3 | fwd0_rsst | 2026-10-30 | 24 | -3.64% | -3.66% | +0.02% | -10.24% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 24 | -3.85% | -3.66% | -0.19% | -9.46% |
| 5 | fwd0_ntsx | 2026-10-30 | 24 | -4.04% | -3.66% | -0.38% | -8.80% |
| 6 | fwd0_rssb | 2026-10-30 | 24 | -4.14% | -3.66% | -0.48% | -10.13% |
| 7 | fwd0_scv_avuv | 2026-10-30 | 24 | -4.25% | -3.66% | -0.59% | -9.49% |
| 8 | fwd0_sso_ief | 2026-10-30 | 24 | -4.86% | -3.66% | -1.20% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 24 | -7.29% | -3.66% | -3.63% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
