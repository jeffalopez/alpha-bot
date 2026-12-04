# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 3 | +4.15% | +0.85% | +3.29% | -0.12% |
| 2 | ai_tilt_next400 | 2026-11-30 | 3 | +1.07% | +0.85% | +0.22% | +0.00% |
| 3 | next400_capweight | 2026-11-30 | 3 | +0.94% | +0.85% | +0.09% | +0.00% |
| 4 | bench_gem_dual_mom | 2026-11-30 | 3 | +0.85% | +0.85% | -0.01% | -0.14% |
| 5 | bench_qqq_voltarget | 2026-11-30 | 3 | +0.61% | +0.85% | -0.24% | -0.22% |
| 6 | bench_spy_crash_only | 2026-11-30 | 3 | +0.27% | +0.85% | -0.59% | -0.02% |
| 7 | ai_tilt_top100_h3 | 2026-11-30 | 3 | +0.25% | +0.85% | -0.60% | -0.21% |
| 8 | ai_q1_top100 | 2026-11-30 | 3 | -0.22% | +0.85% | -1.07% | -0.22% |
| 9 | etf_trend_sleeve | 2026-10-30 | 23 | -1.75% | -2.19% | +0.43% | -3.81% |
| 10 | core_tranche | 2026-10-30 | 23 | -2.47% | -2.19% | -0.29% | -5.65% |
| 11 | b1_trend_blend | 2026-10-30 | 23 | -2.51% | -2.19% | -0.32% | -5.92% |
| 12 | core_portfolio | 2026-10-30 | 23 | -2.51% | -2.19% | -0.33% | -5.86% |
| 13 | spy_vixtarget | 2026-10-30 | 23 | -2.69% | -2.19% | -0.50% | -9.95% |
| 14 | spy_carver | 2026-10-30 | 23 | -2.96% | -2.19% | -0.77% | -6.83% |
| 15 | sb2_core_gold | 2026-10-30 | 23 | -3.03% | -2.19% | -0.85% | -7.42% |
| 16 | top100_capweight | 2026-10-30 | 23 | -3.38% | -2.19% | -1.19% | -10.75% |
| 17 | ai_tilt_top100 | 2026-10-30 | 23 | -3.42% | -2.19% | -1.23% | -10.75% |
| 18 | b1_shy | 2026-10-30 | 23 | -3.51% | -2.19% | -1.33% | -8.04% |
| 19 | b1_gold | 2026-10-30 | 23 | -3.68% | -2.19% | -1.49% | -9.10% |
| 20 | fed_b1_control | 2026-11-03 | 21 | -3.74% | -2.01% | -1.73% | -8.05% |
| 21 | fed_dial_b1 | 2026-11-03 | 21 | -4.93% | -2.01% | -2.91% | -7.56% |
| 22 | sb3_superbot | 2026-10-30 | 23 | -7.39% | -2.19% | -5.20% | -15.02% |
| 23 | core_growth | 2026-10-30 | 23 | -9.05% | -2.19% | -6.86% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 23 | -0.60% | -2.19% | +1.59% | -3.64% |
| 2 | fwd0_rsst | 2026-10-30 | 23 | -1.73% | -2.19% | +0.46% | -10.24% |
| 3 | fwd0_kmlm | 2026-10-30 | 23 | -2.32% | -2.19% | -0.13% | -4.29% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 23 | -2.73% | -2.19% | -0.54% | -9.46% |
| 5 | fwd0_ntsx | 2026-10-30 | 23 | -2.91% | -2.19% | -0.73% | -8.80% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 23 | -3.17% | -2.19% | -0.98% | -9.49% |
| 7 | fwd0_rssb | 2026-10-30 | 23 | -3.61% | -2.19% | -1.42% | -10.13% |
| 8 | fwd0_sso_ief | 2026-10-30 | 23 | -3.70% | -2.19% | -1.51% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 23 | -7.58% | -2.19% | -5.39% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
