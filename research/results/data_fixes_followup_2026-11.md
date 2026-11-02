# Data-fix follow-up (P9b, 2026-11): B1 late-print sizing and the remaining `dq1` re-runs

**Date:** 2026-11-01 · **By:** Claude · **Re-verify by:** 2027-05-01 (or when a new fix version is built)
**Follows:** [`data_fixes_2026-11.md`](data_fixes_2026-11.md) (P9) and [`data_crosscheck_2026-11.md`](data_crosscheck_2026-11.md)
(follow-up 3, "size the B1 SPY late-print effect").
**Code:** `scripts/rerun_dq1.py` (re-runs any research script's registry rows unchanged, with only the data swapped;
`--b1-bound`, `--bands-check`), `tests/test_rerun_dq1.py`. `data/panel_fixes.fix_bars` corrects the single-symbol ETF
legs (SPY, BIL). One reporting bug fixed on the way: `backtest/xsection.evaluate_portfolio`'s descriptive
`avg_target_names` failed when the weights were weekly (it had stopped `explore_wiki.py` from running at all; no
return or statistic changed).
**Data:** cached Alpaca bars, the `dq1` panels and cached Yahoo closes only. DEV only (no 2023+ data loaded or scored).
No orders. Nothing on GitHub Actions. **Files:** [`…_reruns.csv`](data_fixes_followup_2026-11_reruns.csv) (every row:
registered vs before vs after), [`…_b1_bound.csv`](data_fixes_followup_2026-11_b1_bound.csv),
[`…_bands_check.csv`](data_fixes_followup_2026-11_bands_check.csv).

## Plain-English summary

1. **Fixing SPY's two bad March-2020 closes changes B1 by almost nothing.** B1's Sharpe goes from 0.795 to 0.790, but SPY's
   own Sharpe drops by the same amount, so B1's lead over SPY stays the same (+0.073 → +0.074). Even if we fix all
   seven suspect days, the lead is +0.077. B1's drawdown gets a little better (−19.9% → −19.7%). No grade changes.
2. **All other affected tests were re-run on the corrected data. No verdict changed.** That is 83 new rows, and they are
   not counted as new trials. The three paper-slot strategies moved by at most 0.006 Sharpe. Only the machine-learning
   ranker moved more (−0.05), and it was already far below SPY.
3. **The paper slots' expected ranges don't need rebuilding.** The 5th, 50th and 95th percentiles move by 0.6 points or
   less. The slots built on Yahoo data (1, 5, 8 and 9) aren't affected at all.

## How the re-runs were done

For each research script that logged rows on Alpaca data, `rerun_dq1.py` ran it **twice, unchanged, with the original
arguments**:

- **before:** the panels as downloaded (`load_universe(fixes=None)`). Nothing was logged. This run checks that today's
  code reproduces the registered row, so the only thing that changes afterwards is the data.
- **after:** the `dq1` panels by default, plus `fix_bars`' corrections spliced into `BulkBars` for SPY and BIL.
  Rows on Alpaca data were logged as `kind="rerun"`, universe `…+dq1`, with the original kind in the notes.
  Rows on Yahoo, French or FRED data were skipped.

Reproduction: every before-run matched its registered row. Where the row saved its returns, the daily returns matched
exactly (maximum difference 0.0). Where it didn't, the Sharpe matched to 4 decimals, or the IC/CAR statistics in the
notes matched character for character. The one exception is the 2 E13D "broader" CAR rows (see the limits).
**Registry:** 83 new `rerun` rows (lines 674–756). N stays 473. Together with P9's 8 rows, **106 of the 123
Alpaca-data registry rows now have a `dq1` re-run.** The other 17 are listed under limits.

## (1) B1 family: Alpaca late prints and the XLF/XLRE spin-off

