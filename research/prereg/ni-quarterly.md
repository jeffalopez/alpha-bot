---
schema: 1
id: ni-quarterly
kind: exploration
family: netiss
strategy: alpha_bot.strategies.rq_ni_quarterly:NiQuarterly
params: {}
free_params: [top_n, hold_months]
plateau: true
data: {source: alpaca_universe, universe_size: 500}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: excess
windows:
  - {name: DEV, start: 2016-03-31, bps: [10, 5, 20]}
comparators:
  - {label: ew, strategy: alpha_bot.strategies.explore_geo:EqualWeightUniverse, params: {}}
  - {label: a1, strategy: alpha_bot.strategies.rq_ni_quarterly:QualityCoreDevPanel, params: {}}
bars:
  # DEV 2016-03-31 -> 2022-12-30 at 10 bps (A1's registered start; the first quarter-end with the signal)
  - {window: DEV, metric: sharpe_tbill, op: ">", ref: ew.sharpe_tbill}
  - {window: DEV, metric: cagr, op: ">", ref: ew.cagr}
  - {window: DEV, metric: psr_excess, op: ">=", value: 0.80}
  - {window: DEV, metric: dsr, op: ">", value: 0.95}
  - {window: DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: DEV, bps: 20, metric: sharpe, op: ">", ref: bench.sharpe}
notes: >
  Registered 2026-11-02 (main session's research agent, Mac, venue mac_sandbox). Queue entry ni-quarterly (family
  netiss). Point-in-time net issuance (Pontiff-Woodgate 12-month split-adjusted share change, SEC filing date + 1 day)
  from the DEV fundamentals panel ~/alpha-bot/data/cache/stock_inputs_dev.pkl, top 50 of the PIT top-500 universe,
  re-formed at calendar quarter-ends. Comparators: ew = every universe member equal weight (monthly), a1 = the
  unchanged A1 quality_core spec (slot3) on the same panel. DEV is seen for these signals (round-1 IC): exploration.
---
# Pre-registration: NI-Q `ni_quarterly`, quarterly net-issuance top-50 on the top-500 universe (EXPLORATION track)

