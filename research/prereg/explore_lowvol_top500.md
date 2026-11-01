# Pre-registration: LV-1 `lowvol_top500` (EXPLORATION track)

Registered: 2026-11-01, before any results (finalized from the scout's draft
`draft_202611_lowvol_top500.md` after the review in **Amendment A**, at the end of this file).
**Amendment A overrides the draft text wherever they differ.** Results seen so far for this idea:
**none**. (No low-volatility or low-beta stock sleeve appears in `research/trials.csv`; none of the
library composites A1–A3 uses a low-vol signal. B1/`spy_voltarget` is index-level vol targeting, a
different object.)

## 1. Hypothesis
Holding the 100 lowest-trailing-volatility stocks of the point-in-time top-500 universe (equal
weight, long-only, monthly, with a rank buffer) has an **excess-of-T-bill Sharpe ≥ SPY's** on DEV
at 5 bps with a materially smaller max drawdown (expected: Sharpe ≈ SPY ± 0.1, drawdown ≈ 70–80% of
SPY's), and a daily correlation with B1 low enough to be a useful second sleeve. Honest prior:
**coin flip at best**; the 2016–2022 window (growth/tech-led) is hostile to low-vol, and the
anomaly is concentrated in small, illiquid stocks (Li-Sullivan-Garcia-Feijóo 2014).

## 2. Causal mechanism: who pays us, and why
- Benchmark-constrained managers and lottery-seeking retail overpay for high-vol/high-beta stocks
  (Baker-Bradley-Wurgler 2011; Frazzini-Pedersen 2014 leverage constraints), so low-risk stocks have
  higher risk-adjusted returns.
- **Other side:** leverage-constrained investors and retail lottery buyers.
- Why it might disappear: low-vol ETFs (USMV/SPLV) made it crowded; after-cost large-cap evidence
  is thin; low-vol is a bet on rates and defensive sectors (utilities/staples), so it trades like
  a duration/sector tilt; long-only forfeits the short leg where much of the premium sits.
- No conditioning on outcomes.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | BBW 2011 (1968–2008); Frazzini-Pedersen 2014 (1926–2012). PRE_DEV 1993–2015 check via our own data |
| Pervasive | BAB documented across 20 countries and several asset classes (Frazzini-Pedersen 2014; unverified here) |
| Robust | Vol vs beta definitions give similar sorts; one definition frozen |
| Investable | Large caps only, monthly, buffered; speed limit below |
| Intuitive | Leverage/benchmark constraints (§2) |

## 4. Exact spec (frozen once registered)
- **Universe:** the existing point-in-time top-500 by dollar volume (as in `ew_universe_v2` and
  `stmom_top500_long`); excludes the same instruments those strategies exclude. Cash asset BIL.
- **Signal:** standard deviation of daily total returns over the trailing 252 trading days
  (minimum 200 valid days); lower is better. **No** beta estimation, no sector neutralization.
  **OPEN:** whether to run a second, *pre-declared* variant with a sector cap (≤ 25% per SIC-2
  group) as a separate counted trial; point-in-time SIC is not available, so if added it must use
  the filing-date SIC from `data/geo.py` headers.
- **Portfolio:** hold the lowest-vol 100 (quintile of the universe), equal weight, long-only, no
  leverage. Rank buffer: keep a current holding until its rank exceeds 150. Rebalance monthly,
  decision at last close, fill at next open.

| Parameter | Value | Source |
|---|---|---|
| Vol lookback | 252 trading days | Frazzini-Pedersen (1-year vol); Ang et al. use 1-month, but 1-year is the BAB convention |
| Held fraction | lowest 20% (100 of 500) | quintile convention (BBW) |
| Rank buffer | exit at rank > 150 | 1.5× entry rule, standard turnover control (no estimation) |

- Costs: 5 bps base; stress at 10 and 20 bps (the harness also applies its stock spread model).
- Code path (after registration): `strategies/<module>.py::LowVolTop500`.

## 5. Plateau test (±25%)
Lookback 189 and 315 days; held fraction 15% and 25% (75/125 names); buffer exit at rank 1.125× and
1.875× of the held count (≈ 113 and 188 at the default). All 6 neighbors logged as trials.

## 6. Primary metric
PSR of daily excess-over-SPY returns (template). Because this is a risk-reduction sleeve, **also
report** Sharpe in excess of T-bills, max drawdown, ulcer index and downside capture vs SPY, but the
pass decision uses §7.

## 7. Pass bars (all must hold; decided now)
Template §7 bars, with the speed limit run at `basis="absolute"` **and** `basis="excess"` (both must
pass). Additional: Sharpe-excess-of-T-bills ≥ SPY's on DEV; max drawdown ≤ 0.85 × SPY's on DEV;
monthly cross-sectional IC of *negative* trailing vol on next-month return, lag-1 mean > 0 with
t ≥ 2 (template stock-signal bar, sign pre-declared).

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 for all design and comparison.
- **PRE_DEV:** 1993 → 2015, once, DEV-frozen parameters, `robustness_predev`. Pass rule to pre-commit
  at registration: excess-of-T-bill Sharpe ≥ SPY's in PRE_DEV *and* max drawdown ≤ SPY's. **OPEN:**
  PRE_DEV top-500 universe availability for 1993–2000 (see RESEARCH.md → Alpaca historical universe
  data, survivorship); if unavailable, restrict to 2007+.
- **Holdout:** 2023-01-01 → today, once via `backtest/holdout.py`, after every bar. Look number: to
  be assigned from `research/holdout_log.csv` at that time.

## 9. Track
Exploration; never deployable directly; promotion needs a new confirmation pre-registration.

## 10. Trial accounting
Base 1 + plateau 6 + stress 2 + IC rows (counted as 1) = 10 rows expected, plus optional sector-cap
variant (+1 base, +2 stress) if adopted at registration.

---

## Amendment A (2026-11-01, review before any run; no result of this idea seen)

Critical review of the draft. Each item fixes an ambiguity or a flaw; none loosens a bar.

1. **Data start (flaw: the draft assumed a full DEV window).** The point-in-time top-500 v2 universe
   (Alpaca bars, EDGAR dead tickers added) starts 2016-01-04, so no 252-day volatility exists before
   late 2016. **All 7 configurations are evaluated on one common window: first decision at the close
   of 2016-12-30** (the first month-end at which the slowest configuration, lookback 315 / 250 valid
   days, can have signals), fill at the next open, through 2022-12-30. SPY buy-and-hold over exactly
   the same dates (`run_dev(start="2016-12-30")`). DEV is therefore 6 years, not 7; Sharpe SE ≈ 0.41.
2. **Signal, exactly.** Daily return = adjusted (splits + dividends) close / previous close − 1
   (`pct_change(fill_method=None)`; no filling). Vol(d) = sample std of the last L daily returns up to
   and including d, requiring ≥ m = round(200·L/252) non-missing returns (L = 252 → m = 200; 189 → 150;
   315 → 250). Score = −vol; higher is better. Uses data ≤ d only.
3. **Eligibility.** At decision d: universe member (`panels.universe` at d), close at d present, and a
   vol value. History before a name joined the universe may be used (it was known at d).
4. **Held count is a fixed number of names, not 20% of whoever is eligible:** N = 100, entry = best
   100 ranks, keep a held name while its rank ≤ X = 150 (`library.buffered_selection`, ties broken by
   the stable sort order). Equal weight (1/N of equity each), fully invested, no cash asset (the
   draft's "cash asset BIL" line is dropped: the book never holds cash by rule). Monthly, last session
   of the month, fill next open.
5. **Plateau neighbours, exactly (one at a time):** L ∈ {189, 315} (m 150 / 250); N ∈ {75, 125} with
   X = round(1.5·N) = 112 / 188 (the default buffer multiple carried with N); X ∈ {113, 188}
   (1.125× / 1.875× of N = 100, rounded half up). 6 neighbours, all logged.
6. **Delistings:** the standard v2 treatment (`backtest.delisting.apply_delisting_haircut`, −30% bar
   for bankruptcies / Q-tickers / last raw close < $5, else exit at the last close), the same as every
   other v2 top-500 run. No EDGAR merger override (conservative).
7. **Costs:** flat 5 bps per side on the strategy and on SPY; stress at 10 and 20 bps (base config
   only). The draft's "harness also applies its stock spread model" is wrong for this harness (that
   model is SM-1's small/mid-cap panel) and is dropped; large caps at 5 bps match A1 / geo runs.
8. **OPEN point 1 (sector-cap variant): rejected, not run.** Point-in-time SIC exists only from 10-K
   headers with coverage gaps, and an extra variant adds trials without a pre-specified reason.
   Consequence noted in limitations: the result may be a utilities/staples tilt.
9. **OPEN point 2 (PRE_DEV): not available.** There is no point-in-time top-500 universe with delisted
   names before 2016 in this repo (Alpaca history starts 2016-01-04; the Yahoo longhist cache holds
   ETFs only). **No PRE_DEV run.** Stricter consequence: even if every DEV bar passes, LV-1 cannot be
   promoted to a confirmation pre-registration until an independent point-in-time pre-2016 stock
   universe exists.
10. **IC bar, exactly.** Monthly Spearman IC of the score vs the next month's open-to-open return
    (`validation.cross_sectional_ic`, entry next open, lag 1, universe = membership at d) over the
    common window. Pass needs mean IC > 0 **and** plain t ≥ 2 **and** Newey-West (3 lags) t ≥ 2. The IC
    is computed (and printed) before the portfolio backtests. Logged as 1 row without a Sharpe.
11. **Which Sharpe for the "vs SPY" bars.** "Sharpe ≥ SPY's" and "Sharpe > SPY's at 20 bps" use the
    **excess-of-T-bill** Sharpe (FRED DTB3, `research.resolve_rf("auto")`), strategy and SPY on the
    same dates. Max drawdown bar: |DD| ≤ 0.85 × |SPY DD|.
12. **SPA family** = the 7 configurations (base + 6 neighbours) at 5 bps on the common window, excess
    mode (strategy − SPY), stationary bootstrap, 5,000 draws, seed 0; bar p(SPA_c, consistent) ≤ 0.10.
    The rf-financed vol-matched SPA (`mode="vol_matched_rf"`) is reported, not a bar (the hypothesis
    is risk-adjusted, so it is the more relevant diagnostic).
13. **DSR** with N = `trial_stats()` read after all of this idea's rows are logged. **PBO** (CSCV,
    16 blocks) over the 7 configurations.
14. **Correlation with B1:** daily correlation with B1's saved DEV return series from the registry
    (report only, no bar).
15. **Registry kinds:** base and neighbours `kind="exploration"`, cost stress `kind="stress"`, IC
    `kind="exploration"` (no Sharpe). Rows: IC 1 + base 1 + plateau 6 + stress 2 = **10**.
16. **Hypothesis prior** lowered per RESEARCH.md ✎ (2026-11 scout): *probably a lower-beta effect,
    not alpha* (Li-Sullivan-Garcia-Feijóo 2014). The PSR(excess vs SPY) ≥ 0.80 primary bar is kept
    even though a low-beta book in a bull market is unlikely to beat SPY's raw return; that is the
    template's bar and amendments may not loosen it.
17. **Code:** `strategies/explore_lowvol.py::LowVolTop500` (`lowvol_top500`); runner
    `scripts/explore_lowvol_top500.py` (computes everything, logs only at the end). Run exactly once.
