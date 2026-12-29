# FX-2026-11 forward exam: running notes (not part of the pre-registration)

The pre-registration [forward_exam_2026-11.md](forward_exam_2026-11.md) stays byte-identical (its sha256 goes into
the verdict record). Dated observations that affect how its numbers are READ, never its rules, go here.

## 2026-11-18 (ruling): A4 / §8.4 day-0 fills

Independent ruling, made blind to results: [2026-11_forward_exam_ruling_A4_day0.md](../audit/2026-11_forward_exam_ruling_A4_day0.md).
§5 measures section A over "sessions 1–126" and §4 defines sessions as those after day 0, so A4 (and the §8.4
control-void A4) counts only fills dated inside the window; the day-0 bootstrap fills are excluded for every slot
alike (reported next to A4, not judged; A5 unchanged). An A4 window with no fill is NOT_TESTED, and §8.4 voids only
on a FAIL. This settles a reading; no rule, threshold or spec changed and nothing invokes §8.3 or §8.4.

## 2026-11-18 (later): first progress run, growth fidelity decomposed; evaluator re-run start fixed

Progress only (11 sessions, paper data to the 11-17 close; nothing passes or fails, §8.2). The growth book (slot5)
read A1 2.96%, A7 10.7%, B2 25.8×, A4 11.2 bps, A5 11 fills. Day-by-day decomposition (paper − simulator daily
return, share of the squared tracking difference):

- **A7 was mostly an evaluator bug** (research code, not the engine; no paper record changes). `day0_weights` added
  the day-0 fills to the engine's `baseline`, which is the broker count AFTER every fill (the same mistake
  `assemble_slot` had fixed earlier on 11-18), so the re-run started at 193% gross for growth. Fixed with a failing
  test first: A7 B1 1.86% → 0.60%, core 1.77% → 0.50%, growth 10.72% → 3.48%.
- **Growth A1 2.96% = one day.** 11-06 is 93.6% of it: the 11-05 de-lever (held L 3.09 → 2.26 as the core's
  63-day σ̂ rose 6.7% → 8.8%; research weights identical, A6 2/2) was 93% turnover, which paper filled in the
  post-open pass at 10:03 instead of the open while UPRO rose 1.9%: paper +0.83% vs simulator +0.25% (+58 bps;
  the fills vs the open account for +54 bps). 11-09 is 6.1% (−15 bps): the never-borrow cap (Alpaca
  `non_marginable_buying_power`, which on the paper margin account nets out the 3× fund margin requirement) cut the
  11-06 buys ×0.80, so ~$100k waited for the 11-09 repair. Every other day |Δ| ≤ 2 bps. Growth A7 after the fix:
  11-06 72%, 11-05/11-04 20% (the re-run starts from day-0 holdings, which were ~97% invested; paper completed the
  bootstrap on 11-03, as §4 specifies), 11-09 8%.
- **B2 25.8× = one rebalance annualized over 11 sessions.** 11-06's de-lever is 0.93 of the 1.13 traded; the rest
  is the bootstrap completion (0.03), its B remainder on 11-09 (0.10, the same trade, not extra) and the 11-16
  core rebalance (0.07). The research code makes the same trades. Over 126 sessions the same 1.13 is 2.3×.
- **A4/A5 = post-open drift.** Every > 25 bps fill and the A4 excess are post-open fills measured against the
  open, plus two ~$25 EFO fractional remainders; written per fill in `docs/history/forward_exam_explanations.md`.
