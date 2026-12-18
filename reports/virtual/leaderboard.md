# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 13 | +4.24% | -1.88% | +6.12% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 13 | +0.41% | -1.88% | +2.29% | -2.65% |
| 3 | ai_tilt_next400 | 2026-11-30 | 13 | -1.13% | -1.88% | +0.75% | -4.22% |
| 4 | next400_capweight | 2026-11-30 | 13 | -1.28% | -1.88% | +0.60% | -4.03% |
| 5 | bench_spy_crash_only | 2026-11-30 | 13 | -1.38% | -1.88% | +0.50% | -4.77% |
| 6 | etf_trend_sleeve | 2026-10-30 | 33 | -1.93% | -4.84% | +2.91% | -3.81% |
| 7 | ai_tilt_top100_h3 | 2026-11-30 | 13 | -2.27% | -1.88% | -0.39% | -7.25% |
| 8 | ai_q1_top100 | 2026-11-30 | 13 | -2.45% | -1.88% | -0.57% | -5.55% |
| 9 | bench_gem_dual_mom | 2026-11-30 | 13 | -3.13% | -1.88% | -1.25% | -5.58% |
| 10 | b1_trend_blend | 2026-10-30 | 33 | -3.22% | -4.84% | +1.62% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 33 | -3.28% | -4.84% | +1.56% | -5.86% |
| 12 | core_tranche | 2026-10-30 | 33 | -3.45% | -4.84% | +1.39% | -5.65% |
| 13 | sb2_core_gold | 2026-10-30 | 33 | -3.86% | -4.84% | +0.98% | -7.42% |
| 14 | spy_carver | 2026-10-30 | 33 | -4.22% | -4.84% | +0.62% | -6.83% |
| 15 | b1_shy | 2026-10-30 | 33 | -4.71% | -4.84% | +0.13% | -8.04% |
| 16 | b1_gold | 2026-10-30 | 33 | -4.87% | -4.84% | -0.03% | -9.10% |
| 17 | fed_b1_control | 2026-11-03 | 31 | -5.01% | -4.67% | -0.34% | -8.05% |
| 18 | spy_vixtarget | 2026-10-30 | 33 | -5.47% | -4.84% | -0.63% | -9.95% |
| 19 | fed_dial_b1 | 2026-11-03 | 31 | -5.54% | -4.67% | -0.87% | -7.79% |
| 20 | top100_capweight | 2026-10-30 | 33 | -5.74% | -4.84% | -0.90% | -10.80% |
| 21 | ai_tilt_top100 | 2026-10-30 | 33 | -6.00% | -4.84% | -1.16% | -11.09% |
| 22 | sb3_superbot | 2026-10-30 | 33 | -9.12% | -4.84% | -4.28% | -15.02% |
| 23 | core_growth | 2026-10-30 | 33 | -10.59% | -4.84% | -5.75% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 33 | -1.12% | -4.84% | +3.72% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 33 | -2.22% | -4.84% | +2.62% | -4.78% |
| 3 | fwd0_rsst | 2026-10-30 | 33 | -3.90% | -4.84% | +0.94% | -10.24% |
| 4 | fwd0_ntsx | 2026-10-30 | 33 | -4.17% | -4.84% | +0.67% | -8.80% |
| 5 | fwd0_scv_ijs | 2026-10-30 | 33 | -6.02% | -4.84% | -1.18% | -10.57% |
| 6 | fwd0_rssb | 2026-10-30 | 33 | -6.05% | -4.84% | -1.21% | -10.13% |
| 7 | fwd0_sso_ief | 2026-10-30 | 33 | -6.06% | -4.84% | -1.22% | -10.02% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 33 | -6.59% | -4.84% | -1.75% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 33 | -10.23% | -4.84% | -5.39% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
