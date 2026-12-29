# Statistics review: what the exam and the forward tests can and cannot tell us (round 1, Dec 29 2026)

Scripts: `stats_scripts/` (all offline, no 2023+ backtest). Nothing in the repo was changed. Record used: paper-reports
through 2026-12-24 (37 of 126 exam sessions). Severity as in the brief.

## Plain English
- **A May 2027 exam PASS is worth nothing as evidence of beating SPY.** The exam never looks at it (its own text says so).
  Run through the real evaluator, a book that beats SPY by 4%/yr and one with no edge pass equally often, to a decimal.
- **The rule that sends a book live adds "ahead of SPY over those 6 months". That is a coin flip.** With no edge at all,
  B1 or core gets proposed for real money about half the time. The plan doesn't say so anywhere, and README line 15 says the exam
  "decides whether any book is good enough for real money".
- **Growth (slot5) will more likely than not fail the exam, for paper-broker plumbing**, not for strategy reasons.
- To know whether any of these books beats SPY by 2%/yr takes **100 to 310 years** of plain comparison.

## Findings

### 1. P1 · GO_LIVE_PLAN's "beats SPY" step is a coin flip, and the plan is silent about it
- Where: `docs/GO_LIVE_PLAN.md` §1-§2 (rows T2/T3); `src/alpha_bot/ops/golive_plan.py:108-113` `beats_spy`: excess > 0 and
  drawdown no deeper than slot9's. The drawdown half is nearly settled already (SPY's fall 10.2%, B1's ratio 0.78, core's 0.57).
- Failure: zero true edge -> GO_BOOK anyway. From today's record (B1 -0.27%, core -0.48% vs SPY, 89 sessions to go;
  `go_book.py`, exam pass chance taken as 75% / 90%):

| True edge vs SPY | B1 qualifies | core qualifies | some book is proposed for real money |
|---|---|---|---|
| history's own mean (B1 -2.1, core -3.5 %/yr) | 26% | 36% | 43% |
| 0 | 34% | 43% | **52%** |
| +1 / +2 / +4 %/yr | 39 / 43 / 51% | 44 / 46 / 49% | 55 / 58 / 66% |

- Worth of a GO_BOOK: likelihood ratio 1.13 for a +2% edge, 1.28 for +4%. A sceptic at 10% goes to 11-12%; at 50% to 53-56%.
- The 12-month second look (T2r/T3r) adds another chance. The deposit ladder to $1M is judged on tracking, "P&L is not a
  criterion", so nothing later tests the edge except "trails SPY at 12 months: freeze" and "at 24 months: revert".
- Money at stake at first is $1,000, so this is a claim problem before it is a money problem.
- Fix (not frozen; no trading change; the plan is a doc plus a pure function, editable before any verdict): either say in the
  plan that GO_BOOK is a *choice of a smoother ride at an expected cost*, not proof, or require the evidence rule in 8.
- Confidence: high on the conclusion, medium on the exact percentages (normal model, my TE assumptions are in the script).

