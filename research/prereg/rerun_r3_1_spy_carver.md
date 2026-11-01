---
schema: 1
id: rerun-r3-1-spy-carver
kind: rerun
family: r3_spy_carver
rerun_of: research/prereg/round3_spy_carver.md
strategy: alpha_bot.strategies.round3:SpyCarver
params: {sigma_target: 0.16, vol_window: 20, trend_weight: 0.5, band: 0.1, cash_symbol: CASH, fdm: 1.131574531594665, fdm_end: "1993-01-29"}
free_params: [sigma_target, trend_weight, vol_window]
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 5, gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [5, 10, 20]}
  - {name: DEV, bps: [5, 10, 20]}
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {cash_symbol: CASH}}
bars:
  # R3-1 bar 1 (PRE_DEV vs B1, here at the 5 bps base cost), bar 2 (speed limit), bar 3 (DEV non-inferiority)
  - {window: PRE_DEV, metric: sharpe, op: ">=", ref: b1.sharpe}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: DEV, metric: sharpe, op: ">=", ref: b1.sharpe, plus: -0.10}
notes: >
  Reproduction check, not new evidence (P10, 2026-11-01): after the backtest engines were made to refuse shorts
  (CLAUDE.md §4), R3-1's frozen spec is re-run through the research runner and must match its registry rows
  (2026-11-01T01:12, PRE_DEV and DEV at 5/10/20 bps). Every row is kind=rerun.
---
# Re-run: R3-1 `spy_carver` (reproduction check after the long-only engine fix)

Registered 2026-11-01. Nothing here is new evidence: the spec, windows and costs are R3-1's
(`research/prereg/round3_spy_carver.md`; FDM frozen at the value R3-1 estimated on pre-1993 VFINX), and every
registry row this file produces is `kind="rerun"`. Purpose: show that making `backtest/engine.py` and
`backtest/vector.py` refuse shorts changed no research result. The bars restate R3-1's pass bars 1–3 as runner
front-matter (bar 1 at the 5 bps base cost only); the verdict is not a new decision on R3-1.
