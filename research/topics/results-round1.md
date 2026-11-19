# Results: round 1 (strategy library A1-C1, validation toolkit, OSAP pre-2016 check, E1 LightGBM)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** A1 C; nothing beats SPY after SPA
> **Related slots:** slot1 B1, slot3 A1
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → Strategy library, Validation toolkit, Pre-2016 signal check, E1 LightGBM.

### E1 LightGBM ranker vs equal-weight composite (EXPLORATION, DEV only, run 2026-10-31)

Pre-registration: `research/prereg/explore_e1_lgbm.md`, committed before any model was trained.
Code: `ml/features.py`, `ml/ranker.py`, `strategies/ml.py`; runner `scripts/run_e1_lgbm.py`.
**Exploration track: not deployable whatever the result.**

**Setup:** the same top-500 PIT universe and delisting haircut as A1–A3. 25 month-end features: 16
fundamental (5 `stock_inputs` signals, plus ROA, CFO/assets, leverage, asset growth, revenue growth,
B/M, E/P, S/P, CFO/P, R&D/mcap, log mcap) and 9 price (vol-scaled 12-1, 6-1, 52w-high, 1-month return,
60d vol, 252d beta, 60d idio vol, MAX, log dollar volume), as per-era winsorized percentile ranks.
Target = per-era rank of the next month's return. LightGBM (500 trees, lr 0.01, depth 5, fixed), 5 seeds
× 3 training windows (expanding / 24 / 12 eras), 50% neutralization of the top-5 riskiest features
(computed on training eras only). Annual retrain at each December, 2017–2021, with purge plus a 1-month
embargo (the first model trains on 2016-03 → 2017-10, about 10k rows; the last on about 34k rows). Baseline
= equal-weight composite of the same 25 features, with signs fixed in advance. Both portfolios: top-50
long-only, buffer 50/100, 10% cap, a fresh start at 2017-12-29, evaluated 2017-12-29 → 2022-12-30.

**Per-era Spearman IC, 60 test eras (Dec 2017 → Nov 2022):**

| Score | Mean IC | Std | t-stat | Hit rate |
|---|---|---|---|---|
| `lgbm_ranker` (neutralized, traded) | −0.0005 | 0.143 | −0.03 | 53% |
| ensemble before neutralization (diagnostic) | −0.0099 | 0.166 | −0.46 | 47% |
| `ml_feature_composite` | +0.0311 | 0.203 | +1.19 | 50% |
| model − composite (paired) | −0.0317 | 0.306 | **−0.80** | 50% |

| IC by year (mean) | Dec 2017 (1 era) | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|
| model | +0.185 | −0.003 | +0.021 | +0.010 | −0.036 | −0.012 |
| composite | −0.092 | +0.007 | −0.022 | −0.109 | +0.144 | +0.156 |

**Portfolios vs SPY (same window, SPY: 9.1% CAGR, Sharpe 0.52, max DD −33.8%):**

| Trial | Cost | CAGR | Sharpe | Vol | Max DD | Beta | Alpha | Turnover/yr | PSR | PSR excess vs SPY | DSR (N=46, all rows) | DSR (N=6, E1 rows) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `lgbm_ranker` | 5 bps | 5.6% | 0.33 | 28.9% | −45.0% | 1.23 | −3.9% | 8.5 | 0.77 | 0.41 | 0.00 | 0.73 |
| `lgbm_ranker` | 10 bps | 5.1% | 0.32 | 28.9% | −45.1% | 1.23 | −4.3% | 8.5 | 0.76 | 0.39 | 0.00 | 0.72 |
| `lgbm_ranker` | 20 bps | 4.3% | 0.29 | 28.9% | −45.4% | 1.23 | −5.0% | 8.5 | 0.74 | 0.34 | 0.00 | 0.70 |
| `ml_feature_composite` | 5 bps | 6.2% | 0.40 | 19.7% | −37.1% | 0.85 | −1.4% | 4.9 | 0.81 | 0.21 | 0.00 | 0.78 |
| `ml_feature_composite` | 10 bps | 5.9% | 0.39 | 19.7% | −37.1% | 0.85 | −1.7% | 4.9 | 0.81 | 0.19 | 0.00 | 0.77 |
| `ml_feature_composite` | 20 bps | 5.4% | 0.37 | 19.7% | −37.1% | 0.85 | −2.1% | 4.9 | 0.79 | 0.16 | 0.00 | 0.75 |

