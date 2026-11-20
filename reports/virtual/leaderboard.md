# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 14 | -2.72% | -5.27% | +2.56% | -2.72% |
| 2 | core_tranche | 2026-10-30 | 14 | -3.64% | -5.27% | +1.63% | -4.12% |
| 3 | core_portfolio | 2026-10-30 | 14 | -3.78% | -5.27% | +1.49% | -4.22% |
| 4 | b1_trend_blend | 2026-10-30 | 14 | -3.80% | -5.27% | +1.47% | -4.20% |
| 5 | spy_carver | 2026-10-30 | 14 | -4.30% | -5.27% | +0.97% | -5.13% |
| 6 | sb2_core_gold | 2026-10-30 | 14 | -4.51% | -5.27% | +0.76% | -5.42% |
| 7 | b1_shy | 2026-10-30 | 14 | -4.96% | -5.27% | +0.32% | -5.79% |
| 8 | fed_b1_control | 2026-11-03 | 12 | -5.32% | -5.10% | -0.21% | -5.72% |
| 9 | b1_gold | 2026-10-30 | 14 | -5.38% | -5.27% | -0.10% | -6.57% |
| 10 | spy_vixtarget | 2026-10-30 | 14 | -5.73% | -5.27% | -0.46% | -6.58% |
| 11 | fed_dial_b1 | 2026-11-03 | 12 | -5.83% | -5.10% | -0.73% | -6.24% |
| 12 | top100_capweight | 2026-10-30 | 14 | -6.24% | -5.27% | -0.96% | -6.93% |
| 13 | ai_tilt_top100 | 2026-10-30 | 14 | -6.24% | -5.27% | -0.96% | -6.93% |
| 14 | sb3_superbot | 2026-10-30 | 14 | -9.72% | -5.27% | -4.45% | -11.55% |
| 15 | core_growth | 2026-10-30 | 14 | -11.30% | -5.27% | -6.03% | -12.59% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 14 | -1.43% | -5.27% | +3.84% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 14 | -2.81% | -5.27% | +2.46% | -4.29% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 14 | -5.45% | -5.27% | -0.17% | -6.41% |
| 4 | fwd0_ntsx | 2026-10-30 | 14 | -5.71% | -5.27% | -0.44% | -6.45% |
| 5 | fwd0_scv_avuv | 2026-10-30 | 14 | -5.79% | -5.27% | -0.52% | -6.55% |
| 6 | fwd0_rsst | 2026-10-30 | 14 | -6.05% | -5.27% | -0.78% | -6.31% |
| 7 | fwd0_sso_ief | 2026-10-30 | 14 | -6.23% | -5.27% | -0.96% | -7.12% |
| 8 | fwd0_rssb | 2026-10-30 | 14 | -6.57% | -5.27% | -1.30% | -7.69% |
| 9 | fwd0_gde | 2026-10-30 | 14 | -11.48% | -5.27% | -6.21% | -14.61% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
