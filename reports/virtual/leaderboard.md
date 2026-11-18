# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 12 | -1.77% | -3.08% | +1.31% | -1.77% |
| 2 | core_tranche | 2026-10-30 | 12 | -2.57% | -3.08% | +0.51% | -3.06% |
| 3 | b1_trend_blend | 2026-10-30 | 12 | -2.57% | -3.08% | +0.51% | -2.98% |
| 4 | core_portfolio | 2026-10-30 | 12 | -2.62% | -3.08% | +0.46% | -3.06% |
| 5 | sb2_core_gold | 2026-10-30 | 12 | -2.63% | -3.08% | +0.45% | -3.55% |
| 6 | spy_carver | 2026-10-30 | 12 | -3.21% | -3.08% | -0.13% | -4.17% |
| 7 | b1_gold | 2026-10-30 | 12 | -3.24% | -3.08% | -0.16% | -4.46% |
| 8 | b1_shy | 2026-10-30 | 12 | -3.48% | -3.08% | -0.40% | -4.33% |
| 9 | spy_vixtarget | 2026-10-30 | 12 | -3.57% | -3.08% | -0.49% | -4.44% |
| 10 | fed_b1_control | 2026-11-03 | 10 | -3.83% | -2.90% | -0.92% | -4.24% |
| 11 | fed_dial_b1 | 2026-11-03 | 10 | -4.01% | -2.90% | -1.11% | -4.42% |
| 12 | top100_capweight | 2026-10-30 | 12 | -4.03% | -3.08% | -0.95% | -4.80% |
| 13 | ai_tilt_top100 | 2026-10-30 | 12 | -4.03% | -3.08% | -0.95% | -4.80% |
| 14 | sb3_superbot | 2026-10-30 | 12 | -6.12% | -3.08% | -3.04% | -8.02% |
| 15 | core_growth | 2026-10-30 | 12 | -8.80% | -3.08% | -5.72% | -10.13% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 12 | -0.63% | -3.08% | +2.45% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 12 | -1.92% | -3.08% | +1.16% | -4.29% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 12 | -3.41% | -3.08% | -0.33% | -4.39% |
| 4 | fwd0_rsst | 2026-10-30 | 12 | -3.64% | -3.08% | -0.56% | -5.55% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 12 | -3.68% | -3.08% | -0.60% | -4.45% |
| 6 | fwd0_ntsx | 2026-10-30 | 12 | -3.77% | -3.08% | -0.69% | -4.52% |
| 7 | fwd0_sso_ief | 2026-10-30 | 12 | -4.38% | -3.08% | -1.30% | -5.29% |
| 8 | fwd0_rssb | 2026-10-30 | 12 | -4.64% | -3.08% | -1.56% | -5.77% |
| 9 | fwd0_gde | 2026-10-30 | 12 | -5.29% | -3.08% | -2.21% | -8.64% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