Per-year return at 5 bps (strategy / SPY), model then composite: 2018 −7.4 / −5.3 and −1.7; 2019 +38.7 /
+31.1 and +15.8; 2020 +32.4 / +18.5 and +2.1; 2021 +10.0 / +28.6 and +26.0; 2022 −29.9 / −18.2 and −8.0.
The house DSR (N = all 46 rows) is 0.00 for everything. The registry's Sharpe variance is dominated by
the intraday failures (annual Sharpe −6 to +0.8), so the expected-max benchmark SR₀ is about 4.3 annualized.
The E1-only DSR is shown for context only.

**Feature importance** (mean normalized gain over 75 models): insider 0.115, beta_252d 0.066, high_52w
0.062, ret_1m 0.053, mom_12_1_vs 0.049, revenue_growth 0.046, earnings_yield 0.044, mom_6_1 0.042,
book_to_market 0.040, … log_dollar_volume 0.019 lowest. Insider importance rises from 0.06 (2018) to
0.15 (2022). The insider feature is mostly zeros, so the gain probably comes from splitting off rare
buyers. Features neutralized as "riskiest" changed every year: value/yield features (E/P, CFO/P, B/M)
appeared in all 5 years, beta in 3.

**Verdict (pre-registered rule): ❌ the model does NOT beat the composite.** The paired IC t-stat is
−0.80 (needs ≥ +2.0), and its 10 bps Sharpe of 0.32 is below the composite's 0.39. Neither beats SPY:
both Sharpes are below SPY's 0.52, both alphas are negative, and PSR excess is 0.16–0.41. The model's
portfolio is a high-beta (1.23), high-turnover (8.5×) tilt that won 2019–20 and lost 2021–22. Its IC is
about 0 every year, so the return pattern is mostly market beta plus a growth/momentum tilt, not
selection skill. This matches the prior (RESEARCH.md → Stock-selection signals): on large caps,
gradient boosting over rank composites adds little or nothing net of costs. The composite's +0.03 IC is
also insignificant and came from 2021–22 (value rebound) after a −0.11 2020.

**Limitations:** short history (Alpaca bars from 2016-01, so 12-month features are NaN in the first
model's training and the 2018 model saw only about 20 eras); 60 test eras (IC standard error about
0.02–0.03); one fixed hyperparameter set (by design); SIC and the exchange/common-stock status are
today's; market cap uses the latest filed share count × raw close (a split between the filing and
the date distorts it briefly); SUE keyed to the 10-Q date, not the 8-K. **No follow-up variant is
planned on DEV.** A different ML idea would be a new pre-registered trial.

**Compute:** 75 LightGBM fits (5 retrains × 15) in 257 s on this Mac (4 threads); the whole
run took 289 s. macOS needs `brew install libomp` for LightGBM.

### Strategy library, pre-registered trials A1–C1 (DEV only, run 2026-10-31)

*✎ 2026-11-01 P9 data-fix rerun of A1 (identical spec, `dq1` panels): Sharpe 0.5895 → 0.5927 (v1) and 0.5965 → 0.5985
(v2), mostly from the YUM/YUMC 2016 spin-off fix. SPY on the same data: 0.686 → 0.680. Still below SPY; grade
unchanged (C) → [data_fixes_2026-11](../results/data_fixes_2026-11.md).*
*✎ 2026-11-01 P9 follow-up (identical specs, SPY's 2 confirmed March-2020 late-print closes replaced via `fix_bars`; BIL
clean): B1 0.7952 → 0.7895 (10 / 20 bps 0.785 → 0.779 / 0.765 → 0.759), max DD −19.9% → −19.7%, SPY on the same days
0.722 → 0.716, so B1 − SPY +0.073 → +0.074 (+0.077 if all 7 flagged days take the official close). B2 identical; A2
0.580 → 0.581, A3 0.5905 → 0.5854, C1 0.528 → 0.522. No verdict or grade changed. On `dq1`, C1's base selection rule
would pick A1 over A3 (0.5927 vs 0.5854), which doesn't matter because neither beats SPY →
[data_fixes_followup_2026-11](../results/data_fixes_followup_2026-11.md).*

Six trials were fixed before any result was seen: A1 `quality_core`, A2 `quality_plus`, A3
`quality_plus_mom`, B1 `spy_voltarget`, B2 `spy_trend_vol`, C1 `best_A_voltarget`. Code:
`strategies/library.py`, inputs `data/stock_inputs.py`, runner `scripts/run_strategy_library.py`.

