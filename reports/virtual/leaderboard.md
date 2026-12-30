# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | ai_q5_top100 | 2026-11-30 | 20 | +4.99% | +0.78% | +4.21% | -7.55% |
| 2 | ai_tilt_next400 | 2026-11-30 | 20 | +1.04% | +0.78% | +0.25% | -4.22% |
| 3 | next400_capweight | 2026-11-30 | 20 | +0.93% | +0.78% | +0.15% | -4.03% |
| 4 | bench_qqq_voltarget | 2026-11-30 | 20 | +0.93% | +0.78% | +0.14% | -2.65% |
| 5 | bench_spy_crash_only | 2026-11-30 | 20 | +0.61% | +0.78% | -0.17% | -4.77% |
| 6 | ai_tilt_top100_h3 | 2026-11-30 | 20 | +0.36% | +0.78% | -0.43% | -7.25% |
| 7 | ai_q1_top100 | 2026-11-30 | 20 | -0.27% | +0.78% | -1.06% | -5.55% |
| 8 | bench_gem_dual_mom | 2026-11-30 | 20 | -0.61% | +0.78% | -1.40% | -5.58% |
| 9 | etf_trend_sleeve | 2026-10-30 | 40 | -2.03% | -2.26% | +0.23% | -3.81% |
| 10 | b1_trend_blend | 2026-10-30 | 40 | -2.48% | -2.26% | -0.22% | -5.92% |
| 11 | core_portfolio | 2026-10-30 | 40 | -2.60% | -2.26% | -0.35% | -5.85% |
| 12 | core_tranche | 2026-10-30 | 40 | -2.76% | -2.26% | -0.50% | -5.65% |
| 13 | b1_shy | 2026-10-30 | 40 | -3.17% | -2.26% | -0.91% | -8.04% |
| 14 | top100_capweight | 2026-10-30 | 40 | -3.20% | -2.26% | -0.95% | -10.80% |
| 15 | spy_vixtarget | 2026-10-30 | 40 | -3.21% | -2.26% | -0.95% | -9.95% |
| 16 | fed_b1_control | 2026-11-03 | 38 | -3.44% | -2.08% | -1.36% | -8.05% |
| 17 | spy_carver | 2026-10-30 | 40 | -3.49% | -2.26% | -1.23% | -6.83% |
| 18 | ai_tilt_top100 | 2026-10-30 | 40 | -3.51% | -2.26% | -1.25% | -11.09% |
| 19 | sb2_core_gold | 2026-10-30 | 40 | -4.20% | -2.26% | -1.94% | -7.42% |
| 20 | fed_dial_b1 | 2026-11-03 | 38 | -4.30% | -2.08% | -2.22% | -7.80% |
| 21 | b1_gold | 2026-10-30 | 40 | -4.47% | -2.26% | -2.21% | -9.10% |
| 22 | core_growth | 2026-10-30 | 40 | -9.54% | -2.26% | -7.28% | -16.00% |
| 23 | sb3_superbot | 2026-10-30 | 40 | -9.77% | -2.26% | -7.51% | -15.02% |
| 24 | fwd_lean_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 25 | fwd_turn_core | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 26 | fwd_mf_sb3 | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 27 | fwd_tlh_spy | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |
| 28 | fwd_ens_exam | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_rsst | 2026-10-30 | 40 | -0.08% | -2.26% | +2.17% | -10.24% |
| 2 | fwd0_dbmf | 2026-10-30 | 40 | -0.37% | -2.26% | +1.88% | -3.65% |
| 3 | fwd0_kmlm | 2026-10-30 | 40 | -1.54% | -2.26% | +0.72% | -4.79% |
| 4 | fwd0_ntsx | 2026-10-30 | 40 | -2.67% | -2.26% | -0.42% | -8.79% |
| 5 | fwd0_scv_ijs | 2026-10-30 | 40 | -3.72% | -2.26% | -1.46% | -10.57% |
| 6 | fwd0_sso_ief | 2026-10-30 | 40 | -3.86% | -2.26% | -1.61% | -10.02% |
| 7 | fwd0_scv_avuv | 2026-10-30 | 40 | -4.11% | -2.26% | -1.86% | -10.83% |
| 8 | fwd0_rssb | 2026-10-30 | 40 | -4.16% | -2.26% | -1.91% | -10.12% |
| 9 | fwd0_gde | 2026-10-30 | 40 | -11.79% | -2.26% | -9.54% | -20.26% |
| 10 | fwd_tlh_spy_plain | 2026-12-31 | 0 | n/a | n/a | n/a | n/a |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
