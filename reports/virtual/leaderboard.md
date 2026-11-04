# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 2 | -0.36% | -0.18% | -0.18% | -0.36% |
| 2 | b1_trend_blend | 2026-10-30 | 2 | -0.52% | -0.18% | -0.34% | -0.64% |
| 3 | core_portfolio | 2026-10-30 | 2 | -0.54% | -0.18% | -0.36% | -0.67% |
| 4 | core_tranche | 2026-10-30 | 2 | -0.54% | -0.18% | -0.36% | -0.69% |
| 5 | sb2_core_gold | 2026-10-30 | 2 | -0.58% | -0.18% | -0.40% | -0.58% |
| 6 | spy_carver | 2026-10-30 | 2 | -0.68% | -0.18% | -0.50% | -0.96% |
| 7 | b1_shy | 2026-10-30 | 2 | -0.69% | -0.18% | -0.51% | -0.98% |
| 8 | b1_gold | 2026-10-30 | 2 | -0.70% | -0.18% | -0.52% | -0.80% |
| 9 | spy_vixtarget | 2026-10-30 | 2 | -0.71% | -0.18% | -0.53% | -1.01% |
| 10 | top100_capweight | 2026-10-30 | 2 | -0.84% | -0.18% | -0.66% | -1.31% |
| 11 | ai_tilt_top100 | 2026-10-30 | 2 | -0.84% | -0.18% | -0.66% | -1.31% |
| 12 | sb3_superbot | 2026-10-30 | 2 | -1.33% | -0.18% | -1.14% | -1.33% |
| 13 | core_growth | 2026-10-30 | 2 | -1.58% | -0.18% | -1.40% | -1.99% |
| 14 | next400_capweight | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 15 | ai_tilt_next400 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 16 | ai_tilt_top100_h3 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 17 | ai_q5_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 18 | ai_q1_top100 | 2026-11-30 | 0 | n/a | n/a | n/a | n/a |
| 19 | fed_b1_control | 2026-11-03 | 0 | n/a | n/a | n/a | n/a |
| 20 | fed_dial_b1 | 2026-11-03 | 0 | n/a | n/a | n/a | n/a |

## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | fwd0_kmlm | 2026-10-30 | 2 | -0.02% | -0.18% | +0.16% | -0.61% |
| 2 | fwd0_dbmf | 2026-10-30 | 2 | -0.14% | -0.18% | +0.04% | -0.85% |
| 3 | fwd0_rsst | 2026-10-30 | 2 | -0.52% | -0.18% | -0.34% | -1.29% |
| 4 | fwd0_scv_ijs | 2026-10-30 | 2 | -0.60% | -0.18% | -0.42% | -0.61% |
| 5 | fwd0_ntsx | 2026-10-30 | 2 | -0.72% | -0.18% | -0.54% | -0.77% |
| 6 | fwd0_scv_avuv | 2026-10-30 | 2 | -0.78% | -0.18% | -0.60% | -0.78% |
| 7 | fwd0_sso_ief | 2026-10-30 | 2 | -0.90% | -0.18% | -0.71% | -1.01% |
| 8 | fwd0_rssb | 2026-10-30 | 2 | -0.91% | -0.18% | -0.73% | -0.91% |
| 9 | fwd0_gde | 2026-10-30 | 2 | -1.21% | -0.18% | -1.03% | -1.21% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