**Which rows use Alpaca data.** Only the original round-1/2 SPY+BIL rows: B1 `spy_voltarget`, B2 `spy_trend_vol`,
R2-2 `spy_vixtarget`, X-MM `b1_macro_modifier` (DEV legs) and C1 `best_A_voltarget` (A sleeve + BIL). The B1 evidence
used today is on **Yahoo/longhist**: slot1's band rows 170/153, the R8-BEAR rows, the pre-2016 gates and the robustness
gates. All R4-1 `core_portfolio` (slot8) and R7-1 `core_growth` (slot5) rows are Yahoo/longhist too. Their levered-ETF
"actual" legs come from `load_long_history` (Yahoo), not Alpaca. **XLF/XLRE:** no registry row reads Alpaca's XLF. XLF
appears only in the Yahoo 33-ETF (R5-1) and 9-SPDR (sector RS) panels, which are clean on Yahoo. So the spin-off defect
touches no result. `fix_bars` corrects it anyway, which matters if XLF ever trades (P9: CAGR gap −282 → +36 bp/yr).

**What `fix_bars` changes.** SPY: 2 closes, 2020-03-12 (255.24 → 248.15) and 2020-03-18 (235.69 → 240.33). These are
identical to the `dq1` benchmark (maximum difference 1e-16). BIL: nothing to fix. Five more March-2020
days are 0.3–0.75% off Yahoo's official close (03-09, -13, -16, -17, -24). They fall below the screen threshold. They are covered by
the upper-bound variant below.

| Row (registry line), spec | Sharpe before → after | xT-bill Sharpe | Max DD | SPY Sharpe (same window) | Verdict / grade |
|---|---|---|---|---|---|
| **B1** 5 bps (dev 27/30, rerun 129/367) | 0.7952 → **0.7895** | 0.7105 → 0.7050 | −19.92% → **−19.70%** | 0.7221 → 0.7156 | unchanged |
| B1 10 bps / 20 bps (stress 33, 34) | 0.7851 → 0.7794 / 0.7649 → 0.7590 | 0.6948 / 0.6744 | −19.76% / −19.88% | 0.7152 / 0.7144 | — |
| B2 5/10/20 bps (28/31, 35, 36; rerun 130) | 0.6993 / 0.6737 / 0.6224, **identical** | 0.5787 | −14.79% | 0.6383 → 0.6325 | unchanged (B2 held little SPY in March 2020) |
| R2-2 `spy_vixtarget` (135) | 0.6568 → 0.6508 | 0.5781 | −27.72% | 0.7221 → 0.7156 | FAIL → FAIL |
| C1 `best_A_voltarget`, frozen base A3 (rerun 131) | 0.5278 → 0.5223 | 0.4506 → 0.4451 | −20.07% → −20.01% | 0.6827 → 0.6765 | FAIL → FAIL |
| X-MM `b1_macro_modifier` base / thr2 / thr4 / s0.375 / s0.625 (158–167, DEV legs) | 0.8172→0.8195 / 0.9286→0.9268 / 0.7918→0.7859 / 0.8075→0.8035 / 0.8207→0.8182 | 0.7225 / 0.7964 / 0.6975 / 0.7039 / 0.7239 | base −19.70% | 0.7296 → 0.7230 | "PASS (exploration)" → same; still not promoted (Decisions 2026-10-31) |

**Sizing bound** (`--b1-bound`, B1 5 bps, not logged):

| SPY closes | Days changed | B1 Sharpe | xT-bill | B1 − SPY Sharpe | Info ratio vs SPY | Max DD | Turnover | Largest B1 weight change |
|---|---|---|---|---|---|---|---|---|
| as registered | 0 | 0.7952 | 0.7105 | +0.0731 | −0.363 | −19.92% | 2.70×/yr | — |
| `dq1` (2 confirmed late prints) | 2 | 0.7895 | 0.7050 | +0.0740 | −0.360 | −19.70% | 2.72×/yr | 4.1 pp on 55 sessions (Mar–Jun 2020) |
| official close on all 7 flagged days | 7 | 0.7908 | 0.7063 | +0.0773 | −0.354 | −19.52% | 2.72×/yr | 4.6 pp on 59 sessions |

