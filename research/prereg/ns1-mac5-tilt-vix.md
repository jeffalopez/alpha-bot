---
schema: 1
id: ns1-mac5-tilt-vix
kind: exploration
family: index_reversal_tilt
strategy: alpha_bot.strategies.rq_ns1_mac5_tilt:Mac5ReversalTiltVix
params: {k: 0.18, base: 0.9, w_min: 0.7, w_max: 1.0, vol_window: 60, cash_symbol: CASH, vix_window: 252, vix_symbol: VIX}
free_params: [k]
plateau: false
data: {source: longhist, symbols: [SPY, CASH, VIX], extend: true}
benchmark: SPY
costs: {base_bps: 5, stress_bps: [10, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - DEV
  - {name: PRE_DEV, start: 1993-02-01, end: 2015-12-31, bps: [5, 10]}
comparators: []
bars:
  # DEV 2016-01-04 -> 2022-12-30 (gate)
  - {window: DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEV, bps: 10, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEV, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown}
  - {window: DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
  # PRE_DEV 1993-02-01 -> 2015-12-31 (second regime, also a gate)
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
notes: >
  Registered 2026-11-14 with ns1-mac5-tilt.md (same commit). Trial 2 of 2 in family index_reversal_tilt: the NS-1
  tilt applied only when VIXCLS > its trailing 252-observation median (Nagel RFS 2012), else w = 0.9. Run after
  ns1-mac5-tilt; its family SPA picks up that run's rows through the [family:index_reversal_tilt] tag.
---
# Pre-registration: NS1-MAC5-TILT-VIX, index 5-day reversal tilt, VIX-conditioned (EXPLORATION)

Registered: 2026-11-14, before any result, in the same commit as `research/prereg/ns1-mac5-tilt.md` (trial 1).
Everything in that file's §2, §3, §8, §9 and *Relation to other families* applies unchanged; only the
differences are written here. **Results seen so far for this idea:** none of this rule (same notes on R2I-2 and
`r_spy` as trial 1).

## 1. Hypothesis
The NS-1 tilt applied only on days when VIX is above its trailing one-year median (otherwise a flat 0.9 SPY)
beats buy-and-hold SPY on excess-of-T-bill Sharpe over DEV 2016-2022 at 5 and 10 bps, with no deeper max
drawdown, and over 1993-2015. Nagel (RFS 2012): the reversal is a liquidity-provision return, larger when VIX is
high, so the tilt should earn more per unit of turnover in high-VIX days and trade about half as often.

## 4. Exact spec (frozen)
- Class `Mac5ReversalTiltVix` (`ns1_mac5_tilt_vix`) in `src/alpha_bot/strategies/rq_ns1_mac5_tilt.py`.
- w_t as trial 1 (k 0.18, base 0.9, band [0.7, 1.0], σ₆₀) when VIXCLS_t > the median of the 252 VIX observations
  ending at t (FRED VIXCLS on the SPY calendar, a gap carried forward ≤ 5 sessions); otherwise w_t = 0.9. VIX at
  t is the 16:15 close of day t; the decision fills at the next open, so it is known in time.

| Parameter | Value | Source |
|---|---|---|
| k, band, σ window | as trial 1 | trial 1 §4 |
| VIX median window | 252 observations (one year), strict ">" | NS-1 spec ("VIXCLS > its trailing 252-day median, per Nagel") |

- Costs, windows and runner command as trial 1, with this file's path.

## 5. Plateau test
None (2 trials only, per the queue).

## 6. Primary metric
Excess-of-T-bill Sharpe vs SPY buy-and-hold over the same dates.

## 7. Pass bars (all must hold; decided now)
Identical to trial 1: DEV `sharpe_tbill` > SPY's at 5 and 10 bps; DEV `abs_max_drawdown` ≤ SPY's; DEV family SPA
vs SPY vol-matched p ≤ 0.10 (family `index_reversal_tilt`: this rule + trial 1's registry rows, which this run
reads by family tag); DEV speed limit at 10 bps (absolute) passes; PRE_DEV `sharpe_tbill` > SPY's at 5 bps. The
idea verdict rule is trial 1's §7 (PASS if either prereg passes).

## 10. Trial accounting
Rows: DEV 3 costs + PRE_DEV 2 costs = 5 trial rows (1 exploration, 2 DEV stress, 1 robustness_predev, 1 PRE_DEV
stress), no comparators. Family total with trial 1: 2 trials × 5 cells = 10 trial rows.
