# r5code: last fresh look at the trading code (round 5, Dec 29 2026, on 07195b90 + `ship_trading_final.patch`)

**Sign the change: yes.** One new bug found, in code that is already live and not touched by the change. It needs a negative
cash balance on a decision morning, which has never happened (272 slot mornings since Nov 2: lowest cash was +0.51% of the account).

## New finding

### N1 (P2 today, P1 if it triggers): an overdraft cure on a decision morning throws that rebalance away
- **Where:** `execution/live.py`. The morning run picks `raise_cash` before it looks at `is_decision_day` (line 1092), and saves the new target with
  today's decision date (line 1300). The post-open pass then sets `lt["bp_clipped"] = clipped or bool(short)`, i.e. False (line 2174).
  The next reconciliation sees every sell filled, so the trade is `complete`: no repair. `missed_rebalance` sees today's
  decision date, so no catch-up either.
- **Inputs -> result:** cash -$300 on Nov 2 (month start), target "sell all BBB, buy 97% AAA". Morning sells a few BBB. From Nov 3 on: `reason None`,
  account still 99% BBB, recorded target AAA 97%, on every day simulated to Nov 10. A monthly book (slots 3, 6) would hold the
  old book until the next month end; slots 1, 2, 5, 8 until their next change date (read from the code, not simulated).
- **The code promises otherwise:** its own note says "the target trade resumes as a repair". That is only true with no post-open
  pass, by accident: a negative budget makes the empty buy list look "clipped". On paper the pass is due whenever a leg is sent.
  Came in with ebef45cc (Nov 3).
- **Proof:** `r5code_scripts/overdraft_repro.py` (copy into `tests/`, run with `-s`): normal day, overdraft with the pass, overdraft without it.
- **Fix (written, tested, not pushed):** `r5code_scripts/overdraft_owed_trade.patch`. The cure remembers whether a trade was due that morning; if so
  the next morning repairs. If none was due, nothing changes (the existing test of that still passes). It applies on top of the ship change.
  The new test fails without it and passes with it; 341 related tests pass (1 failure is only my copy lacking the `ops/` folder; it passes in the worktree).
- **Touches trading:** yes, only after a negative cash balance. Confidence high. **No reason to hold the release or rush this in before Jan 4.**

## Housekeeping, not a bug in the bot
- `tests/test_paper_adjust.py` in this worktree still has merge-conflict markers (lines 461-533): `missing_tests.patch` collides with the test
  added in 07195b90. Keep BOTH sides; with the markers removed the file passes. Left unresolved it can't be imported, so the full suite and the release gate fail.
  It is not in `ship_trading_final.patch`.

## The change, line by line: what I tried to break
- `missed_rebalance` for change-date books: the ">= last completed session" test is right (a run on session L decides on the close before L). A decision made on
  the last trade's own fill day is still caught. A run that died after sending is not traded twice.
- `catch_up_limit`: only ever raises, never above 205%; bad or missing state gives the normal limit; NaN in either figure can't widen it past the other.
  An unfinished last trade keeps its own carried limit, so slots 3 and 6 (both unfinished today, repairs used up) are unaffected on Jan 4.
- `short` / `topped_up`: cleared when the top-up buys the name; a name skipped every day still stops after 3 repairs (`partial_only` stays False).
- New-quarter 403: on Jan 4 and 5 the 2027 folder may be missing; the pointer stays on the last file read. The real client does raise `HTTPError` here.
  The stricter Form 4 listing can't kill a cached morning: `topup_form4_live` catches everything.
- Unfinished insider inputs are used for that run with a warning and rebuilt next time, never cached.

## Also checked and sound
- `live.py`, `rebalance.py`, `safeguards.py`, `postopen.py` read end to end; the monitor's hold logic (`run`, `tiers`, `heartbeat`, `verdict`, `flags`, `records`).
- Real Dec 29 state of slots 1, 2, 3, 5, 6, 8, 9: no holds, no mismatches, nothing stuck pending. Slots 3 and 6 will do light runs until Dec 31's close.
- **Will the calendar itself break the nightly self-test and pause every slot?** No. All trading-critical test files run with the computer's clock set to
  Tue Jan 5 2027, 21:45 UTC: 1,183 pass, 0 fail. (A failure there would have put a hold on all slots.)

## Limits
Synthetic prices; no broker or SEC access. The fake clock covers Jan 5 only, and leaves file times real. `live_mode.py` only where it touches the change.
