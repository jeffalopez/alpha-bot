# r3gate: last check before the fixes can reach the trading bot (round 3, Dec 29 2026, base 4f377f84)

## Verdicts

| Patch | Verdict | Why |
|---|---|---|
| `jan4_fixes.patch` (skipped buy, lost decision morning, SEC 403) | **SHIP before Jan 4, unchanged** | No input found where it is worse, apart from the louder abort in finding 3. Good day: identical on all 7 slots |
| `insider_incomplete.patch` | **SHIP before Jan 4, with two changes** | Right idea, but it had no tests and missed a third silent path (below). Both fixed in the ship patch |
| `rollback_plus_security.patch` | **SHIP, with two small changes** | Sound. One stale doc line and one leftover of the rename hole fixed. Touches no order, size or strategy |
| `proposed_retry_once.patch` | **LATER, never as written** | Found an input where it is worse: it burns the slot's repairs twice as fast. Fixed version ready: `later_retry_once_v2.patch` |

**Files** (against origin/main, ruff clean, ISSUES.md not touched): `ship_trading.patch`, `ship_ops.patch` (each applies alone; together no
conflict), `later_retry_once_v2.patch` (on top of both). Scripts: `r3gate_scripts/`.

**Rollback plan**
1. `bash scripts/rollback_release.sh 4f377f84`. The next run uses the old code; the state files stay readable (one new field, which old code ignores). If the ops patch is NOT on main yet, also set the repo variable `RELEASE_FREEZE=1`, or the nightly dispatcher undoes the rollback.
2. Revert the commit on main, then `gh workflow run release.yml -f force=true`. For slots 1, 2, 5, 8, set RESYNC by hand after any later decision morning that fails, because the old code loses it.

## What I found

### 1. Retry-once makes a bad case worse (P2 in the patch, not in today's code)
- A slot gets 3 repairs. The engine counts one per *run*, so with a retry a refused order uses 2 per morning. The slot then gives up on the
  2nd morning and stays off target until its next decision. Seed 810204: CCC at 22.8% instead of 11.2%, where the same day without the retry ends on target.
- `later_retry_once_v2.patch` counts a same-morning re-run once. That seed then ends on target; new tests fail without it.
- Why not now even so: on Jan 4 its gain is one day (the catch-up trades on Jan 5 anyway), in a case I'd put at 1-3%. It reverses a
  written decision (2026-11-01) and is a new path on the busiest morning. Ship after the Jan 4 repairs are done (about Jan 8).

### 2. The insider patch missed the likelier failure (P1 if it triggers, same class as r2fresh #2)
- `form4_live.sync_day` only logs a filing it couldn't fetch. If SEC starts refusing midway through the filings (its rate limit is a 403,
  which this client doesn't retry), the result came back short, marked complete, and was cached for the month.
- Now more than 5 unread filings also means "not final, rebuild next run". Five or fewer is still final, so one filing SEC never serves
  can't force a rebuild every morning. The limit of 5 is my judgment. Added 5 test cases (the patch had none).
- Effect in the slot6 rehearsal, feed down at the prewarm: old code buys 9 of 100 wrong names and keeps them all month; new code buys the right 100.
- Cost to know: if the feed is still down on the Jan 4 morning and back on Jan 5, a repair on Jan 5 corrects the book (turnover 20% instead of 2%). No repair due = no correction until February.

### 3. One case where the lost-decision fix is louder than today (accepted)
If the turnover guard refuses a change-date book (slots 1, 2, 5, 8), today's code aborts once, then silently keeps the old book. With the fix
it aborts every morning and the monitor sets HALT_SAFE on day 3. No order differs, but a *later* decision that would have passed is held
until two clean evenings. Slots 3 and 6 already work this way. I think loud is right; it needs someone to read the alert.

### 4. Two gaps left open, not made worse by any patch
- A decision missed while an older trade is still being repaired is traded as that trade's *last* repair, so it may stop short (seeds 710305, 720143; same on old code). P2.
- A run killed after sending whose state push is also lost can still be called complete (seed 720145). This is orders.md E4. P2.

### 5. Ops patch: what I changed
- `ARCHITECTURE.md` still said any dispatch ends a rollback hold. Now "only a force=true dispatch".
- release.yml's score check listed files *with* rename detection, so a renamed score file did not show as removed. Now `--no-renames` there too.
- Checked: nothing else sends `force=true`; `local_release.sh` still respects the hold; `pull_request*` triggers are forbidden here, so dropping those runs from the minute count hides nothing of ours.

