# Results: round 4 (C2 b1_gold, R4-1 core_portfolio, C3 growth-trend, Lazy Prices)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** R4-1 DD A / Sharpe B−; C3, Lazy Prices FAIL
> **Related slots:** slot8 R4-1
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → Round 4 ETF portfolios, Round 4 macro, Round 4 Lazy Prices.

### Round 4 (ETF portfolios): C2 `b1_gold` and R4-1 `core_portfolio`, run once 2026-10-31

Pre-registrations: `research/prereg/round2_b1_gold.md` (C2, registered in round 2) and
`research/prereg/round4_core_portfolio.md` (R4-1, committed 6dc2f21 before any run). Code:
`strategies/round4.py`; runner `scripts/round4_trials.py` (one run, `--log`). Data: longhist
(Yahoo + FRED DTB3, `extend=True`), cash = `CASH` T-bills, weights causal on all history ≤ the
window end, evaluation from the window's first session (same `evaluate` as round 3). Sharpe uses
rf = 0. **21 registry rows: 13 trials + 8 `rerun`** (round-3 specs re-run on identical data to save
return series for SPA; they reproduced round 3 to the 2nd decimal: B1 0.587, sleeve 0.817, blend
0.788). Registry now 156 rows, N = 142 under `trial_stats()`. Every row has saved returns.

**C2 `b1_gold`** (80% B1 sleeve + 20% GLD, reset at month-ends or on > 5 pp drift; B1's capital
fraction stayed in 0.75–0.83, mean 0.800). Registered PRE-2016 window 2005-01-03 → 2015-12-31:

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | 2008 |
|---|---|---|---|---|---|---|
| **C2, 2005–2015, 5** | 8.3% | **0.742** | 11.6% | **−25.7%** | 2.0 | −16.5% |
| B1, same data/window, 5 | 7.7% | 0.625 | 13.4% | −35.1% | 2.2 | −22.2% |
| **C2, 10** | 8.2% | **0.733** | | **−26.0%** | | −16.8% |
| B1, 10 | 7.6% | 0.617 | | −35.3% | | −22.4% |
| *DEV 2016–2022, 5 (already seen; descriptive, NOT evidence)* | *9.5%* | *0.878* | *11.0%* | *−17.2%* | *2.4* | *2020 +12.6%, 2022 −12.5%* |
| *B1, DEV, 5* | *9.6%* | *0.755* | *13.3%* | *−19.5%* | | *2020 +9.5%, 2022 −15.5%* |

SPY over 2005–2015: Sharpe 0.44, max DD −55%. Daily correlation with B1 0.94.
**Verdict: ✅ PASS** (registered bar: Sharpe > B1's and max DD ≤ B1's at 5 and 10 bps). Speed
limit (reported, not a C2 bar): 0.017 vs 0.188 ✅. Excess-vs-SPY Sharpe −0.02, SPA p = 1.00: like
B1, a risk reducer, not an excess-return claim. The edge (+0.12 Sharpe) is about the same size as
the informal DEV result (+0.08 there on Alpaca data, +0.12 here on longhist DEV), so the DEV
observation did replicate out of sample. Caveat: 2005–2011 was gold's great bull market (GLD
×4.3 from 2005-01 to the 2011-08 peak); by 2015-12 it was 45% below that peak. The whole-window
result held through that gold bear, but one secular gold cycle is most of the evidence (not
checked sub-period by sub-period).

