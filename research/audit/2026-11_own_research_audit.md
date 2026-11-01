# Audit of the bot's own empirical research (2026-11-01)

Scope: RESEARCH.md → "Our backtest results", `research/trials.csv`, `research/prereg/`, `reports/`, and the code
that produced them (`backtest/`, `data/`, `strategies/`, `scripts/`). Independent, skeptical read: every check
below was verified in code or by a re-run, not taken from earlier write-ups. **No 2023+ data was touched**: the
holdout figures come from `research/holdout_log.csv` as logged (unchanged by this audit).

Helper scripts (not committed; they read caches only): `trunc_e2e.py`, `strength.py`, `family_spa.py`,
`regime.py`, `gate_spa_rf.py`, `rerun_etf.py`, `rerun_sm1.py`, `rerun_alpaca.py` (session scratchpad).

## Plain-English summary (for Jeff)

1. The backtesting machinery is honest. I tried hard to catch it peeking at the future and couldn't, and every
   key result came out exactly the same when I re-ran it.
2. I found and fixed three bookkeeping/statistics bugs. None of them changes any pass/fail verdict or any slot.
3. The defensive books (B1, the core) really did lose much less than SPY in big crashes. That part is solid.
4. "Beats SPY" is **not** proven for any strategy. The extra return per unit of risk comes almost entirely from
   two crashes (2000–02 and 2008). In calm bull markets, including 2023–26, they lag.
5. The growth book "passed", but the test reused history we'd already seen. The margin is well inside the
   noise, so treat it as a reasonable bet that only paper trading can confirm.
6. The stock-picking books (A1, STMOM, small/mid) show no reliable edge over SPY. They are learning slots, as
   labeled.

