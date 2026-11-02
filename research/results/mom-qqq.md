# Research result: `mom-qqq` → **FAIL**

- Pre-registration: `research/prereg/mom-qqq.md` (sha256 `4257093777d3`, committed in `3b225d410a99`); kind `exploration`, family `mom_qqq`
- Strategy `alpha_bot.strategies.rq_mom_qqq:QqqVolTarget` params `{"band": 0.1, "cash_symbol": "CASH", "sigma_target": 0.16, "symbol": "QQQ", "vol_window": 20}`; free params ['sigma_target', 'vol_window']
- Code `130294d96f72`, run 2026-11-02T06:33:09+00:00 on mac_sandbox; 20 registry rows (16 trials, the rest `rerun`); registry N = 562 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: cagr > bench.cagr | ✅ | 0.1142 > 0.0894 |
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ✅ | 0.5950 > 0.4073 |
| PRE_DEV: spa_p <= 0.1 | ❌ | 0.1825 <= 0.1000 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.763 | 0.548 | 0.595 | 0.1142 | 0.0894 | -0.445 | -0.552 | 0.747 | 0.006 | pass | robustness_predev |
| sigma_targetx0.75 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.772 | 0.548 | 0.564 | 0.0947 | 0.0894 | -0.355 | -0.552 | 0.427 | 0.006 | FAIL | robustness_predev |
| sigma_targetx1.25 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.731 | 0.548 | 0.586 | 0.1243 | 0.0894 | -0.543 | -0.552 | 0.878 | 0.004 | pass | robustness_predev |
| vol_windowx0.75 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.734 | 0.548 | 0.567 | 0.1101 | 0.0894 | -0.480 | -0.552 | 0.702 | 0.004 | FAIL | robustness_predev |
| vol_windowx1.25 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.761 | 0.548 | 0.595 | 0.1151 | 0.0894 | -0.455 | -0.552 | 0.763 | 0.006 | pass | robustness_predev |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.001 | FAIL | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.773 | 0.548 | 0.605 | 0.1160 | 0.0895 | -0.444 | -0.552 | 0.766 | 0.006 | pass | stress |
| sigma_targetx0.75 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.789 | 0.548 | 0.581 | 0.0971 | 0.0895 | -0.353 | -0.552 | 0.459 | 0.008 | FAIL | stress |
| sigma_targetx1.25 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.738 | 0.548 | 0.593 | 0.1258 | 0.0895 | -0.541 | -0.552 | 0.888 | 0.004 | pass | stress |
| vol_windowx0.75 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.749 | 0.548 | 0.583 | 0.1128 | 0.0895 | -0.478 | -0.552 | 0.734 | 0.005 | FAIL | stress |
| vol_windowx1.25 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.769 | 0.548 | 0.603 | 0.1165 | 0.0895 | -0.455 | -0.552 | 0.777 | 0.006 | pass | stress |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.001 | FAIL | rerun |
| main | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.743 | 0.548 | 0.575 | 0.1107 | 0.0894 | -0.447 | -0.552 | 0.707 | 0.004 | pass | stress |
| sigma_targetx0.75 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.738 | 0.548 | 0.530 | 0.0899 | 0.0894 | -0.358 | -0.552 | 0.365 | 0.004 | FAIL | stress |
| sigma_targetx1.25 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.717 | 0.548 | 0.572 | 0.1214 | 0.0894 | -0.546 | -0.552 | 0.857 | 0.003 | pass | stress |
| vol_windowx0.75 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.703 | 0.548 | 0.536 | 0.1046 | 0.0894 | -0.485 | -0.552 | 0.633 | 0.002 | FAIL | stress |
| vol_windowx1.25 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.746 | 0.548 | 0.580 | 0.1125 | 0.0894 | -0.457 | -0.552 | 0.734 | 0.004 | pass | stress |
| b1 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.599 | 0.548 | 0.406 | 0.0757 | 0.0894 | -0.460 | -0.552 | 0.104 | 0.000 | FAIL | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.854 | 0.672 | 0.780 | 0.1247 | 0.1159 | -0.220 | -0.337 | 0.511 | 0.126 | FAIL | exploration |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.077 | FAIL | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 6 family series: p(SPA_c) = 0.182 (vol-matched 0.099); members b1, main, sigma_targetx0.75, sigma_targetx1.25, vol_windowx0.75, vol_windowx1.25
- Hansen SPA DEV @10 bps over 2 family series: p(SPA_c) = 0.679 (vol-matched 0.239); members b1, main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | None | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | None | ✅ |
| b1 | PRE_DEV | 20 | 0.5994 / 0.5994 | 0.07567 / 0.07567 | -0.45951 / -0.45951 | None | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "7121a0a7aef4617b", "PRE_DEV": "10c3baf69b3f8883"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: FAIL (SPA).** PRE_DEV 1993–2015 @10 bps: CAGR 11.4% > SPY 8.9% ✅; excess-of-T-bill Sharpe 0.595 >
SPY 0.407 ✅; speed limit ✅; **family SPA vs SPY p = 0.18 > 0.10 ❌** (6 members incl. 4 plateau neighbours, all of
which also beat SPY on CAGR and Sharpe). Max DD 44.5% vs SPY 55.2%. DEV report: Sharpe 0.854 vs 0.672. Registry N 562
(+16). Hard-rule 10: no flag.
Meaning: B1 on QQQ beat SPY on point estimates, including through the 2000–02 Nasdaq crash, but not by enough to rule
out luck once the family is counted; the QQQ tilt is a growth bet, not a premium. No slot or virtual change. Grade
**C**.