Registered: 2026-11-02, before any return of this strategy was computed. Run on the Mac (venue `mac_sandbox`) by
the main session's research agent, through `alpha_bot.research.runner`, because the DEV fundamentals panel lives
only on this machine (`~/alpha-bot/data/cache/stock_inputs_dev.pkl`, built by `scripts/build_stock_inputs.py`; the
cloud routine's empty HOME cannot see it, which is why the queue entry was `blocked`).

**Results seen so far for this idea (disclosed; DEV cannot count as clean evidence):**
- Round 1 (`research/topics/results-round1.md` §5): monthly cross-sectional Spearman IC on the same top-500 PIT
  universe, DEV, entry at next open. `net_issuance` IC lag 1 +0.024 (t 1.45), lag 3 +0.031 (t 1.9), lag 6 +0.038
  (t 2.5); A1 composite lag 1 +0.015 (t 1.40), lag 3 +0.025 (t 2.4), lag 6 +0.023 (t 2.2). **This idea was
  generated from those DEV numbers**, and several lags were looked at, so DEV is in-sample for the signal.
- A1 `quality_core` (monthly, top 50, buffer 100) on DEV: Sharpe 0.59 vs SPY 0.68 at 5 bps (registered trial A1,
  FAIL); it is the live slot3 forward test.
- NI-SM exploration (`results/explore_netiss_smallmid.md`, 1970–2015 French/OSAP portfolios): net repurchasers in
  ME2–ME3 +2.3%/yr vs market after 1993 (t 1.3); large caps (ME5) +1.2%/yr net post-1993; ≈ 0 after 2008 for
  large-cap VW (round-1 OSAP check). No DEV month used there.
- SM-1 (`explore_smallmid`, DEV, ranks 501–2000): issuance the only near-significant component (lag-1 t ≈ 2.07).

**What is new:** no portfolio that holds the issuance signal alone, or re-forms quarterly, has ever been run. The
only clean information this run can add is whether a long-only *portfolio* at a quarterly horizon turns the DEV IC
into excess return after costs; it cannot confirm the signal (that would need unseen data: forward paper).

## 1. Hypothesis
In the point-in-time top-500 US universe, the 50 stocks with the lowest 12-month net share issuance (largest net
repurchasers), equal weight, re-formed at calendar quarter-ends, beat the equal-weight top-500 universe and SPY on
DEV 2016-03-31 → 2022-12-30 after 10 bps costs. Expected effect if real: +1–2%/yr vs EW (the large-cap literature
estimate after 1993, roughly halved after publication), excess Sharpe vs SPY ≈ +0.1. **Prior: weak** (large-cap
issuance ≈ 0 after 2008 in the OSAP/French data; DEV was a bad period for small/value tilts).

## 2. Causal mechanism: who pays us, and why
- **Market timing by managers + slow investor reaction** (Ikenberry-Lakonishok-Vermaelen 1995; Loughran-Ritter
  1995; Daniel-Titman 2006; Pontiff-Woodgate 2008): firms buy back shares when they judge them cheap and issue when
  dear; investors discount the signal too little and the price drifts over the following quarters, which is why
  the IC rises with horizon. Also the q-theory investment channel (issuers invest; high investment predicts lower
  returns; Fama-French 2015 CMA).
- **Who is on the other side:** sellers into buybacks (index and benchmark-constrained funds, retail) and buyers of
  seasoned offerings and stock-financed acquirers' shares.
- **Why it might survive:** slow, low-turnover signal that a quarterly book can harvest cheaply. **Why it might not:**
  30-year-old published anomaly, absorbed into the investment factor, shareholder-yield and quality ETFs; the
  large-cap long leg is the weak half (McLean-Pontiff decay; round-1 OSAP 2009–15 ≈ 0).
- Nothing is conditioned on post-outcome variables: share counts are the latest known at filing date + 1 day.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Pontiff-Woodgate 2008 (1970–2003); Fama-French 2008 "Dissecting anomalies" (all size groups, 1963–2005); NI-SM 1970–2015 here [B−] |
| Pervasive | McLean-Pontiff-Watanabe 2009 (41 countries); NI-SM size buckets ME2–ME5 all positive [B−] |
| Robust | French NI, OSAP ShareIss1Y/5Y, CompEquIss, NetEquityFinance all positive post-1993 (NI-SM) [B−]; plateau below |
| Investable | Quarterly re-formation, 50 large caps, long-only; speed limit at 10 bps below |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Universe:** the runner's `alpaca_universe` top 500 (`load_research_panels(500)`: point-in-time top 500 by
  60-day median dollar volume, price ≥ $5, membership as of each date; delisted names included). Eligible at a
  decision = in the universe that day with a close.
- **Signal** (`stock_inputs.fundamental_signal_panels`, already built, unchanged): `net_issuance` =
  −ln(split-adjusted shares_t / shares_{t−12m}), share counts = the latest reported in a 10-K/10-Q filed ≤ the
  month-end − 1 day (SEC filing date), split ratio from the raw/adjusted price ratio rounded to a clean split. Month-end
  rows; forward-filled to daily rows by the library's `_QualityComposite.signal_panels` and cut at the data's last
  row. Higher = more net repurchase = better. Winsorized 1/99 and percentile-ranked among eligible names per date
  (`library.composite_score`, `min_signals` = 1). Financials keep the signal (it needs no GP/CFO).
