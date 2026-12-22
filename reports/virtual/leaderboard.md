# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 15 | +5.04% | +0.13% | +4.91% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 15 | +1.14% | +0.13% | +1.02% | -2.65% |
| 3 | ai_tilt_next400 | 2026-11-30 | 15 | +0.17% | +0.13% | +0.05% | -4.22% |
| 4 | bench_spy_crash_only | 2026-11-30 | 15 | +0.14% | +0.13% | +0.01% | -4.77% |
| 5 | next400_capweight | 2026-11-30 | 15 | +0.01% | +0.13% | -0.12% | -4.03% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 15 | -0.01% | +0.13% | -0.14% | -7.25% |
| 7 | ai_q1_top100 | 2026-11-30 | 15 | -1.11% | +0.13% | -1.24% | -5.55% |
| 8 | etf_trend_sleeve | 2026-10-30 | 35 | -1.85% | -2.89% | +1.04% | -3.81% |
| 9 | bench_gem_dual_mom | 2026-11-30 | 15 | -1.86% | +0.13% | -1.99% | -5.58% |
| 10 | b1_trend_blend | 2026-10-30 | 35 | -2.59% | -2.89% | +0.30% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 35 | -2.72% | -2.89% | +0.17% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 35 | -2.91% | -2.89% | -0.02% | -5.65% |
| 13 | top100_capweight | 2026-10-30 | 35 | -3.56% | -2.89% | -0.67% | -10.80% |
| 14 | b1_shy | 2026-10-30 | 35 | -3.56% | -2.89% | -0.67% | -8.04% |
| 15 | spy_carver | 2026-10-30 | 35 | -3.70% | -2.89% | -0.81% | -6.83% |
| 16 | spy_vixtarget | 2026-10-30 | 35 | -3.75% | -2.89% | -0.86% | -9.95% |
| 17 | fed_b1_control | 2026-11-03 | 33 | -3.83% | -2.72% | -1.12% | -8.05% |
| 18 | ai_tilt_top100 | 2026-10-30 | 35 | -3.87% | -2.89% | -0.98% | -11.09% |
| 19 | sb2_core_gold | 2026-10-30 | 35 | -3.88% | -2.89% | -0.99% | -7.42% |
| 20 | b1_gold | 2026-10-30 | 35 | -4.38% | -2.89% | -1.49% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 33 | -4.63% | -2.72% | -1.91% | -7.80% |
| 22 | sb3_superbot | 2026-10-30 | 35 | -9.24% | -2.89% | -6.35% | -15.02% |
| 23 | core_growth | 2026-10-30 | 35 | -9.63% | -2.89% | -6.74% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 35 | -0.85% | -2.89% | +2.04% | -3.64% |
| 2 | fwd0_rsst | 2026-10-30 | 35 | -1.79% | -2.89% | +1.11% | -10.24% |
| 3 | fwd0_kmlm | 2026-10-30 | 35 | -1.85% | -2.89% | +1.04% | -4.79% |
| 4 | fwd0_ntsx | 2026-10-30 | 35 | -3.21% | -2.89% | -0.32% | -8.80% |
| 5 | fwd0_sso_ief | 2026-10-30 | 35 | -4.29% | -2.89% | -1.39% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 35 | -4.30% | -2.89% | -1.41% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 35 | -4.50% | -2.89% | -1.61% | -10.13% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 35 | -4.86% | -2.89% | -1.97% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 35 | -10.65% | -2.89% | -7.75% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
