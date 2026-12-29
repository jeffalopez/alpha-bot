# Calendar / year-end review (worktree `calendar`, base 4f377f84, written Dec 29 2026)

**Short answer.** Every slot, both day labs and the virtual runner get Dec 29 - Jan 6 right in simulation. No table or
calendar runs out before Jan 2028. Two things can still cost slot3/slot6 their Jan 4 rebalance; both have a small tested
patch. Neither patch changes what any strategy decides.

## What happens on which morning (ET)
| Morning run | Decides on close of | Month/quarter end? | What trades |
|---|---|---|---|
| Tue Dec 29, Wed 30, Thu 31 | Dec 28, 29, 30 | no | daily-banded books (slots 1, 2, 5, 8) only if a band trips; slot3/6 reconcile only; slot9 tops up |
| Fri Jan 1 (holiday) | - | - | nothing: every run logs "not a trading day". A late GitHub cron can still update the virtual ledgers (correct) |
| **Mon Jan 4** | **Thu Dec 31** | **month + quarter end** | slot3, slot6: monthly rebalance. Slots 2, 5, 8: trend sleeve monthly decision, gold drift reset, and the allocator's **first live quarter-end** evaluation. Slot1 only if its band trips. Virtual: 20 monthly entries + first decision of the 5 new ledgers |
| Tue Jan 5, Wed 6 | Jan 4, 5 | no | repairs of Jan 4 legs, daily bands |

Labs (slot4, slot7): lots bought Dec 31 are held 4 calendar days and sold Mon Jan 4 at the open / 09:44 repair.
There is no yearly rebalance anywhere (the 25% small-cap tilt is a constant split of the equity weight, not an annual
event; the "annual" words in the strategies mean annualized volatility).

## Findings
### C1 (P1; would be a P0 if SEC's folder is missing) one EDGAR call can fail both stock slots on Jan 4
- `src/alpha_bot/data/live_inputs.py` `EdgarStore.scan_daily_index` (called by `refresh` in every fresh month-end build).
  On Mon Jan 4 its range is (last scan, Sun Jan 3], so it asks for `daily-index/2027/QTR1/index.json` before any 2027
  filing exists. SEC answers 403 (not 404) for something missing (repo: done-2026-11.md:331). `SecFetcher.get` returns None
  only on 404, retries 403 and then raises. The exception leaves `decide`, the run ends `error`, 0 orders.
- The sibling reader `form4_live.index_days` already treats 403/404 as "quarter not started yet"; this one does not.
- First time it can happen: the bot started in Nov. It needs a non-session gap at a quarter start (next: Jan 3 2028).
- Proof: `calendar/sec_q1.py` (real SecFetcher, stub session): Dec 31 OK, Jan 4 `HTTPError 403`. Full engine week
  (`yearend2.py 403`): slot3 + slot6 `error` Jan 4; the evening self-test fails the same way and sets DEGRADE, so Jan 5
  is `held` and the rebalance trades Jan 6, two sessions late (the off-hours `recheck` might release it on Jan 5).
- **How likely?** Probably not: a stored copy of `2026/QTR4/index.json` from Oct 1 2026 01:18 ET shows the new quarter's
  folder already there and empty, which the code handles. `2027/QTR1` could not be fetched on Dec 29 (error, cause not
  shown). Against: another project has an open issue titled "the Form 4 refresh fails until a new quarter has its first
  index" (title only, page not readable). New Year's Day is a holiday, so the Oct 1 pattern may not repeat. My guess 15-25%.
- The Mac does not rescue it, see C2. GitHub's own prewarm (Jan 4 03:05 ET) would fail the same way, and so would a
  release dry run that morning.
- Fix: `calendar/new_quarter_index.patch` + `test_new_quarter_index.py`: in a quarter's first 5 days a 403/404 on the
  listing means "nothing yet"; the scan pointer stays put so nothing is skipped; every other refusal still stops the build.
  Fails before, passes after; test_live_inputs, test_smallmid_live, test_cache_format pass (format fingerprint unchanged:
  **do not bump FORMATS["live"]**, that would make Jan 4 a cold build). Data plumbing, no trading-rule change.
- Without a release: dispatch paper-trade.yml with prewarm=true, force=true between ~23:30 ET Thu Dec 31 and 18:59 ET Fri
  Jan 1. The runner's UTC date is then Jan 1, the scan ends Dec 31, and the Jan 4 run is a cache hit. The cloud
  dispatcher won't do this itself (Jan 1 is no session). Reasoned from the code, not run.
- Confidence: certain on the code path; the trigger is the uncertain part.

