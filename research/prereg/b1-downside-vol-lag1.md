---
schema: 1
id: b1-downside-vol-lag1
kind: exploration
family: b1_downside_vol
strategy: alpha_bot.strategies.rq_b1_downside_vol:SpyDownsideVolTarget
params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH, semi_scale: 2.0, min_neg: 3, extra_lag: 1}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 5, stress_bps: [], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: DEV, bps: [5]}
comparators:
  - {label: dv, strategy: alpha_bot.strategies.rq_b1_downside_vol:SpyDownsideVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH, semi_scale: 2.0, min_neg: 3, extra_lag: 0}}
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH}}
bars:
  # Look-ahead diagnostic: one extra session of delay may change the result only slightly.
  - {window: DEV, metric: sharpe_tbill, op: ">=", ref: dv.sharpe_tbill, plus: -0.10}
  - {window: DEV, metric: sharpe_tbill, op: "<=", ref: dv.sharpe_tbill, plus: 0.10}
  - {window: DEV, metric: cagr, op: ">=", ref: dv.cagr, plus: -0.015}
  - {window: DEV, metric: cagr, op: "<=", ref: dv.cagr, plus: 0.015}
notes: >
  Registered 2026-12-20 together with b1-downside-vol.md, before any result. A harness diagnostic, not a candidate:
  the same rule with the raw exposure delayed one more session. It is logged as a trial (counted in N and in the
  family SPA) but can never be selected or proposed, whatever it shows.
---
# Pre-registration: B1-DOWNSIDE-VOL-LAG1, look-ahead diagnostic for `spy_downvol_target` (EXPLORATION)

Registered: 2026-12-20, before any result, in the same commit as
[`b1-downside-vol.md`](b1-downside-vol.md). **Results seen so far:** none (see that file).

## 1. Hypothesis
If the candidate's weights use only data available at the decision time, delaying the raw exposure by one more
session (`extra_lag: 1`) changes its DEV result only slightly: excess-of-T-bill Sharpe within ±0.10 and CAGR
within ±1.5 pp/yr of the undelayed candidate at 5 bps. A book that secretly used the day's own return would lose
far more than that when delayed (the project's `core-lag1` test found a one-session delay costs 0.023 Sharpe on
the core; a look-ahead in a daily vol rule is worth several tenths).

## 2. Causal mechanism
None claimed. This is a harness check for look-ahead bias in the volatility estimate (CLAUDE.md §3: results that
look too good are probable bugs; here the check is run whatever the result looks like).

## 3. Berkin-Swedroe criteria
Not applicable (no strategy claim).

## 4. Exact spec (frozen)
`rq_b1_downside_vol:SpyDownsideVolTarget` with the primary's params and `extra_lag: 1`: the raw exposure series
`min(1, 0.16/σ̂⁻)` is shifted one session later before the 0.10 band is applied. Comparators: `dv` (the primary,
`extra_lag: 0`) and `b1` (frozen B1), both logged as rerun rows. No free parameter. DEV, 5 bps only.

## 5. Plateau test
None.

## 6. Primary metric
`sharpe_tbill` and `cagr` of the delayed book minus the undelayed one, DEV at 5 bps.

## 7. Pass bars (decided now)
|Δ sharpe_tbill| ≤ 0.10 and |Δ CAGR| ≤ 1.5 pp/yr vs `dv`. A FAIL here marks the primary's result **SUSPECT**
(probable look-ahead) until the code is audited; a PASS says nothing about the idea's merit. The delayed book is
never a candidate, even if it looks better than the primary. No SPA or speed-limit bar (not a candidate).

## 8. Data windows
DEV 2016-01-01 → 2022-12-31 only. Nothing on or after 2023-01-01.

## 9. Track
Exploration (diagnostic).

## 10. Trial accounting
1 exploration row (counted as a trial) + 2 comparator rerun rows = 3 registry rows. Run once, after the primary.
