# r4gate: the turnover guard after a missed decision, and the monitor patch (round 4, Dec 29 2026, base fee46bf3)

## Verdicts

| Piece | Verdict | Why |
|---|---|---|
| Three trading fixes + insider feed (`round3/ship_trading.patch`) | **SHIP before Jan 4**, unchanged | Nothing new found against them |
| r3fresh's `turnover_catchup.patch` | **DON'T ship as written** | Right idea, but on ordinary mornings it relies on the strategy's own date list, which moves. Three gaps below |
| My replacement `catch_up_limit` | **SHIP before Jan 4** | Same cure in every simulated case. It cannot act the morning after a completed run |
| `monitor_reports.patch` (split out of `monitor_truth.patch`) | **Safe any time** | Never places or clears a hold |
| `monitor_holds.patch` (the rest, with one fix) | **After the Jan 4 repairs** (about Jan 8) | Better check, but it changes when HALT_SAFE is placed |

**Files** (all in `round4/`, ruff clean, ISSUES.md not touched)
- `ship_trading_final.patch`: against origin/main. The four fixes plus `catch_up_limit`, tests included. Use this one, not `round3/ship_trading.patch`.
- `monitor_reports.patch`, `monitor_holds.patch`: each applies on main or after the trading patch. `round3/ship_ops.patch` applies with all of them.
- `r4gate_scripts/`: everything used below.

## 1. Is the problem real? Yes, but one failed morning almost never causes it

`ship_trading` trades the missed decision the very next morning. The guard can refuse only if **another** decision came in between and the two
moves add up to more than 1.5x the largest single one. Once refused, though, it is refused every day.

| Decision mornings made to fail, one at a time | 1 morning | 2 in a row | 3 in a row | 5 in a row |
|---|---:|---:|---:|---:|
| **Real record, Nov 2 - Dec 28** (slots 1, 2, 5, 8) | 0 of 29 | 0 of 48 | 0 of 66 | 2 of 86 (slot1) |
| slot1, real SPY closes 2013-2022 | 0 of 70 | 0 of 70 | 1 of 70 | 1 of 70 |
| slot2, synthetic prices | **0 of 200** | 1 of 200 | 2 of 200 | 3 of 200 |
| slot5, synthetic | 0 of 142 | 1 of 142 | 3 of 142 | 7 of 142 |
| slot8, synthetic | 1 of 175 | 1 of 175 | 1 of 175 | 1 of 175 |
| Same, r3fresh's rule or mine | 0 | 0 | 0 | 0 |

- When it hits slots 1, 2 or 5, it lasted at least 10 sessions in every case, up to 57 (slot8: 9). So "refused daily for weeks" is true; "likely" is not.
- slot2, month-end decisions only (the Jan 4 case): 0 of 64. r3fresh's 1 seed in 4 is a real case, but four seeds overstated the odds.
  My estimate for slot2 **if** Jan 4 fails: under 2%. Before counting how likely a failed morning is.
- r3fresh's "slot1 would be refused in 2 of 4 cases" is about today's code, which drops the decision. With `ship_trading` it takes 5 failed mornings.
- So this is **P2 by likelihood, P1 by effect**, not P0. It is worth shipping only because the new version does nothing on a normal day.

## 2. What was wrong with r3fresh's patch

