# FP1 (2026-11): staleness-fixed fundamentals caches, stock-factor reruns, GP/SUE implementation check

**Date:** 2026-11-18 · **By:** Claude · **Re-verify by:** 2027-05-18 (or when a fundamentals cache is rebuilt)
**Code:** `scripts/rebuild_fund_panels.py` (rebuild + reproduction checks), `scripts/rerun_fp1.py` (reruns, identical
spec, only the fundamentals caches swapped), `scripts/gp_sue_diagnostics.py` (GP/SUE vs the academic legs).
**Data:** cached EDGAR companyfacts (facts filed ≤ 2022-12-31), the `dq1` Alpaca panels, cached OSAP / French files.
DEV only (2016–2022); no 2023+ data read; no orders; run on the Mac. **Files:**
[`…_reruns.csv`](fundamentals_panel_fix_2026-11_reruns.csv) (all 114 rerun rows: registry vs before vs after).

## Plain-English summary

1. **The old fundamentals cache kept some numbers alive too long.** In 3,519 of 91,449 rows (478 companies) it still
   used a balance sheet or income figure more than 15 months old, which the live code would have blanked. Almost all
   of these are companies after they stopped filing (dead or acquired), so only about 0.3–0.6% of the numbers the
   strategies actually ranked on changed.
2. **No verdict changes.** Every affected test was re-run on the rebuilt cache (65 new `kind="rerun"` rows, not
   trials; N unchanged). The paper slot strategy A1 `quality_core` (slot3) moved by +0.005 Sharpe and still trails
   SPY; SM-1 (slot6) moved −0.002 and its IC moved further from its bar. Nothing crossed a bar.
3. **GP and SUE are not broken.** Their low agreement with the academic versions (0.16 / 0.17) came from comparing
   our equal-weight portfolios with *value-weight* academic ones. Compared like with like, GP agrees at 0.70 (EW vs
   EW) and 0.75 (VW vs VW), SUE at 0.48 (EW vs EW, the academic definition). Missing GP data was mostly by design
   (banks and insurers are excluded, as in the original paper).

## 1. What was rebuilt

`fundamentals_panel` was fixed on 2026-10-31 (commit 0a202f25): a value whose period ended more than 15 months before
the **cutoff** must be NaN, as `fundamentals_as_of` gives; the old fast path reused the snapshot taken at the last
filing, so a company that stopped filing kept its last numbers forever. The DEV caches predate the fix.

| Cache | Rows changed | Check |
|---|---|---|
| `fundamentals_panel_dev.pkl` (top 500) | 3,519 of 91,449 rows, 478 CIKs | every changed row is one the old path left stale (0 others) |
| `explore/smallmid/fundamentals_panel_dev_v2_2000.pkl` (SM-1, TMB-I) | the same 3,519 rows (seeded from the top-500 panel); the other 197,616 rows were already built with the fix | as above |
| `stock_inputs_dev.pkl` → GP / accruals / net issuance | 1,497 / 2,327 / 21 cells (106 / 103 / 7 instruments); **eligible month-ends: 64 / 173 / 4 cells** of 23k–31k | today's code + the old panel reproduces every stored cell exactly |
| `explore/smallmid/inputs.pkl` → same three | 1,563 / 2,439 / 30 cells; eligible (ranks 501–2000): 115 / 154 / 17 | exact reproduction |
| `explore/roni_inputs_dev.pkl` → Roni's six fields + GP | 2,257–2,515 cells per field | exact reproduction |
| SUE, insider, insider_opp, 13D flags | **unchanged** (built from raw facts / Form 4s, not the panel) | identical |

Same CIKs, dates, CIK map, SIC and financials list as the original builds (read from their meta, no network); same
price inputs (the panels as downloaded, as on 2026-10-31). Originals are kept as `<name>.pre_fp1.pkl`.
**Not affected, not re-run:** X3 `opp_insider_cluster` and the other insider/SUE/13D/text studies (E-PEAD8K, E-FRI8K,
E13D, FR1-X1, LOT-1, TM-1, wiki, 13F; their inputs are byte-identical), the live/paper paths (`data/live_inputs.py`
computes fundamentals with the fixed code since 2026-10-31).

## 2. Reruns (registry rows 1113–1177)