### 2. P1 · Growth (slot5) has used ~80% of its exam tracking budget; one ordinary bad fill day finishes it
- A1 needs tracking error <= 1.00%/yr over sessions 1-126. Rebuilt day by day from the reports' `last_day_gap`: 1.68% now
  (matches the 11-27 review's 2.47% at 17 sessions). **With perfect tracking for all 89 remaining sessions it ends at 0.89%.**
  The room left equals ONE day with a 32 bp gap; 11-06 alone was 58 bp.
- Also: gap +0.24% of the +/-0.50% allowed (A2); mean gross exposure must average >= 0.80 for the rest to clear B3's 0.858
  floor (it averaged 0.62 over the last 17 sessions; 0.75 now): I put the B3 miss at 6-25%.
- Chance of clearing section A and turnover, resampling its own fill days: **37% if it trades at the long-run backtest pace,
  15% at 60% of the pace so far, 2% at the pace so far** (`exam_cond.py`).
- Why it matters: cause is that paper has no opening auction (fills ~10:00 judged against the open), yet prereg §9 makes a FAIL
  "ineligible permanently". The weekly reviews call it "decaying", which is true but it does not decay under the bar by much.
- No rule change proposed. **Decide now, before the number is known, whether §8.3 (broker-plumbing fault, clock restarts, max 2)
  applies**, and write the ruling the way the A4 day-0 ruling was written. Deciding after May would be picking on the result.
- The same data feed GO_LIVE G3 (same bounds). Confidence: high on the arithmetic, medium on the odds.

### 3. P1 · A flawless book fails the exam by fill luck about 1 time in 4 (B1, core); growth 3 in 4
- A4 (mean fill <= 5 bp worse than the open) judges ~10-20 fill days whose drift is +/-20-60 bp each. Fresh-start simulation with
  zero-mean drift through the real `evaluate_exam` (1,000 runs, `exam_mc.py`): A4 alone fails B1 29%, core 26%, growth 39%;
  A2 fails growth 43%, A1 35%. The in-sample false-fail rates the prereg prints (0.9 / 2.3 / 2.9%) cover only B1-B3.
- From today: B1 has 84% on A4, core 95% (it has a cushion: -2.6 bp so far; B1 +1.1).
- Turnover (B2) is also live: on pace for 4.80 / 3.87 / 9.57 x equity by session 126 against caps of 4.04 / 3.66 / 6.95.
  All three breach if November-December's pace continues; at normal pace they don't. Real behaviour, high-vol start.
- Realized vol so far (37 of block 1's 63 sessions): core 12.9% vs band top 12.7%, growth 33.5% vs 27.9%, B1 20.2% vs 20.8%.
  One block outside is allowed, two fail.

### 4. P2 · A single small SPY fill in the control account can suspend all three exams
- `control_void` (`forward_exam.py`) fails on slot9's A4. slot9's whole post-day-0 fill base is $1,081. Tested: adding one
  $1,000 fill 12 bp worse than the open gives A4 = 5.87 bp -> `void: True` -> every clock restarts (~6 months lost).
- The 11-18 ruling chose not to set a minimum fill size, so this is known in kind; the size of the trigger is new. No fill
  since 11-11 (fixed sizing), so unlikely. Watch it: don't let slot9 trade needlessly. Frozen rule: report only.

### 5. P2 · Forward selection is still uncounted (gap G8, November, never built)
- No `forward_registry.csv` exists. The leaderboard's 22 full-length ledgers carry only ~2.5 independent bets, but their
  noise is large (12%/yr): if every ledger had zero edge, the best would be ahead of SPY by a median **16% at 6 months, 22% at
  a year**. P(some ledger > 10% ahead) = 73% / 84%. (Today 1 of 22 is ahead; the noise figure comes from a wild 38 days, so
  treat as an upper end.) Any "it looks good on the leaderboard" remark should print that number next to it.

### 6. P2 · PSR/DSR assume no day-to-day correlation
- `research.probabilistic_sharpe`: with +0.1 / +0.2 daily autocorrelation, PSR > 0.95 happens 7.2% / 8.1% of the time under no
  edge instead of 5% (4.5% when uncorrelated). Small for ETF books. DSR's hurdle is now 0.685 annual, and plain SPY's own DSR
  on DEV is 0.49: a DSR pass says nothing about beating SPY (the docs already say this). No verdict changes.

## 1-3. Exam details

**What must be true to PASS** (126 sessions, all of): >= 3 rebalances (else extended to <= 252); A1 TE vs simulator <= 1%; A2 end
gap within 0.5%; A3 no 5-day jump > 2%; A4; A5/A6 differences explained in writing; A7 TE vs research re-run <= 1.5/1.5/3%; vol
in band (not 2 blocks out); turnover and exposure in band; crash ratio (already tested, see below); no shortfall vs its own model.

**P(PASS) by true edge, fresh start, real evaluator, 1,000 runs**

| Book | -10%/yr | 0 | +1 | +2 | +4 |
|---|---|---|---|---|---|
| B1 | 58% | 68.7% | 68.7% | 68.9% | 69.0% |
| core | 74% | 74.2% | 74.2% | 74.2% | 74.2% |
| growth | 23% | 22.7% | 22.7% | 22.6% | 22.6% |
| *plain SPY entered as "B1"* | 53% | **78%** | 78% | 78% | 80% |

Any of the three passes: 82%; all three: 18%, for every edge from 0 to +4. **So P(edge | PASS) = P(edge) for any prior.** Even a B1 or core
losing 10%/yr to its zero-edge self usually passes. What a pass does prove: the paper book follows its model. It catches a leak of 2%/yr or more
(B1 pass rate 68% -> 1%), barely notices 1%/yr (59%).

**B4 (crash cushion) has already been triggered:** SPY 764.32 (11-04) -> 686.33 (12-15) = -10.2%. Ratios B1 0.78 (bar 1.05), core
0.57 (0.85), growth 1.49 (2.25): all inside. If SPY reaches -20% before a new high (2-14%, by vol assumption) the bars tighten to
0.95 / 0.60 / 1.15, and growth would then very likely fail.

## 4. All forward tests together
Return-type tests that can PASS: FWD-BENCH (3, Holm 10%), TURN (10%), MF (10%), FED (~2%), E13D (2.3%), EVENTS D/Q/L (2.3% each),
AI-1/AI-2 (~0.1% each at t >= 3.17). If nothing works and they are independent: **35% that at least one passes, 25% after the extra
return/drawdown bars** (0.4 false passes expected). LEAN adds a 10% false pass at its -1 pp margin. All cap a pass at grade C and
require a second test, which is the right answer to 25-35%. Slot checkpoints only replace; their stated 17% chance-replace is fair.
FED and AI thresholds are properly split over looks. Newey-West t's hold their size (10.4-11% for a 10% test at 504 days).

## 5. Years of forward data for 80% power (one-sided 5%)

| Book | noise vs SPY | +1%/yr | +2% | +4% | noise after matching SPY risk | +1% | +2% | +4% |
|---|---|---|---|---|---|---|---|---|
| slot1 B1 | 8.1% | 410 y | 102 | 26 | 5.2% | 165 y | 41 | 10 |
| slot8 core | 13.6% | 1,150 | 290 | 72 | 4.8% | 144 | 36 | 9 |
| slot5 growth | 12.7% | 1,000 | 250 | 62 | 12.3% | 930 | 230 | 58 |
| slot2 SB-3 | 14.2% | 1,240 | 310 | 78 | 12.3% | 940 | 240 | 59 |
| slot3 quality | 9.4% | 540 | 135 | 34 | 9.2% | 530 | 130 | 33 |
| slot6 small/mid | 13.5% | 1,120 | 280 | 70 | 13.1% | 1,070 | 270 | 67 |

The matched columns answer "more return for the same risk", not "more money than SPY".
Six months of noise in the lead is 5.8% (B1) to 10% (SB-3). A sceptic (edge ~ N(0, 1%/yr)) would need B1 56% ahead of SPY after
six months to be 80% sure the edge is positive. The exam window adds about 1/60 to the 30 years of history already used.

## 2. How much was really tried
- `trials.csv`: 1,243 rows; 811 count under the repo's rule (`trial_stats`), 484 distinct specs, ~145 base ideas. The rule is
  conservative (it counts stress rows). Return files are not in the repo, so I can't measure correlation; judged from families,
  **about 40-75 independent bets**.
- Not logged: B1/R4 blends beyond 8 `exploration_informal` rows; the evidence map's stack replicas (2002-2026, which also saw
  2023+; it discloses this); a few diagnostics (0.0005-band NI-Q, "C1 with A1"). My reading is tens, not hundreds (not a full recount of git history): no conclusion moves.
- **Best result luck alone would show:** best of 40-75 on 7 years at the median 11% noise = +9 to +10 pp/yr over SPY; on 1993-2015
  +4.4 to +4.8. Best t: 2.2-2.4. Observed best t vs SPY: 1.26 (DEV) and 1.56 (1993-2015), **below luck**, and only 23% of DEV specs
  were ahead of SPY. Risk-matched, DEV's best is 1.6 (luck); 1993-2015 has trend sleeve ~3.5, core 2.5, a bit above luck, i.e. a
  smoother ride is the only thing with support. This matches the repo's grades. (TE rebuilt from vol and beta: approximate.)

## 8. A rule that learns faster (proposal, touches no frozen test)
1. **Compare with a same-risk SPY + T-bill mix**, as FWD-BENCH does: 2.4x less data for B1, 8x less for core. Nothing for growth.
2. **Sequential test instead of one date** (monthly probability-ratio test, 5% false pass, 80% power; simulated 4.5-4.6% false
   pass, 82-83% power). At a true ratio of 1.0: 6.2 y fixed -> 4.3 y if the edge is real, 3.0 y to drop it if not. At 0.5:
   24.7 -> 16.3 / 11.4 y. So 1/3 to 1/2 faster, mostly by dropping losers sooner. Still years.
3. **Print a running belief** each month: haircut history as prior (half the backtest edge), updated by the matched difference;
   propose a book only at P(edge > 0) >= 90%, drop at <= 20%. In May 2027 this will say "don't know", which is the truth.
4. Spend forward slots on **paired twins with tiny differences** (LEAN type): 1% noise answers in ~6 years for 1%/yr what a raw
   book needs centuries for.

## Checked and sound (don't repeat)
SPA: formulas match Hansen (2005); false-positive rate 7-12% at a 10% test across correlation, volatility clustering, autocorrelation
of +/-0.2 and n = 300-800; power matches the gate study (30% at +1 pp). Block length matches AR(1) theory. Bootstrap block mean 20.1
for 20. PBO: 0.50 on noise, 0.10 with one real edge. Holm, BHY, Harvey-Liu, speed limit: hand-checked. Expected max: 2.92 vs 2.90 simulated.
DSR 0.8997 on the paper's 0.9004 example (252 vs 250 days). `forward_exam.py` thresholds and B4/C logic follow the prereg; turnover counts
the T-bill leg on both sides (calibration and evaluator agree).

## Limits
Fill-drift odds rest on 36 observed sessions and assume drift is as often good as bad. Every fill day since 12-01 was worse than the
open in all three books, so the A4 odds may be too kind. A6, A7 and written explanations are assumed fine. SPY paths are synthetic.
