---
schema: 1
id: trend-def-12m
kind: exploration
family: etf_trend_def
strategy: alpha_bot.strategies.round3:EtfTrendSleeve
params: {assets: [SPY, EFA, IEF, TLT, GLD, DBC], cash_symbol: CASH, horizons: [252], vol_window: 63}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, EFA, IEF, TLT, GLD, DBC, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 2007-02-28, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: sleeve, strategy: alpha_bot.strategies.round3:EtfTrendSleeve, params: {assets: [SPY, EFA, IEF, TLT, GLD, DBC], cash_symbol: CASH, horizons: [21, 63, 126, 252], vol_window: 63}}
bars:
  # PRE_DEV 2007-02-28 -> 2015-12-31 at 10 bps (R3-2's window; DBC needs 2006-02 + 252 days)
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">=", ref: sleeve.sharpe_tbill, plus: -0.10}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: sleeve.abs_max_drawdown, times: 1.25}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  # DEV 2016-2022 at 10 bps (the frozen sleeve was seen here; a non-inferiority check, not evidence of an edge)
  - {window: DEV, metric: sharpe_tbill, op: ">=", ref: sleeve.sharpe_tbill, plus: -0.10}
  - {window: DEV, metric: abs_max_drawdown, op: "<=", ref: sleeve.abs_max_drawdown, times: 1.25}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (queue refill 2026-11-01). Definition-robustness check of
  the live core's ETF trend sleeve (R3-2): the canonical 12-month time-series momentum signal
  (Moskowitz-Ooi-Pedersen 2012) in place of the frozen 1/3/6/12-month blend. No new code, 0 free parameters.
  Non-inferiority vs the frozen sleeve (comparator `sleeve`, rerun rows), so no SPA bar.
---
# Pre-registration: TREND-DEF-12M, the core's trend sleeve with a 12-month-only trend signal (EXPLORATION)

Registered: 2026-11-02, before any result. Written from the `trend-def-12m` entry of `research/QUEUE.md` (source:
`research/topics/strategy-evidence.md` → *Queue refill 2026-11-01*; R3-2 results in
`research/topics/results-rounds2-3.md`). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main
session's research agent ahead of the daily cloud engineer.
**Results seen so far for this idea:** the frozen 4-horizon sleeve on PRE_DEV 2007-02..2015 and DEV (R3-2, rerun
2026-11-01). The 12-month-only variant has never been run by us on any window. Since DEV has been seen for the
comparator, both windows are non-inferiority checks, not evidence of an edge.

## 1. Hypothesis
Replacing the frozen sleeve's trend filter (an asset is "on" only if the mean of its 21/63/126/252-day returns in
excess of T-bills' is > 0 — `round3.trend_on`) with the single 252-day horizon (12-month return > T-bills') gives a sleeve whose excess-of-T-bill Sharpe is within
0.10 of the frozen sleeve's and whose max drawdown is ≤ 1.25× the frozen sleeve's, on PRE_DEV 2007-02-28 → 2015-12-31
and on DEV, at 10 bps. Expected: Sharpe gap within ±0.1 (MOP 2012 find similar results across 1–12 months).

## 2. Causal mechanism: who pays us, and why
- Time-series momentum: under-reaction then delayed over-reaction, and slow-moving capital (Moskowitz-Ooi-Pedersen,
  JFE 2012) [B]. The claim tested is not the edge but that the sleeve's edge does not hinge on its exact
  definition.
- What would make it fail: if the sleeve's drawdown control comes from the short (1–3 month) horizons exiting fast
  in 2008, the 12-month signal would hold risk assets longer into crashes (a deeper drawdown).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | TSMOM in every decade since 1880 (Hurst-Ooi-Pedersen 2017) [B] |
| Pervasive | 58 futures, 4 asset classes (MOP 2012) [B] |
| Robust | This test (definition robustness) |
| Investable | Monthly rebalance, 6 liquid ETFs; speed limit bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- Strategy: `alpha_bot.strategies.round3:EtfTrendSleeve` with `horizons: [252]`; every other parameter the frozen
  R3-2 value. **No new code.** Month-end decisions, fill at the next open; inverse-vol (63-day) weights over the
  assets that are "on"; the rest in CASH (DTB3).
- Comparator `sleeve`: the frozen R3-2 spec (`horizons: [21, 63, 126, 252]`), logged as rerun rows.

| Parameter | Value | Source |
|---|---|---|
| horizons | [252] | MOP 2012 canonical 12-month TSMOM (the hypothesis, not tuned) |
| vol_window | 63 | R3-2 frozen |

- Costs: 10 bps gate; stress 5 and 20 bps on PRE_DEV.

## 5. Plateau test
None (`plateau: false`): horizons is a tuple, and the test itself is the definition change.

## 6. Primary metric
`sharpe_tbill` gap vs the frozen sleeve on PRE_DEV at 10 bps. Secondary: max drawdown, CAGR, turnover, DEV.

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: `sharpe_tbill` ≥ sleeve's − 0.10; `abs_max_drawdown` ≤ 1.25× sleeve's; speed limit (absolute
  basis) passes.
- DEV @10 bps: `sharpe_tbill` ≥ sleeve's − 0.10; `abs_max_drawdown` ≤ 1.25× sleeve's.
- **SPA:** no bar: a non-inferiority test vs the frozen sleeve, not a claim to beat SPY (the sleeve is a
  diversifier inside the core). The runner reports the family SPA anyway.
- Reading: a PASS changes nothing (the sleeve is definition-robust); a FAIL flags the core's sleeve as
  definition-sensitive, a caveat on its A-grade drawdown evidence.

## 8. Data windows
- PRE_DEV 2007-02-28 → 2015-12-31 (gate), DEV 2016-01-01 → 2022-12-31 (gate, non-inferiority). Nothing on or after
  2023-01-01. No holdout look.

## 9. Track
Exploration (robustness). Never deployable on its own.

## 10. Trial accounting
Expected rows: main PRE_DEV × 3 costs (1 robustness_predev + 2 stress) + DEV × 1 (exploration) = 4 trial rows, plus
4 comparator rows (kind=rerun) = 8 registry rows.
