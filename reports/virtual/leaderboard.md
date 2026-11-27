# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 18 | -2.70% | -5.16% | +2.46% | -3.81% |
| 2 | core_tranche | 2026-10-30 | 18 | -3.55% | -5.16% | +1.61% | -5.65% |
| 3 | core_portfolio | 2026-10-30 | 18 | -3.70% | -5.16% | +1.46% | -5.86% |
| 4 | b1_trend_blend | 2026-10-30 | 18 | -3.77% | -5.16% | +1.40% | -5.92% |
| 5 | spy_carver | 2026-10-30 | 18 | -4.08% | -5.16% | +1.08% | -6.83% |
| 6 | b1_shy | 2026-10-30 | 18 | -4.85% | -5.16% | +0.32% | -8.04% |
| 7 | sb2_core_gold | 2026-10-30 | 18 | -4.86% | -5.16% | +0.30% | -7.42% |
| 8 | fed_b1_control | 2026-11-03 | 16 | -5.26% | -4.99% | -0.27% | -8.05% |
| 9 | spy_vixtarget | 2026-10-30 | 18 | -5.62% | -5.16% | -0.46% | -9.95% |
| 10 | b1_gold | 2026-10-30 | 18 | -5.76% | -5.16% | -0.60% | -9.10% |
| 11 | fed_dial_b1 | 2026-11-03 | 16 | -5.96% | -4.99% | -0.97% | -7.56% |
| 12 | top100_capweight | 2026-10-30 | 18 | -6.56% | -5.16% | -1.40% | -10.75% |
| 13 | ai_tilt_top100 | 2026-10-30 | 18 | -6.56% | -5.16% | -1.40% | -10.75% |
| 14 | sb3_superbot | 2026-10-30 | 18 | -10.00% | -5.16% | -4.84% | -15.02% |
| 15 | core_growth | 2026-10-30 | 18 | -11.14% | -5.16% | -5.98% | -16.01% |
| 16 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 20 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_dbmf | 2026-10-30 | 18 | -2.32% | -5.16% | +2.84% | -3.64% |
| 2 | fwd0_kmlm | 2026-10-30 | 18 | -4.19% | -5.16% | +0.97% | -4.29% |
| 3 | fwd0_ntsx | 2026-10-30 | 18 | -4.79% | -5.16% | +0.37% | -8.80% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 18 | -5.04% | -5.16% | +0.13% | -9.46% |
| 5 | fwd0_rssb | 2026-10-30 | 18 | -5.29% | -5.16% | -0.13% | -10.13% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 18 | -5.37% | -5.16% | -0.21% | -9.49% |
| 7 | fwd0_sso_ief | 2026-10-30 | 18 | -5.66% | -5.16% | -0.50% | -9.74% |
| 8 | fwd0_rsst | 2026-10-30 | 18 | -6.52% | -5.16% | -1.36% | -10.24% |
| 9 | fwd0_gde | 2026-10-30 | 18 | -12.97% | -5.16% | -7.81% | -20.26% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
