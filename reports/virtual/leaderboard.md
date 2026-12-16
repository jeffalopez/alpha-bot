# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | bench_qqq_voltarget | 2026-11-30 | 11 | -2.06% | -6.05% | +4.00% | -2.65% |
| 2 | etf_trend_sleeve | 2026-10-30 | 31 | -2.25% | -8.89% | +6.64% | -3.81% |
| 3 | next400_capweight | 2026-11-30 | 11 | -3.11% | -6.05% | +2.95% | -4.03% |
| 4 | ai_tilt_next400 | 2026-11-30 | 11 | -3.19% | -6.05% | +2.86% | -4.22% |
| 5 | ai_q5_top100 | 2026-11-30 | 11 | -3.72% | -6.05% | +2.34% | -7.55% |
| 6 | core_portfolio | 2026-10-30 | 31 | -4.49% | -8.89% | +4.39% | -5.86% |
| 7 | bench_spy_crash_only | 2026-11-30 | 11 | -4.52% | -6.05% | +1.54% | -4.77% |
| 8 | b1_trend_blend | 2026-10-30 | 31 | -4.58% | -8.89% | +4.31% | -5.92% |
| 9 | core_tranche | 2026-10-30 | 31 | -4.62% | -8.89% | +4.26% | -5.65% |
| 10 | bench_gem_dual_mom | 2026-11-30 | 11 | -4.63% | -6.05% | +1.42% | -5.43% |
| 11 | sb2_core_gold | 2026-10-30 | 31 | -4.81% | -8.89% | +4.08% | -7.42% |
| 12 | spy_carver | 2026-10-30 | 31 | -5.30% | -8.89% | +3.58% | -6.83% |
| 13 | ai_q1_top100 | 2026-11-30 | 11 | -5.55% | -6.05% | +0.50% | -5.55% |
| 14 | b1_gold | 2026-10-30 | 31 | -6.81% | -8.89% | +2.08% | -9.10% |
| 15 | ai_tilt_top100_h3 | 2026-11-30 | 11 | -6.87% | -6.05% | -0.82% | -7.25% |
| 16 | b1_shy | 2026-10-30 | 31 | -7.06% | -8.89% | +1.82% | -8.04% |
| 17 | fed_dial_b1 | 2026-11-03 | 29 | -7.40% | -8.72% | +1.32% | -7.79% |
| 18 | fed_b1_control | 2026-11-03 | 29 | -7.43% | -8.72% | +1.29% | -8.05% |
| 19 | spy_vixtarget | 2026-10-30 | 31 | -9.04% | -8.89% | -0.15% | -9.95% |
| 20 | top100_capweight | 2026-10-30 | 31 | -10.14% | -8.89% | -1.25% | -10.80% |
| 21 | ai_tilt_top100 | 2026-10-30 | 31 | -10.44% | -8.89% | -1.55% | -11.09% |
| 22 | sb3_superbot | 2026-10-30 | 31 | -10.49% | -8.89% | -1.60% | -15.02% |
| 23 | core_growth | 2026-10-30 | 31 | -12.74% | -8.89% | -3.85% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 31 | -2.54% | -8.89% | +6.35% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 31 | -4.65% | -8.89% | +4.23% | -4.78% |
| 3 | fwd0_ntsx | 2026-10-30 | 31 | -7.69% | -8.89% | +1.19% | -8.80% |
| 4 | fwd0_rssb | 2026-10-30 | 31 | -8.12% | -8.89% | +0.76% | -10.13% |
| 5 | fwd0_rsst | 2026-10-30 | 31 | -8.76% | -8.89% | +0.13% | -10.24% |
| 6 | fwd0_sso_ief | 2026-10-30 | 31 | -9.16% | -8.89% | -0.27% | -10.02% |
| 7 | fwd0_scv_ijs | 2026-10-30 | 31 | -9.65% | -8.89% | -0.76% | -10.57% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 31 | -10.12% | -8.89% | -1.23% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 31 | -13.66% | -8.89% | -4.77% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
