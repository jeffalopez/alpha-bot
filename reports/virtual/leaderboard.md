# Virtual forward tests: leaderboard

Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).

| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |
|---:|---|---|---:|---:|---:|---:|---:|
| 1 | etf_trend_sleeve | 2026-10-30 | 1 | -0.32% | -0.48% | +0.16% | -0.32% |
| 2 | sb2_core_gold | 2026-10-30 | 1 | -0.56% | -0.48% | -0.08% | -0.56% |
| 3 | b1_trend_blend | 2026-10-30 | 1 | -0.64% | -0.48% | -0.16% | -0.64% |
| 4 | core_portfolio | 2026-10-30 | 1 | -0.67% | -0.48% | -0.19% | -0.67% |
| 5 | core_tranche | 2026-10-30 | 1 | -0.69% | -0.48% | -0.21% | -0.69% |
| 6 | b1_gold | 2026-10-30 | 1 | -0.80% | -0.48% | -0.32% | -0.80% |
| 7 | sb3_superbot | 2026-10-30 | 1 | -0.95% | -0.48% | -0.47% | -0.95% |
| 8 | spy_carver | 2026-10-30 | 1 | -0.96% | -0.48% | -0.48% | -0.96% |
| 9 | b1_shy | 2026-10-30 | 1 | -0.98% | -0.48% | -0.50% | -0.98% |
| 10 | spy_vixtarget | 2026-10-30 | 1 | -1.01% | -0.48% | -0.53% | -1.01% |
| 11 | top100_capweight | 2026-10-30 | 1 | -1.31% | -0.48% | -0.83% | -1.31% |
| 12 | ai_tilt_top100 | 2026-10-30 | 1 | -1.31% | -0.48% | -0.83% | -1.31% |
| 13 | core_growth | 2026-10-30 | 1 | -1.99% | -0.48% | -1.51% | -1.99% |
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
| 1 | fwd0_kmlm | 2026-10-30 | 1 | -0.61% | -0.48% | -0.13% | -0.61% |
| 2 | fwd0_rssb | 2026-10-30 | 1 | -0.61% | -0.48% | -0.13% | -0.61% |
| 3 | fwd0_scv_ijs | 2026-10-30 | 1 | -0.61% | -0.48% | -0.13% | -0.61% |
| 4 | fwd0_scv_avuv | 2026-10-30 | 1 | -0.76% | -0.48% | -0.29% | -0.76% |
| 5 | fwd0_ntsx | 2026-10-30 | 1 | -0.77% | -0.48% | -0.29% | -0.77% |
| 6 | fwd0_dbmf | 2026-10-30 | 1 | -0.85% | -0.48% | -0.37% | -0.85% |
| 7 | fwd0_sso_ief | 2026-10-30 | 1 | -1.01% | -0.48% | -0.53% | -1.01% |
| 8 | fwd0_gde | 2026-10-30 | 1 | -1.10% | -0.48% | -0.62% | -1.10% |
| 9 | fwd0_rsst | 2026-10-30 | 1 | -1.29% | -0.48% | -0.81% | -1.29% |

Not running yet:

- `fwd0_aqmix`: AQMIX is a mutual fund, not on Alpaca (assets endpoint, 2026-11-01); fwd0_kmlm tracks managed futures instead
- `quality_core`: runs on paper slot3 instead (virtual runner has no top-500 universe)
- `smallmid_composite`: runs on paper slot6 instead (virtual runner has no rank-band universe)
- `stmom_top500_long`: runs on paper slot2 instead (virtual runner has no top-500 universe)
