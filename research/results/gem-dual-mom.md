# Research result: `gem-dual-mom` → **FAIL**

- Pre-registration: `research/prereg/gem-dual-mom.md` (sha256 `0e675773db4a`, committed in `1114cf68b9fc`); kind `exploration`, family `dual_momentum`
- Strategy `alpha_bot.strategies.rq_gem_dual_mom:GemDualMomentum` params `{"bond_symbol": "AGG", "cash_symbol": "CASH", "intl_symbol": "EFA", "lookback": 252, "us_symbol": "SPY"}`; free params none
- Code `618ee076e846`, run 2026-11-02T06:40:38+00:00 on mac_sandbox; 4 registry rows (4 trials, the rest `rerun`); registry N = 596 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ✅ | 0.5464 > 0.3037 |
| PRE_DEV: cagr >= bench.cagr -0.005 | ✅ | 0.0981 >= 0.0599 |
| PRE_DEV: abs_max_drawdown <= bench.abs_max_drawdown × 0.8 | ✅ | 0.2345 <= 0.4415 |
| PRE_DEV: spa_p <= 0.1 | ❌ | 0.2330 <= 0.1000 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1997-06-30 → 2015-12-31 | 0.689 | 0.411 | 0.546 | 0.0981 | 0.0649 | -0.235 | -0.552 | 0.714 | 0.006 | pass | robustness_predev |
| main | PRE_DEV | 5 | 1997-06-30 → 2015-12-31 | 0.698 | 0.411 | 0.555 | 0.0996 | 0.0649 | -0.234 | -0.552 | 0.726 | 0.007 | pass | stress |
| main | PRE_DEV | 20 | 1997-06-30 → 2015-12-31 | 0.672 | 0.411 | 0.529 | 0.0952 | 0.0648 | -0.236 | -0.552 | 0.691 | 0.005 | pass | stress |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.371 | 0.672 | 0.303 | 0.0486 | 0.1159 | -0.337 | -0.337 | 0.032 | 0.009 | FAIL | exploration |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 1 family series: p(SPA_c) = 0.233 (vol-matched 0.048); members main
- Hansen SPA DEV @10 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main

Data fingerprints: `{"DEV": "fe80b5aaaf03697e", "PRE_DEV": "9343ae0cd0a50cda"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: FAIL (SPA).** PRE_DEV 1997-06..2015 @10 bps: excess-of-T-bill Sharpe 0.546 > SPY 0.304 ✅; CAGR 9.8% ≥ SPY
6.0% − 0.5 pp ✅; max DD 23.5% ≤ 0.8× SPY's 55.2% ✅; speed limit ✅; **SPA vs SPY raw p = 0.23 > 0.10 ❌** (vol-matched
0.048). DEV report: Sharpe 0.371 vs SPY 0.672, CAGR 4.9% vs 11.6%. Registry N 596 (+4). Hard-rule
10: no flag.
Meaning: GEM looked good on 1997–2015 (two slow bears it sidestepped) but the return edge is not statistically
distinguishable from luck and it lagged badly on 2016–22; it overlaps the core's trend sleeve. It stays out. Grade
**C**.
