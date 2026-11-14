---
schema: 1
id: ns3-shock-freeze-2p5
kind: exploration
family: spy_vol_timing
strategy: alpha_bot.strategies.rq_ns3_shock_freeze:SpyVolTargetShockFreeze
params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH, shock_threshold: -0.025, freeze_sessions: 5}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5]}
  - {name: DEEPHIST, start: 1927-01-31, end: 1992-12-31, bps: [10]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH}}
bars:
  # Gate 1: SPY (VFINX-spliced history for warm-up) 1993-01-29 -> 2015-12-31, daily. Improvement vs plain B1.
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: PRE_DEV, bps: 5, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: PRE_DEV, metric: cagr, op: ">", ref: b1.cagr}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown, plus: 0.03}
  - {window: PRE_DEV, metric: turnover, op: "<", ref: b1.turnover}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  # Gate 2: Ken French daily US market 1927-01-31 -> 1992-12-31 (1929-32, 1937, 1962, 1973-74, 1987), monthly stats.
  - {window: DEEPHIST, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: DEEPHIST, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown, plus: 0.03}
notes: >
  Registered 2026-11-14 together with research/prereg/ns3-shock-freeze.md (trial 1, -3%). Trial 2 of 2 of NS-3:
  identical spec, windows, costs and bars, with the shock threshold at -2.5% (the +1 trial NS-3 lists). Family
  spy_vol_timing; the runner's family SPA here includes trial 1's tagged rows. The idea-level verdict and the extra
  full-family SPA bar are defined in ns3-shock-freeze.md section 7.
---
# Pre-registration: NS3-SHOCK-FREEZE-2P5, trial 2 of NS-3: the freeze at -2.5% (EXPLORATION, 2nd-look rules)

Registered: 2026-11-14, before any result, in the same commit as trial 1 (`research/prereg/ns3-shock-freeze.md`).
**Results seen so far:** none for the freeze rule (see trial 1's file for what has been seen of plain B1).

Everything is as in `ns3-shock-freeze.md` (§1–§9: hypothesis, mechanism, exact spec, windows, costs, episodes,
attribution, too-good check) except one number:

| Parameter | Value | Source |
|---|---|---|
| shock_threshold | −0.025 | NS-3's pre-listed second trial ("+1 at −2.5%"), fixed before any run |

## 7. Bars
The front-matter bars above are trial 1's, unchanged (PRE_DEV 1993–2015 vs b1 at 10 and 5 bps, CAGR, max DD + 3 pp,
turnover, speed limit; DEEPHIST 1927–1992 Sharpe and max DD + 3 pp). This file's own verdict is reported. Its role in
the idea-level verdict (trial 1's §7): it must have `sharpe_tbill` > b1's on PRE_DEV at 10 bps; it cannot rescue a
failed trial 1. It is a member of the full-family SPA computed after both runs.

## 10. Trial accounting
4 trial rows (PRE_DEV 10 + 5 bps, DEEPHIST, DEV) + 4 b1 rows (kind=rerun). Run once, after trial 1.
