# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 20 | -2.09% | -3.02% | +0.93% | -3.81% |
| 2 | core_tranche | 2026-10-30 | 20 | -2.85% | -3.02% | +0.17% | -5.65% |
| 3 | core_portfolio | 2026-10-30 | 20 | -2.88% | -3.02% | +0.13% | -5.86% |
| 4 | b1_trend_blend | 2026-10-30 | 20 | -2.90% | -3.02% | +0.12% | -5.92% |
| 5 | spy_carver | 2026-10-30 | 20 | -3.28% | -3.02% | -0.27% | -6.83% |
| 6 | spy_vixtarget | 2026-10-30 | 20 | -3.51% | -3.02% | -0.49% | -9.95% |
| 7 | b1_shy | 2026-10-30 | 20 | -3.83% | -3.02% | -0.81% | -8.04% |
| 8 | sb2_core_gold | 2026-10-30 | 20 | -3.94% | -3.02% | -0.92% | -7.42% |
| 9 | top100_capweight | 2026-10-30 | 20 | -4.03% | -3.02% | -1.01% | -10.75% |
| 10 | ai_tilt_top100 | 2026-10-30 | 20 | -4.03% | -3.02% | -1.01% | -10.75% |
| 11 | fed_b1_control | 2026-11-03 | 18 | -4.17% | -2.84% | -1.33% | -8.05% |
| 12 | b1_gold | 2026-10-30 | 20 | -4.63% | -3.02% | -1.61% | -9.10% |
| 13 | fed_dial_b1 | 2026-11-03 | 18 | -5.23% | -2.84% | -2.39% | -7.56% |
| 14 | sb3_superbot | 2026-10-30 | 20 | -8.70% | -3.02% | -5.68% | -15.02% |
| 15 | core_growth | 2026-10-30 | 20 | -9.69% | -3.02% | -6.67% | -16.01% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 21 | bench_qqq_voltarget | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 22 | bench_spy_crash_only | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 23 | bench_gem_dual_mom | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 20 | -1.37% | -3.02% | +1.65% | -3.64% |
| 2 | fwd0_ntsx | 2026-10-30 | 20 | -3.15% | -3.02% | -0.13% | -8.80% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 20 | -3.30% | -3.02% | -0.29% | -9.46% |
| 4 | fwd0_kmlm | 2026-10-30 | 20 | -3.30% | -3.02% | -0.29% | -4.29% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 20 | -3.60% | -3.02% | -0.58% | -9.49% |
| 6 | fwd0_rsst | 2026-10-30 | 20 | -3.70% | -3.02% | -0.68% | -10.24% |
| 7 | fwd0_rssb | 2026-10-30 | 20 | -3.72% | -3.02% | -0.71% | -10.13% |
| 8 | fwd0_sso_ief | 2026-10-30 | 20 | -4.04% | -3.02% | -1.02% | -9.74% |
| 9 | fwd0_gde | 2026-10-30 | 20 | -10.26% | -3.02% | -7.25% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: ran on paper slot2 2026-11-02 to the SB-3 switch (virtual runner has no top-500 universe)
