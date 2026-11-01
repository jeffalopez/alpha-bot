# Pre-registration: D8 `diversifier_core` (EXPLORATION track)

Registered: 2026-11-01, **before any run** of a trend rule on the diversifier list and before the
asset-selection rule below was computed. Nothing below may change after a result is seen. Amendments
only before any result, dated, and only stricter.

**Results seen so far for this idea (so the reader can discount):**
- Frozen R4-1 `core_portfolio` on PRE_DEV 1993–2015 (max DD −12.5% vs SPY −55%; xT-bill Sharpe minus
  SPY's +0.24 [−0.01, 0.48], ex 2000–02 and 2008 only +0.02), on 2007-02 → 2015 (Sharpe 0.82, max DD
  −10.2%) and DEV (Sharpe 0.90, max DD −11.3%); both holdout looks (core failed look #2 narrowly).
- R3-2 `etf_trend_sleeve` (SPY, EFA, IEF, TLT, GLD, DBC) on PRE_DEV and DEV; R5-1 broad 33-ETF trend
  failed (too equity-correlated). Own-research audit 2026-11 (edge only in 2000–02 and 2008).
- General knowledge: long Treasuries and the dollar rallied in 2008 and 2000–02; Treasuries, TIPS and
  credit fell with stocks in 2022; gold fell in Oct 2008 and rose in 2011. No trend statistic, return or
  correlation of the candidate list below was computed before this file was committed.
- DEV and 1993–2015 have both been looked at for the comparator (the frozen core). Neither window is
  pristine for the family, so every bar is **relative to the frozen core on the same window**.
- **Known bias, disclosed:** the selection rule (fixed by the brief) measures crash correlation on
  1993–2015, the same window the PRE_DEV bars use. Asset selection therefore uses PRE_DEV outcomes. This
  is one more reason the track is exploration only; a pass would need a confirmation registration with
  the list fixed from data outside the evaluation window.

## 1. Hypothesis
Replacing the R3-2 trend sleeve inside the frozen core by the **same trend rule applied only to
non-equity assets whose returns were not positively correlated with SPY in SPY's worst months** makes
the core lose less in equity crashes (mean within-episode drawdown shallower by ≥ 0 pp; expected
1–3 pp) without lowering its excess-of-T-bill Sharpe, on PRE_DEV 1993–2015 and DEV 2016–2022.
Expected Sharpe change ≈ −0.05 to +0.05: dropping SPY/EFA/DBC trend removes some return in bull
trends, adding Treasuries/dollar adds crash convexity.

## 2. Causal mechanism: who pays us, and why
- **Flight to quality** (Baele et al. 2020 "Flights to safety"; Ilmanen *Expected Returns* ch. on
  safe havens): in equity crashes investors buy Treasuries and dollars; central banks cut rates. Trend
  rules hold those assets when they are trending, which in slow bears (2000–02, 2008) is most of the
  time. Managed futures' "crisis alpha" (Hurst-Ooi-Pedersen 2017) comes largely from long bonds and
  short equity in bears; long-only, we keep the long-bond/USD half.
- **Who is on the other side:** forced and constrained sellers of risk assets, and buyers paying up for
  safe assets. The core collects a term premium and pays an insurance cost (low-yield safe assets in
  calm years).
- **The R5 failure mode, avoided structurally:** R5 added 5 equity-like groups whose trends move
  together. Here equity-like assets are excluded by construction and by the correlation rule.
- **What would make it fail:** stock–bond correlation turning positive (2022, 1970s inflation), so
  the "diversifiers" fall with stocks; trend rules being late in fast crashes (2020, 1987); and the
  loss of SPY/EFA trend exposure lowering returns in long bulls (1995–99, 2013).
- No conditioning on post-outcome variables in the signal (trend and vol are trailing). The asset list
  does condition on 1993–2015 outcomes (disclosed above).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | TSMOM positive in every decade since 1880 (Hurst-Ooi-Pedersen 2017); bond flight-to-quality in most post-1980 equity bears (Baele et al. 2020) |
| Pervasive | Safe-haven bonds in US/DE/JP/UK (Baele et al. 2020); trend across 58 markets (Moskowitz-Ooi-Pedersen 2012) |
| Robust | No parameter chosen here; every one inherited from R3-2 / R4-1 |
| Investable | Liquid US ETFs (SHY/IEF/TLT/TIP/GLD/UUP class), monthly; speed limit checked |
| Intuitive | §2 |

## 4. Exact spec (frozen)

**Step 1, asset list (ex-ante rule, computed once at the start of the run, printed and saved):**
- Candidate pool = the **non-equity** ETFs of the R5-1 universe (`research/prereg/round5_broad_trend.md`
  groups treasuries, credit, commodities, usd): **SHY, IEF, TLT, TIP, LQD, HYG, GLD, SLV, DBC, UUP**.
  The five R5 equity-like groups (US equity, international developed, emerging, US sectors, real estate)
  are excluded structurally. Managed-futures ETFs **DBMF (2019) and KMLM (2020)** have no 1993–2015 data,
  so the rule cannot qualify them: they are **not part of the tested spec** and must not be added live
  without their own test.
- Data: `longhist.long_panels(pool + SPY + CASH, end=2015-12-31, extend=True)` (existing `PROXIES`
  only: SHY←VFISX, IEF←VFITX, TLT←VUSTX; others from their own first bar).
- Monthly total returns from month-end closes (calendar months, last session ≤ month end),
  1993-02 → 2015-12. SPY's worst months = months with SPY return ≤ its 10th percentile
  (`numpy.quantile`, linear) over that span.
- Asset **included** iff it has a monthly return in ≥ 8 of those worst months **and** the Pearson
  correlation of its returns with SPY's over those months (where it has data) is **≤ 0**.
- The resulting list is final. If fewer than 2 assets qualify, the run stops and reports a FAIL.

**Step 2, sleeve:** `round3.EtfTrendSleeve(assets=<list>, cash_symbol="CASH")`, i.e. the frozen R3-2
rule unchanged: monthly; on = 1 if mean over h ∈ {21, 63, 126, 252} of (asset return − cash return) > 0;
inverse 63-session vol weights over eligible assets × on; off weight in cash. Late-listed assets enter
when their 252-session signal and 63-session vol exist.

**Step 3, portfolios:**
- **Primary D8-A `diversifier_core`:** the frozen R4-1 core with the trend sleeve swapped: sleeves
  B1 `spy_voltarget`, R3-1 `spy_carver` (FDM frozen 1.1316), the D8 sleeve; `CORE_ALLOCATOR` unchanged
  (budgets 40/20/40, blend 0.5, 252-day LW cov, min 63 obs, 5% band, quarterly, no overlay), sleeve
  simulations at 5 bps.
- **Secondary D8-B `diversifier_core_add`** (counted, not part of PASS): four sleeves B1 / R3-1 / R3-2
  sleeve / D8 sleeve with budgets 40/20/20/20 (the trend budget split equally, structural), same
  allocator otherwise.
- **Comparator:** the frozen core (`core_portfolio(fdm=R3_1_FDM)`), same data, windows and costs
  (logged `rerun`).

**Free parameters: 0 chosen here.** Inherited (not tuned): sleeve vol window 63 (R3-2), core budgets
40/20/40 (R4-1), allocator blend 0.5 (R4-1). The selection-rule constants (worst 10%, corr ≤ 0) come
from the brief; the ≥ 8-month data floor is a data-sufficiency rule fixed here.

| Parameter | Value | Source |
|---|---|---|
| Sleeve vol window | 63 sessions | R3-2 |
| Core risk budgets | 40/20/40 | R4-1 |
| Allocator blend | 0.5 | R4-1 |

- Data: longhist Yahoo + FRED DTB3, `extend=True`, cash = `CASH`; data loaded to 2022-12-31 at most.
  **Nothing from 2023+ is loaded.** Live cash would be BIL.
- Costs: 5 bps base; 10 and 20 bps stress.
- Code: `strategies/explore_diversifier.py` (`select_crash_diversifiers`, `diversifier_core`);
  runner `scripts/explore_d8_diversifier_trend.py --log` (one run).

## 5. Plateau test
Not run (no parameter chosen here). Known weakness: the corr ≤ 0 threshold sits on a noisy estimate
(~28 months); an asset near 0 could flip. The list and each asset's correlation are reported.

## 6. Primary metrics
(1) **Crash-episode drawdown**: within-episode max drawdown (peak-to-trough of the equity curve inside
the window, the episode's first close as the initial peak) for each fixed SPY episode below.
(2) **Excess-of-T-bill Sharpe** (daily `CASH` return as rf). Both vs the frozen core, same dates/costs.

Fixed crash episodes (SPY peak → trough dates from general market history, not computed):

| ID | Episode | Window |
|---|---|---|
| E1 | LTCM / Russia | 1998-07-17 → 1998-10-08 |
| E2 | Dot-com bear | 2000-03-24 → 2002-10-09 |
| E3 | GFC | 2007-10-09 → 2009-03-09 |
| E4 | 2010 flash crash / euro | 2010-04-23 → 2010-07-02 |
| E5 | 2011 euro / US downgrade | 2011-04-29 → 2011-10-03 |
| E6 | 2015 China devaluation | 2015-05-21 → 2015-08-25 |
| E7 | 2018 Q4 | 2018-09-20 → 2018-12-24 |
| E8 | COVID | 2020-02-19 → 2020-03-23 |
| E9 | 2022 bear | 2022-01-03 → 2022-10-12 |

Secondary (reported): episode returns, full-window max DD, CAGR, Sharpe (rf 0), vol, turnover, SPY on
the same dates, the D8 sleeve alone vs the R3-2 sleeve, realized correlation of each sleeve with SPY
in SPY's worst-decile months of each window, average capital per sleeve, paired stationary-bootstrap
95% CI of the xT-bill Sharpe difference D8-A − core (block 63, 2,000 draws), SPA vs SPY (report only,
family {core, D8-A, D8-B}, `vol_matched_rf` and excess modes).

## 7. Pass bars (all must hold; decided now). D8-A vs the frozen core
**PRE_DEV 1993-01-29 → 2015-12-31** (first session ≥ 1993-01-29, forced initial decision; weights causal
on all history ≤ 2015-12-31):
1. Mean within-episode max DD over E1–E6 of D8-A ≥ the core's (signed: shallower or equal) at 5 **and**
   10 bps.
2. No single episode E1–E6 deeper than the core's by more than 2 pp (5 bps).
3. xT-bill Sharpe(D8-A) ≥ xT-bill Sharpe(core) at 5 **and** 10 bps.

**DEV 2016-01-04 → 2022-12-30** (heavily seen for the core: non-inferiority on Sharpe):
4. Mean within-episode max DD over E7–E9 of D8-A ≥ the core's (5 bps).
5. xT-bill Sharpe(D8-A) ≥ xT-bill Sharpe(core) − 0.05 (5 bps).

6. **Carver speed limit** (`validation.speed_limit_from_returns`, `basis="absolute"`) at 10 bps on the
   5-bps PRE_DEV run.

D8-B is judged on the same six bars and reported separately (secondary; cannot rescue D8-A).

## 8. Data windows
- PRE_DEV 1993-01-29 → 2015-12-31 at 5 / 10 / 20 bps; DEV 2016-01-04 → 2022-12-30 at 5 / 10 / 20 bps.
- **Holdout: not touched, not part of this registration.** ISSUES.md (2026-11-01) bars further holdout
  looks for the vol-target/trend family; a pass here only earns a confirmation registration (list fixed
  outside the evaluation window) and a forward virtual test.

## 9. Track
Exploration. Never deployable directly. Results to `research/results/explore_d8_diversifier_trend.md`.

## 10. Trial accounting
Counted (`kind="exploration"`): D8-A × {PRE_DEV, DEV} × {5, 10, 20} = 6; D8-B × same = 6; D8 sleeve
alone × {PRE_DEV, DEV} × 5 = 2 → **14 trials**. Comparators (`kind="rerun"`): frozen core × {PRE_DEV,
DEV} × {5, 10, 20} = 6, R3-2 sleeve × {PRE_DEV, DEV} × 5 = 2 → 8 rows. 22 rows, all with daily returns
saved.
