---
schema: 1
id: core-tranche
kind: exploration
family: core_exec
strategy: alpha_bot.strategies.rq_core_tranche:CoreTranche
params: {cash_symbol: CASH, fdm: 1.131574531594665, slippage_bps: 5.0, n_tranches: 4}
free_params: [n_tranches]
plateau: true
data: {source: longhist, symbols: [SPY, EFA, IEF, TLT, GLD, DBC, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 2007-02-28, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: core, strategy: alpha_bot.strategies.round4:CorePortfolio, params: {cash_symbol: CASH, fdm: 1.131574531594665, slippage_bps: 5.0}}
bars:
  # PRE_DEV 2007-02-28 -> 2015-12-31 (R4-1's registered primary window) at 10 bps: non-inferiority + cost check
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">=", ref: core.sharpe_tbill, plus: -0.03}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: core.abs_max_drawdown, times: 1.05}
  - {window: PRE_DEV, metric: turnover, op: "<=", ref: core.turnover, times: 1.25}
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: PRE_DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  # DEV 2016-2022 at 10 bps (core seen here: non-inferiority only)
  - {window: DEV, metric: sharpe_tbill, op: ">=", ref: core.sharpe_tbill, plus: -0.05}
notes: >
  Registered 2026-11-02 from the 2026-11-01 draft (queue refill, main session). Execution change for the live R4-1 core: the monthly ETF trend
  sleeve (40% budget, the core's highest-turnover sleeve) is split into n equal tranches that rebalance on
  staggered dates, removing the dependence on one month-end date (rebalance timing luck). The claim is
  non-inferiority with less path dependence, not a higher Sharpe. Comparator `core` = unchanged R4-1 (rerun rows).
---
# Pre-registration: CORE-TRANCHE, the R4-1 core with a tranched trend sleeve (EXPLORATION / execution)

**Status: registered 2026-11-02** (copied unchanged from `draft_20261101_core-tranche.md`; only these status lines changed; strategy, params, windows, data and bars are the draft's). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main session's research agent ahead of the daily cloud engineer.

Registered: 2026-11-02, before any result. **Results seen so far for this idea:** the
untranched core on PRE_DEV 2007-02 → 2015 (10 bps: Sharpe 0.796, excess-of-T-bill 0.717, max DD −10.4%, turnover
≈ 3.7×/yr), DEV and every robustness gate; the trend sleeve alone (round 3). **No tranched or date-shifted version
of any sleeve has been run.** Both windows are seen for the core, so only the tranching *difference* is tested.

## 1. Hypothesis
Splitting the core's monthly trend sleeve into 4 tranches that rebalance on month-end + 0/5/10/15 sessions leaves
the core's excess-of-T-bill Sharpe within 0.03 and its max drawdown within +5% of the untranched core on PRE_DEV
2007-02 → 2015 at 10 bps, at ≤ 1.25× its turnover. Expected: same mean, smaller dependence on the rebalance date
(Hoffstein-Sibears-Faber: tranching N ways cuts rebalance timing luck by ≈ 1/N).

## 2. Causal mechanism: who pays us, and why
- No new premium: a trend signal sampled on one calendar day per month is a noisy draw of a slow signal. Two
  identical books rebalanced on different days can end years apart (timing luck), which is pure variance, not
  edge. Averaging N staggered copies keeps the expected premium and cuts that variance.
- Who pays: nobody; the gain is lower implementation risk, and less exposure to month-end flow patterns (all
  month-end rebalancers trade on the same days).
- Why it matters: the core's PRE_DEV evidence is one rebalance-date path; if the live book trades on a different
  phase, its forward results could differ by timing luck alone. Tranching makes the live book closer to the
  average path.
- What would kill it: costs (4× more trade dates, each smaller; fixed per-trade costs would hurt, our model is
  per-dollar), or a real month-end effect that the untranched sleeve was harvesting.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Timing luck is structural: it rises with rebalance interval and turnover (Hoffstein, Sibears & Faber, "Rebalance Timing Luck: The Difference between Hired and Fired", Journal of Index Investing 2019, abstract read) [B] |
| Pervasive | Factor portfolios: annualized timing luck 1.1–4.4% for 100-stock semi-annual books (Newfound, Nov 2019) [C, practitioner]; GTAA rebalance-date dispersion (Gabriel-Pagani-Zarattini 2025, SSRN) [C] |
| Robust | Plateau at 3 and 5 tranches below |
| Investable | Same assets; turnover bar ≤ 1.25×; Zarattini-Pagani (SSRN 5747964, 2026) warn tranching costs can exceed benefits for small books with fixed costs [C] |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_core_tranche.py`:
  - `TranchedTrendSleeve(SignalStrategy)`: `n_tranches` copies of the frozen `round3.EtfTrendSleeve` signal
    (assets SPY/EFA/IEF/TLT/GLD/DBC, horizons 21/63/126/252, 63-day inverse vol, trend vs CASH). Tranche k
    (k = 0..n−1) takes its decisions at the session `k × floor(21 / n)` sessions after each month-end decision
    session (`library.month_end_decisions`) and holds its weights until its next decision. Sleeve weight = mean of
    the tranches' held weights. Before a tranche's first decision it holds cash. `rebalance` = union of all
    tranche decision dates.
  - `CoreTranche(SignalStrategy)`, registered, `default_params = {"cash_symbol": "CASH", "fdm": R3_1_FDM,
    "slippage_bps": 5.0, "n_tranches": 4}`: exactly `round4.CorePortfolio` (B1 / R3-1 / trend, budgets 40/20/40,
    `CORE_ALLOCATOR` blend 0.5, quarterly, 5% band) with the trend sleeve replaced by `TranchedTrendSleeve`.
- Tests (synthetic panels): weights finite, ≥ 0, sum ≤ 1; no look-ahead; `n_tranches=1` reproduces
  `CorePortfolio` weights exactly; with n = 4 the decision offsets are 0/5/10/15 sessions; defaults match this file.
- Free parameter (1): `n_tranches = 4`. Source: Hoffstein-Sibears-Faber's overlapping-portfolio construction (one
  tranche per rebalance sub-period; ≈ weekly tranches for a monthly book). Plateau 3 / 5.
- Costs: 10 bps gate; 5 and 20 bps stress.

## 5. Plateau test (±25%)
`n_tranches` 3 (offsets 0/7/14) and 5 (0/4/8/12/16), PRE_DEV @10 bps, logged as plateau trials. Reported; the
runner's automatic plateau bar only applies to PSR bars, which this non-inferiority test doesn't use. Reading
rule decided now: if either neighbour fails the first Sharpe bar, the write-up must say "not robust to N".

## 6. Primary metric
Excess-of-T-bill Sharpe of the tranched core minus the untranched core, same window and costs.

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: excess Sharpe ≥ core's − 0.03; max DD ≤ 1.05 × core's; turnover ≤ 1.25 × core's; excess
  Sharpe > SPY's; speed limit (absolute basis) passes; family SPA vs SPY **vol-matched** p ≤ 0.10 (family
  `core_exec`; the core is a risk reducer, so raw SPA is p = 1.00 by construction).
- DEV @10 bps: excess Sharpe ≥ core's − 0.05.

PASS = candidate for a live execution change of the core (main session decides; forward exam rules apply).
FAIL = keep the single month-end date and log the timing-luck caveat on the core's evidence.

## 8. Data windows
- PRE_DEV 2007-02-28 → 2015-12-31 (R4-1's primary window), 10/5/20 bps. DEV 2016–2022, 10 bps. longhist,
  `extend=true`. Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration (execution). Not a new candidate.

## 10. Trial accounting
Main: PRE_DEV 3 costs + DEV 1 = 4 rows; plateau: 2 rows (PRE_DEV @10); comparator `core`: 4 rerun rows.
Exact count (filled in at registration, 2026-11-02): the runner runs the plateau neighbours at every cost of the
primary window, so plateau = 2 neighbours × 3 PRE_DEV costs = 6 rows (the §5 reading uses the 10 bps rows); total
4 + 6 = 10 trial rows + 4 comparator reruns = 14 registry rows.
Estimated Actions cost: setup 3 + runner ≈ 12 (10 core evaluations, the tranched one ≈ 4 sleeves) + publish 1 ≈
16 minutes.
