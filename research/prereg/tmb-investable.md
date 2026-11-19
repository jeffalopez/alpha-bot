# Pre-registration: TMB-I, an investable version of TM-B (value-weighted top-decile 12-1 momentum of the point-in-time top 1000, 20%-vol brake), CONFIRMATION track on DEV

Registered: 2026-11-19 (UTC), **before any return of this spec was computed or read**. Only coverage was inspected
(counts of names with a point-in-time share count, listed in §8). Registry N = 729 by `trial_stats()` at registration.
Family tag: `tmb_investable`. The holdout (2023-01-01 →) is not touched in any form.

This file has **no runner front-matter on purpose** (as `long-history-near-misses.md`): `research/runner.py` cannot
build point-in-time market caps, gate on a tracking check, or compare with a Ken French portfolio. The family is run
by `scripts/tmb_investable.py`, which applies the runner's rules itself: it refuses unless this file and the script
are committed and clean; it records this file's sha256 in `research/prereg_runs.csv` on the first run (any later
edit → refused; a re-run logs `kind="rerun"`); it sets `ALPHA_BOT_RESEARCH_ONLY=1`; panels are clipped at the DEV end
(`research.clip_to_dev`) and the French series at 2022-12-31. Everything is computed first, then logged, then printed.

## 0. Why, and which implementation (decided before any run)

