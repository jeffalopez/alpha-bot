# Research result: `fomc-cycle` → **FAIL**

- Pre-registration: `research/prereg/fomc-cycle.md` (sha256 `606b53cab8ef`, committed in `b47524f65db1`); kind `exploration`, family `fomc_cycle`
- Strategy `alpha_bot.strategies.rq_fomc_cycle:FomcCycleEvenWeeks` params `{"cash_symbol": "CASH"}`; free params none
- Code `e8ab41998338`, run 2026-11-04T23:28:06+00:00 on routine_sandbox; 4 registry rows (4 trials, the rest `rerun`); registry N = 677 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| DEV: sharpe_tbill > bench.sharpe_tbill | ❌ | -0.5283 > 0.6132 |
| DEV: spa_p_volmatched <= 0.1 | ❌ | 1.0000 <= 0.1000 |
| DEV: speed_limit_pass == 1 | ❌ | 0.0000 == 1.0000 |
| DEV @20 bps: sharpe_tbill > bench.sharpe_tbill | ❌ | -1.2042 > 0.6124 |
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.0568 > 0.4043 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | -0.451 | 0.672 | -0.528 | -0.0731 | 0.1159 | -0.465 | -0.337 | 0.000 | 0.000 | FAIL | exploration |
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | -0.107 | 0.672 | -0.184 | -0.0257 | 0.1160 | -0.288 | -0.337 | 0.001 | 0.000 | FAIL | stress |
| main | DEV | 20 | 2016-01-04 → 2022-12-30 | -1.128 | 0.671 | -1.204 | -0.1611 | 0.1157 | -0.727 | -0.337 | 0.000 | 0.000 | FAIL | stress |
| main | PRE_DEV | 10 | 1994-02-04 → 2015-12-31 | 0.239 | 0.541 | 0.057 | 0.0244 | 0.0894 | -0.462 | -0.552 | 0.006 | 0.000 | FAIL | robustness_predev |

## Gates (CLAUDE.md §6)

- Hansen SPA DEV @10 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main
- Hansen SPA PRE_DEV @10 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main

Data fingerprints: `{"DEV": "17fad075f2d3d26d", "PRE_DEV": "56495a9e7501b9d5"}`
