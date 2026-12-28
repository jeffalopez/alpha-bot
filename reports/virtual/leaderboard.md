# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 18 | +5.57% | +1.33% | +4.24% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 18 | +1.39% | +1.33% | +0.06% | -2.65% |
| 3 | bench_spy_crash_only | 2026-11-30 | 18 | +1.15% | +1.33% | -0.18% | -4.77% |
| 4 | ai_tilt_next400 | 2026-11-30 | 18 | +1.06% | +1.33% | -0.26% | -4.22% |
| 5 | ai_tilt_top100_h3 | 2026-11-30 | 18 | +1.03% | +1.33% | -0.29% | -7.25% |
| 6 | next400_capweight | 2026-11-30 | 18 | +0.96% | +1.33% | -0.36% | -4.03% |
| 7 | ai_q1_top100 | 2026-11-30 | 18 | +0.44% | +1.33% | -0.89% | -5.55% |
| 8 | bench_gem_dual_mom | 2026-11-30 | 18 | +0.10% | +1.33% | -1.23% | -5.58% |
| 9 | etf_trend_sleeve | 2026-10-30 | 38 | -1.85% | -1.73% | -0.12% | -3.81% |
| 10 | b1_trend_blend | 2026-10-30 | 38 | -2.20% | -1.73% | -0.47% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 38 | -2.37% | -1.73% | -0.64% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 38 | -2.54% | -1.73% | -0.81% | -5.65% |
| 13 | top100_capweight | 2026-10-30 | 38 | -2.55% | -1.73% | -0.82% | -10.80% |
| 14 | spy_vixtarget | 2026-10-30 | 38 | -2.72% | -1.73% | -0.99% | -9.95% |
| 15 | b1_shy | 2026-10-30 | 38 | -2.77% | -1.73% | -1.04% | -8.04% |
| 16 | ai_tilt_top100 | 2026-10-30 | 38 | -2.87% | -1.73% | -1.14% | -11.09% |
| 17 | fed_b1_control | 2026-11-03 | 36 | -3.06% | -1.55% | -1.50% | -8.05% |
| 18 | spy_carver | 2026-10-30 | 38 | -3.36% | -1.73% | -1.63% | -6.83% |
| 19 | sb2_core_gold | 2026-10-30 | 38 | -3.54% | -1.73% | -1.81% | -7.42% |
| 20 | b1_gold | 2026-10-30 | 38 | -3.70% | -1.73% | -1.97% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 36 | -4.01% | -1.55% | -2.45% | -7.80% |
| 22 | sb3_superbot | 2026-10-30 | 38 | -8.74% | -1.73% | -7.01% | -15.02% |
| 23 | core_growth | 2026-10-30 | 38 | -9.08% | -1.73% | -7.35% | -16.00% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 26 | fwd_mf_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 27 | fwd_tlh_spy | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_rsst | 2026-10-30 | 38 | -0.76% | -1.73% | +0.97% | -10.24% |
| 2 | fwd0_dbmf | 2026-10-30 | 38 | -1.12% | -1.73% | +0.61% | -3.64% |
| 3 | fwd0_ntsx | 2026-10-30 | 38 | -2.00% | -1.73% | -0.27% | -8.79% |
| 4 | fwd0_kmlm | 2026-10-30 | 38 | -2.64% | -1.73% | -0.91% | -4.79% |
| 5 | fwd0_sso_ief | 2026-10-30 | 38 | -3.25% | -1.73% | -1.52% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 38 | -3.29% | -1.73% | -1.56% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 38 | -3.48% | -1.73% | -1.75% | -10.13% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 38 | -3.71% | -1.73% | -1.98% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 38 | -9.33% | -1.73% | -7.60% | -20.26% |
| 10 | fwd_tlh_spy_plain | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
