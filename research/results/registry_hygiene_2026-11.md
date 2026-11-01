# Registry hygiene, 2026-11-01 (own-research audit follow-ups)

Bookkeeping only: no new trials, no strategy or config change, no 2023+ data. Source audit:
`research/audit/2026-11_own_research_audit.md`.

## 1. `sharpe_excess` backfill (registry column = Sharpe in excess of T-bills)

- Method: `validation.backfill_sharpe_excess` from each row's saved daily returns, with rf = FRED DTB3 (longhist
  `CASH` cache). Only **blank** cells were filled (the schema already has the column; `research.set_column` is
  byte-preserving). Verified: 171 lines changed, the `sharpe_excess` cell only, and every other byte of the file is
  identical. No row was added or removed by the backfill.
- Provenance: `research/trials_corrections.csv` (new, append-only) lists every filled cell (row, timestamp,
  strategy, kind, returns_hash, value, source).
- **Before:** 121 of 453 rows had `sharpe_excess`, and 171 rows had saved returns but a blank cell. **After:** 292 of
  those 453 (293 of 454 counting the new STMOM rerun row). Every row with saved returns now has the value.
- **Consistency check:** the 120 values that were already present and have saved returns were recomputed. 119 match
  to 4 decimals. The one that doesn't is **row 449** (SM-1 audit rerun, logged with bug B-1: a stock named CASH used as
  rf): logged −0.2822, recomputed 0.5879. That cell is kept as logged (append-only history). The corrected value is
  in `trials_corrections.csv` (`correction_sidecar_only`) and matches row 452.
- Filled rows by kind: rerun 55, stress 36, exploration 25, robustness_intl 24, robustness_predev 15, dev 9,
  plateau 6, exploration_informal 1. The gap (rf 0 Sharpe − excess Sharpe) has a median of 0.088 (range 0.017–0.708).
- The largest gaps confirm the audit's warning that cash-heavy books look better at rf = 0:
  - `merger_arb_cash` exploration rows: 0.45–0.82 → **−0.10–0.20** (SPY about 0.62 net of T-bills);
  - `broad_trend_sleeve` DEV: 0.90 → 0.55;
  - `core_portfolio` 1993–2015 exploration: 0.99 → 0.65;
  - `core_portfolio` DEV: 0.90 → 0.75 (matches RESEARCH.md's restated 0.7505).
  
  No verdict changes: each of these was already a failed or report-only row, or its excess Sharpe was already
  published.
- **Still blank: 161 rows, none with saved returns** (stress 56, exploration 34, dev 26, robustness_osap 17
  (monthly), robustness_predev 14, exploration_informal 7, robustness_deephist 6 (monthly), robustness 1; mostly
  early B1/R3 sweeps and the failed intraday trials). Filling them needs deterministic `rerun`s of each spec. The
  ISSUES.md rule stands: do it only if a decision needs one of them.

## 2. Vol-matched SPA financed at T-bills by default

- `validation.spa_vol_matched(series)` is the default vol-matched SPA (`VOL_MATCHED_DEFAULT = "vol_matched_rf"`):
  each book is levered to SPY's volatility with the leverage financed at T-bills.
  - `excess_matrix(..., rf="auto")` loads DTB3 from the local cache (`family_rf`), and it raises if the cache is
    missing, so the SPA never silently falls back to rf = 0.
  - `spa_registry(mode="vol_matched_rf")` and the CLI `--mode vol_matched_rf` (spa and pbo) use it too.
- Round scripts updated: `round4_trials.py`, `round5_trials.py`, `round6_crash_only.py`, `robustness_gates.py`,
  `round7_growth.py`, `round4_macro_trials.py`, `validation_round1.py`. They now report the rf-financed p
  (`spa_volmatched_rf_p` / `*_volmatched_rf`). The rf = 0 figure stays, labelled legacy, so the tables published
  before 2026-11 can still be compared. Nothing was re-run for this. The audit's before/after p-values stand
  (1993–2015 family 0.001 → 0.027; R4-1 gate 0.024 → 0.039; R7-1 0.145 → 0.164).
- Smoke check on the 5 DEV `dev` rows at 5 bps with saved returns (b1_gold, core_portfolio, b1_growth_trend,
  broad_trend_sleeve, b1_broad_blend):
  - raw excess p = 1.000;
  - vol-matched at rf = 0: p = 0.113;
  - **rf-financed: p = 0.224**.
- Test: `test_validation.py::test_vol_matched_spa_defaults_to_tbill_financing`.

## 3. R2-1 STMOM on v2

Done once, in `research/results/r2-1_stmom_v2_rerun.md`. Sharpe 0.5197 → 0.5206 and excess Sharpe 0.4694 → 0.4703;
it fails the same bars. The audit's v1-only caveat is closed.

## 4. Found, not fixed (report-only)

- `python -m alpha_bot.backtest.validation spa --strategies round1` (the CLI default) fails with "SPA needs ≥ 30
  aligned observations" in every mode. `registry_returns` keeps one row per (strategy, params, window), so the
  family mixes the 1993–2015 and DEV windows and has no common dates. Workaround: pass rows from one window.
  Possible fix: a `--window` filter.