Why so small: each late print creates a fake move that reverses the next day. That inflates B1's 20-day volatility
estimate for four weeks, at a time when realized volatility was already above 60% and B1 was mostly in BIL. So the
weight changes by a few points, briefly. The same bad closes are in the SPY benchmark, so the comparison with SPY
moves by +0.001 to +0.004 Sharpe. **B1's grades are unchanged** (drawdown C, Sharpe-vs-SPY C; RESEARCH.md slot table).
Its holdout look #1 used post-2023 data and isn't re-evaluated (CLAUDE.md §6). The crosscheck's "size it before any
B1 live proposal" item is closed: the effect is +0.001 to +0.004 Sharpe and +0.2 to +0.4 pp of drawdown, in B1's favour.

## (2) Remaining registry rows on the `dq1` panels

Paper-slot families first. Δ = after − registered, rf = 0 Sharpe. Every before-run reproduced its registered row.

| Family (slot) | Rows (registry lines) | Δ Sharpe | Δ vs SPY (same window) | Verdict |
|---|---|---|---|---|
| **R2-1 `stmom_top500_long` (slot2)**: v1 5/10/20 bps | 132–134, 359 (+ P9's v1/v2 rows) | −0.0013 … −0.0014 | SPY −0.003 … −0.006 | FAIL → FAIL |
| **A1 `quality_core` (slot3)**: v2 5/10/20 bps (R4-1(b) comparator, FR1 comparators) | 183, 185, 187, 283–285, 366 | +0.0020 … +0.0023 | SPY −0.0062 | C → C |
| A2 `quality_plus`, A3 `quality_plus_mom` (v1) | 25–26, 127–128 | +0.0011, −0.0051 | SPY −0.0062 | FAIL → FAIL |
| A1 + text-quintile exclusion `quality_core_lazy_excl` 5/10/20 | 184, 186, 188 | −0.0010 … −0.0011 | | FAIL → FAIL |
| A1 + hype veto `quality_core_hype_veto` 5/10/20 | 280–282 | +0.0044 … +0.0061 | | FAIL → FAIL |
| A1 + red-flag veto (E-VETO) / A1 baseline | 210, 209 | +0.0035 / +0.0032 | | FAIL → FAIL |
| **SM-1 band (slot6)**: EW rank 501–2000 benchmark | 333 | +0.0011 (0.4355 → 0.4366) | | informal; SM-1 itself in P9 (−0.0003) |
| LV-1 `lowvol_top500` (7 grid + 2 stress) + IC | 501–509, 500 | −0.0098 … +0.0101 | SPY −0.0057 | FAIL → FAIL (IC t_nw3 0.69 → 0.69) |
| FR-X4 `geo_leadlag` + EW v2 (+ IC, Q5–Q1) | 317–322 | −0.0006 … −0.0013 | | not promising → same (IC t_nw3 1.69 → 1.70, bar 2.0) |
| FR1-X1 `text_peer_leadlag` 5/10/20 (+ 2 IC) | 274–278 | −0.0016 … −0.0021 | | FAIL → FAIL (**IC t_nw3 1.96 → 1.97, bar 2.0**) |
| FR1-X2 hype-veto CAR | 279 | CAR₁₂ +12.56% → +12.55% | | FAIL → FAIL |
| FR1-X3 `opp_insider_cluster` 5/10/20 (+ 2 IC) | 211, 212, 221, 244, 245 | +0.0004 … +0.0005 | | FAIL → FAIL |
| Lazy Prices R4-1(a) IC, Q5–Q1 | 169, 170 | IC3 t_nw 1.20 → 1.15 | | FAIL → FAIL |
| E-PEAD8K EAR / SUE top quintile 5/10 | 334–337 | −0.0010 … +0.0043 | | FAIL → FAIL |
| E-FRI8K Friday dump | 330 | diff CAR₁₅ −1.40% → −1.36% | | FAIL → FAIL |
| E13D universe, EVETO red-flag CARs | 206, 208 | CAR₆₀ ±0.0003 | | unchanged |
| CG-1 congress leaders / all members (6) + CAR | 528–534 | −0.0001 … +0.0063 | SPY −0.0062 | NOT PROMISING → same |
| OSAP DEV sanity legs `devleg_*` (7, monthly, gross) | 59–65 | −0.0053 … +0.0013 | | sanity legs, no bar |
| E1 `lgbm_ranker` 5/10/20 | 90–92 | **−0.052** (0.332 → 0.280) | SPY +0.0001 | FAIL → FAIL (model IC −0.0005 → −0.0013) |
| E1 `ml_feature_composite` 5/10/20 | 93–95 | −0.013 … −0.015 | | FAIL → FAIL |
| `momentum_12_1` smoke test (auto-start) | 4 | −0.0002 | | smoke test |

(Registry lines are the file lines of `research/trials.csv`, header = line 1. Per-row numbers, including xT-bill
Sharpe and drawdown, are in `…_reruns.csv`.)

Notes:
- **The two IC bars closest to the line both moved by about 0.01 t:** FR1-X1 1.96 → 1.97, FR-X4 1.69 → 1.70, against a
  bar of 2.0. Neither crosses it. As in P9, SM-1's IC moved away from its bar (1.991 → 1.978).
- **The ML ranker moves the most** because it refits on features built from the corrected prices, and tree models
  amplify small input changes. The feature composite it is built from moves 0.014. Both stay far below SPY (0.52).
- **C1's in-sample base selection would flip.** The C1 prereg picks the best A strategy by DEV Sharpe. On `dq1`, A1
  (0.5927) now edges out A3 (0.5854); originally A3 had 0.5905 against A1's 0.5895. The frozen C1 (base A3) is the
  logged re-run. "C1 with A1" (0.6654 vs SPY 0.6765, still FAIL) is a diagnostic only and was not logged. This doesn't
  matter, because neither beats SPY. It does show that a 0.001-Sharpe selection margin is noise.

## Expected-range bands (`config/expected_bands.json`)

Provenance (0-based registry ids, as in the bands file): slot2 = row 357 (R2-1 v1, hash b4bb6ae0); slot3 = row 281 (A1 v2, the same returns as 3a5e8565); slot6 =
row 363 (SM-1 1×, the same as cf356d43). All are Alpaca stock panels. Slots 1, 5, 8 and 9 come from Yahoo rows
(170/153, 361/362, 345/356) and are unaffected. `rerun_dq1.py --bands-check` rebuilds slots 2/3/6 with the builder's
own bootstrap (same seed, 5,000 paths, regime split) from P9's saved series. Built from the original series, it
reproduces the committed bands exactly (240/240 cells). On `dq1`, the largest change of a p5, p50 or p95 edge at
21/63/252 sessions is **≤ 0.6 percentage points**: slot6 p5 return 0.58 pp, slot3 252-session vol p95 0.9 vol points,
and excess/drawdown ≤ 0.3 pp. Only the extreme tails at 5–21 sessions move more (≤ 19% of the 5–95 width, p99 vol).
**Not material: no rebuild.** A rebuild would also re-run the turnover/exposure reruns on `dq1`, with the same result.

## Limits

- **17 Alpaca-data rows have no `dq1` re-run, on purpose.** Wiki (5 rows) and 13F (5): these studies read their own
  bar caches (`wiki_mapped`, `13f_small_concentrated_alpaca`), not the fixed panels. They were re-run, they came out
  identical, and they weren't logged. E13D broader (2, lines 205 and 207): today's code no longer reproduces the registered CARs (h60
  t 1.57 vs 1.49 now). That is a drift that predates `dq1`, and the `dq1` re-run changes those CARs by ≤ 0.0001. Two
  superseded smoke-test rows (registry lines 2–3) are from older universe builds. SM-1's 3 rows were re-run in P9.
- The BIL leg had no late print to fix. SPY's 5 smaller March-2020 gaps stay in `dq1` (below the screen threshold).
  The bound above covers them.
- Open, high and low aren't rebuilt (as in P9). For B1 this doesn't matter: fills use the open, and the volatility
  estimate uses closes.
