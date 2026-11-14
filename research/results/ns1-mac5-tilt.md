# Research result: `ns1-mac5-tilt` → **FAIL**

- Pre-registration: `research/prereg/ns1-mac5-tilt.md` (sha256 `8d43c249dae8`, committed in `0524850203f5`); kind `exploration`, family `index_reversal_tilt`
- Strategy `alpha_bot.strategies.rq_ns1_mac5_tilt:Mac5ReversalTilt` params `{"base": 0.9, "cash_symbol": "CASH", "k": 0.18, "vol_window": 60, "w_max": 1.0, "w_min": 0.7}`; free params ['k']
- Code `0524850203f5`, run 2026-11-14T18:59:37+00:00 on mac_sandbox; 10 registry rows (5 trials, the rest `rerun`); registry N = 678 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| DEV: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.5287 > 0.6135 |
| DEV @10 bps: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.4562 > 0.6132 |
| DEV: abs_max_drawdown <= bench.abs_max_drawdown | ✅ | 0.3229 <= 0.3372 |
| DEV: spa_p_volmatched <= 0.1 | ❌ | 1.0000 <= 0.1000 |
| DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.3705 > 0.4062 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.592 | 0.672 | 0.529 | 0.0926 | 0.1160 | -0.323 | -0.337 | 0.003 | 0.045 | pass | exploration |
| vix | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.612 | 0.672 | 0.549 | 0.0969 | 0.1160 | -0.323 | -0.337 | 0.006 | 0.050 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.520 | 0.672 | 0.456 | 0.0788 | 0.1159 | -0.324 | -0.337 | 0.000 | 0.029 | pass | stress |
| vix | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.571 | 0.672 | 0.507 | 0.0888 | 0.1159 | -0.324 | -0.337 | 0.000 | 0.040 | pass | rerun |
| main | DEV | 20 | 2016-01-04 → 2022-12-30 | 0.375 | 0.671 | 0.312 | 0.0517 | 0.1157 | -0.326 | -0.337 | 0.000 | 0.011 | pass | stress |
| vix | DEV | 20 | 2016-01-04 → 2022-12-30 | 0.487 | 0.671 | 0.424 | 0.0729 | 0.1157 | -0.326 | -0.337 | 0.000 | 0.024 | pass | rerun |
| main | PRE_DEV | 5 | 1993-02-01 → 2015-12-31 | 0.524 | 0.547 | 0.371 | 0.0787 | 0.0892 | -0.479 | -0.552 | 0.005 | 0.000 | FAIL | robustness_predev |
| vix | PRE_DEV | 5 | 1993-02-01 → 2015-12-31 | 0.559 | 0.547 | 0.406 | 0.0855 | 0.0892 | -0.481 | -0.552 | 0.083 | 0.000 | pass | rerun |
| main | PRE_DEV | 10 | 1993-02-01 → 2015-12-31 | 0.446 | 0.547 | 0.293 | 0.0643 | 0.0892 | -0.495 | -0.552 | 0.000 | 0.000 | FAIL | stress |
| vix | PRE_DEV | 10 | 1993-02-01 → 2015-12-31 | 0.517 | 0.547 | 0.364 | 0.0776 | 0.0892 | -0.489 | -0.552 | 0.002 | 0.000 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA DEV @5 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main, vix
- Hansen SPA PRE_DEV @5 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.263); members main, vix

Data fingerprints: `{"DEV": "2d387507e304cef6", "PRE_DEV": "e2a7e3d8cedae416"}`

**Verdict: FAIL (idea-level, both trials).** DEV 2016–2022 @5 bps: excess-of-T-bill Sharpe 0.529 vs SPY 0.614 ❌
(@10 bps 0.456 ❌); CAGR 9.3% vs 11.6%; max DD 32.3% vs 33.7% ✅; family SPA vol-matched p 1.00 ❌ (raw 1.00);
speed limit ✅ (cost 0.145 Sharpe at 10 bps, turnover 25×/yr). PRE_DEV 1993-02..2015 @5 bps: 0.371 vs 0.406 ❌.
Trial 2 (VIX-conditioned, [`ns1-mac5-tilt-vix.md`](ns1-mac5-tilt-vix.md)) also FAILs on DEV (0.549 vs 0.614) though it
edges SPY on PRE_DEV (0.406 vs 0.406). 2 trials, registry N 683 after both runs. Not too good to be true: there is no
gross edge either (DEV raw Sharpe 0.592 @5 bps vs SPY 0.672; the 5 → 10 → 20 bps slope puts the 0-cost Sharpe ≈ 0.64).
Meaning: a long-only daily MAC(5) tilt on SPY does not beat buy-and-hold after 2016 or over 1993–2015; the
Baltussen index reversal is too small to cover its turnover and the 10% average cash drag at our costs. It also weighs
(C) against the slot7 `r_spy` lab's prior. Grade **B** against the effect for long-only SPY timing (two regimes,
pre-registered, 2 trials). Run on the Mac (venue `mac_sandbox`), one run per prereg, nothing re-run.
