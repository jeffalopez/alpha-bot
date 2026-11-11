# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | sb2_core_gold | 2026-10-30 | 7 | -0.62% | -0.77% | +0.14% | -2.18% |
| 2 | etf_trend_sleeve | 2026-10-30 | 7 | -0.75% | -0.77% | +0.02% | -1.24% |
| 3 | b1_gold | 2026-10-30 | 7 | -0.88% | -0.77% | -0.11% | -3.20% |
| 4 | b1_trend_blend | 2026-10-30 | 7 | -1.16% | -0.77% | -0.39% | -2.69% |
| 5 | core_portfolio | 2026-10-30 | 7 | -1.27% | -0.77% | -0.50% | -2.83% |
| 6 | spy_vixtarget | 2026-10-30 | 7 | -1.29% | -0.77% | -0.52% | -4.37% |
| 7 | core_tranche | 2026-10-30 | 7 | -1.33% | -0.77% | -0.56% | -2.91% |
| 8 | b1_shy | 2026-10-30 | 7 | -1.67% | -0.77% | -0.90% | -4.22% |
| 9 | top100_capweight | 2026-10-30 | 7 | -1.73% | -0.77% | -0.96% | -4.80% |
| 10 | ai_tilt_top100 | 2026-10-30 | 7 | -1.73% | -0.77% | -0.96% | -4.80% |
| 11 | spy_carver | 2026-10-30 | 7 | -1.88% | -0.77% | -1.11% | -4.17% |
| 12 | sb3_superbot | 2026-10-30 | 7 | -1.95% | -0.77% | -1.19% | -5.02% |
| 13 | fed_b1_control | 2026-11-03 | 5 | -2.03% | -0.59% | -1.44% | -4.22% |
| 14 | fed_dial_b1 | 2026-11-03 | 5 | -2.03% | -0.59% | -1.44% | -4.22% |
| 15 | core_growth | 2026-10-30 | 7 | -5.80% | -0.77% | -5.03% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_gde | 2026-10-30 | 7 | +1.02% | -0.77% | +1.79% | -3.54% |
| 2 | fwd0_scv_ijs | 2026-10-30 | 7 | -0.97% | -0.77% | -0.20% | -4.11% |
| 3 | fwd0_rssb | 2026-10-30 | 7 | -1.17% | -0.77% | -0.40% | -3.74% |
| 4 | fwd0_ntsx | 2026-10-30 | 7 | -1.27% | -0.77% | -0.51% | -3.46% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 7 | -1.34% | -0.77% | -0.57% | -4.08% |
| 6 | fwd0_sso_ief | 2026-10-30 | 7 | -1.75% | -0.77% | -0.98% | -4.22% |
| 7 | fwd0_dbmf | 2026-10-30 | 7 | -2.04% | -0.77% | -1.28% | -3.64% |
| 8 | fwd0_rsst | 2026-10-30 | 7 | -2.20% | -0.77% | -1.43% | -5.55% |
| 9 | fwd0_kmlm | 2026-10-30 | 7 | -3.86% | -0.77% | -3.10% | -4.29% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