**Origin.** LH (`research/results/long-history-near-misses.md`, 2026-11-19): TM-B = French value-weighted winner
decile (`Hi PRIOR`, all CRSP stocks, NYSE breakpoints) × a 20%-vol brake passed every bar on unseen 1927–89 data
(+4.6 pp/yr, t 2.9), grade B, but (a) nobody can buy `Hi PRIOR`, (b) our only stock-level version (TM-1 `TM-B`: equal
weight, top 50 of the top 500, brake on today's basket) failed on DEV, (c) it fades after 2008. The open question is
whether an **investable** portfolio that we could actually hold reproduces the French portfolio and, if so, whether it
beats SPY on DEV under the project's gates.

**Choice: stock-level, not an ETF proxy.** Candidates considered:

| Option | Why not / why |
|---|---|
| MTUM (iShares MSCI USA Momentum) | **Rejected.** (1) Its DEV record is **already seen** (C1, `research/results/c1_factor_etf.md`: Sharpe xT-bill 0.586, CAGR 12.0%, max DD −34.1%), so it cannot count as evidence on DEV; (2) PRE_DEV is 2013-04 → 2015 only (2.7 years); (3) it is a different object: 6- and 12-month returns *divided by volatility*, weights = cap × score, semi-annual rebalance, sector-relative caps. A pass or fail of MTUM says little about TM-B. Quoted as a seen comparator only. |
| Other momentum ETFs (PDP, SPMO, QMOM) | Rejected: same "different object" problem (PDP: Dorsey Wright point-and-figure relative strength; SPMO from 2015-10, S&P 500 only, risk-adjusted; QMOM from 2015-12, equal weight 50 names, quality screens). |
| **VW top decile of the point-in-time top 1000, monthly** | **Chosen.** The closest holdable copy of `Hi PRIOR`'s construction (raw 12-1 return, top decile, value weight, monthly), restricted to the 1,000 most liquid US stocks we can trade at our size; built only from data available on each date; never run before on any window. |

**Honest prior: FAIL is the expected outcome.** The French DEV analogue of TM-B is seen: −4.5 pp/yr vs the market on
2016–22 (LH). If the investable version tracks `Hi PRIOR` well (the first gate), its DEV return should be close to
that seen −4.5 pp, i.e. a fail. A DEV pass would need the investable version to diverge sharply from `Hi PRIOR` while
still passing the tracking gate; that combination is treated as a **probable bug** (look-ahead, survivorship, market
cap errors) and investigated before anything is written. Also seen: TM-1 found the 12-1 cross-sectional IC on the
top 500 ≈ 0 on DEV (+0.006, t 0.26). We run the test anyway because (1) the backlog item needs an answer on whether
any investable momentum implementation is worth paper, and (2) the tracking result tells future forward tests
whether a top-1000 portfolio can stand in for the French factor.

**Power, stated up front (G3, `research/results/gate_power_2026-11.md`).** The evaluation window is ≈ 5.3 years
(§8). With tracking error ≈ 8–10%/yr, the excess return needed for SPA at 80% power is ≈ 2.8 × TE / √5.3 ≈ 10–12 pp/yr.
Any edge smaller than that is invisible here. A FAIL with a positive point estimate is reported as
**"FAIL, underpowered"**; a FAIL with a negative point estimate is reported as a plain FAIL. No PRE_DEV second regime
exists for this spec (§8), so even a PASS would rest on one short regime.

## 1. Hypothesis

**TMB-I:** the value-weighted top decile by 12-1 month return of the point-in-time top-1000 US stocks, held monthly,
with exposure min(1, 20% / σ̂₁₂₆) of its own realized volatility and the rest in T-bills, (i) tracks French `Hi PRIOR`
on DEV (§7 T1, T2), and (ii) beats buy-and-hold SPY on DEV after 10 bps costs on CAGR with no deeper max drawdown,
significantly after SPA over its family. Expected effect (prior, not a bar): −5 to +3 pp/yr vs SPY.

## 2. Causal mechanism: who pays us

Under-reaction to slowly diffusing news (Hong-Stein 1999) and herding; investors anchored on old prices and the
disposition effect (Grinblatt-Han 2005) sell winners too early. The vol brake sidesteps momentum crashes after
market rebounds (Barroso-Santa-Clara 2015; Daniel-Moskowitz 2016). Why it may fail: the long-only winner leg in large
caps is the weakest part of momentum (Israel-Moskowitz 2013); crowding after 2000; DEV contains the 2020 V-shaped
rebound and the 2022 growth unwind. No conditioning on outcomes; nothing is picked by hand.

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | Jegadeesh-Titman 1993 (1965–89); LH 1927–89 pass (+4.6 pp, t 2.9); French 1990–2015 +5.4 pp (t 2.55); post-2008 decay (2008–15 +1.2 pp; DEV −4.5 pp, all seen) |
| Pervasive | Asness-Moskowitz-Pedersen 2013 (8 asset classes) [B] |
| Robust | Plateau below (±25% on each free parameter) |
| Investable | Top-1000 liquid US stocks, monthly; engine charges every traded dollar (constituent turnover included) at 10 bps, stress 20 bps; speed limit at 10 bps |
| Intuitive | §2 |

## 4. Exact spec (frozen)

**Universe (point-in-time, no survivorship).** The top-2000 v2 build with the `dq1` data fixes
(`universe.load_universe(2000, tag="v2_2000")`: Alpaca bars incl. EDGAR dead tickers, membership as of each date,
ranked by 60-day median dollar volume, price ≥ $5; SM-1's build), restricted to **rank ≤ 1000 at the latest
month-end** (`smallmid.rank_band_mask(ranks, index, 1, 1000)`) and the build's own daily membership mask; −30%
delisting haircut (`backtest.delisting.apply_delisting_haircut`), as TM-1 / SM-1. Cash asset `CASH` = FRED DTB3
T-bill index (`longhist`), never in the universe. Eligible at decision d: in the mask on d, close on d, a 12-1 score
and a point-in-time market cap.

**Market cap at d (point-in-time).** Shares come only from SEC filings with filing date ≤ d − 1 day:
1. `shares_out` of the SM-1 fundamentals panel (`fundamentals_panel_dev_v2_2000.pkl`: dei
   `EntityCommonStockSharesOutstanding`, else us-gaap `CommonStockSharesOutstanding`; ≤ 456 days old); else
2. us-gaap `WeightedAverageNumberOfSharesOutstandingBasic` from the company's cached companyfacts JSON: the fact with
   the latest period end among those filed ≤ d − 1 (shortest duration on ties), period end ≤ 456 days before d.
   Needed because multi-class issuers (e.g. META, MA, CMCSA, NKE, UPS) report the cover-page count per class, which
   companyfacts omits; else
3. dei `EntityPublicFloat` (USD, latest filed ≤ d − 1, as-of date ≤ 456 days before d), rolled forward by the
   instrument's adjusted price: cap = float × adj_close[d] / adj_close[as-of]. (For e.g. V and BRK, which report
   neither 1 nor 2 without a dimension; the float understates the cap by the affiliates' stake.)

For 1 and 2: cap = shares × split ratio from the share-count date to d (`stock_inputs.split_ratio` on raw vs adjusted
closes, data ≤ d; a ratio that can't be computed counts as 1) × raw close[d]. One instrument per CIK (multi-class
listings, e.g. GOOG/GOOGL): the one with the best dollar-volume rank at d keeps the whole company cap, the others are
ineligible. Data-integrity rule: a cap < $50 M or > $4 T (no US company exceeded $3 T in DEV) is treated as an XBRL
unit error → ineligible. Coverage and the top-10 caps at a few dates are printed by `--dry-run` (no returns).

**Signal.** Score = close[d − 21] / close[d − 252] − 1 (session rows; 12-1 months, Jegadeesh-Titman / French
`PRIOR_12_2` convention; fixed, not free).

**Portfolio.** At each month-end decision d (`library.month_end_decisions`): N = max(1, round(`decile` × number of
eligible names)); hold the N best scores, **value-weighted by cap at d**; positions drift between decisions (engine
`rebalance="monthly"`). Decide at close d, fill at the next open (vector engine).

**Vol brake (frozen from TM-B).** σ̂ = std × √252 of the **unscaled** portfolio's own realized daily returns over the
last `vol_window` sessions ending at d (min periods round(0.8 × `vol_window`)), the realized series being the
buy-and-hold close-to-close return of each month's unscaled VW decile from its decision close to the next decision
close (pre-cost; data ≤ d). Exposure e = min(1, `target_vol` / σ̂); weights = e × VW decile weights, 1 − e in `CASH`.
No leverage, no shorts. Before σ̂ exists: no position (warm-up, outside the evaluation window).

| Free parameter | Value | Source |
|---|---|---|
| decile | 0.10 | Jegadeesh-Titman 1993 / French decile convention |
| target_vol | 0.20 | Barroso-Santa-Clara 2015 via TM-1 / LH (frozen) |
| vol_window | 126 sessions | TM-1 / LH (frozen) |

**Costs.** 10 bps per side on every traded dollar (stricter than the 5 bps floor; constituent turnover is charged by
the engine because we hold the names), stress 20 bps. Speed limit at `gate_bps` 10. Benchmark: SPY total-return
buy-and-hold on exactly the same dates (`research.run_dev`, patched dividends).

**Code path:** `alpha_bot.strategies.tmb_investable:VWMomentumDecileVolBrake` (`tmb_investable_vw_top1000`), run by
`scripts/tmb_investable.py --log` (one run; `--dry-run` = coverage only).

## 5. Plateau / family

Neighbours (one at a time, others at default, all at 10 bps): decile 0.075 / 0.125; target_vol 0.15 / 0.25;
vol_window 95 / 158. Plus the **unscaled reference** (decile 0.10, no brake: e = 1), which is in the SPA set but is not
a neighbour. **SPA family = 8 configurations.** Pass needs every neighbour's PSR(excess vs SPY) ≥ 0.70.

## 6. Primary metric

Annualized excess return over SPY and PSR of daily (strategy − SPY) returns on the common DEV window. Secondary:
CAGR, Sharpe in excess of T-bills, max drawdown, beta, turnover, average cash, per-year excess.

## 7. Bars (decided now)

**Step 1, tracking gate** (unscaled main config, decile 0.10, gross, monthly compounding of the realized series;
months 2017-02 → 2022-12; French `Hi PRIOR` from `10_Portfolios_Prior_12_2_Daily` compounded to months, market =
French daily Mkt-RF + RF compounded):
- **T1:** correlation of monthly returns with `Hi PRIOR` ≥ **0.80**;
- **T2:** correlation of market-relative monthly returns (portfolio − market vs `Hi PRIOR` − market) ≥ **0.60**. T1
  alone is weak (any stock portfolio correlates highly with `Hi PRIOR` through the market; the market's own
  correlation with `Hi PRIOR` is printed as the reference); T2 asks whether we hold the *momentum* part.
- Report only: tracking error, beta on `Hi PRIOR`, mean monthly difference, the market's correlation with `Hi PRIOR`.
- **If T1 or T2 fails, the test stops: verdict FAIL ("not a usable copy of TM-B"), no return statistic is computed,
  one registry row is logged.**

**Step 2, return test** (only if step 1 passes; common window, 10 bps unless stated; PASS needs every bar):
1. **Hansen SPA_c vs SPY** (`validation.spa_test(excess_matrix(family))`, daily excess, B = 5000, seed 0) over the
   8-config family: p ≤ **0.10**.
2. **CAGR > SPY's CAGR** (Jeff's goal: more money).
3. **|max DD| ≤ |SPY max DD|** (Jeff's goal), daily equity.
4. **Carver speed limit at 10 bps, excess basis** (`validation.summarize(..., cost_bps=10)["speed_limit_excess"]`).
5. **Sharpe in excess of T-bills > SPY's at 20 bps.**
6. **PSR(excess vs SPY) ≥ 0.80**; every neighbour ≥ 0.70.

Report only: vol-matched SPA; DSR with N = the full registry (registry variance dominated by intraday rows, debt G9);
per-year excess; the unscaled reference's numbers; seen comparators quoted, not re-run (MTUM DEV from C1; French
TM-B DEV analogue and 1990–2015 from LH / TM-1). **Too good to be true:** if the main config beats SPY by > 5 pp/yr
or has Sharpe xT-bill > 1.2, it is investigated as a probable bug (look-ahead in caps or scores, survivorship, data
errors) before the write-up; checks are verification only and not logged as trials.

**Grade if it passes:** at most **B−** (one short regime, momentum DEV already partly seen through the French
analogue). A pass makes it a candidate for a **separately reviewed "advance to paper" step** (ISSUES.md backlog);
no slot, config or live change in this branch. A fail is reported as a fail (with the power caveat above) and no
variant is re-tested on DEV.

## 8. Data windows

- **DEV** 2016-01-01 → 2022-12-31. The Alpaca panels start 2016-01-04, so the first 12-1 score exists at the
  2017-01-31 decision; the unscaled realized series starts 2017-02-01. **Common evaluation window:** from the close
  of the first month-end decision at which every family member has a valid exposure (vol_window 158 needs 126
  realized sessions → expected **2017-08-31**; the script computes it and prints it) → 2022-12-30.
- **Coverage inspected before registration (no returns):** top-1000 names with a CIK 977 / 985 / 980 / 993 at
  2017-01 / 2018-06 / 2020-12 / 2022-12; with source-1 shares 848 / 874 / 874 / 890. Missing source-1 shares were
  concentrated in multi-class mega caps (META, V, MA, BRK.B, CMCSA, NKE, UPS, ACN, …), hence sources 2 and 3.
  Duplicate CIKs in the top 1000 (2020-12): BRK.A/B, UA/UAA, DISCA/K, TT/IR, Z/ZG, GOOG/L.
- **PRE_DEV 1993–2015: not available for this spec** (no free point-in-time US stock prices before 2016 in our
  data). The second regime is the French evidence already seen (1990–2015 +5.4 pp; 1927–89 LH pass), quoted only.
- **Holdout:** not touched.

## 9. Track

Confirmation on DEV, with the power caveat in §0. Even a pass needs a separately registered paper incubation before
any capital (CLAUDE.md §4, §6).

## 10. Trial accounting

Step 1: 1 row (`dev`, tracking check, no Sharpe). Step 2 (only if step 1 passes): 8 family rows at 10 bps (`dev`) +
main @ 20 bps (`stress`) = 9. **Total 1 or 10 rows.** A re-run of this identical spec logs `kind="rerun"`.

## Amendment A (2026-11-19, after the coverage-only `--dry-run`, before any return statistic)

The first `--dry-run` printed only coverage counts and the top-10 caps on three dates. It showed two market-cap
data errors, fixed here before any return was computed (data-integrity fixes; no bar, window or parameter changes):

1. **Foreign private issuers are excluded** (latest periodic filing known at d is a 20-F / 40-F). Their 20-F share
   count is in ordinary shares, not ADSs, so cap × ADS price was wrong by the ADS ratio (TSM showed $2.83 T at
   2020-12-31 vs ≈ $0.57 T true; HSBC and DEO in the top 10 likewise). This also matches French / CRSP, whose
   portfolios hold share codes 10 and 11 only (no ADRs, no foreign-incorporated 40-F listings). ≈ 123 names, ≈ 47
   per decision.
2. **Source 2 also accepts** us-gaap `WeightedAverageNumberOfShareOutstandingBasicAndDiluted` (loss-making filers
   use it instead of `…Basic`) and then `WeightedAverageNumberOfDilutedSharesOutstanding`, in that priority, latest
   period end first.
3. **Second integrity rule:** a cap below half the name's 60-session median daily dollar volume (> 50%/day median
   turnover) is a share-unit error (e.g. Class-A-equivalent shares priced at a B share) → ineligible.

After the fixes (second `--dry-run`): ≈ 883–907 eligible names with a cap per decision; sources: filing share count
67,485 cells, weighted-average shares 5,520, public float 410; no cap 2,588, implausible 182 + 57, no CIK 1,220,
duplicate share classes 524. Top caps now match public figures (2020-12-31: AAPL $2.26 T, MSFT $1.68 T, AMZN
$1.63 T, GOOG $1.19 T, META $0.78 T, TSLA $0.67 T).
