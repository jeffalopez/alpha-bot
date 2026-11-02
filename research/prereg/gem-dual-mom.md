---
schema: 1
id: gem-dual-mom
kind: exploration
family: dual_momentum
strategy: alpha_bot.strategies.rq_gem_dual_mom:GemDualMomentum
params: {us_symbol: SPY, intl_symbol: EFA, bond_symbol: AGG, cash_symbol: CASH, lookback: 252}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, EFA, AGG, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: excess
windows:
  - {name: PRE_DEV, start: 1997-06-30, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators: []
bars:
  # PRE_DEV 1997-06-30 -> 2015-12-31 at 10 bps (the gate). DEV is a report.
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: cagr, op: ">=", ref: bench.cagr, plus: -0.005}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown, times: 0.8}
  - {window: PRE_DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (strategy-evidence.md timing table, 'Dual momentum (GEM)'
  [C], listed, never tested). Antonacci's Global Equity Momentum with the book's 12-month lookback, 0 free
  parameters. Return claim vs SPY, so raw SPA and the excess-basis speed limit. Prior: probably fails.
---
# Pre-registration: GEM-DUAL-MOM, Antonacci's Global Equity Momentum (EXPLORATION)

Registered: 2026-11-02, before any result. Written from the `gem-dual-mom` entry of `research/QUEUE.md` (source:
`research/topics/strategy-evidence.md` → Timing table row "Dual momentum (GEM)" [C]). Run on the Mac (venue
`mac_sandbox`, scrubbed env, empty HOME) by the main session's research agent.
**Results seen so far for this idea:** none by us on any window. Published track records (Antonacci 2014, from
1974; practitioner updates) are known in outline; DEV is a report, PRE_DEV the gate.

## 1. Hypothesis
At each month-end, if SPY's 12-month total return beats T-bills', hold whichever of SPY / EFA had the higher
12-month return, else hold AGG; this beats SPY on excess-of-T-bill Sharpe, keeps CAGR ≥ SPY − 0.5 pp, with ≤ 0.8×
SPY's max drawdown over PRE_DEV 1997-06-30 → 2015-12-31 at 10 bps. Expected (book): Sharpe ≈ +0.2, DD about half.

## 2. Causal mechanism: who pays us, and why
- Absolute (time-series) momentum avoids slow bear markets (MOP 2012) [B]; relative momentum between US and
  international equities (cross-sectional momentum in country indices, Asness-Moskowitz-Pedersen 2013) [B].
- Who pays: investors who stay fully invested through 2000–02 and 2008; the cost is whipsaw (late re-entry after
  V-shaped recoveries) and a monthly-sampled single signal (rebalance timing luck).
- What would kill it: overlap with trend already in the core; few independent switches (≈ 1–2 a year) make the
  edge statistically fragile.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Antonacci 2014 (1974–2013) [C, book backtest]; TSMOM since 1880 (Hurst-Ooi-Pedersen 2017) [B] |
| Pervasive | Equity indices globally (Georgopoulou-Wang 2017) [B] |
| Robust | No parameter (12 months is the book's and MOP's canonical horizon) |
| Investable | 3 liquid ETFs, monthly decisions; speed limit bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_gem_dual_mom.py`, class `GemDualMomentum`: at each month-end close t,
  R_x = close_t / close_{t−252} − 1 (total-return closes) for SPY, EFA, CASH. If R_SPY > R_CASH: 100% in SPY if
  R_SPY ≥ R_EFA else 100% EFA; otherwise 100% AGG. Held to the next month-end; fill at the next open.
- Data: longhist, `extend=true` (EFA = VGTSX before 2001-08, AGG = VBMFX before 2003-09, CASH = DTB3).
- Free parameters: none (`lookback` = 252 is the book's 12 months, fixed).
- Costs: 10 bps gate; 5 and 20 bps stress on PRE_DEV.

## 5. Plateau test
None (no free parameter).

## 6. Primary metric
Excess-of-T-bill Sharpe vs SPY buy-and-hold, PRE_DEV at 10 bps. Secondary: CAGR, max DD, DEV.

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: `sharpe_tbill` > SPY's; `cagr` ≥ SPY's − 0.5 pp; `abs_max_drawdown` ≤ 0.8× SPY's; family SPA vs
  SPY (raw, family `dual_momentum`) p ≤ 0.10; Carver speed limit (excess basis) passes.
- Kill rule: any bar fails; it then stays out of the core (the trend sleeve already holds SPY/EFA/bonds).

## 8. Data windows
- PRE_DEV 1997-06-30 → 2015-12-31 (gate; VGTSX starts 1996-04, so 12-month returns exist from mid-1997), DEV
  2016-01-01 → 2022-12-31 @10 bps (report). Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration. A PASS is a candidate for a confirmation prereg / forward test only.

## 10. Trial accounting
Main: PRE_DEV 3 (1 robustness_predev + 2 stress) + DEV 1 = 4 registry rows, no comparators.
