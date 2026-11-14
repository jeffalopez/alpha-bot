# Research result: `ns3-shock-freeze` → **FAIL**

- Pre-registration: `research/prereg/ns3-shock-freeze.md` (sha256 `a94e076c0359`, committed in `e92cd2795fbc`); kind `exploration`, family `spy_vol_timing`
- Strategy `alpha_bot.strategies.rq_ns3_shock_freeze:SpyVolTargetShockFreeze` params `{"band": 0.1, "cash_symbol": "CASH", "freeze_sessions": 5, "shock_threshold": -0.03, "sigma_target": 0.16, "vol_window": 20}`; free params none
- Code `ebdc1e49b563`, run 2026-11-14T19:03:35+00:00 on mac_sandbox; 8 registry rows (4 trials, the rest `rerun`); registry N = 677 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > b1.sharpe_tbill | ✅ | 0.4447 > 0.4242 |
| PRE_DEV @5 bps: sharpe_tbill > b1.sharpe_tbill | ✅ | 0.4535 > 0.4332 |
| PRE_DEV: cagr > b1.cagr | ✅ | 0.0824 > 0.0783 |
| PRE_DEV: abs_max_drawdown <= b1.abs_max_drawdown +0.03 | ✅ | 0.4553 <= 0.4825 |
| PRE_DEV: turnover < b1.turnover | ✅ | 2.4775 < 2.4785 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| DEEPHIST: sharpe_tbill > b1.sharpe_tbill | ❌ | 0.4139 > 0.4178 |
| DEEPHIST: abs_max_drawdown <= b1.abs_max_drawdown +0.03 | ✅ | 0.7056 <= 0.7130 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.633 | 0.548 | 0.445 | 0.0824 | 0.0894 | -0.455 | -0.552 | 0.182 | 0.002 | pass | robustness_predev |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.001 | pass | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.642 | 0.548 | 0.454 | 0.0838 | 0.0895 | -0.452 | -0.552 | 0.203 | 0.002 | pass | stress |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.002 | pass | rerun |
| main | DEEPHIST | 10 | 1927-01-31 → 1992-12-31 | 0.658 | 0.582 | 0.414 | 0.0962 | 0.0999 | -0.706 | -0.837 | n/a | n/a | n/a | robustness_deephist |
| b1 | DEEPHIST | 10 | 1927-01-31 → 1992-12-31 | 0.664 | 0.582 | 0.418 | 0.0965 | 0.0999 | -0.683 | -0.837 | n/a | n/a | n/a | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.567 | 0.672 | 0.498 | 0.0822 | 0.1159 | -0.337 | -0.337 | 0.033 | 0.040 | pass | exploration |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.098 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.075); members b1, main
- Hansen SPA DEEPHIST: not computed (not computed for DEEPHIST (one series per country / monthly data))
- Hansen SPA DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.380); members b1, main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | None | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | None | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEEPHIST": "bde2fa3b3d76ceb4", "DEV": "17fad075f2d3d26d", "PRE_DEV": "56495a9e7501b9d5"}`

## Research engineer's reading (2026-11-14)

Venue `mac_sandbox` (scrubbed env, empty fresh HOME, fresh free data, 0 Actions minutes). Both preregs committed alone
(`e92cd279`) before the code (`ebdc1e49`); each run once; no bug-fix reruns. Post-run analysis (family SPA bar,
crash episodes, attribution): [`ns3-shock-freeze_analysis.md`](ns3-shock-freeze_analysis.md).

**Idea verdict: FAIL** (prereg §7). Trial 1 (−3%) fails the DEEPHIST Sharpe bar (excess-of-T-bill Sharpe 0.414 vs
B1 0.418, 1927–1992); trial 2 (−2.5%) fails the same bar (0.417 vs 0.418); the full-family SPA bar fails
(vol_matched_rf p = 0.274 over 7 series; raw excess p = 1.00). PRE_DEV 1993–2015 @10 bps did pass every bar: excess
Sharpe 0.445 vs 0.424 (+0.020), CAGR 8.24% vs 7.83%, max DD 45.5% vs 45.3%, turnover 2.478 vs 2.479/yr (essentially
unchanged: the freeze delays cuts rather than removing them), speed limit passes. 1993–2015 gain is 56% from three
events (1997-10-27 +5.1%, 2008-10-27 +3.3%, 2008-09-17 −3.4%). 1927–1992: −1.9% total log difference for −3% (the
1929-11 and 1987-10 bounces gained ~5% each, May 1940 lost 5%); 1929–32 DD −70.9% vs −68.6%. DEV (seen, context only):
excess Sharpe 0.498 vs 0.662 and max DD −33.7% vs −19.6% (the freeze kept full exposure into March 2020).
Not too good to be true (gain far below the +0.15 alarm). Reading: no robust edge; the freeze is a coin flip on which
crashes bounce (liquidity) and which continue (fundamental), exactly NS-3's stated risk. Grade C, do not deploy.
Family `spy_vol_timing`: +8 trial rows (registry N 681).
