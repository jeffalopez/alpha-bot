---
schema: 1
id: country-mom
kind: exploration
family: country_mom
strategy: alpha_bot.strategies.rq_country_mom:CountryMomentum
params: {cash_symbol: CASH, top_n: 3, lookback: 252, skip: 21}
free_params: [top_n]
plateau: true
data: {source: longhist, symbols: [SPY, EWJ, EWG, EWU, EWC, EWA, EWL, EWQ, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: excess
windows:
  - {name: PRE_DEV, start: 1997-04-30, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators: []
bars:
  # PRE_DEV 1997-04-30 -> 2015-12-31 at 10 bps (the gate). DEV is a report.
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (queue refill 2026-11-01). Cross-country momentum
  (Asness-Moskowitz-Pedersen JF 2013): each month the top 3 of 8 markets (SPY + 7 iShares country ETFs) by 12-1 month
  return, equal weight, each slot in T-bills if its 12-1 return is below T-bills'. 1 free parameter (top_n = 3;
  plateau 2 / 4). Return claim vs SPY, so raw SPA and the excess-basis speed limit. Prior: probably fails.
---
# Pre-registration: COUNTRY-MOM, cross-country index momentum with a cash filter (EXPLORATION)

Registered: 2026-11-02, before any result. Written from the `country-mom` entry of `research/QUEUE.md` (source:
`research/topics/strategy-evidence.md` → *Queue refill 2026-11-01*: Asness-Moskowitz-Pedersen JF 2013 country-index
momentum [B, table numbers unverified]). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main
session's research agent.
**Results seen so far for this idea:** none by us. Related: sector relative-strength rotation (SRS-1) failed;
country ETFs' own buy-and-hold was seen in the R4-1 international gate and today's `r31-oos` run (not this rule).

## 1. Hypothesis
Each month-end, holding the 3 of 8 markets (SPY, EWJ, EWG, EWU, EWC, EWA, EWL, EWQ; USD) with the highest 12-1
month total return, 1/3 each, with each slot in T-bills when its 12-1 return is below T-bills' over the same span,
beats SPY buy-and-hold on excess-of-T-bill Sharpe over PRE_DEV 1997-04-30 → 2015-12-31 at 10 bps. Expected: +0.0 to
+0.2 (country momentum weaker after 2000).

## 2. Causal mechanism: who pays us, and why
- Cross-sectional momentum in country indices: slow diffusion of macro news across markets and herding of global
  allocators (AMP 2013) [B]; the per-slot cash filter adds time-series momentum (MOP 2012) [B].
- Who pays: investors who rebalance back to fixed country weights (selling winners, buying losers) and home-biased
  investors who react late.
- What would kill it: momentum crashes at turning points (2009) and high correlation among developed markets after
  2000 (little cross-sectional dispersion to harvest).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Country momentum 1980s–2011 (AMP 2013) [B]; weaker after 2000 (practitioner) [C] |
| Pervasive | Momentum in 8 asset classes (AMP 2013) [B] |
| Robust | Plateau top_n 2 / 4 |
| Investable | 8 liquid ETFs, monthly; speed limit bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_country_mom.py`, class `CountryMomentum`: at each month-end close t,
  score = close_{t−21} / close_{t−252} − 1 for the 8 markets and for CASH (DTB3 index). Rank the markets with a
  score (ties: the earlier market in the list); the top `top_n` slots get 1/top_n each, a slot whose score is not
  above CASH's goes to CASH. Held to the next month-end; fill at the next open.
- Data: longhist (iShares country ETFs from 1996-03, Yahoo total-return closes; SPY spliced with VFINX before 1993).

| Parameter | Value | Source |
|---|---|---|
| top_n | 3 | the queue entry (≈ top 3/8 tercile, AMP-style), not tuned |
| lookback / skip | 252 / 21 | 12-1 month, Jegadeesh-Titman / AMP 2013 convention, fixed |

- Costs: 10 bps gate; 5 and 20 bps stress on PRE_DEV.

## 5. Plateau test (±25%)
top_n 2 and 4 (3 × 0.75 and × 1.25, rounded) on PRE_DEV, logged as plateau trials. A report (the runner's plateau
bar applies to PSR bars only); the write-up says "not robust" if a neighbour fails the Sharpe bar.

## 6. Primary metric
Excess-of-T-bill Sharpe vs SPY buy-and-hold, PRE_DEV at 10 bps. Secondary: CAGR, max DD, DEV.

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: `sharpe_tbill` > SPY's; family SPA vs SPY (raw, family `country_mom` incl. the plateau
  neighbours) p ≤ 0.10; Carver speed limit (excess basis) passes.
- Kill rule: any bar fails.

## 8. Data windows
- PRE_DEV 1997-04-30 → 2015-12-31 (gate; 12-1 scores exist from 1997-03), DEV 2016-01-01 → 2022-12-31 @10 bps
  (report). Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration. Lowest priority: a rotation idea, not a core improvement.

## 10. Trial accounting
Main: PRE_DEV 3 (1 robustness_predev + 2 stress) + DEV 1 = 4 rows; plateau 2 neighbours × 3 PRE_DEV costs = 6 rows.
10 registry rows, no comparators.
