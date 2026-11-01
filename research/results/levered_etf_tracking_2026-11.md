# Slot 5 (`core_growth`, R7-1) risk study: how well do the leveraged ETFs really track? (2026-11-01)

Code `scripts/levered_tracking_study.py` (helpers in `data/levered.py`: `tracking_residuals`, `drag_by_period`,
`noise_stats`, `abdi_ranaldo_spread`, and `synthetic_fund(extra_rate=, noise=)` / `with_funds(synth_kw=)`; tests
`tests/test_levered_tracking.py`). Raw output `reports/robustness/levered_tracking.json`. Re-runs logged as
`kind="robustness"` (8 rows, research/trials.csv). Prereg of the rule itself: `research/prereg/round7_growth.md`.

## Plain-English summary (for Jeff)

- **The real funds track their target well, and the cost is about what we assumed.** UPRO (3× S&P 500) costs about
  1.9%/yr more than "3 × SPY minus borrowing at the T-bill rate". Our simulation assumed exactly that (1.91%).
  TMF costs less than we assumed. **UGL (2× gold) and EFO (2× international stocks) cost about 0.5%/yr more**
  than we assumed.
- **Borrowing inside the funds costs more when interest rates are high.** At zero rates the funds pay about 0.5%
  over T-bills, at 2% rates about 0.8%, and at today's 4–5% about 1.0%. The old simulation used a flat 0.5%.
- **The funds lose a little extra on violent days.** In late 2008 the 2× S&P fund fell 6% short of its target over
  three months, and in March 2020 TQQQ fell 4% short. Our book barely held equity funds at those moments (about 4.5%
  in UPRO in Q4 2008), so it mostly escaped this.
- **EFO and TYD are tiny funds** (about $25M each). Before about 2016 they often didn't trade at all (EFO on 10% of
  days), and their recorded prices had errors. They trade cleanly now, but small funds like these do get closed:
  ProShares closed about 47 funds between 2014 and 2022, including UCD, the commodity fund we wanted. A closure
  pays you cash at fair value, but the leg is gone.