**R4-1 `core_portfolio`** (allocator blend of B1 / R3-1 / trend sleeve, fixed budgets 40/20/40,
½ fixed + ½ Ledoit-Wolf inverse-vol, quarterly, 5% band, no overlay). Primary window
2007-02-28 → 2015-12-31:

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | 2008 |
|---|---|---|---|---|---|---|
| **Core, primary, 5** | 6.4% | **0.819** | 8.0% | **−10.2%** | 3.7 | −3.5% |
| B1 alone | 7.6% | 0.587 | 14.1% | −35.1% | 2.7 | −22.2% |
| R3-1 `spy_carver` alone | 6.8% | 0.651 | 11.0% | −17.7% | 3.5 | −10.6% |
| Trend sleeve alone | 4.9% | 0.817 | 6.0% | −9.2% | 4.6 | +13.8% |
| R3-2 blend (reference, not a bar) | 6.2% | 0.788 | 8.1% | −13.6% | 3.7 | −4.9% |
| **Core, primary, 10** | 6.2% | **0.796** | | −10.4% | | −3.7% |
| B1 / R3-1 / sleeve, 10 | 7.4% / 6.6% / 4.6% | 0.577 / 0.635 / 0.779 | | −35.3% / −18.1% / −9.2% | | |
| Core, primary, 20 | 5.8% | 0.749 | | −10.8% | | |
| Core, secondary 2003-01-31 → 2015, 5 (reported) | 7.6% | 0.969 | 7.9% | −10.2% | 3.4 | |
| Core, DEV 2016–2022, 5 (non-inferiority only) | 6.7% | 0.899 | 7.5% | −11.3% | 3.7 | 2020 +7.3%, 2022 −8.1%, COVID −9.8% |
| B1 / R3-1 / sleeve, DEV, 5 | 9.6% / 8.0% / 3.5% | 0.755 / 0.755 / 0.748 | | −19.5% / −16.6% / −6.3% | | |
| Core, DEV, 10 | 6.5% | 0.874 | | −11.4% | | |

SPY over the primary window: Sharpe 0.40, max DD −55%. Allocation over the primary window:
capital B1 31% / R3-1 25% / sleeve 44% (ranges 26–34 / 20–36 / 34–51%), approximate risk shares
45 / 28 / 27%, 6 allocator resets. Sleeve correlations: B1–R3-1 0.90, B1–sleeve 0.17, R3-1–sleeve
0.34. Core vs B1 daily correlation 0.91, vs SPY 0.72.
**Verdict: ✅ PASS**, every registered bar: Sharpe above each sleeve at 5 bps (0.819 vs 0.587 /
0.651 / 0.817) and 10 bps (0.796 vs 0.577 / 0.635 / 0.779); max DD −10.2% vs B1 −35.1%; speed
limit 0.047 vs 0.211 ✅ (absolute basis); DEV 0.899 ≥ 0.755 − 0.10.

