# Pre-registration: FX-2026-11 forward exam ("paper exam") for the live-money candidates (CONFIRMATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. Both one-time history tests ("holdout looks") failed, and our rules forbid a third look, so under the old gate no strategy could ever go live.
2. This file replaces that test with a "paper exam": each candidate trades on paper from Mon 2026-11-02, and the pass rules below were written down *before* any of those trades exist.
3. The exam checks what a few months *can* show: the bot trades exactly like its simulator, behaves like its history (risk level, trading, crash cushion), and isn't quietly earning less than its own model.
4. It does **not** check "beats SPY". Over months, or even a couple of years, that comparison is mostly luck, so we report it but never pass or fail on it.
5. The earliest possible pass is **2027-05-06** (about 6 months). Passing only makes a strategy *eligible*: real money still needs every other go-live gate and your explicit "go" (GO_LIVE G9).

Registered: **2026-11-01 (UTC), before any forward data exists.** The first execute runs are Mon 2026-11-02 12:50
UTC, and the first fills come at that day's 09:30 ET open. Nothing below may change after a forward result is seen.
Amendments are allowed only before the first fill, must be dated, and may only make the bars stricter.

**Results seen so far (so the reader can discount):** for B1 and R4-1, all of DEV, PRE_DEV and the holdout
(look #1 B1 FAIL, look #2 R4-1 FAIL; `research/holdout_log.csv`). For R7-1, DEV and PRE_DEV, with 2023+ never
evaluated (its prereg §0). The thresholds below come **only from PRE_DEV (1993-01-29 → 2015-12-31) and DEV
(2016-01-04 → 2022-12-30)**. They were computed by `research/prereg/forward_exam_2026-11_calibration.py`, with
output in `forward_exam_2026-11_calibration.json` and nothing from 2023 or later loaded. That script re-runs
the frozen registered specs at 10 bps. Its Sharpe check reproduces the registry exactly (B1 0.6173 / 0.7452,
core 0.9654 / 0.8745, growth 0.6264 / 0.7183), so it adds no trials.

## 1. Hypothesis

These are not new edge hypotheses. They are falsifiable implementation-and-behavior claims, the only kind a
6–24-month sample can test:
- **H1 (fidelity):** the paper book is the backtest. Paper fills and equity match the simulator to within the
  GO_LIVE G3 bounds, and the paper strategy's target weights match the research code's weights on the same days.
- **H2 (behaves as designed):** realized volatility, turnover and exposure fall inside the bands the backtest
  predicts for the same market regime. In any forward SPY fall of ≥ 10%, the drawdown stays within a pre-set
  fraction of SPY's. That fraction is the grade-A claim for B1 and the core
  (`research/audit/2026-11_own_research_audit.md` §3).
- **H3 (no breakage):** forward returns are not materially below the strategy's own research simulation on the
  same days.

**Not hypothesized:** that any candidate beats SPY. The audit grades that claim C/B− for all three, and the
risk-adjusted edge comes from 2000–02 and 2008. §7 shows why a short window can't decide it.

## 2. Why this replaces the holdout gate (mechanism of the test, not of the edge)

- GO_LIVE G1 required a pre-registered holdout pass. B1 failed look #1 (Sharpe 1.344 vs SPY 1.356) and R4-1
  failed look #2 (its pre-committed excess-of-T-bill Sharpe bar vs B1). CLAUDE.md §6 and ISSUES.md → Decisions (2026-11-01) forbid further
  looks for the vol-target/trend family, which includes R7-1. As written, G1 can never pass again.
- Forward paper data is the only untouched out-of-sample data left, and it arrives from now on. A pre-registered
  exam on it is the honest replacement. It is single-shot (§8), its thresholds are fixed now from history, and
  nothing can be tuned on it (§9).
- What it can and cannot establish: 126 sessions give a Sharpe standard error of about 1.4. They cannot
  separate a +0.3 Sharpe edge from luck (`monitor/drift.py`: that takes decades). They *can* catch a broken
  implementation, a strategy that no longer behaves like its model, and a large shortfall against its own
  simulation. Going live on this exam therefore means betting on the **crash-protection** claim (grade A) at an
  expected cost in bull markets, **not** on a proven edge. Part A of GO_LIVE and the ISSUES.md decision say so.

## 3. Berkin-Swedroe criteria

Not applicable: no new signal. The candidates' own preregs carry them (B1: RESEARCH.md / ISSUES.md records;
`round4_core_portfolio.md`; `round7_growth.md`).

