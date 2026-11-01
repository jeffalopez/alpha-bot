# Results: rounds 6-7 (R6-1 crash-only overlay, R7-1 core_growth)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** R7-1 C (designed after seeing data, no holdout); R6-1 FAIL
> **Related slots:** slot5 R7-1
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → Round 7, Round 6.

### Round 7: R7-1 `core_growth` (core × 20% vol via leveraged ETFs), run once 2026-11-01: ✅ PASS

Prereg `research/prereg/round7_growth.md` (44b8af5, before any run; dated data-integrity amendment fc619fb before
any strategy result). Code `strategies/round7.py` (`CoreGrowth`, registered `core_growth`), `data/levered.py`;
runner `scripts/round7_growth.py --log` (each window once). Raw JSON `reports/robustness/core_growth_results.json`;
stress report `reports/stress/core_growth.md`. **Jeff asked for a "growth" book that beats SPY's return by taking
more risk; the request came after the holdout and DEV had been seen, so 2023+ was never evaluated** and forward
paper trading is the only out-of-sample test.

**Rule:** the frozen R4-1 core, exposure × L with L = 20% / σ̂ (σ̂ = 63-day vol of the core's own simulated
returns, re-evaluated daily, 10% relative band), gross exposure ≤ 2.5×. Leverage comes from daily-reset ETFs, not
a loan: SPY → UPRO (3×), EFA → EFO (2×), IEF → TYD (3×), TLT → TMF (3×), GLD → UGL (2×), DBC 1× (no fund). One
uniform fraction of each leg goes through its fund so capital sums to 1 (no borrowing, no margin call, max loss =
capital). Fund returns: actual Yahoo total return from inception (UPRO 2009-06, TMF 2009-04, UGL 2008-12) and
synthetic daily-reset before (m·r − (m−1)·T-bill − (gross ER + (m−1)·0.50% swap spread)); EFO and TYD are synthetic
throughout (their Yahoo prints are illiquid and erroneous, correlation 0.81/0.84 with m × underlying; the
amendment's rule). Kelly check: full-Kelly vol ≈ excess Sharpe ≈ 0.4–0.5 forward, so 20% ≈ ½ Kelly or less
(Books → Kelly). Free params σ* 20%, cap 2.5, window 63.

**Data check (not a bar), synthetic vs actual 2010–2022:** UPRO gap −0.09 pp/yr (corr 0.999), TMF +0.90 (0.997),
UGL −0.61 (0.996), TYD +1.33 (0.84), EFO −0.14 (0.81). The synthetic model is within ±1 pp/yr of real funds.

**(a) PRE_DEV 1993-01-29 → 2015-12-31, 10 bps (gate): ✅ all bars**

| | CAGR | Sharpe (rf 0) | Excess Sharpe | Vol | Max DD | Worst day | Turnover/yr |
|---|---|---|---|---|---|---|---|
| **Growth** | **11.12%** ✅ (bar 10.94%) | 0.626 | **0.494** ✅ (bar 0.407) | 20.1% | **−46.0%** ✅ (bar −55.2%) | −9.8% | 6.5× |
| Core, unlevered | 7.62% | 0.965 | 0.631 | 7.9% | −12.8% | −4.0% | 3.3× |
| SPY | 8.94% | 0.548 | 0.407 | 18.9% | −55.2% | −9.8% | |

5 / 20 bps: 11.48% / 10.41% CAGR, excess Sharpe 0.510 / 0.462, max DD −45.4% / −47.0%. Mean L 2.80, mean gross
1.97 (at the 2.5 cap 25% of days), 51% of capital in leveraged funds, L changed ~10×/yr. Speed limit (excess vs
SPY) ✅ **narrowly**: cost 0.051 SR vs limit 0.056. Plateau ✅ all six neighbors beat SPY on excess Sharpe and
max DD: σ* 15% / 25% → CAGR 9.9% / 12.2%, excess Sharpe 0.510 / 0.502, DD −37.1% / −50.9%; cap 1.875 / 3.125 →
10.9% / 11.4%, 0.522 / 0.497, −39.6% / −48.3%; window 47 / 79 → 10.9% / 11.5%, 0.484 / 0.513, −46.2% / −45.4%.
Reported: SPA vs SPY over the 7-run family p = 0.088 (vol-matched 0.145; *audit 2026-11: 0.164 rf-financed, and
raw p = 0.177 over the whole ETF family, K = 23*); PSR(excess vs SPY) 0.80; DSR ≈ 0
(N = 327); excess-vs-SPY Sharpe 0.17; correlation with SPY 0.79. Episodes: 2000–02 −42.5% (SPY −47.2%), 2008 GFC
−35.1% (SPY −54.8%), 2011-08 −13.7% (−17.5%), 2015-08 −13.6% (−9.1%). Calendar 2008 −18.7% vs −36.8%; worse than
SPY in 1994 (−8.3 vs +0.4), 2001 (−18.4 vs −11.8), 2005, 2007, 2009 (+10.8 vs +26.4), 2015 (−10.6 vs +1.2).

**(b) International 2000–2022, 10 bps (gate): ✅** CAGR > buy-and-hold in **6/7** (bar 5), max DD smaller in
**7/7** (bar 5). The country leg is a synthetic 2× fund (only Japan has a real one, EZJ): an economic test, not an
investable one.

| ETF | CAGR growth / B&H | Excess Sharpe | Max DD | 2008 |
|---|---|---|---|---|
| EWJ | 2.7% / 0.8% | 0.15 / 0.08 | −48% / −59% | −8% / −27% |
| EWG | 4.3% / 2.4% | 0.23 / 0.16 | −50% / −68% | −21% / −43% |
| EWU | 2.9% / 2.4% | 0.16 / 0.15 | −44% / −64% | −15% / −46% |
| EWC | 8.2% / 6.1% | 0.42 / 0.31 | −49% / −61% | −7% / −44% |
| EWA | **7.6% / 7.7%** ❌ | 0.39 / 0.35 | −38% / −67% | −16% / −48% |
| EWL | 8.2% / 6.0% | 0.42 / 0.31 | −36% / −52% | −9% / −27% |
| EWQ | 4.5% / 3.8% | 0.24 / 0.22 | −43% / −61% | −16% / −42% |
| US ref (SPY) | 8.3% / 6.3% | 0.42 / 0.33 | −46% / −55% | |

**(c) Deep history 1970–1992, monthly proxy (report):** "consistent" ✅. Growth proxy CAGR 12.7% / excess Sharpe
0.314 / max DD −38.1% vs market 11.4% / 0.277 / −46.5% and the unlevered core 11.5% / 0.393 / −16.5%. 1973–74
−38.1% (market −46.5%), 1987-08 → 11 −29.7% (market −27.1%). Mean L 2.18, at its 2.5 cap 46% of months (the proxy
caps L, not gross: conservative).

**(d) DEV 2016–2022, 10 bps (report; seen for the core and R5-X1):** CAGR **12.7%** vs SPY 11.6%, excess Sharpe
0.660 vs 0.613, max DD −29.1% vs −33.7%. Years (growth / SPY): 2016 +12.7/+13.3, 2017 +49.9/+21.7, 2018
−16.7/−4.6, 2019 +40.5/+31.2, 2020 +11.4/+18.3, 2021 +37.6/+28.7, 2022 −23.9/−18.2. 2018-Q4 −23.3% (SPY −18.7%),
COVID −23.1% (SPY −33.4%), 2022 bear −24.8% (SPY −24.1%). Worst day −9.1% (2018-02-05).

**Stress rehearsal 1980–2022, 5 bps (not trials):** CAGR 11.4% vs SPY 10.4%, excess Sharpe 0.43 vs 0.41, max DD
−47.8% vs −55.2%, longest underwater 1,184 sessions.
- Episodes: **1987 −32.7%** (SPY −32.9%; gross 1.91 going in), 2000–02 −41.8%, 2008 GFC −34.7%, COVID −23.0%, 2022
  bear −24.5%. Calendar 1981 −28.0% vs SPY −8.6% (levered bonds in the Volcker rate shock), 1987 −9.9% vs +4.7%.
- **Worst single day −18.8% (1987-10-19**; SPY −20.5%). Analytic one-day shocks on the book actually held at every
  close: a correlation-1 day (SPY/EFA −8%, bonds −3/−5%, gold −5%) costs median −13.6%, 1-in-100 days −19.8%,
  worst −20.2%; a **1987-style day (SPY/EFA −20.5%) costs median −30%, worst −52%** at full gross. That is the
  realistic worst case; the hard bound is −100% of capital (no loan), never more.
- **Monte Carlo 1-year 1-in-100 max DD: −41.3% (SPY −39.0%)**; 3-year −55.3% (SPY −50.4%). On short-horizon
  tails it is as risky as SPY or slightly worse, by design (vol target ≈ SPY's vol).

**Evidence grade (audit 2026-11): C.** The PASS is real under the frozen rule, but the bars were set after the
core's 1993–2015 and DEV results were seen, and the margin is noise-sized. Active return vs SPY is +2.2%/yr
(95% CI −1.5 to +6.0); the Sharpe difference is +0.09 (CI −0.12 to +0.28), and −0.01 without 2008. Forward paper
trading is the only real test.

**What it means (plain English):** this is "SPY-sized risk, more return" *(an expectation, not a demonstrated edge)*. Over 1993–2015 it earned 11.1%/yr vs
SPY's 8.9% with the same day-to-day swings (20% vs 19% vol) and a smaller worst crash (−46% vs −55%). In 2008 it
lost 35% peak to trough (SPY 55%); in calendar 2008, −19% vs −37%. But it is **not** a smooth ride: in a 1987-style
crash it loses as much as SPY, it lagged SPY in rate shocks (1981, 1994, 2022) and in V-shaped rebounds (2009,
2020), and in a bad year it can fall ~40%. Margins over the bars are thin (CAGR +0.18 pp above the +2 pp bar, speed
limit 0.005 SR inside). The edge is the core's Sharpe advantage, levered; it disappears if that advantage does.

**Decision:** passes → paper slot5 "growth" + virtual list (ISSUES.md → Decisions). Not live without Jeff, and
leveraged ETFs should be his explicit choice at go-live.

**Limitations:** PRE_DEV and DEV were seen for the core and for R5-X1, so the *direction* was known (§0 of the
prereg); no holdout. Most of 1993–2015 uses synthetic funds (real ones exist only from 2008–09), with no tracking
error and a fixed 0.50% swap spread. Before 1993 the underlyings are mutual-fund NAVs (1987 fills land a day late).
EFO and TYD are illiquid (AUM ≈ $25M / small): live spreads will be wider than 10 bps, and their open prints can be
stale (collared limit orders mitigate). International uses non-investable synthetic 2× country funds. Taxes ignored
(turnover 6–8×/yr). The 21-day block bootstrap understates multi-year bears. Registry: 21 rows, **19 trials + 2
`rerun`**; N (`trial_stats()`) is now 346 *(297 after the audit's duplicate-row fix, 2026-11-01)*.

### Round 6: R6-1 `spy_crash_only` (crash-only vol overlay), run once 2026-11-01: ❌ FAIL

Prereg `research/prereg/round6_crash_only.md` (a654a0d, committed before any run); code and runner committed
(30abdc0) before the single run, `scripts/round6_crash_only.py --log`. Raw JSON:
`reports/robustness/spy_crash_only_results.json` (its `dev` block is superseded, see the harness bug below) and
`reports/robustness/spy_crash_only_dev_corrected.json`. Stress report: `reports/stress/spy_crash_only.md`.
**The idea was motivated by holdout looks #1/#2** (calm-bull opportunity cost), so **2023+ was never evaluated**.

**Rule:** 100% SPY while the 20-day realized vol σ̂ ≤ 25%. Above that, SPY = min(1, 20%/σ̂), rest in T-bills.
B1's band (0.10) applies, evaluated daily. The 25% threshold ≈ the p95 of 1980–1992 VFINX 20-day vol (25.0%), and
20% ≈ its p90 (20.3%). The vol window and band are inherited from B1.

**(a) PRE_DEV 1993-01-29 → 2015-12-31, 10 bps (gate): ❌ FAIL on the drawdown bar only**

| | CAGR | Sharpe (rf 0) | Sharpe (excess of T-bills) | Vol | Max DD | Turnover/yr | Time 100% in | Switches/yr |
|---|---|---|---|---|---|---|---|---|
| Crash-only | 8.58% ✅ (bar 8.44%) | 0.605 ✅ (bar 0.567) | 0.435 ✅ (bar 0.407) | 15.6% | **−50.1% ❌ (bar −44.2%)** | 1.66× | 87.9% | 4.2 |
| B1 | 7.83% | 0.617 | 0.424 | 13.8% | −45.3% | 2.48× | 18.1% | 8.8 |
| SPY | 8.94% | 0.548 | 0.407 | | −55.2% | | | |

At 5 / 20 bps, crash-only scores 0.610 / 0.594 Sharpe and −49.8% / −50.9% max DD. Speed limit ✅ (cost 0.011 SR
vs limit 0.154). SPA over {crash-only, B1} vs SPY: p = 1.00 on raw excess and 0.156 vol-matched (reported, not a bar).
Mean exposure was 95%, so crash-only gave up only 0.36 pp/yr of SPY's CAGR (B1 gave up 1.1 pp). It beats SPY's Sharpe on
both conventions, and on excess Sharpe it also beats B1 (0.435 vs 0.424). But it keeps most of the slow-bear
drawdown:

| Episode | Crash-only | B1 | SPY |
|---|---|---|---|
| 2000–02 dot-com | −48.8% | −43.4% | −47.2% |
| 2008 GFC | −39.5% | −34.7% | −54.8% |
| 2011-08 | −17.8% | −15.3% | −17.5% |
| Calendar 2001 / 2002 | −18.0% / −23.2% | −17.5% / −18.9% | −11.8% / −21.6% |
| Calendar 2013 (calm bull) | +32.3% | +31.7% | +32.3% |

**In 2000–02 it did worse than SPY.** Vol was above 25% on 34% of the days, so the rule whipsawed: 43
switches in three years (≈ 14/yr), cutting to ≤ 0.8 on spikes and buying back after rebounds. In 2008 its mean
exposure was 0.97 from the 2007-10-09 peak to 2008-09-12, when SPY was already −22%, and 0.43 only after that.
The prereg named both risks in advance (§1 prior, §2).

**(b) International 2000–2022, 10 bps (gate): ❌ FAIL.** Excess Sharpe beat B&H in only 2/7 countries (bar ≥ 5),
rf = 0 Sharpe in 2/7 (bar ≥ 5), and CAGR came within 1 pp in 5/7 ✅.

| ETF | CAGR CO / B&H | Excess Sharpe CO / B&H | Max DD CO / B&H | Time 100% in |
|---|---|---|---|---|
| EWJ Japan | 0.3% / 0.8% | 0.02 / 0.07 | −58% / −59% | 81% |
| EWG Germany | 1.5% / 2.4% | 0.09 / 0.16 | −60% / −68% | 70% |
| EWU UK | 1.6% / 2.4% | 0.09 / 0.15 | −47% / −64% | 79% |
| EWC Canada | 5.7% / 6.1% | **0.31 / 0.31** ✅ | −46% / −61% | 79% |
| EWA Australia | 5.5% / 7.7% | 0.29 / 0.35 | −43% / −67% | 73% |
| EWL Switzerland | 6.1% / 6.0% | **0.34 / 0.31** ✅ | −43% / −52% | 83% |
| EWQ France | 2.7% / 3.8% | 0.15 / 0.21 | −50% / −61% | 70% |
| US reference (SPY) | 6.0% / 6.3% | 0.35 / 0.33 | −50% / −55% | 85% |

Country ETFs (in USD) run hotter than SPY, so they crossed 25% more often (6–11 switches/yr), and each crossing
trades ≥ 20% of the book. B1 alone beat crash-only on excess Sharpe in 4/7 countries. Lower max DD than B&H in
all 7, but at a Sharpe cost.

**(c) Deep history 1970–1992, monthly proxy, 10 bps (report only):** CAGR 11.0% / excess Sharpe 0.259 / max DD
−45.3% vs market 11.4% / 0.277 / −46.5% and B1 11.1% / 0.268 / −41.0%. 1973–74: −45.3% (market −46.5%: the
slow bear barely triggered the rule). 1987-08 → 11: −26.8% (market −27.1%, B1 −24.0%). 97% of days fully invested, 1.5
switches/yr. No crash protection worth the name before 1993.

**(d) DEV 2016-01-04 → 2022-12-30, 10 bps (report; corrected harness):** CAGR 10.7% / Sharpe 0.734 / excess
0.662 / max DD −23.5% vs SPY 11.6% / 0.672 / 0.613 / −33.7% and B1 9.5% / 0.745 / 0.662 / −19.6%. Calm bulls
(crash-only / B1 / SPY): 2017 +21.7 / +21.7 / +21.7, 2019 +28.6 / +25.0 / +31.2, 2021 +28.7 / +26.4 / +28.7.
COVID 2020-02/03: −20.1% vs B1 −19.1% vs SPY −33.4%.

**Stress rehearsal 1980–2022, 5 bps (not trials):**
- Episodes: 1987 −33.0% (B1 −25.6%, SPY −32.9%), 2008 −39.3%, COVID −20.1%, 2018-Q4 −18.7% (= SPY), 2022 −22.3%.
- One-day SPY −8% shock on 60 quarterly dates 2008–2022: median loss −8.0% (B1 −7.6%), because it's usually
  fully invested going in.
- **Flash crash at the open on a fill day:** −6.9% impact (B1 −2.3 to −3.2%). Its switches are big jumps (it sold
  68% of the book at the crashed open), so the collared-order policy matters even more here.
- Block-bootstrap 1-year p99 max DD: −34.4% (SPY −39.0%).

**What it means:**
- The calm-bull cost is gone, as designed: crash-only matched SPY to the decimal in 2013, 2017 and 2021. But a
  25%-vol trigger fires too late and too rarely to cut the bears that set max drawdown (2000–02, 1973–74,
  first-leg 2008).
- It does keep **about half of B1's 2008/2020 protection**.
- Around the threshold it whipsaws: a 1.0 → 0.8 jump on every crossing. The rule's own spec created that
  discontinuity.
- The result **matches Harvey et al. 2018 / Moreira-Muir**: the benefit sits in the highest-vol tail and is small.
  With a V-shaped recovery (2020) or a gap (1987), the timing costs about what it saves.
- **No variants** (prereg §7). It doesn't go to the virtual list. A smoother or lower trigger would be a new
  hypothesis on windows already seen.

**Harness bug found and fixed during this run** (commit a748c8f). `research.run_dev`, `periods.run_predev` and
`holdout.run_holdout` passed a change-date `rebalance` list to the engine without a decision at the window start.
A strategy whose last exposure change came before the window sat **flat (no SPY, no cash yield)** until its next
change inside the window. For crash-only on DEV that was 2016-01-04 → 2018-02-12, which gave the first DEV result
(CAGR 5.9%). For B1 on DEV with longhist warm-up, the flat stretch was 2016-01-04 → 01-07, which inflated B1
(Sharpe 0.779 vs a correct 0.745). New helper `vector.with_initial_decision`. `round3_trials.evaluate` (used by
every PRE_DEV/international gate here and in rounds 3–5) already forced the start, so those rows are unaffected.
Alpaca-panel DEV rows of B1 (start 2016-02-02, no pre-history) are unaffected too. **Holdout looks #1/#2 may
have been affected** for at most their first sessions of 2023 (until B1's first exposure change, or the core's
first sleeve or month-end decision). This wasn't sized, because sizing it needs 2023 data. See ISSUES.md.

**Registry:** 20 rows from the run plus 2 corrected DEV rows (the 2 buggy DEV rows are kept, since the registry
is append-only). Trials: 2 `robustness_predev`, 1 `stress`, 8 `robustness_intl`, 1 `robustness_deephist`,
2 `dev` (buggy + corrected; prereg planned 1), so **14 trials** + **10 `rerun`** (9 planned + the corrected B1 DEV).
Registry N (`trial_stats()`) is now 224.
