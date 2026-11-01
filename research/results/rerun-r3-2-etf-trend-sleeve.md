# Research result: `rerun-r3-2-etf-trend-sleeve` → **PASS**

- Pre-registration: `research/prereg/rerun_r3_2_etf_trend_sleeve.md` (sha256 `9e475962a61f`, committed in `0347df1e87f8`); kind `rerun`, family `r3_etf_trend_sleeve`; re-run of `research/prereg/round3_etf_trend_sleeve.md`
- Strategy `alpha_bot.strategies.round3:EtfTrendSleeve` params `{"assets": ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC"], "cash_symbol": "CASH", "horizons": [21, 63, 126, 252], "vol_window": 63}`; free params ['vol_window']
- Code `0347df1e87f8`, run 2026-11-01T21:51:20+00:00 on local; 6 registry rows (0 trials, the rest `rerun`); registry N = 426 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.817 | 0.404 | 0.712 | 0.0486 | 0.0663 | -0.092 | -0.552 | 0.305 | 0.030 | pass | rerun |
| main | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.779 | 0.404 | 0.674 | 0.0462 | 0.0662 | -0.092 | -0.552 | 0.295 | 0.023 | pass | rerun |
| main | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.703 | 0.404 | 0.599 | 0.0414 | 0.0661 | -0.093 | -0.552 | 0.275 | 0.013 | pass | rerun |
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.748 | 0.672 | 0.516 | 0.0355 | 0.1160 | -0.063 | -0.337 | 0.100 | 0.033 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.702 | 0.672 | 0.470 | 0.0332 | 0.1159 | -0.064 | -0.337 | 0.095 | 0.025 | pass | rerun |
| main | DEV | 20 | 2016-01-04 → 2022-12-30 | 0.609 | 0.671 | 0.378 | 0.0286 | 0.1157 | -0.066 | -0.337 | 0.086 | 0.014 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @5 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 0.155); members main
- Hansen SPA DEV @5 bps over 1 family series: p(SPA_c) = 1.000 (vol-matched 0.406); members main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 5 | 0.8172 / 0.8172 | 0.04858 / 0.04858 | -0.09184 / -0.09184 | True | ✅ |
| main | PRE_DEV | 10 | 0.7795 / 0.7795 | 0.04619 / 0.04619 | -0.09237 / -0.09237 | True | ✅ |
| main | PRE_DEV | 20 | 0.7035 / 0.7035 | 0.04143 / 0.04143 | -0.09334 / -0.09334 | None | ✅ |
| main | DEV | 5 | 0.7478 / 0.7478 | 0.03547 / 0.03547 | -0.06278 / -0.06278 | True | ✅ |
| main | DEV | 10 | 0.7016 / 0.7016 | 0.03317 / 0.03317 | -0.06377 / -0.06377 | True | ✅ |
| main | DEV | 20 | 0.6092 / 0.6092 | 0.02860 / 0.02860 | -0.06575 / -0.06575 | True | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "e1b4bc494478ba3e", "PRE_DEV": "df887ddaa1c1e219"}`
