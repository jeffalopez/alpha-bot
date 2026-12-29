# Results: audit erratum, holdout looks, robustness gates, stress rehearsals

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** B1 DD ~~A~~ C (✎ cut by R8-BEAR 2026-11-01, median US ratio 0.85) / Sharpe C; R4-1 DD A / Sharpe B−; both holdout looks FAIL
> **Related slots:** slot1 B1, slot8 R4-1, slot9 control
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → audit erratum, holdout looks, key results restated, robustness gates, B1 pre-2016 gate, stress rehearsals.

### ✎ Erratum (2026-12-29): one undeclared look at 2016–2026 before the holdout was locked

- Commit `cd326362` (2026-10-31 15:39 PT) ran `trend_sma` 200d on SPY and on SPY/QQQ/IWM/EFA/TLT/GLD (1/6 each) over
  **2016-01 → 2026-10** (both rows are still in the `trend_sma` table below). The dev/holdout split was written 6 minutes later
  (`10d3574a`, 15:45). The runs are in neither `trials.csv` nor `holdout_log.csv`.
- `prereg/round3_etf_trend_sleeve.md` (committed 18:05 PT) says "no trend sleeve was ever run, and nothing was seen
  pre-2016". Both are wrong: besides the run above, B1, a 200-day filter and Faber's rule had been run on 1993–2015 at
  00:42–00:47 UTC (17:42–17:47 PT). The prereg stays as committed; this is its correction.
- **Effect:** "2 looks used" means 2 *formal* looks; look #2 (the core) wasn't a clean one-shot, because a trend cousin of its
  sleeve had been seen on that window. Both looks failed anyway and the bias favoured passing, so **no verdict changes**.

### 🔧 Audit erratum and evidence grades (2026-11-01, own-research audit)

Full report: `research/audit/2026-11_own_research_audit.md`. No 2023+ data was touched. **No pass/fail verdict
and no paper slot changes.**

- **Reproducibility ✅:** B1, R4-1, R7-1, SM-1 and A1 re-run from their frozen specs reproduce the registry and
  the saved daily series exactly (max daily difference 0 to 7e-16). Nine `rerun` rows were added. End-to-end
  truncation tests on the real 1993–2015 panel (weights, change-date schedules and engine) show zero look-ahead
  for B1, R4-1 and R7-1.
- **Bug B-1 (latent): `resolve_rf` took the stock CASH (Pathward, in the top-2000 v2 universe) as the T-bill
  index.** Fixed. It affected only an audit rerun row: SM-1 `sharpe_excess` −0.282 in registry row 449,
  corrected 0.588 in row 452. No published figure used that path.
- **Bug B-2: `trial_stats()` double-counted 49 duplicated registry rows.** N 346 → **297** (variance 0.00107 →
  0.00127). Every N quoted below before this date is the old count. Every DSR stays ≈ 0.
- **B-3 (method): the vol-matched SPA financed the leverage at 0%,** which counts a low-vol book's T-bill income
  as alpha. Before → after with rf-financed matching:

  | Test | rf = 0 | rf-financed |
  |---|---|---|
  | R4-1 G-plateau family (K = 7) | 0.024 | 0.039 |
  | R7-1 family (K = 7) | 0.145 | 0.164 |
  | Whole ETF family 1993–2015 (K = 23) | 0.001 | 0.027 |
  | Whole ETF family 2007–15 (K = 18) | 0.035 | 0.063 |
  | Whole ETF family DEV (K = 30) | 0.212 | 0.370 |

  The raw-return SPA vs SPY over the whole family is p = 0.18 / 0.43 / 0.73 on these windows. **No configuration
  beats SPY on return after the search.**
- **The risk-adjusted edge is regime-dependent.** Excess-of-T-bill Sharpe minus SPY's over 1993–2015, with 95%
  bootstrap CI:
  - B1 +0.03 [−0.11, 0.18]
  - R4-1 core +0.24 [−0.01, 0.48]
  - R7-1 +0.09 [−0.12, 0.28]

  Excluding 2000–02 and 2008: B1 +0.00, core +0.02, growth −0.09. The whole edge is the two slow bear markets,
  consistent with both holdout failures in the 2023–26 calm bull.

**Grades** (Research quality standard, above):

