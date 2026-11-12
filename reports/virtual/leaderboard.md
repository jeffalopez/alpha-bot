# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | spy_vixtarget | 2026-10-30 | 8 | -0.00% | +0.54% | -0.54% | -4.37% |
| 2 | b1_gold | 2026-10-30 | 8 | -0.29% | +0.54% | -0.83% | -3.20% |
| 3 | sb2_core_gold | 2026-10-30 | 8 | -0.33% | +0.54% | -0.87% | -2.18% |
| 4 | top100_capweight | 2026-10-30 | 8 | -0.33% | +0.54% | -0.87% | -4.80% |
| 5 | ai_tilt_top100 | 2026-10-30 | 8 | -0.33% | +0.54% | -0.87% | -4.80% |
| 6 | etf_trend_sleeve | 2026-10-30 | 8 | -0.45% | +0.54% | -0.99% | -1.24% |
| 7 | b1_trend_blend | 2026-10-30 | 8 | -0.49% | +0.54% | -1.03% | -2.69% |
| 8 | core_portfolio | 2026-10-30 | 8 | -0.62% | +0.54% | -1.16% | -2.83% |
| 9 | b1_shy | 2026-10-30 | 8 | -0.64% | +0.54% | -1.18% | -4.22% |
| 10 | core_tranche | 2026-10-30 | 8 | -0.69% | +0.54% | -1.23% | -2.91% |
| 11 | fed_b1_control | 2026-11-03 | 6 | -1.01% | +0.72% | -1.73% | -4.22% |
| 12 | fed_dial_b1 | 2026-11-03 | 6 | -1.01% | +0.72% | -1.73% | -4.22% |
| 13 | spy_carver | 2026-10-30 | 8 | -1.06% | +0.54% | -1.60% | -4.17% |
| 14 | sb3_superbot | 2026-10-30 | 8 | -1.61% | +0.54% | -2.15% | -5.02% |
| 15 | core_growth | 2026-10-30 | 8 | -4.39% | +0.54% | -4.93% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_gde | 2026-10-30 | 8 | +0.76% | +0.54% | +0.21% | -3.54% |
| 2 | fwd0_scv_ijs | 2026-10-30 | 8 | +0.16% | +0.54% | -0.38% | -4.11% |
| 3 | fwd0_rsst | 2026-10-30 | 8 | -0.17% | +0.54% | -0.71% | -5.55% |
| 4 | fwd0_scv_avuv | 2026-10-30 | 8 | -0.22% | +0.54% | -0.76% | -4.08% |
| 5 | fwd0_ntsx | 2026-10-30 | 8 | -0.25% | +0.54% | -0.79% | -3.46% |
| 6 | fwd0_rssb | 2026-10-30 | 8 | -0.32% | +0.54% | -0.86% | -3.74% |
| 7 | fwd0_sso_ief | 2026-10-30 | 8 | -0.54% | +0.54% | -1.09% | -4.22% |
| 8 | fwd0_dbmf | 2026-10-30 | 8 | -1.28% | +0.54% | -1.82% | -3.64% |
| 9 | fwd0_kmlm | 2026-10-30 | 8 | -2.84% | +0.54% | -3.39% | -4.29% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
