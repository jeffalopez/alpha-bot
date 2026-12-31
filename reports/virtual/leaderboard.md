# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 21 | +4.92% | -0.13% | +5.05% | -7.55% |
| 2 | ai_tilt_next400 | 2026-11-30 | 21 | +0.61% | -0.13% | +0.74% | -4.22% |
| 3 | bench_qqq_voltarget | 2026-11-30 | 21 | +0.54% | -0.13% | +0.67% | -2.65% |
| 4 | next400_capweight | 2026-11-30 | 21 | +0.49% | -0.13% | +0.62% | -4.03% |
| 5 | bench_spy_crash_only | 2026-11-30 | 21 | -0.29% | -0.13% | -0.16% | -4.77% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 21 | -0.45% | -0.13% | -0.33% | -7.25% |
| 7 | bench_gem_dual_mom | 2026-11-30 | 21 | -1.00% | -0.13% | -0.87% | -5.58% |
| 8 | ai_q1_top100 | 2026-11-30 | 21 | -1.06% | -0.13% | -0.94% | -5.55% |
| 9 | etf_trend_sleeve | 2026-10-30 | 41 | -2.12% | -3.14% | +1.02% | -3.81% |
| 10 | b1_trend_blend | 2026-10-30 | 41 | -2.85% | -3.14% | +0.29% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 41 | -2.94% | -3.14% | +0.20% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 41 | -3.09% | -3.14% | +0.05% | -5.65% |
| 13 | spy_carver | 2026-10-30 | 41 | -3.79% | -3.14% | -0.65% | -6.83% |
| 14 | b1_shy | 2026-10-30 | 41 | -3.82% | -3.14% | -0.68% | -8.04% |
| 15 | top100_capweight | 2026-10-30 | 41 | -3.99% | -3.14% | -0.85% | -10.80% |
| 16 | spy_vixtarget | 2026-10-30 | 41 | -4.07% | -3.14% | -0.93% | -9.95% |
| 17 | fed_b1_control | 2026-11-03 | 39 | -4.09% | -2.96% | -1.12% | -8.05% |
| 18 | ai_tilt_top100 | 2026-10-30 | 41 | -4.30% | -3.14% | -1.16% | -11.09% |
| 19 | sb2_core_gold | 2026-10-30 | 41 | -4.57% | -3.14% | -1.43% | -7.42% |
| 20 | fed_dial_b1 | 2026-11-03 | 39 | -4.81% | -2.96% | -1.85% | -7.80% |
| 21 | b1_gold | 2026-10-30 | 41 | -5.10% | -3.14% | -1.96% | -9.10% |
| 22 | core_growth | 2026-10-30 | 41 | -10.16% | -3.14% | -7.02% | -16.00% |
| 23 | sb3_superbot | 2026-10-30 | 41 | -10.45% | -3.14% | -7.31% | -15.02% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 26 | fwd_mf_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 27 | fwd_tlh_spy | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 28 | fwd_ens_exam | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_rsst | 2026-10-30 | 41 | -1.21% | -3.14% | +1.93% | -10.24% |
| 2 | fwd0_kmlm | 2026-10-30 | 41 | -1.71% | -3.14% | +1.43% | -4.79% |
| 3 | fwd0_dbmf | 2026-10-30 | 41 | -2.27% | -3.14% | +0.87% | -3.64% |
| 4 | fwd0_ntsx | 2026-10-30 | 41 | -3.34% | -3.14% | -0.20% | -8.79% |
| 5 | fwd0_sso_ief | 2026-10-30 | 41 | -4.69% | -3.14% | -1.55% | -10.02% |
| 6 | fwd0_scv_ijs | 2026-10-30 | 41 | -4.78% | -3.14% | -1.64% | -10.57% |
| 7 | fwd0_rssb | 2026-10-30 | 41 | -5.07% | -3.14% | -1.93% | -10.12% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 41 | -5.13% | -3.14% | -1.99% | -10.83% |
| 9 | fwd0_gde | 2026-10-30 | 41 | -12.98% | -3.14% | -9.84% | -20.26% |
| 10 | fwd_tlh_spy_plain | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
