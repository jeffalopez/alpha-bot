# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | sb2_core_gold | 2026-10-30 | 6 | +0.13% | -0.40% | +0.53% | -2.18% |
| 2 | b1_gold | 2026-10-30 | 6 | -0.09% | -0.40% | +0.31% | -3.20% |
| 3 | sb3_superbot | 2026-10-30 | 6 | -0.23% | -0.40% | +0.17% | -5.02% |
| 4 | etf_trend_sleeve | 2026-10-30 | 6 | -0.53% | -0.40% | -0.13% | -1.24% |
| 5 | b1_trend_blend | 2026-10-30 | 6 | -0.90% | -0.40% | -0.50% | -2.69% |
| 6 | spy_vixtarget | 2026-10-30 | 6 | -0.93% | -0.40% | -0.53% | -4.37% |
| 7 | core_portfolio | 2026-10-30 | 6 | -1.03% | -0.40% | -0.62% | -2.83% |
| 8 | core_tranche | 2026-10-30 | 6 | -1.11% | -0.40% | -0.71% | -2.91% |
| 9 | top100_capweight | 2026-10-30 | 6 | -1.28% | -0.40% | -0.88% | -4.80% |
| 10 | ai_tilt_top100 | 2026-10-30 | 6 | -1.28% | -0.40% | -0.88% | -4.80% |
| 11 | b1_shy | 2026-10-30 | 6 | -1.31% | -0.40% | -0.91% | -4.22% |
| 12 | spy_carver | 2026-10-30 | 6 | -1.66% | -0.40% | -1.26% | -4.17% |
| 13 | fed_b1_control | 2026-11-03 | 4 | -1.75% | -0.22% | -1.53% | -4.22% |
| 14 | fed_dial_b1 | 2026-11-03 | 4 | -1.75% | -0.22% | -1.53% | -4.22% |
| 15 | core_growth | 2026-10-30 | 6 | -5.26% | -0.40% | -4.86% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_gde | 2026-10-30 | 6 | +3.67% | -0.40% | +4.07% | -3.54% |
| 2 | fwd0_rssb | 2026-10-30 | 6 | -0.02% | -0.40% | +0.38% | -3.74% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 6 | -0.62% | -0.40% | -0.22% | -4.11% |
| 4 | fwd0_ntsx | 2026-10-30 | 6 | -0.69% | -0.40% | -0.29% | -3.46% |
| 5 | fwd0_sso_ief | 2026-10-30 | 6 | -0.97% | -0.40% | -0.57% | -4.22% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 6 | -1.00% | -0.40% | -0.60% | -4.08% |
| 7 | fwd0_rsst | 2026-10-30 | 6 | -2.76% | -0.40% | -2.36% | -5.55% |
| 8 | fwd0_dbmf | 2026-10-30 | 6 | -3.21% | -0.40% | -2.81% | -3.64% |
| 9 | fwd0_kmlm | 2026-10-30 | 6 | -4.29% | -0.40% | -3.89% | -4.29% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
