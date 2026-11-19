# FX-2026-11 forward exam: running notes (not part of the pre-registration)

The pre-registration [forward_exam_2026-11.md](forward_exam_2026-11.md) stays byte-identical (its sha256 goes into
the verdict record). Dated observations that affect how its numbers are READ, never its rules, go here.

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
