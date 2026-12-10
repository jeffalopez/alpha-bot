# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 7 | +1.18% | -1.11% | +2.30% | -5.12% |
| 2 | bench_gem_dual_mom | 2026-11-30 | 7 | +0.64% | -1.11% | +1.76% | -0.48% |
| 3 | next400_capweight | 2026-11-30 | 7 | +0.63% | -1.11% | +1.75% | -0.75% |
| 4 | ai_tilt_next400 | 2026-11-30 | 7 | +0.60% | -1.11% | +1.71% | -0.89% |
| 5 | bench_qqq_voltarget | 2026-11-30 | 7 | -0.46% | -1.11% | +0.65% | -1.65% |
| 6 | bench_spy_crash_only | 2026-11-30 | 7 | -0.93% | -1.11% | +0.18% | -1.50% |
| 7 | ai_q1_top100 | 2026-11-30 | 7 | -1.33% | -1.11% | -0.21% | -1.33% |
| 8 | etf_trend_sleeve | 2026-10-30 | 27 | -1.79% | -4.10% | +2.31% | -3.81% |
| 9 | ai_tilt_top100_h3 | 2026-11-30 | 7 | -2.20% | -1.11% | -1.08% | -3.06% |
| 10 | sb2_core_gold | 2026-10-30 | 27 | -2.84% | -4.10% | +1.26% | -7.42% |
| 11 | core_portfolio | 2026-10-30 | 27 | -2.96% | -4.10% | +1.13% | -5.86% |
| 12 | core_tranche | 2026-10-30 | 27 | -2.97% | -4.10% | +1.13% | -5.65% |
| 13 | b1_trend_blend | 2026-10-30 | 27 | -2.97% | -4.10% | +1.12% | -5.92% |
| 14 | spy_carver | 2026-10-30 | 27 | -3.61% | -4.10% | +0.49% | -6.83% |
| 15 | b1_gold | 2026-10-30 | 27 | -3.84% | -4.10% | +0.26% | -9.10% |
| 16 | b1_shy | 2026-10-30 | 27 | -4.37% | -4.10% | -0.27% | -8.04% |
| 17 | spy_vixtarget | 2026-10-30 | 27 | -4.57% | -4.10% | -0.47% | -9.95% |
| 18 | fed_b1_control | 2026-11-03 | 25 | -4.67% | -3.92% | -0.74% | -8.05% |
| 19 | fed_dial_b1 | 2026-11-03 | 25 | -5.52% | -3.92% | -1.60% | -7.56% |
| 20 | top100_capweight | 2026-10-30 | 27 | -5.71% | -4.10% | -1.61% | -10.75% |
| 21 | ai_tilt_top100 | 2026-10-30 | 27 | -5.86% | -4.10% | -1.76% | -10.75% |
| 22 | sb3_superbot | 2026-10-30 | 27 | -7.03% | -4.10% | -2.93% | -15.02% |
| 23 | core_growth | 2026-10-30 | 27 | -9.95% | -4.10% | -5.85% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 27 | -2.38% | -4.10% | +1.72% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 27 | -3.96% | -4.10% | +0.14% | -4.29% |
| 3 | fwd0_rssb | 2026-10-30 | 27 | -4.10% | -4.10% | -0.01% | -10.13% |
| 4 | fwd0_ntsx | 2026-10-30 | 27 | -4.31% | -4.10% | -0.21% | -8.80% |
| 5 | fwd0_scv_ijs | 2026-10-30 | 27 | -4.46% | -4.10% | -0.37% | -9.46% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 27 | -4.81% | -4.10% | -0.71% | -9.49% |
| 7 | fwd0_rsst | 2026-10-30 | 27 | -5.11% | -4.10% | -1.01% | -10.24% |
| 8 | fwd0_sso_ief | 2026-10-30 | 27 | -5.14% | -4.10% | -1.04% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 27 | -6.68% | -4.10% | -2.58% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