**Reported, not bars** (N = 142 registry trials): PSR(excess vs SPY) 0.35; excess Sharpe −0.13;
DSR ≈ 0 (the intraday-dominated variance, see Backlog); Carver ×0.75 haircut Sharpe 0.61;
Harvey-Liu BHY 0.36. **Hansen SPA vs SPY** on daily excess returns, primary window (2,227 days):
core alone p(SPA_c) = 1.00; the round-3/4 ETF family (core, B1, R3-1, sleeve, R3-2 blend, C2)
p = 1.00, every member has negative mean excess (−0.5 to −3.8%/yr). Vol-matched (each series
levered ex post to SPY's vol, *not* implementable here, no leverage): p(SPA_c) = 0.037, best = R3-2
blend (t 2.3), core t 2.2. So the family's Sharpe edge over SPY survives the multiple-testing
search; its return edge does not exist.

**Honest reading:**
- **C2 passes, but it's B1 with a gold kicker** (ρ 0.94). Good evidence that 20% gold improves B1's
  risk-adjusted return in 2005–2015; weak evidence beyond one gold cycle.
- **R4-1 passes by a hair against the trend sleeve at 5 bps** (0.819 vs 0.817; 0.796 vs 0.779 at
  10). The pre-registered bar was set against the best sleeve precisely because the budgets were
  chosen knowing sleeve statistics, and it held, but the margin is noise-sized. The real gain is
  versus the equity sleeves: the same Sharpe as the trend sleeve at ~1.3× its vol and CAGR, and a
  max DD one third of B1's.
- **Core vs the simpler R3-2 blend:** better on the registered primary window (0.819 vs 0.788,
  −10.2% vs −13.6% DD), equal on DEV (0.899 vs 0.90), slightly worse on the long 1980–2022
  rehearsal (0.94 vs 0.96, *not* evidence, see below). Adding R3-1 buys the slow-bear exit at the
  cost of one more moving part; the two are near-equivalent.
- All are drawdown reducers with lower CAGR than SPY and B1 (core 6.4% vs B1 7.6% primary;
  6.7% vs 9.6% DEV). None is an excess-return claim. The R3-2 caveats (secular bond bull, 2022 as
  the only stock-bond-down episode) carry over to the core portfolio, 44% of whose capital is the
  trend sleeve.

**Crash rehearsals** (`scripts/stress_rehearsal.py --set round4`; `reports/stress/core_portfolio.md`,
`spy_carver.md`, `b1_trend_blend.md`; not trials, nothing logged). 1980–2022 on longhist, 5 bps;
synthetic shocks hit SPY and EFA only (bonds/gold untouched: optimistic for a 2008-10 or 2020-03
style "everything falls" day; *that correlated shock is now measured in the R4-1 robustness gates above: the core
loses ~70% of SPY's loss on such a day*). Before ~1996 the trend sleeve holds only the assets that exist (SPY;
TLT from 1986, IEF 1991, EFA 1996, GLD 2004, DBC 2006), so the 1980–1992 rows are mostly an
SPY/TLT trend book on VFINX/VUSTX NAVs.

| Curve | Full 1980–2022 CAGR / Sharpe / Max DD | 1987 | 2000–02 | 2008 GFC | COVID | 2022 | p99 DD 1y / 3y | Longest underwater |
|---|---|---|---|---|---|---|---|---|
| Core | 8.3% / 0.94 / −20.4% | −18.1% | −9.0% | −8.3% | −9.8% | −9.3% | −19.7% / −26.0% | 761 |
| R3-2 blend | 8.7% / 0.96 / −21.4% | −19.6% | −9.1% | −11.6% | −9.6% | −9.2% | −20.8% / −27.2% | 589 |
| R3-1 | 8.7% / 0.78 / −24.4% (from 1981) | −22.6% | −17.5% | −15.6% | −15.7% | −16.1% | −25.8% / −32.7% | 950 |
| B1 (earlier report) | 9.4% / 0.72 / −44.9% | −25.6% | −43.0% | −34.5% | −19.1% | −18.8% | −29.5% / −40.0% | 1,609 |
| SPY | 10.4% / 0.64 / −55.2% | −32.9% | −47.2% | −54.8% | −33.4% | −24.1% | −39.0% / −50.4% | 1,656 |

- **1987 is the worst episode for every curve with a trend sleeve** (core −20.4% max DD, its
  full-sample worst): a one-day crash out of a calm uptrend, which no monthly or vol-based rule can
  dodge, and pre-1993 fills are next-day NAVs. Equity-gap shocks: core loses ~−7.5% on a −10% gap
  and ~−15% on a −20% gap (SPY −10%/−20%); recovery after a −20% gap took 174–621 sessions vs
  SPY's 178–476, the same "de-risk, then recover slowly" pattern as B1.
- **R3-1 alone takes the full gap**: it was 100% invested on all three shock dates and doesn't
  trade on day 0 (−20.7 to −23.9% impact for a −20% gap). Flash crash at the open on a fill day:
  R3-1 −2.6 to −4.2% (it sold 25–40% at the crashed open); core and blend *gained* about +1%
  there, because their month-end fills on those dates were net equity purchases at the crashed
  price (the positive impact shows it), not sales.
  Open-fill risk cuts both ways; the live-order collar in the backlog still applies.
- **Draft demotion bands (p99, quarterly review):** core −12.2% in a quarter, −19.7% in a year,
  −26.0% over three years, underwater > 725 sessions (3y). Blend −13.0% / −20.8% / −27.2%.
  The 21-day-block bootstrap understates multi-year bears (see the B1 caveat).

### Round 4 (macro): C3 `b1_growth_trend`, run once 2026-10-31

Pre-registration: `research/prereg/round4_growth_trend.md` (commit df7bc01, before any run). Code:
`data/alfred.py` (ALFRED vintages), `strategies/round4_macro.py`; runner `scripts/round4_macro_trials.py`
(one run, `--log`). Data: longhist SPY (Yahoo, VFINX proxy before 1993-01-29 for warm-up) + `CASH`
(DTB3), and **UNRATE ALFRED vintages** (754 releases 1960-03-15 → 2022-12-31; every vintage in this
range adds a new month, none is a pure revision). Weights are causal on all history ≤ window end;
B1 is re-run on identical data, windows and costs (its numbers reproduce the R3 comparator exactly:
PRE_DEV 0.626 / −44.9%, DEV 0.755). **12 registry rows**: 6 C3 trials (`robustness_predev`, `dev`,
4 `stress`) + 6 B1 `rerun` rows, all with daily returns saved; registry N = 135 trials.

**Rule:** on the first session after each jobs report, E = 0 iff (latest UNRATE as published that
day > mean of its last 12 values) **and** (SPY's last month-end close < its 10-month-end SMA); else 1.
SPY weight = E × B1 weight, rest in T-bills.

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | Avg SPY wt | PSR(excess) | 2001 | 2008 | 2000–02 | 2020 | 2022 | COVID crash |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRE_DEV 1993-01-29 → 2015, 5 | 11.1% | **0.93** | 12.1% | **−16.3%** | 2.4 | 0.77 | 0.64 | +4.0% | −1.3% | −4.0% | | | |
| B1, same, 5 | 8.0% | 0.63 | 13.8% | −44.9% | 2.5 | 0.87 | 0.15 | −17.3% | −22.2% | −38.2% | | | |
| PRE_DEV, 10 / 20 | 11.0% / 10.7% | 0.92 / 0.90 | | −16.3% / −16.4% | | | | | | | | | |
| B1, 10 / 20 | 7.8% / 7.6% | 0.62 / 0.60 | | −45.3% / −46.0% | | | | | | | | | |
| DEV 2016-01-04 → 2022, 5 | 7.3% | **0.60** | 13.2% | −19.8% | 3.1 | 0.84 | 0.08 | | | | **+0.3%** | −15.5% | −19.1% |
| B1, DEV, 5 | 9.6% | 0.755 | 13.3% | −19.5% | 2.7 | 0.87 | 0.20 | | | | +9.5% | −15.5% | −19.1% |
| DEV, 10 / 20 | 7.1% / 6.8% | 0.59 / 0.56 | | −19.9% / −20.2% | | | | | | | | | |
| B1, DEV, 10 / 20 | 9.5% / 9.2% | 0.745 / 0.725 | | | | | | | | | | | |

SPY B&H: PRE_DEV Sharpe 0.55, max DD −55% (2001 −11.8%, 2008 −36.8%, 2000–02 −37.5%); DEV Sharpe
0.67, max DD −34% (2020 +18.3%, 2022 −18.2%). Daily correlation with B1: 0.88 (PRE_DEV), 0.99 (DEV).

**Gate episodes (exit → re-entry; "false" = SPY beat T-bills while out):**
- PRE_DEV (time in market 85.5%, 275 decisions, 5 exits, **1 false**): 1998-10-05 → 11-06 (SPY
  +15.6%, false); 2001-02-05 → 2002-04-08 (SPY −15.5%); 2002-05-06 → 10-07 (−24.4%); 2002-12-09 →
  2003-02-10 (−5.7%); 2008-01-07 → 2009-07-06 (−34.0%).
- DEV (time in market 95.1%, 84 decisions, 2 exits, **2 false**): 2019-01-07 → 03-11 (SPY +9.5%);
  2020-04-06 → 06-08 (SPY +22.0%). The 2020 exit came *after* the crash (the March report still showed
  4.4%; the April report on 2020-05-08 showed 14.7%), so C3 took the full COVID drawdown and then
  missed the rebound: 2020 +0.3% vs B1 +9.5%.

**Gates:** speed limit (absolute, PRE_DEV, 10 bps) cost 0.020 vs limit ⅓ × 0.75 × 0.94 = 0.235 ✅.
SPA vs SPY (excess, family = this one spec, B = 5000): PRE_DEV p(SPA_c) = 0.32 (mean excess +0.9%/yr;
vol-matched p = 0.002), DEV p = 1.00 (−4.9%/yr). Not a bar, but C3 does **not** show a significant
excess *return* over SPY anywhere; its PRE_DEV edge is risk-adjusted.

**Verdict: ❌ FAIL** on the pre-registered DEV non-inferiority bar (0.60 < 0.755 − 0.10 = 0.655). The
PRE_DEV bars all pass by wide margins (Sharpe 0.93 vs 0.63, max DD −16% vs −45% at 5 and 10 bps) and
the speed limit passes. No re-run, no variants (prereg §5).

**Honest reading:**
- PRE_DEV is where the rule shines, but it is the window the rule was *published on* (GTT's 2016
  write-up covers 1930s–2015), and it contains two slow, recession-led bear markets, the ideal case.
  Out of sample for our code, not for the idea.
- DEV shows the known failure mode: a fast, exogenous crash (COVID) is over before monthly
  unemployment data move, so the gate exits at the bottom and re-enters after the rebound. The
  2018-Q4 selloff plus a small UNRATE uptick above its 12-month mean also triggered a false exit.
- Overlap with R3-1 (`spy_carver`, PASS): both earn their PRE_DEV edge by leaving 2000–02 and 2008.
  C3 does it more cleanly on PRE_DEV (0.93 vs 0.77) but is clearly worse on DEV (0.60 vs 0.755). R3-1
  remains the trend-overlay candidate. A C3 re-design (e.g. a faster labour indicator) would be a
  new hypothesis with its own pre-registration, and DEV can no longer serve as evidence for it.
- Real-data look-ahead check (truncation at 6 dates incl. the 2001/2008/2020 switches) is clean; the
  gate table reproduces published UNRATE first prints (e.g. Oct-2008 6.5% as of 2008-11-07).

### Round 4: R4-1 Lazy Prices (10-K text) IC test + A1 exclusion overlay, run once 2026-10-31: ❌ FAIL

Pre-registration: `research/prereg/round4_lazy_prices.md` (committed d3d07b1 before any return
was computed; exploration track). Code: `strategies/round4_text.py`
(`QualityCoreLazyExcl`, `text_signal`, `quintile_spread`), `validation.cross_sectional_ic(horizon=)`
with a Newey-West `t_nw`; runner `scripts/round4_lazy_prices.py`. Results pickle:
`~/alpha-bot/data/cache/round4_lazy_prices_results.pkl`.

**Spec:** signal = `cos_tfidf_1a` (fallback `cos_tfidf_full` when Item 1A isn't natively extracted in
both years), usable from acceptance + 1 day, stale after 456 days. Universe = v2 point-in-time top 500
(`load_universe(tag="v2")`), DEV 2016–2022, delisting haircut as A1. Signal coverage of month-end
members: 90.5% on average. Entry at the next open after each month-end.

**Run note:** the first run logged the IC and Q5−Q1 rows, then crashed in `run_dev`'s DEV clipper
(it couldn't clip the ticker → CIK map). I fixed the clipper so undated identifier lists pass
through, and resumed only the overlay with `--resume-overlay`. The IC/Q5−Q1 numbers were recomputed
identically and not re-logged. The spec didn't change. **8 registry rows** were added (N = 137 now):
IC (dev), Q5−Q1 (dev, descriptive, no Sharpe), overlay and A1-on-v2 at 5 bps (dev) and at 10/20 bps
(stress).

**(a) Monthly cross-sectional Spearman IC, top-500 v2** (bar: 3-month mean IC > 0 with Newey-West
t ≥ 2):

| Horizon | Mean IC | t (naive) | t (NW, h−1 lags) | Hit rate | Months |
|---|---|---|---|---|---|
| Next 1 month | +0.0048 | +0.81 | +0.81 | 52.5% | 80 |
| **Next 3 months** | **+0.0097** | +1.60 | **+1.20** | 61.5% | 78 |

By year (mean IC, 1-month / 3-month): 2016 +0.000 / +0.017 · 2017 +0.025 / +0.042 · 2018 +0.024 /
+0.028 · 2019 −0.004 / −0.017 · 2020 −0.012 / −0.016 · 2021 +0.010 / +0.017 · 2022 −0.014 / −0.007.
The sign is right, but **all of it comes from 2017–2018.** It's negative in 2019, 2020, and 2022.
**FAIL** (t_nw 1.20 < 2.0).

**Descriptive Q5 − Q1** (equal weight, monthly, not a bar): +0.017%/month (t = +0.11), about
+0.1%/yr, annualized Sharpe 0.04, over 80 months. Top quintile +1.149%/month vs bottom +1.132%. By
year: +0.39%/month in 2017 and 2018, and −0.34% in 2020 and 2022. The paper reports roughly
30–60 bps/month for 10-K-based sorts in the broad 1995–2014 cross-section. In our post-publication,
large-cap-only sample the spread is essentially zero.

**(b) Overlay: A1 minus the bottom text quintile vs plain A1, identical v2 data** (bar: ΔSharpe ≥
0.05 at 10 bps AND PSR(overlay − A1 daily) ≥ 0.80):

| Costs | Sharpe overlay | Sharpe A1 | ΔSharpe | PSR(diff) | CAGR overlay / A1 | Max DD overlay / A1 | Turnover/yr | SPY Sharpe |
|---|---|---|---|---|---|---|---|---|
| 5 bps | 0.616 | 0.597 | +0.019 | 0.61 | 11.7% / 11.4% | −37.3% / −38.8% | 2.04 / 2.00 | 0.686 |
| **10 bps** | **0.611** | **0.593** | **+0.018** | **0.60** | 11.6% / 11.3% | −37.3% / −38.8% | 2.04 / 2.00 | 0.686 |
| 20 bps | 0.600 | 0.585 | +0.015 | 0.58 | 11.4% / 11.1% | −37.5% / −38.8% | 2.04 / 2.00 | 0.685 |

Daily return correlation with A1 is 0.992. Per-year at 10 bps (overlay / A1 / SPY): 2016 +5.9 /
+3.8 / +11.0 · 2017 +20.9 / +24.8 / +21.7 · 2018 +6.8 / +3.8 / −4.5 · 2019 +29.1 / +32.1 / +31.1 ·
2020 +33.1 / +22.1 / +18.5 · 2021 +19.4 / +24.2 / +28.6 · 2022 −25.2 / −23.7 / −18.2. The whole gain
is 2020 (+11 points) and 2018. The overlay lost to A1 in four of seven years. **FAIL** on both
parts (ΔSharpe +0.018 < 0.05, and PSR 0.60 < 0.80).

**Reported gates (not bars, exploration):** overlay at 5 bps PSR(excess vs SPY) 0.58, **DSR
(registry rule, N = 137) 0.000**. The registry's Sharpe variance is dominated by the intraday rows,
so the expected-max hurdle is far above any daily SR here. Harvey-Liu haircut Sharpe is 0. Carver
speed limit at 10 bps: absolute PASS (0.009 vs 0.155 SR/yr), **excess basis FAIL** (0.024 vs a
0.023 limit, because the excess-vs-SPY Sharpe is only 0.09). Hansen SPA vs SPY over the A family +
R4-1 (5 strategies, B = 5,000): p(SPA_c) = 0.755.

**Verdict and lessons:**
- **The 10-K Lazy Prices signal does not work in our large-cap DEV window.** The IC is +0.01 at
  3 months with t_nw = 1.2, the long-short spread is ≈ 0, and the overlay adds +0.02 Sharpe
  (a coin flip). This is consistent with post-publication decay plus a top-500-only universe,
  and with Grinold-Kahn: IC 0.01 at about 450 names gives a long-short IR of ≈ 0.2 before
  costs, and a long-only overlay with a low transfer coefficient (~5–10% of A1's names are
  touched) gets much less.
- Not tested, and **not to be re-run as variants on DEV:** other measures or sections, the
  10-Q signal, a different cut, value weighting. Those would be new pre-registrations against a
  DEV window that has now seen this signal's returns. If text gets revisited, the honest
  routes are (i) the 10-Q data (phase 2, more frequent, the paper's stronger signal) on a fresh
  pre-registration counted as a new trial, or (ii) the ChronoBERT E2 idea (RESEARCH.md → Frontier
  AI/ML).
- Limitations: v2 adds ~39 top-500 names (mostly 2016–18) that have no CIK map and no
  fundamentals, so they carry no score (coverage 88% in 2016). The IC drops names that stop
  trading before the next price point (mild survivorship optimism, the same in every IC here).
  Q5−Q1 is equal-weight and gross of costs. Sharpe uses rf = 0.
