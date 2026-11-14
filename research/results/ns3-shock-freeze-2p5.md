# Research result: `ns3-shock-freeze-2p5` → **FAIL**

- Pre-registration: `research/prereg/ns3-shock-freeze-2p5.md` (sha256 `6d06337e6ff6`, committed in `e92cd2795fbc`); kind `exploration`, family `spy_vol_timing`
- Strategy `alpha_bot.strategies.rq_ns3_shock_freeze:SpyVolTargetShockFreeze` params `{"band": 0.1, "cash_symbol": "CASH", "freeze_sessions": 5, "shock_threshold": -0.025, "sigma_target": 0.16, "vol_window": 20}`; free params none
- Code `ebdc1e49b563`, run 2026-11-14T19:03:48+00:00 on mac_sandbox; 8 registry rows (4 trials, the rest `rerun`); registry N = 681 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > b1.sharpe_tbill | ✅ | 0.4465 > 0.4242 |
| PRE_DEV @5 bps: sharpe_tbill > b1.sharpe_tbill | ✅ | 0.4551 > 0.4332 |
| PRE_DEV: cagr > b1.cagr | ✅ | 0.0832 > 0.0783 |
| PRE_DEV: abs_max_drawdown <= b1.abs_max_drawdown +0.03 | ✅ | 0.4488 <= 0.4825 |
| PRE_DEV: turnover < b1.turnover | ✅ | 2.4431 < 2.4785 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| DEEPHIST: sharpe_tbill > b1.sharpe_tbill | ❌ | 0.4169 > 0.4178 |
| DEEPHIST: abs_max_drawdown <= b1.abs_max_drawdown +0.03 | ✅ | 0.7055 <= 0.7130 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.633 | 0.548 | 0.446 | 0.0832 | 0.0894 | -0.449 | -0.552 | 0.196 | 0.002 | pass | robustness_predev |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.002 | pass | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.642 | 0.548 | 0.455 | 0.0845 | 0.0895 | -0.446 | -0.552 | 0.217 | 0.002 | pass | stress |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.002 | pass | rerun |
| main | DEEPHIST | 10 | 1927-01-31 → 1992-12-31 | 0.658 | 0.582 | 0.417 | 0.0972 | 0.0999 | -0.706 | -0.837 | n/a | n/a | n/a | robustness_deephist |
| b1 | DEEPHIST | 10 | 1927-01-31 → 1992-12-31 | 0.664 | 0.582 | 0.418 | 0.0965 | 0.0999 | -0.683 | -0.837 | n/a | n/a | n/a | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.625 | 0.672 | 0.559 | 0.0951 | 0.1159 | -0.337 | -0.337 | 0.079 | 0.055 | pass | exploration |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.100 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 4 family series: p(SPA_c) = 1.000 (vol-matched 0.074); members b1, main, registry:spy_voltarget#23482bf3e4273470, registry:spy_voltarget_shockfreeze#a816883eb28d17d1
- Hansen SPA DEEPHIST: not computed (not computed for DEEPHIST (one series per country / monthly data))
- Hansen SPA DEV @10 bps over 4 family series: p(SPA_c) = 1.000 (vol-matched 0.447); members b1, main, registry:spy_voltarget#9b66510a6d36d36e, registry:spy_voltarget_shockfreeze#2d7699663fe5148f

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | True | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | True | ✅ |
| b1 | DEEPHIST | 10 | 0.6636 / 0.6636 | 0.09654 / 0.09654 | -0.68301 / -0.68301 | None | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | True | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEEPHIST": "bde2fa3b3d76ceb4", "DEV": "17fad075f2d3d26d", "PRE_DEV": "56495a9e7501b9d5"}`

## Research engineer's reading (2026-11-14)

Trial 2 of NS-3 (−2.5%), run once after trial 1 (venue `mac_sandbox`). Own verdict FAIL (DEEPHIST excess Sharpe
0.417 vs B1 0.418); PRE_DEV 1993–2015 passes (0.447 vs 0.424). The idea-level verdict is FAIL, see
[`ns3-shock-freeze.md`](ns3-shock-freeze.md) and [`ns3-shock-freeze_analysis.md`](ns3-shock-freeze_analysis.md).
DEV (context): excess-of-T-bill Sharpe 0.559 vs B1 0.662, max DD −33.7% vs −19.6%.
