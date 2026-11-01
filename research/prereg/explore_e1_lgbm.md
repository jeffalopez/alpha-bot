# Pre-registration: E1 `lgbm_ranker` vs `ml_feature_composite` (EXPLORATION track)

Registered 2026-10-31, **before any model was trained or any result seen**. Spec source:
RESEARCH.md → "Frontier AI/ML for market prediction" (E1) and "Stock-selection signals".

> **EXPLORATION track.** Whatever the outcome, this is not deployable. A positive result only
> earns a later, separately pre-registered CONFIRMATION trial (new data or the holdout once,
> through `backtest/holdout.py`). The holdout (2023+) is not touched here.

## Question

Does a LightGBM cross-sectional model trained on ~25 point-in-time rank features beat an
**equal-weight rank composite of the same 25 features** (signs fixed below), out of sample,
on per-era rank IC and on a net-of-cost top-50 long-only portfolio?

## Data and universe

- Point-in-time monthly top-500 US universe (`load_universe(500)`, $5 / 60-day median dollar
  volume filters), clipped to DEV, delisting haircut 30% exactly as the strategy library
  (`scripts/run_strategy_library.py`). Alpaca adjusted daily bars start 2016-01-04, so features
  with a 252-day lookback first exist in Jan 2017 (NaN before; LightGBM handles NaN natively,
  the composite skips missing features).
- Fundamentals: `~/alpha-bot/data/cache/fundamentals_panel_dev.pkl` (EDGAR, filing date + 1 day,
  DEV filings only) and the five signal panels in `stock_inputs_dev.pkl`, mapped instrument → CIK
  with the stored `cik_map`. Nothing is re-derived from today's data except SIC (as in A1–A3).
- Eras = trading-calendar month-ends. An era's rows = names in the universe with a close.

## Features (25; month-end values, data ≤ the era date only)

Fundamental (16) — `stock_inputs` panels (5): `gross_profitability`, `accruals`, `net_issuance`,
`sue`, `insider`. From the fundamentals panel (11): `roa` = NI_ttm/assets; `cfo_assets` =
CFO_ttm/assets; `leverage` = total debt/assets; `asset_growth` = assets/assets known 12 months
earlier − 1; `revenue_growth` = revenue TTM yoy; `book_to_market` = equity/mcap (equity > 0);
`earnings_yield` = NI_ttm/mcap; `sales_to_price` = revenue_ttm/mcap; `cfo_yield` = CFO_ttm/mcap;
`rnd_to_mcap` = R&D_ttm/mcap; `log_mcap` = ln(mcap). mcap = latest known shares_out × raw close.

Price (9, from adjusted daily bars): `mom_12_1_vs` (library `vol_scaled_momentum`), `mom_6_1` =
close[t−21]/close[t−126] − 1, `high_52w` (library `high_52w_proximity`), `ret_1m` = 21-day return,
`vol_60d` (annualized std of daily returns, 60 d), `beta_252d` (vs SPY, ≥ 126 obs), `ivol_60d` =
std of (r_i − r_SPY) over 60 d, `max_21d` = max daily return over 21 d, `log_dollar_volume` =
ln of the 60-day median close × volume.

Model input: per-era percentile ranks of each feature, winsorized 1/99 among eligible names
(`library.winsorized_pct_rank`); NaN stays NaN.

**Composite signs (fixed now from the literature priors):** +1 for gross_profitability, accruals,
net_issuance, sue, insider, roa, cfo_assets, book_to_market, earnings_yield, sales_to_price,
cfo_yield, rnd_to_mcap, mom_12_1_vs, mom_6_1, high_52w; −1 for leverage, asset_growth,
revenue_growth, ret_1m (short-term reversal), vol_60d, beta_252d, ivol_60d, max_21d, log_mcap,
log_dollar_volume. Composite = `library.composite_score` (mean of percentile ranks, ≥ 2 present).

## Target

Forward one-era return: adjusted close at the next month-end ÷ close at this month-end − 1
(delisting haircut included). Training label = its per-era percentile rank. Rows with no
forward return are dropped from training and from IC.

## Model (fixed hyperparameters, no tuning)

`lightgbm.LGBMRegressor` (L2 regression on the rank label): n_estimators 500, learning_rate 0.01,
max_depth 5, num_leaves 31, min_child_samples 200, colsample_bytree 0.5, subsample 0.8,
subsample_freq 1, reg_lambda 1.0, deterministic, force_col_wise, n_jobs 4.

**Ensemble: 5 seeds (0–4) × 3 training windows** (expanding from the first era; trailing 24 eras;
trailing 12 eras) = 15 models per retrain. Prediction = mean of the 15 models' per-era percentile
ranks.

**Neutralization: 50%** against the top-5 "riskiest" features. Riskiness is computed on each
retrain's **expanding training eras only**: per-era Spearman(feature, label), split the training
eras into first/second halves, risk = |mean₁ − mean₂|. Within each prediction era: s = centered
ensemble rank; X = the 5 features' centered ranks (NaN → 0) plus an intercept; s ← s − 0.5·X(X⁺s);
re-rank. Final score defined only where the composite is defined (same eligible set).

## Walk-forward (purged, embargoed, annual retrain)

Retrain at the last month-end of each year Y−1, Y = 2018…2022 (cutoff D0). The model scores the
decision eras D0 … the November month-end of Y (2022's model also scores Dec 2022, whose trades
fall after DEV and are not evaluated). Training eras e satisfy: label end next(e) ≤ D0 (**purge**:
removes the D0 era whose label is not yet realized), and additionally the last remaining era is
dropped (**1-month embargo**), i.e. e ≤ D0 − 2 eras. So the first model trains on 2016-03…2017-10.

## Portfolio

Monthly decisions, top-50 long-only, equal weight, buffer (enter top 50 / exit outside top 100,
`library.buffered_selection`), 10% cap, fill at next open. Both model and composite start from a
fresh buffer at the first test decision (2017-12-29) and are evaluated over the same window
(→ 2022-12-30) vs SPY buy-and-hold on the same window, at **5 bps** (primary) and **10 / 20 bps**.

## Metrics

- Per-era Spearman IC of score vs forward return over the 60 test eras (Dec 2017 … Nov 2022):
  mean, std, t = mean/(std/√n), hit rate, per-year means; paired per-era difference
  (model − composite) mean and t-stat. Diagnostic only: un-neutralized ensemble IC.
- Portfolio: CAGR, Sharpe, vol, max DD, beta/alpha vs SPY, turnover, costs; PSR; PSR of excess
  over SPY; DSR with N = all registry rows after logging (house rule).
- Mean gain feature importances over all 75 models.

## Trials logged (`research.log_trial`, kind = "exploration")

6 rows: `lgbm_ranker` and `ml_feature_composite` at 5, 10 and 20 bps. This is **1 hypothesis**
(model vs composite); the cost rows are stress rows but are counted in N anyway.

## Decision rule (fixed now)

"Model beats composite" iff **both**: (a) paired per-era IC difference t-stat ≥ 2.0 with a
positive mean, and (b) model Sharpe > composite Sharpe at 10 bps. Otherwise: no evidence that the
model adds value over the linear composite. Either way, no variant (other features, targets,
hyperparameters) is tried on DEV under this registration; any follow-up is a new trial.
