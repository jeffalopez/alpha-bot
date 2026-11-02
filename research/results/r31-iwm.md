# Research result: `r31-iwm` → **FAIL**

- Pre-registration: `research/prereg/r31-iwm.md` (sha256 `42f24e19c18b`, committed in `86186351b19d`); kind `exploration`, family `r3_spy_carver`
- Strategy `alpha_bot.strategies.rq_r31_iwm:R31Iwm` params `{"band": 0.1, "cash_symbol": "CASH", "fdm": 1.131574531594665, "fdm_end": "1993-01-29", "sigma_target": 0.16, "symbol": "IWM", "trend_weight": 0.5, "vol_window": 20}`; free params none
- Code `b661f3ffbf11`, run 2026-11-02T06:39:51+00:00 on mac_sandbox; 8 registry rows (4 trials, the rest `rerun`); registry N = 592 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > iwm.sharpe_tbill | ❌ | 0.3683 > 0.3784 |
| PRE_DEV: abs_max_drawdown <= iwm.abs_max_drawdown × 0.7 | ✅ | 0.2713 <= 0.4105 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.588 | 0.548 | 0.368 | 0.0658 | 0.0894 | -0.271 | -0.552 | 0.143 | 0.000 | pass | robustness_predev |
| iwm | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.500 | 0.548 | 0.378 | 0.0891 | 0.0894 | -0.586 | -0.552 | 0.597 | 0.000 | pass | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.606 | 0.548 | 0.386 | 0.0680 | 0.0895 | -0.266 | -0.552 | 0.160 | 0.001 | pass | stress |
| iwm | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.500 | 0.548 | 0.379 | 0.0891 | 0.0895 | -0.586 | -0.552 | 0.597 | 0.000 | pass | rerun |
| main | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.553 | 0.548 | 0.333 | 0.0613 | 0.0894 | -0.281 | -0.552 | 0.114 | 0.000 | pass | stress |
| iwm | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.500 | 0.548 | 0.378 | 0.0891 | 0.0894 | -0.586 | -0.552 | 0.597 | 0.000 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.300 | 0.672 | 0.211 | 0.0302 | 0.1159 | -0.224 | -0.337 | 0.062 | 0.005 | pass | exploration |
| iwm | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.450 | 0.672 | 0.403 | 0.0816 | 0.1159 | -0.411 | -0.337 | 0.311 | 0.015 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 4 family series: p(SPA_c) = 0.710 (vol-matched 0.119); members iwm, main, registry:spy_carver#6b905497e37eeda6, registry:spy_voltarget#23482bf3e4273470
- Hansen SPA DEV @10 bps over 4 family series: p(SPA_c) = 1.000 (vol-matched 0.534); members iwm, main, registry:spy_carver#cfc41c8ff4a4d5f7, registry:spy_voltarget#9b66510a6d36d36e

Data fingerprints: `{"DEV": "10f05d7364dd42f5", "PRE_DEV": "0a15f5afe899038c"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: FAIL.** PRE_DEV 1993–2015 @10 bps: R3-1 on IWM excess-of-T-bill Sharpe 0.368 vs IWM buy-and-hold 0.378 ❌;
max DD 27.1% vs 58.6% (0.46×, bar 0.7× ✅); speed limit ✅. vs SPY: Sharpe 0.588 vs 0.548, CAGR 6.6% vs 8.9%. DEV report:
Sharpe 0.300 vs IWM 0.450. Registry N 592 (+4); family SPA p 0.71 raw / 0.12 vol-matched (not a bar). Hard-rule 10: no
flag.
Meaning: on small caps the trend-exit rule again halves the drawdown but does not improve risk-adjusted return, the
same "risk reducer only" reading as r31-oos. Grade **B** for the drawdown claim, **C** for any Sharpe edge.