| Strategy | Claim | Grade |
|---|---|---|
| B1 `spy_voltarget` | Smaller drawdowns than SPY | A |
| B1 `spy_voltarget` | Sharpe ≥ SPY's | C (holdout failed) |
| R4-1 `core_portfolio` | Much smaller drawdowns | A |
| R4-1 `core_portfolio` | Higher excess Sharpe than SPY | B− (historical, bear-market only, failed holdout look #2) |
| R7-1 `core_growth` | More return at SPY-like risk | **C**: active +2.2%/yr [−1.5, +6.0], designed after seeing the core's history, no holdout |
| SM-1 | Beats IWM | C+ |
| SM-1 | Beats SPY | C |
| A1, R2-1 STMOM, R3-1, trend sleeve | Beats SPY | C |
| R3-2 | Beats SPY | B− (as the core) |


### R4-1 robustness gates before holdout look #2 (2026-10-31): ✅ both gates PASS

Pre-committed in ISSUES.md → Decisions (8faa59f) before any result; code and run spec committed (1a0a43a)
before the single run, `scripts/robustness_gates.py --log`. Full report: `reports/robustness/core_portfolio_gates.md`
(raw JSON beside it). **28 registry rows:** 6 `plateau`, 16 `robustness_intl`, 5 `robustness_deephist` (27 trials)
and the center as `rerun`. The registry now has 204 rows, N = 183. Plateau rows count toward N. No 2023+ data.
**Stricter amendment applied:** the coordinator's pre-committed rule (ISSUES.md) requires each Sharpe gate to pass
on rf = 0 Sharpe **and** on Sharpe in excess of T-bills (`CASH`/DTB3). Both gates pass both ways
(`scripts/robustness_gates_extra.py`, `excess_gates()`). Disclosure: the excess Sharpes had already been computed
as a descriptive add-on before the amendment arrived; the amendment only swaps the metric inside the same bars.

- **G-plateau ✅** (PRE_DEV 2007-02-28 → 2015, 10 bps; each knob ±25%, one at a time). Center Sharpe 0.796 /
  max DD −10.4%. Neighbors:
  - σ_target 12% / 20% (both B1 and R3-1): 0.731 / 0.794 Sharpe, −9.6% / −12.1% DD.
  - Budgets 70/30 / 50/50 (equity bucket vs trend sleeve, B1:R3-1 kept 2:1): 0.774 / 0.819, −12.0% / −9.3%.
  - Vol window 15 / 25 days: 0.802 / 0.828, −10.4% / −10.1%.

  Worst Sharpe ratio 0.92× (bar 0.8×), and on excess-of-T-bills Sharpe 0.644 vs center 0.717 = 0.90×; worst DD
  ratio 1.17× (bar 1.5×). Three of six neighbors beat the center: a flat surface, not a tuned peak. SPA over the 7-run family: p = 1.00 on raw excess vs SPY, 0.024 vol-matched. *(Audit 2026-11: 0.039 with the leverage financed at T-bills; the rf = 0 match flattered it.)*
- **G-international ✅** (frozen core with EWJ/EWG/EWU/EWC/EWA/EWL/EWQ in place of SPY in the B1 and R3-1
  sleeves, trend sleeve unchanged, US T-bills; USD view; 2000-01-03 → 2022-12-30, 10 bps). Core Sharpe beat the
  country's buy-and-hold in **7/7** (Japan 0.45 vs 0.15 … Canada 0.70 vs 0.37). Median max DD −15.0% vs −61.4%.
  2008: −1% to −7% vs −27% to −48%. Also 7/7 on excess-of-T-bills Sharpe (narrowest margin: Australia, 0.46
  vs 0.35). But **B1 alone** beat buy-and-hold in
  only 3/7 (median DD −41%), so the vol dial alone doesn't travel. The win comes from combining it with the
  multi-asset trend sleeve, which is the same US-listed sleeve in every country, so the seven tests aren't
  independent. Core CAGR was below buy-and-hold in Canada, Australia and Switzerland (and the US reference:
  core 0.77 / −12.8% / 5.8% vs SPY 0.41 / −55.2% / 6.3%).
- **Deep history 1970–1992 (report only):** a monthly proxy (data list below). B1/R3-1 use their actual daily
  rules on French daily data; the trend sleeve runs monthly on equity/bond/gold, and the allocator monthly.
  - **Core** 11.5% CAGR, 9.5% vol, −16.5% max DD vs **market** 11.4% / 16.6% / −46.5%, excess-of-cash Sharpe
    0.39 vs 0.28. The rf = 0 Sharpe is meaningless here: T-bills paid 7.8%/yr and score 9.0 on it.
  - **1973–74 bear:** core −9.0%, market −46.5%, B1 alone −41.0% (the vol dial barely de-risked a slow,
    moderately volatile bear), R3-1 −15.3%, trend sleeve +20.8%.
  - **Stagflation 1973–81, real CAGR:** core +0.2%, market −2.8%, 60/40 −3.5%.
  - **The whole excess-Sharpe gap comes from 1970–74:** T-bills plus gold during the bear. Gold contributed
    6.2%/yr of the sleeve's return then (roughly half of the core's 1970–74 return), and US persons couldn't
    legally own it until 1975. In 1975–81 and 1982–92 the core
    ties the market on excess Sharpe (0.43 vs 0.49; 0.52 vs 0.54) with ~60% of its vol and smaller drawdowns, at a
    lower CAGR (13% vs 16%).
  - B1 and R3-1 alone don't beat the market on excess Sharpe (0.27, 0.24 vs 0.28). Their modern-era rf = 0 edge
    is partly a low-rate artifact.
