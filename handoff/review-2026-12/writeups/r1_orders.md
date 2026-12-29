# Round 1: order path (reviewer "orders"), Dec 29 2026, code at 4f377f84

Method: read the whole order path; built a randomised kill / re-run machine around the real `LiveEngine`
(`orders_scripts/sm.py`) and one around `DayLab` (`orders_scripts/lab_sm.py`): random process kills at any broker call,
API 503s, POSTs that land but lose the response, async rejections, OPG expiry and partials, slow and partial `day`
fills, gaps, lost state pushes, 5-7 runs a day. About 2,000 engine episodes / 160,000 runs. Also read every real report in
paper-reports (slots 1-9, 60 post-open passes, 414 lab orders). Nothing touched Alpaca.
Proposed fixes: `orders_scripts/proposed_fix.patch` (A, B, C, D). Existing order, monitor, lab, live and rehearsal tests pass
with it (targeted files, not the full suite). Failing-before tests: `orders_scripts/test_zz_orders_*.py` (copy to tests/).
On 4f377f84 the `a`, `b`, `c` tests fail; with the patch all pass except `b`::test_flatten_release (the open question in C).
`d`, `e`, `f` only print the day-by-day result.

## Findings, ranked

### A. P0 (first real use is Dec 31 / Jan 4): a buy skipped by the post-open or top-up pass is forgotten, and the trade is called complete
- Where: `execution/live.py:2142` `lt["bp_clipped"] = clipped`. `clipped` ignores legs the pass SKIPPED (price past the
  original collar) or left out as frozen. `_reconcile` then sets `complete = full and not bp_clipped`.
- When it loses the buy: the morning clip cut the buy, and either (1) pass 1 bought part, the TOP-UP (built 12-22, no round 2 report
  in the record yet) skips the rest: the morning leg is already `superseded_by` pass 1's filled order; or (2) the
  morning's small clipped leg filled, or was clipped to 0 shares (never in `pending`), and pass 1 skips the rest.
- Proof: `test_zz_orders_a.py`. Rotation 97% BBB -> 97% AAA, AAA up 3% (collar 2%): (1) 3.0% invested, (2) 0.04% invested,
  next morning `trade_reason=None, complete=True`, while the log says "repair next run". The random machine also found (2)
  by itself (seed 20028: SPY 1% vs 34% target, `complete=True`).
- Effect: under target until the next decision, up to a month, no alert. `postopen.topped_up` also tells the monitor all is
  bought. If the shortfall is big, the next rebalance can also trip the turnover guard (see C).
- Real record: not hit yet (all 60 passes checked: every skipped buy had an expired morning leg, so it was repaired).
  12-02 is the shape to fear: slot3's pass was clipped AND skipped 3 buys. On Jan 4 expect ~1-2% of equity per name in
  slots 3/6; in the ETF slots (1, 2, 5, 8) a whole fund, but rarer.
- Fix: count skipped / frozen buys as short, 2 places. Touches trading: only makes the existing repair run. Confidence: high.

### B. P1: a decision day whose run aborts, errors or is halted is lost for good in slots 1, 2, 5, 8
- Where: `live.py:1096` `missed_rebalance` leaves out "custom dates" (banded) strategies; the monitor sets RESYNC only for
  `missed_run` / `late_run` (`monitor/run.py:222`), not for aborted / error / halted / kill-switch days.
- Proof: `test_zz_orders_b.py`: stale SPY bar all morning, a 503 on `get_assets`, or `halt` for one day, each on the
  decision day: every later run says `ok, reason=None` with the old book. In the random machine this was the most common
  real failure (11 of 220 episodes with API errors; 0 of 220 on the same seeds with the fix).
