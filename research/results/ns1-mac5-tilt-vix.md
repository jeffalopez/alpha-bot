# Research result: `ns1-mac5-tilt-vix` → **FAIL**

- Pre-registration: `research/prereg/ns1-mac5-tilt-vix.md` (sha256 `68d897208950`, committed in `0524850203f5`); kind `exploration`, family `index_reversal_tilt`
- Strategy `alpha_bot.strategies.rq_ns1_mac5_tilt:Mac5ReversalTiltVix` params `{"base": 0.9, "cash_symbol": "CASH", "k": 0.18, "vix_symbol": "VIX", "vix_window": 252, "vol_window": 60, "w_max": 1.0, "w_min": 0.7}`; free params ['k']
- Code `0524850203f5`, run 2026-11-14T18:59:49+00:00 on mac_sandbox; 5 registry rows (5 trials, the rest `rerun`); registry N = 683 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| DEV: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.5492 > 0.6135 |
| DEV @10 bps: sharpe_tbill > bench.sharpe_tbill | ❌ | 0.5075 > 0.6132 |
| DEV: abs_max_drawdown <= bench.abs_max_drawdown | ✅ | 0.3231 <= 0.3372 |
| DEV: spa_p_volmatched <= 0.1 | ❌ | 1.0000 <= 0.1000 |
| DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| PRE_DEV: sharpe_tbill > bench.sharpe_tbill | ✅ | 0.4063 > 0.4062 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.612 | 0.672 | 0.549 | 0.0969 | 0.1160 | -0.323 | -0.337 | 0.006 | 0.051 | pass | exploration |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.571 | 0.672 | 0.507 | 0.0888 | 0.1159 | -0.324 | -0.337 | 0.000 | 0.040 | pass | stress |
| main | DEV | 20 | 2016-01-04 → 2022-12-30 | 0.487 | 0.671 | 0.424 | 0.0729 | 0.1157 | -0.326 | -0.337 | 0.000 | 0.024 | pass | stress |
| main | PRE_DEV | 5 | 1993-02-01 → 2015-12-31 | 0.559 | 0.547 | 0.406 | 0.0855 | 0.0892 | -0.481 | -0.552 | 0.083 | 0.001 | pass | robustness_predev |
| main | PRE_DEV | 10 | 1993-02-01 → 2015-12-31 | 0.517 | 0.547 | 0.364 | 0.0776 | 0.0892 | -0.489 | -0.552 | 0.002 | 0.000 | pass | stress |

## Gates (CLAUDE.md §6)

- Hansen SPA DEV @5 bps over 3 family series: p(SPA_c) = 1.000 (vol-matched 1.000); members main, registry:ns1_mac5_tilt#c5206e34cff57c3d, registry:ns1_mac5_tilt_vix#93d6e386cc30d248
- Hansen SPA PRE_DEV @5 bps over 3 family series: p(SPA_c) = 1.000 (vol-matched 0.265); members main, registry:ns1_mac5_tilt#9ba92aebe0cac004, registry:ns1_mac5_tilt_vix#91b60fef0858b69d

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| main | DEV | 5 | 0.6124 / 0.6124 | 0.09685 / 0.09685 | -0.32306 / -0.32306 | True | ✅ |
| main | DEV | 10 | 0.5706 / 0.5706 | 0.08880 / 0.08880 | -0.32405 / -0.32405 | True | ✅ |
| main | DEV | 20 | 0.4872 / 0.4872 | 0.07290 / 0.07290 | -0.32602 / -0.32602 | True | ✅ |
| main | PRE_DEV | 5 | 0.5589 / 0.5589 | 0.08554 / 0.08554 | -0.48067 / -0.48067 | True | ✅ |
| main | PRE_DEV | 10 | 0.5167 / 0.5167 | 0.07760 / 0.07760 | -0.48915 / -0.48915 | True | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "2d387507e304cef6", "PRE_DEV": "e2a7e3d8cedae416"}`

**Verdict: FAIL.** DEV @5 bps excess-of-T-bill Sharpe 0.549 vs SPY 0.614 ❌ (@10 bps 0.508 ❌); CAGR 9.7% vs 11.6%;
max DD 32.3% vs 33.7% ✅; family SPA vol-matched p 1.00 ❌ (family: this rule + trial 1's rows); speed limit ✅
(turnover 15×/yr, cost 0.084); PRE_DEV @5 bps 0.4063 vs 0.4062 ✅ (a tie). The Nagel condition halves turnover and
helps a little, but not enough. Idea verdict and meaning: [`ns1-mac5-tilt.md`](ns1-mac5-tilt.md).