- **Correlated shocks (report only, not trials):** 60 quarterly base dates 2008–2022, 5 bps.
  - **Correlation-1 day** (SPY/EFA −8%, TLT −5%, IEF −3%, GLD −5%, DBC −6%): core shock-day loss median −5.5%,
    worst −6.9%, vs SPY −8.0%.
  - **2022-style month** (Sep-2022 moves over 21 sessions): core median −6.4%, worst −8.2%, vs SPY −9.2%.
  - So the core takes **~70% of SPY's loss** when everything falls together (vs ~0.4× SPY's everyday vol). The
    monthly/quarterly rules can't act within the month. This is the known weak spot: positive stock–bond
    correlation. Size the live core so a −7% day and a −8% month are tolerable.
- **Decision:** R4-1 may spend holdout look #2 (rule pre-committed: Sharpe ≥ B1's − 0.10 and max DD ≤ B1's),
  once the registered `core_portfolio` wrapper and parity test exist. The R3-2 blend's gates weren't needed.

**Data sources** (fetched 2026-10-31; re-verify the URLs by 2027-04-30; all free, cached under
`~/alpha-bot/data/cache/{longhist,deephist}/`, never committed):

- Yahoo chart API for EWJ, EWG, EWU, EWC, EWA, EWL, EWQ, EWN, EWD. All start 1996-03-18 and are clean, with no
  bad prints > ±25%; one EWD distribution date was repaired.
- [Ken French data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), monthly
  and daily `F-F_Research_Data_Factors`.
- [FRED DGS10](https://fred.stlouisfed.org/series/DGS10), DTB3 and CPIAUCSL.
- [datahub.io core/gold-prices](https://datahub.io/core/gold-prices), monthly averages, dollar-rounded. FRED's
  LBMA gold series were withdrawn in 2022, the Bundesbank gold API returned 404, and the World Bank Pink Sheet is
  xlsx-only (it would need a new dependency).

Proxy checks: the 10y par-bond proxy vs IEF 2002–2022 has monthly correlation 0.990 (2.9% vs 3.5%/yr). French
market vs SPY 1993–2022: 0.987. Monthly-average gold vs GLD: 0.59, with vol 13% vs 17% (averaging smooths), so the
gold trend signal is lagged one extra month.

### 🔧 Erratum (2026-11-01): holdout looks #1 and #2 recomputed with the harness fix. **Verdicts unchanged.**

The `with_initial_decision` bug (found by R6-1) could have left a strategy flat at the start of an
evaluation window. Both looks were recomputed on identical data with the fix applied. This is a
pure recomputation that mirrors `run_holdout`. `holdout_log.csv` is unchanged (verified by md5),
so it is **not** a new look.

| 10 bps, 2023-01-03 → 2026-10-30 | Sharpe (rf = 0), buggy → fixed | excess Sharpe | Max DD | Jan-2023 return |
|---|---|---|---|---|
| B1 | 1.344 → 1.337 | 1.002 → 0.996 | −16.0% | +5.8% → +5.5% |
| Core | 1.407 → 1.395 | 0.885 → 0.874 | −10.1% | +3.6% → +3.3% |
| SPY | 1.356 | 1.056 | −18.8% | +6.0% |

Both strategies were already invested going into 2023, because of earlier decisions inside the
warm-up. The fix only adds an explicit first-day rebalance, which costs a few bps. **Look #1
(B1): still FAIL. Look #2 (core): still FAIL.**

### 🔒 HOLDOUT look #2: R4-1 `core_portfolio` (2026-11-01): ❌ FAIL (narrowly, on excess Sharpe)

The pre-committed rule, including the stricter amendment added before the gates ran: Sharpe
≥ B1's − 0.10 **on both rf = 0 and excess-of-T-bills**, and max DD ≤ B1's, at 10 bps, over
2023-01-03 → 2026-10-30. Data: Alpaca SPY/EFA/IEF/TLT/GLD/DBC/BIL (BIL split repaired);
cash = BIL; the excess measure uses BIL daily returns as the T-bill rate. B1's figures are a
recomputation of look #1 on identical data (matches 1.344), not a new look.

| | CAGR | Sharpe (rf = 0) | Sharpe (excess of T-bills) | Max DD |
|---|---|---|---|---|
| Core | 12.3% | 1.407 ✅ (bar 1.244) | **0.885 ❌ (bar 0.902)** | −10.1% ✅ |
| B1 | 18.1% | 1.344 | 1.002 | −16.0% |
| SPY | 21.0% | 1.356 | 1.056 | −18.8% |

By year (core / SPY): 2023 +12.9/+25.8 · 2024 +16.8/+25.6 · 2025 +11.1/+18.0 ·
2026 YTD +6.7/+11.5. **Interpretation:** the core did what it was built for, with the
smallest drawdown (−10%). But in a strong 2023–26 bull market its large T-bill and
diversifier holdings cost return, and once cash interest is credited properly its
risk-adjusted edge disappears. The amendment is exactly what caught this; under rf = 0 alone
it would have "passed".

### Key results restated (excess-of-T-bill Sharpe)

**Run 2026-11-01. Restatement only: no new trials, no new registry rows, no new holdout look.**
Until now every Sharpe in this file used rf = 0 (the house convention). That flatters books that sit
partly in T-bills or short bonds: at a 5% T-bill yield, cash alone earns 5%/yr with almost no
volatility (Round 5 showed it). "Sharpe xT-bill" below is mean(r − rf) / std(r − rf) · √252 with rf =
the daily 3-month T-bill return (longhist `CASH`, FRED DTB3; `data/riskfree.py`). In plain English:
return per unit of risk, after counting the interest cash earns. From now on `compute_metrics`,
the research / holdout CLIs, the registry (`sharpe_excess` column), the paper report and the weekly
digest show both figures.

Sources: the registry's saved daily returns (`returns_hash`), all 5 bps, longhist data (Yahoo
total return + DTB3). No reruns were needed. SPY = buy-and-hold over the same days, same data.
Holdout look #1 = a pure recomputation of the already-logged look (cached Alpaca SPY+BIL, 10 bps,
same code path as `run_holdout` but nothing appended to `research/holdout_log.csv`). It reproduces
the logged Sharpe 1.3443 / 1.3561, CAGR and max DD exactly.