- **What this does to the R7-1 result:** the "safer than SPY" part holds under every assumption we tried: a better
  excess Sharpe (0.48–0.50 vs SPY's 0.41) and a smaller worst crash (−46% to −47% vs −55%). The "**+2 pp a year more
  than SPY**" part does not. It holds with the measured average costs (11.0–11.1% vs a 10.94% bar). It **fails**
  with pessimistic but plausible costs (10.8%), once we count the real trading costs of EFO/TYD (10.9%), and in about
  1 run in 20 of random tracking noise (10.9%). So the return edge is smaller than our uncertainty about fund costs.
  The paper trade stays as it is (we're not allowed to change it after the fact). Expect "SPY-like return at lower
  risk" rather than "SPY + 2%".
- **Recommendations** (proposals for a future, separately pre-registered test, not changes now): drop EFO and hold
  the international leg unlevered. Keep UPRO: SSO costs *more* per unit of leverage. Charge UGL its real ~2.2%. Use
  the measured cost model below in any future leveraged backtest.

## 1. Method

**Model.** For each fund, the daily residual is
`resid_t = r_fund − (m·r_underlying − (m − 1)·r_T-bill)`. Both legs are Yahoo total-return closes (longhist,
distributions reinvested on the ex-date). The model is cost-free, so the long-run average of −resid is the fund's
**total drag**: its fee, plus the financing spread on the borrowed (m − 1)×, minus m × the underlying ETF's own fee
(the fund tracks the index, while our model uses the ETF), plus true tracking error. **Implied spread over T-bills** =
(drag − net ER + m·ETF fee)/(m − 1). It is also shown over Fed funds (DFF) and over 3-month LIBOR (T-bill + FRED
TEDRATE).

**NAV vs market price.** Yahoo only has **market** closes; no free daily NAV history was fetched. So the residual
mixes NAV tracking with premium/discount and closing-time noise. Transient noise reverts, so the two are separated
statistically. Lag-1 autocorrelation of the residual is −0.4 to −0.5 in every fund, which is the signature of
noise. We report √(−cov₁) as the size of the transient premium/discount ("price-noise sd") and use weekly sums for
tracking error. A misprint that reverts the next day cancels in the drag.

**Data and windows.** Data runs from each fund's first bar to 2022-12-31. Calibration uses the prereg's 2010–2022
overlap. The 2023→today residuals were also measured (§3); that is a **data-quality check only**. No strategy is
run on 2023+, and no fund or underlying return level is reported for it. Assumed net ERs: UPRO 0.91, EFO 0.95,
TYD 1.08 (current net 1.06 incl. AFFE, [C]), TMF 1.00, UGL 0.95, SSO 0.89, QLD/TQQQ 0.95/0.90, UST/UBT/EZJ 0.95.
An ER error of ±0.1% moves the implied spread by ±0.1/(m − 1).

## 2. Tracking 2010–2022 (overlap with the prereg data check)

| Fund (m, vs) | Total drag %/yr | **R7-1 sim drag** | Spread over T-bill | over LIBOR | Daily TE | Weekly TE | Weekly corr | Price-noise sd |
|---|---|---|---|---|---|---|---|---|
| **UPRO** (3, SPY) | **1.91** | 1.91 | 0.64 | 0.38 | 2.8% | 1.2% | 1.000 | 0.12% |
| **EFO** (2, EFA) | 0.67 raw / **2.29 ex-2014-15** | 1.78 | 0.38 / 1.98 | 0.12 | 25.2% | 17.2% | 0.900 | 0.99% |
| **TYD** (3, IEF) | 0.46 (floored 1.08) | 2.08 | −0.08 | −0.35 | 11.5% | 7.2% | 0.931 | 0.37% |
| **TMF** (3, TLT) | **1.38** | 2.04 | 0.42 | 0.15 | 3.2% | 1.6% | 0.999 | 0.15% |
| **UGL** (2, GLD) | **2.21** | 1.69 | 2.06 | 1.80 | 2.7% | 2.1% | 0.998 | 0.10% |
| SSO (2, SPY) | 1.30 | | 0.60 | 0.33 | 1.5% | 0.8% | 1.000 | 0.07% |
| QLD (2, QQQ) | 1.32 | | 0.77 | 0.51 | 1.7% | 0.6% | 1.000 | 0.08% |
| TQQQ (3, QQQ) | 2.30 | | 1.00 | 0.74 | 3.2% | 2.1% | 0.999 | 0.13% |
| UST (2, IEF) | 0.68 | | 0.03 | −0.24 | 3.1% | 1.3% | 0.995 | 0.13% |
| UBT (2, TLT) | 0.71 | | 0.06 | −0.21 | 5.4% | 2.3% | 0.997 | 0.24% |
| EZJ (2, EWJ) | 1.92 | | 1.97 | 1.71 | 12.2% | 5.8% | 0.985 | 0.50% |

What these numbers say:

- **UPRO is modeled correctly.** Its drag matches the simulation to 0.01 pp.
- **TMF is cheaper than modeled** by 0.66 pp/yr.
- **UGL is 0.52 pp/yr dearer.** Its benchmark is the *Bloomberg Gold Subindex* (COMEX futures), not spot gold
  (ProShares page [A]). Futures roll plus gold-swap pricing cost ≈ 2% over T-bills on the borrowed leg, every year
  (0.4–6.2%).
- **The bond funds (UST/UBT/TYD) pay ≈ 0 over T-bills.** Treasury financing (repo/futures) is cheap. TMF's 0.42
  is partly duration mismatch: its index is longer than TLT (the regression beta on r_u is > 3).
- **EFO's raw 2010–22 drag is not usable.** 2014 = −11.6% and 2015 = −5.4% are economically impossible years. The
  cause is the erroneous Yahoo prints the prereg amendment found, which straddle year-ends. In clean years its drag
  is 2.3%, and 2.5% in 2023+.
- **TYD's measured drag is below its own fee.** That points to a print or benchmark problem, so the study floors it
  at the fee.

**Financing spread over T-bills by year (%):**

| Year | T-bill | UPRO | SSO | QLD | TQQQ | TMF | UGL | EFO | TYD |
|---|---|---|---|---|---|---|---|---|---|
| 2007 | 4.4 | | 1.32 | 1.37 | | | | | |
| **2008** | 1.4 | | **7.10** | **5.78** | | | | | |
| 2010–15 avg | ≈0.1 | 0.54 | 0.47 | 0.67 | 0.70 | 0.52 | 1.68 | (bad prints) | −0.04 |
| 2016–17 | 0.3–1.0 | 0.53 | 0.61 | 0.74 | 0.67 | 0.18 | 1.54 | 1.33 | −0.54 |
| 2018–19 | 2.0 | 0.78 | 0.85 | 0.80 | 0.97 | 0.20 | 1.70 | 2.31 | −0.54 |
| 2020 | 0.4 | 0.89 | 0.54 | 1.07 | 2.78 | 0.32 | 6.18 | 2.94 | 0.57 |
| 2021–22 | 0.05–2.1 | 0.79 | 0.74 | 0.95 | 1.38 | 0.57 | 2.03 | 2.35 | 0.03 |
| *2023→2026-10 (data check)* | 4–5 | *1.02* | *0.99* | *1.03* | *1.24* | *1.18* | *2.33* | *2.25* | *0.58* |

Three conclusions follow from the table:

1. **The spread rises with the rate level:** ≈ 0.5 at 0%, ≈ 0.8 at 2%, ≈ 1.0 at 4–5% for the S&P funds. That is a
   slope of roughly 0.1 × the T-bill rate. Monthly regressions can't resolve it (t < 1.2), but the year-level
   pattern repeats across UPRO, SSO, QLD, TQQQ and TMF, and the 2023+ check confirms it.
2. **The 2008 blow-out (SSO 7.1%) is not a financing effect.** TED averaged only 1.55% that year. Almost all of it
   came in Oct–Dec 2008 (§4), so it is a crash effect.
3. **The reference rate matters little after 2009.** Fed funds − T-bill averaged ≈ 0 (2010–22), and TED averaged
   0.26%. Pre-2009 it mattered more: TED was 0.3–0.6% through the 1990s, 0.94% in 2007 and 1.55% in 2008.

## 3. Crash days and the volatility cost

**Monthly residual on Σ r_u² (2010–22).** The equity funds lose more in high-variance months: UPRO slope −0.17
(t −5.0), SSO −0.07 (t −3.4), QLD −0.15 (t −7.1), TQQQ −0.70 (t −15.7, R² 0.62). SSO/QLD's slope since 2006,
*including* 2008, is −0.26 (t −12). The mechanism is the daily rebalance: after a move of r the fund must trade
m(m − 1)·r of exposure into the close, and it pays impact on that trade. The bond and gold funds show no such
effect (|t| ≤ 2.1, wrong sign). The rate term is insignificant in every fund.

**Episodes (cumulative residual = fund return minus cost-free model):**

| Fund | 2008-09-15 → 12-31 | 2020-02-19 → 04-30 | 2022-01-03 → 10-12 |
|---|---|---|---|
| UPRO | (not listed) | −1.03% (worst day −2.1%, 03-16) | −1.65% |
| SSO | **−5.96%** (worst −4.9%, 2008-10-14) | −0.28% | −1.07% |
| QLD | **−4.94%** | −0.50% | −1.01% |
| TQQQ | | **−4.15%** (worst −6.5%, 2020-03-17) | −2.61% |
| TMF | | −1.32% (−2.7%, 03-16) | −0.94% |
| UGL | −0.75% | +0.05% (daily TE 12.6%: futures/EFP dislocation) | −1.49% |
| EFO | | +2.59% (TE 22%: stale prints) | −1.69% |
| TYD | | −0.31% | −0.26% |
| UBT | | −0.55% (single days −5.9%/+8.8%) | +0.30% |

The 2022 rate shock did not hurt tracking: the drag ran at the normal annual rate. Crashes hurt the *equity*
funds. The R7-1 book held only **4.5% UPRO, 0% EFO** on average in 2008-Q4, and **7.1% UPRO** in Feb–Apr 2020,
because the 63-day vol target and the trend sleeves had already de-levered. So the crash cost lands mostly on
capital the book wasn't holding.

## 4. Thin funds: liquidity, premium/discount, prints

| Fund | Median $ volume/day (yearly medians, 2009–22) | Zero-volume days | Stale closes | Price-noise sd 2010–22 → 2023+ | Issuer 30-day median spread (2026-10-30) | AUM |
|---|---|---|---|---|---|---|
| EFO | **$69k** | **10.1%** (0% now) | 10.5% | 0.99% → 0.21% | 0.17% [A] | ≈ $25M [A] |
| TYD | **$166k** | 4.4% | 4.6% | 0.37% → 0.09% | n/a (≈ 4 bp avg, ETF Central [C]) | ≈ $26M [C] |
| EZJ | $91k | 6.2% | 2.4% | 0.50% → 0.25% | | ≈ $11M |
| UGL | $7.1M | 0 | 0.4% | 0.10% → 0.09% | 0.02% [A] | ≈ $620M [A] |
| TMF | $7.3M (2022: $57M) | 0 | 0.4% | 0.15% → 0.12% | | |
| UPRO / SSO | $176M / $280M | 0 | 0.4% | 0.12% / 0.07% | | ≈ $5B |

The Abdi-Ranaldo high-low estimator came out at 0.2–1.4% even for UPRO. It is biased upward for 2–3× volatility
funds, so it is used only as the *historical-era* half-spread charge for EFO/TYD (11 / 18 bp on top of the
engine's 10 bp). On EFO's 2026 median, the charge would be ≈ 0.

**Before ≈ 2016, the EFO/TYD prints were unusable for backtesting.** That confirms the prereg amendment. Since 2023
they track cleanly: weekly correlation 0.997/0.998, daily TE 4.7%/2.2%. One premium/discount example: on
2026-10-30 EFO's market price was +0.24% over NAV and UGL's −0.35% under (issuer pages).

## 5. Fund-history risk: splits, closures, benchmark changes

| Fund | Splits (Yahoo events, [B]) | Notes |
|---|---|---|
| UPRO | 3:1 2011-02, 2:1 2013-06, 2:1 2015-05, 3:1 2018-05, 2:1 2022-01 | forward splits only (it rose) |
| TMF | 4:1 2016-08-25; **1:10 reverse 2023-12-04** | the reverse split followed the 2020–23 long-bond collapse, which at 3× cut TMF's price to a few dollars |
| TYD | 2:1 2013-04 | |
| EFO, EZJ | "3:1" 2018-05-24 (direction not verified; ProShares ran forward and reverse splits that day) | |
| UGL | 4:1 2025-06-13 | |
| SSO / TQQQ | 4 / 8 forward splits | |

- **Closures (base rate).**
  - ProShares closed 17 funds in 2014; 9 in 2016, including **UCD** (our DBC leg) and UXJ (Ultra MSCI Pacific
    ex-Japan, EFO's closest sibling), last trade 2016-08-25; 13 in 2017, including UMX (Ultra MSCI Mexico); and 8
    in 2022.
  - Direxion closed 5 in 2014; 3 in 2015, including **SYTL (2× 7-10Y Treasury bull, TYD's sibling)**; 3 in 2021;
    and 7 in 2022.
  - The victims are sub-$25–50M funds. EFO, TYD and EZJ sit in that bucket; UPRO, TMF and UGL don't.
  - Liquidation returns NAV in cash. The risks are a forced, taxable exit and the leg reverting to unlevered. A
    loss of capital is not the risk.
- **Reverse splits** do not change value. They are a symptom of a fund that has lost most of its price (TMF 2023).
  The vector engine sees split-adjusted prices, and live share counts change overnight. The reconciler must treat
  a split day as a corporate action, not a mismatch (check the executor; not touched here).
- **Benchmark changes.** UGL is futures-based (above). TMF's and TYD's 2009 drags are huge (13% / 10% annualized,
  Apr–Dec 2009), consistent with an early-life index that differed from TLT/IEF. The calibration therefore starts
  in 2010. The exact index history is unverified [C].

## 6. What the R7-1 synthetic pre-inception series gets wrong

1. **Cost level per fund.** UGL is too cheap by 0.5, EFO too cheap by 0.5, TMF too dear by 0.7, TYD too dear by
   ≈ 1 (weak data), and UPRO is right.
2. **A flat 0.50% spread.** The real spread scales with rates. The 1993–2008 synthetic span had T-bills at 1–6%, so
   the S&P legs were under-charged by ≈ 0.3–0.5 pp per unit borrowed (UPRO borrows 2 units).
3. **The wrong reference rate.** Swaps priced off LIBOR / Fed funds, not T-bills. TED adds 0.3–0.6% in the 1990s
   and 1.55% in 2008.
4. **No crash cost.** The equity funds lose ≈ 0.17·r² a day (UPRO), and the GFC cost SSO about 6% in a quarter.
5. **No tracking noise or premium/discount.** Real daily TE is 1.5–3% (liquid funds) and 11–25% (EFO/TYD before
   2016).
6. **Thin funds trade at the engine's 10 bp.** Historically EFO/TYD needed ≈ 20–30 bp.
7. **The funds didn't exist before 2009.** Launch/closure risk is invisible, and the underlying proxies (VGTSX with
   EM for EFA; VFITX at a shorter duration for IEF) carry through m×.

## 7. Impact on R7-1 (re-runs, `kind="robustness"`, 10 bps)

The variants change only the *synthetic* fund series (actual UPRO/TMF/UGL bars are kept after inception; EFO/TYD
are synthetic throughout, per the prereg). Core weights are unchanged. The base re-run reproduces the logged
R7-1 values exactly (PRE_DEV 11.12% / 0.4941 / −45.97%; DEV 12.71% / 0.6604 / −29.13%).

- **level:** financing at T-bill + TED (LIBOR), plus a per-fund constant so the 2010–22 average equals the
  measured drag (EFO ex-2014-15, TYD floored at its fee).
- **crash:** level, but part of the drag moves to big-move days (k·r_u², UPRO k = 0.17, EFO 0.11) at the same
  average.
- **gfc:** crash, plus the real 2008: UPRO 2006-06 → 2009-06 built from the *actual* SSO
  (1.5·r_SSO − 0.5·r_T-bill).
- **worst:** gfc, plus a spread rising 0.10 × the T-bill rate, with the constant set so the average is
  max(measured, prereg) per fund and never below the fund's fee.
- **+illiq** (not logged): post-hoc charge of the historical EFO/TYD half-spread (11 / 18 bp) on their trades.
- **noise** (not logged): gfc plus 21-day block-bootstrapped measured residuals (bad prints clipped), 20 seeds.

**PRE_DEV 1993-01-29 → 2015-12-31.** Bars: CAGR ≥ 10.94%, excess Sharpe ≥ 0.407, max DD no worse than −55.2%.

| Variant | CAGR | Bar 1 | Excess Sharpe | Max DD | Worst day |
|---|---|---|---|---|---|
| base (R7-1 as logged) | 11.12% | ✅ +0.18 pp | 0.494 | −46.0% | −9.8% |
| level | 11.04% | ✅ +0.10 | 0.491 | −45.9% | −9.8% |
| crash | 11.08% | ✅ +0.14 | 0.492 | −45.9% | −9.8% |
| gfc | 11.12% | ✅ +0.18 | 0.494 | −45.9% | −10.0% |
| **worst** | **10.76%** | ❌ −0.18 | 0.478 | −46.6% | −10.0% |
| crash + illiq | 10.89% | ❌ −0.05 | n/a | n/a | n/a |
| worst + illiq | 10.57% | ❌ −0.37 | n/a | n/a | n/a |
| noise p05 / p50 / p95 | 10.89 / 11.03 / 11.16% | ❌ at p05 | 0.483 / 0.490 / 0.496 | −46.6 / −45.9 / −45.6% | |

**DEV 2016-01-04 → 2022-12-30** (report only; SPY 11.59%, excess Sharpe 0.613, DD −33.7%):

| Variant | Result |
|---|---|
| base | 12.71% / 0.660 / −29.1% |
| level, crash, gfc | 12.75–12.77% |
| worst | 12.70% |
| +illiq | 12.52–12.59% |
| noise p05–p95 | 12.57–12.97% |

DEV barely moves, because only EFO/TYD are synthetic in DEV.

**Reading.**

- **Bars 2 and 3 (risk-adjusted) are robust** to every measured-cost assumption: an excess Sharpe ≥ 0.478 vs 0.407,
  and DD ≤ −46.6% vs −55.2%.
- **Bar 1 (CAGR ≥ SPY + 2 pp) is not robust.** Its 0.18 pp margin is about the size of the cost uncertainty. It
  fails under the worst-of combination, under the historical EFO/TYD trading cost, and at the 5th percentile of
  tracking noise.
- The rule was not changed and the verdict stays as logged. This study adds evidence for the audit's **grade C**:
  forward paper is the arbiter, and the realistic expectation is "about SPY's return or a bit more, with a smaller
  worst drawdown".
- For the G3 shadow test, the expected per-fund drag at current rates is UPRO ≈ 2.7, TMF ≈ 2.9, UGL ≈ 2.5,
  EFO ≈ 2.5 and TYD ≈ 1.8 %/yr (2023+ check). Live tracking beyond about ±1 pp/yr of these is a real discrepancy.

## 8. Proposals (pre-registered ideas only; nothing here is run or deployed)

Each proposal needs its own prereg from `research/prereg/TEMPLATE.md` before any run. Each would count as new trials
against the R7-1 family, judged on PRE_DEV (bars as in R7-1) with forward paper as the arbiter. Paper slot 5 is
unchanged (`config/paper_slots.yml` not touched).

- **P1. Drop EFO** and hold EFA at 1× (`FUNDS` without "EFA"). Why: about $25M AUM in the closure bucket (UXJ, its
  sibling, closed in 2016); 10% zero-volume days historically; drag 2.3–2.5% vs a simulated 1.78%. Expected
  effect: slightly lower feasible gross. EFA is ≈ 10–15% of the core's risk, so f rises on the other legs. Bars
  unchanged.
- **P2. Keep UPRO; SSO is not a better substitute.** Per unit of *borrowed* exposure, UPRO costs 1.91/2 =
  0.95%/yr and SSO 1.30/1 = 1.30%/yr. UPRO's crash slope per m(m − 1) is also smaller (0.03 vs 0.04–0.13). SSO also
  needs 1.5× the capital per unit of exposure, which tightens the feasibility cap. Use SSO only as the automatic
  fallback if UPRO is ever unavailable (2× at the same exposure). The cost of being wrong is small (≈ 0.3 pp/yr on
  the levered SPY part).
- **P3. TYD contingency.** Keep TYD; its 2023+ tracking is clean. Pre-register the fallback "fund
  unavailable/closed → leg at 1× IEF", which `growth_weights(available=...)` already supports, and a monthly AUM
  check. Don't substitute UST: it is 2× and smaller (≈ $16M).
- **P4. Measured cost model for any future leveraged backtest:** financing at T-bill + TED (pre-2022) +
  0.10 × T-bill; per-fund constant so the 2010–22 drag matches (UPRO 1.9, TMF 1.4, UGL 2.2, EFO 2.3, TYD ≥ 1.1);
  crash term 0.17·r² on 3× equity funds; and UPRO 2006–09 from the actual SSO. Implemented as the `worst` variant
  here (`variant_kw`).
- **P5. UGL stays** (no liquid 2× spot-gold alternative). Treat its futures-based benchmark as a known ≈ 0.5 pp/yr
  shortfall vs 2 × GLD.

## 9. Limitations

- There is no NAV history: premium/discount is inferred from market closes, not measured.
- Net ERs over each fund's life are approximated by today's values.
- TYD's fee is grade C, and its index history is unverified.
- The crash slope rests mostly on SSO/QLD/TQQQ. UPRO's own slope is smaller.
- The 0.10 × T-bill rate slope is a year-level reading, not a significant regression coefficient.
- Episode costs are on market prices: some of the 2020-03 residuals are close-timing noise that reverted, but the
  episode sums net that out.

Sources:

- ProShares [EFO](https://www.proshares.com/our-etfs/leveraged-and-inverse/efo) and
  [UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl) pages (2026-11-01).
- RESEARCH.md → Leveraged ETFs (fees, UCD 424B3).
- ProShares closures: [etf.com (13 funds, 2017)](https://www.etf.com/sections/daily-etf-watch/etf-watch-13-proshares-funds-close),
  [ETF Trends (17 funds, 2014)](https://www.etftrends.com/2014/12/proshares-to-shutter-17-inverse-leveraged-etfs/),
  [BusinessWire (2022)](https://www.businesswire.com/news/home/20220311005115/en/ProShares-Announces-Changes-to-ETF-Lineup).
- Direxion closures: [etf.com](https://www.etf.com/sections/daily-etf-watch/daily-etf-watch-3-direxion-funds-close),
  [Direxion seven closures](https://www.direxion.com/press-release/direxion-closing-seven-etfs/).
- TYD fee and AUM (secondary, [C]): [Yahoo TYD](https://finance.yahoo.com/quote/TYD),
  [ETF Central](https://www.etfcentral.com/fund/TYD).
- Splits: Yahoo chart API events (2026-11-01).
- Rates: FRED DTB3, DFF, TEDRATE.
