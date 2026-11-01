# Pre-registration: SM-1 `smallmid_composite` (EXPLORATION track)

Registered: 2026-10-31, before any result for this universe or composite. Nothing below may change
after a result is seen; amendments only before any result, dated, and only stricter.

**Results seen so far (DEV was already looked at for the components, so DEV cannot count as
confirmation evidence):**
- A1–A3 (top 500): GP, accruals, net issuance, insider, momentum composites; Sharpe ≤ SPY's.
- E-13D: activist 13D drift; the broader set (mostly small caps, IWM-benchmarked) had CAR60
  +2.25% (t 1.57) with the 13G exclusion and **+2.4% (t 2.6) without it**; top-500 names: none.
- X3: opportunistic insider buys, top 500: IC ≈ 0.
- Literature (RESEARCH.md → Stock-selection signals): these anomalies are stronger in small
  stocks, but Hou-Xue-Zhang (65% fail once microcaps are controlled) and Chen-Velikov (≈ 4–20
  bps/month net of costs) say most of that strength is in names too costly to trade.

The choice "no 13G exclusion" for the 13D flag below was made with the E-13D DEV result in view.
That is one more reason this is exploration only.

## 1. Hypothesis
In US common stocks ranked **501–2000** by trailing dollar volume (point-in-time, price > $5), an
equal-weight rank composite of six small-cap-friendly signals, held as the top 100 names
monthly with a buffer, earns a higher **excess-of-T-bill Sharpe than IWM** (Russell 2000 ETF) over
DEV **after conservative per-name spread costs** (expected edge +0.1–0.2 Sharpe, if any).

