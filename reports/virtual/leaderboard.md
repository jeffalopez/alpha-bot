# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 1 | +1.11% | +0.84% | +0.27% | +0.00% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 1 | +0.47% | +0.84% | -0.37% | +0.00% |
| 3 | ai_tilt_top100_h3 | 2026-11-30 | 1 | +0.41% | +0.84% | -0.43% | +0.00% |
| 4 | ai_tilt_next400 | 2026-11-30 | 1 | +0.38% | +0.84% | -0.45% | +0.00% |
| 5 | next400_capweight | 2026-11-30 | 1 | +0.33% | +0.84% | -0.50% | +0.00% |
| 6 | bench_spy_crash_only | 2026-11-30 | 1 | +0.25% | +0.84% | -0.59% | +0.00% |
| 7 | bench_gem_dual_mom | 2026-11-30 | 1 | -0.14% | +0.84% | -0.98% | -0.14% |
| 8 | ai_q1_top100 | 2026-11-30 | 1 | -0.19% | +0.84% | -1.02% | -0.19% |
| 9 | etf_trend_sleeve | 2026-10-30 | 21 | -1.75% | -2.21% | +0.45% | -3.81% |
| 10 | core_tranche | 2026-10-30 | 21 | -2.51% | -2.21% | -0.31% | -5.65% |
| 11 | b1_trend_blend | 2026-10-30 | 21 | -2.52% | -2.21% | -0.32% | -5.92% |
| 12 | core_portfolio | 2026-10-30 | 21 | -2.53% | -2.21% | -0.32% | -5.86% |
| 13 | spy_vixtarget | 2026-10-30 | 21 | -2.71% | -2.21% | -0.50% | -9.95% |
| 14 | spy_carver | 2026-10-30 | 21 | -2.98% | -2.21% | -0.77% | -6.83% |
| 15 | top100_capweight | 2026-10-30 | 21 | -3.19% | -2.21% | -0.99% | -10.75% |
| 16 | ai_tilt_top100 | 2026-10-30 | 21 | -3.25% | -2.21% | -1.04% | -10.75% |
| 17 | b1_shy | 2026-10-30 | 21 | -3.51% | -2.21% | -1.30% | -8.04% |
| 18 | sb2_core_gold | 2026-10-30 | 21 | -3.74% | -2.21% | -1.53% | -7.42% |
| 19 | fed_b1_control | 2026-11-03 | 19 | -3.76% | -2.03% | -1.73% | -8.05% |
| 20 | b1_gold | 2026-10-30 | 21 | -4.39% | -2.21% | -2.18% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 19 | -4.94% | -2.03% | -2.92% | -7.56% |
| 22 | sb3_superbot | 2026-10-30 | 21 | -8.45% | -2.21% | -6.24% | -15.02% |
| 23 | core_growth | 2026-10-30 | 21 | -9.05% | -2.21% | -6.85% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 21 | -0.33% | -2.21% | +1.88% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 21 | -1.59% | -2.21% | +0.61% | -4.29% |
| 3 | fwd0_rsst | 2026-10-30 | 21 | -2.02% | -2.21% | +0.19% | -10.24% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 21 | -2.68% | -2.21% | -0.47% | -9.46% |
| 5 | fwd0_ntsx | 2026-10-30 | 21 | -2.86% | -2.21% | -0.66% | -8.80% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 21 | -2.96% | -2.21% | -0.76% | -9.49% |
| 7 | fwd0_sso_ief | 2026-10-30 | 21 | -3.59% | -2.21% | -1.39% | -9.74% |
| 8 | fwd0_rssb | 2026-10-30 | 21 | -3.64% | -2.21% | -1.44% | -10.13% |
| 9 | fwd0_gde | 2026-10-30 | 21 | -10.14% | -2.21% | -7.93% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
