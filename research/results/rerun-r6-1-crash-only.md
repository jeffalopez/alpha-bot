# Research result: `rerun-r6-1-crash-only` → **FAIL**

- Pre-registration: `research/prereg/rerun_r6_1_crash_only.md` (sha256 `173c1ad7bd9a`, committed in `8e21627e2e49`); kind `rerun`, family `r6_crash_only`; re-run of `research/prereg/round6_crash_only.md`
- Strategy `alpha_bot.strategies.round6:SpyCrashOnly` params `{"cash_symbol": "CASH"}`; free params ['v_hi', 'v_target']
- Code `0a9af3c171da`, run 2026-11-01T22:41:22+00:00 on local; 24 registry rows (0 trials, the rest `rerun`); registry N = 426 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill >= bench.sharpe_tbill | ✅ | 0.4348 >= 0.4073 |
| PRE_DEV: sharpe_tbill >= b1.sharpe_tbill -0.05 | ✅ | 0.4348 >= 0.3742 |
| PRE_DEV: sharpe >= bench.sharpe | ✅ | 0.6045 >= 0.5478 |
| PRE_DEV: sharpe >= b1.sharpe -0.05 | ✅ | 0.6045 >= 0.5673 |
| PRE_DEV: cagr >= bench.cagr -0.005 | ✅ | 0.0858 >= 0.0844 |
| PRE_DEV: abs_max_drawdown <= bench.abs_max_drawdown × 0.8 | ❌ | 0.5012 <= 0.4415 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| INTL: sharpe_tbill > bench.sharpe_tbill in ≥ 5 countries | ❌ | 2/7 countries (need 5) |
| INTL: sharpe > bench.sharpe in ≥ 5 countries | ❌ | 2/7 countries (need 5) |
| INTL: cagr >= bench.cagr -0.01 in ≥ 5 countries | ✅ | 5/7 countries (need 5) |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.605 | 0.548 | 0.435 | 0.0858 | 0.0894 | -0.501 | -0.552 | 0.261 | 0.000 | pass | rerun |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.000 | pass | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.610 | 0.548 | 0.440 | 0.0867 | 0.0895 | -0.498 | -0.552 | 0.280 | 0.000 | pass | rerun |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.000 | pass | rerun |
| main | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.594 | 0.548 | 0.424 | 0.0840 | 0.0894 | -0.508 | -0.552 | 0.224 | 0.000 | pass | rerun |
| b1 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.599 | 0.548 | 0.406 | 0.0757 | 0.0894 | -0.460 | -0.552 | 0.104 | 0.000 | pass | rerun |
| main | INTL/EWJ | 10 | 2000-01-03 → 2022-12-30 | 0.110 | 0.146 | 0.024 | 0.0034 | 0.0082 | -0.585 | -0.589 | 0.222 | 0.000 | pass | rerun |
| b1 | INTL/EWJ | 10 | 2000-01-03 → 2022-12-30 | 0.146 | 0.146 | 0.045 | 0.0107 | 0.0082 | -0.477 | -0.589 | 0.314 | 0.000 | pass | rerun |
| main | INTL/EWG | 10 | 2000-01-03 → 2022-12-30 | 0.175 | 0.221 | 0.094 | 0.0152 | 0.0238 | -0.604 | -0.676 | 0.154 | 0.000 | pass | rerun |
| b1 | INTL/EWG | 10 | 2000-01-03 → 2022-12-30 | 0.192 | 0.221 | 0.095 | 0.0181 | 0.0238 | -0.524 | -0.676 | 0.170 | 0.000 | pass | rerun |
| main | INTL/EWU | 10 | 2000-01-03 → 2022-12-30 | 0.178 | 0.218 | 0.090 | 0.0159 | 0.0238 | -0.472 | -0.640 | 0.175 | 0.000 | pass | rerun |
| b1 | INTL/EWU | 10 | 2000-01-03 → 2022-12-30 | 0.169 | 0.218 | 0.066 | 0.0142 | 0.0238 | -0.406 | -0.640 | 0.147 | 0.000 | pass | rerun |
| main | INTL/EWC | 10 | 2000-01-03 → 2022-12-30 | 0.399 | 0.374 | 0.312 | 0.0568 | 0.0612 | -0.461 | -0.608 | 0.223 | 0.000 | pass | rerun |
| b1 | INTL/EWC | 10 | 2000-01-03 → 2022-12-30 | 0.442 | 0.374 | 0.340 | 0.0576 | 0.0612 | -0.386 | -0.608 | 0.215 | 0.000 | pass | rerun |
| main | INTL/EWA | 10 | 2000-01-03 → 2022-12-30 | 0.373 | 0.410 | 0.292 | 0.0546 | 0.0773 | -0.432 | -0.670 | 0.074 | 0.000 | pass | rerun |
| b1 | INTL/EWA | 10 | 2000-01-03 → 2022-12-30 | 0.417 | 0.410 | 0.321 | 0.0560 | 0.0773 | -0.336 | -0.670 | 0.079 | 0.000 | pass | rerun |
| main | INTL/EWL | 10 | 2000-01-03 → 2022-12-30 | 0.432 | 0.382 | 0.340 | 0.0609 | 0.0599 | -0.433 | -0.516 | 0.334 | 0.000 | pass | rerun |
| b1 | INTL/EWL | 10 | 2000-01-03 → 2022-12-30 | 0.433 | 0.382 | 0.328 | 0.0546 | 0.0599 | -0.368 | -0.516 | 0.198 | 0.000 | pass | rerun |
| main | INTL/EWQ | 10 | 2000-01-03 → 2022-12-30 | 0.235 | 0.275 | 0.153 | 0.0269 | 0.0383 | -0.497 | -0.614 | 0.127 | 0.000 | pass | rerun |
| b1 | INTL/EWQ | 10 | 2000-01-03 → 2022-12-30 | 0.219 | 0.275 | 0.122 | 0.0225 | 0.0383 | -0.447 | -0.614 | 0.094 | 0.000 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.734 | 0.672 | 0.662 | 0.1072 | 0.1159 | -0.235 | -0.337 | 0.304 | 0.031 | pass | rerun |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.034 | pass | rerun |
| main | DEEPHIST | 10 | 1970-01-31 → 1992-12-31 | 0.720 | 0.734 | 0.259 | 0.1102 | 0.1137 | -0.453 | -0.465 | n/a | n/a | n/a | rerun |
| b1 | DEEPHIST | 10 | 1970-01-31 → 1992-12-31 | 0.755 | 0.734 | 0.268 | 0.1107 | 0.1137 | -0.410 | -0.465 | n/a | n/a | n/a | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.156); members b1, main
- Hansen SPA INTL: not computed (not computed for INTL (one series per country / monthly data))
- Hansen SPA DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.285); members b1, main
- Hansen SPA DEEPHIST: not computed (not computed for DEEPHIST (one series per country / monthly data))

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 0.6045 / 0.6045 | 0.08576 / 0.08576 | -0.50124 / -0.50124 | True | ✅ |
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | True | ✅ |
| main | PRE_DEV | 5 | 0.6098 / 0.6098 | 0.08667 / 0.08667 | -0.49757 / -0.49757 | True | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | True | ✅ |
| main | PRE_DEV | 20 | 0.5939 / 0.5939 | 0.08396 / 0.08396 | -0.50849 / -0.50849 | True | ✅ |
| b1 | PRE_DEV | 20 | 0.5994 / 0.5994 | 0.07567 / 0.07567 | -0.45951 / -0.45951 | True | ✅ |
| main | INTL/EWJ | 10 | 0.1100 / 0.1100 | 0.00340 / 0.00340 | -0.58475 / -0.58475 | True | ✅ |
| b1 | INTL/EWJ | 10 | 0.1462 / 0.1462 | 0.01068 / 0.01068 | -0.47660 / -0.47660 | True | ✅ |
| main | INTL/EWG | 10 | 0.1751 / 0.1751 | 0.01522 / 0.01522 | -0.60427 / -0.60427 | True | ✅ |
| b1 | INTL/EWG | 10 | 0.1922 / 0.1922 | 0.01811 / 0.01811 | -0.52411 / -0.52411 | True | ✅ |
| main | INTL/EWU | 10 | 0.1781 / 0.1781 | 0.01594 / 0.01594 | -0.47178 / -0.47178 | True | ✅ |
| b1 | INTL/EWU | 10 | 0.1692 / 0.1692 | 0.01422 / 0.01422 | -0.40578 / -0.40578 | True | ✅ |
| main | INTL/EWC | 10 | 0.3986 / 0.3986 | 0.05679 / 0.05679 | -0.46133 / -0.46133 | True | ✅ |
| b1 | INTL/EWC | 10 | 0.4420 / 0.4420 | 0.05759 / 0.05759 | -0.38624 / -0.38624 | True | ✅ |
| main | INTL/EWA | 10 | 0.3726 / 0.3726 | 0.05463 / 0.05463 | -0.43197 / -0.43197 | True | ✅ |
| b1 | INTL/EWA | 10 | 0.4168 / 0.4168 | 0.05604 / 0.05604 | -0.33611 / -0.33611 | True | ✅ |
| main | INTL/EWL | 10 | 0.4316 / 0.4316 | 0.06088 / 0.06088 | -0.43268 / -0.43268 | True | ✅ |
| b1 | INTL/EWL | 10 | 0.4328 / 0.4328 | 0.05458 / 0.05458 | -0.36848 / -0.36848 | True | ✅ |
| main | INTL/EWQ | 10 | 0.2354 / 0.2354 | 0.02689 / 0.02689 | -0.49743 / -0.49743 | True | ✅ |
| b1 | INTL/EWQ | 10 | 0.2193 / 0.2193 | 0.02249 / 0.02249 | -0.44727 / -0.44727 | True | ✅ |
| main | DEV | 10 | 0.7340 / 0.7340 | 0.10725 / 0.10725 | -0.23528 / -0.23528 | True | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | True | ✅ |
| main | DEEPHIST | 10 | 0.7196 / 0.7196 | 0.11017 / 0.11017 | -0.45330 / -0.45330 | None | ✅ |
| b1 | DEEPHIST | 10 | 0.7549 / 0.7549 | 0.11067 / 0.11067 | -0.40962 / -0.40962 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEEPHIST": "69fc452412cb532e", "DEV": "17fad075f2d3d26d", "INTL/EWA": "35488f839cda6cc1", "INTL/EWC": "25f873031778316c", "INTL/EWG": "586024a9f4491ec3", "INTL/EWJ": "fd42a3515faf455e", "INTL/EWL": "4af3bc0323628e4c", "INTL/EWQ": "f067e47212e8ff48", "INTL/EWU": "0d6f97d9445773ac", "PRE_DEV": "56495a9e7501b9d5"}`
