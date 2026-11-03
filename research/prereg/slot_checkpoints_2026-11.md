# Pre-registration: SC-2026-11 slot checkpoints (KEEP / REPLACE for every paper slot)

**For Jeff, in plain English (5 lines):**
1. Nine paper accounts run strategies. Without a rule, a weak "learning" account could run forever just because nobody decided to stop it.
2. This file sets fixed check dates for every account (about 3, 6 and 12 months in) and writes down now, before any results, what counts as "replace it".
3. A few months of data can only catch a **clear failure** (a strategy far below its own historical range, a broken premise, or a copy of another account). It can't prove a winner, and this file never tries to.
4. A replaced account gets the next strategy from a ranked bench of the simulated ("virtual") strategies, switched at a month-end rebalance.
5. Nothing here moves real money. Real money stays the forward exam + every go-live gate + your explicit "go" (docs/GO_LIVE.md G9).

Registered: **2026-11-03**, after sessions 1–2 of paper data (2026-11-02, 11-03), which are nowhere near any
checkpoint and were not used to choose any number below. Every threshold is a fixed function of the pre-2023
bands in `config/expected_bands.json` (built by `scripts/build_expected_bands.py` from DEV/PRE_DEV backtests
only), of the 2026-11-01 slot-audit rule (ISSUES.md → Decisions; full text `docs/history/done-2026-11.md`), or of
the intraday audit's lab cadence (`research/audit/2026-11_literature_intraday_altdata_audit.md`). Amendments: dated,
before the checkpoint they affect, and only stricter (fewer REPLACEs on noise). Evaluator: `scripts/slot_checkpoints.py`
(read-only; prints "verdict if today", never edits config).

## 1. Scope and what this file is not

- **Decides:** KEEP or REPLACE for each paper account at its checkpoints, and which bench strategy replaces it.
- **Never decides:** promotion to real money (forward exam FX-2026-11 + GO_LIVE G1–G9 + Jeff), any strategy's
  parameters (a REPLACE swaps the whole strategy-by-version; nothing is tuned), lab sleeve rules beyond the lab
  cadence table.
- **Does not overlap the forward exam.** slot1 (B1), slot5 (R7-1) and slot8 (R4-1) are governed by
  `research/prereg/forward_exam_2026-11.md` (verdict at session 126; reviews §10). This file adds **no** performance
  rule for them and loosens none of the exam's bars; their only REPLACE triggers here are the exam's own outcomes (§9:
  FAIL → demote → the account is free) and redundancy among non-exempt slots, from which they are exempt (§5).

## 2. Clock and checkpoint dates

- **Day 0** = close of the slot's first fill session under its current strategy-by-version (the forward exam's
  rule, `forward_exam.first_fill_session`). All nine accounts: 2026-11-02.
- **Checkpoints** (NYSE sessions after day 0): **63, 126, 252**, then every 252 (504, 756, …). For day 0 =
  2026-11-02: **2027-02-03, 2027-05-05, 2027-11-03, 2028-11-02.** Labs also check at 189 (2027-08-05): quarterly.
- A REPLACE verdict is acted on at the **next month-end rebalance** after the checkpoint (decision at the month's last
  close, first fill the next session). A strategy change restarts that slot's clock at its new day 0.
- Checkpoints are single looks: a verdict is read **at** the checkpoint close, never in between (no optional stopping).
  The weekly maintenance review may print the provisional reading; between checkpoints it is "too early".

## 3. Honest power: what a checkpoint can detect

Daily tracking vs SPY (slot9). σ_h = the bootstrap spread of a slot's h-session cumulative excess return vs SPY
(`config/expected_bands.json`, `(p95 − p5)/3.29`, block bootstrap so autocorrelation is in). The smallest true
shortfall detected with 80% power by a one-sided 1% test is ≈ 3.17 σ_h (cumulative over the window; "/yr" = that
× 252/h):

| Slot (strategy) | 63 sessions | 126 sessions | 252 sessions |
|---|---|---|---|
| slot1 B1 | 8% (≈ 30%/yr) | 13% (≈ 26%/yr) | 20% (≈ 20%/yr) |
| slot2 `stmom_top500_long` | 15% (≈ 61%/yr) | 22% (≈ 44%/yr) | 32% (≈ 32%/yr) |
| slot3 `quality_core` | 13% (≈ 52%/yr) | 19% (≈ 38%/yr) | 29% (≈ 29%/yr) |
| slot5 R7-1 `core_growth` | 16% (≈ 65%/yr) | 24% (≈ 48%/yr) | 37% (≈ 37%/yr) |
| slot6 SM-1 `smallmid_composite` | 21% (≈ 85%/yr) | 31% (≈ 61%/yr) | 47% (≈ 47%/yr) |
| slot8 R4-1 `core_portfolio` | 17% (≈ 67%/yr) | 25% (≈ 49%/yr) | 37% (≈ 37%/yr) |