- **Data source of the panel:** `~/alpha-bot/data/cache/stock_inputs_dev.pkl` (84 month-ends 2016-01-29 →
  2022-12-30; 1,165 instruments, covering 1,165 of the universe's 1,189), loaded by the strategy when the runner
  passes no fundamentals (the runner has no fundamentals source). No row after 2022-12-30 exists in it; the runner
  also clips every panel at the window end and refuses holdout data.
- **Portfolio:** at each decision, `library.buffered_selection` (keep a held name while its rank ≤ `exit_rank`
  = 2 × `top_n`, the A1 ratio 50/100; fill to `top_n` from the best-ranked), equal weight, 10% cap, held to the next
  decision. Decision at close t, fill at open t+1 (engine). Long-only, no leverage, no cash asset (fully invested).
- **Decisions:** month-ends (exchange calendar) whose month number m satisfies (12·year + m) mod `hold_months` = 0
  (for 3: March, June, September, December), plus the first month-end with any signal (so every plateau variant is
  invested from the start of the window). `rebalance` = that date list.
- **Comparators** (re-runs of registered specs, `kind="rerun"`): `ew` = `explore_geo.EqualWeightUniverse` (every
  universe member at each month-end, equal weight, 10% cap): the "EW top-500" benchmark that separates the signal
  from the equal-weight/size tilt; `a1` = `QualityCoreDevPanel` = the unchanged A1 `quality_core` (GP, accruals, net
  issuance; monthly; top 50 / exit 100), only loading the same panel when no fundamentals are passed: the live slot3
  spec, reported for context (no bar).

| Parameter | Value | Source |
|---|---|---|
| `hold_months` | 3 (quarterly) | The hypothesis itself (IC peaks at lags 3–6); quarterly re-formation is the standard slow-anomaly schedule (Pontiff-Woodgate 2008 annual; Jegadeesh-Titman 3-month holding) |
| `top_n` | 50 (10% of 500; exit 100) | A1's registered default (round 1), decile portfolios in the issuance literature |
| Signal definition | 12-month split-adjusted log share change | Pontiff-Woodgate 2008 (fixed, not free; Daniel-Titman's 5-year composite issuance needs 5 years of shares and market cap before 2016, which the DEV panel does not have) |

- Costs: 10 bps per side gate; 5 and 20 bps stress (top-500 names; `run_dev` flat cost).
- Code path: `strategies/rq_ni_quarterly.py::NiQuarterly`; `ALPHA_BOT_RESEARCH_VENUE=mac_sandbox PYTHONPATH=src
  python -m alpha_bot.research.runner run research/prereg/ni-quarterly.md`.

## 5. Plateau test
`top_n` at 38 / 62 (exit 76 / 124) and `hold_months` at 2 / 4, one at a time, all at 10, 5 and 20 bps (the runner's
behaviour), all logged. Every neighbour must have PSR(excess vs SPY) ≥ 0.70 (TEMPLATE §5, the runner adds the bar).

## 6. Primary metric
Excess-of-T-bill Sharpe of NI-Q vs the EW top-500 comparator, DEV at 10 bps; and PSR of daily excess over SPY.
Secondary: CAGR, max drawdown, turnover, per-year excess, correlation of daily returns with `ew` and `a1`.

## 7. Pass bars (all must hold; decided now)
DEV 2016-03-31 → 2022-12-30 at 10 bps unless stated:
- B1 excess-of-T-bill Sharpe > EW top-500's; B2 CAGR > EW top-500's (a positive long-only excess over EW).
- B3 PSR(daily excess vs SPY) ≥ 0.80.
- B4 DSR > 0.95 with N = the full registry (`trial_stats()`; 646 rows before this run).
- B5 Hansen SPA vs SPY, family `netiss` (this run's main, plateau neighbours and comparators; the registry has no
  other `[family:netiss]` row on this window): p ≤ 0.10.
- B6 Carver speed limit at 10 bps (excess basis) passes.
- B7 Sharpe > SPY's at 20 bps.
- Plateau (§5).

Exploration only: a PASS deploys nothing and changes no live config. It would justify (a) a note on whether NI-Q adds
to slot3 (`quality_core`) / slot6 (SM-1): correlation with those sleeves' signals and a DEV check of adding it as
a composite factor, logged as further exploration rows, and (b) a forward-only confirmation prereg. A FAIL closes the
large-cap quarterly issuance lead on DEV.

## 8. Data windows
- DEV 2016-03-31 → 2022-12-30 only (`research.run_dev`, A1's registered start). No PRE_DEV: the SEC XBRL panel and
  the Alpaca universe start 2016. **Holdout (2023+) not touched in any form.**

## 9. Track
Exploration (DEV is seen for the signal).

## 10. Trial accounting
Main 3 rows (1 exploration @10, 2 stress) + 4 plateau neighbours × 3 costs = 12 rows: **15 counted rows**.
Comparators `ew`, `a1`: 6 rows `kind="rerun"` (not trials). Registry N after the run ≈ 661.
