# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 19 | +5.41% | +1.10% | +4.31% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 19 | +1.23% | +1.10% | +0.13% | -2.65% |
| 3 | ai_tilt_next400 | 2026-11-30 | 19 | +0.94% | +1.10% | -0.16% | -4.22% |
| 4 | bench_spy_crash_only | 2026-11-30 | 19 | +0.93% | +1.10% | -0.18% | -4.77% |
| 5 | next400_capweight | 2026-11-30 | 19 | +0.84% | +1.10% | -0.26% | -4.03% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 19 | +0.81% | +1.10% | -0.29% | -7.25% |
| 7 | ai_q1_top100 | 2026-11-30 | 19 | +0.24% | +1.10% | -0.86% | -5.55% |
| 8 | bench_gem_dual_mom | 2026-11-30 | 19 | -0.31% | +1.10% | -1.41% | -5.58% |
| 9 | etf_trend_sleeve | 2026-10-30 | 39 | -1.93% | -1.95% | +0.02% | -3.81% |
| 10 | b1_trend_blend | 2026-10-30 | 39 | -2.32% | -1.95% | -0.37% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 39 | -2.46% | -1.95% | -0.51% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 39 | -2.63% | -1.95% | -0.68% | -5.65% |
| 13 | top100_capweight | 2026-10-30 | 39 | -2.76% | -1.95% | -0.81% | -10.80% |
| 14 | spy_vixtarget | 2026-10-30 | 39 | -2.91% | -1.95% | -0.96% | -9.95% |
| 15 | b1_shy | 2026-10-30 | 39 | -2.94% | -1.95% | -0.99% | -8.04% |
| 16 | ai_tilt_top100 | 2026-10-30 | 39 | -3.08% | -1.95% | -1.13% | -11.09% |
| 17 | fed_b1_control | 2026-11-03 | 37 | -3.21% | -1.77% | -1.44% | -8.05% |
| 18 | spy_carver | 2026-10-30 | 39 | -3.39% | -1.95% | -1.44% | -6.83% |
| 19 | sb2_core_gold | 2026-10-30 | 39 | -3.81% | -1.95% | -1.86% | -7.42% |
| 20 | b1_gold | 2026-10-30 | 39 | -4.02% | -1.95% | -2.07% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 37 | -4.13% | -1.77% | -2.35% | -7.80% |
| 22 | sb3_superbot | 2026-10-30 | 39 | -9.16% | -1.95% | -7.22% | -15.02% |
| 23 | core_growth | 2026-10-30 | 39 | -9.27% | -1.95% | -7.32% | -16.00% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 26 | fwd_mf_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 27 | fwd_tlh_spy | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_rsst | 2026-10-30 | 39 | -0.49% | -1.95% | +1.46% | -10.24% |
| 2 | fwd0_dbmf | 2026-10-30 | 39 | -0.82% | -1.95% | +1.13% | -3.64% |
| 3 | fwd0_kmlm | 2026-10-30 | 39 | -1.81% | -1.95% | +0.14% | -4.79% |
| 4 | fwd0_ntsx | 2026-10-30 | 39 | -2.18% | -1.95% | -0.24% | -8.79% |
| 5 | fwd0_sso_ief | 2026-10-30 | 39 | -3.43% | -1.95% | -1.48% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 39 | -3.44% | -1.95% | -1.49% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 39 | -3.86% | -1.95% | -1.91% | -10.12% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 39 | -3.88% | -1.95% | -1.93% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 39 | -10.00% | -1.95% | -8.05% | -20.26% |
| 10 | fwd_tlh_spy_plain | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