1. **It could fire when nothing was missed.** It counts decision dates since the last trade, and those dates shift as the window moves. On real SPY closes it
   saw a miss on 1 of 2,500 mornings where nothing had failed (the limit didn't move that time). Fed the most hostile date list, it fires on most real mornings of slots 1 to 8 (161 of 219).
2. **A damaged state file widened it.** If the last trade's weights are lost, it allows the full book (about 100%) in 100% of cases.
3. **It overrode an explicit `max_turnover`** and also applied to the live account.

Garbage in the state file could also crash the run; mine notes it and keeps the normal limit.

**What mine does.** It raises the limit only if a decision date is on or after the last *completed* session (or the slot was on a monitor hold), so a normal
run yesterday always means "no change". The allowance is the **smaller** of (a) the recorded last target to today's target and (b) the sum of
the missed decisions' own turnovers, plus 5 points, never above 205%. It is used up by the trade it allows. Off for the live account: a refused trade there waits for a person.

### Attacks

| Attack | r3fresh | Mine |
|---|---|---|
| Real mornings, real state files, **every** session declared a decision with 200% turnover (256 slot-mornings) | fires on 164 | fires on 11, all after a morning that really failed or was held (Dec 1, Dec 11, slot9's Dec 17-18 hold) |
| 6,500 simulated mornings, nothing failed | 1 false "miss" | 0 |
| Last trade's weights lost: average extra room given | 39 points | 1.5 points |
| Bad price on the last trade's day; split missing from old bars; no bars for a held name | 0 to 1 point extra | the same |
| Account suddenly looks 50x bigger on the catch-up morning | not run | still refused (test) |
| Above the 205% hard cap | never | never |

- On the 11 real cases above the true decision lists leave nothing to raise: no slot had a second decision waiting, and slot9 needs about 0% against a 25% limit.
- **Limit of the real replay:** price history isn't reachable here, so I could not recompute the real date lists. That is why I used the hostile list, which is stricter.
- **Worth knowing about the old guard:** it has never been able to catch a strategy that emits a wrong book, because today's own turnover is in the history it is compared with.
  What it catches is an account that doesn't match the strategy's path (wrong shares, wrong equity). Both rules keep that.
- Vehicles: skipped. Strategy switch: no last trade of its own, so nothing. Unfinished trade: nothing, its own limit is carried as today. Live, kept positions: off.

### Alternatives considered
- **Split the catch-up over two mornings:** worse. The book stays wrong a day longer, needs new saved state, and a new decision can land in between.
- **Cap at the sum of the missed decisions:** good, and it is one half of my rule. Alone it is a little looser when the two moves cancel out.

## 3. Random kill / re-run machine

| New seeds, paired run for run | ship_trading | + r3fresh | + mine |
|---|---:|---:|---:|
| `sm3` episodes (250): ended off target | 6 | - | **5** |
| `sm4` episodes (300): small steps, back-to-back decisions, so the guard binds | 26 | 8 | **8** |
| - refusals by the turnover guard | 303 | 76 | 76 |
| - ended off target, or any rule broken, only with the patch | - | 0 | **0** |
| - negative cash, short, over-buy, duplicate order | 0 | 0 | 0 |

- The two patches behaved identically here. In four `sm4` episodes the patch traded more without ending closer. I read two: the extra trades are the ones the guard had refused before.
- **Still open (P2, on every version, today's code included):** if a trade is left *half done* (an order refused or the run errored) and a new decision
  follows, the guard can refuse for good. I read 3 of the 8 left-over cases and all 3 are this. No fix proposed: it needs its own review, and it is loud (abort alert, HALT_SAFE on day 3).

**Jan 4 rehearsal** (real Dec 28 state files; slots 1, 2, 5, 8, 9): output identical to `ship_trading` on a good day and with the data feed down all morning.
**Targeted tests** on the final tree: 659 pass (engine, collar, post-open, live path, live inputs, rehearsals, properties, monitor, golden replays). 19 new test cases. Full suite not run by me.

## 4. `monitor_truth.patch`

**Reporting only** (now `monitor_reports.patch`): weekly page numbers and wording, health summary, exposure-drift rule (LOG), the new `postopen_missed`
alert (LOG, turns health yellow), go-live gate G6. Two notes:
- The `postopen_missed` alert would have fired on **0** past days in the seven slots, so it won't be noise. It is the useful one to have on Jan 4.
- The drift and G6 changes loosen go-live gates (G4 through "green weeks", G6 directly). No hold, but Jeff should know they moved.

**Changes when a hold is placed** (now `monitor_holds.patch`): 2,000 random days each, share that set HALT_SAFE:

| Evening | Today | Patch | Wanted |
|---|---:|---:|---|
| 3x funds, wild day, nothing wrong | 3.8% | 0% | 0% |
| 2:1 split paper ignores, fund at about 1/6 | 48.8% | 0% | 0% |
| 5% move nothing explains | 100% | 100% | 100% |
| One of 50 stocks has no bar, 6% unexplained | 0% | 100% | 100% |
| **A 4% holding with no bar is marked to 0 (merger)** | 0% | **100% as handed over**, 0% after my fix | 0% |

- That last row was a new false hold in r3fresh's version. Fixed, with a test.
- The late-evening price fix (`sip_end_param`) belongs here too: after 7 PM ET the 3% check comes back on, so it can place a hold it couldn't before. Morning requests are unchanged.
- r3fresh also listed its whole test file as trading-critical, so a broken *weekly page wording* test would have paused all trading. Now only the equity-check tests are listed.
- Tests with trading + both monitor patches: 142 pass.

## If it isn't shipped
After a failed Jan 4 morning, look on Jan 5 for `turnover ... (likely bug)` on slots 1, 2, 5, 8. One such line means it will repeat every day until someone acts.