A Sharpe difference fares no better: its standard error is ≈ √(252/h) ≈ 2.0 / 1.4 / 1.0 at 63 / 126 / 252
sessions, so only a gap of ≈ 3–6 Sharpe points would be detected. **Plainly: every checkpoint in the first year
can only catch a clear failure (a strategy tens of percent behind where its own history says it should be) or a
broken implementation. None can show a winner, and a KEEP means "not clearly broken", not "it works".** Excess-of-T-bill
Sharpe vs slot9 is printed at each checkpoint as context, never as a rule.

## 4. The statistic: own-band placement

For non-exam, non-lab slots, at checkpoint h ≤ 252: the slot's cumulative return from day 0 to session h minus
slot9's over the same closes (dividend-adjusted series from `monitor/paper_adjust.py` when both have a ledger, else
raw vs raw, as `monitor/bands.assess` does), placed as a percentile in its own `excess` band for horizon h
(conditioned on SPY's tercile over the window, `bands.place`). After 252: the trailing, non-overlapping 252-session
window ending at the checkpoint. The band must belong to the strategy the slot runs (`entry.strategy`); if it
doesn't, the verdict is **NO BAND** (rebuild bands; no REPLACE on performance until rebuilt).

**Performance REPLACE = excess below the band's 1st percentile (the grid's lowest point).** Worked: slot2 at 126
sessions trails slot9 by more than ≈ 15.6% (unconditional p1; the regime grid moves it), slot6 at 252 by > ≈ 25.4%.
Backtest bands are optimistic for strategies that failed their bars (in-sample fits), which makes this rule
**easier** to trip for a genuinely broken strategy and does not loosen anything else.

## 5. Per-slot checkpoints and rules

| Slot | Question only it answers | Statistic at checkpoints | REPLACE if | KEEP otherwise |
|---|---|---|---|---|
| **slot1** B1 `spy_voltarget` | Go-live shadow test G3: real fills of the main candidate vs its simulator | FX-2026-11 (exam progress; this file reads no performance number for it) | the exam logs FAIL / ENDED (§9), or a §10 review fails → demote to virtual, account to the bench | always until then |
| **slot5** R7-1 `core_growth` | G3 for the growth book + real 2×/3× ETF fills (UPRO/EFO/TYD/TMF/UGL, thin EFO/TYD) | FX-2026-11 | same | same |
| **slot8** R4-1 `core_portfolio` | G3 for the core (6-ETF book) | FX-2026-11 | same | same |
| **slot9** control SPY | Platform baseline: Alpaca paper's own fill/tracking noise; the benchmark for every other slot | paper − SPY total return (informational) | **never** (a broken control suspends the exam, FX §8.4; it is fixed, not replaced) | always |
| **slot2** R2-1 `stmom_top500_long` (learning) | Real top-500 stock fills (`opg_whole`, ~77 names) for a strategy the virtual runner can't run | own-band placement §4 at 126 / 252 / +252; redundancy §6 | (a) excess < band p1 at 126 or later; (b) broken premise; (c) redundant (§6). **Standing 2026-12-01 decision takes precedence**: slot2 → SB-3 at that rebalance if its record looks sound (ISSUES.md → Decisions 2026-11-02) | otherwise |
| **slot2 as flagship SB-3** `superbot_growth` (if switched) | Real fills of the flagship v1 (G3 for it) | own-band §4 once its band exists (else NO BAND); clock from its own day 0 (≈ 2026-12-01 → 63/126/252 ≈ 2027-03-04 / 06-03 / ~12-01) | breakage only: (a) or (b). Version upgrades stay the flagship rule's business (`research/results/superbot_2026-11.md`) | otherwise |
| **slot3** A1 `quality_core` (learning) | Real large-cap quality-book fills (top 50 of the top 500, `opg_whole`); its premium can't be shown at these horizons (§3) | §4 at 126 / 252 / +252; §6 | (a), (b) or (c) | otherwise |
| **slot6** SM-1 `smallmid_composite` (learning) | The only real small/mid-cap fills (ranks 501–2000, ~$10k a name) | §4 at 126 / 252 / +252; §6 (exempt by instruments) | (a) or (b) | otherwise |
| **slot4** day lab 1 | Paper fill realism of overnight sleeves (late `day` limit vs official auction prints) | per sleeve: fills, mean cost bp and 95% CI (`fill_realism.csv`), fill rate | per sleeve, at a quarterly checkpoint (63/126/189/252…): **answered** (≥ 40 fills and CI half-width ≤ 1.0 bp) or **unmeasurable** (fill rate < 80% of placed orders over the quarter) → REPLACE-eligible; at most one sleeve per lab per quarter, via a committed lab prereg (lab cadence) | the lab account itself is always KEEP; sleeves KEEP otherwise |
| **slot7** day lab 2 | Same, IWM/TLT/SPY-after-down-day sleeves | same | same; first replacement queued: `o_tlt` → LAB-TME (`research/prereg/draft_20261101_slot7_tlt_month_end.md`) | same |

**At 63 sessions** no slot can be replaced on performance (alpha spent: 0); only (b) broken premise applies. The 63
checkpoint is the first redundancy reading (§6 needs two).

