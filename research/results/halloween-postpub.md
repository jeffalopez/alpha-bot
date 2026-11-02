# Research result: `halloween-postpub` → **FAIL**

- Pre-registration: `research/prereg/halloween-postpub.md` (sha256 `f8b6a2b4de24`, committed in `0720afcaddd8`); kind `exploration`, family `halloween`
- Strategy `alpha_bot.strategies.rq_halloween_postpub:HalloweenPostPub` params `{"cash_symbol": "CASH"}`; free params none
- Code `1111ff612739`, run 2026-11-02T06:38:02+00:00 on mac_sandbox; 12 registry rows (12 trials, the rest `rerun`); registry N = 588 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.4537 > 0.4558 |
| PRE_DEV: abs_max_drawdown <= bench.abs_max_drawdown | ✅ | 0.3519 <= 0.5519 |
| PRE_DEV: spa_p_volmatched <= 0.1 | ❌ | 0.4315 <= 0.1000 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| INTL: sharpe_tbill > bench.sharpe_tbill in ≥ 5 countries | ❌ | 4/7 countries (need 5) |
| INTL: abs_max_drawdown <= bench.abs_max_drawdown in ≥ 5 countries | ✅ | 7/7 countries (need 5) |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 2003-01-02 → 2015-12-31 | 0.555 | 0.524 | 0.454 | 0.0652 | 0.0854 | -0.352 | -0.552 | 0.231 | 0.005 | pass | robustness_predev |
| main | PRE_DEV | 5 | 2003-01-02 → 2015-12-31 | 0.571 | 0.524 | 0.470 | 0.0674 | 0.0855 | -0.350 | -0.552 | 0.246 | 0.005 | pass | stress |
| main | PRE_DEV | 20 | 2003-01-02 → 2015-12-31 | 0.523 | 0.523 | 0.422 | 0.0608 | 0.0853 | -0.356 | -0.552 | 0.201 | 0.003 | pass | stress |
| main | INTL/EWJ | 10 | 2003-01-02 → 2022-12-30 | 0.289 | 0.324 | 0.205 | 0.0321 | 0.0469 | -0.310 | -0.545 | 0.223 | 0.000 | pass | robustness_intl |
| main | INTL/EWG | 10 | 2003-01-02 → 2022-12-30 | 0.432 | 0.378 | 0.364 | 0.0634 | 0.0660 | -0.397 | -0.631 | 0.320 | 0.000 | pass | robustness_intl |
| main | INTL/EWU | 10 | 2003-01-02 → 2022-12-30 | 0.407 | 0.326 | 0.331 | 0.0542 | 0.0496 | -0.425 | -0.640 | 0.404 | 0.000 | pass | robustness_intl |
| main | INTL/EWC | 10 | 2003-01-02 → 2022-12-30 | 0.436 | 0.468 | 0.359 | 0.0586 | 0.0827 | -0.427 | -0.608 | 0.161 | 0.000 | pass | robustness_intl |
| main | INTL/EWA | 10 | 2003-01-02 → 2022-12-30 | 0.453 | 0.462 | 0.390 | 0.0718 | 0.0930 | -0.455 | -0.670 | 0.188 | 0.000 | pass | robustness_intl |
| main | INTL/EWL | 10 | 2003-01-02 → 2022-12-30 | 0.549 | 0.517 | 0.462 | 0.0706 | 0.0865 | -0.327 | -0.516 | 0.217 | 0.001 | pass | robustness_intl |
| main | INTL/EWQ | 10 | 2003-01-02 → 2022-12-30 | 0.414 | 0.382 | 0.345 | 0.0598 | 0.0667 | -0.392 | -0.614 | 0.287 | 0.000 | pass | robustness_intl |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.414 | 0.672 | 0.342 | 0.0533 | 0.1159 | -0.337 | -0.337 | 0.069 | 0.011 | pass | exploration |
| main | DEEPHIST | 10 | 1928-01-31 → 1969-12-31 | 0.473 | 0.499 | 0.930 | 0.0561 | 0.0876 | -0.575 | -0.837 | n/a | n/a | n/a | robustness_deephist |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 0.431); members main
- Hansen SPA INTL: not computed (not computed for INTL (one series per country / monthly data))
- Hansen SPA DEV @10 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main
- Hansen SPA DEEPHIST: not computed (not computed for DEEPHIST (one series per country / monthly data))

Data fingerprints: `{"DEEPHIST": "e36e896363927098", "DEV": "17fad075f2d3d26d", "INTL/EWA": "35488f839cda6cc1", "INTL/EWC": "25f873031778316c", "INTL/EWG": "586024a9f4491ec3", "INTL/EWJ": "fd42a3515faf455e", "INTL/EWL": "4af3bc0323628e4c", "INTL/EWQ": "f067e47212e8ff48", "INTL/EWU": "0d6f97d9445773ac", "PRE_DEV": "56495a9e7501b9d5"}`
