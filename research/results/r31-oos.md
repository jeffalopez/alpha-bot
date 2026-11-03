# Research result: `r31-oos` → **FAIL**

- Pre-registration: `research/prereg/r31-oos.md` (sha256 `13583d861d98`, committed in `74afe4e6587a`); kind `exploration`, family `r3_spy_carver`
- Strategy `alpha_bot.strategies.round3:SpyCarver` params `{"band": 0.1, "cash_symbol": "CASH", "fdm": 1.131574531594665, "fdm_end": "1993-01-29", "sigma_target": 0.16, "trend_weight": 0.5, "vol_window": 20}`; free params none
- Code `74afe4e6587a`, run 2026-11-02T06:23:06+00:00 on mac_sandbox; 15 registry rows (15 trials, the rest `rerun`); registry N = 538 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| INTL: sharpe_tbill > bench.sharpe_tbill in ≥ 5 countries | ❌ | 2/7 countries (need 5) |
| INTL: abs_max_drawdown <= bench.abs_max_drawdown × 0.7 in ≥ 5 countries | ✅ | 7/7 countries (need 5) |
| INTL: speed_limit_pass == 1 in ≥ 7 countries | ✅ | 7/7 countries (need 7) |
| DEEPHIST: sharpe_tbill > bench.sharpe_tbill | ✅ | 1.1564 > 1.1550 |
| DEEPHIST: abs_max_drawdown <= bench.abs_max_drawdown × 0.7 | ✅ | 0.4350 <= 0.5856 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | INTL/EWJ | 10 | 2000-01-03 → 2022-12-30 | 0.167 | 0.146 | 0.031 | 0.0127 | 0.0082 | -0.324 | -0.589 | 0.346 | 0.000 | pass | robustness_intl |
| main | INTL/EWJ | 20 | 2000-01-03 → 2022-12-30 | 0.124 | 0.146 | -0.012 | 0.0077 | 0.0081 | -0.348 | -0.589 | 0.292 | 0.000 | pass | stress |
| main | INTL/EWG | 10 | 2000-01-03 → 2022-12-30 | 0.242 | 0.221 | 0.112 | 0.0220 | 0.0238 | -0.289 | -0.676 | 0.245 | 0.000 | pass | robustness_intl |
| main | INTL/EWG | 20 | 2000-01-03 → 2022-12-30 | 0.199 | 0.221 | 0.069 | 0.0167 | 0.0237 | -0.317 | -0.676 | 0.209 | 0.000 | pass | stress |
| main | INTL/EWU | 10 | 2000-01-03 → 2022-12-30 | 0.228 | 0.218 | 0.086 | 0.0191 | 0.0238 | -0.286 | -0.640 | 0.244 | 0.000 | pass | robustness_intl |
| main | INTL/EWU | 20 | 2000-01-03 → 2022-12-30 | 0.186 | 0.218 | 0.044 | 0.0145 | 0.0238 | -0.312 | -0.640 | 0.207 | 0.000 | pass | stress |
| main | INTL/EWC | 10 | 2000-01-03 → 2022-12-30 | 0.485 | 0.374 | 0.355 | 0.0524 | 0.0612 | -0.266 | -0.608 | 0.213 | 0.000 | pass | robustness_intl |
| main | INTL/EWC | 20 | 2000-01-03 → 2022-12-30 | 0.447 | 0.374 | 0.318 | 0.0477 | 0.0611 | -0.283 | -0.608 | 0.177 | 0.000 | pass | stress |
| main | INTL/EWA | 10 | 2000-01-03 → 2022-12-30 | 0.331 | 0.410 | 0.211 | 0.0351 | 0.0773 | -0.282 | -0.670 | 0.048 | 0.000 | pass | robustness_intl |
| main | INTL/EWA | 20 | 2000-01-03 → 2022-12-30 | 0.291 | 0.410 | 0.171 | 0.0297 | 0.0773 | -0.296 | -0.670 | 0.037 | 0.000 | pass | stress |
| main | INTL/EWL | 10 | 2000-01-03 → 2022-12-30 | 0.487 | 0.382 | 0.349 | 0.0498 | 0.0599 | -0.217 | -0.516 | 0.204 | 0.000 | pass | robustness_intl |
| main | INTL/EWL | 20 | 2000-01-03 → 2022-12-30 | 0.449 | 0.382 | 0.311 | 0.0453 | 0.0599 | -0.231 | -0.516 | 0.168 | 0.000 | pass | stress |
| main | INTL/EWQ | 10 | 2000-01-03 → 2022-12-30 | 0.264 | 0.275 | 0.133 | 0.0246 | 0.0383 | -0.280 | -0.614 | 0.167 | 0.000 | pass | robustness_intl |
| main | INTL/EWQ | 20 | 2000-01-03 → 2022-12-30 | 0.219 | 0.275 | 0.089 | 0.0192 | 0.0383 | -0.307 | -0.614 | 0.137 | 0.000 | pass | stress |
| main | DEEPHIST | 10 | 1928-01-31 → 1960-12-31 | 0.669 | 0.473 | 1.156 | 0.0781 | 0.0868 | -0.435 | -0.837 | n/a | n/a | n/a | robustness_deephist |

