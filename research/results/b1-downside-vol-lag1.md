# Research result: `b1-downside-vol-lag1` → **PASS**

- Pre-registration: `research/prereg/b1-downside-vol-lag1.md` (sha256 `208a86bc7373`, committed in `e858200d3a4d`); kind `exploration`, family `b1_downside_vol`
- Strategy `alpha_bot.strategies.rq_b1_downside_vol:SpyDownsideVolTarget` params `{"band": 0.1, "cash_symbol": "CASH", "extra_lag": 1, "min_neg": 3, "semi_scale": 2.0, "sigma_target": 0.16, "vol_window": 20}`; free params none
- Code `ab3ff0def353`, run 2026-12-21T00:49:48+00:00 on mac_sandbox; 3 registry rows (1 trials, the rest `rerun`); registry N = 810 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| DEV: sharpe_tbill >= dv.sharpe_tbill -0.1 | ✅ | 0.6940 >= 0.6204 |
| DEV: sharpe_tbill <= dv.sharpe_tbill +0.1 | ✅ | 0.6940 <= 0.8204 |
| DEV: cagr >= dv.cagr -0.015 | ✅ | 0.0994 >= 0.0877 |
| DEV: cagr <= dv.cagr +0.015 | ✅ | 0.0994 <= 0.1177 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.778 | 0.672 | 0.694 | 0.0994 | 0.1160 | -0.194 | -0.337 | 0.237 | 0.595 | pass | exploration |
| dv | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.805 | 0.672 | 0.720 | 0.1027 | 0.1160 | -0.196 | -0.337 | 0.267 | 0.622 | pass | rerun |
| b1 | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.755 | 0.672 | 0.672 | 0.0962 | 0.1160 | -0.195 | -0.337 | 0.195 | 0.573 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA DEV @5 bps over 7 family series: p(SPA_c) = 1.000 (vol-matched 0.147); members b1, dv, main, registry:spy_downvol_target#6fc69c74549932d6, registry:spy_downvol_target#9bc2e2ed34823a4e, registry:spy_downvol_target#c47b10885ab83b4a, registry:spy_voltarget#657c24e99767c9f8

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| dv | DEV | 5 | 0.8046 / 0.8046 | 0.10272 / 0.10272 | -0.19614 / -0.19614 | True | ✅ |
| b1 | DEV | 5 | 0.7553 / 0.7553 | 0.09616 / 0.09616 | -0.19529 / -0.19529 | True | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "17fad075f2d3d26d"}`

## Research engineer's reading (2026-12-20)

Venue `mac_sandbox` (see [`b1-downside-vol.md`](b1-downside-vol.md)); registered in the same commit as the primary
(`e858200d`), run once, after it.

**Verdict: PASS (diagnostic).** Delaying the raw exposure by one more session moves the DEV result at 5 bps from
excess-of-T-bill Sharpe 0.720 to 0.694 (−0.026; allowed ±0.10) and CAGR from 10.27% to 9.94% (−0.33 pp; allowed
±1.5 pp). That is the size of an honest one-day delay (the core's own lag test cost 0.023), not of a look-ahead.
The synthetic-data tests (`tests/test_rq_b1_downside_vol.py`: truncating or changing future bars never changes an
earlier weight) say the same. Registry N = 810 (+1 trial); the family SPA over all 7 series is in the gates above.

This run is a harness check, not a candidate: the delayed book is never selectable, and its PASS says nothing
about the idea, which FAILED its own bars. No hard-rule 10 flag. Grade: n/a (methodology check).
