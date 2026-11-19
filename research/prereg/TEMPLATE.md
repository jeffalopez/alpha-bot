---
# Machine-readable spec for the research runner (schema v1, src/alpha_bot/research/prereg.py). Fill it in, commit,
# then run `python -m alpha_bot.research.runner run research/prereg/<id>.md` (or dispatch research-run.yml on a
# research branch). The runner refuses: an uncommitted file, any edit after the first run (sha256 recorded in
# research/prereg_runs.csv), > 3 free params, costs < 5 bps, and any window or date on/after 2023-01-01.
schema: 1
id: <id>                               # [a-z0-9][a-z0-9_-]; results in research/results/<id>.md + .json
kind: trial                            # trial (confirmation) | exploration | rerun (needs rerun_of)
family: <family>                       # SPA family tag shared by every prereg of this idea (default: id)
strategy: alpha_bot.strategies.<module>:<Class>
params: {}                             # overrides of the class's default_params
free_params: []                        # ≤ 3 names, each a literature default (§4)
plateau: true                          # also run every free param at x0.75 / x1.25 (§5, logged trials)
data: {source: longhist, symbols: [SPY, CASH], extend: true}   # or {source: alpaca_universe, universe_size: 500, universe_tag: v2, delisting: edgar}
benchmark: SPY
costs: {base_bps: 5, stress_bps: [10, 20], gate_bps: 10}
speed_limit_basis: excess              # excess | absolute (risk-reduction sleeve)
windows:                               # DEV | PRE_DEV | INTL | DEEPHIST (the first one is the primary)
  - DEV
  - PRE_DEV
comparators: []                        # e.g. {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {cash_symbol: CASH}}
bars:                                  # §7, decided now; PASS needs every bar
  - {window: DEV, metric: psr_excess, op: ">=", value: 0.80}
  - {window: DEV, metric: dsr, op: ">", value: 0.95}
  - {window: DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: DEV, bps: 20, metric: sharpe, op: ">", ref: bench.sharpe}
---
# Pre-registration: <ID> `<strategy_name>` (<EXPLORATION | CONFIRMATION> track)

Copy this file to `research/prereg/<id>.md`, fill in every section **and the front-matter block above** (the
runner executes exactly that block; the prose explains it), and **commit it before the first run**. Nothing below may change after a result is seen. Amendments are allowed only
before any result, must be dated, and may only make the bars stricter.

Registered: YYYY-MM-DD, before any results. Results seen so far for this idea: <none | list them;
if DEV was already looked at, DEV cannot count as evidence>.

## 1. Hypothesis
One sentence, falsifiable: *who* (universe), *what* (signal), *how much* (expected effect, e.g.
excess Sharpe ≈ +0.1–0.2 vs SPY after costs), *over what horizon*.

## 2. Causal mechanism: who pays us, and why
- Economic story (risk premium, behavioral bias, structural or institutional constraint).
- **Who is on the other side** of the trade, and why they keep paying (RESEARCH.md → Books, Ilmanen/Pedersen).
- Why the edge should survive after publication and costs. What would make it disappear?
- No conditioning on post-outcome variables (López de Prado, causal factor investing).

## 3. Berkin-Swedroe criteria (each: evidence + source)
| Criterion | Evidence (cite) |
|---|---|
| Persistent (across long periods, incl. pre-2016) | |
| Pervasive (across markets, sectors, sizes) | |
| Robust (across definitions; plateau below) | |
| Investable (survives realistic costs at our size; speed limit below) | |
| Intuitive (the mechanism in §2) | |

## 4. Exact spec (frozen)
- Universe and point-in-time rules (filing dates, membership as of each date).
- Signal formula, lookbacks, lags. Decision at close t, fill at open t+1.
- Portfolio construction (selection, weighting, caps, buffers, cash asset), rebalance schedule.
- **Free parameters: ≤ 3**, each set to a **literature default** (cite), never estimated on DEV.

| Parameter | Value | Source |
|---|---|---|
| | | |

- Costs: 5 bps base (intraday more); stress at 10 and 20 bps.
- Code path: `strategies/<module>.py::<Class>`; runner command.

## 5. Plateau test (±25%)
Every free parameter is also run at ×0.75 and ×1.25 (one at a time, others at default). All
neighbors are logged as trials. **Pass requires every neighbor to also clear the primary bar**
(PSR of excess ≥ the bar in §7 minus 0.10). A spike is a fail.

