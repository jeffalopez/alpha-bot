# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | next400_capweight | 2026-11-30 | 8 | -1.45% | -4.01% | +2.57% | -2.39% |
| 2 | ai_tilt_next400 | 2026-11-30 | 8 | -1.50% | -4.01% | +2.51% | -2.55% |
| 3 | bench_qqq_voltarget | 2026-11-30 | 8 | -1.72% | -4.01% | +2.29% | -2.32% |
| 4 | etf_trend_sleeve | 2026-10-30 | 28 | -1.94% | -6.91% | +4.97% | -3.81% |
| 5 | bench_gem_dual_mom | 2026-11-30 | 8 | -2.59% | -4.01% | +1.42% | -3.41% |
| 6 | bench_spy_crash_only | 2026-11-30 | 8 | -3.00% | -4.01% | +1.01% | -3.26% |
| 7 | ai_q5_top100 | 2026-11-30 | 8 | -3.27% | -4.01% | +0.74% | -7.12% |
| 8 | ai_q1_top100 | 2026-11-30 | 8 | -3.65% | -4.01% | +0.37% | -3.65% |
| 9 | core_portfolio | 2026-10-30 | 28 | -3.80% | -6.91% | +3.11% | -5.86% |
| 10 | b1_trend_blend | 2026-10-30 | 28 | -3.85% | -6.91% | +3.06% | -5.92% |
| 11 | core_tranche | 2026-10-30 | 28 | -3.91% | -6.91% | +3.00% | -5.65% |
| 12 | sb2_core_gold | 2026-10-30 | 28 | -4.33% | -6.91% | +2.58% | -7.42% |
| 13 | spy_carver | 2026-10-30 | 28 | -4.62% | -6.91% | +2.29% | -6.83% |
| 14 | ai_tilt_top100_h3 | 2026-11-30 | 8 | -5.02% | -4.01% | -1.01% | -5.41% |
| 15 | b1_gold | 2026-10-30 | 28 | -5.94% | -6.91% | +0.97% | -9.10% |
| 16 | b1_shy | 2026-10-30 | 28 | -5.97% | -6.91% | +0.94% | -8.04% |
| 17 | fed_b1_control | 2026-11-03 | 26 | -6.27% | -6.74% | +0.47% | -8.05% |
| 18 | fed_dial_b1 | 2026-11-03 | 26 | -6.45% | -6.74% | +0.29% | -7.56% |
| 19 | spy_vixtarget | 2026-10-30 | 28 | -7.34% | -6.91% | -0.43% | -9.95% |
| 20 | top100_capweight | 2026-10-30 | 28 | -8.39% | -6.91% | -1.48% | -10.75% |
| 21 | ai_tilt_top100 | 2026-10-30 | 28 | -8.59% | -6.91% | -1.68% | -10.75% |
| 22 | sb3_superbot | 2026-10-30 | 28 | -9.46% | -6.91% | -2.55% | -15.02% |
| 23 | core_growth | 2026-10-30 | 28 | -11.46% | -6.91% | -4.55% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 28 | -1.77% | -6.91% | +5.14% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 28 | -3.11% | -6.91% | +3.80% | -4.29% |
| 3 | fwd0_rsst | 2026-10-30 | 28 | -6.43% | -6.91% | +0.48% | -10.24% |
| 4 | fwd0_ntsx | 2026-10-30 | 28 | -6.43% | -6.91% | +0.48% | -8.80% |
| 5 | fwd0_rssb | 2026-10-30 | 28 | -6.81% | -6.91% | +0.10% | -10.13% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 28 | -7.26% | -6.91% | -0.35% | -9.46% |
| 7 | fwd0_scv_avuv | 2026-10-30 | 28 | -7.60% | -6.91% | -0.69% | -9.49% |
| 8 | fwd0_sso_ief | 2026-10-30 | 28 | -7.67% | -6.91% | -0.76% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 28 | -12.49% | -6.91% | -5.58% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