**Setup (A, C):** point-in-time monthly top-500 universe, monthly decisions, long-only, 50 names
equal weight, buffer (enter in the top 50, exit only outside the top 100), 10% cap, 5 bps.
Composite = mean of percentile ranks (winsorized 1/99 per date), ≥ 2 signals. Fundamentals by
filing date + 1 day. Financials (SIC 6000–6999, today's SIC) get no GP/accruals, so A1 holds
almost no financials. SUE uses quarterly net income keyed to the 10-Q/10-K filing date, not the
8-K date (that would need each company's filing index). **Delisting haircut:** −30% on the exit
when a held name stops trading with a last raw close < $5, a "Q" ticker, or a known bankruptcy
(9 instruments in DEV: AKS, FTR, GPOR, JCP, OAS, OCGN(old), QEP, VAL, WLL(2020)). Other delistings
exit at the last close. **B:** SPY with the rest in BIL, σ_target = **16% fixed up front**
(not estimated from DEV), exposure traded only when it moves > 0.10. **C1** = the best A by DEV
Sharpe (a selection step): A3 at 0.590 vs A1 at 0.590 and A2 at 0.580, a coin flip. It is scaled
by the B1 rule on the sleeve's own 20-day vol.

| Trial | Window | CAGR | Sharpe | Vol | Max DD | Beta | Alpha | Turnover/yr | Costs ($100k) | SPY same window (CAGR / Sharpe / DD) | PSR | PSR excess vs SPY | DSR, N=16 all rows | DSR, family N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 `quality_core` | 2016-03-31 → 2022-12 | 11.2% | 0.59 | 22.1% | −38.8% | 1.09 | −0.8% | 2.0 | 1,160 | 11.6% / 0.68 / −33.8% | 0.93 | 0.53 | 0.86 | 0.92 (A, N=5) |
| A2 `quality_plus` | 2016-03-31 → 2022-12 | 10.1% | 0.58 | 20.0% | −36.9% | 1.00 | −1.1% | 4.8 | 2,343 | 11.6% / 0.68 / −33.8% | 0.93 | 0.35 | 0.86 | 0.92 |
| A3 `quality_plus_mom` | 2016-03-31 → 2022-12 | 10.4% | 0.59 | 20.2% | −34.3% | 0.97 | −0.5% | 4.4 | 2,087 | 11.6% / 0.68 / −33.8% | 0.93 | 0.40 | 0.86 | 0.92 |
| B1 `spy_voltarget` | 2016-02-02 → 2022-12 | 10.2% | **0.80** | 13.3% | −19.9% | 0.67 | +1.6% | 2.7 | 1,490 | 12.4% / 0.72 / −33.8% | 0.98 | 0.17 | 0.949 | 0.97 (B, N=4) |
| B2 `spy_trend_vol` | 2016-12-30 → 2022-12 | 6.9% | 0.70 | 10.4% | −14.8% | 0.35 | +2.9% | 5.3 | 2,093 | 11.1% / 0.64 / −33.8% | 0.95 | 0.20 | 0.90 | 0.94 |
| C1 `best_A_voltarget` (A3) | 2016-03-31 → 2022-12 | 6.9% | 0.53 | 14.8% | −20.1% | 0.65 | −0.4% | 7.1 | 3,157 | 11.6% / 0.68 / −33.8% | 0.91 | 0.12 | 0.83 | 0.90 |
| *stress* B1 @ 10 bps | | 10.0% | 0.79 | | −20.0% | | | | 2,964 | 12.4% / 0.72 | 0.98 | 0.16 | 0.95 | |
| *stress* B1 @ 20 bps | | 9.7% | 0.76 | | −20.1% | | | | 5,864 | 12.4% / 0.72 | 0.98 | 0.14 | 0.94 | |
| *stress* B2 @ 10 bps | | 6.7% | 0.67 | | −15.1% | | | | 4,149 | 11.1% / 0.64 | 0.95 | 0.19 | 0.89 | |
| *stress* B2 @ 20 bps | | 6.1% | 0.62 | | −15.6% | | | | 8,151 | 11.1% / 0.64 | 0.93 | 0.17 | 0.87 | |

Per-year return, strategy / SPY:

| Trial | 2016 (partial) | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| A1 | +4.2 / +11.1 | +23.8 / +21.7 | +4.2 / −5.0 | +31.1 / +31.1 | +22.1 / +18.5 | +24.2 / +28.6 | −23.6 / −18.2 |
| A2 | +7.9 / +11.1 | +19.7 / +21.7 | −3.9 / −5.0 | +22.1 / +31.1 | +10.0 / +18.5 | +30.9 / +28.6 | −12.5 / −18.2 |
| A3 | +7.9 / +11.1 | +16.2 / +21.7 | −5.0 / −5.0 | +19.0 / +31.1 | +18.4 / +18.5 | +26.7 / +28.6 | −8.5 / −18.2 |
| B1 | +16.5 / +18.6 | +21.7 / +21.7 | −6.5 / −5.0 | +25.7 / +31.1 | +10.1 / +18.5 | +26.3 / +28.6 | −15.7 / −18.2 |
| B2 | — | +19.7 / +20.9 | −4.6 / −5.0 | +12.7 / +31.1 | +9.9 / +18.5 | +22.6 / +28.6 | −13.8 / −18.2 |
| C1 | +5.0 / +11.1 | +16.3 / +21.7 | −6.1 / −5.0 | +14.9 / +31.1 | +8.8 / +18.5 | +21.7 / +28.6 | −9.8 / −18.2 |

Sub-periods, top 2 by Sharpe (CAGR / Sharpe / max DD vs SPY's): **B1** 2017–19 12.5% / 1.10 /
−17.0% vs 14.7% / 1.14 / −19.3%; 2020–22 5.1% / 0.40 / −19.9% vs 7.3% / 0.41 / −33.8%. **B2**
2017–19 8.8% / 0.92 / −14.5%; 2020–22 4.8% / 0.48 / −14.8%. In both halves B1's Sharpe is about
equal to SPY's. Its whole-period edge comes from cutting the 2020 and 2022 drawdowns.

**Registry:** 16 rows. 3 smoke rows, 6 trials, 3 bug-fix reruns (B1, B2, C1 after the BIL repair
below, with identical results), and 4 stress rows. The DSR with N = all rows is deliberately
conservative. Note that DSR tests "Sharpe > the best of N unskilled trials", **not "beats SPY"**.

**Bugs found and fixed before or during the runs (inputs only; the engine is unchanged):**
1. Net issuance: when the post-split share count was dated a few days *before* the price
   ex-date, GOOGL's 2022 20:1 split read as a 20× issuance. Now the split candidate that best
   explains the share change is chosen from the exact and ±30-day windows, never past the
   decision date.
2. XBRL unit errors in share counts (EIX, PSA, AJG ~10⁶×; WTW, RMD ~10³×). |log change| > ln 10 is
   now dropped.
3. **BIL:** Alpaca's `adjustment=all` bars leave BIL's 1-for-2 reverse split (2017-11-30)
   unadjusted, a +100% day. `repair_unadjusted_splits()` fixes it. It didn't affect results: every
   BIL-using sleeve was 100% SPY that day, since 2017 vol was about 7%.
4. Six delisted names had no CIK (CBS, VIAC, VIAB, DISCK, LBRDK, pre-merger RTX). They were
   mapped by hand and verified against EDGAR entity names. 23 instruments remain unmapped
   (mostly foreign filers, SPAC remnants, and failed banks).

**Takeaway (honest):**
- **None of the six beats SPY with statistical confidence.** PSR of excess-over-SPY returns is
  0.12–0.53 everywhere.
- The quality composites (A1–A3) had a *lower* Sharpe than SPY (0.58–0.59 vs 0.68) and slightly
  negative alpha. Adding insider, SUE, 52-week-high, and momentum signals didn't help (A1 ≈ A3),
  consistent with the "≈ 4–20 bps/month after decay" prior above. A1 did beat SPY in 2017–19
  (Sharpe 1.26 vs 1.14), then lost it in 2020–22. That is one regime, not evidence.
- B1 (SPY vol targeting at 16%) is the only result consistent with the literature: Sharpe +0.07
  over SPY, max drawdown −20% vs −34%, about 2 points/yr less CAGR. It survives 20 bps
  (Sharpe 0.76 > 0.72). Its DSR is 0.949 with N = 16, just under the 0.95 bar.
- B2's extra trend filter cut the drawdown further but gave up too much in 2019–2020, and at
  20 bps its Sharpe drops to SPY's.
- C1: vol-scaling the stock sleeve cut the drawdown but also the Sharpe (0.53). It kept only
  +8.8% of A3's +18.4% in 2020 by de-risking after the crash.
- **Final candidate (DEV evidence only): B1 alone, 100% weight.** See ISSUES.md for the reasoning.
  It doesn't beat SPY's CAGR. The goal it addresses is risk-adjusted. Read the holdout result as
  roughly a coin flip on "Sharpe above SPY's".

**Takeaways:** a plain trend filter cuts losses in crashes but gives up a lot of return
in a strong bull decade. Its whipsaws (selling, then rebuying higher) cost more than the
crashes it dodged. It's a risk reducer, not a market beater, on its own. Next we'll test
it as a *timing filter on top of* stock selection (S1), not as a standalone strategy.

### Validation toolkit on the round-1 registry (run 2026-10-31)

Tools: `backtest/validation.py`, runner `scripts/validation_round1.py`. DEV only; nothing touches the
holdout. To get daily return series, A1–A3, B1, B2 and C1 were **re-run once with identical specs**
(same code path, Sharpe reproduced to 4 decimals) and logged as `kind="rerun"`. Re-runs of an
identical spec are not new trials, so `trial_stats()` excludes them from N (ISSUES.md Decisions).
Registry after the re-runs: **N = 64 trials** (70 rows − 6 reruns), per-period Sharpe variance 4.6e-3 from the 23 daily-return strategy rows.

**1. Hansen SPA / White Reality Check vs SPY** (stationary bootstrap, B = 5,000, Politis-White
block length, common window 2016-12-30 → 2022-12-30, 1,510 days):

| Set | Mode | Best | p(SPA_c) | p(SPA) lower / upper | p(RC) |
|---|---|---|---|---|---|
| B family (B1, B2) | excess (r − SPY) | B1 | **1.000** | 1.000 / 1.000 | 0.93 |
| B family | vol-matched (r·σ_SPY/σ_r − SPY) | B1 | **0.47** | 0.47 / 0.47 | 0.47 |
| Round 1 (6 trials) | excess | A1 | 0.77 | 0.54 / 0.77 | 0.75 |
| Round 1 | vol-matched | B1 | 0.82 | 0.70 / 0.82 | 0.79 |

Excess-over-SPY means are negative for B1 (−3.0%/yr) and B2 (−5.2%/yr), so there is nothing to
test (p = 1). Vol-matched (the Sharpe-equivalent comparison), B1's edge is +0.8%/yr, t ≈ 0.4:
**no evidence any round-1 trial beats SPY**, consistent with PSR(excess) 0.12–0.53.

**2. PBO (CSCV, 16 blocks, 12,870 splits, 6 round-1 configs):** on raw Sharpe **PBO = 0.80**
(degradation slope −0.83: the in-sample Sharpe winner — usually B1/B2 — tends to rank below the OOS
median of this tiny set), on excess-over-SPY Sharpe PBO = 0.29 but P(OOS excess Sharpe < 0) = 0.66.
With N = 6 heterogeneous configs PBO is coarse; read it as "selection among round-1 trials adds no
reliable information", not as a precise probability.

**3. Haircut Sharpe** (N = 64; Harvey-Liu with the other trials' own p-values; excess version
padded, so Holm = Bonferroni):

| Trial | DEV Sharpe | Carver ×0.75 | HL Bonferroni / Holm / BHY | Excess Sharpe vs SPY | HL excess (Bonf.) | DSR (rule) | DSR, round-1 variance* | PSR excess |
|---|---|---|---|---|---|---|---|---|
| A1 | 0.59 | 0.44 | 0.00 / 0.00 / 0.07 | +0.03 | 0.00 | 0.00 | 0.82 | 0.53 |
| A2 | 0.58 | 0.44 | 0.00 / 0.00 / 0.06 | −0.15 | — | 0.00 | 0.81 | 0.35 |
| A3 | 0.59 | 0.44 | 0.00 / 0.00 / 0.07 | −0.10 | — | 0.00 | 0.82 | 0.40 |
| B1 | 0.80 | **0.60** | 0.00 / 0.00 / 0.30 | −0.36 | — | 0.00 | 0.93 | 0.17 |
| B2 | 0.70 | 0.52 | 0.00 / 0.00 / 0.15 | −0.35 | — | 0.00 | 0.87 | 0.20 |
| C1 | 0.53 | 0.40 | 0.00 / 0.00 / 0.01 | −0.46 | — | 0.00 | 0.78 | 0.12 |

\* Context only: N = 64 but the Sharpe variance of the 6 round-1 trials alone. Under the registry
rule the variance is dominated by the intraday rows (Sharpes −2.6 … +0.2), which pushes the
expected-max Sharpe far above any round-1 result, so **DSR = 0.00 for every round-1 trial**. B1's
earlier "DSR 0.949 at N = 16" predates the intraday merge and no longer holds. Harvey-Liu on
absolute Sharpe (rf = 0) is also near-total: 6.8 years of DEV give t ≈ 2.1 for B1, which doesn't
survive 64 tests. (Long-only absolute Sharpes mostly measure the equity premium; the excess column
is the honest one, and it is ≤ 0.)

**4. Carver speed limit at 10 bps** (cost in Sharpe units vs ⅓ × 0.75 × pre-cost Sharpe):

| Trial | Turnover/yr | Absolute: cost / limit | Pass | Excess basis: cost / limit | Pass |
|---|---|---|---|---|---|
| B1 | 2.7 | 0.020 / 0.201 | ✅ | 0.034 / −0.087 | ❌ (no pre-cost excess edge) |
| B2 | 5.3 | 0.052 / 0.181 | ✅ | 0.036 / −0.083 | ❌ |
| A1 / A2 / A3 | 2.0 / 4.8 / 4.4 | 0.009–0.024 / ~0.15 | ✅ | 0.023–0.064 / ≤ 0.011 | ❌ |
| C1 | 7.1 | 0.048 / 0.138 | ✅ | 0.066 / −0.106 | ❌ |

B1 and B2 are cheap to run (cost ≈ 0.02–0.05 Sharpe/yr); they fail the excess basis only because
their pre-cost excess Sharpe vs SPY is already negative.

**5. Monthly cross-sectional IC (Spearman, top-500 PIT universe, entry at next open, DEV, 69–80
months):**

| Signal | IC lag 1 | t | hit rate | IC lag 3 | IC lag 6 | Comment |
|---|---|---|---|---|---|---|
| A1 composite | +0.015 | 1.40 | 55% | +0.025 (t 2.4) | +0.023 (t 2.2) | slow; peaks at 3–4 months |
| A2 composite | +0.020 | 1.54 | 54% | +0.028 (t 2.3) | +0.014 | |
| A3 composite | +0.023 | 1.34 | 58% | +0.026 (t 1.7) | +0.012 | |
| gross_profitability | +0.009 | 0.71 | 54% | +0.019 | +0.018 | |
| accruals | +0.003 | 0.26 | 50% | +0.002 | −0.004 | ≈ 0 |
| net_issuance | +0.024 | 1.45 | 55% | +0.031 (t 1.9) | +0.038 (t 2.5) | best, slow |
| insider | −0.002 | −0.27 | 55% | −0.001 | −0.005 | ≈ 0 |
| sue | +0.004 | 0.46 | 55% | +0.012 | −0.002 | ≈ 0 |
| high_52w | +0.030 | 1.03 | 59% | +0.029 | +0.006 | volatile (std 0.24) |
| momentum (vol-scaled 12-1) | +0.013 | 0.50 | 50% | +0.010 | +0.003 | |

No signal reaches the lag-1 bar (t ≥ 2). By year the composites' IC is driven by 2017, 2018 and
2021, and is negative in 2016 and 2019. Net issuance and the A1 composite have a slow, persistent IC
(t ≈ 2–2.5 at lags 3–6), so a quarterly-horizon quality/issuance signal is the only stock-selection
lead worth a *new* pre-registration (multiple lags were looked at here: treat it as exploration).
Diagnostics on already-counted definitions; not logged as trials.

**Verdict:** the new gates confirm the round-1 conclusion. Nothing beats SPY on excess return after
the search (SPA p ≥ 0.47). B1 remains a risk-reduction sleeve (cheap, speed-limit pass on the absolute
basis, Carver-haircut Sharpe 0.60 < SPY's 0.72) whose pre-committed holdout rule stays as written.

### Pre-2016 signal check (OSAP/French), round 1 (run 2026-10-31)

**Pre-registered** in [`research/prereg/round1_osap_check.md`](../prereg/round1_osap_check.md)
(committed before any return was downloaded). Code: `backtest/academic.py`, `scripts/osap_check.py`.
Data: Open Source Asset Pricing release 2026.10 (Chen-Zimmermann, CRSP-based, CC-BY-4.0),
`PredictorAltPorts_QuintilesVW` (top quintile, value-weighted, original paper's breakpoints and
filters; all-stock breakpoints for these signals), plus Ken French VW portfolios. **Metric:**
long leg minus French market (Mkt-RF + RF), monthly, **gross of costs**. Window 1990-01 → 2015-12,
**post-publication months only** (January after the publication year). Pass = annualized excess
≥ 0 and t ≥ 1.0 and long-leg Sharpe ≥ market's; fewer than 36 months = INCONCLUSIVE. Every series
is clipped at 2022-12 on load (holdout untouched). 17 registry rows, `kind=robustness_osap`
(10 academic checks, 7 DEV legs). OSAP has **no insider predictor**, so insider buying is untested.

| Our signal → OSAP predictor (pub.) | Post-pub window | Ann. excess vs mkt (t) | Sharpe leg / mkt | Max DD leg / mkt | Verdict | 1990s / 2000s / 2010–15 (post-pub months) | Post-2005 | Secondary: post-original-sample | Full 1990–2015 (descriptive) |
|---|---|---|---|---|---|---|---|---|---|
| gross profitability → GP (2013) | 2014–15, 24 mo | +3.2% (1.03) | 0.83 / 0.56 | −8% / −9% | **INCONCLUSIVE** | — / — / +3.2% | +3.2% (1.03) | 2011–15: +1.8% (0.98), FAIL | +2.5% (2.10) |
| accruals → Accruals, Sloan (1996) | 1997–2015, 228 | −0.1% (−0.06) | 0.33 / 0.41 | −59% / −50% | **FAIL** | +5.0% / −0.4% / −2.1% | −1.3% (−0.77) | 1992–2015: +0.3% (0.22), FAIL | −0.2% (−0.18) |
| net issuance → ShareIss1Y (2008) | 2009–15, 84 | −0.7% (−0.79) | 1.01 / 1.02 | −14% / −18% | **FAIL** | — / −3.3% (12 mo) / −0.2% | −0.7% (−0.79) | 2004–15: −0.3% (−0.52), FAIL | +1.6% (1.84) |
| SUE → EarningsSurprise (1984) | 1990–2015, 312 | +1.3% (1.59) | 0.58 / 0.49 | −50% / −50% | **PASS** | +1.9% / +1.2% / +0.7% | +0.7% (0.58) | same window, PASS | +1.3% (1.59) |
| 52-week high → High52 (2004) | 2005–15, 132 | −1.1% (−0.64) | 0.44 / 0.47 | −50% / −50% | **FAIL** | — / +0.2% / −2.2% | −1.7% (−0.91) | 2002–15: −0.5% (−0.31), FAIL | +0.4% (0.29) |
| 12-1 momentum → Mom12m (1993) | 1994–2015, 264 | +1.2% (0.52) | 0.43 / 0.48 | −53% / −50% | **FAIL** | +4.8% / +0.8% / −1.9% | −1.9% (−0.77) | 1990–2015: +2.2% (1.13), PASS (Sharpe tie 0.49) | +2.2% (1.13) |
| vol-scaled momentum → ResidualMomentum (2011) | 2012–15, 48 | −1.5% (−0.90) | 1.27 / 1.37 | −9% / −9% | **FAIL** | — / — / −1.5% | −1.5% (−0.90) | 2010–15: −1.3% (−0.85), FAIL | +2.6% (2.39) |
| **COMP-A1** (GP, Accruals, ShareIss1Y legs, EW; post-pub legs only, ≥ 2) | 2009–15, 84 | −0.3% (−0.48) | 1.00 / 1.02 | −17% / −18% | **FAIL** | — / +0.8% / −0.5% | −0.3% (−0.48) | — | fixed legs: +1.3% (2.62) |
| **COMP-A2** (+ EarningsSurprise, High52) | 1997–2015, 228 | +0.5% (0.59) | 0.42 / 0.41 | −52% / −50% | **FAIL** (t < 1) | +3.4% / +0.3% / −0.6% | −0.4% (−0.39) | — | fixed legs: +1.1% (2.26) |
| COMP-A3 (+ ResidualMomentum), secondary | 1997–2015, 228 | +0.5% (0.56) | 0.42 / 0.41 | −52% / −50% | FAIL | +3.4% / +0.3% / −0.7% | −0.4% (−0.43) | — | fixed legs: +1.4% (2.65) |

Robustness rows (don't change verdicts), post-publication windows: OSAP **VW deciles** agree on
every verdict except SUE, which drops to +0.5% (t 0.45, FAIL), and momentum, whose top decile is
+3.7% (t 1.05) but Sharpe 0.43 < 0.48. **Ken French:** low accruals (`Lo 20`) +1.4% (t 0.95),
Sharpe 0.42 vs 0.41, FAIL by a hair; net repurchasers (`< 0`) −0.3%; high operating profitability
(`Hi 20`, related to GP) +0.6% (2014–15) and +0.5% (t 0.37) over 2011–15; momentum winners
(`Hi PRIOR`, top decile) **+4.1% (t 1.50), Sharpe 0.54 vs 0.48, PASS**.

**DEV sanity (2016-01 → 2022-12): do our pipeline's signals look like the academic ones?** Ours =
equal-weight top quintile of our top-500 universe at each month-end, held one month, gross, with the
30% delisting haircut (insider: names with ≥ 1 insider buyer, since the count is mostly 0; this
deviates from the prereg's "top quintile"). "Excess corr" = corr(ours − SPY, academic − Mkt), the
pre-registered measure (≥ 0.3 = agrees). Raw-return correlations are 0.77–0.97 everywhere (both
are mostly market). The last column replaces SPY with the equal-weight universe average (which
itself trailed SPY by 0.6%/yr), to strip out our EW-vs-VW size tilt.

| Signal (ours) | Ours vs SPY, ann. | OSAP leg vs mkt, ann. | Excess corr vs OSAP | vs French | Excess corr vs OSAP, EW-universe benchmark |
|---|---|---|---|---|---|
| gross profitability | +0.4% | +0.4% (French OP Hi 20: +2.8%) | **0.16** ⚠️ | −0.08 | 0.37 |
| accruals | +6.6% (t 0.99) | −0.2% (French Lo 20: +2.7%) | 0.30 | −0.07 | 0.36 |
| net issuance | +0.6% | +1.2% (French < 0: +1.2%) | 0.52 | 0.30 | 0.72 |
| SUE | −0.9% | +1.0% | **0.17** ⚠️ | — | 0.32 |
| 52-week high | +0.6% | −2.3% | 0.62 | — | 0.69 |
| vol-scaled momentum vs Mom12m / ResidualMomentum | +5.2% (t 0.83) | −1.6% / +0.2% (French Hi PRIOR: +0.7%) | 0.45 / 0.38 | 0.45 | 0.51 / 0.47 |
| insider (no academic match) | +3.9% | — | — | — | — |

**Takeaways (honest):**
- **Only SUE passes post-publication** (+1.3%/yr, t 1.6, 1990–2015), and it isn't robust: the
  decile version fails and it fades to +0.7% after 2005. Accruals, net issuance, 52-week high and
  both momentum versions **fail** after publication. GP is inconclusive (24 months).
- **Every signal's edge is concentrated in the 1990s and gone by 2006–2015** (post-2005: all
  between −1.9% and +3.2%, none with t > 1.1). This is the McLean-Pontiff decay, and it matches
  our DEV finding that A1–A3 didn't beat SPY: the composites are not unlucky in a short window,
  their long legs simply haven't beaten a VW market for about 15 years.
- **The composites fail.** COMP-A1 is −0.3%/yr (2009–15) and COMP-A2 +0.5% (t 0.6, 1997–2015).
  The fixed-membership versions do have t ≈ 2.3–2.7 over 1990–2015, but that window is mostly
  in-sample for the original papers, and post-2005 it's ≈ 0 for all three.
- **Sanity:** net issuance, 52-week high and momentum behave like the academic versions
  (excess corr 0.45–0.62). **GP (0.16) and SUE (0.17) don't**, and accruals only borderline
  (0.30, and −0.07 vs French's). Using the EW universe as benchmark raises all of them to
  0.32–0.72, so part of the gap is our EW size tilt, but GP and SUE need an implementation check
  before anything is concluded from their DEV numbers (GP covers only ~57% of names; our SUE
  uses the late 10-Q filing date and NI instead of EPS). Our accruals and momentum legs did far
  better than the academic ones in DEV (+6.6%, +5.2%), with t < 1: noise, not evidence.
  *✎ 2026-11-18 (implementation check, A arithmetic): not a bug. The 0.16 / 0.17 compared our equal-weight legs with
  OSAP's value-weight file. Like with like: GP 0.70 (EW vs EW) / 0.75 (VW vs VW; 0.79 with OSAP's June formation),
  SUE 0.48 (EW vs EW, its academic weighting). GP covers 71% of non-financials (financials excluded by design); extra
  COGS tags + an end-date tolerance add 2 pts and change no correlation, so GP stays as registered →
  [fundamentals_panel_fix_2026-11](../results/fundamentals_panel_fix_2026-11.md#3-gp-and-sue-implementation-check-dev-diagnostics-nothing-logged).*
- **Round 2 implication:** the long-only "top quintile of a cross-sectional anomaly" approach
  has had no detectable large-cap edge since ~2005, so tweaking the composite is unlikely to
  produce a holdout winner. Keep B1 as the round-1 candidate. If stock selection is revisited,
  it needs a new hypothesis (e.g. a hedged or factor-timing design, or a signal with a post-2005
  out-of-sample record), not a re-weighting of these.

Sources: [Open Source Asset Pricing](https://www.openassetpricing.com/) (Chen & Zimmermann,
"Open Source Cross-Sectional Asset Pricing", *Critical Finance Review* 2022; data release 2026.10 on
[Hugging Face](https://huggingface.co/datasets/OpenSourceAP/CrossSection), CC-BY-4.0) ·
[Ken French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)
