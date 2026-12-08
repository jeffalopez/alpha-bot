# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | bench_gem_dual_mom | 2026-11-30 | 5 | +0.37% | -1.61% | +1.97% | -0.48% |
| 2 | next400_capweight | 2026-11-30 | 5 | +0.21% | -1.61% | +1.81% | -0.75% |
| 3 | ai_tilt_next400 | 2026-11-30 | 5 | +0.17% | -1.61% | +1.78% | -0.89% |
| 4 | bench_qqq_voltarget | 2026-11-30 | 5 | -1.05% | -1.61% | +0.56% | -1.65% |
| 5 | ai_q1_top100 | 2026-11-30 | 5 | -1.11% | -1.61% | +0.50% | -1.11% |
| 6 | ai_q5_top100 | 2026-11-30 | 5 | -1.18% | -1.61% | +0.42% | -5.12% |
| 7 | bench_spy_crash_only | 2026-11-30 | 5 | -1.24% | -1.61% | +0.37% | -1.50% |
| 8 | etf_trend_sleeve | 2026-10-30 | 25 | -1.92% | -4.58% | +2.65% | -3.81% |
| 9 | ai_tilt_top100_h3 | 2026-11-30 | 5 | -2.66% | -1.61% | -1.06% | -3.06% |
| 10 | core_portfolio | 2026-10-30 | 25 | -3.14% | -4.58% | +1.43% | -5.86% |
| 11 | b1_trend_blend | 2026-10-30 | 25 | -3.16% | -4.58% | +1.41% | -5.92% |
| 12 | core_tranche | 2026-10-30 | 25 | -3.17% | -4.58% | +1.41% | -5.65% |
| 13 | sb2_core_gold | 2026-10-30 | 25 | -3.34% | -4.58% | +1.23% | -7.42% |
| 14 | spy_carver | 2026-10-30 | 25 | -3.80% | -4.58% | +0.78% | -6.83% |
| 15 | b1_gold | 2026-10-30 | 25 | -4.39% | -4.58% | +0.18% | -9.10% |
| 16 | b1_shy | 2026-10-30 | 25 | -4.63% | -4.58% | -0.05% | -8.04% |
| 17 | fed_b1_control | 2026-11-03 | 23 | -4.91% | -4.40% | -0.51% | -8.05% |
| 18 | spy_vixtarget | 2026-10-30 | 25 | -5.04% | -4.58% | -0.47% | -9.95% |
| 19 | fed_dial_b1 | 2026-11-03 | 23 | -5.69% | -4.40% | -1.29% | -7.56% |
| 20 | top100_capweight | 2026-10-30 | 25 | -6.13% | -4.58% | -1.55% | -10.75% |
| 21 | ai_tilt_top100 | 2026-10-30 | 25 | -6.31% | -4.58% | -1.74% | -10.75% |
| 22 | sb3_superbot | 2026-10-30 | 25 | -7.83% | -4.58% | -3.25% | -15.02% |
| 23 | core_growth | 2026-10-30 | 25 | -10.26% | -4.58% | -5.69% | -16.01% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 25 | -1.95% | -4.58% | +2.62% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 25 | -3.80% | -4.58% | +0.78% | -4.29% |
| 3 | fwd0_ntsx | 2026-10-30 | 25 | -4.83% | -4.58% | -0.25% | -8.80% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 25 | -4.89% | -4.58% | -0.31% | -9.46% |
| 5 | fwd0_rssb | 2026-10-30 | 25 | -5.12% | -4.58% | -0.55% | -10.13% |
| 6 | fwd0_rsst | 2026-10-30 | 25 | -5.20% | -4.58% | -0.62% | -10.24% |
| 7 | fwd0_scv_avuv | 2026-10-30 | 25 | -5.26% | -4.58% | -0.68% | -9.49% |
| 8 | fwd0_sso_ief | 2026-10-30 | 25 | -5.70% | -4.58% | -1.12% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 25 | -8.57% | -4.58% | -3.99% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