| Strategy | DEV 2016–22: Sharpe rf 0 | DEV: Sharpe xT-bill | PRE_DEV 2007-02-28 → 2015: rf 0 | PRE_DEV: xT-bill |
|---|---|---|---|---|
| B1 `spy_voltarget` | 0.755 (+0.08) | 0.672 (+0.06) | 0.587 (+0.18) | 0.542 (+0.17) |
| R3-1 `spy_carver` | 0.755 (+0.08) | 0.654 (+0.04) | 0.651 (+0.25) | 0.593 (+0.22) |
| R3-2 `b1_trend_blend` | 0.902 (+0.23) | 0.750 (+0.14) | 0.788 (+0.38) | 0.710 (+0.34) |
| R4-1 `core_portfolio` | 0.899 (+0.23) | 0.751 (+0.14) | 0.819 (+0.42) | 0.740 (+0.37) |
| C2 `b1_gold` | 0.878 (+0.21) | 0.776 (+0.16) | 0.650 (+0.25)¹ | 0.598 (+0.23)¹ |
| **SPY** | **0.672** | **0.614** | **0.404** | **0.375** |

(+x) = minus SPY's figure on the same convention. Mean T-bill rate: 1.1%/yr in DEV, 0.6%/yr in
2007–15. ¹ C2 was only run from 2005-01-03; this is that run's returns from 2007-03-01 on (SPY on that
slice: 0.399 / 0.369). On its registered 2005–15 window C2 is 0.742 / 0.628 vs B1 0.625 / 0.526 and
SPY 0.441 / 0.375.

Longer windows and the holdout:

