# r2patch: attack on the proposed trading fixes (round 2, Dec 29 2026, base 4f377f84)

**Verdict.** The three bugs are real. **All of the proposed trading patches had defects of their own**; two of them could make
the bot trade when it should not. `round2/jan4_fixes.patch` is a rewritten, smaller set with tests. It passes everything I ran.

| Fix | Bug real? | Proposed patch safe? | Go for Jan 4? |
|---|---|---|---|
| **B** lost decision morning (slots 1, 2, 5, 8) | yes | **no, neither version** (2 defects each) | **GO, my rewrite** |
| **A** skipped buy called "complete" | yes, but P1 not P0 | **no** (2 defects) | **GO, my rewrite** |
| **SEC** new-quarter 403 (slots 3, 6) | yes, if SEC answers 403 | yes | **GO, unchanged** |
| RESYNC on aborted / halted / error (datarisk #1) | alternative to B | trades on days with no decision | **NO** |
| **C** first trade after a flatten | yes | not needed: no kill switch is set | **LATER** (before anyone uses `flatten`, and before live) |
| **D** day lab lost response | code path as described; I did not re-run it | not needed: 0 of 414 lab orders | **LATER** |

## 1. The bugs, re-proved on unpatched code with my own scenarios (`r2patch_scripts/`)
- **B** (`adv.py`): a change-date book decides Nov 3 (AAA 30% -> 45%). On the Nov 4 morning the data call fails, or the `halt` switch
  is on, or no run comes (no flag). Every later morning is `ok / no trade`; the book stays at 31% / 28% instead of 45% / 15% to the end.
- **A** (the orders reviewer's two rotations re-run, collar 2%, price +3%; I rebuilt both as repo tests): 3.1% invested (top-up skips) and 0.04% invested (clip cut the buy to nothing);
  next morning `complete=True`, no repair.
- **SEC** (real Dec 28 states, year-end week with a 403): slots 3 and 6 `error` on Jan 4, `held` on Jan 5, trade Jan 6. Patched: both run
  `ok / rebalance_day` on Jan 4.

**How likely on Mon Jan 4?**
- B: low. Slots 1, 2, 5, 8 have 38 mornings each and no abort, error or halt (0 of 152, so at most ~2% per slot-morning). The whole
  desk had one missed day (12-11) and one abort (slot3, 12-01). My estimate is 1-4% that some slot is hit. But slots 2, 5 and 8 all
  decide on Dec 31, and one shared fault (data API, a late SPY bar) hits them together.
- A: very low, about 1% or less that it changes a book on Jan 4. In the 60 real passes, 9 of 425 buy legs were in the state where a
  skip would be lost, and none of those was skipped. In slots 3/6 some other leg nearly always misses too, which forces a repair
  that hides the bug. The case that matters is an ETF slot (a whole fund). Orders.md called this P0; I rate it P1.
- SEC: calendar.md's 15-25% guess is as good as I can do; nothing new to add.

## 2. What was wrong with the proposed patches
**B, both versions (`decision_never_seen` and `fix_lost_change_date`):**
1. **Repair loop with no end.** If one order fails every day with an account-type refusal, no run ever completes. Today the bot does
   3 repairs, alerts "repairs exhausted" and stops. With either patch the catch-up fires next, resets the repair counter, and it
   goes `resume, repair, repair, repair, resume, ...` for as long as it lasts (`adv2.py` case 4: still going after 8 sessions).
   The monitor's bad-run hold (day 3) would slow it, but the engine must not depend on that.
2. **Double trade.** If the run dies after its orders went out and they all fill, the next morning trades the whole book again
   (`adv2.py` case 3: 6 more orders). Cause: they look only at `last_completed`, not at whether the decision was already traded.
- The orders version also applied the rule to monthly slots, where it adds only these false positives.
- **My version** folds the rule into `missed_rebalance`: change-date books only, decision date >= last completed session, **and** no
  trade recorded after that decision. It fixes both, and a rule on dates alone needs no calendar.

**A:**
1. The `frozen` clause: a name that filled at the open and is then halted at 09:45 counts as short, so the next morning's repair
   trades for nothing (4 orders in my test). Dropped. (A name frozen by bad data on a rebalance day is datarisk #2, a separate decision.)
2. **Live mode:** the leftover-cash top-up buys a few dollars more of names already bought in full. If one gaps between the two
   passes, the patch marks the whole trade short and repairs it next day. Now only a name the first pass skipped too counts.

**RESYNC on aborted / halted / error:** it does catch B up, but it fires after *any* bad morning. With no decision pending the bot still
trades the whole book back to target (`adv.py` case 1c: 3 orders on a day that should have none). It also needs the evening
monitor to have run, which failed on 12-11. B's rule makes it unnecessary.

**SEC:** I tried to make it skip filings. It can't: the scan pointer only moves to the last file actually read, the old quarter is asked
first and still stops the build on a 403, and a rate-limit 403 in the first 5 days only delays those days to the next scan. The one
cost is ~20 s of retries.

## 3. Attack results for the final patch
| Case | Result |
|---|---|
| Real state files of slots 1, 2, 3, 5, 6, 8, 9 (Dec 28), run as Dec 29, Dec 30, Jan 4 | **same decision as unpatched on every slot**; no new trade |
| All 190 full mornings in the real record since Nov 2 | rule fires only on 12-02 for slots 3 and 6, exactly as today |
| After a completed run yesterday | cannot fire: a decision date >= yesterday's session is today's decision, which trades anyway |
| Missed run + RESYNC, or abort then DEGRADE | one `resume`, plus the normal repair of clipped buys; flag consumed |
| `halt` 2 days, then released | catches up the missed decision once (monthly slots already do this). **New for slots 1, 2, 5, 8** |
| Dry-run only on the decision day | not counted as done; the next real run trades it |
| No trade yet / new strategy | bootstrap or switch path, unchanged |
| Skipped buy every single day | 3 repairs, then stops; same number of orders as unpatched |
| Turnover guard trips on a decision | now aborts every day until fixed, so the monitor goes to HALT_SAFE on day 3. Before: one LOG line, then silent. Same as slots 3/6 |
| Random kill / 503 machine, 150 episodes, same seeds | lost decisions 6 -> 0, wrongly "complete" 1 -> 0, no new violation type |
| Shadow / virtual | `resume` and `repair` are already replayed from the decision log; `virtual.py` doesn't use this code |
| Live engine | same paths; test added for the top-up case |

The state-file run uses the real states and real last decisions with flat synthetic prices, because no market data is reachable here. So
it proves the *decision to trade*, not Jan 4's order sizes.

**Would fix A have changed the past?** No. After every real pass that skipped a buy, the next morning was already a repair, a
rebalance day, or out of repairs.

**One rule change to know about:** ISSUES' 2026-12-01 decision left banded books out on purpose, because their dates are recomputed.
The new rule keeps that protection (a recomputed older date never counts) but reverses the exclusion, so it needs a dated decision.

## 4. Tests run (single process, on the final patch)
- 275 passed: execution, month_start, postopen (4 files), bp_clip, order_path_gaps, strategy_switch, collar, robustness.
- 331 passed: `tests/replay` (**goldens and fixtures unchanged**), live_path, live_inputs, smallmid_live, cache_format (**no format bump**),
  reliability, budget parity, monitor, live_monitor, pacing, vehicles, shadow top-up.
- 128 passed: property engine / postopen / execution / live / monitor / edgar, and the three rehearsal files.
- 98 passed: check_docs, architecture_doc, property strategies. `ruff check .` clean.
- Of the new tests, 9 fail on origin/main. Against the proposed patches, both B versions fail "died after sending" and "never
  reopens exhausted repairs"; the orders patch also fails the halted-name and live top-up tests.
- **Not run:** the full suite, and `HYPOTHESIS_PROFILE=thorough`, which CLAUDE.md §7 asks for before merging engine changes.

## 5. Does the forward exam allow this mid-window? Yes
- §4: "**Any strategy or parameter change ends that candidate's exam** (§9). Engine/order-code bug fixes are not strategy changes (§8.3)."
- §8.3: "A fault in our code, data or broker plumbing (A fails for a documented reason that isn't the strategy) may be fixed. That
  candidate's clock then **restarts** at the first fill after the fix, at most 2 restarts per candidate."
- The restart is tied to an A item *failing*. None has failed for these bugs. The repo's own precedent, 2026-11-18 in
  `forward_exam_2026-11_notes.md`: "This is an engine/order-code bug fix (§4: not a strategy change). No A item failed for it, so §8.3 is
  not invoked and no clock restarts." So: no restart. **If B hits an exam slot before the fix is in, that argument is much weaker.**

**To log with the release:**
1. A dated note in `research/prereg/forward_exam_2026-11_notes.md`, worded like the 11-18 one: what changed, that it never fired on
   an exam slot, §8.3 not invoked, nothing in the prereg changed.
2. ISSUES.md, Decisions: B reverses part of the 2026-12-01 decision; A; the SEC fix. (Not edited here, as asked.)
3. If a catch-up ever fires on slots 1, 5 or 8: the paper then decides on a different date than the research re-run, so A6 needs both
   dates explained as `slotN YYYY-MM-DD` in `docs/history/forward_exam_explanations.md` (the missed date and the catch-up date).

## 6. Releasing it
- No state schema change. The only new field is `last_target.postopen.short`, which older code ignores, so a rollback is safe.
- Land it after a day's post-open passes are done (after ~11:00 ET) and before the Jan 4 run. The Mac and GitHub both run `last-green`,
  so it helps only once that tag has moved.
- If it does **not** land: on the evening of Jan 4, set RESYNC by hand for any of slots 1, 2, 5, 8 whose morning ended `aborted`,
  `halted` or `error` (datarisk's workaround). It works, and on a real decision day its side effect doesn't matter.