## 2. Causal mechanism: who pays us, and why
- **Behavioral / limits to arbitrage.** Profitability, accruals and issuance are slow-moving
  mispricings (investors under-react to fundamentals and over-pay for issuers' stories); insider
  and activist buying are informed-trader signals that the market prices slowly in names with
  little analyst coverage. Momentum is under-reaction.
- **Who is on the other side:** less-informed holders of small/mid caps (retail, index funds that
  must hold the whole Russell 2000, issuers selling stock), and arbitrageurs who skip these names
  because capacity is small and costs high. That last group is why the effect can persist.
- **Why it might not survive:** the effects are concentrated in microcaps (we exclude below rank
  2000 and price ≤ $5), and costs in the tail can eat the gross edge. A large-cap-style failure
  here would say the "small-cap strength" is mostly microcap/cost artifact.
- No conditioning on post-outcome variables: every input is known at the decision close.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | GP (Novy-Marx 2013), accruals (Sloan 1996), issuance (Pontiff-Woodgate 2008), momentum (Jegadeesh-Titman 1993) all 1963–2010 US; insider (Cohen-Malloy-Pomorski 2012); activist 13D (Brav et al. 2008) |
| Pervasive | Jensen-Kelly-Pedersen 2023: profitability, investment/issuance, momentum themes replicate globally |
| Robust | Equal-weight composites raise significance after costs (DeMiguel et al. 2020); not tested on our data at other settings (exploration) |
| Investable | The test itself: per-name spread costs, buffer; capacity reported at $100k and $1M |
| Intuitive | §2 |

## 4. Exact spec (frozen)
**Data window:** DEV only, 2016-01-01 → 2022-12-31 (`research.clip_to_dev`; filings and insider
trades ≤ 2022-12-31 by guard). Nothing from 2023+ is read.

**Universe.** `build_universe(n=2000, extra_candidates=delisted.universe_candidates(delisted.load_table()),
tag="v2_2000")` (survivorship-improved v2 candidate set: Alpaca active + inactive + corporate
actions + KNOWN_DELISTED + EDGAR Form 3/4/5 dead tickers). On each month-end session d: qualifiers
have a raw close > $5 on their latest bar ≤ d, traded within 5 sessions, and ≥ 40 bars in the
trailing 60; they are ranked by trailing 60-session **median raw dollar volume**, duplicates
(identical bars under two tickers) removed. **Eligible = rank 501–2000** at the latest month-end
≤ t (the rank is stored by the build; nothing after d is used).

**Signals** (month-end decision d; fundamentals by SEC filing date + 1 day; Form 4 by filing
date + 1 day; 13D by EDGAR acceptance time):
1. `gross_profitability`: TTM gross profit / total assets (`stock_inputs`; financials, SIC
   6000–6999 today's code, NaN).
2. `accruals`: −(NI_ttm − CFO_ttm) / average assets (higher = lower accruals; financials NaN).
3. `net_issuance`: −ln(split-adjusted shares_t / shares_{t−12m}) (higher = less issuance).
4. `insider_opp`: number of distinct **opportunistic** open-market buyers (Form 4 code P, not
   10b5-1, not routine per Cohen-Malloy-Pomorski via `edgar.flag_routine`) with filing date in
   (d − 1 − 90 days, d − 1]. 0 when none for a mapped CIK; NaN if the instrument has no CIK.
5. `activist_13d`: 1 if an initial `SC 13D` passing the E-13D Item 4 activist filter
   (`research/prereg/explore_events.md`, events in `events_dev.pkl`) for the issuer's CIK chain
   was **accepted before 16:00 ET on d** and after d 16:00 − 60 days; **no 13G-filer
   exclusion**. 0 otherwise for a mapped CIK; NaN if unmapped.
6. `momentum_12_1`: adjusted close(t − 21 sessions) / close(t − 252 sessions) − 1 (raw 12-1,
   Jegadeesh-Titman; not volatility-scaled).

Each signal is winsorized 1/99 and percentile-ranked among eligible names on each date
(`library.winsorized_pct_rank`); composite = mean of the available ranks, **≥ 3 required**.

**Portfolio.** `library.buffered_selection(top_n=100, exit_rank=250)`: keep a held name while its
composite rank ≤ 250 and it is eligible; fill empty slots with the best-ranked names in the top
100. Equal weight (1% each, cap 2%), long-only, fully invested, monthly decisions at the month-end
close, filled at the next open (vector engine, band 0.002).

**Delisting haircut (30%, Shumway-style, `backtest/delisting.py`).** A held name whose bars end
before the window end exits at last close × 0.70 when it looks like a failure: EDGAR
`delisted.end_reason` = `bankruptcy`; or a "Q" ticker / `KNOWN_BANKRUPTCIES`; or a last raw close
< $5 **unless** EDGAR says `merger` (EDGAR merger evidence overrides only the price rule). Other
delistings exit at the last close.

**Costs (per side, every fill incl. forced exits), `backtest/costs.py`:**
c_{i,t} = max(15 bps, **k × median over the 21 sessions ≤ t of (high − low) / close**), **k = 0.10**,
from daily (adjusted) bars known at the decision close t and applied to the fill at t + 1. The
range is a Corwin-Schultz-style input (the CS 2012 spread estimator is computed alongside and
reported as a sanity check only). k = 0.10 is fixed up front, not estimated on DEV: a 3% daily
range gives 30 bps per side, roughly 2–5× typical quoted half-spreads for these names, i.e.
conservative (it is meant to cover spread + impact at our size). **2× stress:** max(30 bps,
0.20 × range). Benchmarks (IWM, SPY buy-and-hold) pay 5 bps.

| Parameter | Value | Source |
|---|---|---|
| top_n / exit_rank | 100 / 250 | task spec; buy/hold buffer per Novy-Marx & Velikov 2016 |
| cost k (floor 15 bps) | 0.10 | fixed up front, conservative vs CS 2012 / Abdi-Ranaldo 2017 spreads |
| 13D / insider windows | 60 / 90 days | E-13D CAR60 horizon; X3 score window |

**Code path:** `strategies/smallmid.py::SmallMidComposite`, `backtest/costs.py`; runner
`scripts/explore_smallmid.py {universe,inputs,run}`.

## 5. Plateau test
Not run (exploration). A promising result earns a confirmation pre-registration with a plateau
grid on new data.

## 6. Primary metric
**Excess-of-T-bill Sharpe** (daily return − DTB3 T-bill index return, `longhist` `CASH`),
strategy vs **IWM** buy-and-hold over exactly the same dates. Secondary: rf = 0 Sharpe, CAGR, max
DD, per-year vs IWM and SPY, turnover, cost drag.

## 7. Pass bars (all must hold; decided now)
1. Excess-of-T-bill Sharpe at modeled costs **>** IWM's, same window.
2. Excess-of-T-bill Sharpe at **2× costs** **>** IWM's, same window.
3. Composite monthly cross-sectional IC (`validation.cross_sectional_ic`, Spearman, lag 1,
   next-open entry, eligible 501–2000 names): mean > 0 with **Newey-West t (3 lags) ≥ 2.0**.
4. **Carver speed limit**, excess basis vs IWM (`validation.speed_limit_from_returns`,
   `basis="excess"`), at the **realized average modeled cost per unit traded** (≥ 15 bps, so
   stricter than the house 10 bps gate, which is also reported): cost ≤ ⅓ × 0.75 × pre-cost
   excess Sharpe.

Report-only: capacity at $100k and $1M (trade size as % of the name's 60-day median dollar
volume: median and 95th percentile), PSR of daily excess vs IWM and vs SPY, SPA vs SPY and vs IWM
(single config), DSR with the full registry N, individual signal ICs (descriptive), survivorship
share of the universe and of holdings, haircut events hit, CS estimator vs modeled cost.

**Verdict:** PROMISING (earns a separate confirmation pre-registration, which would need data we
don't have: pre-2016 small-cap bars, or the forward/paper log) only if all four bars hold.
Otherwise FAIL; no variants on DEV.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 only. **PRE_DEV:** not available for small caps (Alpaca bars
  start 2016). **Holdout:** not touched.

## 9. Track
Exploration: labeled exploratory, never deployable directly.

## 10. Trial accounting
2 registry rows: base at modeled costs (`kind="exploration"`) and 2× costs (`kind="stress"`),
both with returns saved. The ICs are descriptive and not logged as trials. Run once.
