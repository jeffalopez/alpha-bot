---
schema: 1
id: core-lag1
kind: exploration
family: core_exec
strategy: alpha_bot.strategies.rq_core_lag1:CoreLag1
params: {cash_symbol: CASH, fdm: 1.131574531594665, slippage_bps: 5.0, lag: 1}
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
  - {label: core, strategy: alpha_bot.strategies.round4:CorePortfolio, params: {cash_symbol: CASH, fdm: 1.131574531594665, slippage_bps: 5.0}}
bars:
  # PRE_DEV 2007-02-28 -> 2015-12-31 (R4-1's registered primary window) at 10 bps
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">=", ref: core.sharpe_tbill, plus: -0.05}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: core.abs_max_drawdown, times: 1.15}
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: PRE_DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  # DEV 2016-2022 at 10 bps (core already seen here: a non-inferiority check of the delay, not evidence of an edge)
  - {window: DEV, metric: sharpe_tbill, op: ">=", ref: core.sharpe_tbill, plus: -0.05}
notes: >
  Registered 2026-11-02 from the 2026-11-01 draft (queue refill, main session). Execution-robustness check of the live R4-1 core: the frozen core
  with every target executed one session late (decide at close t-1, fill at open t+1, as when a daily run is
  missed and self-heals the next day). The comparator `core` is the unchanged R4-1 spec (logged as rerun). SPA bar:
  vol-matched, because the core is a risk reducer (its raw SPA vs SPY is p = 1.00 by construction).
---
# Pre-registration: CORE-LAG1, the R4-1 core with a one-session execution delay (EXPLORATION / robustness)

**Status: registered 2026-11-02** (copied unchanged from `draft_20261101_core-lag1.md`; only these status lines changed; strategy, params, windows, data and bars are the draft's). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main session's research agent ahead of the daily cloud engineer.

Registered: 2026-11-02, before any result. **Results seen so far for this idea:** the
undelayed core on PRE_DEV 2007-02 → 2015 (Sharpe 0.796 at 10 bps, excess-of-T-bill 0.717, max DD −10.4%), on DEV
and in every robustness gate; holdout look #2 (2023+, not evidence here). **No delayed version of any book has ever
been run.** DEV and PRE_DEV are seen for the core, so this tests only the *difference* the delay makes.

## 1. Hypothesis
Executing every target of the frozen R4-1 core one session late costs at most 0.05 of excess-of-T-bill Sharpe and at
most +15% of max drawdown on PRE_DEV 2007-02 → 2015 at 10 bps, and the delayed core still beats SPY's excess Sharpe.
Expected: a loss of 0.00–0.03 Sharpe (the trend sleeve and allocator are monthly/quarterly; only B1's and R3-1's
daily vol dial is time-sensitive).

## 2. Causal mechanism: who pays us, and why
- Not a new premium. The core's premia (equity risk premium sized by vol; time-series trend; diversification) are
  slow: trend signals use 1–12 month horizons, so a one-day delay should barely matter. The fast part is the vol
  dial: realized volatility clusters for weeks (GARCH persistence), so a day-old estimate is almost as good.
- Why it matters for the bot: the live system is hands-off and self-heals failed runs on the next session
  (ISSUES.md → Decisions, hands-off operation). If a one-day slip costs a lot, the book's edge lives in execution
  timing we can't guarantee, and the forward exam would be measuring ops luck. Who would "pay" a fast edge: nobody
  reliably; that is the point of checking.
- What would make it fail: a vol dial whose value comes from reacting on the first day of a vol spike (2008-10,
  2011-08), which would show up as a deeper drawdown.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Volatility clustering at daily-to-monthly horizons (Bollerslev 1986 GARCH; Moreira-Muir JF 2017 use month-old vol) [B, in repo] |
| Pervasive | n/a (implementation check of one book) |
| Robust | Signal lags in the literature: momentum skip-a-period checks; delayed execution hurts fast rules most (CXO SACEMS note, practitioner) [C] |
| Investable | Same trades, one session later; turnover unchanged |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_core_lag1.py`, class `CoreLag1(SignalStrategy)`, registered:
  `default_params = {"cash_symbol": "CASH", "fdm": R3_1_FDM, "slippage_bps": 5.0, "lag": 1}`. It builds
  `round4.CorePortfolio(cash_symbol, fdm, slippage_bps)`, computes its daily target weights `W` on the data it is
  given, and returns `W.shift(lag)` (first `lag` rows: the inner weights' first row is not used; hold cash, i.e.
  weight 1 on `cash_symbol`). Its `rebalance` = the inner rebalance dates shifted forward by `lag` sessions on the
  data index. Decision at close t, fill at open t+1 as always, so the effective fill is open t+1 of a decision
  made at close t−1.
- Tests (synthetic panels): weights finite, ≥ 0, sum ≤ 1; no look-ahead (changing a future bar never changes an
  earlier weight); `CoreLag1(lag=0)` equals `CorePortfolio` weights exactly; `lag=1` equals the shifted frame.
- Free parameters: none (lag = 1 session is the smallest possible delay and the self-heal case).
- Costs: 10 bps gate; 5 and 20 bps stress.

## 5. Plateau test
None (no free parameter).

## 6. Primary metric
Excess-of-T-bill Sharpe of the delayed core minus the undelayed core, same window and costs.

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: excess Sharpe ≥ core's − 0.05; max DD ≤ 1.15 × core's; excess Sharpe > SPY's; Carver speed
  limit (absolute basis) passes; family SPA vs SPY **vol-matched** p ≤ 0.10 (family `core_exec`).
- DEV @10 bps: excess Sharpe ≥ core's − 0.05.

PASS = the core's evidence does not depend on same-day execution (no change to anything). FAIL = record a Known
Bug-class ops risk: missed runs must be re-run the same day, and the forward exam must log execution slips.

## 8. Data windows
- PRE_DEV 2007-02-28 → 2015-12-31 (R4-1's registered primary window; all six trend assets live), 10/5/20 bps.
- DEV 2016-01-01 → 2022-12-31, 10 bps. longhist (Yahoo + FRED DTB3), `extend=true`. Nothing on or after 2023-01-01.

## 9. Track
Exploration (implementation robustness). Not a candidate.

## 10. Trial accounting
Main: PRE_DEV 3 costs + DEV 1 = 4 rows (1 robustness_predev, 2 stress, 1 exploration); comparator `core`: 4 rerun
rows. Estimated Actions cost: setup 3 + runner ≈ 8 (8 core evaluations) + publish 1 ≈ 12 minutes.
