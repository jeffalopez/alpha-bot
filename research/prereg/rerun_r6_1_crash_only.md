---
schema: 1
id: rerun-r6-1-crash-only
kind: rerun
family: r6_crash_only
rerun_of: research/prereg/round6_crash_only.md
strategy: alpha_bot.strategies.round6:SpyCrashOnly
params: {cash_symbol: CASH}
free_params: [v_hi, v_target]
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: INTL, start: 2000-01-01, end: 2022-12-31, bps: [10]}
  - {name: DEV, bps: [10]}
  - {name: DEEPHIST, start: 1970-01-31, end: 1992-12-31, bps: [10]}
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {cash_symbol: CASH}}
bars:
  # (a) PRE_DEV 1993-01-29 -> 2015-12-31 at 10 bps, exactly R6-1 §7(a)
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">=", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">=", ref: b1.sharpe_tbill, plus: -0.05}
  - {window: PRE_DEV, metric: sharpe, op: ">=", ref: bench.sharpe}
  - {window: PRE_DEV, metric: sharpe, op: ">=", ref: b1.sharpe, plus: -0.05}
  - {window: PRE_DEV, metric: cagr, op: ">=", ref: bench.cagr, plus: -0.005}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown, times: 0.8}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  # (b) international 2000-2022 at 10 bps, 7 country ETFs, >= 5/7 each, exactly R6-1 §7(b)
  - {window: INTL, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill, min_count: 5}
  - {window: INTL, metric: sharpe, op: ">", ref: bench.sharpe, min_count: 5}
  - {window: INTL, metric: cagr, op: ">=", ref: bench.cagr, plus: -0.01, min_count: 5}
notes: >
  Proof run of the research runner: R6-1's frozen spec and bars, re-expressed as runner front-matter. Every row is
  kind=rerun (no new trials). The runner must reproduce the registry rows of 2026-11-01 (PRE_DEV 5/10/20 bps,
  the 7 international rows, the corrected DEV row, deep history) and R6-1's FAIL verdict.
---
# Re-run: R6-1 `spy_crash_only` through the research runner (proof of the runner, not new evidence)

Registered 2026-11-01, after R6-1's single run (`research/prereg/round6_crash_only.md`, run by
`scripts/round6_crash_only.py`; result in RESEARCH.md → Round 6: ❌ FAIL). Nothing here is new evidence: the spec,
windows, costs and bars are R6-1's, unchanged, and every registry row this file produces is `kind="rerun"`.

Purpose: prove that the autonomous research runner (`python -m alpha_bot.research.runner run <this file>`)
reproduces an existing completed trial bit for bit (registry metrics and saved return series) and reaches the
same verdict from the same pre-registered bars.

Mapping to R6-1:
- §7(a) PRE_DEV gate at 10 bps, plus the 5 bps report and the 20 bps stress run → window `PRE_DEV`, costs
  [10, 5, 20] (bars are evaluated at the first, 10 bps). B1 (`spy_voltarget`, σ* = 16%) is the comparator.
- §7(b) international 2000–2022 at 10 bps on EWJ, EWG, EWU, EWC, EWA, EWL, EWQ (`SymbolSwap`, cash = US
  T-bills), ≥ 5/7 for each of the three bars → window `INTL`.
- §7(c) deep history 1970-01 → 1992-12 on the Ken French daily market (report only) → window `DEEPHIST`.
- §7(d) DEV 2016-01-04 → 2022-12-30 at 10 bps (report only) → window `DEV`. The registry row to match is the
  corrected 03:34:52 row (after the `with_initial_decision` fix).
- Not mapped (report-only in R6-1, not part of the verdict): the stress rehearsal, the correlated-shock table,
  the SPA reported on PRE_DEV over {crash-only, B1} (the runner computes it anyway), and the US reference row of
  the international table.

Holdout (2023-01-01 → today): never evaluated, as in R6-1 §0. The runner cannot evaluate it.