For each script that logged the affected rows, `rerun_fp1.py` ran it twice, unchanged, with its original arguments:
**before** = every read of a rebuilt cache redirected to its `.pre_fp1.pkl` original (must reproduce the registered
row), **after** = the rebuilt caches (logged as `kind="rerun"`, universe `…+fp1`, original kind in the notes). Every
before-run with a return series reproduced its registered row's daily returns exactly (max |diff| 0.0); IC/CAR rows
matched their notes character for character. Rows whose after-run was identical to the before-run (49: NI-Q,
the EW comparators, OSAP legs, CAR studies) are listed in the CSV but not logged. SM-1 was re-run through
`rerun_data_fixes.py --only sm1` (the registered `dq1` spec; `explore_smallmid.py run` on today's panels lacks the
`dq1` handoff remap and does not reproduce row 666). Registry rows carry `git_sha 76d77947-dirty`: the uncommitted
changes at run time were docs and the compare/merge part of `rerun_fp1.py`, not code the runs executed.

| Family (slot) | Main spec (registry line) | Sharpe before → after | Bar that decides | Verdict |
|---|---|---|---|---|
| **A1 `quality_core` (slot3)**, v1 / v2, 5 bps | 979 / 1023 | 0.5927 → 0.5974 / 0.5985 → 0.6038 (SPY 0.680) | beat SPY | FAIL → FAIL; grade C unchanged |
| A1 v2 10 / 20 bps | 1024 / 707 | 0.5950 → 0.5998 / 0.5874 → 0.5921 | | unchanged |
| A2 `quality_plus`, A3 `quality_plus_mom` | 687 / 688 | 0.5811 → 0.5913 / 0.5854 → 0.5955 | beat SPY | FAIL → FAIL |
| C1 `best_A_voltarget` (frozen base A3) | 769 | 0.5223 → 0.5330 (SPY 0.677) | beat SPY | FAIL → FAIL (in-sample base pick: A1 0.5974 > A3 0.5955, as on `dq1`) |
| R4-1(b) A1 − bottom text quintile | 704 | 0.6145 → 0.6093; Δ vs A1 +0.016 → +0.005; PSR(diff) 0.58 → 0.51 | Δ and SPA vs SPY | FAIL → FAIL (overlay edge smaller) |
| FR1-X2(b) A1 + hype veto | 715–717 | 0.6077 → 0.6136 @5; Δ vs A1 @10 +0.009 → +0.011 | ΔSharpe ≥ 0.05 @10 bps, PSR ≥ 0.80 | FAIL → FAIL (excess speed-limit sub-check flips FAIL → PASS, 0.024 vs 0.022 → 0.025; not a bar of its own) |
| E-VETO A1 + red-flag veto | 768 | 0.5751 → 0.5860 (A1 0.5974) | beat A1 | FAIL → FAIL |
| CL-1 A1 + comment-letter exit | 999 | 0.5926 → 0.5953 (A1 0.6038) | beat A1 | FAIL → FAIL |
| NS-2 A1 + 8-K bad-news veto, trial 1 / 2 | 1025 / 1027 | 0.5962 → 0.6064 / 0.5772 → 0.5816 | V1: xT-bill Sharpe *and* CAGR > A1 | FAIL → FAIL (trial 1 xT-bill 0.551 vs A1 0.552, CAGR 11.0% vs 11.6%) |
| NI-Q `ni_quarterly` (15 rows) | 966–984 | **identical** (the 21 changed issuance cells never reach its quarterly top set) | | FAIL → FAIL; only its A1 comparators moved (+0.005) |
| **SM-1 `smallmid_composite` (slot6)** 1× / 2× cost | 666 / 667 | 0.6331 → 0.6309 / 0.5738 → 0.5735; composite IC t_NW3 1.978 → **1.974** (bar 2.0) | IC t ≥ 2 and beat IWM | FAIL → FAIL; moves away from the bar |
| TMB-I main (+ 7 neighbours, 20 bps) | 1092 (1093–1100) | 0.3992 → 0.4041 (neighbours −0.004 … +0.008); SPA p 0.385 → 0.373; tracking corr 0.948 → 0.947 | SPA, beat SPY | FAIL → FAIL |
| Roni's method (12 rows) + IC | 771 (772–782) | 0.4810 → 0.4749 (SPY 0.636); IC t 1.32 → 1.29 | beat SPY | FAIL → FAIL |
| E1 `lgbm_ranker` / `ml_feature_composite` 5 bps | 752 / 755 | 0.2803 → 0.2787 / 0.3895 → 0.3959 (SPY 0.520) | beat SPY | FAIL → FAIL |
| OSAP DEV legs: GP / accruals (gross, monthly) | 745 / 746 | 0.5307 → 0.5299 / 0.6768 → 0.6832; others identical | sanity legs, no bar | — |