**Broken premise (b)**, pre-stated per learning slot, recorded as a dated ISSUES.md decision line when it happens:
its live inputs can't be built point-in-time any more (data source gone or changed so the frozen spec can't run) for
≥ 2 consecutive monthly rebalances; or a pre-registered verdict of its own question has been reached (e.g. the
strategy's confirmation prereg FAILs forward); or its instruments stop being tradable on Alpaca. Ops faults that
can be fixed (failed runs, collar misses) are bugs to fix, not REPLACE reasons. The evaluator can't see (b) and says so.

## 6. Redundancy (the slot-audit rule, applied to forward data)

- Scope: slots 1, 2, 3, 5, 6, 8 (control and labs out, as in the 2026-11-01 audit).
- A pair is **redundant** if its daily-return correlation over the checkpoint window is **> 0.90 at two consecutive
  checkpoints** (one look at 63 sessions has SE ≈ 0.02 near 0.9; two looks keep a calm-market spike from deciding).
- Within a redundant pair, the slot with the higher mean correlation to the other in-scope slots is REPLACEd; ties
  (|Δ| < 0.005) keep the older slot. **Exempt** (the audit's amendment, unchanged): (a) a slot on the go-live path that
  needs its own fills for G3 (slots 1, 5, 8 while in or after a passed exam; slot2 as flagship); (b) a slot whose
  instruments no other real slot trades (slot5's 2×/3× ETFs, slot6's ranks 501–2000). slot2 and slot3 share the
  top-500 universe, so neither is exempt by (b) against the other.

## 7. The bench: how a replacement is chosen

Pre-registered ranking, applied at the month-end rebalance after a REPLACE; the evaluator prints the eligible list.

**Eligible** (all must hold): (E1) in `config/paper_slots.yml` → `virtual.strategies` with **≥ 63 forward virtual
sessions**; (E2) its strategy **passed** its own pre-registered bar (failed-bar strategies stay virtual: the virtual
runner already measures them); (E3) it needs a real account: on the go-live path (G3), or it trades instruments no
remaining real slot trades; (E4) forward daily-return correlation ≤ 0.90 with every remaining in-scope real slot,
unless exempt as in §6 (a)/(b); (E5) not a FWD-0 fund comparator (`fwd0_ntsx` … `fwd0_sso_ief`) and not an AI/Fed
forward experiment before its own pre-registered verdict PASSes (they are virtual by design).

**Ranked by**: (1) standing decisions first: **SB-3 `sb3_superbot` for slot2** at the 2026-12-01 rebalance (the
2026-11-02 decision stands as written; its own "looks sound" condition replaces E1 there); (2) evidence grade of the
PASS (A > B > B− > C, RESEARCH.md); (3) question value: go-live path > new instruments; (4) lower max forward
correlation with the remaining real slots; (5) earlier registration. **Forward return is never a ranking key** (that
would pick the luckiest ledger: selection on noise).

Provisional reading 2026-11-03 (no ledger has 63 sessions; eligibility re-checked at use): SB-3 (B−, flagship,
slot2's standing decision) → SCV-1 `fwd0_scv_avuv` (B; trades AVUV, which no real slot does) → SB-2 `sb2_core_gold`
(B; likely fails E4 vs slot8) → `core_tranche` (B; likely fails E4 vs slot8) → `b1_shy` (B−) and C2 `b1_gold`
(likely fail E4 vs slot1). If none is eligible, the account parks in cash (BIL) until one is, as the audit did.

**Mechanics**: a replacement is a strategy-by-version change done only at a month-end rebalance: config change (with
`version` per the flagship rule), its bands rebuilt (`scripts/build_expected_bands.py`), a dated ISSUES.md decision
line citing this file, and a local dry run first. The outgoing strategy moves to `virtual.strategies` if the virtual
runner can run it, else to `virtual.skipped` with the reason. A replacement never moves real money and never inherits
the outgoing slot's clock.

## 8. Multiple testing

These are many looks: 3 learning slots × (126, 252, then yearly) performance looks, plus redundancy and lab looks.
Choices that keep false REPLACEs rare:
- No performance look at 63 sessions (alpha spent 0); each later look uses the band's **p1** (one-sided ≈ 1% in-sample,
  ≈ 2% realistically, as FX-2026-11 notes for in-sample bands). Bonferroni bound per learning slot over two years
  (126, 252, 504): ≤ 3 × 2% ≈ 6%; across the three learning slots ≤ ≈ 17% that **some** slot is replaced by chance.
- That rate is accepted because the costs are asymmetric: a false REPLACE of a learning slot costs some learning and
  swaps in a strategy with a better-graded PASS; a false KEEP costs an account-year. It would not be accepted for
  money decisions, which is why nothing here touches real money or the exam's bars.
- Redundancy needs two consecutive looks; lab "answered" needs ≥ 40 fills and a ≤ 1 bp CI (the audit's numbers).

## 9. Trial accounting

No trials and no registry rows: no strategy is fitted or tuned. Each checkpoint verdict that changes a slot is
logged once as a dated ISSUES.md decision line with the evaluator output. A replacement strategy keeps its own
prereg and trial history.