### C2 (P1) a failed morning run has had no same-day retry since Nov 18
- `ops/fallback.py` `paper_ran`: any runs.log line except "outside the OPG window" counts as "ran", including
  `execute error` and `execute aborted`. The Nov 1 decision ("never becomes a second retry loop") was made when a 13:50 UTC
  retry cron existed; it was removed Nov 18. `github_runs_gate` says "if that run failed, the local run is the remedy", and
  the safeguards doc says an abort is retried by "the second cron entry": neither is true now.
- Failure: any passing error at 08:07 (EDGAR 5xx, Alpaca timeout, a late SPY bar) costs the slot the day, with 78 minutes
  of window left. On Jan 4 that is the monthly rebalance. It is caught up on Jan 5 at the earliest.
- Proof: with the C1 error in runs.log, `paper_ran` returns that error line for slot3 and slot6. Record: slot3 aborted
  Dec 1 08:07 and nothing ran again that morning (that one would have aborted again; it was a guard limit).
- Fix: `calendar/retry_failed_morning.patch` + `test_fallback_retry_failed.py`: `error` / `aborted` lines are not evidence,
  so the Mac's 09:12 run retries (its two starts bound it). `halted`, `held`, `noop` unchanged. In the simulated week a
  09:13 retry trades Jan 4 normally. Order ids are deterministic, so a second run can't double an order. It changes when a
  failed slot trades, not what; and it reverses a written decision, so it is the lead's call. 139 related tests pass;
  `test_fallback.py::test_lock_blocks_a_second_instance` hangs in this sandbox with and without the patch (not run).

### C3 (P2) built-in holiday table ends Dec 2027
`monitor/records.py` NYSE_HOLIDAYS covers 2026-2027 and matches the rule calendar exactly. From Jan 17 2028 the
fallback calendar and the cloud dispatcher treat holidays as sessions (a wasted run; the engines use the broker calendar).
`data/events.nyse_holidays` computes any year.

### C4 (P2) `forward_exam.offline_progress` crashes on Feb 29 2028
`horizon.replace(year=horizon.year + 1)` raises ValueError on that one day. Status display only.

### C5 (P2, latent) the AI-analyst ledgers silently lose their price drift if the February universe refresh is skipped
`strategies/ai_tilt.py` `universe_rows`: weight = snapshot cap x close / close on the snapshot date, but when that date is
outside the 130-session window the drift is set to 1.0 with no warning. With only the Oct 30 2026 snapshot that starts at the
May 28 2027 month end (Apr 30 is still right): `calendar/snap.py`. The refresh is a by-hand job (first weekend of Feb), so a
missed one goes unnoticed. Suggest an error or `waiting` instead of 1.0; check the prereg before touching it.

### Not a calendar issue, but look before Jan 4
slot6 holds VRNS; the Dec 28 monitor found no Alpaca and no Yahoo bar for it that day. If it was acquired, check that the
dead-holding path handles it (1 of 100 names).

## Checked and sound
- **Calendar source:** broker calendar, 45 days ahead, so Dec 31 is known as month end the same evening. `today` is the broker clock
  in New York time; UTC date rollover can't move a session. 2027 holidays and early closes right (Nov 26 is the only half day).
- **Real state files** of all 7 slots, 2 labs and 37 ledgers load and plan for Dec 29 - Jan 6. Real books + synthetic prices
  trip the turnover guard (prices don't fit the books), so trading was judged on a fresh 3-week run instead.
- **Fresh run Dec 14 - Jan 6** (Dec 24 half day, Dec 25, Jan 1): right decision date and fill date each day, 440 orders with
  440 distinct ids across the year change, cash never negative, no holds, no false "stale bars" after the 4-day gap.
- **Quarter-end allocator / month-end decisions:** 18 strategies x 6 random histories x 6 dates: the live decision equals the same
  row computed months later. Dec 31 is not mistaken, and no other day is taken for a quarter end.
- **Virtual:** the 5 Dec 31 ledgers wait until Dec 31 is complete, decide on it once, fill at the Jan 4 open, count Jan 4 as
  session 1. Look 1 (session 252) = Jan 3 2028 as registered. A missing VIX print delays only spy_vixtarget, which catches up.
- **Forward exam:** day 0 Nov 2, session 126 = May 5 2027, session 252 = Nov 3 2027: match the registered dates.
- **Schedules:** dispatcher and Mac plan nothing on Jan 1 and everything on Jan 4. The Mac's prewarm at 22:05 PT Dec 31 builds the
  right month end. Budget month and cache-month rollover fine. Monitor on the holiday: nothing declared missed, weekly page written.
- **Fees:** FINRA fee holiday ends Dec 31 and 2026 rates resume Jan 1, as coded. Tax rates are flat assumptions (2026 brackets).
- FOMC date table stops at 2022 on purpose (research only, no running slot uses it).

## Not covered
Real price history (hosts blocked), so actual Jan 4 turnover against each slot's limit is untested. Actions cache behaviour and the
Mac's launchd state can't be seen from here.
