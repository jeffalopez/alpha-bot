# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 10 | -0.65% | -0.18% | -0.47% | -1.24% |
| 2 | spy_vixtarget | 2026-10-30 | 10 | -0.71% | -0.18% | -0.53% | -4.37% |
| 3 | b1_trend_blend | 2026-10-30 | 10 | -0.87% | -0.18% | -0.69% | -2.69% |
| 4 | core_portfolio | 2026-10-30 | 10 | -0.99% | -0.18% | -0.81% | -2.83% |
| 5 | top100_capweight | 2026-10-30 | 10 | -1.03% | -0.18% | -0.85% | -4.80% |
| 6 | ai_tilt_top100 | 2026-10-30 | 10 | -1.03% | -0.18% | -0.85% | -4.80% |
| 7 | core_tranche | 2026-10-30 | 10 | -1.04% | -0.18% | -0.86% | -2.91% |
| 8 | sb2_core_gold | 2026-10-30 | 10 | -1.16% | -0.18% | -0.98% | -2.18% |
| 9 | b1_shy | 2026-10-30 | 10 | -1.24% | -0.18% | -1.06% | -4.22% |
| 10 | b1_gold | 2026-10-30 | 10 | -1.26% | -0.18% | -1.09% | -3.20% |
| 11 | spy_carver | 2026-10-30 | 10 | -1.50% | -0.18% | -1.32% | -4.17% |
| 12 | fed_b1_control | 2026-11-03 | 8 | -1.56% | +0.00% | -1.56% | -4.22% |
| 13 | fed_dial_b1 | 2026-11-03 | 8 | -1.60% | +0.00% | -1.60% | -4.22% |
| 14 | sb3_superbot | 2026-10-30 | 10 | -3.31% | -0.18% | -3.13% | -5.27% |
| 15 | core_growth | 2026-10-30 | 10 | -5.25% | -0.18% | -5.07% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 10 | +0.47% | -0.18% | +0.65% | -3.64% |
| 2 | fwd0_rsst | 2026-10-30 | 10 | +0.24% | -0.18% | +0.42% | -5.55% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 10 | -0.63% | -0.18% | -0.45% | -4.11% |
| 4 | fwd0_kmlm | 2026-10-30 | 10 | -0.67% | -0.18% | -0.50% | -4.29% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 10 | -0.89% | -0.18% | -0.71% | -4.08% |
| 6 | fwd0_ntsx | 2026-10-30 | 10 | -1.46% | -0.18% | -1.28% | -3.46% |
| 7 | fwd0_sso_ief | 2026-10-30 | 10 | -1.78% | -0.18% | -1.60% | -4.22% |
| 8 | fwd0_rssb | 2026-10-30 | 10 | -2.09% | -0.18% | -1.91% | -3.74% |
| 9 | fwd0_gde | 2026-10-30 | 10 | -2.24% | -0.18% | -2.06% | -5.70% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
