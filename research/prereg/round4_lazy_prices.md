# Pre-registration: R4-1 `quality_core_lazy_excl` + Lazy Prices IC (EXPLORATION track)

Registered: 2026-10-31, before any results. Results seen so far for this idea: **none against
returns.** Only the descriptive, return-free diagnostics in RESEARCH.md → *Lazy Prices signal data*
(extraction rates, coverage, score distributions, year-over-year persistence, rank correlation with
our other signals). No forward return, IC, or backtest of any text measure has been computed.
DEV has been used for A1 `quality_core` itself (round 1), so this is an incremental test of an
add-on on a known base. That's why it's labeled exploration, not confirmation.

## 1. Hypothesis
Over the point-in-time top-500 US universe (v2 build), the year-over-year cosine similarity of a
firm's 10-K Item 1A (Risk Factors) text, TF-IDF weighted, `cos_tfidf_1a`, positively predicts the
cross-sectional rank of returns over the following 1 and 3 months (monthly Spearman IC ≈ +0.01 to
+0.03; the paper's 10-K-only large-cap effect is a few tens of bps a month, Q5−Q1). As an overlay,
dropping the bottom-quintile "changers" from A1 `quality_core` should raise A1's Sharpe by a few
hundredths after costs, over 2016–2022 DEV.

## 2. Causal mechanism: who pays us, and why
- **Story** (Cohen, Malloy & Nguyen, "Lazy Prices", JF 2020): investors and analysts don't read
  the year-over-year *changes* in long, boilerplate-heavy filings. Big changes, especially new or
  rewritten risk factors, carry negative news (litigation, operations, executive turnover) that
  prices take months to absorb. The paper finds no announcement-window reaction and a drift that
  doesn't reverse, which is consistent with inattention rather than risk.
- **Who is on the other side:** holders who keep owning the "changer" firms through the drift
  (passive and benchmark-hugging holders who don't trade on filing text, plus investors anchored
  on headline numbers). They pay because reading and diffing tens of thousands of 10-Ks is costly,
  and the signal is slow (once a year per firm). We collect only the "avoid the losers" half
  (long-only).
- **Why it might survive:** the information is cheap for us but still unglamorous, and it turns
  over slowly, so it's cheap to trade. **What would kill it:** after 2020 publication, NLP
  diffing became standard at quant funds (McLean-Pontiff decay of 35–58% is the base rate), and
  we use 10-Ks only (the paper's 10-Q signal is stronger and more frequent). A large-cap-only
  universe also shrinks the effect.
- No post-outcome conditioning: the signal is known at acceptance + 1 day, and the universe is
  membership as of each month-end.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | CMN 2020: 1995–2014 sample, monthly alphas in both halves |
| Pervasive | CMN 2020: holds across size groups and industries; section-level (Risk Factors, MD&A) |
| Robust | CMN 2020: cosine, Jaccard, min-edit and simple similarity all work. We fix one measure, no plateau sweep (see §5) |
| Investable | Annual signal, ~0.4 rank autocorrelation; overlay turnover impact expected small (speed limit below) |
| Intuitive | Inattention to filing changes (§2) |

## 4. Exact spec (frozen)
- **Data:** `data/filing_text.py` cached build (7,596 10-Ks 2013–2022, 6,680 scored pairs), panel
  via `lazy_prices_panel` with `lag_days = 1` (usable from acceptance date, New York time, + 1
  calendar day) and `max_stale_days = 456`. A newer 10-K without a comparable prior hides an older
  score (NaN). No filing accepted on or after 2023-01-01 exists in the cache (hard guard).
- **Signal:** `s = cos_tfidf_1a` where `ok_1a` is True (both years' Item 1A natively extracted),
  else `cos_tfidf_full`. Higher = more similar = expected better. Missing → NaN (not excluded,
  not ranked).
- **Universe:** `load_universe(tag="v2")` (EDGAR-augmented point-in-time top 500 by 60-session
  median dollar volume, price > $5), DEV clip 2016-01-01 → 2022-12-31. Delisting haircut as in A1
  (−30% on bad delistings).
- **(a) IC test:** `validation.cross_sectional_ic(s, open, universe=membership, entry="next")` at
  each month-end decision (return from the open after decision k to the open after decision k+h).
  Horizons h = 1 month (lag-1 IC) and h = 3 months (cumulative 3-month return from the next open;
  new `horizon` argument). For h = 3 the monthly IC series overlaps, so **the binding t-statistic
  is Newey-West with h − 1 = 2 lags**. The naive t is reported too. Mean, t, hit rate, by-year.
  `min_names = 20`.
- **(b) Overlay test:** A1 `quality_core` exactly as round 1 (GP, accruals, net issuance composite;
  50 names, buffer 50/100, 10% cap, monthly), except that at each month-end decision, **names in
  the bottom quintile of `s`** are given a NaN composite score: they can't enter, and held ones are
  sold. Quintile = percentile rank ≤ 0.20 among that date's universe members with a non-NaN `s`
  (`rank(pct=True)`, average ties). Names without a score are left alone. Comparator: plain A1 on
  the identical v2 panels, fundamentals, haircut and costs.
- **Descriptive (not a bar):** equal-weight Q5 − Q1 monthly long-short spread (same quintiles,
  next-open entry), mean, t, annualized. The paper reports ≈ 30–60 bps/month for 10-K-based
  quintiles (all stocks, value-weight lower).
- Decision at close t, fill at open t+1 (vector engine).

| Parameter | Value | Source |
|---|---|---|
| Exclusion fraction | 0.20 (bottom quintile) | CMN 2020 quintile sorts; RESEARCH.md suggestion |
| Staleness | 456 days | `edgar.MAX_STALE_DAYS`, the house rule for annual data |
| Availability lag | acceptance + 1 day | house point-in-time rule |

- Costs: 5 bps base; 10 bps (the overlay bar) and 20 bps logged as `kind="stress"`.
- Code: `strategies/round4_text.py::QualityCoreLazyExcl` (`quality_core_lazy_excl`); runner
  `scripts/round4_lazy_prices.py`.

## 5. Plateau test
**None, deliberately.** One measure, one use, one quintile cut. Sweeping the 5 measures × 3
sections or the cut would burn the DEV trial budget (RESEARCH.md). If both tests pass, the next
step is a new confirmation pre-registration with ±25% neighbors (exclusion 0.15/0.25) and PRE_DEV
is not available (no pre-2013 text). Until then the result is exploratory.

## 6. Primary metric
(a) Newey-West t of the 3-month IC. (b) Sharpe difference (overlay − A1) at 10 bps, and the PSR of
the daily return difference (overlay − A1) at 10 bps. Secondary: PSR(excess vs SPY), DSR (registry
rule), Carver speed limit (excess basis vs SPY, 10 bps), SPA vs SPY over the A family plus R4-1,
per-year table.

## 7. Pass bars (both tests are counted; decided now)
- **(a) IC:** mean 3-month IC > 0 **and** Newey-West t ≥ 2.0 (expected sign: higher similarity →
  higher return). A significantly negative IC is a FAIL, not a "signal with the other sign".
- **(b) Overlay:** Sharpe(overlay) − Sharpe(A1) ≥ 0.05 at 10 bps **and** PSR of the daily
  difference (overlay − A1) at 10 bps ≥ 0.80.
- The idea passes only if **both** (a) and (b) pass. Reported, not bars here (exploration):
  DSR > 0.95 with N = full registry, SPA p ≤ 0.10, speed limit, PSR(excess vs SPY) ≥ 0.80. Any
  promotion would need a confirmation pre-registration that adds these as bars.
- Q5 − Q1 is descriptive.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 only.
- **PRE_DEV:** not possible (text data starts 2013; first scores 2014).
- **Holdout:** not touched. Exploration track.

## 9. Track
Exploration (A1 base is DEV-seen; no plateau). Never deployable directly.

## 10. Trial accounting
Registry rows expected: **8** = IC test (1, `kind="dev"`, `strategy="lazy_prices_ic"`, no Sharpe,
IC stats in notes) + overlay at 5 bps (`dev`) + overlay at 10 and 20 bps (`stress`) + A1-on-v2
comparator at 5 bps (`dev`, a new universe so a new spec) + A1-on-v2 at 10 and 20 bps
(`stress`) + the Q5−Q1 descriptive long-short (`kind="dev"`, `strategy="lazy_prices_q5q1"`,
monthly, counted to be conservative). Run once; any identical re-run is `kind="rerun"`.
