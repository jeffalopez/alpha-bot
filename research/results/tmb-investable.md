# TMB-I: investable TM-B (VW top-decile 12-1 momentum of the point-in-time top 1000 × 20%-vol brake), DEV, 2026-11-19

- **Prereg:** [`research/prereg/tmb-investable.md`](../prereg/tmb-investable.md) (commit `2d7c3e11`, before any
  return; Amendment A in `bfe5e966` after the coverage-only dry run: foreign filers excluded, more share-count tags,
  a high-turnover unit-error rule). Family `tmb_investable`.
- **Code:** `src/alpha_bot/strategies/tmb_investable.py`, `scripts/tmb_investable.py`, tests
  `tests/test_tmb_investable.py`. Output [tmb-investable.json](tmb-investable.json) (corrected run) and
  [tmb-investable_run1.json](tmb-investable_run1.json) (first run, VSLR bug).
- **Registry:** first run 10 trial rows (1 tracking `dev` + 8 family `dev` + 1 `stress`); corrected run 10 `rerun`
  rows (same prereg sha, not trials). **N 729 → 739.** Holdout untouched (DEV clip; French series cut at 2022-12-31).

## Plain-English verdict (for Jeff)

We built the version of the "momentum winners with a brake" idea that we could actually buy: each month, the top 10%
of the 1,000 most-traded US stocks by their past-year return, weighted by company size, with the same "slow down
when it gets bumpy" brake that passed on 1927–1989.

- **It is a faithful copy of the textbook portfolio** (monthly correlation 0.95 with Ken French's winner portfolio,
  and 0.85 on the part that isn't just the market), so this really tests the idea, not a bad imitation.
- **It made less money than SPY on 2017–2022:** 6.7% a year vs 10.4% (−2.9 points a year on average), with a
  slightly smaller worst drop (−31.9% vs −33.8%). The brake is what hurt: it cut exposure after the 2020 crash and
  missed the rebound. Without the brake the same picks made 13.9% a year, but with a deeper worst drop than SPY
  (−38.6%), driven by one year (2020, +48 points ahead, then 2021, −34 points behind) — and statistically it is
  still consistent with luck.
- **Verdict: FAIL.** Not "too little data to tell": the result points the wrong way. Momentum winners existed as an
  edge in the old data, but we can't harvest it today in a form that beats SPY with SPY-like drops. No paper slot.

## Step 1: tracking gate vs French `Hi PRIOR` (unscaled main, gross, 71 months 2017-02 → 2022-12) ✅

| | Corrected run | First run (VSLR bug) | Bar |
|---|---|---|---|
| T1 corr(monthly returns, `Hi PRIOR`) | **0.948** | 0.910 | ≥ 0.80 ✅ |
| T2 corr(market-relative returns) | **0.851** | 0.773 | ≥ 0.60 ✅ |
| Reference: market's corr with `Hi PRIOR` | 0.810 | | |
| Tracking error / beta on `Hi PRIOR` | 8.0%/yr / 1.08 | 10.2% / 1.03 | |
| Mean return, ann. (ours / `Hi PRIOR` / market) | 16.3% / 10.8% / 11.9% | 19.1% / … | |

Average 88 names. Ours beat `Hi PRIOR` by 5.5 pp/yr gross, mostly 2020: our top-1000 decile is heavier in mega caps
(AAPL up to 48% of the portfolio on 2020-06-30, MSFT 31% on 2020-01-31, AMZN 37% on 2020-11-30), French's decile
uses NYSE breakpoints and holds more mid caps. That concentration is a real feature of a VW decile of large caps.

## Step 2: return test vs SPY (2017-08-31 → 2022-12-30, 1,342 sessions, 10 bps; corrected run)

| Config | CAGR | SPY | Excess/yr | TE | Sharpe xT-bill (SPY) | Max DD (SPY) | Beta | Turnover | Avg cash | PSR(excess) |
|---|---|---|---|---|---|---|---|---|---|---|
| **main** (decile 0.10, σ* 0.20, W 126) | **6.72%** | 10.42% | **−2.93 pp** | 13.6% | **0.343** (0.519) | **−31.9%** (−33.8%) | 0.90 | 6.4 | 28% | **0.31** |
| decile 0.075 | 8.59% | | −1.09 | 14.6% | 0.415 | −33.4% | 0.89 | 6.3 | 31% | 0.43 |
| decile 0.125 | 4.89% | | −4.80 | 12.6% | 0.268 | −32.1% | 0.89 | 6.2 | 25% | 0.19 |
| target_vol 0.15 | 6.18% | | −4.47 | 12.4% | 0.353 | −26.1% | 0.69 | 5.4 | 41% | 0.20 |
| target_vol 0.25 | 8.26% | | −0.85 | 15.1% | 0.388 | −31.9% | 1.00 | 7.1 | 18% | 0.45 |
| vol_window 95 | 5.77% | | −3.77 | 13.9% | 0.303 | −31.6% | 0.90 | 6.6 | 27% | 0.27 |
| vol_window 158 | 7.37% | | −2.33 | 13.4% | 0.370 | −31.9% | 0.90 | 6.1 | 28% | 0.34 |
| unscaled (reference, not a neighbour) | 13.94% | | +5.76 | 19.2% | 0.536 | −38.6% | 1.18 | 7.6 | 0 | 0.76 |
| main @ 20 bps (stress) | 6.02% | 10.40% | −3.56 | | 0.314 (0.518) | −32.0% | | | | 0.27 |

Per year, main excess vs SPY (pp): 2017 (Sep–Dec) −0.9, 2018 +8.2, 2019 −10.3, 2020 −3.5, 2021 −33.4, 2022 +13.9.
Unscaled: −0.9, +7.1, −3.4, **+47.7**, **−33.6**, +8.1.

| Bar (prereg §7) | Value | |
|---|---|---|
| 1. SPA_c vs SPY, 8-config family | p = 0.385 (best: unscaled; vol-matched 0.60) | ❌ |
| 2. CAGR > SPY | 6.72% vs 10.42% | ❌ |
| 3. \|max DD\| ≤ SPY's | −31.9% vs −33.8% | ✅ |
| 4. Speed limit 10 bps, excess | pre-cost excess SR −0.17 → limit < 0 < cost 0.047 | ❌ |
| 5. Sharpe xT-bill > SPY at 20 bps | 0.314 vs 0.518 | ❌ |
| 6. PSR(excess) ≥ 0.80; neighbours ≥ 0.70 | 0.31; neighbours 0.19–0.45 | ❌ |
| **Verdict** | 1 of 6 bars | **FAIL** |

Report only: DSR (N 739, registry variance) 0.03. Seen comparators (quoted, not re-run): French TM-B DEV analogue
2016–22 −4.5 pp vs the market (LH); MTUM on DEV Sharpe xT 0.586, CAGR 12.0%, DD −34.1% (C1); TM-1 EW top-500 TM-B
9.4% vs 11.1%.

**Power.** TE 13.6% over 5.3 years: the excess needed for SPA at 80% power is ≈ 2.8 × 13.6 / √5.3 ≈ 16 pp/yr, so
this test cannot see a small edge. But the point estimate is negative (−2.9 pp) in the main config and in 5 of 6
neighbours, so by the prereg's rule this is a **plain FAIL, not "underpowered"**.

## Bug found and fixed (the "too good" check)

The first logged run's unscaled reference beat SPY by +9.2 pp/yr (+80 pp in 2020), so it was checked before any
write-up. Cause: **Vivint Solar (VSLR)'s 10-Q filed 2020-08-05 reports 125.4 billion shares** (1,000× the true
125 million), giving a $3.9 T market cap that passed the prereg's $4 T ceiling and the high-turnover rule; VSLR took
38% of the decile on 2020-08-31 and +37% that month (+14 pp to the portfolio). Fix (code `d011d421`, after the first
run, before this write-up): a symmetric **low-turnover bound**: a cap above 10,000 × the 60-session median daily
dollar volume (< 0.01%/day) is a unit error (VSLR: 0.0014%/day). It flags 73 − 57 = 16 more cells: VSLR 2020-08
and 15 SITC cells of 2016–17 whose cap is genuine but whose Alpaca volume is thin (false positives: one ~$6 B name
dropped for some months). The corrected run is logged as `rerun`; the first run's
10 rows stay in the registry as trials. **The fix made the result worse** (main 8.1% → 6.7% CAGR; SPA 0.25 → 0.39),
so it did not turn a fail into a pass. Other checks: no other cap above a public figure (largest ever: AAPL $2.9 T,
MSFT $2.5 T); scores use closes ≤ d − 21, caps use filings ≤ d − 1 and the close at d, fills at d + 1 open
(`test_strategy_is_causal_and_unlevered`); exposure from realized returns ≤ d (`test_brake_exposure_uses_only_data_up_to_d`).