## 4. Exact spec (frozen)

| Candidate | Slot (account) | Strategy, params | Order policy | Forward clock: day 0 |
|---|---|---|---|---|
| **B1** | slot1 (PA33TQDMN) | `spy_voltarget` {σ* 0.16, vol_window 20, band 0.10, cash BIL} | collar 2% | close of the slot's first fill session (scheduled 2026-11-02) |
| **R4-1 core** | slot8 (PA3SWK4K4) | `core_portfolio` {cash BIL, fdm 1.131574531594665} | collar 2% | same rule (scheduled 2026-11-02) |
| **R7-1 growth** | slot5 (PA3TDVDQG) | `core_growth` {cash BIL; σ* 20%, gross cap 2.5, 63-day vol} | collar 5% | same rule (scheduled 2026-11-02) |
| control | slot9 (PA3KSYXFK) | `buy_and_hold` SPY | collar 2% | same rule |

- Specs are exactly as in `config/paper_slots.yml` at this commit. **Any strategy or parameter change ends that
  candidate's exam** (§9). Engine/order-code bug fixes are not strategy changes (§8.3).
- **Free parameters: 0.** Every threshold below is a fixed function of the PRE_DEV + DEV distributions (cited
  numbers) or of the existing GO_LIVE G3 bounds.
- **Sessions** = NYSE sessions after day 0. Session 63 = 2027-02-03, session 126 = **2027-05-05**,
  session 252 = 2027-11-03, session 504 = 2028-11-02 (if every first fill lands on 2026-11-02; otherwise shift
  per slot).
- **Data for the evaluation:** paper equity, orders and decision logs (`reports/<slot>/`, `state/<slot>/`).
  Alpaca daily bars: split-adjusted for the shadow test (`execution/shadow.py`) and total-return
  (`adjustment=all`) for the research re-run and for SPY. SPY total return is the benchmark (Alpaca, patched for
  missed distributions as in `holdout.py`). Dividends paper accounts don't receive are added back to paper
  equity (Σ held shares × cash dividend on each ex-date) wherever paper is compared with a total-return series.
- **Research re-run** ("own simulation"): the frozen strategy run through `backtest/vector.run_vector_backtest`
  at 5 bps, with the registered band, on total-return bars, over the forward sessions. It starts from the paper
  slot's day-0 weights and computes its own decisions from data ≤ t. Lookback is the slot's `lookback`.
- **Evaluator:** `scripts/forward_exam.py` (to be written, tested on synthetic data and committed **before
  session 126**; it implements this file and may not change any number in it). Until then the weekly monitor
  numbers are informational only.

## 5. Section A: implementation fidelity (G3 numbers reused; each must pass)

Measured over the whole exam window (sessions 1–126), per candidate:

| # | Metric | Pass bound | Source of the bound |
|---|---|---|---|
| A1 | Paper vs shadow simulator: annualized tracking error | ≤ 100 bps | GO_LIVE G3 |
| A2 | Paper vs shadow simulator: cumulative gap | within ±0.50% | G3 |
| A3 | 5-session change of that gap | never > 2.0% (the `drift.py` HALT_SAFE tracking break) | G3 "no 5-session break" |
| A4 | Notional-weighted mean fill slippage vs official open | ≤ 5 bps | G3 (backtest assumption) |
| A5 | Fills worse than 25 bps | each explained in writing (ISSUES.md) with a cause that isn't "the strategy" | G3 |
| A6 | **Signal fidelity:** paper target weights vs research-code weights on the same decision dates (both from data ≤ t) | \|Δw\| ≤ 2 pts per symbol on ≥ 95% of decision dates. Every trade/no-trade disagreement explained (band edge or data difference) | B1's weight is 0.16/σ̂, so a 1% relative difference in estimated vol between data sources moves it by ≤ 1 pt. 2 pts allows two such differences and stays far inside the 10% band |
| A7 | Research re-run vs dividend-adjusted paper: annualized TE | B1 ≤ 150 bps, core ≤ 150 bps, growth ≤ 300 bps | A1's 100 bps plus the data-source and band-edge timing differences the shadow test doesn't see (×1.5). Growth ×3: its vol is 20% vs 8–14%, with 12 symbols and a 5% collar that can delay legs a day |

