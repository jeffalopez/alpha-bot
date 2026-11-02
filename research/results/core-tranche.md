# Research result: `core-tranche` → **PASS**

- Pre-registration: `research/prereg/core-tranche.md` (sha256 `637aa3635900`, committed in `8a57895f1195`); kind `exploration`, family `core_exec`
- Strategy `alpha_bot.strategies.rq_core_tranche:CoreTranche` params `{"cash_symbol": "CASH", "fdm": 1.131574531594665, "n_tranches": 4, "slippage_bps": 5.0}`; free params ['n_tranches']
- Code `0ca39ad60844`, run 2026-11-02T06:36:28+00:00 on mac_sandbox; 14 registry rows (10 trials, the rest `rerun`); registry N = 576 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill >= core.sharpe_tbill -0.03 | ✅ | 0.7092 >= 0.6864 |
| PRE_DEV: abs_max_drawdown <= core.abs_max_drawdown × 1.05 | ✅ | 0.1084 <= 0.1090 |
| PRE_DEV: turnover <= core.turnover × 1.25 | ✅ | 3.7277 <= 4.6762 |
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ✅ | 0.7092 > 0.3748 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| PRE_DEV: spa_p_volmatched <= 0.1 | ✅ | 0.0210 <= 0.1000 |
| DEV: sharpe_tbill >= core.sharpe_tbill -0.05 | ✅ | 0.7211 >= 0.6759 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.788 | 0.404 | 0.709 | 0.0618 | 0.0662 | -0.108 | -0.552 | 0.333 | 0.071 | pass | robustness_predev |
| n_tranchesx0.75 | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.799 | 0.404 | 0.719 | 0.0626 | 0.0662 | -0.102 | -0.552 | 0.338 | 0.075 | pass | robustness_predev |
| n_tranchesx1.25 | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.786 | 0.404 | 0.707 | 0.0616 | 0.0662 | -0.109 | -0.552 | 0.331 | 0.070 | pass | robustness_predev |
| core | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.796 | 0.404 | 0.716 | 0.0623 | 0.0662 | -0.104 | -0.552 | 0.336 | 0.074 | pass | rerun |
| main | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.812 | 0.404 | 0.732 | 0.0638 | 0.0663 | -0.106 | -0.552 | 0.344 | 0.081 | pass | stress |
| n_tranchesx0.75 | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.821 | 0.404 | 0.742 | 0.0645 | 0.0663 | -0.100 | -0.552 | 0.349 | 0.085 | pass | stress |
| n_tranchesx1.25 | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.810 | 0.404 | 0.730 | 0.0636 | 0.0663 | -0.107 | -0.552 | 0.343 | 0.080 | pass | stress |
| core | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.819 | 0.404 | 0.740 | 0.0643 | 0.0663 | -0.102 | -0.552 | 0.348 | 0.084 | pass | rerun |
| main | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.742 | 0.404 | 0.663 | 0.0578 | 0.0661 | -0.113 | -0.552 | 0.310 | 0.054 | pass | stress |
| n_tranchesx0.75 | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.753 | 0.404 | 0.674 | 0.0587 | 0.0661 | -0.106 | -0.552 | 0.315 | 0.058 | pass | stress |
| n_tranchesx1.25 | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.740 | 0.404 | 0.660 | 0.0576 | 0.0661 | -0.114 | -0.552 | 0.308 | 0.054 | pass | stress |
| core | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.749 | 0.404 | 0.670 | 0.0584 | 0.0661 | -0.108 | -0.552 | 0.313 | 0.057 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.868 | 0.672 | 0.721 | 0.0650 | 0.1159 | -0.125 | -0.337 | 0.112 | 0.141 | pass | exploration |
| core | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.874 | 0.672 | 0.726 | 0.0649 | 0.1159 | -0.114 | -0.337 | 0.117 | 0.144 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 6 family series: p(SPA_c) = 1.000 (vol-matched 0.021); members core, main, n_tranchesx0.75, n_tranchesx1.25, registry:core_lag1#0e1dac94a8ba0324, registry:core_portfolio#1778bc42d96bd7f2
- Hansen SPA DEV @10 bps over 4 family series: p(SPA_c) = 1.000 (vol-matched 0.095); members core, main, registry:core_lag1#90bd992c59268946, registry:core_portfolio#51025d89a7ed0a0b

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| core | PRE_DEV | 10 | 0.7957 / 0.7957 | 0.06233 / 0.06233 | -0.10378 / -0.10378 | True | ✅ |
| core | PRE_DEV | 5 | 0.8189 / 0.8189 | 0.06433 / 0.06433 | -0.10183 / -0.10183 | True | ✅ |
| core | PRE_DEV | 20 | 0.7494 / 0.7494 | 0.05838 / 0.05838 | -0.10777 / -0.10777 | True | ✅ |
| core | DEV | 10 | 0.8745 / 0.8745 | 0.06491 / 0.06491 | -0.11378 / -0.11378 | True | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "e1b4bc494478ba3e", "PRE_DEV": "df887ddaa1c1e219"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: PASS (non-inferiority).** PRE_DEV 2007-02..2015 @10 bps: tranched core excess Sharpe 0.709 vs core 0.716
(−0.007, bar −0.03 ✅); max DD 10.8% vs 10.4% (1.04×, bar 1.05× ✅); turnover 3.73 vs 3.74/yr ✅; beats SPY ✅; speed
limit ✅; family SPA vol-matched p 0.021 ✅ (6 members incl. core-lag1). DEV: 0.721 vs 0.726 ✅. Plateau: 3 tranches 0.719,
5 tranches 0.707: both clear the Sharpe bar (robust to N). Registry N 576 (+10). Hard-rule 10: as core-lag1 (audited
core property, not SUSPECT).
Meaning: splitting the trend sleeve into 4 staggered tranches changed nothing measurable on 2007–15 or 2016–22, so
rebalance-date luck is not a material part of the core's record. It is a candidate execution change with no
measured benefit; added as virtual `core_tranche` to watch forward; the live core stays as is. Grade **B**.
