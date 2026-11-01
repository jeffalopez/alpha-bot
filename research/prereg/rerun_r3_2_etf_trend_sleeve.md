---
schema: 1
id: rerun-r3-2-etf-trend-sleeve
kind: rerun
family: r3_etf_trend_sleeve
rerun_of: research/prereg/round3_etf_trend_sleeve.md
strategy: alpha_bot.strategies.round3:EtfTrendSleeve
params: {assets: [SPY, EFA, IEF, TLT, GLD, DBC], cash_symbol: CASH, horizons: [21, 63, 126, 252], vol_window: 63}
free_params: [vol_window]
plateau: false
data: {source: longhist, symbols: [SPY, EFA, IEF, TLT, GLD, DBC, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 5, gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 2007-02-28, end: 2015-12-31, bps: [5, 10, 20]}
  - {name: DEV, bps: [5, 10, 20]}
bars:
  # report-only restatement; R3-2's real pass bars applied to the 70/30 blend, not the standalone sleeve
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Reproduction check, not new evidence (P10, 2026-11-01): after the backtest engines were made to refuse shorts
  (CLAUDE.md §4), the R3-2 standalone sleeve's frozen spec is re-run through the research runner and must match its
  registry rows (PRE_DEV 2007-02-28 to 2015-12-31 and DEV at 5/10/20 bps). Every row is kind=rerun.
---
# Re-run: R3-2 `etf_trend_sleeve` standalone (reproduction check after the long-only engine fix)

Registered 2026-11-01. Nothing here is new evidence: the sleeve spec, data and windows are R3-2's
(`research/prereg/round3_etf_trend_sleeve.md`), and every registry row this file produces is `kind="rerun"`.
Purpose: show that making `backtest/engine.py` and `backtest/vector.py` refuse shorts changed no research
result. The single bar (speed limit) is a report-only restatement; R3-2's pass bars applied to the 70/30 blend.
