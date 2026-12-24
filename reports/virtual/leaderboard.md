# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 17 | +4.92% | +0.53% | +4.39% | -7.55% |
| 2 | bench_qqq_voltarget | 2026-11-30 | 17 | +1.12% | +0.53% | +0.59% | -2.65% |
| 3 | ai_tilt_next400 | 2026-11-30 | 17 | +0.53% | +0.53% | -0.00% | -4.22% |
| 4 | bench_spy_crash_only | 2026-11-30 | 17 | +0.44% | +0.53% | -0.09% | -4.77% |
| 5 | next400_capweight | 2026-11-30 | 17 | +0.41% | +0.53% | -0.13% | -4.03% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 17 | +0.34% | +0.53% | -0.19% | -7.25% |
| 7 | ai_q1_top100 | 2026-11-30 | 17 | -0.25% | +0.53% | -0.78% | -5.55% |
| 8 | bench_gem_dual_mom | 2026-11-30 | 17 | -0.76% | +0.53% | -1.29% | -5.58% |
| 9 | etf_trend_sleeve | 2026-10-30 | 37 | -1.84% | -2.50% | +0.66% | -3.81% |
| 10 | b1_trend_blend | 2026-10-30 | 37 | -2.46% | -2.50% | +0.04% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 37 | -2.60% | -2.50% | -0.10% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 37 | -2.78% | -2.50% | -0.28% | -5.65% |
| 13 | top100_capweight | 2026-10-30 | 37 | -3.21% | -2.50% | -0.71% | -10.80% |
| 14 | b1_shy | 2026-10-30 | 37 | -3.31% | -2.50% | -0.81% | -8.04% |
| 15 | spy_vixtarget | 2026-10-30 | 37 | -3.40% | -2.50% | -0.90% | -9.95% |
| 16 | ai_tilt_top100 | 2026-10-30 | 37 | -3.54% | -2.50% | -1.04% | -11.09% |
| 17 | spy_carver | 2026-10-30 | 37 | -3.59% | -2.50% | -1.09% | -6.83% |
| 18 | fed_b1_control | 2026-11-03 | 35 | -3.59% | -2.32% | -1.27% | -8.05% |
| 19 | sb2_core_gold | 2026-10-30 | 37 | -3.78% | -2.50% | -1.28% | -7.42% |
| 20 | b1_gold | 2026-10-30 | 37 | -4.19% | -2.50% | -1.69% | -9.10% |
| 21 | fed_dial_b1 | 2026-11-03 | 35 | -4.43% | -2.32% | -2.11% | -7.80% |
| 22 | sb3_superbot | 2026-10-30 | 37 | -9.09% | -2.50% | -6.59% | -15.02% |
| 23 | core_growth | 2026-10-30 | 37 | -9.45% | -2.50% | -6.95% | -16.00% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 26 | fwd_mf_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 27 | fwd_tlh_spy | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 37 | -0.82% | -2.50% | +1.68% | -3.64% |
| 2 | fwd0_rsst | 2026-10-30 | 37 | -0.90% | -2.50% | +1.60% | -10.24% |
| 3 | fwd0_kmlm | 2026-10-30 | 37 | -1.88% | -2.50% | +0.62% | -4.79% |
| 4 | fwd0_ntsx | 2026-10-30 | 37 | -2.76% | -2.50% | -0.27% | -8.80% |
| 5 | fwd0_sso_ief | 2026-10-30 | 37 | -3.92% | -2.50% | -1.42% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 37 | -3.99% | -2.50% | -1.49% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 37 | -4.07% | -2.50% | -1.57% | -10.13% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 37 | -4.44% | -2.50% | -1.94% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 37 | -9.81% | -2.50% | -7.31% | -20.26% |
| 10 | fwd_tlh_spy_plain | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
