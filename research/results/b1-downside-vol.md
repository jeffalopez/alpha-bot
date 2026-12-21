# Research result: `b1-downside-vol` → **FAIL**

- Pre-registration: `research/prereg/b1-downside-vol.md` (sha256 `e32bd070b5f7`, committed in `e858200d3a4d`); kind `exploration`, family `b1_downside_vol`
- Strategy `alpha_bot.strategies.rq_b1_downside_vol:SpyDownsideVolTarget` params `{"band": 0.1, "cash_symbol": "CASH", "extra_lag": 0, "min_neg": 3, "semi_scale": 2.0, "sigma_target": 0.16, "vol_window": 20}`; free params ['vol_window']
- Code `6c6baf734f31`, run 2026-12-21T00:49:03+00:00 on mac_sandbox; 12 registry rows (8 trials, the rest `rerun`); registry N = 809 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| DEV: sharpe_tbill > b1.sharpe_tbill | ✅ | 0.7204 > 0.6717 |
| DEV: cagr > b1.cagr | ✅ | 0.1027 > 0.0962 |
| DEV: abs_max_drawdown <= b1.abs_max_drawdown | ❌ | 0.1961 <= 0.1953 |
| DEV: abs_max_drawdown <= bench.abs_max_drawdown | ✅ | 0.1961 <= 0.3372 |
| DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| PRE_DEV: sharpe_tbill > b1.sharpe_tbill | ❌ | 0.3984 > 0.4332 |
| PRE_DEV: cagr > b1.cagr | ❌ | 0.0744 > 0.0797 |
| PRE_DEV: abs_max_drawdown <= b1.abs_max_drawdown | ❌ | 0.4736 <= 0.4490 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.805 | 0.672 | 0.720 | 0.1027 | 0.1160 | -0.196 | -0.337 | 0.267 | 0.621 | pass | exploration |
| vol_windowx0.75 | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.798 | 0.672 | 0.713 | 0.1003 | 0.1160 | -0.201 | -0.337 | 0.251 | 0.615 | pass | exploration |
| vol_windowx1.25 | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.660 | 0.0931 | 0.1160 | -0.192 | -0.337 | 0.184 | 0.562 | pass | exploration |
| b1 | DEV | 5 | 2016-01-04 → 2022-12-30 | 0.755 | 0.672 | 0.672 | 0.0962 | 0.1160 | -0.195 | -0.337 | 0.195 | 0.572 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.790 | 0.672 | 0.705 | 0.1005 | 0.1159 | -0.197 | -0.337 | 0.249 | 0.607 | pass | stress |
| vol_windowx0.75 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.779 | 0.672 | 0.693 | 0.0975 | 0.1159 | -0.203 | -0.337 | 0.230 | 0.596 | pass | stress |
| vol_windowx1.25 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.734 | 0.672 | 0.649 | 0.0915 | 0.1159 | -0.194 | -0.337 | 0.174 | 0.550 | pass | stress |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.562 | pass | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.592 | 0.548 | 0.398 | 0.0744 | 0.0895 | -0.474 | -0.552 | 0.097 | 0.329 | pass | robustness_predev |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.390 | pass | rerun |
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.580 | 0.548 | 0.386 | 0.0726 | 0.0894 | -0.479 | -0.552 | 0.081 | 0.308 | pass | stress |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.373 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA DEV @5 bps over 4 family series: p(SPA_c) = 1.000 (vol-matched 0.141); members b1, main, vol_windowx0.75, vol_windowx1.25
- Hansen SPA PRE_DEV @5 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.121); members b1, main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| b1 | DEV | 5 | 0.7553 / 0.7553 | 0.09616 / 0.09616 | -0.19529 / -0.19529 | True | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | True | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | True | ✅ |
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | True | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "17fad075f2d3d26d", "PRE_DEV": "56495a9e7501b9d5"}`

## Research engineer's reading (2026-12-20)

Venue `mac_sandbox`: run on the Mac in a main-session research round (isolated worktree, the Mac's free-data
caches, no broker keys used, `ALPHA_BOT_RESEARCH_ONLY=1`, 0 Actions minutes). Prereg committed alone (`e858200d`)
before the strategy code (`6c6baf73`) and before any run on market data; one run. Full note:
[`research/topics/results-downside-vol-2026-12.md`](../topics/results-downside-vol-2026-12.md).

**Verdict: FAIL** (5 of 9 bars; the §5 plateau rule also fails). Every bar, at 5 bps:

| Bar | Candidate | B1 | Result |
|---|---|---|---|
| DEV excess-of-T-bill Sharpe > B1 | 0.720 | 0.672 | ✅ (+0.049; bootstrap SE 0.046, 90% CI −0.03 … +0.12) |
| DEV CAGR > B1 | 10.27% | 9.62% | ✅ (SPY 11.60%) |
| DEV max DD ≤ B1 | −19.61% | −19.53% | ❌ (by 0.08 pp) |
| DEV max DD ≤ SPY | −19.61% | SPY −33.72% | ✅ |
| DEV speed limit @10 bps | cost 0.030 ≤ limit 0.205 | 0.020 ≤ 0.191 | ✅ |
| PRE_DEV excess-of-T-bill Sharpe > B1 | 0.398 | 0.433 | ❌ (−0.035; bootstrap SE 0.022, 90% CI −0.07 … 0.00) |
| PRE_DEV CAGR > B1 | 7.44% | 7.97% | ❌ (SPY 8.95%) |
| PRE_DEV max DD ≤ B1 | −47.36% | −44.90% | ❌ (SPY −55.2%) |
| PRE_DEV speed limit @10 bps | pass | pass | ✅ |

- **Plateau (§5, read by hand):** 15 days 0.713 > B1's 0.672 ✅; **25 days 0.660 < 0.672 ❌** → the DEV edge is not
  a plateau.
- **Turnover:** 3.95×/yr vs B1 2.69 on DEV (+47%), 3.39 vs 2.48 on PRE_DEV (+37%): the noisier estimator trades
  more, as the paper reports for the market factor.
- **Where the difference comes from** (calendar-year return, candidate − B1, 5 bps, from the logged return series):
  DEV 2020 +3.4 pp, 2016 +1.2, 2018 −2.1, others within ±1; PRE_DEV 2000 −4.5, 2010 −2.0, 2001 +2.4, and a steady
  −0.7 to −1.7 in 1996–99 and 2012–15. Daily returns correlate 0.990 with B1's (tracking error 1.9%/yr), so this is
  B1 plus noise: half the DEV edge is one year.
- **Gates:** registry N = 809 after this run (+8 trials; 810 after the diagnostic). Family `b1_downside_vol` Hansen
  SPA vs SPY: DEV p = 1.000 raw (0.141 vol-matched; 0.147 over all 7 family series once the diagnostic ran), PRE_DEV
  p = 1.000 (0.121 vol-matched). Nothing in the family beats SPY: every run's CAGR is below SPY's.
- **Hard-rule 10 / SUSPECT flags:** none (DEV Sharpe 0.805 < 1.5; excess Sharpe vs SPY −0.24; max DD 0.58× SPY's;
  +0.049 over B1 < 0.15). Look-ahead diagnostic [`b1-downside-vol-lag1`](b1-downside-vol-lag1.md): PASS (one more
  session of delay moves the excess Sharpe from 0.720 to 0.694). B1 comparator rows reproduce the registry exactly.

**Meaning.** Sizing B1 by downside volatility instead of total volatility looked a little better in 2016–22 and a
little worse in 1993–2015, with slightly deeper drawdowns in both and 40–50% more trading: no reliable improvement.
B1 (slot1) stays as it is; no forward ledger is proposed and the idea is not to be retried with other parameters.

**Evidence grade: B** for "the downside estimator does not reliably improve a long-only, capped B1" (pre-registered,
net of costs, two windows that disagree in sign, the longer and previously unseen-for-this-idea one against);
exploration track.