- **No engine bug found.** No spurious trades: every slot5 trade is a decision, its repair, or the bootstrap
  completion. The old pre-open sizing bug moved slot5's sizing equity by ≤ 0.2% (11-06: $920,713 vs $918,937). The
  `available` mask never flipped (all funds had bars every day). Window-start sensitivity of the held-L band (1400
  sessions vs history from 2020: L 3.085 vs 3.112 before 11-05) is the spec as frozen (§4: the re-run uses the
  slot's lookback), not a fault.

No rule, threshold, reading or spec changed; nothing here invokes §8.3 or §8.4.

## 2026-11-18: pre-open sizing at one price time (engine fix; no rule, threshold or spec changed)

The pre-open plan took equity from the broker's extended-hours mark while weighing holdings at the decision close,
so after an up evening a fully invested slot looked under-weight. slot9 sent ~$14-15k SPY top-up legs on 11-04, 11-09
and 11-11 at a real ~98.4%. None of them filled (OPG expired; the post-open pass, already on the close basis, found
nothing to do), so no exam book traded on it. From 2026-11-18 the engine plans on cash + held shares x decision close,
the basis the shadow simulator already uses. This is an engine/order-code bug fix (§4: not a strategy change). No A
item failed for it, so §8.3 is not invoked and no clock restarts.

## 2026-11-03: known paper-execution artifact (no rule, threshold or spec changed)

Alpaca PAPER has no real opening auction: on day 0 (2026-11-02) 229 of 238 OPG LIMIT orders across the paper
slots expired unfilled, 89% of the zero-fill ones with the open inside their limit (research/topics/
broker-alpaca-live.md, grade A probe). All four exam slots (slot1, slot5, slot8, slot9) were still fully invested
on day 0: every symbol they traded was also clipped by the never-borrow budget, so the old post-open pass re-planned
it from positions with `day` limits (slot1 2/2, slot5 5/5, slot8 4/4, slot9 1/1 filled). From 2026-11-03 the
engine's post-open pass completes every unfilled leg the same morning (execution/postopen.py). This is an
engine/order-code change (§4: not a strategy change) made before any exam leg was left unfilled, so no clock
restarts (§8.3 is not invoked).

How to read section A: most paper legs now fill ~09:35-10:00 ET instead of at the official open the simulator
assumes, so A1-A3 tracking error includes that post-open drift. It is a paper-execution artifact, not a strategy
result; it is measured apart (telemetry `phase=postopen`, report `shadow_slippage_postopen`) and must be reported
next to any A1-A3 figure. A live account has a real auction (re-verify its OPG fill rate on the first live day).

## 2026-11-02: paper vs live adjustments in measurement (no rule, threshold or spec changed)

The full graded list of how Alpaca PAPER differs from live is in research/topics/broker-alpaca-live.md ("Paper vs
live: every difference"). For this exam: §4 already pre-specifies the basis ("Dividends paper accounts don't receive
are added back to paper equity (Σ held shares × cash dividend on each ex-date) wherever paper is compared with a
total-return series"), so the evaluator keeps exactly that as the primary series and A1-A3 stay raw paper vs the
dividend-free shadow simulator. Regulatory fees (paper charges none) are not in §4, so they are NOT deducted in any
rule; `reported_vs_spy` shows them as a secondary figure (`live_fees_usd`, `strategy_return_after_live_fees`) and
adds `paper_minus_control_dividend_adjusted` next to the raw paper-minus-control figure. A stock split of a held
symbol is not applied by paper: it would make paper equity wrong from its ex-date, which is a §8.3 broker-plumbing
fault (restart), not something the evaluator rewrites. The monitor's own adjusted series
(`reports/paper_adjust/<slot>.json`) is informational and is not an input to any exam rule.

## 2026-12-29: engine fixes for trades that could be lost (no strategy, rule, threshold or spec changed)

An independent review found ways a decided trade could be dropped: (1) a buy the post-open or top-up pass skipped (no
quote, spread too wide, price moved past its limit) was recorded as complete, so the shortfall was never repaired;
(2) on books that trade only on change dates (slot1, slot2, slot5, slot8) a decision morning that failed or never ran was
not caught up on the next session; (3) a catch-up after a proven miss could be refused by the turnover guard. None of
them has fired on an exam slot since 2026-11-02. The fix keeps such a trade open for repair, catches a missed decision
up on the next session, and lets that catch-up (only after a proven miss, capped, off for live) past the turnover guard.

This is an engine/order-code bug fix (§4: not a strategy change). No A item failed for it, so §8.3 is not invoked and no
clock restarts. If a catch-up ever fires on slot1, slot5 or slot8, the paper decides on a different date than the
research re-run: explain both dates (the missed one and the catch-up) as `slotN YYYY-MM-DD` in
docs/history/forward_exam_explanations.md for A6.
