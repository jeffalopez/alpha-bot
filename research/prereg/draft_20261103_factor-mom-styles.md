---
schema: 1
id: factor-mom-styles
kind: exploration
family: factor_mom
strategy: alpha_bot.strategies.rq_factor_mom_styles:FactorMomStyles
params: {styles: [VIVAX, VIGRX, NAESX, VISVX], market_symbol: SPY, lookback: 252, rule: tsfm}
free_params: [lookback]
plateau: true
data: {source: longhist, symbols: [SPY, VIVAX, VIGRX, NAESX, VISVX, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: excess
windows:
  - {name: PRE_DEV, start: 1993-11-30, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: static, strategy: alpha_bot.strategies.rq_factor_mom_styles:FactorMomStyles, params: {styles: [VIVAX, VIGRX, NAESX, VISVX], market_symbol: SPY, lookback: 252, rule: static}}
bars:
  # PRE_DEV 1993-11-30 -> 2015-12-31 at 10 bps (the gate). DEV is a report (style returns 2016-2022 known in outline; VLUE seen in C1).
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: static.sharpe_tbill}
  - {window: PRE_DEV, metric: cagr, op: ">=", ref: static.cagr}
  - {window: PRE_DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  DRAFT 2026-11-03 (whole-internet sweep, research agent, Mac; sources in research/topics/sweep_2026-11.md).
  Time-series factor momentum (Ehsani-Linnainmaa JF 2022: the average factor earns 1 bp/month after a losing year
  and 53 bp after a winning year) made long-only with Vanguard style index funds: each of N style sleeves holds its
  fund when the fund's 12-month total return beats SPY's, else SPY. Comparator = the same sleeves always holding
  the style funds (static equal weight), so the bar isolates the momentum rule from the style premia. 1 free param
  (lookback, literature default 252 sessions = one year; plateau 189/315). Prior: probably fails (P(pass) ~15%).
---
# Pre-registration DRAFT: FACTOR-MOM-STYLES, time-series factor momentum on style index funds (EXPLORATION)

**Status: DRAFT, 2026-11-03. Not registered.** The research engineer copies this file to
`research/prereg/factor-mom-styles.md` on branch `research/factor-mom-styles`, re-checks every date and number,
writes the strategy module and its tests (§4), confirms §10's row count from the runner's dry run, schema-checks it
(`python -m alpha_bot.research.runner validate`) and commits the prereg **alone** before anything else. Bars may
only be made stricter. Nothing is run from this draft.

Registered: <engineer: date of the prereg commit>, before any result. **Results seen so far for this idea:** none
by us on any window. Disclosed prior knowledge (not evidence): C1 (`research/prereg/c1_factor_etf.md`) saw the
factor ETFs QUAL/USMV/MTUM (and VLUE's history) on DEV; the broad 2016–2022 growth-over-value outcome is common
knowledge, so DEV is a report and PRE_DEV is the gate. Only first-bar dates of the four funds were looked at
(VIVAX/VIGRX 1992-10-30, NAESX 1980-01-02, VISVX 1998-05-21), no returns.

## 1. Hypothesis
At each month-end, splitting the book equally across the available style sleeves (value VIVAX, growth VIGRX, small
NAESX, small value VISVX once it has a year of history), each sleeve holding its style fund if the fund's trailing
12-month total return exceeds SPY's and SPY otherwise, beats both SPY and the static equal-weight style mix on
excess-of-T-bill Sharpe over 1993-11 → 2015-12 after 10 bps per side. Expected effect: +0.0 to +0.05 Sharpe and
−0.5 to +0.7 pp/yr CAGR vs the static mix; vs SPY ≈ 0.

## 2. Causal mechanism: who pays us, and why
- Factor returns are positively autocorrelated at the one-year horizon (Ehsani-Linnainmaa JF 2022; Arnott-Kalesnik-
  Linnainmaa RFS 2023 find cross-sectional factor momentum too). Proposed causes: slow-moving capital and style
  investors who chase or abandon styles with a lag (Barberis-Shleifer 2003 style investing) [B].
- Who pays: style investors who keep allocations to a style through long losing streaks, or switch late.
- Why it may not survive: a style *fund* is mostly market beta (≈ 1/3 to 1/2 of a long-short factor's active
  exposure), so the timing gain is diluted; international replications are mixed (Cakici-Fieberg-Metko-Zaremba:
  factor momentum does not robustly subsume stock momentum in 51 countries) [B]; the published samples end ≈ 2016.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Factor autocorrelation over 1963–2016 subperiods (Ehsani-Linnainmaa 2022; AKL 2023) [B, in-sample] |
| Pervasive | 22 US factors (E-L), international factors mixed (Cakici et al.) [B/C] |
| Robust | 1 free param at the literature default (one year); plateau 189/315 sessions |
| Investable | Index funds/ETFs (VTV/VUG/VB/VBR live); a sleeve flips a few times a year; speed limit is a bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Code** (new, `strategies/rq_factor_mom_styles.py::FactorMomStyles`, `name = "factor_mom_styles"`, modelled on
  `rq_gem_dual_mom.py`): `default_params = {styles: [VIVAX, VIGRX, NAESX, VISVX], market_symbol: SPY,
  lookback: 252, rule: tsfm}`. At each month-end close t (`library.month_end_decisions`): R_x = close_t /
  close_{t−lookback} − 1 on total-return closes for SPY and each style. Eligible styles = those with both closes
  present. Each eligible style gets weight 1/N_eligible; with `rule: tsfm` that weight goes to the style if
  R_style > R_SPY, else to SPY; with `rule: static` it always goes to the style. No eligible style → 100% SPY.
  Rows before the first decision are 0. Held to the next month-end (`hold_between`); the engine fills at the next
  open. Causal: row t uses closes ≤ t.
- Tests: synthetic panel where one style beats SPY over the lookback → that sleeve holds the style; a style with NaN
  history is ignored and the weights re-normalise; truncating the data mid-month leaves earlier rows unchanged;
  `rule: static` gives 1/N in every style.
- Free parameters: `lookback` = 252 sessions (E-L's "prior year"). Costs: 10 bps gate; 5 and 20 bps stress.
- Data caveats (disclosed): Vanguard fund NAV total returns (net of 0.1–0.3% fees: conservative); the funds' indexes
  changed (S&P/Barra → MSCI 2003 → CRSP 2013; NAESX Russell 2000 → MSCI 2003 → CRSP 2013). SPY = VFINX before 1993-01-29.
- Command: `python -m alpha_bot.research.runner run research/prereg/factor-mom-styles.md`.

## 5. Plateau test
`lookback` at 189 and 315 sessions (logged trials); each must also clear the PRE_DEV Sharpe-vs-static bar minus 0.05.

## 6. Primary metric
Excess-of-T-bill Sharpe vs the static style mix and vs SPY on PRE_DEV. Secondary: CAGR, max DD, switches per year,
share of sleeve-months in the style, per-style hit rate.

## 7. Pass bars (all decided now; front matter)
PRE_DEV 1993-11-30 → 2015-12-31 at 10 bps: Sharpe(T-bill excess) > SPY's and > the static mix's; CAGR ≥ the static
mix's; raw family SPA p ≤ 0.10 (return claim vs SPY); speed limit at 10 bps (excess basis) passes. DEV is a report.
PASS needs every bar.

## 8. Data windows
PRE_DEV 1993-11-30 → 2015-12-31 (first decision needs one year of VIVAX/VIGRX history); DEV 2016–2022 report.
**Holdout (2023+) never touched.**

## 9. Track
Exploration. A PASS would justify only a forward virtual series and a later prereg of a style-tilt overlay on the
core's equity leg; it changes no live config.

## 10. Trial accounting
Expected rows: PRE_DEV main 3 (10, 5, 20 bps) + plateau 2 + DEV 1 = 6 trials, plus comparator rows (rerun kind).
Family `factor_mom` (new).