## Gates (CLAUDE.md §6)

- Hansen SPA INTL: not computed (not computed for INTL (one series per country / monthly data))
- Hansen SPA DEEPHIST: not computed (not computed for DEEPHIST (one series per country / monthly data))

Data fingerprints: `{"DEEPHIST": "a8aacbf2dea4bad5", "INTL/EWA": "35488f839cda6cc1", "INTL/EWC": "25f873031778316c", "INTL/EWG": "586024a9f4491ec3", "INTL/EWJ": "fd42a3515faf455e", "INTL/EWL": "4af3bc0323628e4c", "INTL/EWQ": "f067e47212e8ff48", "INTL/EWU": "0d6f97d9445773ac"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: FAIL (the "risk reducer only" reading).** INTL @10 bps: excess-of-T-bill Sharpe > the country's
buy-and-hold in **2/7** (need 5; EWC, EWL win; EWJ, EWG, EWU, EWA, EWQ lose); max DD ≤ 0.7× buy-and-hold in **7/7**
(R3-1 DD 22–32% vs 52–68%); speed limit 7/7. DEEPHIST 1928–1960 @10 bps: max DD 43.5% vs 83.7% ✅; the Sharpe bar
passed 1.156 > 1.155, **but see the caveat**: the runner's DEEPHIST `sharpe_tbill` subtracts the monthly DTB3 cash
return, which starts 1954-02, so it was computed on 83 of 396 months (1954–60 only); raw Sharpe 0.669 vs 0.473 over
the full window. Filed as a Known Bug in ISSUES.md; the verdict does not depend on it (INTL already fails). Registry N
538 (+15 trials); no SPA on INTL/DEEPHIST (prereg §7). Hard-rule 10: no flag.
Meaning: R3-1's drawdown control travels to 7 other markets and the 1929–32 crash (about half the loss), but its
Sharpe edge over buy-and-hold does not; it stays a risk reducer, as B1 is. Grade **B** for the drawdown claim
(unseen markets and decades), **C** for any Sharpe edge outside the US.

**Correction 2026-11-02 (the caveat's bug fixed; [detail](../../docs/history/done-2026-11.md#2026-11-02-research-tool-fixes-ew-universe-rebalance-band-deephist-t-bills)):** DEEPHIST `sharpe_tbill` now uses French RF
before 1954-02 (all 396 months). Rerun (row 990): R3-1 0.570 vs market 0.420 ✅ (was 1.156 vs 1.155). The bar
still passes, now clearly; the verdict (FAIL on INTL) is unchanged.
