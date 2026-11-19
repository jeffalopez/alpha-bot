# FX-2026-11 ruling: are day-0 (bootstrap) fills counted in A4 and in the §8.4 control-void check?

Ruling date: 2026-11-18 (before session 126; no verdict or review has been taken).
Reviewer: independent reviewer agent (did not write the evaluator or the prereg; asked to rule from the text only).
Scope: one measurement ambiguity. This is a ruling on a reading, not a verdict audit (CLAUDE.md §6 still requires
a fresh independent audit of evaluator, data and reproducibility before any verdict).

## 1. Question

The evaluator (`src/alpha_bot/research/forward_exam.py`) read "A4/A5 include the day-0 (bootstrap) fills as well
(stricter: more fills judged)". Should the day-0 fills count toward A4 (fill slippage vs official open, ≤ 5 bps),
and therefore toward the §8.4 control-void check, which runs A1–A4 on slot9?

## 2. Prereg text (quoted from `research/prereg/forward_exam_2026-11.md`, unchanged)

- §4 table, "Forward clock: day 0": "close of the slot's first fill session (scheduled 2026-11-02)".
- §4: "**Sessions** = NYSE sessions after day 0. Session 63 = 2027-02-03, session 126 = **2027-05-05**, ..."
- §4 research re-run: "It starts from the paper slot's day-0 weights and computes its own decisions from data ≤ t."
- §5 heading line: "Measured over the whole exam window (sessions 1–126), per candidate:"
- §5 A4: "Notional-weighted mean fill slippage vs official open | ≤ 5 bps | G3 (backtest assumption)".
- §5 A5: "Fills worse than 25 bps | each explained in writing (ISSUES.md) with a cause that isn't 'the strategy' | G3".
- §8.4: "**Control void.** If slot9 (buy-and-hold SPY) itself fails A1–A4, the fault is platform-wide (Alpaca
  paper's fill model or our plumbing). The exam is **suspended** for all candidates until fixed, and the clocks
  restart. This is not a fail."
- §8.2: "PASS = every item in A, B1–B3, B4 if tested, and C passes."
- §4: "**Free parameters: 0.**"

Structural facts used (no outcomes): Alpaca paper has no real opening auction; OPG limit legs mostly expire and the
engine's post-open pass fills them ~30-60 min after the open (`research/topics/broker-alpaca-live.md`, grade A;
exam notes 2026-11-03). Every slot's day-0 bootstrap therefore fills post-open on paper. slot9 is buy-and-hold:
after its day-0 purchase it essentially never trades again.

## 3. Reasoning

1. **The text is not silent on the window.** §5 says section A is "measured over the whole exam window (sessions
   1–126)", and §4 defines sessions as "NYSE sessions after day 0", with day 0 = the close of the first fill
   session. The bootstrap fills are dated on day 0 (session 0): they happen before the window opens and they
   *produce* the day-0 weights from which the research re-run starts (§4). A1–A3, A7 and C already start at the
   day-0 close. Counting day-0 fills in A4 measures A4 over sessions 0–126, which is not what §5 says. The
   "stricter" tie-break in `AMBIGUITIES` is for text that is genuinely silent; it can't override a window the
   text names.
2. **What A4 is for.** Its source is "G3 (backtest assumption)": it checks that the strategy's recurring
   execution costs what the backtest assumed (5 bps per traded notional). The bootstrap is a one-off entry trade
   that no backtest models (the re-run starts already invested at day-0 weights), so it says nothing about that
   assumption.
3. **What §8.4 is for.** It separates a platform-wide fault (paper fill model, plumbing) from a candidate fault,
   and it *suspends* rather than fails. Under the old reading, slot9's A4 is decided almost entirely by its single
   day-0 bootstrap fill, which on paper is always post-open (no auction). Any ordinary post-open drift of > 5 bps
   on that one morning would void the exam, and after a restart the same mechanism applies again. A rule that
   fires (or not) because of one structurally post-open fill, regardless of whether the bot is correct, is not
   detecting what §8.4 describes. The old reading is also not "stricter" here: a void suspends every candidate's
   exam (§8.4: "not a fail"), so it is the reading that most easily *spares* candidates a verdict.
4. **Symmetry.** The window rule must be the same for every slot. Excluding day 0 for the control but not for
   the candidates (or the reverse) would be results-shaped by construction. The ruling applies identically to
   slot1, slot5, slot8 and slot9.