## 6. Primary metric
**PSR of daily excess-over-SPY returns** (`probabilistic_sharpe` on strategy − SPY, same window),
SPY buy-and-hold over exactly the same dates. Secondary: Sharpe, max drawdown, CAGR, per-year table.
**Report every Sharpe twice: rf = 0 (`sharpe`) and in excess of T-bills (`sharpe_tbill`)**, for the strategy, SPY
and every comparator, and judge Sharpe comparisons on the T-bill basis (a cash-heavy book's rf = 0 Sharpe counts
T-bill yield as skill: R5-1's DEV edge over R3-2 shrank from +0.15 to +0.03 net of T-bills).

## 7. Pass bars (all must hold; decided now)
- PSR(excess vs SPY) ≥ 0.80 on DEV (or the pre-2016 window, for the confirmation track if DEV is seen).
- DSR > 0.95 with **N = the full registry** (`trial_stats()`, ISSUES.md rule: V from daily-class rows; an
  intraday / auction-fill strategy uses `variance_class="intraday"`).
- **Hansen SPA vs SPY** (`validation.spa_registry`, stationary bootstrap, excess mode) over this
  idea's family *including all its plateau neighbors*: p(SPA_c) ≤ 0.10.
- **Carver speed limit** at 10 bps (`validation.speed_limit_from_returns`, `basis="excess"` for an
  excess-return claim, `"absolute"` for a risk-reduction sleeve): cost in Sharpe units ≤ ⅓ × 0.75 ×
  pre-cost Sharpe.
- Harvey-Liu BHY-haircut excess Sharpe > 0 (`validation.summarize`).
- Sharpe > SPY's at 20 bps.
- CSCV PBO < 0.5 (`validation.pbo`) across the plateau grid, if it has ≥ 4 configs.
- Stock-selection signals: monthly cross-sectional IC (`validation.cross_sectional_ic`) lag-1 mean
  > 0 with t ≥ 2 over the full universe, before any portfolio backtest.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 (`research.run_dev`), all design and comparison.
- **PRE_DEV:** 1993 → 2015 (`periods.run_predev`), once, DEV-frozen params, `robustness_predev`.
  Pre-committed pass rule: <…>.
- **Start-date robustness (ETF / allocation strategies; name it now):** the window start depends on the youngest
  fund's first bar, and one year more or less can move Sharpe a lot (R3-2 PRE_DEV 0.817 from 2007-02-28 vs 0.679
  from 2008-01-02). Name the alternative start dates here (e.g. the first bar of every leg, and +12 months), run
  them as logged `robustness` rows with the same frozen spec, and pre-commit what they must show (e.g. the primary
  bar's sign holds at every start). Results are reported next to the primary window, never used to pick a start.
  Start dates: <…>. Rule: <…>.
- **Holdout:** 2023-01-01 → today, once, via `backtest/holdout.py` only, after every bar above.
  Pre-committed pass rule: <…>. Look number expected: <#>.

## 9. Track
- **Exploration:** cheap, labeled exploratory, never deployable directly; promote by writing a new
  confirmation pre-registration.
- **Confirmation:** must pass DEV (or pre-2016 if DEV is seen) + PRE_DEV + holdout + ≥ 3 months of
  paper incubation before capital.

Front-matter bar metrics: `sharpe`, `sharpe_tbill` (in excess of T-bills), `cagr`, `vol`, `max_drawdown`,
`abs_max_drawdown`, `turnover`, `psr_excess`, `sharpe_vs_bench`, `dsr` (N = the whole registry), `speed_limit_pass`
(1/0 at `gate_bps`), `speed_limit_cost`, `n_obs`; per window `spa_p`, `spa_p_volmatched` (DEV / PRE_DEV only; DEEPHIST
also has no `psr_excess`, `dsr` or speed limit: the validator refuses bars that could never pass). Compare with `value`, or
with `ref: bench.<m>` / `<comparator label>.<m>` (× `times` + `plus`); INTL bars count countries (`min_count`).
`kind: trial` must include the `spa_p` and `speed_limit_pass` bars (§6). CSCV PBO and the cross-sectional IC are
not computed by the runner yet: run them by hand if §7 needs them.

## 10. Trial accounting
Expected number of registry rows (base + plateau + stress + robustness + start-date checks): <n>. Every row is
logged; re-runs of identical specs use `kind="rerun"`. Hand-run scripts must name this file when they log
(`research.use_prereg("<id>")` or `log_trial(..., prereg="<id>")`; research/README.md → Rules): `log_trial`
refuses trial rows for `research/trials.csv` without a committed prereg.
