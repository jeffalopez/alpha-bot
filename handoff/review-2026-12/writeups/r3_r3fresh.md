# r3fresh: 45 simulated sessions with things going wrong (round 3, Dec 29 2026, base 4f377f84)

**Setup.** `sim.py` runs the real engine, post-open pass, day labs, virtual runner, evening monitor, combined health and
weekly page on a faked clock from Dec 14 2026 to Feb 19 2027. All write to one paper-reports-style folder and trade against a
fake broker. Each fault run is compared with the same seed without the fault. "Book off" means the holdings differ by more than 3% of the
account. About 50 fault runs, 1 to 4 seeds each. Prices are synthetic, so ignore any profit figures.

**Patches** (in `r3fresh_scripts/`; tests included; ruff clean; full suite NOT run)

| Patch | Base | Touches trading? |
|---|---|---|
| `turnover_catchup.patch` (F1) | on top of `ship_trading.patch` only | Yes, but only the first trade after a missed decision |
| `monitor_truth.patch` (F2-F6, F8, part of F7) | main, or main + both ship patches | No order code. It changes when the evening equity check can place a hold |

With both ship patches and both of mine: 269 targeted tests pass.

## Findings

### F1. One missed Jan 4 morning can lock slot2 for three weeks, and the Jan 4 fix does not cure it (P1; P0 if that morning fails)
- **Where:** the "likely bug" turnover guard, `execution/live.py:1187`, limit from `execution/safeguards.py:288`.
- **What happens:** the limit is 1.5x the largest single trade the strategy made recently. After a missed decision, the next trade covers two
  decisions at once, is bigger, and is refused as a bug. It is refused again every day after.
- **Input:** the Jan 4 morning aborts (I used "SPY's Dec 31 bar is missing"; any abort on that morning does the same).

| Code, seed 2, slot2 | Sessions with a wrong book |
|---|---|
| Today's code | 14 (44% of the account off) |
| `ship_trading.patch` | **16**, refused every day from Jan 5, HALT_SAFE until Jan 25 |
| `ship_trading` + `turnover_catchup` | 1 (Jan 4 itself) |

- The guard trips in 1 seed of 4. In the other three, today's code is off 3 to 6 sessions (slots 2, 5, 8) and `ship_trading` is off 1. `ship_trading` cures
  slots 5 and 8 in all four.
- r3gate's finding 3 accepted this louder, repeating abort. This is a realistic way into it.
- **On the real record** (`real_missed_turnover.py`): had slot1 missed one decision, the guard would have refused the next in 2 of 4 cases (54% needed vs a 51% limit;
  58% vs 58%). Slots 2 (0 of 4), 5 (0 of 9) and 8 (0 of 9) would have passed.
- In a separate seed 1 run on today's code (nothing ran on Jan 12), slot1 stayed 11% off for 27 sessions and two of its risk-cutting trades were refused in a selloff.
  `ship_trading` alone cures that one.
- **Fix:** if at least one decision never traded, work out what the strategy itself needs from its last traded target to today's, and allow that plus
  5 points, never above the hard cap. It uses recorded targets and prices, not broker holdings, so a wrong share count still trips the guard.
  No difference in a clean run. Confidence: high on the bug, high on the fix in simulation; it has not had a second reviewer.
- **If it isn't shipped:** after a failed Jan 4 morning, check on Jan 5 that slot2 traded.

### F2. A slot1 drift warning is about to turn on and never turn off (P2, from about Dec 31)
- `monitor/drift.py` compares daily exposure with the backtest using a test that assumes independent days. Exposure barely changes day to day.
- 88%, 91% and 92% of B1's own backtest windows (40, 63, 126 days) would raise the alarm. Slot1 has 37 days and p = 1.6e-14; the check starts at 40 days.
- **Effect:** slot1 stays yellow for good. Go-live gate G4 needs 4 green weeks, so the first live candidate can't pass it. No trading effect.
- Patched with a comparison against same-length blocks of the backtest. By that measure 16% of the backtest's own windows are as far off as slot1 is now.

