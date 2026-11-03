---
schema: 1
id: fomc-cycle
kind: exploration
family: fomc_cycle
strategy: alpha_bot.strategies.rq_fomc_cycle:FomcCycleEvenWeeks
params: {cash_symbol: CASH}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: DEV, bps: [10, 5, 20]}
  - {name: PRE_DEV, start: 1994-02-04, end: 2015-12-31, bps: [10]}
comparators: []
bars:
  # (a) after the paper's sample: DEV 2016-2022 at 10 bps (about half the days invested -> vol-matched SPA)
  - {window: DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: DEV, bps: 20, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  # (b) the paper's own years on our data (in-sample replication check), 1994-02-04 -> 2015-12-31 at 10 bps
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
notes: >
  DRAFT 2026-11-02 (queue refill, research agent, Mac). Cieslak-Morse-Vissing-Jorgensen (JF 2019, sample 1994-2016):
  the US equity premium is earned in even weeks (0, 2, 4, 6) of the FOMC cycle. Rule: SPY on even-week sessions,
  T-bills otherwise; 0 free parameters (the paper's week definition, data/fomc_dates.py). DEV 2016-2022 is after
  the paper's sample and has never been looked at for this idea: it is the gate. PRE_DEV is the paper's own sample
  (an in-sample replication on our data, so it must pass too but cannot count as out-of-sample evidence).
---
# Pre-registration DRAFT: FOMC-CYCLE, even FOMC-cycle weeks after the paper's sample (EXPLORATION)

**Status: DRAFT, 2026-11-02. Not registered.** The research engineer copies this file to
`research/prereg/fomc-cycle.md` on branch `research/fomc-cycle`, re-checks every date and number, fills in §10's exact
row count, schema-checks it (`python -m alpha_bot.research.runner validate`) and commits it **alone** before anything
else (routine step 5). Bars may only be made stricter. This draft itself is not a registration.

Registered: <engineer: date of the prereg commit>, before any result. **Results seen so far for this idea:** none. No
registry row uses FOMC dates; FWD-FED-1 (forward-only LLM Fed dial) is a different idea and has no DEV result. The
meeting table `data/fomc_dates.py` was built 2026-11-02 without computing any return.

## 1. Hypothesis
Holding SPY only on sessions in even weeks of the FOMC cycle (week 0 = trading days −1 … +3 around a scheduled
meeting's last day, week 2 = +9 … +13, …), T-bills otherwise, has a higher excess-of-T-bill Sharpe than SPY on DEV
2016–2022 after 10 bps per side, and on the paper's own 1994–2015 years. Paper (gross, 1994–2015): even-week strategy
excess return 11.8%/yr, Sharpe 0.88, vs buy-and-hold ≈ 0.3–0.4 [C, abstract/summary].

## 2. Causal mechanism: who pays us, and why
- The paper: Fed information flows (board-member communication, intermeeting discussions) arrive on a biweekly
  rhythm and resolve monetary-policy uncertainty, mostly as good news for stocks ("Fed put"); odd weeks carry no
  premium [C].
- Who pays: holders who bear market risk in odd weeks for no premium; nobody needs to be "wrong" if the premium is a
  compensation for Fed-news risk concentrated in even weeks.
- Why it might not survive: the paper was public from 2015 (SSRN), so DEV is post-publication; Fed communication
  changed (press conferences every meeting from 2019); 56 sides a year at 10 bps cost ≈ 5.6%/yr.
- Nothing conditions on outcomes: scheduled meeting dates are published about a year ahead.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | 1994–2015 (paper), 2014–2016 holds after the first draft (authors) [C]; 1994 start = Fed's first statements |
| Pervasive | Reported in global stock indices by the authors [C, unverified]; not tested here |
| Robust | 0 free parameters (the paper's definition) |
| Investable | ≈ 28 round trips a year; speed limit is a bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Data:** `alpha_bot.data.fomc_dates` (scheduled meetings 1993–2022 from federalreserve.gov, 8 a year; 2020-03-15
  replaces the cancelled 2020-03-17/18 meeting) and `even_week(sessions)`; it refuses sessions after 2022-12-31.
- **Code** (new, `strategies/rq_fomc_cycle.py::FomcCycleEvenWeeks`, `name = "fomc_cycle_even"`,
  `default_params = {cash_symbol: CASH}`): sessions = `data.meta["calendar"]` when present, else `data.index`;
  `on = fomc_dates.even_week(sessions)`. The row decided at the close of session t targets 100% SPY if session t+1 is
  in an even week, else 100% `cash_symbol` (the engine fills at t+1's open). `rebalance = "daily"`; the band is the
  harness default. No price is used.
- Tests: on a synthetic calendar the targets switch exactly at the week boundaries; truncating the data does not
  change earlier rows (causal); the 2016 meetings give 8 week-0 blocks.
- Free parameters: none. Costs: 10 bps gate; 5 and 20 bps stress on DEV.
- Command: `python -m alpha_bot.research.runner run research/prereg/fomc-cycle.md`.

## 5. Plateau test
None (0 free parameters).

## 6. Primary metric
DEV excess-of-T-bill Sharpe vs SPY at 10 bps. Secondary: mean SPY return on even vs odd weeks (t-stat), CAGR, max DD,
per-year table, share of days invested.

## 7. Pass bars (front matter, all must hold)
DEV at 10 bps: Sharpe > SPY's; vol-matched SPA p ≤ 0.10; speed limit (absolute) passes; at 20 bps Sharpe > SPY's.
PRE_DEV 1994-02-04 → 2015-12-31 at 10 bps: Sharpe > SPY's (replication; if it fails, our implementation or data
differ from the paper and the DEV result is not interpretable).

## 8. Data windows
DEV 2016-01-01 → 2022-12-31 (gate, post-sample); PRE_DEV 1994-02-04 → 2015-12-31. **Holdout (2023+) never touched**
(the date table ends 2022-12-14 and `even_week` refuses later sessions).

## 9. Track
Exploration. A PASS would justify a forward-only paper log and a B1 modifier prereg, nothing live.

## 10. Trial accounting
Expected rows: DEV 3 (10, 5, 20 bps) + PRE_DEV 1 = 4. Family `fomc_cycle` (new).
