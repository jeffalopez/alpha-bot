# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 5 | -1.24% | -2.70% | +1.46% | -1.24% |
| 2 | sb2_core_gold | 2026-10-30 | 5 | -1.24% | -2.70% | +1.46% | -2.18% |
| 3 | b1_gold | 2026-10-30 | 5 | -1.91% | -2.70% | +0.79% | -3.20% |
| 4 | b1_trend_blend | 2026-10-30 | 5 | -2.16% | -2.70% | +0.54% | -2.69% |
| 5 | core_portfolio | 2026-10-30 | 5 | -2.25% | -2.70% | +0.45% | -2.83% |
| 6 | core_tranche | 2026-10-30 | 5 | -2.28% | -2.70% | +0.42% | -2.91% |
| 7 | sb3_superbot | 2026-10-30 | 5 | -3.06% | -2.70% | -0.35% | -5.02% |
| 8 | spy_carver | 2026-10-30 | 5 | -3.09% | -2.70% | -0.38% | -4.17% |
| 9 | b1_shy | 2026-10-30 | 5 | -3.11% | -2.70% | -0.40% | -4.22% |
| 10 | spy_vixtarget | 2026-10-30 | 5 | -3.20% | -2.70% | -0.50% | -4.37% |
| 11 | fed_b1_control | 2026-11-03 | 3 | -3.54% | -2.53% | -1.02% | -4.22% |
| 12 | fed_dial_b1 | 2026-11-03 | 3 | -3.54% | -2.53% | -1.02% | -4.22% |
| 13 | top100_capweight | 2026-10-30 | 5 | -3.56% | -2.70% | -0.86% | -4.80% |
| 14 | ai_tilt_top100 | 2026-10-30 | 5 | -3.56% | -2.70% | -0.86% | -4.80% |
| 15 | core_growth | 2026-10-30 | 5 | -7.38% | -2.70% | -4.67% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_gde | 2026-10-30 | 5 | -0.30% | -2.70% | +2.41% | -3.54% |
| 2 | fwd0_dbmf | 2026-10-30 | 5 | -2.41% | -2.70% | +0.29% | -3.64% |
| 3 | fwd0_ntsx | 2026-10-30 | 5 | -2.58% | -2.70% | +0.12% | -3.46% |
| 4 | fwd0_rssb | 2026-10-30 | 5 | -2.59% | -2.70% | +0.12% | -3.74% |
| 5 | fwd0_scv_ijs | 2026-10-30 | 5 | -2.99% | -2.70% | -0.29% | -4.11% |
| 6 | fwd0_kmlm | 2026-10-30 | 5 | -3.01% | -2.70% | -0.31% | -3.40% |
| 7 | fwd0_sso_ief | 2026-10-30 | 5 | -3.11% | -2.70% | -0.41% | -4.22% |
| 8 | fwd0_scv_avuv | 2026-10-30 | 5 | -3.26% | -2.70% | -0.55% | -4.08% |
| 9 | fwd0_rsst | 2026-10-30 | 5 | -4.76% | -2.70% | -2.05% | -5.55% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