**Expected-range bands** (`config/expected_bands.json`) are not rebuilt: slot3 moves +0.005 Sharpe and slot6 −0.002,
inside the P9 changes (≤ 0.006) that moved band edges by ≤ 0.6 pp ([data_fixes_followup](data_fixes_followup_2026-11.md)).

## 3. GP and SUE implementation check (DEV diagnostics, nothing logged)

Round 1's OSAP sanity check ([results-round1](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31)) found our GP and SUE
top-quintile legs correlate only 0.16 / 0.17 (excess over the market) with the academic legs. `gp_sue_diagnostics.py`
varies one thing at a time. Correlation = `academic.excess_corr` (ours − SPY vs OSAP − Mkt), 78–81 DEV months:

| Our leg (top-500, top quintile) | vs OSAP VW quintile | vs OSAP EW quintile |
|---|---|---|
| GP, equal weight, monthly (registered) | **0.16** | **0.70** |
| GP, equal weight, formed each June, held 12 months | 0.37 | 0.50 |
| GP, value weight, monthly | **0.75** | −0.02 |
| GP, value weight, June formation (OSAP's design) | **0.79** | −0.03 |
| GP with the coverage fix (below), EW / VW monthly | 0.16 / 0.73 | 0.71 / −0.03 |
| SUE, equal weight (registered) | 0.17 | **0.48** |
| SUE, EW top decile | 0.19 | 0.38 |
| SUE, value weight | 0.25 | −0.08 |

**Diagnosis: a weighting mismatch, not a bug.** The prereg compared our *equal-weight* legs with OSAP's *value-weight*
file (`quintiles_vw`). OSAP's own GP definition is value-weighted (Novy-Marx 2013) and its EarningsSurprise is
equal-weighted (SignalDoc). Like with like, GP agrees at 0.70–0.79 and SUE at 0.48, all above the 0.3 bar. The
EW-universe column of the round-1 table (0.37 / 0.32) pointed the same way.

**GP coverage** (eligible top-500 month-ends): 60% of all names, **71% of non-financials**; financials (SIC 6000–6999)
are 15.6% of the universe and excluded **by design** (Novy-Marx; OSAP: "drop if financial"). The rest: no cost-of-revenue
tag (~19% of non-financials: utilities, oil majors, airlines, rails, media, many service firms that only tag
`CostsAndExpenses`; Compustat builds a COGS for them, XBRL has none), foreign IFRS filers (no us-gaap facts), no revenue
tag, and 1.4% where revenue and cost TTM end dates differ by a few days (52/53-week years; the snapshot requires them
identical). A coverage fix (extra tags `CostOfServices`, `CostOfGoodsSoldExcludingDepreciation…`,
`CostOfServicesExcludingDepreciation…`, and a 10-day end-date tolerance) raises non-financial coverage only 71% → 73%
and changes no correlation (table). **Decision (Claude): `edgar.snapshot`'s GP stays as registered.** It is not wrong,
the fix buys nothing measurable, and changing it would change slot3's live inputs mid forward test. The fixed variant
(`gp_sue_diagnostics.gp_fixed`) is there for any new prereg that wants it. SUE uses NI and the 10-Q filing date by
design; E-PEAD8K already tested the EPS / 8-K-dated version (monotone, insignificant drift).

## Limits

- GP/SUE correlations are on 78–81 monthly observations; a difference of ±0.1 is noise. The conclusion rests on the
  sign of the weighting effect (EW↔EW and VW↔VW high, EW↔VW low), which is consistent across GP and SUE.
- The rebuild changes values only for names after their last filing; most were no longer in the universe, so this
  check cannot rule out other panel issues (it does rule out anything the staleness rule covers).
- E13D broader CARs (rows 205, 207) still don't reproduce from today's code (known since P9); their FP1 before/after
  notes are identical (13D inputs don't use the panel).
