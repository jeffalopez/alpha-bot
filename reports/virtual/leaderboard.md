# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 19 | -2.12% | -3.63% | +1.51% | -3.81% |
| 2 | core_tranche | 2026-10-30 | 19 | -3.00% | -3.63% | +0.63% | -5.65% |
| 3 | core_portfolio | 2026-10-30 | 19 | -3.05% | -3.63% | +0.58% | -5.86% |
| 4 | b1_trend_blend | 2026-10-30 | 19 | -3.07% | -3.63% | +0.55% | -5.92% |
| 5 | spy_carver | 2026-10-30 | 19 | -3.50% | -3.63% | +0.12% | -6.83% |
| 6 | sb2_core_gold | 2026-10-30 | 19 | -3.94% | -3.63% | -0.32% | -7.42% |
| 7 | b1_shy | 2026-10-30 | 19 | -4.08% | -3.63% | -0.46% | -8.04% |
| 8 | spy_vixtarget | 2026-10-30 | 19 | -4.11% | -3.63% | -0.48% | -9.95% |
| 9 | fed_b1_control | 2026-11-03 | 17 | -4.48% | -3.45% | -1.03% | -8.05% |
| 10 | b1_gold | 2026-10-30 | 19 | -4.74% | -3.63% | -1.12% | -9.10% |
| 11 | top100_capweight | 2026-10-30 | 19 | -4.92% | -3.63% | -1.29% | -10.75% |
| 12 | ai_tilt_top100 | 2026-10-30 | 19 | -4.92% | -3.63% | -1.29% | -10.75% |
| 13 | fed_dial_b1 | 2026-11-03 | 17 | -5.43% | -3.45% | -1.98% | -7.56% |
| 14 | sb3_superbot | 2026-10-30 | 19 | -8.58% | -3.63% | -4.95% | -15.02% |
| 15 | core_growth | 2026-10-30 | 19 | -9.99% | -3.63% | -6.36% | -16.01% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 21 | bench_qqq_voltarget | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 22 | bench_spy_crash_only | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 23 | bench_gem_dual_mom | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 19 | -1.86% | -3.63% | +1.77% | -3.64% |
| 2 | fwd0_scv_ijs | 2026-10-30 | 19 | -3.56% | -3.63% | +0.06% | -9.46% |
| 3 | fwd0_kmlm | 2026-10-30 | 19 | -3.63% | -3.63% | -0.01% | -4.29% |
| 4 | fwd0_ntsx | 2026-10-30 | 19 | -3.82% | -3.63% | -0.19% | -8.80% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 19 | -3.90% | -3.63% | -0.28% | -9.49% |
| 6 | fwd0_rssb | 2026-10-30 | 19 | -4.15% | -3.63% | -0.53% | -10.13% |
| 7 | fwd0_sso_ief | 2026-10-30 | 19 | -4.45% | -3.63% | -0.83% | -9.74% |
| 8 | fwd0_rsst | 2026-10-30 | 19 | -4.79% | -3.63% | -1.16% | -10.24% |
| 9 | fwd0_gde | 2026-10-30 | 19 | -10.17% | -3.63% | -6.54% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