## 1. Methodology checklist

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Decide at close t, fill at open t+1 | ✅ PASS | `backtest/engine.py` (pending orders fill at next bar's open); `backtest/vector.py` `run_vector_backtest` (row t → open t+1). Tests: `test_backtest.py::test_fills_at_next_open_not_same_close`, `test_research_harness.py::test_fill_at_next_open_and_costs_on_turnover` |
| 2 | Signals use data ≤ t (weights) | ✅ PASS | `strategies/signal.py::check_no_lookahead`, called by the tests of every deployed strategy (`test_round4.py`, `test_round7.py`, `test_smallmid.py`, …) |
| 3 | **End-to-end** truncation (weights **and** change-date schedules **and** engine) on REAL data | ✅ PASS (new) | B1, R4-1 core, R7-1 growth on the cached 1993–2015 longhist panel, cut at 2008-10-15 / 2011-08-08 / 2013-06-28: max equity diff **0.000**, max weight diff 0.000, schedules equal (`trunc_e2e.py`). Gap closed: `check_no_lookahead` compared weights only, not `self.rebalance` → new regression test `test_round7.py::test_core_growth_end_to_end_truncation_invariance` |
| 4 | Fundamentals keyed by filing date (+1 day lag) | ✅ PASS | `data/edgar.py:289 known_as_of`, `:424 _cutoff` (`lag_days=1`). Tests `test_edgar.py::test_lag_excludes_same_day_filing`, `::test_restatement_only_visible_after_its_filing_date`, property `test_prop_edgar.py::test_fundamentals_as_of_ignores_future_filings` |
| 5 | Form 4 by filing date | ✅ PASS | `data/edgar.py` insider tables keyed on `FILING_DATE`; `test_edgar.py::test_buy_signal_never_sees_future_filings`, `test_prop_edgar.py::test_insider_signal_is_point_in_time` |
| 6 | Universe point-in-time | ✅ PASS | `data/universe.py:210 dollar_volume_ranks`: month-end ranks from bars ≤ d; `test_research_harness.py::test_membership_is_point_in_time_and_filters_price`, `test_smallmid.py::test_rank_band_mask_point_in_time` |
| 7 | Price-level filters on **raw** (unadjusted) prices | ✅ PASS | $5 filter and dollar-volume rank use `adjustment=raw` (`universe.py:229`); delisting $5 rule on raw close (`backtest/delisting.py`); STMOM market cap/turnover re-derived from raw volume ÷ split factor (`strategies/round2.py:192`). The per-name cost model uses same-day price ratios only (`backtest/costs.py`), so back-adjustment can't move it |
| 8 | Back-adjustment doesn't leak (ETFs) | ✅ PASS | `data/longhist.py:210 total_return_bars`: dividend factors only from ex-dates ≤ `end`; returns invariant to the scale. Fund FDM frozen from pre-1993 data (`strategies/round4.py:34`) |
| 9 | Survivorship: delisted names included | ✅ PASS (v2) / ⚠️ v1 | v2 universes add EDGAR dead tickers (1,472 of 4,369 top-2000 names no longer trade). **R2-1 STMOM's only DEV result and A1's original row ran on the v1 top-500 universe** (no EDGAR dead tickers). A1 on v2 reproduces closely (0.5965 vs 0.5895); STMOM was never re-run on v2. Both are failed / learning-slot strategies, so no decision rests on it |
| 10 | Delisting returns | ✅ PASS (conservative) | `backtest/delisting.py`: −30% haircut bar for bankruptcies / Q-tickers / last raw close < $5 (EDGAR merger evidence overrides only the price rule); forced exit at last close otherwise (`vector.py:234`). `test_research_harness.py::test_delisted_position_is_liquidated_at_last_close`, `test_smallmid.py::test_delisting_edgar_end_reason_overrides` |
| 11 | Costs ≥ 5 bps; per-name for small caps | ✅ PASS | `research.py:48 MIN_SLIPPAGE_BPS = 5.0`, enforced in `run_dev` for flat and panel costs; SM-1 cost = max(15 bps, 0.10 × 21-day median range), shifted to the fill row (`costs.py:38-51`; `test_smallmid.py::test_range_cost_has_no_lookahead`). Realized SM-1 cost 37 bps/side ≈ 1.6× Corwin-Schultz at the median |
| 12 | Turnover accounting | ✅ PASS | Two-sided Σ\|traded\| / equity at the open per session (`vector.py`), so turnover × cost-per-side is the drag; speed limit (`validation.py::speed_limit`) uses that convention |
| 13 | Cash / T-bill accrual | ✅ PASS (note) | ETF books hold an explicit cash asset (`CASH` = DTB3 index in research, BIL live/holdout). Idle engine cash earns 0%: conservative, and only matters for scaled-down buys |
| 14 | Benchmark fairness | ✅ PASS | SPY buy-and-hold, same window, same cost model (`vector.py:339 benchmark_equity`); total return (Yahoo dividends; Alpaca SPY patched for its 2 missed distributions since 2026-10-31). B1's 2016-02-02 Alpaca DEV row predates the patch and is unpatched **on both sides** (consistent; patched, both rise ~0.01) |
| 15 | Excess-of-T-bill Sharpe | ✅ PASS after fix | `reports/metrics.py::sharpe_ratio` with rf = DTB3; **bug B-1 below** (a stock named CASH taken as T-bills) fixed |
| 16 | Harness edge cases like `with_initial_decision` | ✅ PASS | All evaluation paths add the first session to the schedule: `research.py:420`, `periods.py:87`, `holdout.py:97`, `round3/4/7` runners (`.union([s0])`). `run_dev(start="auto")` starts at the first non-zero decision and SPY starts the same day. No other warm-up/flat-start path found |
| 17 | Multiple-testing accounting | ⚠️ FIXED + caveats | **Bug B-2**: 49 duplicate rows inflated N (346 → **297**). Gate SPAs used 7-run plateau "families", not the idea family; **B-3**: vol-matched SPA was at rf = 0. Whole-family numbers in §3 |
| 18 | Holdout hygiene | ⚠️ PASS with caveats | 2 looks logged (`holdout_log.csv`), each pre-committed; the gate amendment for look #2 came before it ran. Recomputations (erratum, restatement) reproduce logged values and add no look. **But** R6-1 and R7-1 were *motivated* by the looks, and R7-1's bars were set after the core's 1993–2015 and DEV results had been seen. So R7-1's PASS is not independent evidence (§3) |

## 2. Reproducibility (identical frozen specs re-run, logged as `kind="rerun"`)

| Result | Registry (Sharpe rf 0 / CAGR / MaxDD / xT-bill) | Re-run | Daily series vs saved parquet | Match |
|---|---|---|---|---|
| B1 `spy_voltarget` DEV (longhist, 5 bps) | 0.7553 / 9.616% / −19.53% / 0.6717 | 0.75534 / 9.6159% / −19.529% / 0.67169 | max diff 0 | ✅ |
| B1 DEV (Alpaca, 2016-02-02, unpatched bench) | 0.7952 / 10.175% / −19.92% / 0.7105 | 0.79518 / 10.175% / −19.923% / 0.71054 | 0 | ✅ |
| R4-1 core PRE_DEV 2007–15, 5 bps | 0.8189 / 6.433% / −10.18% / 0.7397 | 0.81893 / 6.4326% / −10.183% / 0.73969 | 7e-16 | ✅ |
| R4-1 core DEV, 5 bps | 0.8991 / 6.690% / −11.33% / 0.7505 | 0.89905 / 6.6897% / −11.328% / 0.75051 | 6e-16 | ✅ |
| R7-1 growth PRE_DEV 1993–2015, 10 bps | 0.6264 / 11.123% / −45.97% / 0.4941 | 0.62642 / 11.1227% / −45.971% / 0.49406 | 0 | ✅ |
| R7-1 growth DEV, 10 bps | 0.7183 / 12.713% / −29.13% / 0.6604 | 0.71829 / 12.7135% / −29.134% / 0.66036 | 0 | ✅ |
| SM-1 smallmid (modeled costs) | 0.6333 / 13.592% / −46.69%, 37.055 bps | 0.63333 / 13.5924% / −46.692%, 37.055 bps, xT-bill 0.5879 | 0 | ✅ (cached universe + inputs reused; portfolio step re-run) |
| A1 `quality_core` DEV (v2) | 0.5965 / 11.357% / −38.82% / 0.545 | 0.59654 / 11.3574% / −38.821% / 0.54498 | 0 | ✅ |
| A1 DEV (original v1 row) | 0.5895 / 11.163% | 0.58950 / 11.1627% | strategy 0; bench differs on 2018-06-15 only (pre-patch SPY) | ✅ explained |

Registry data rows 444–452 (0-based pandas index; all `rerun`). Row 449 (SM-1) carries a wrong `sharpe_excess`
(−0.2822) from bug B-1; row 452 is the corrected re-run (0.5879). Rows are never deleted. Runtime: seconds per spec.

## 3. Statistical strength

Method (`strength.py`, `regime.py`, `family_spa.py`): saved daily returns; rf = FRED DTB3. Sharpe SE =
Lo/Mertens with skew and kurtosis. CIs = stationary bootstrap (mean block 63 days, 2,000 draws), paired
strategy/SPY. "Active" = strategy − SPY daily return. DSR uses the ETF timing/allocation **family**: 70 distinct
configurations, with the IR variance across 73 saved family series. SPA = Hansen SPA_c vs SPY over every family
member with saved returns on the common window.

**Family-wide SPA (K = configurations on the window):**

| Window | K | Raw excess vs SPY | Vol-matched, rf = 0 (old method) | Vol-matched, rf-financed (new) |
|---|---|---|---|---|
| 1993–2015 | 23 | p = 0.177 | 0.001 | **0.027** |
| 2007–2015 | 18 | 0.429 | 0.035 | **0.063** |
| DEV 2016–22 | 30 | 0.726 | 0.212 | **0.370** |

Gate SPAs as published, re-run here: R4-1 plateau family (K = 7) raw 1.00, vol-matched 0.024 → **0.039**
rf-financed; R7-1 family (K = 7) raw 0.087, vol-matched 0.145 → **0.164**.

**Regime dependence (excess-of-T-bill Sharpe minus SPY's, 1993–2015):**

| | All | Ex-2008 | Ex 2000–02 and 2008 | 1993–99 | 2000–09 | 2010–15 |
|---|---|---|---|---|---|---|
| B1 | +0.03 [−0.11, 0.18] | −0.03 | +0.00 | −0.10 | −0.07 | +0.07 |
| R4-1 core | +0.24 [−0.01, 0.48] | +0.13 | **+0.02** | −0.08 | +0.32 | +0.07 |
| R7-1 growth | +0.09 [−0.12, 0.28] | −0.01 | −0.09 | −0.11 | +0.07 | −0.01 |

The whole risk-adjusted edge of the ETF family comes from the two long bear markets. That is consistent with the
design (vol targeting and trend de-risk in slow bears) and with both holdout failures (2023–26 was a calm bull).

**Per-strategy grades.** A = strong (survives costs, out of sample, multiple testing, more than one regime).
B = suggestive (real in history but regime-dependent, or not confirmed out of sample). C = weak or unsupported
(inside the noise, or no independent test).

| Strategy (slot) | Claim | Key numbers | Grade |
|---|---|---|---|
| B1 `spy_voltarget` (slot1) | Smaller drawdowns than SPY | Max DD −45% vs −55% (1993–2015), −19.5% vs −33.7% (DEV), −16.0% vs −18.8% (holdout, OOS). Mechanical (vol targeting) and consistent in every window | **A** |
| | Sharpe ≥ SPY's | xT-bill diff +0.03 [−0.11, 0.18] (1993–2015), +0.06 [−0.14, 0.25] (DEV), −0.056 holdout (**FAIL**); ex-2008 −0.03 | **C** |
| | Return vs SPY | Lower CAGR in every window; active −1.7%/yr [−3.7, +0.7] (1993–2015) | C (negative) |
| R4-1 `core_portfolio` (slot8, virtual) | Much smaller drawdowns | −12.5% vs −55% (1993–2015); −10.1% vs −18.8% (holdout) | **A** |
| | Higher xT-bill Sharpe than SPY | +0.24 [−0.01, 0.48] (1993–2015); family SPA rf-financed p = 0.027; DEV +0.14 [−0.18, 0.40]; holdout 0.874 vs 1.056 **FAIL**; ex-2000–02 and 2008 +0.02 | **B−** (real in history, comes only from the bears, failed the one OOS look) |
| R7-1 `core_growth` (slot5) | Beats SPY's return at SPY-like risk | Active +2.2%/yr [−1.5, +6.0] (1993–2015), +1.1% [−5.6, +7.2] (DEV); Sharpe diff +0.09 [−0.12, 0.28], ex-2008 −0.01; family DSR 0.08; family SPA raw p = 0.18; bars set after seeing the core's history; no holdout | **C** |
| SM-1 `smallmid_composite` (slot6, learning) | Beats IWM | PSR 0.95, SPA p = 0.050 (single config), IC t_NW 1.99 (failed its bar); exploration after many large-cap failures | C+ |
| | Beats SPY | xT-bill diff −0.04 [−0.38, 0.33] | C (no) |
| A1 `quality_core` (slot3, learning) | Beats SPY | diff −0.08 [−0.36, 0.19]; active +0.4%/yr [−5.7, +6.4] | C (no) |
| R2-1 STMOM (slot2, learning) | Beats SPY | diff −0.16 [−0.59, 0.16]; v1 universe only | C (no) |
| R3-1 / R3-2 / trend sleeve (virtual) | Sharpe ≥ SPY | DEV diffs +0.04 / +0.14 / −0.10, all CIs span 0; 2007–15 edges come from 2008 | C / B− / C |

Sharpe SE at our sample sizes: about 0.21 over 23 years and about 0.39 over 7 years (DEV). So no DEV-only
comparison between these books and SPY can be told apart from noise.

## 4. Bugs found and fixed

| ID | Severity | Bug | Fix and test | Effect on results |
|---|---|---|---|---|
| B-1 | Medium (latent) | `research.resolve_rf("auto")` took any panel column named `CASH` as the longhist T-bill index. The top-2000 v2 universe contains the **stock** CASH (Pathward), so a run on that panel used a ~26%/yr stock as the risk-free rate | `research._is_tbill_index` (volume 0 and open = close) gates it. Test `test_riskfree.py::test_resolve_rf_ignores_a_stock_named_cash` (failed before the fix) | Only audit rerun row 449 (SM-1 xT-bill −0.28; corrected 0.588 in row 452). No published number used the bad path. Scan of every saved ≤ 2022 series vs DTB3: no other row off by > 0.02 |
| B-2 | Low | `trial_stats()` counted 49 byte-identical copies of trial rows (logged twice around the `sharpe_excess` backfill). N was overstated and those rows weighed twice in the Sharpe variance | Deduplicate on `research.DUPLICATE_KEY`. Test `test_validation.py::test_trial_stats_counts_a_duplicated_row_once` (failed before) | N 346 → **297**; variance 0.00107 → 0.00127. DSR was conservative; every DSR stays ≈ 0; no verdict changes |
| B-3 | Medium (method) | Vol-matched SPA (`excess_matrix(mode="vol_matched")`) levers a low-vol book to SPY's vol at a 0% borrowing rate, which counts the T-bill yield as alpha. RESEARCH.md uses it as the main support for "risk-adjusted edge" | New `mode="vol_matched_rf"` (rf + k·(r − rf) − b). Test `test_validation.py::test_excess_matrix_vol_matched_rf_finances_leverage_at_tbills` (failed before) | 1993–2015 family p 0.001 → 0.027; R4-1 gate 0.024 → 0.039; R7-1 0.145 → 0.164. Verdicts unchanged (SPA was report-only) |
| D-1 | Low (docs) | Gate SPA "families" were the 7 plateau runs, not the idea family | Whole-family SPA reported above and in the RESEARCH.md erratum | R7-1 raw p 0.088 (K = 7) vs 0.177 (K = 23) |

Coverage gap closed (not a bug): end-to-end truncation invariance, including change-date schedules
(`test_round7.py::test_core_growth_end_to_end_truncation_invariance`).

## 5. Remaining risks (not fixable by code)

- **Regime concentration:** every ETF-family edge rests on 2000–02 and 2008. One more decade without a slow bear
  means these books lag SPY.
- **R7-1 has no independent test.** Its pre-1993 proxy, the international gate (non-investable synthetic 2× country
  funds) and DEV were all designed after seeing the core. Paper trading is its only out-of-sample evidence. Synthetic
  leveraged funds cover 1993–2008 (no tracking error, fixed 0.50% swap spread). EFO/TYD are illiquid.
- **Holdout is spent and short:** two looks used, 3.8 years, one regime. A third candidate needs a new hypothesis
  and is reported as look #3.
- **Data:** Yahoo's chart API is unofficial; DTB3 is not a retail cash rate (BIL ~0.2 pp/yr lower); the
  mutual-fund proxies fill a day late; small-cap SIC codes are today's; the IC drops names delisted before the
  next open.
- **STMOM evidence is v1-universe only** (missing EDGAR dead tickers); it is a learning slot, not a candidate.
- **Global N** mixes families (stock, intraday, ETF). Use the family N (70 ETF configs) for ETF-book DSRs. The
  global N (297) is a conservative upper bound.

## 6. What changed in the repo

- `src/alpha_bot/backtest/research.py`: `_is_tbill_index`, `DUPLICATE_KEY`, dedup in `trial_stats`.
- `src/alpha_bot/backtest/validation.py`: `excess_matrix(..., mode="vol_matched_rf", rf=...)`.
- Tests: 3 failing-first tests (B-1, B-2, B-3) plus 1 end-to-end truncation guard.
- `research/trials.csv`: 9 `rerun` rows appended (data rows 444–452); none deleted.
- RESEARCH.md: erratum and grades in "Our backtest results"; new "Research quality standard"; Index line.
- ISSUES.md, ARCHITECTURE.md updated. `config/paper_slots.yml` unchanged (no verdict changed).