### F3. The weekly page says untrue things (P2; the first two are in pages already published)
- **Share counts:** the trade list shows only the morning order's shares. Dec 25, slot5: "Bought 12 shares of SPY (about $8,744, filled $82,211)". 103 of 537 published trade lines are more than 25% off.
- **Different end dates:** a late Thursday monitor writes Friday's page before the open. Dec 11: the bot's -1.90% is set beside SPY's -0.46%, which stops at Dec 9. The Dec 25 page's SPY row stops at Dec 23.
- **"Yes, no account was kept from trading"** when the account did miss a day and its Friday monitor didn't run.
- **"New trades are skipped"** when the self-test only timed out and there is no hold.
- A Friday monitor that finishes after midnight ET writes no weekly page, and nothing says so. **Not patched.**
- Otherwise the headline returns are right: 200 of 200 numbers matched the fake broker in the clean run, before and after the patch.

### F4. After 7 PM ET the evening monitor quietly loses its price checks (P2)
- `data/bulk.py:422` picks the end time by UTC date, so same-day bars are refused after 19:00 ET. The 3% equity check, the price cross-check and the bar guard switch off with no alert.
- In the record: Nov 3, 4, 5, 24, Dec 4 and Dec 25. Patched.

### F5. A post-open pass that never runs raises no alert that says so (P2)
- Paper fills almost nothing at the open, so this pass does nearly all the buying. Skipped on Jan 4: slot3 had 3 of 3 orders expire, health green, no alert.
- Dead for all of January: slot1's book was wrong for 27 sessions and slots 5 and 8 for 19. The weekly page said "Yes, no account was kept from trading". Patched with a new `postopen_missed` alert.

### F6. A holding with no price bar switches off the slot's equity check (P2; matters for VRNS in slot6)
- `_day_returns` (`monitor/run.py:115`) gives up on the whole slot if one name has no bar. In the dead-ticker run, slots 3 and 6 had the check on 4 of 33 sessions, health green. Patched: that name is left out, and the check runs if at most 5% of the account is missing.

### F7. A 2:1 split paper doesn't apply still causes a false hold (P2, conditional)
- UPRO at about 12% of slot2: held Jan 7 to 15, 7 sessions not traded. Slot2 and slot5 hold no leveraged funds today.
- My patch removes one of two causes (equity check). The other, `tracking_break`, still holds the slot for 6 sessions. **Not fixed.**

### F8. Go-live gate G6 can't pass on paper (P2)
- `ops/golive.py:487` counts opening orders that expired and were filled minutes later by the post-open pass as missed fills: 72 of 83 for the three candidates. Patched.
- Read, not simulated: G4's "no cause given" check always passes, because the catalog text counts as a cause.

### F9. A day when nothing runs is barely reported (P2, not patched)
- If the morning run and the evening monitor both miss a day (or the monitor finishes after midnight), there is no `missed_run` or `session_not_traded` alert.
  Only `equity_log_gap` appears, and it stays open for about 28 sessions because the gap can't be filled.

### F10. The go-live table can say "go" with the small-account check unknown (P2, low)
- `ops/golive_plan.py:180` falls back to SPY only when the check is False. If it is None (never run), the answer is GO_BOOK and the text doesn't mention it.
- 10,368 input combinations tried: no other impossible "go".

## Answers to the lead's questions
- **Books off for more than 2 sessions:** F1, F5, F7 on today's code. With `ship_trading`, F1 remains for slot2.
- **Failures with no useful alert:** F4, F5, F6, F9.
- **False alerts or holds:** F2, F7.
- **Never clear:** F2; F7's `tracking_gap`; slot5's `tracking_gap` when dividends are credited (already known from round 2).

## Checked and sound
- One missed morning with a working monitor is caught up the next day on slots 3 and 6, and on the others when it wasn't a decision day.
- A 503 on submit, lost submit replies (morning and post-open), a 503 in the monitor, late runs at 09:28 and 13:05 ET, partial post-open fills (at most 2 sessions off).
- Self-test hold clears after 2 sessions as designed. Cash-out merger through the feed. Splits applied by the broker. Small stock splits (1-2% of the account).
- All day-lab faults show up in combined health. No crash of the monitor or combined in any run.
- `ship_trading` + `ship_ops`, clean run: slots 1, 2, 5, 8 and 9 end identical to today's code (slots 3 and 6 not rerun with them).

## Limits
- Synthetic prices and insider filings, universes of 110 and 220 names, instant post-open fills, and only some virtual books.
- Two early runs (`clean-1`, `paper-1`) rejected fractional shares before the open, which real paper accepts; no finding rests on them.
- Some monitor-side results were made while I was editing the monitor files. The engine results and the F1 table came from separate clean copies.