## Data notes

Universe: dollar-volume rank ≤ 1000 of the top-2000 v2 dq1 build (Alpaca incl. dead tickers, membership as of each
date), 32 delisting haircuts (−30%). ≈ 883–907 names with a cap per decision. Sources (cells): filing share count
67,485, weighted-average shares 5,520, public float 410; excluded: foreign filers 3,957 (123 names), no cap 2,588,
no CIK 1,220 (mostly ETFs, plus a few dead names without an EDGAR match, e.g. FRC, SIVB, SBNY), out-of-range caps
182, turnover unit errors 73, duplicate share classes 524. Missing caps lean to multi-class or loss-making firms
(BRK.B part of the time); the excluded dead names were not momentum winners at their end (bias, if any, small).

## What this means (decisions, Claude)

1. **TM-B is closed as a return claim for today's market** (grade **C** on DEV). It stays "existed on 1927–89"
   (grade B, LH). The investable copy tracks the French portfolio closely, so the failure is the idea's, not the
   implementation's, consistent with LH's decay caveat (2008–15 +1.2 pp, 2016–22 −4.5 pp).
2. **No paper step, no slot change.** The unscaled version's higher return is not a candidate: it fails Jeff's
   drawdown bar (−38.6% vs −33.8%), its edge is one year (2020 mega-cap tech), its SPA p is 0.39, and switching to
   it after seeing results would be tuning.
3. **Reusable:** `build_mcap` (point-in-time caps from SEC filings with ADR, multi-class and unit-error handling) and
   the tracking-gate pattern can serve any future VW stock test. Lesson: XBRL share counts need an independent
   plausibility check (dollar-volume turnover both ways), not just a size ceiling.