| Window | Curve | Sharpe rf 0 | Sharpe xT-bill | Mean T-bill |
|---|---|---|---|---|
| PRE_DEV 1993-01-29 → 2015 | B1 | 0.626 (+0.08) | 0.433 (**+0.03**) | 2.7%/yr |
| | R4-1 core (exploration row) | 0.986 (+0.44) | 0.652 (+0.24) | |
| | SPY | 0.548 | 0.407 | |
| PRE_DEV 2008-01-02 → 2015 | R3-2 blend | 0.748 (+0.35) | 0.717 (+0.33) | 0.2%/yr |
| | B1 | 0.598 (+0.20) | 0.581 (+0.19) | |
| | SPY | 0.398 | 0.387 | |
| DEV, Alpaca data (B1's registered row, 2016-02-02 →) | B1 | 0.795 (+0.07) | 0.711 (+0.05) | 1.1%/yr |
| | SPY | 0.722 | 0.662 | |
| **HOLDOUT look #1**, 2023-01-03 → 2026-10-30, 10 bps | B1 | 1.344 (**−0.012**) | 0.990 (**−0.056**) | 4.6%/yr |
| | SPY | 1.356 | 1.045 | |

Holdout with BIL's total return as the risk-free rate instead of DTB3: B1 1.002 vs SPY 1.056 (−0.054).
B1 held about 4% BIL on average over the holdout.

**Takeaway: which "beats SPY risk-adjusted" claims survive?**
- **Every in-sample "Sharpe above SPY's" claim survives on the excess basis, but smaller.** On DEV,
  the edge of the bond- and cash-heavy books (R3-2 blend, R4-1 core) shrinks by about 40%, from
  +0.23 to +0.14. C2 shrinks least (+0.21 to +0.16) because it holds gold rather than T-bills. B1
  and R3-1 keep a thin edge (+0.06, +0.04). In 2007–15, with T-bills near zero, the edges barely
  move (+0.17 to +0.37).
- **The 1993–2015 claims lose the most**, because T-bills paid 5% in the 1990s: B1's edge over SPY
  almost disappears (+0.08 to +0.03), and R4-1's halves (+0.44 to +0.24). The Round 5 crash
  rehearsal saw the same thing for the broad sleeve.
- **B1's holdout shortfall gets bigger:** −0.012 at rf = 0 becomes −0.056 net of T-bills (4.6%/yr).
  The look #1 verdict (FAIL) doesn't change. It's now clearer than "narrowly".
- **What this doesn't change:** none of these were ever established as "beats SPY" on return.
  Hansen SPA vs SPY on excess-over-SPY returns is p = 1.00 for the whole round-3/4 ETF family
  (Round 4). Only the ex-post vol-matched version (p = 0.037, not implementable without leverage; *at rf = 0: financed at
  T-bills the whole-family figure is 0.063 for 2007–15, see the audit erratum*)
  supports a risk-adjusted edge, and it was computed at rf = 0. Every candidate earns a lower CAGR
  than SPY in DEV (B1 9.6%, C2 9.5%, R3-1 8.0%, R3-2 / R4-1 about 6.6–6.7%, vs 11.6%). The honest claim is still "about the same
  or better return per unit of risk, with much smaller drawdowns", and from now on it's stated net
  of T-bills. Per the gate amendment (ISSUES.md), holdout look #2 must pass on both conventions.

Limitations: the T-bill series is the 3-month secondary-market rate (DTB3, bond-equivalent, accrued on
calendar days). A retail cash sweep or BIL earns a little less (BIL's net-of-fee return was about
0.2 pp/yr lower over the holdout). The restatement uses saved 5-bps returns, while the gates use 10 bps.
At 10 bps every Sharpe is about 0.01–0.03 lower, and the deltas vs SPY barely change. The C2 2007 slice
starts already invested, so it skips about one day of entry costs. Registry backfill: 86 of 223 rows
(every row with saved returns) now carry `sharpe_excess`. The other 137 rows (older trials without
saved series, stock and intraday rows) stay blank and would need deterministic reruns to fill.

### 🔒 HOLDOUT look #1: B1 `spy_voltarget` (2026-10-31): ❌ FAIL (narrowly)

The pre-committed rule was **Sharpe ≥ SPY's AND max DD smaller, at 10 bps**, over
2023-01-03 → 2026-10-30 (Alpaca SPY+BIL with the BIL split repaired and the SPY
total-return patch, via `backtest/holdout.run_holdout`; logged in
`research/holdout_log.csv`).

*Restated 2026-11-01 (recomputed from the same data, no new look; see "Key results restated"):
in excess of T-bills (4.6%/yr over the holdout) the Sharpe is B1 0.990 vs SPY 1.045, so the
shortfall is −0.056 rather than −0.012. The verdict is unchanged.*

| | CAGR | Sharpe | Max DD | Vol |
|---|---|---|---|---|
| B1 | 18.1% | **1.344** | **−16.0%** | 13.0% |
| SPY | 21.0% | 1.356 | −18.8% | 14.9% |

By year (B1 / SPY): 2023 +25.0/+25.8 · 2024 +24.0/+25.6 · 2025 +11.2/+18.0 ·
2026 YTD +10.1/+11.5. The drawdown condition passed, but **Sharpe fell short by 0.012**, so
the rule fails. Interpretation: a strong, mostly calm bull market is B1's worst case. It
stayed close to SPY's risk-adjusted return with a smaller drawdown, which is consistent
with its purpose (drawdown control, an expected live Sharpe edge of about 0), but it
didn't clear the bar. **No re-tuning.** Per the sequential holdout rule (ISSUES.md), the next
candidate in line (R4-1 core portfolio) is eligible for look #2 once its registered
wrapper and parity test exist. *(Built 2026-10-31: `core_portfolio` is a registered strategy with exact
parity to `core_portfolio()` on PRE_DEV and DEV. Holdout look #2 not run yet.)*


### Stress rehearsals: B1 vs SPY on 1980–2022 (2026-10-31, not trials)

Crash rehearsals with `backtest/stress.py` (`scripts/stress_rehearsal.py`). Full tables are in
`reports/stress/spy_voltarget.md` and `reports/stress/spy_buy_hold.md`. B1 = `spy_voltarget` with
its frozen params (σ* 16%, 20-day vol, 0.10 band), cash in `longhist` `CASH`, 5 bps. SPY = Yahoo
total return, extended with VFINX before 1993-01-29. **These are rehearsals, not trials.** Nothing
was selected or tuned and nothing went into `research/trials.csv`. The 1980–1992 rows are new
out-of-DEV data, but they're read here as risk description, not as a gate.

| Period | B1 CAGR / Sharpe / Max DD | SPY CAGR / Sharpe / Max DD | Longest underwater, B1 / SPY (sessions) |
|---|---|---|---|
| 1980-01 → 2022-12 (full) | 9.4% / 0.72 / −44.9% | 10.4% / 0.64 / −55.2% | 1,609 / 1,656 |
| 1980–1992 (VFINX proxy) | 12.1% / 0.88 / −25.9% | 12.6% / 0.80 / −33.1% | 509 / 472 |
| 1993–2015 (PRE_DEV, matches the gate) | 8.0% / 0.63 / −44.9% | 9.0% / 0.55 / −55.2% | 1,609 / 1,656 |
| 2016–2022 (DEV, Yahoo data) | 9.7% / 0.76 / −19.5% | 11.6% / 0.67 / −33.7% | 250 / 250 |

**Historical episodes** (return and max drawdown inside the window; recovery = sessions from the
trough back to the pre-episode high):

| Episode | B1 return | B1 max DD | B1 recover | SPY return | SPY max DD | SPY recover |
|---|---|---|---|---|---|---|
| 1987-10 crash (08-25 → 12-04) | −25.6% | −25.9% | 396 | −32.9% | −33.1% | 401 |
| 2000–02 dot-com | −43.0% | −43.8% | 1,085 | −47.2% | −47.5% | 1,020 |
| 2008 GFC (2007-10-09 → 2009-03-09) | −34.5% | −35.1% | 460 | −54.8% | −55.2% | 869 |
| 2011-08 debt ceiling | −15.2% | −16.0% | 111 | −17.5% | −18.4% | 85 |
| 2015-08 China deval | −7.9% | −9.9% | 48 | −9.1% | −11.1% | 48 |
| 2018-Q4 | −14.9% | −15.5% | 84 | −18.7% | −19.3% | 75 |
| 2020-02/03 COVID | −19.1% | −19.5% | 113 | −33.4% | −33.7% | 97 |
| 2022 bear (→ 10-12) | −18.8% | −19.3% | not by 2022-12 | −24.1% | −24.5% | not by 2022-12 |

**Synthetic shocks** were injected into SPY on three calm base dates (1995-06-01, 2005-06-01,
2017-06-01; B1 was 95–100% invested going in), and B1 was re-run on the shocked path. The ranges
below are across those dates. *Impact* is the shocked minus the unshocked 63-session return.

| Shock | B1 impact | SPY impact | B1 max DD | SPY max DD | B1 / SPY recover (sessions) |
|---|---|---|---|---|---|
| −10% gap at the open | −9.8 to −11.5% | −10.2 to −10.6% | −9.6 to −10.4% | −9.9 to −11.0% | 118–199 / 99–200 |
| −20% gap at the open | −19.5 to −22.0% | −20.3 to −21.1% | −19.1 to −20.0% | −19.9 to −20.9% | 242–532 / 178–476 |
| Five −3% days | −12.8 to −13.9% | −14.4 to −14.9% | −12.6 to −13.5% | −14.0 to −15.1% | 126–334 / 131–346 |
| Vol spike ±4%/day for 20 days, no trend | −1.8 to +0.2% | 0.0% | −3.4 to −3.6% | −5.0 to −5.8% | 1 / 1 |
| −20% flash crash at the open, close unchanged, on a non-trade day | 0.0% | 0.0% | — | — | — |
| **−20% flash crash at the open on a B1 fill day** | **−2.3 to −3.2%** (B1 sold 22–33% of equity at the crashed open) | n/a (B&H doesn't trade) | −3.2 to −7.1% | — | 13–44 / 1–3 |
| −10% intraday flash crash (low only) | 0.0% | 0.0% | — | — | — |

**Monte Carlo** (B1 daily returns 1980–2022, circular block bootstrap, 21-session blocks, 10,000
paths, seed 0). For max DD, p99 is the 1-in-100 bad drawdown. For underwater (the longest run
below the high), pXX is the XX-th percentile in sessions. SPY is in brackets.

| Horizon | Max DD p50 | p90 | p95 | p99 | Underwater p50 | p95 | p99 |
|---|---|---|---|---|---|---|---|
| 63 sessions (1 quarter) | −5.3% [−6.3%] | −11.0% [−13.4%] | −13.0% [−16.8%] | **−19.0%** [−29.0%] | 29 [29] | 62 [62] | 63 [63] |
| 126 | −7.8% [−9.2%] | −14.5% [−18.7%] | −17.1% [−23.6%] | **−24.1%** [−32.7%] | 57 [57] | 122 [122] | 126 [126] |
| 252 (1 year) | −10.8% [−13.0%] | −19.2% [−25.8%] | −23.0% [−30.7%] | **−29.5%** [−39.0%] | 107 [107] | 241 [242] | 252 [252] |
| 756 (3 years) | −16.7% [−21.4%] | −27.7% [−35.8%] | −31.8% [−40.9%] | **−40.0%** [−50.4%] | 265 [273] | 673 [689] | **749** [751] |
| 1,260 (5 years) | −19.9% [−26.0%] | −31.0% [−40.1%] | −35.0% [−45.2%] | **−43.0%** [−54.8%] | 379 [400] | 997 [1,044] | **1,211** [1,225] |

**What it means for the bot:**
- **Vol targeting cuts fast crashes, not gaps or slow bears.** B1 lost −34.5% vs −54.8% in 2008
  (and recovered in 460 vs 869 sessions) and −19.1% vs −33.4% in the COVID crash. But it fell
  43% in 2000–02, recovered *later* than SPY there, and took the full hit of any overnight gap,
  because it can only react after the move. After a −20% gap it de-risks and then recovers more
  slowly than SPY (up to 532 vs 476 sessions).
- **The real execution risk is the open fill.** The engine (and a market-on-open order) fills at
  the open, so a flash crash at the open on a day B1 trades locks in the crash on the traded
  slice: −2.3 to −3.2% of equity in one day, with SPY B&H untouched. Live orders should not be plain
  market-on-open. Use limit orders collared to the prior close (or MOC) and skip/retry when the
  open is more than X% from the prior close (backlog item). An intraday-only flash crash can't
  touch a daily-bar strategy.
- **1987 limitation:** before 1993 the "SPY" series is VFINX NAV (open = close), so fills land at
  the next close. B1 entered 1987-10-19 at 70% exposure. Its 10-16 decision to cut was filled at the
  10-19 *close*, and its 10-20 cut to 21% was filled near the low, so it missed part of the
  rebound. A real ETF could have sold at the 10-19 open, which was itself far down (many NYSE stocks
  didn't open for an hour). Treat the 1987 row as roughly right, not exact. A few VFINX days show
  exactly 0.0% returns (likely stale NAV records). Their effect is small.
- **Draft kill/demotion thresholds for B1**, applied at the quarterly review only (see *How professional
  quant funds work*). Demote if the drawdown since deployment, measured over the elapsed
  horizon, is worse than the p99 above (−19% in a quarter, −29.5% in a year, −40% in three years),
  **or** the longest underwater stretch exceeds 749 sessions (3y) / 1,211 sessions (5y).
  Underwater percentiles saturate at horizons ≤ 1 year (p95–p99 = the whole window), so they're
  useless as short-horizon triggers. The draft row is in `portfolio/deployments.py`; nothing is
  recorded in `research/deployments.csv` until B1 actually goes to paper.
- **Bootstrap caveat:** 21-session blocks keep monthly vol clustering but break multi-year regimes,
  so the 3–5-year tails (a 2000–02-style bear) are probably too mild. Real B1 did −44.9% in
  2000–02, which is past the 5-year p99 (−43%). For long horizons, read p99 as a floor, not a
  ceiling.

### B1 pre-2016 robustness gate (2026-10-31, rule pre-committed in ISSUES.md)

B1 `spy_voltarget` over PRE_DEV 1993-03 → 2015-12, with cash in `longhist` CASH (T-bills),
vs SPY buy-and-hold:

| Slippage | CAGR | Sharpe | Max DD | Turnover/yr | SPY CAGR | SPY Sharpe | SPY Max DD |
|---|---|---|---|---|---|---|---|
| 5 bps | 8.0% | **0.63** | **−44.9%** | 2.5× | 8.9% | 0.55 | −55.2% |
| 10 bps | 7.9% | **0.62** | **−45.3%** | 2.5× | 8.9% | 0.55 | −55.2% |

**✅ PASS:** Sharpe is higher and drawdown smaller at both cost levels. This is consistent
with DEV: about 1 point/yr less CAGR in exchange for better risk-adjusted returns. Note
that B1 still fell about 45% across 2000–02 and 2008. Vol targeting cushions slow bear
markets but doesn't prevent them. (Faber's 10-month SMA cut 2008 to −10% in the sanity
run, which is a different trade-off.)


> Our own experiments. Before re-running one, check here. Every row assumes 5 bps
> slippage, $100k starting capital, and Alpaca SIP daily bars adjusted for splits and
> dividends.

| Date run | Strategy | Universe | Period | CAGR | Sharpe | Max DD | vs SPY B&H (14.7% CAGR, 0.88 Sharpe, −33.8% DD) |
|---|---|---|---|---|---|---|---|
| 2026-10-31 | `trend_sma` (200d) | SPY | 2016-01 → 2026-10 | 9.7% | 0.84 | −22.1% | ❌ Lower return and slightly lower Sharpe. Smaller drawdown |
| 2026-10-31 | `trend_sma` (200d) | SPY, QQQ, IWM, EFA, TLT, GLD (1/6 each) | 2016-01 → 2026-10 | 7.4% | 0.90 | −13.1% | ≈ Sharpe edge of 0.02, which is noise. Less than half SPY's return. Drawdown about ⅓ of SPY's |

| 2026-10-31 | `momentum_12_1` top 50, monthly, equal weight (**pipeline smoke test**, not a candidate) | Monthly top-500 liquid US stocks, survivorship-aware | DEV 2017-01-31 → 2022-12 | 18.7% | 0.68 | −42.6% | ≈ vs SPY's 11.0% CAGR, 0.63 Sharpe, −33.8% DD over the same window. Higher return, but the Sharpe edge is noise: it's almost all 2020 (+72% vs +19%). It lagged badly in 2017 (+6% vs +19%). Beta 1.17, volatility 33%, turnover 7.3×/yr. PSR 0.95, DSR 0.95 with 3 registry trials |

**PRE_DEV sanity runs (2026-10-31, `scripts/longhist_checks.py sanity --log`, logged as
`robustness_predev`, 3 trials).** These check the long-history data; none is a candidate.
SPY uses Yahoo total return with 5 bps slippage. The common window is 1993-11-11 →
2015-12-31 (after both warm-ups). Sharpe uses rf = 0 (house convention); T-bills averaged
2.7%/yr over the window.

| Strategy | CAGR | Sharpe | Max DD | DD 2000–02 | DD 2007–09 | 2000 / 2001 / 2002 | 2008 |
|---|---|---|---|---|---|---|---|
| SPY buy & hold | 8.9% | 0.54 | −55.2% | −47.5% | −55.2% | −9.7% / −11.8% / −21.6% | −36.8% |
| Faber 10-month SMA: SPY, else 3-month T-bill (monthly) | 10.1% | 0.81 | −20.2% | −11.4% | −9.9% | +0.4% / +3.6% / −4.3% | +1.5% |
| `trend_sma` 200d: SPY, else 0% cash (daily, reference engine) | 6.8% | 0.59 | −28.6% | −23.0% | −22.8% | −15.6% / 0.0% / −6.2% | −4.1% |

SPY B&H over the full PRE_DEV window (from 1993-01-29): 8.9% CAGR, Sharpe 0.55, −55.2% DD.
Excess-of-T-bill Sharpe: SPY 0.40, Faber 0.60 (49 trades, 2.2×/yr turnover). These match the
literature (Faber 2007: about the same return with about a third of the drawdown), so the
data behave. They also show why DEV alone can mislead. The daily 200d filter, which lost to
SPY over 2016–2026, cut the 2000–02 and 2008 drawdowns by more than half. It still trailed
SPY's CAGR by 2.1 pp/yr because of whipsaws and 0% cash. The monthly version with T-bill cash
beat SPY on both CAGR and Sharpe in this window. That is **not** evidence for adopting it:
this was one pre-specified check, and 1993–2015 contains two of the largest bear markets on
record, which flatters any trend filter.

The smoke test is logged three times in `research/trials.csv`. Row 1 ran on data before
adjustment repairs (Sharpe 0.66). Row 2 was the fixed data (0.68). Row 3 was the fixed
"auto" start date (0.68). They count as three trials.
