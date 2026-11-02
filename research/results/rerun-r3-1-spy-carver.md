# Research result: `rerun-r3-1-spy-carver` → **PASS**

- Pre-registration: `research/prereg/rerun_r3_1_spy_carver.md` (sha256 `d23d4917f102`, committed in `0347df1e87f8`); kind `rerun`, family `r3_spy_carver`; re-run of `research/prereg/round3_spy_carver.md`
- Strategy `alpha_bot.strategies.round3:SpyCarver` params `{"band": 0.1, "cash_symbol": "CASH", "fdm": 1.131574531594665, "fdm_end": "1993-01-29", "sigma_target": 0.16, "trend_weight": 0.5, "vol_window": 20}`; free params ['sigma_target', 'trend_weight', 'vol_window']
- Code `5f95500fa635`, run 2026-11-02T06:21:20+00:00 on mac_sandbox; 12 registry rows (0 trials, the rest `rerun`); registry N = 523 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe >= b1.sharpe | ✅ | 0.7738 >= 0.6262 |
| PRE_DEV: abs_max_drawdown <= b1.abs_max_drawdown | ✅ | 0.2004 <= 0.4490 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| DEV: sharpe >= b1.sharpe -0.1 | ✅ | 0.7547 >= 0.6553 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.774 | 0.548 | 0.536 | 0.0834 | 0.0895 | -0.200 | -0.552 | 0.259 | 0.006 | pass | rerun |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.001 | pass | rerun |
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.759 | 0.548 | 0.521 | 0.0816 | 0.0894 | -0.206 | -0.552 | 0.239 | 0.005 | pass | rerun |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.001 | pass | rerun |
| main | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.728 | 0.548 | 0.490 | 0.0779 | 0.0894 | -0.218 | -0.552 | 0.201 | 0.003 | pass | rerun |
| b1 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.599 | 0.548 | 0.406 | 0.0757 | 0.0894 | -0.460 | -0.552 | 0.104 | 0.000 | pass | rerun |
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.755 | 0.672 | 0.654 | 0.0803 | 0.1160 | -0.166 | -0.337 | 0.167 | 0.077 | pass | rerun |
| b1 | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.755 | 0.672 | 0.672 | 0.0962 | 0.1160 | -0.195 | -0.337 | 0.195 | 0.077 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.737 | 0.672 | 0.636 | 0.0783 | 0.1159 | -0.168 | -0.337 | 0.157 | 0.071 | pass | rerun |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.073 | pass | rerun |
| main | DEV | 20 | 2016-01-04 → 2022-12-30 | 0.702 | 0.671 | 0.601 | 0.0741 | 0.1157 | -0.172 | -0.337 | 0.138 | 0.059 | pass | rerun |
| b1 | DEV | 20 | 2016-01-04 → 2022-12-30 | 0.725 | 0.671 | 0.641 | 0.0918 | 0.1157 | -0.197 | -0.337 | 0.164 | 0.066 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @5 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.046); members b1, main
- Hansen SPA DEV @5 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.283); members b1, main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 5 | 0.7738 / 0.7738 | 0.08340 / 0.08340 | -0.20039 / -0.20039 | None | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | None | ✅ |
| main | PRE_DEV | 10 | 0.7585 / 0.7585 | 0.08155 / 0.08155 | -0.20616 / -0.20616 | None | ✅ |
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | None | ✅ |
| main | PRE_DEV | 20 | 0.7279 / 0.7279 | 0.07786 / 0.07786 | -0.21759 / -0.21759 | None | ✅ |
| b1 | PRE_DEV | 20 | 0.5994 / 0.5994 | 0.07567 / 0.07567 | -0.45951 / -0.45951 | None | ✅ |
| main | DEV | 5 | 0.7547 / 0.7547 | 0.08034 / 0.08034 | -0.16619 / -0.16619 | None | ✅ |
| b1 | DEV | 5 | 0.7553 / 0.7553 | 0.09616 / 0.09616 | -0.19529 / -0.19529 | None | ✅ |
| main | DEV | 10 | 0.7372 / 0.7372 | 0.07826 / 0.07826 | -0.16801 / -0.16801 | None | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | None | ✅ |
| main | DEV | 20 | 0.7022 / 0.7022 | 0.07412 / 0.07412 | -0.17189 / -0.17189 | None | ✅ |
| b1 | DEV | 20 | 0.7250 / 0.7250 | 0.09175 / 0.09175 | -0.19705 / -0.19705 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "17fad075f2d3d26d", "PRE_DEV": "56495a9e7501b9d5"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: PASS, reproduced = true** (3rd reproduction; the first two were local 2026-11-01). Every bar as before:
PRE_DEV Sharpe 0.774 ≥ B1 0.626 at 5 bps; max DD 20.0% ≤ B1 44.9%; speed limit passes; DEV 0.755 ≥ B1 − 0.10. Registry
N 523 (rerun rows only, no trials added). Hard-rule 10: no flag. Meaning: the frozen R3-1 spec still reproduces
bit-for-bit from a cold cache in a scrubbed environment. The queue entry stays `queued` on purpose: its job is the
known-answer check of the *cloud* venue, which this Mac run does not test. Grade: n/a (reproduction).
