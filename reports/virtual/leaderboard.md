# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 2 | +0.99% | +0.81% | +0.18% | -0.12% |
| 2 | ai_tilt_next400 | 2026-11-30 | 2 | +0.93% | +0.81% | +0.12% | +0.00% |
| 3 | next400_capweight | 2026-11-30 | 2 | +0.84% | +0.81% | +0.03% | +0.00% |
| 4 | bench_gem_dual_mom | 2026-11-30 | 2 | +0.70% | +0.81% | -0.11% | -0.14% |
| 5 | bench_qqq_voltarget | 2026-11-30 | 2 | +0.24% | +0.81% | -0.57% | -0.22% |
| 6 | bench_spy_crash_only | 2026-11-30 | 2 | +0.23% | +0.81% | -0.58% | -0.02% |
| 7 | ai_tilt_top100_h3 | 2026-11-30 | 2 | +0.20% | +0.81% | -0.61% | -0.21% |
| 8 | ai_q1_top100 | 2026-11-30 | 2 | -0.05% | +0.81% | -0.86% | -0.19% |
| 9 | etf_trend_sleeve | 2026-10-30 | 22 | -1.68% | -2.23% | +0.55% | -3.81% |
| 10 | core_tranche | 2026-10-30 | 22 | -2.47% | -2.23% | -0.23% | -5.65% |
| 11 | b1_trend_blend | 2026-10-30 | 22 | -2.49% | -2.23% | -0.26% | -5.92% |
| 12 | core_portfolio | 2026-10-30 | 22 | -2.50% | -2.23% | -0.27% | -5.86% |
| 13 | spy_vixtarget | 2026-10-30 | 22 | -2.73% | -2.23% | -0.50% | -9.95% |
| 14 | spy_carver | 2026-10-30 | 22 | -2.99% | -2.23% | -0.75% | -6.83% |
| 15 | top100_capweight | 2026-10-30 | 22 | -3.40% | -2.23% | -1.17% | -10.75% |
| 16 | sb2_core_gold | 2026-10-30 | 22 | -3.44% | -2.23% | -1.21% | -7.42% |
| 17 | ai_tilt_top100 | 2026-10-30 | 22 | -3.45% | -2.23% | -1.22% | -10.75% |
| 18 | b1_shy | 2026-10-30 | 22 | -3.53% | -2.23% | -1.30% | -8.04% |
| 19 | fed_b1_control | 2026-11-03 | 20 | -3.77% | -2.05% | -1.72% | -8.05% |
| 20 | b1_gold | 2026-10-30 | 22 | -4.12% | -2.23% | -1.89% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 20 | -4.95% | -2.05% | -2.90% | -7.56% |
| 22 | sb3_superbot | 2026-10-30 | 22 | -7.99% | -2.23% | -5.76% | -15.02% |
| 23 | core_growth | 2026-10-30 | 22 | -9.00% | -2.23% | -6.77% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 22 | -0.20% | -2.23% | +2.03% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 22 | -1.66% | -2.23% | +0.57% | -4.29% |
| 3 | fwd0_rsst | 2026-10-30 | 22 | -1.67% | -2.23% | +0.56% | -10.24% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 22 | -2.72% | -2.23% | -0.49% | -9.46% |
| 5 | fwd0_ntsx | 2026-10-30 | 22 | -2.97% | -2.23% | -0.73% | -8.80% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 22 | -3.06% | -2.23% | -0.83% | -9.49% |
| 7 | fwd0_rssb | 2026-10-30 | 22 | -3.67% | -2.23% | -1.44% | -10.13% |
| 8 | fwd0_sso_ief | 2026-10-30 | 22 | -3.70% | -2.23% | -1.47% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 22 | -9.23% | -2.23% | -7.00% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