5. **Does the lenient side hide a real execution problem?** Each candidate still has every post-day-0 fill
   judged by A4 against the official open, so the post-open drift mechanism stays fully inside every candidate's
   A4 (each rebalance on paper fills post-open). Nothing about the benchmark price changes. A5 keeps judging the
   day-0 fills (any > 25 bps fill needs a written, non-strategy cause), the excluded day-0 fills' count and
   weighted slippage are printed next to A4, and slot9's A1–A3 still test paper equity vs the shadow simulator
   for platform faults. What is lost is only a one-time entry trade, which A4's purpose does not cover.
6. **The control with no fills after day 0.** With day 0 excluded, slot9's A4 window may hold no fills. An empty
   weighted mean is not "≤ 5 bps": scoring it PASS would claim a measurement that wasn't made, and scoring it FAIL
   would void the exam for having no data. The honest status is NOT_TESTED ("not evaluable"). §8.4 voids only on
   "fails", so a not-evaluable A4 does not void; the void decision then rests on A1–A3. If slot9 does trade
   after day 0 (e.g. a top-up), those fills are judged in full and can void.
7. **Alternatives rejected.**
   - *A minimum number of non-bootstrap control fills, else not evaluable:* any specific minimum is a new number
     the prereg doesn't contain (§4: free parameters 0). Rejected; the rule above uses no new number (zero fills =
     not evaluable, ≥ 1 fill = judged).
   - *Count day-0 but measure it against the price at the post-open pass time:* changes A4's benchmark, which the
     text fixes ("vs official open"), and would hide exactly the post-open drift a live account would not have.
     Rejected.
   - *Keep the old reading:* contradicts §5's window and makes §8.4 turn on one structurally post-open fill.
     Rejected.
   - *Exclude day 0 from A5 too:* would follow from the same window text, but A5 is outside this ruling's scope
     and including day 0 there only ever asks for more written explanations (no mechanical effect on §8.4, which
     uses A1–A4). A5 is left exactly as it was.

## 4. Ruling

For every slot alike: **A4 counts only fills dated on the window's sessions (exam: sessions 1..N; reviews:
sessions a..b). The day-0 bootstrap fills are excluded from A4 and therefore from the §8.4 control-void A4.**
An A4 window with no fill at all is **NOT_TESTED** (not evaluable), never PASS or FAIL; §8.4 voids only on a
FAIL of A1–A4. A fill inside the window without an official open still fails A4 (unchanged). A5 is unchanged
(still includes the day-0 fills). No bound, threshold or other rule changes.

## 5. Exact implementation (`src/alpha_bot/research/forward_exam.py`)

- New `session_fills(d, a, b)`: fills with `fill_date` in `sessions[max(a, 1)] .. sessions[b]`. `rule_a4_a5`
  computes A4 from it. `window_fills` (sessions a−1..b) is kept for A5 only.
- A4 detail reports the fills on session a−1 (day 0 when a = 1) that are outside the window: count and
  notional-weighted slippage, "reported, not judged".
- A4 with no measurable and no unmeasurable fill in the window → `NOT_TESTED`. `control_void` adds the note
  "control A4 not evaluable (no fill after day 0); void is decided on A1–A3"; `void` is still "any of A1–A4 is FAIL".
- Consequence of the same reading for the 24-month review (A on sessions 253–504): fills on session 252 are now in
  the 12-month window only, matching §10's "non-overlapping with the 12-month review". For candidates a
  NOT_TESTED A4 can't change a verdict in practice: an executed rebalance needs a fill inside the window, so a
  candidate with none already fails the "≥ 3 executed rebalances" item.
- `AMBIGUITIES`: the "A4/A5 include the day-0 fills (stricter)" clause is replaced by an entry stating this
  ruling.
- Tests (`tests/test_forward_exam.py`): day-0 fill excluded from A4 on a candidate and on slot9 with the same
  result, still judged by A5; in-window bad or unmeasurable fills still fail A4; review windows don't overlap;
  a buy-and-hold control with only a day-0 fill is not evaluable, not void; a post-day-0 control fill over 5 bps
  still voids.

## 6. Blindness statement

No performance, return, Sharpe, tracking-error or slippage number for any slot was computed or looked up for
this ruling: the evaluator's `status` command was not run and no `paper-reports` report was opened. Disclosure of
incidental exposure: the brief required reading `research/prereg/forward_exam_2026-11_notes.md` in full, and its
2026-11-18 progress entry prints some figures (A1/A7/B2/A4/A5 for growth, A7 for B1/core). While locating the
ISSUES.md item to replace, line fragments (cut at 80 characters) showed part of slot5's day-0 vs after-day-0 A4
split. No slot9 or B1/core slippage figure was seen. The ruling does not use any of these: it follows from §5's
named window ("sessions 1–126") and §4's definition of a session, and it would be the same whichever candidate
it helps or hurts.
