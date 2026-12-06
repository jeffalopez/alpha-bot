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

## Research engineer's reading (2026-11-04)

**Verdict: FAIL** (5 of 5 bars fail). Exploration, family `fomc_cycle` (new), 4 trials added, registry N = 677.

| Bar | Value | Pass |
|---|---|---|
| DEV @10 bps Sharpe(T-bill) > SPY's | −0.528 vs 0.613 | ❌ |
| DEV @10 bps vol-matched SPA p ≤ 0.10 | 1.000 (family of 1) | ❌ |
| DEV speed limit (absolute) | cost 0.688 Sharpe units vs limit 0.059 | ❌ |
| DEV @20 bps Sharpe(T-bill) > SPY's | −1.204 vs 0.612 | ❌ |
| PRE_DEV 1994-02-04 → 2015-12-31 @10 bps Sharpe(T-bill) > SPY's | 0.057 vs 0.404 | ❌ |

- **Replication before costs works; costs kill it.** Pre-cost Sharpe on the speed-limit basis: PRE_DEV **0.91**
  (the paper reports 0.88 gross, 1994–2015), DEV **0.24**, against SPY's 0.67 on DEV. So our calendar and data
  reproduce the paper in its own years, and the §7 caveat ("PRE_DEV fails → implementation differs") does not apply:
  PRE_DEV fails only because of costs. Turnover is ≈ 100× a year (≈ 50 switches between 100% SPY and 100% T-bills,
  each trading both legs), so 10 bps costs ≈ 0.69 Sharpe units, eleven times the speed limit.
- **After publication the premium is mostly gone even before costs** (DEV pre-cost 0.24 vs SPY 0.67). That fits the
  usual post-publication decay and the 2019 move to a press conference at every meeting. One window, 7 years: weak
  evidence on its own, but the cost wall settles it.
- Hard-rule 10 (too good to be true): not fired (DEV Sharpe negative).
- **For the bot:** trading in and out around the Fed's meeting calendar does not pay after costs, not even in the
  paper's own years, and after publication the edge is gone before costs too. Nothing changes for live or paper slots.
  A slow overlay (e.g. a B1 tilt only in week 0) would be a new idea with a new prereg; nothing here argues for it.
- **Evidence grade: B** (pre-registered exploration on our own free data; post-sample DEV window; one family member).