For growth, G3 applies unchanged (5 bps slippage), even though its pass bars used 10 bps: GO_LIVE G2–G9 are not
loosened by this file.

## 6. Section B: behaves as designed

**B1. Realized volatility by regime.** Split the window into consecutive 63-session blocks (126 sessions =
2 blocks). For each block, compute the strategy's annualized realized vol (dividend-adjusted paper daily returns)
and SPY's over the same block. Place the block in SPY's regime and compare it with the backtest's rolling-63
distribution for that regime (PRE_DEV + DEV, 7,534 days):

| SPY 63-day vol regime | B1 [p2.5, p97.5] | Core [p2.5, p97.5] | Growth [p2.5, p97.5] |
|---|---|---|---|
| < 12% (n = 2,849 days) | [6.39%, 11.67%] | [4.25%, 8.74%] | [12.29%, 22.95%] |
| 12–20% (n = 2,743) | [11.47%, 17.21%] | [5.36%, 11.40%] | [13.82%, 27.74%] |
| 20–30% (n = 1,419) | [14.12%, 20.75%] | [4.27%, 12.66%] | [14.36%, 27.90%] |
| ≥ 30% (n = 461; thin, few episodes) | [13.97%, 24.27%] | [2.84%, 11.96%] | [13.12%, 28.06%] |

- **Fail** if ≥ 2 blocks fall outside their band (in a 2-block exam that means both). Reviews use ≥ 2 of
  4 blocks at 12 months and ≥ 3 of 8 at 24 months.
- **Also fail** if any single block is above 1.5 × the regime's p99.5 or below 0.5 × its p0.5 (gross breakage).
  The p0.5/p99.5 values are B1 5.44/11.92, 10.19/17.75, 13.54/21.85, 12.26/24.32%; core 3.63/9.24, 4.21/12.38,
  3.40/13.10, 2.76/12.36%; growth 10.86/25.71, 11.87/28.44, 13.39/30.00, 11.61/28.31%.

