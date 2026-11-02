# Research result: `core-lag1` → **PASS**

- Pre-registration: `research/prereg/core-lag1.md` (sha256 `0f7ce348a269`, committed in `b965e0ecf26d`); kind `exploration`, family `core_exec`
- Strategy `alpha_bot.strategies.rq_core_lag1:CoreLag1` params `{"cash_symbol": "CASH", "fdm": 1.131574531594665, "lag": 1, "slippage_bps": 5.0}`; free params none
- Code `add982e91811`, run 2026-11-02T06:34:52+00:00 on mac_sandbox; 8 registry rows (4 trials, the rest `rerun`); registry N = 566 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill >= core.sharpe_tbill -0.05 | ✅ | 0.6932 >= 0.6664 |
| PRE_DEV: abs_max_drawdown <= core.abs_max_drawdown × 1.15 | ✅ | 0.1100 <= 0.1193 |
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ✅ | 0.6932 > 0.3748 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| PRE_DEV: spa_p_volmatched <= 0.1 | ✅ | 0.0190 <= 0.1000 |
| DEV: sharpe_tbill >= core.sharpe_tbill -0.05 | ✅ | 0.7237 >= 0.6759 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.772 | 0.404 | 0.693 | 0.0609 | 0.0662 | -0.110 | -0.552 | 0.327 | 0.063 | pass | robustness_predev |
| core | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.796 | 0.404 | 0.716 | 0.0623 | 0.0662 | -0.104 | -0.552 | 0.336 | 0.072 | pass | rerun |
| main | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.795 | 0.404 | 0.717 | 0.0629 | 0.0663 | -0.108 | -0.552 | 0.339 | 0.072 | pass | stress |
| core | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.819 | 0.404 | 0.740 | 0.0643 | 0.0663 | -0.102 | -0.552 | 0.348 | 0.082 | pass | rerun |
| main | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.724 | 0.404 | 0.646 | 0.0568 | 0.0661 | -0.114 | -0.552 | 0.304 | 0.047 | pass | stress |
| core | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.749 | 0.404 | 0.670 | 0.0584 | 0.0661 | -0.108 | -0.552 | 0.313 | 0.055 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.871 | 0.672 | 0.724 | 0.0652 | 0.1159 | -0.109 | -0.337 | 0.116 | 0.139 | pass | exploration |
| core | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.874 | 0.672 | 0.726 | 0.0649 | 0.1159 | -0.114 | -0.337 | 0.117 | 0.141 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.019); members core, main
- Hansen SPA DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.079); members core, main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| core | PRE_DEV | 5 | 0.8189 / 0.8189 | 0.06433 / 0.06433 | -0.10183 / -0.10183 | None | ✅ |
| core | DEV | 10 | 0.8745 / 0.8745 | 0.06491 / 0.06491 | -0.11378 / -0.11378 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "e1b4bc494478ba3e", "PRE_DEV": "df887ddaa1c1e219"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: PASS.** PRE_DEV 2007-02..2015 @10 bps: one-session-late core excess Sharpe 0.693 vs core 0.716
(−0.023, bar −0.05 ✅); max DD 11.0% vs 10.4% (1.06×, bar 1.15× ✅); beats SPY's 0.375 ✅; speed limit ✅; family
`core_exec` SPA vol-matched p 0.019 ✅. DEV: 0.724 vs 0.726 ✅. Registry N 566 (+4). Hard-rule 10: DD < ⅓ of SPY's fires
mechanically for the multi-asset core; it is the audited R4-1 property (comparator reproduces its registry rows), not
new; not SUSPECT.
Meaning: the live core's evidence does not depend on same-day execution: a missed run that self-heals the next
session costs about 0.02 Sharpe. No change (and no forward test: it is a stress variant, not a candidate). Grade **B**.
