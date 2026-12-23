# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 16 | +3.41% | -0.25% | +3.67% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 16 | +0.63% | -0.25% | +0.88% | -2.65% |
| 3 | ai_tilt_next400 | 2026-11-30 | 16 | +0.06% | -0.25% | +0.32% | -4.22% |
| 4 | next400_capweight | 2026-11-30 | 16 | -0.05% | -0.25% | +0.20% | -4.03% |
| 5 | bench_spy_crash_only | 2026-11-30 | 16 | -0.14% | -0.25% | +0.11% | -4.77% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 16 | -0.51% | -0.25% | -0.26% | -7.25% |
| 7 | ai_q1_top100 | 2026-11-30 | 16 | -1.02% | -0.25% | -0.76% | -5.55% |
| 8 | bench_gem_dual_mom | 2026-11-30 | 16 | -1.40% | -0.25% | -1.15% | -5.58% |
| 9 | etf_trend_sleeve | 2026-10-30 | 36 | -1.75% | -3.26% | +1.51% | -3.81% |
| 10 | b1_trend_blend | 2026-10-30 | 36 | -2.65% | -3.26% | +0.61% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 36 | -2.77% | -3.26% | +0.49% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 36 | -2.96% | -3.26% | +0.30% | -5.65% |
| 13 | b1_shy | 2026-10-30 | 36 | -3.77% | -3.26% | -0.51% | -8.04% |
| 14 | spy_carver | 2026-10-30 | 36 | -3.78% | -3.26% | -0.52% | -6.83% |
| 15 | sb2_core_gold | 2026-10-30 | 36 | -4.01% | -3.26% | -0.75% | -7.42% |
| 16 | top100_capweight | 2026-10-30 | 36 | -4.02% | -3.26% | -0.76% | -10.80% |
| 17 | fed_b1_control | 2026-11-03 | 34 | -4.05% | -3.09% | -0.96% | -8.05% |
| 18 | spy_vixtarget | 2026-10-30 | 36 | -4.07% | -3.26% | -0.81% | -9.95% |
| 19 | ai_tilt_top100 | 2026-10-30 | 36 | -4.39% | -3.26% | -1.13% | -11.09% |
| 20 | b1_gold | 2026-10-30 | 36 | -4.64% | -3.26% | -1.38% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 34 | -4.78% | -3.09% | -1.70% | -7.80% |
| 22 | sb3_superbot | 2026-10-30 | 36 | -9.42% | -3.26% | -6.16% | -15.02% |
| 23 | core_growth | 2026-10-30 | 36 | -9.73% | -3.26% | -6.47% | -16.00% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 26 | fwd_mf_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 27 | fwd_tlh_spy | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 36 | -0.88% | -3.26% | +2.38% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 36 | -1.40% | -3.26% | +1.86% | -4.79% |
| 3 | fwd0_rsst | 2026-10-30 | 36 | -2.11% | -3.26% | +1.15% | -10.24% |
| 4 | fwd0_ntsx | 2026-10-30 | 36 | -3.67% | -3.26% | -0.41% | -8.80% |
| 5 | fwd0_sso_ief | 2026-10-30 | 36 | -4.64% | -3.26% | -1.38% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 36 | -4.66% | -3.26% | -1.40% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 36 | -4.70% | -3.26% | -1.44% | -10.13% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 36 | -5.11% | -3.26% | -1.85% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 36 | -10.97% | -3.26% | -7.71% | -20.26% |
| 10 | fwd_tlh_spy_plain | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
