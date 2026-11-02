# Research result: `country-mom` → **FAIL**

- Pre-registration: `research/prereg/country-mom.md` (sha256 `58df3fddfc0a`, committed in `402c25cfe3ca`); kind `exploration`, family `country_mom`
- Strategy `alpha_bot.strategies.rq_country_mom:CountryMomentum` params `{"cash_symbol": "CASH", "lookback": 252, "skip": 21, "top_n": 3}`; free params ['top_n']
- Code `340658d04286`, run 2026-11-02T06:41:28+00:00 on mac_sandbox; 10 registry rows (10 trials, the rest `rerun`); registry N = 606 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ✅ | 0.3897 > 0.3269 |
| PRE_DEV: spa_p <= 0.1 | ❌ | 0.4245 <= 0.1000 |
| PRE_DEV: speed_limit_pass == 1 | ❌ | 0.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1997-04-30 → 2015-12-31 | 0.519 | 0.436 | 0.390 | 0.0768 | 0.0701 | -0.347 | -0.552 | 0.504 | 0.001 | FAIL | robustness_predev |
| top_nx0.75 | PRE_DEV | 10 | 1997-04-30 → 2015-12-31 | 0.540 | 0.436 | 0.420 | 0.0859 | 0.0701 | -0.393 | -0.552 | 0.608 | 0.001 | FAIL | robustness_predev |
| top_nx1.25 | PRE_DEV | 10 | 1997-04-30 → 2015-12-31 | 0.543 | 0.436 | 0.406 | 0.0772 | 0.0701 | -0.290 | -0.552 | 0.490 | 0.001 | FAIL | robustness_predev |
| main | PRE_DEV | 5 | 1997-04-30 → 2015-12-31 | 0.535 | 0.436 | 0.406 | 0.0798 | 0.0701 | -0.344 | -0.552 | 0.532 | 0.001 | FAIL | stress |
| top_nx0.75 | PRE_DEV | 5 | 1997-04-30 → 2015-12-31 | 0.558 | 0.436 | 0.438 | 0.0894 | 0.0701 | -0.390 | -0.552 | 0.638 | 0.001 | FAIL | stress |
| top_nx1.25 | PRE_DEV | 5 | 1997-04-30 → 2015-12-31 | 0.557 | 0.436 | 0.420 | 0.0796 | 0.0701 | -0.289 | -0.552 | 0.513 | 0.001 | FAIL | stress |
| main | PRE_DEV | 20 | 1997-04-30 → 2015-12-31 | 0.486 | 0.436 | 0.357 | 0.0709 | 0.0701 | -0.353 | -0.552 | 0.448 | 0.000 | FAIL | stress |
| top_nx0.75 | PRE_DEV | 20 | 1997-04-30 → 2015-12-31 | 0.505 | 0.436 | 0.385 | 0.0790 | 0.0701 | -0.400 | -0.552 | 0.547 | 0.000 | FAIL | stress |
| top_nx1.25 | PRE_DEV | 20 | 1997-04-30 → 2015-12-31 | 0.515 | 0.436 | 0.378 | 0.0724 | 0.0701 | -0.293 | -0.552 | 0.445 | 0.001 | FAIL | stress |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.390 | 0.672 | 0.321 | 0.0509 | 0.1159 | -0.328 | -0.337 | 0.050 | 0.011 | FAIL | exploration |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 3 family series: p(SPA_c) = 0.424 (vol-matched 0.314); members main, top_nx0.75, top_nx1.25
- Hansen SPA DEV @10 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main

Data fingerprints: `{"DEV": "7eef7d74f522c73b", "PRE_DEV": "d532ab329c3666cf"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: FAIL.** PRE_DEV 1997-04..2015 @10 bps: excess-of-T-bill Sharpe 0.390 > SPY 0.327 ✅; **family SPA p 0.42
❌**; **speed limit ❌** (excess basis: pre-cost excess Sharpe vs SPY only 0.035, cost at 10 bps 0.033 vs the 0.009 limit; turnover 5.5×/yr). Plateau: top 2 0.420,
top 4 0.406 (both > SPY). DEV report: Sharpe 0.390 vs 0.672. Registry N 606 (+10). Hard-rule 10: no flag.
Meaning: rotating into the 3 strongest of 8 developed markets was slightly better than SPY before 2016 but too costly
and too noisy to count, and clearly worse after. No rotation sleeve. Grade **C**.
