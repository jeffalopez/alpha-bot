# Pre-registration: R3-1 `spy_carver` (CONFIRMATION track)

Registered 2026-10-31, **before any R3-1 run** (no backtest of this rule, or of any EWMAC
forecast on SPY, has been seen). Source: Carver, *Systematic Trading* / *Leveraged Trading* /
qoppac blog (forecast scaling, caps, FDM, constant-long "carry-like" forecast).
Code: `strategies/round3.py → SpyCarver`; runner `scripts/round3_trials.py`.

## Hypothesis and causal story
B1 sizes SPY only by risk (w = min(1, 16%/σ̂₂₀)). Adding a slow, multi-speed trend forecast
should cut exposure in drawn-out bear markets (2000–02, 2008) that vol targeting only cushions
(B1 still lost −45% on PRE_DEV), while the constant long forecast keeps the equity premium
when the trend is flat.

**Who pays us:** (1) the equity risk premium (paid to whoever bears equity risk; the constant
forecast harvests it); (2) the time-series trend premium, paid by investors who under-react
to news, then chase it, and by hedgers/rebalancers who trade against trends for non-profit
reasons (Hurst-Ooi-Pedersen; Moskowitz-Ooi-Pedersen). Long-only means we only collect the
"get out of falling markets" half, not short profits.

## Rule (all numbers fixed now)
- **Price:** total-return adjusted SPY close (longhist; VFINX proxy before 1993-01-29, used for
  warm-up and FDM estimation only).
- **EWMAC forecasts** (Carver): raw_k = (EWMA_fast(P) − EWMA_slow(P)) / σ_P, where σ_P is the
  EWMA (span 35) std of daily price *differences* (price units). Pairs (fast/slow spans):
  16/64, 32/128, 64/256. EWMAs need ≥ slow-span observations.
- **Forecast scalars: FIXED from Carver's published table** (not estimated):
  16/64 → 3.75, 32/128 → 2.65, 64/256 → 1.87. Each scaled forecast is capped at ±20.
  (The realized mean |forecast| on pre-1993 VFINX is computed as a diagnostic only.)
- **Constant long forecast** = +10.
- **Forecast weights (handcrafted):** 0.5 constant, 0.5 trend group split equally
  (1/6 each EWMAC).
- **FDM** = 1 / sqrt(wᵀ H w), H = correlation matrix of the four forecasts, **uncentered**
  (E[fᵢfⱼ]/sqrt(E[fᵢ²]E[fⱼ²]); the only definition under which a constant forecast has a
  defined correlation), floored at 0, capped at Carver's 2.5. **Estimated once on VFINX
  history before 1993-01-29** (i.e. before both evaluation windows) and frozen.
- **Combined forecast** F = clip(FDM × Σ wᵢ fᵢ, −20, +20).
- **Volatility estimate: B1's 20-day realized vol** of daily returns (chosen so that the only
  difference from B1 is the forecast).
- **Exposure:** w = min(1, (0.16 / σ̂₂₀) × max(F, 0) / 10) ∈ [0, 1] — Carver's position
  = vol-scalar × forecast/10, with the no-leverage cap applied last. Rest in cash (`CASH`,
  3-month T-bills from DTB3).
- **Trading:** evaluated daily, traded only when |Δw| > 0.10 (B1's band); decide at close t,
  fill at open t+1.

**Free parameters (3), all at B1/literature defaults:** σ_target = 16%, constant-vs-trend
weight = 0.5, vol window = 20d. Everything else is Carver's published default.

## Berkin–Swedroe checklist
- Persistent: trend documented over a century (HOP 1880–2013); equity premium over a century.
- Pervasive: trend works across asset classes and countries (MOP 58 futures).
- Robust: multiple speeds averaged, not one lookback; Carver's scalars are generic.
- Investable: one ETF + T-bills, ~2–4×/yr turnover expected, 5–20 bps costs modelled.
- Intuitive: de-risk in sustained declines, keep risk premium otherwise.
- Caveat: single-asset TSMOM is weak (Huang et al. 2020); post-2008 trend has been poor.

## Evidence windows and costs
- **PRE_DEV (primary):** 1993-01-29 → 2015-12-31, longhist SPY + CASH. B1 is re-run on the
  identical window, data and costs as the comparator (cash = CASH).
- **DEV (secondary; heavily used, so weak evidence):** 2016-01-04 → 2022-12-30 on the same
  longhist (Yahoo) data, B1 re-run as comparator.
- Weights are computed causally on the full history ≤ window end (warm-up from proxy data);
  evaluation starts at the window start.
- Costs: 5 bps (`kind="robustness_predev"` / `"dev"`); 10 and 20 bps logged as `kind="stress"`.

## Pass bars (all must hold)
1. **PRE_DEV:** Sharpe(R3-1) ≥ Sharpe(B1) **and** max DD(R3-1) ≤ B1's in magnitude, at **5 and
   10 bps**.
2. **Speed limit (Carver):** cost in Sharpe units at 10 bps, (annual turnover × 0.0010) / vol,
   ≤ ⅓ × 0.75 × PRE_DEV pre-cost Sharpe, where pre-cost Sharpe ≈ net Sharpe at 5 bps +
   (turnover × 0.0005)/vol.
3. **DEV non-inferiority:** DEV Sharpe(R3-1) ≥ DEV Sharpe(B1) − 0.10 at 5 bps.

20-bps results are reported, not a bar. Sharpe uses rf = 0 (house convention).

## No variants
No other spans, weights, scalars, vol estimators or bands. If it fails, it fails; no re-run.
Reported regardless: correlations of daily returns with B1 and SPY, returns in 2008, 2020,
2022 and the 2020-02-19 → 2020-03-23 crash.