- Effect: old weights until the next band trigger (1-2 weeks on slot1's real dates). Monthly slots 3/6 are covered by
  12-02's catch-up. A same-morning retry (09:12) that succeeds also saves it. Not seen in the real record for these slots.
- Fix: catch up whenever no run has completed since the latest decision's fill day (`decision_never_seen`).
  Touches trading: one catch-up trade that should have happened. Confidence: high. Worth having before Dec 31.

### C. P1 (kill switch, matters for go-live): after `flatten` is released the slot can stay in cash forever
- Where: turnover guard, `live.py` ~1185 (`boot` only for bootstrap / strategy_switch) + the reason chain.
- Proof: `test_zz_orders_f.py`: flatten fills, switch released: next day `reason=None`; every session from the next
  decision on aborts with "turnover 95.0% > limit 25.0% (likely bug)", 15 sessions in a row to the end of the test.
  Hits any strategy whose own rebalances are small (limit = max(25%, 1.5 x its largest)).
- Inconsistent too: if the flatten did NOT fully fill, releasing the switch re-buys next morning as a `repair`.
- Fix in the patch: the first trade after a flatten gets the bootstrap limit. Left as a decision: whether release should
  re-enter at once or wait for the next decision day (GO_LIVE says "then stay flat", nothing about release). High confidence.

### D. P2, permanent when it happens: day lab books a filled order as 0 filled
- Where: `daylab.py` `_submit`, "landed despite" branch: copies the order's status but not its fill. A market sell is already
  `filled`, so `refresh_orders` never looks again: phantom lot, `reconcile_mismatch` + `lot_not_at_broker` + entries
  blocked every day until someone edits the state.
- Proof: `test_zz_orders_c.py`; `lab_sm.py 2000 300 race nolost fast`: 5 of 102 episodes stuck before, 0 of 100 after.
- Needs a POST whose response is lost and whose first lookups fail, so rare. Never in the record. Fix: 3 fields. No trading change.

### E. P2: smaller ones (not patched)
1. **Repairs trade the whole book, not the missed legs.** Real: slot3 12-04 traded 8 names when 2 were missed, 12-07 4
   when 1 was; slot6 12-04 8 vs 5, 12-07 5 vs 1. Extra dip-buys of ~0.6-1.3% of equity a day; and the new names can miss
   too, which used up the 3 repairs and raised slot3's and slot6's 12-08 "repairs exhausted" alerts (slot3's ADBE and FICO
   were never part of the 12-02 trade's missed legs). Fix = repair only missed symbols; changes trading, so a decision.
2. **Names frozen by a one-morning data glitch on a monthly rebalance are never traded that month**
   (`test_zz_orders_e.py`): the trade is "complete" because the frozen name never had an order. In the record only dead or
   non-target names were frozen on slot6; not hit.
3. **Post-open passes can halt on their own fills.** `_reconcile` reads positions, then looks up each pending order one by
   one (73 on slot6 on 12-02); a fill in between = "mismatch", halted + alert. The top-up runs exactly when orders are still open.
   A later start that morning (10:20 / 10:40) recovers. The same gap (cash read before a sell fills, positions after)
   sized a pass on 68% of true equity in seed 1015 and called it complete. Fix: re-read once before halting, and re-read
   when equity at the prior close moved > 1% since the morning.
4. **Lost push after orders went out.** Engine: yesterday's own ids are "unknown_order" -> 2 halted sessions. Lab: if the exit
   filled, a phantom lot blocks it for good (`lab_sm.py 2`). Both could adopt their own deterministic ids.
5. **Switching a slot back to an earlier strategy** finds its old state file: 2 halted sessions, then trades
   (`test_zz_orders_d.py`). Archive the old file when a strategy leaves a slot.

## Checked and found sound
- Over all episodes, patched or not: no duplicate id, no short, no negative cash. One "over target" flag, explained by buying
  ~7% below the prior close (sizing basis, by design). No halt while state was kept, apart from E3.
- Client ids: unique across slot / strategy / side / leg / pass (`w f p q`), under Alpaca's 128. Order paging at 500, transient-POST handling.
- Sells before buys, never-borrow clip at the limit price, fractional rounding, $1 / $25 minimums, tick rounding, non-fractionable
  names, open fractional legs counted in the pass, kill switch cancel, sell-only passes, strategy switch (forward).
- Real record: every post-open budget was within cash; pass equity vs morning equity within 1.1% on all days;
  slot4 / slot7: 414 orders, every past lot closed, no residuals, no alerts; no engine position gap. slot6 PCRX (11-20) was a corporate action.
- "Repairs exhausted" leaves a slot under target when 3 mornings in a row fail to fill. Known design, alerts.
- Not covered: `virtual.py`, the live circuit breaker's maths, live_locks (only through their existing tests).