## Evidence

**Random kill / re-run machine, new seeds**

| | old code | trading patches | + retry as proposed | + retry v2 |
|---|---:|---:|---:|---:|
| `sm.py`, new seeds: episodes | 635 | - | 629 | - |
| - decision lost | 22 | - | 4 | - |
| - wrongly "complete" | 7 | - | 1 | - |
| `sm3.py`, 400 paired episodes: ended off target | 36 | 6 | 5 | 4 |
| - off target only with the patch | - | **0** | **1** | 0 |
| - negative cash, short, over-buy, double id | 0 | 0 | 0 | 0 |
| - average distance from target at the end | 0.202 | 0.106 | 0.101 | 0.100 |
| `sm3.py`, 250 more paired episodes, final ship patch | 15 | 2 | | |
| - off target / over-bought only with the patch | - | 0 / 0 (one over-buy, seed 920179, on both) | | |

`sm3.py` is mine: old and new code meet the *same* faults run for run, plus the evening flags (RESYNC, DEGRADE, HALT_SAFE), kill switch,
data outages, a symbol refused for days, monthly and change-date books. In `sm.py` the mid-session "halted on its own fills" cases (E3) are as frequent on both.
The trading patches trade about 7% more in total. I read all 9 pairs where they traded over 5% more without ending closer, or ended further
off: every extra trade is a decision the old code dropped, or (810329) the repair of a skipped buy. Two are worth knowing: after an outage the catch-up can trade a book that a new decision replaces the next day (seed 920204, one
extra round trip), and a $943 whole-share account ended 34% off instead of 23% from share rounding (920052).

**Jan 4 rehearsal** (`rehearse_jan4.py`): real Dec 28 state files, real strategies and slot config, the real evening monitor, Dec 29 - Jan 8.

| Failure on Jan 4 | Old code | Trading patches |
|---|---|---|
| none | slots 1, 2, 3, 5, 6, 8 trade (slot9 has nothing to do) | **identical**: same runs, order counts, equity and distance from target every day |
| data down, late SPY bar, broker 503, `halt` switch | slots 1, 2, 5, 8 **never trade the decision**; 3, 6 trade Jan 5 | 1, 2, 5, 8 also trade Jan 5, once |
| no run at all; DEGRADE hold; died after sending; every order refused; price gap at the post-open pass | fixed by Jan 5 | identical |
| price gap only at the top-up pass | no slot affected | identical |
| SEC 403 on 2027/QTR1 | slots 3, 6 error, trade Jan 5 | trade Jan 4 |
| insider feed down at the prewarm | slot6 9 of 100 names wrong | right book |

(calendar.md has the SEC case trading on Jan 6, because there the evening self-test fails too; I did not run the self-test.)

**Limits of the rehearsal.** Prices are synthetic, so it proves which mornings trade, not Jan 4's sizes. For slots 1, 2, 5, 8 I first set the
book to what the strategy wants on those prices (dates and counters stay real); without that the turnover guard trips. Slot1's band was made to trip with a -5.5% day.
The rehearsal never hit the exact skipped-buy bug; that one is proven by its unit tests and by `sm.py`.

**`HYPOTHESIS_PROFILE=thorough`** with all patches as handed over, the profile's 3,000 examples: risk, execution, postopen, engine, live, fallback, edgar, monitor,
signal, slots: all pass. The post-open and edgar files were run again on the final ship patch: pass (10).

**Targeted tests on the final ship tree:** 807 pass (execution, post-open, live, monitor, rehearsal, replay with goldens unchanged, cache format:
no cold rebuild). Ops set: 686 pass, 21 skipped; one test left out because calendar.md reports that it hangs in this sandbox on unpatched code too (`test_lock_blocks_a_second_instance`).

## Before and after the release
- **When:** evening of Dec 29 or 30, after 16:05 ET, so Dec 30/31 mornings run it before Jan 4. Not in the night before Jan 4. ship_ops edits release.yml, so a push starts the release by itself and promotes everything on main.
- **Log with it** (not done here): the ISSUES.md decision that reverses part of 2026-12-01, and the dated engine-fix note in `research/prereg/forward_exam_2026-11_notes.md` (wording in r2patch.md section 5).
- **Jan 4, read first:** any `aborted: turnover` on slots 2, 5, 8. That is the one abort the fix cannot cure by itself.
- The full test suite was not run here (brief). The release run does that before it moves the tag.
