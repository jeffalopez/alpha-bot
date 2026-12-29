# Handoff: independent review of the stock bot (2026-12-28 / 29)

For the Stock Bot chat, which takes this over from 2026-12-29. **Do not merge this branch as a whole**: take the two
approved commits, then use this folder as reference. This repo is public: keep private things out of it.

## 1. Approved by Jeff, not yet on main (you release them)

Jeff, 2026-12-29 14:16 UTC, "Yes, put both in", to: "1. Trade fixes: by Wednesday night, so they're in before the Jan 4
trades. They now include two extra safeguards ... 2. Tax-loss test: by Thursday's close, when its forward run starts. ...
The fix changes no pass mark, and no other test moves."

| Commit | What |
|---|---|
| `c52ee05d` | Trade fixes: a skipped post-open buy stays open for repair; a failed decision morning on slots 1/2/5/8 is caught up next session (capped turnover allowance, paper only); a new quarter's missing SEC index no longer stops slots 3/6; a partly failed insider feed is rebuilt. Includes the ISSUES.md entry and the forward-exam note |
| `0ffbd862` | FWD-TLH: a swap sells and buys at the same open, plus Amendment 1. **The note changes no pass mark**, threshold, pair, cost or look; no other book moves |

Land both together: `git cherry-pick c52ee05d 0ffbd862` on the newest main (they sit on `07195b90`). On that base: 3,344 passed,
23 skipped; afterwards one over-long line in virtual.py was re-wrapped (ruff clean, its 68 tests re-run). Re-run the suite after a rebase.

**Timing**
- Push after 16:05 ET (21:05 UTC) on Dec 29 or 30, never during trading and not the night before Jan 4.
- A code push alone does not release. release.yml verifies main at 07:15 UTC on weekdays and then moves `last-green`; the
  cloud dispatcher starts it 08:00-12:15 UTC if it didn't run. To release sooner, dispatch release.yml outside
  08:00 UTC - 16:05 ET.
- Confirm: `git ls-remote origin 'refs/tags/last-green^{}'` shows the pushed commit (it was `4f377f84` on Dec 29 14:20 UTC),
  then that the next morning's runs are ok.
- Rollback: `bash scripts/rollback_release.sh 4f377f84` and set the repo variable `RELEASE_FREEZE=1`, else the nightly
  dispatcher promotes main again.

**Already on main from this review** (measurement and docs, no trading change): `fee46bf3`, `07195b90`. They reach
`last-green` with the next release too.

## 2. Deadlines
- **Dec 30, evening ET:** last good push for the trade fixes, so Dec 31 is a normal day on the new code before Jan 4.
- **Dec 31 close:** FWD-TLH day 0; its amendment must be on main before it. Also the last chance to tighten or disclose
  anything in FWD-LEAN (section 4), which is **not** approved.
- **About Jan 8:** AI-test document fixes, if wanted.
- **Apr 15 2027:** the 2026 IRA contribution window closes, before the earliest May verdict (money, not code).

## 3. What to look at on Jan 4
- Slots 1, 2, 5, 8: any `aborted: turnover`. After the fix it repeats daily and reaches HALT_SAFE on day 3, by design.
- Slots 3 and 6: `ok / rebalance_day` with orders. The SEC's 2027 Q1 index may still be missing; that must not stop them.
- Slot 6: `reconcile_position[VRNS]` on the Dec 30, Dec 31 and Jan 4 mornings.
- Prewarm log: a line like `insider_opp > 0: 0` means the insider feed came back empty.
- The five virtual books with day 0 = Dec 31 should show their first fills on Jan 4 (TLH's first possible swap: Jan 5).
- Before Jan 4, run `cloud_dispatch --check-token`.
- If a catch-up fires on slot 1, 5 or 8, log both dates in docs/history/forward_exam_explanations.md.

## 4. Only proposed: nothing below is approved. Ask Jeff first
Each patch in `patches/` applies on its own to `0ffbd862`; they were not tested all together, and two touch the monitor.

| Item | Where | Why |
|---|---|---|
| FWD-LEAN: add a disclosure or withdraw it, **before the Dec 31 close** | writeups/r3_r3virtual.md | its own exposure limit will probably stop it, and it can pass without testing anything |
| FWD-TLH: stricter pass marks | writeups/r3_r3virtual.md | optional; deliberately left out of Amendment 1 |
| Retry a failed morning once, same day | patches/later_retry_once_v2.patch | changes when slots run |
| Overdraft fix for an owed trade | patches/overdraft_owed_trade.patch, writeups/r5_r5code.md | rare order path |
| Monitor fixes | patches/monitor_reports.patch, monitor_holds.patch | reports that mislead or stay silent |
| Rollback hold | patches/rollback_hold_fix.patch | a rollback is undone overnight unless RELEASE_FREEZE is set |
| AI-test document fetch | patches/ai_fetch_fixes.patch, writeups/r5_r5ai.md | needs one live SEC check first (section 5 there) |
| Go-live rule | patches/golive_rule_draft.patch, writeups/r4_r4rule.md | simulated: it proposes a no-edge book 52% of the time in May, 66% by November |
| Jan 1 review rulings | writeups/r2_r2measure.md, r2_r2data.md | growth's A1/A2 tracking; dividends paper does pay; owed split shares after a sale; spin-offs read as buybacks (slots 3/6); AI universe misses (SpaceX, Blackstone) |

## 5. Verdict
- The code and the numbers are honest: no look-ahead, the main book replicates, the forward record reconciles.
- No evidence yet that any book beats SPY, and paper trading can't show it in a useful time (100-300 years at a 2% a year
  edge). The May verdict can only show that a book follows its model.
- 3 new ideas, 8 pre-registered runs: nothing proven.

Summary page on main: research/topics/independent-review-2026-12.md. Full write-ups: `writeups/` (rN_ = round). They were
written as the review went, so a later round overrides an earlier one, and this file overrides all. Paths to scripts in them
point to the reviewers' own workspace; the scripts are not copied here.

## 6. Not copied here
The reviewers' scripts and a few operations notes. Ask Jeff's main chat for them.
