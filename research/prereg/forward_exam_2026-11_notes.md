# FX-2026-11 forward exam: running notes (not part of the pre-registration)

The pre-registration [forward_exam_2026-11.md](forward_exam_2026-11.md) stays byte-identical (its sha256 goes into
the verdict record). Dated observations that affect how its numbers are READ, never its rules, go here.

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
