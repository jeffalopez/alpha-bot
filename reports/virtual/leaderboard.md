# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | sb2_core_gold | 2026-10-30 | 4 | -1.19% | -3.01% | +1.82% | -2.12% |
| 2 | etf_trend_sleeve | 2026-10-30 | 4 | -1.21% | -3.01% | +1.80% | -1.21% |
| 3 | b1_gold | 2026-10-30 | 4 | -1.96% | -3.01% | +1.04% | -3.20% |
| 4 | b1_trend_blend | 2026-10-30 | 4 | -2.28% | -3.01% | +0.73% | -2.69% |
| 5 | core_portfolio | 2026-10-30 | 4 | -2.38% | -3.01% | +0.63% | -2.83% |
| 6 | core_tranche | 2026-10-30 | 4 | -2.42% | -3.01% | +0.59% | -2.91% |
| 7 | sb3_superbot | 2026-10-30 | 4 | -2.53% | -3.01% | +0.48% | -4.51% |
| 8 | spy_carver | 2026-10-30 | 4 | -3.34% | -3.01% | -0.33% | -4.17% |
| 9 | b1_shy | 2026-10-30 | 4 | -3.37% | -3.01% | -0.37% | -4.22% |
| 10 | spy_vixtarget | 2026-10-30 | 4 | -3.50% | -3.01% | -0.49% | -4.37% |
| 11 | fed_b1_control | 2026-11-03 | 2 | -3.81% | -2.83% | -0.98% | -4.22% |
| 12 | fed_dial_b1 | 2026-11-03 | 2 | -3.81% | -2.83% | -0.98% | -4.22% |
| 13 | top100_capweight | 2026-10-30 | 4 | -4.10% | -3.01% | -1.09% | -4.80% |
| 14 | ai_tilt_top100 | 2026-10-30 | 4 | -4.10% | -3.01% | -1.09% | -4.80% |
| 15 | core_growth | 2026-10-30 | 4 | -7.56% | -3.01% | -4.55% | -8.91% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_gde | 2026-10-30 | 4 | +0.58% | -3.01% | +3.59% | -2.69% |
| 2 | fwd0_rssb | 2026-10-30 | 4 | -2.52% | -3.01% | +0.49% | -3.68% |
| 3 | fwd0_ntsx | 2026-10-30 | 4 | -2.70% | -3.01% | +0.31% | -3.46% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 4 | -3.12% | -3.01% | -0.11% | -4.11% |
| 5 | fwd0_sso_ief | 2026-10-30 | 4 | -3.30% | -3.01% | -0.29% | -4.22% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 4 | -3.31% | -3.01% | -0.30% | -4.08% |
| 7 | fwd0_kmlm | 2026-10-30 | 4 | -3.40% | -3.01% | -0.40% | -3.40% |
| 8 | fwd0_dbmf | 2026-10-30 | 4 | -3.64% | -3.01% | -0.63% | -3.64% |
| 9 | fwd0_rsst | 2026-10-30 | 4 | -5.55% | -3.01% | -2.54% | -5.55% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