**B2. Turnover.** Annualized two-sided turnover over the window (Σ|traded notional| / equity at the open, the
backtest's convention) inside the backtest's [p0.5, p99.5] for windows of the same length. 126 sessions: B1
[0, 8.08]×, core [0.245, 7.33]×, growth [0.613, 13.90]×. 252 sessions (reviews): B1 [0, 6.81]×, core
[0.846, 6.20]×, growth [1.389, 11.77]×. Full-history means: 2.53×, 3.38×, 6.78×. B1 can legitimately not trade
for months, hence the lower bound of 0.

**B3. Exposure.** Mean end-of-day exposure over the window inside [p0.5, p99.5] for windows of the same length.
B1 SPY weight, 126: [0.350, 1.000]. Core non-cash weight: [0.306, 0.985]. Growth gross underlying exposure
(fund weight × 2 or 3): [0.858, 2.500]. For 252 sessions: [0.489, 1.000], [0.446, 0.974], [1.081, 2.489].
Hard limits always apply: B1 SPY ≤ 100%, no leverage or shorts, growth target gross ≤ 2.5.

**Calibration (in-sample false-fail rate of B1–B3 combined)**, from historical windows started every 21 sessions:
126 sessions: B1 0.9%, core 2.3%, growth 2.9%. 252: 1.8%, 3.3%, 7.2%. 504: 1.3%, 2.6%, 6.8%. These rates are
in-sample, so the true forward false-fail rate is higher, perhaps about double. That's why the bands are p2.5–p97.5
with a 2-block count, or p0.5–p99.5, rather than anything tighter.

**B4. Crash cushion (the grade-A claim; evaluated only if it happens).** If SPY (total return) has a
peak-to-trough fall of ≥ 10% inside the window (peak inside the window; trough = lowest close before a new high
or the evaluation date), the strategy's max drawdown over the same peak→trough dates must satisfy:

| | Any SPY fall ≥ 10% | SPY fall ≥ 20% lasting ≥ 20 sessions peak→trough | Historical ratio, strategy DD / SPY DD (11 SPY ≥ 10% episodes, 1993–2022) |
|---|---|---|---|
| B1 | ≤ 1.05 × SPY's | ≤ 0.95 × | 0.58 (2020) to 1.00 (Oct 1997, 14 sessions). ≥ 20% episodes: 2000–02 0.93, 2008 0.64, 2020 0.58, 2022 0.79 |
| Core | ≤ 0.85 × | ≤ 0.60 × | 0.19 (2008) to 0.74 (Feb 2018, 9 sessions). Max 0.78 in any 252-session window with a 10% SPY fall. ≥ 20%: 0.27, 0.19, 0.34, 0.41 |
| Growth | ≤ 2.25 × (breakage bound only; it is not a crash-protection book) | ≤ 1.15 × | 0.67 (2008) to 2.06 (Feb 2018). ≥ 20%: 0.97, 0.67, 0.76, 1.04 |

Each bound is the historical maximum plus a margin for fills, BIL and timing. B1 holds at most 100% SPY, so a
ratio above 1.05 can only be a bug. The 20-session condition exists because a one-day crash from calm markets
(1987-style) hits B1 at full exposure before its 20-day vol estimate can react. Such a crash is caught by the
1.05 rule, not the 0.95 rule. **If no ≥ 10% SPY fall occurs, B4 is "not tested" and is reported as such.** The
claim then rests on history plus the holdout (B1 −16.0% vs SPY −18.8%, core −10.1%).

## 7. Section C: no breakage on returns (one-sided, vs the strategy's own simulation, not vs SPY)

Let d_t = dividend-adjusted paper daily return − research re-run daily return over the T window sessions, and
G = Π(1 + paper) − Π(1 + re-run), the cumulative gap. Let σ = the larger of (i) the daily std of d_t × √T and
(ii) the std of non-overlapping 5-session sums of d_t × √(T/5). The block version guards against positive
autocorrelation.

**Fail if G < −max(M, D × T/252 + 2.33 × σ)**, a one-sided 1% test for a shortfall beyond the expected drag:

| | D, expected drag (per year) | M, materiality floor | Why |
|---|---|---|---|
| B1 | 0.30% | 0.50% | Small-account study: ≈ 15 bps/yr real-account drag vs research for B1 (1% cash buffer, sizing at the prior close), doubled |
| Core | 0.50% | 0.50% | 6 ETFs, more legs and rebalances (3.4×/yr vs 2.5×) |
| Growth | 1.00% | 1.00% | 12 symbols incl. illiquid EFO/TYD, a 5% collar, daily-reset funds whose path cost the re-run gets from real fund bars, but whose fills it can't model |

Worked example (B1, T = 126, σ_daily-equivalent TE = 1%/yr): threshold = −max(0.50%, 0.15% + 2.33 × 0.71%) =
**−1.80%**. This test has power only against large shortfalls (a few %/yr). It is a breakage test, not an edge test.

**Reported, never a pass criterion: return vs SPY.** We publish strategy − SPY total return over the window and
the paper − slot9 control figure. Backtest context (PRE_DEV + DEV): the share of 252-session windows in which the
strategy beat SPY was **B1 13.9%, core 20.1%, growth 56.3%** (504 sessions: 10.1%, 22.0%, 58.5%). The 5th–95th
percentile of 252-session active return was B1 [−11.1%, +3.0%], core [−18.5%, +18.1%], growth [−11.4%, +19.3%].
Losing to SPY in the window is the *expected* outcome for B1 and the core in a bull market, and it says nothing
about whether they work.

## 8. Verdict procedure

1. **Minimum length: 126 sessions (verdict at session 126, 2027-05-05)** with ≥ 2 complete 63-session blocks. B1
   also needs ≥ 3 executed rebalances (G3). If it has fewer at session 126, the verdict moves to the close after
   its 3rd rebalance, at most session 252, with the B1 vol rule at "≥ 2 of the blocks so far" (still ≥ 2). That
   extension is mechanical and doesn't depend on returns.
2. **Single shot.** The verdict is taken **once**, at that session, on sections A + B + C. No re-checking at later
   dates until a pass (no optional stopping). PASS = every item in A, B1–B3, B4 if tested, and C passes. Before
   the verdict, a fresh independent audit of the evaluator, data and reproducibility is required (CLAUDE.md §6).
   **Earliest possible pass: 2027-05-06**, after the session-126 close and the audit.
3. **Implementation faults.** A fault in our code, data or broker plumbing (A fails for a documented reason that
   isn't the strategy) may be fixed. That candidate's clock then **restarts** at the first fill after the fix, at
   most 2 restarts per candidate. The strategy, params and thresholds stay frozen. A third fault means FAIL.
4. **Control void.** If slot9 (buy-and-hold SPY) itself fails A1–A4, the fault is platform-wide (Alpaca paper's
   fill model or our plumbing). The exam is **suspended** for all candidates until fixed, and the clocks restart.
   This is not a fail.
5. Log the verdict in RESEARCH.md and ISSUES.md → Decisions, with the evaluator output committed under
   `reports/forward_exam/`.

## 9. On fail, and no re-tuning

- **FAIL = demote to virtual** (`config/paper_slots.yml` virtual list). The candidate is ineligible for live money
  permanently in this form. The paper slot can be reused.
- **No re-tuning on forward data**, ever: no parameter, band, collar-as-strategy, universe or rule change informed
  by forward results. A changed strategy is a **new candidate**. It needs a new pre-registration (TEMPLATE),
  a new forward clock from its own first fill, and its own exam. Trials are logged as usual.
- A candidate that passes and later fails a review (§10) is demoted the same way.

## 10. Pre-registered reviews (after a PASS; also run for candidates that are already live)

| Review | When (if day 0 = 2026-11-02) | Demote if any of |
|---|---|---|
| **12-month** | session 252, 2027-11-03 | A1–A7 over the last 252 sessions fail. B1 vol: ≥ 2 of 4 blocks outside band, or a gross-breakage block. B2/B3 252-session bands fail. **252-session beta or correlation to SPY outside the backtest's rolling-252 [p0.5, p99.5]**: B1 beta [0.329, 1.000], corr ≥ 0.822; core beta [0.083, 0.760], corr [0.566, 0.992]; growth beta [0.283, 2.013], corr [0.602, 0.986]. Any tested B4 episode fails. C fails over sessions 1–252 |
| **24-month** | session 504, 2028-11-02 | Same, over sessions 253–504 for A/B2/B3/beta/corr (non-overlapping with the 12-month review). B1 vol: ≥ 3 of 8 blocks over sessions 1–504. C over sessions 1–504 |

Calibration of the review's B rules (in-sample false-fail): 252 sessions 1.8% / 3.3% / 7.2%, 504 sessions
1.3% / 2.6% / 6.8% (B1 / core / growth). Beta/corr bands are p0.5–p99.5, so each is ≈ 1% in-sample.

- **If the candidate is live** when a review fails: an implementation (A) failure is a bug, so Claude may set the
  kill switch to `halt` (GO_LIVE Part E). A B/C failure goes to ISSUES.md → Needs Jeff as a recommendation to stop
  live trading, because stopping or flattening real money is Jeff's call. Demotion of the paper status happens
  either way.
- Beating or trailing SPY is reported at each review, never a demotion criterion. That is the "Not a gate: recent
  P&L" rule in GO_LIVE Part B.

## 11. Track

CONFIRMATION by forward exam. PASS satisfies GO_LIVE **G1 only**. G2–G9 still apply unchanged, including Jeff's
dated approval (G9). For R7-1, Jeff also decides whether real money may hold 2×/3× leveraged ETFs (ISSUES.md →
Needs Jeff).

## 12. Trial accounting

No new trials and no registry rows. The calibration re-runs are identical specs, read-only, not logged. Each exam
verdict and review is logged once in RESEARCH.md with its date and evaluator commit, as the holdout looks were.
Number of verdicts expected: 3 (one per candidate), plus restarts as in §8.3.
