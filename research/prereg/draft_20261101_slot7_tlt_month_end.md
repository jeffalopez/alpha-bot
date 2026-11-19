# DRAFT pre-registration: slot7 lab sleeve change `o_tlt` → LAB-TME `tlt_month_end` — NOT REGISTERED

**Status: DRAFT, 2026-11-01.** Not committed as a registration, and **no config is changed**:
`config/paper_slots.yml` slot7 still runs `o_tlt` (the test `test_slot7_config_is_not_switched_yet` pins that).
This is the "committed pre-registration" the lab cadence rule requires for a sleeve change (ISSUES.md → Audit
follow-ups (3); `research/audit/2026-11_literature_intraday_altdata_audit.md` → Research cadence: at most **one
sleeve change per lab per quarter**, a quarter being ≥ 63 sessions, only through a committed pre-registration,
logged in a lab-change counter). To register it, fill in the open items in §8, rename it to
`research/prereg/lab_slot7_tme_swap.md`, and commit it before the switch date.

Results seen so far: LAB-TME exploration, DEV 2016–2022 and PRE_DEV 2002–2015 (`research/results/lab_tme_tlt_month_end.md`,
PASS on all seven exploration bars). No live or paper TME trade exists yet. slot7 has no fills yet (it starts
2026-11-02). Nothing in this draft looks at slot7 P&L, and nothing may: the cadence rule forbids P&L-driven changes.

## 1. The change (exact)

```yaml
# config/paper_slots.yml, slot7.params.sleeves: remove o_tlt, add tme_tlt (same symbol, same fraction)
r_spy:   {strategy: overnight_after_down_day, symbol: SPY, fraction: 0.30, threshold: -0.015}   # unchanged
o_iwm:   {strategy: overnight_hold, symbol: IWM, fraction: 0.30}                                 # unchanged
tme_tlt: {strategy: tlt_month_end, symbol: TLT, fraction: 0.30, hold_sessions: 3}                # replaces o_tlt
```

Everything else in slot7 is unchanged: account, keys, `feed: iex`, `capital_cap: 100000`, `cash_buffer: 0.03`,
`trade_early_close: false`, `max_margin_multiplier = 1`. Σ fractions = 0.90 ≤ 0.97.

## 2. Why (evidence, not P&L)

- **`o_tlt` has no literature and a strongly negative backtest after costs.** Over DEV, TLT every night (CLS → OPG)
  at 2.5 bp/side: −5.5 bp a night net, t −3.2, ≈ −417 bp a year of slot7 equity at a 30% sleeve. The TLT overnight
  return is ≈ 0 gross, and costs take ≈ 5 bp a night. Its only purpose was to measure the TLT overnight drift and
  auction fills. Both are answerable with less exposure.
- **TME is evidence-backed** (Hartley-Schwarz 2019; exploration PASS): +33.2 bp/trade net at 2.5 bp/side, NW t 2.69,
  7/7 DEV years positive, PRE_DEV t 3.51. As a 30% slot7 sleeve: ≈ +120 bp a year of slot7 equity, 14% of the
  time in the market, 24 auction sides a year.
- **Caveats carried over unchanged** (results file, "Caveats"): the effect sits mostly on session T−2, which looks
  like a Treasury-auction cycle; PRE_DEV is inside the paper's sample; the speed limit fails at 10 bp/side; and
  DSR is 0.012. This sleeve is **LAB, grade C as an edge**. It is a measurement and an incubation, never a
  promotion path.

## 3. Preconditions (all must hold on the switch date, else the switch moves to the next window, §4)

1. **Lab quarter complete:** slot7 has run ≥ 63 sessions since its first session, 2026-11-02. Session 63 =
   **2027-02-02**. Counted on the NYSE calendar: Nov 2026 has 20 sessions (Thanksgiving 11-26 off), Dec 2026 22
   (12-25 off), Jan 2027 19 (01-01 and MLK 01-18 off), then Feb 1 = 62 and Feb 2 = 63. Re-check against the Alpaca
   calendar (`broker.get_calendar`) when registering.
2. **Quarterly review written** for slot7, per the cadence table and before the switch. It answers the pre-stated
   execution questions: measured CLS-buy and OPG-sell cost for TLT vs the official auction prints (from `o_tlt`'s
   `fill_realism.csv`, ≈ 60 nights), with a confidence interval. It reaches no P&L verdict.
3. **Lab-change counter:** slot7 changes this lab quarter = 0. This swap is change #1 of quarter 2
   (2027-02-03 → session 126).
4. **Engine:** the multi-night CLS-exit support (branch of 2026-11-01: `execution/daylab.py` sleeve type
   `tlt_month_end`, per-sleeve lots; `tests/test_daylab_multinight.py`) is merged to main, and its tests are green.
5. **Dry run on the real calendar:** on a branch with the §1 config, run
   `daylab run --slot slot7 --dry-run --now <T−3 15:20 ET>` and again `--now <T 09:45 ET>` with the lab's own keys
   (or `--validate-with-slot`). They must show one CLS buy of TLT with `exit_session` = T, then one CLS sell.
6. **Confirmation prereg committed** for TME (ISSUES.md: it tests the auction-cycle alternative, caveat 1), before
   the first live TME entry, so the paper record counts as new data. It may be this file's §6, if it is
   registered together with it.

## 4. Switch date (the first quarterly window after 63 sessions)

- **Switch date: Wed 2027-02-03**, the first session of slot7's second lab quarter. Commit the §1 config between the
  2027-02-02 close and the 2027-02-03 15:00 ET entry window.
- `o_tlt`'s last lot (CLS-bought 2027-02-02) is still sold at the 2027-02-03 opening auction. Exits iterate the lots
  in the state, not the configured sleeves, so removing the sleeve doesn't strand its lot. The test
  `test_same_symbol_one_night_and_multi_night_lots_are_sold_separately` covers a TLT one-night lot next to a TME lot.
- **First TME trade:** CLS buy Tue **2027-02-23** (T−3), CLS sell Fri **2027-02-26** (T). Next: 2027-03-25 →
  2027-03-31 (Good Friday 03-26 falls inside the hold), then 2027-04-27 → 2027-04-30.
- **If a precondition fails on 02-03:** the switch may happen on any later session of the same lab quarter, as long
  as it is before that month's T−3 entry, and it is logged in the counter. Otherwise it waits for the next quarter's
  window (session 127).

## 5. Execution spec (as built, see the `execution/daylab.py` docstring)

- Entry: on T−3 (the month's last session from the Alpaca calendar, minus 3 sessions; no entry if the calendar
  doesn't reach the next month), decide in [close − 60, close − 12) and send a CLS buy of whole shares,
  0.30 × min(equity, cap) at price × 1.005. All buys together are scaled to fit 0.97 × min(cash, non-marginable
  buying power, order buying power) at price × 1.04. **No borrowing with concurrent lots**: cash already excludes
  the held TME lot and the proceeds of a same-auction CLS sell.
- Hold: the lot blocks only its own sleeve. `r_spy` and `o_iwm` keep trading every night.
- Exit: on T, any run in [open, close − 12) sends one CLS sell. The 09:45 EST / 09:50 EDT post-open run is the
  first chance, the 15:20/15:36 afternoon runs the retries. That covers a 13:00 early-close T. If T's runs are
  missed or the sell fails or doesn't fill, the lot is sold at the next opportunity (market until T's close − 2,
  else OPG at the next open, else market), flagged `late`, with the alert `scheduled_exit_missed`, and the
  monitor sets HALT_SAFE until it is sold.
- A T−3 early close (rare: a day after Thanksgiving that falls on T−3) skips that month, as for every entry
  (`trade_early_close: false`). The skip is logged in the decision (`entry_status = early_close`).
- Measurement: both legs are measured against the official closing print of their session (`fill_realism.csv`,
  `auction_kind = close`). The trip return close(T−3) → close(T) goes in `trips.csv` (`exit_auction = close`,
  `nights = 3`).

## 6. Pre-stated questions for this sleeve (reviewed quarterly; none is a P&L verdict)

1. **Execution:** mean |fill − official close| and the signed cost per side, for TLT CLS buys and CLS sells.
   Question: is it ≤ 2.5 bp/side (the exploration's base cost)? Answer after ≥ 24 sides (about a year), with a CI.
2. **Reliability:** count of `scheduled_exit_missed`, early-close skips and partial CLS fills. Any missed exit is an
   ops bug to fix; it is never a reason to change the rule.
3. **Day shape (input to the confirmation prereg):** for each trade, the official-close returns T−3→T−2, T−2→T−1 and
   T−1→T, plus whether a 2/5/7-year Treasury auction settled in the window. These are logged for the confirmation
   test (auction-cycle alternative). No decision is taken from fewer than 24 trades.

## 7. Revert rule (decided now)

Revert to the §1 config minus `tme_tlt` (the sleeve goes flat; `o_tlt` does not come back without its own
prereg) only for an engine fault: two `scheduled_exit_missed` in one quarter, or any reconciliation mismatch
caused by a multi-night lot. Fix the bug, then re-enable in the next window. Losses never trigger a revert.

## 8. Open items before registering

- Confirm the session-63 date against the Alpaca calendar (§3.1). An unscheduled closure would move it.
- Record the quarterly review's link (§3.2) and the dry-run outputs (§3.5).
- ~~Decide whether the confirmation prereg (§3.6) is a separate file or this file's §6.~~ ✎ 2026-11-18: separate
  file, registered: `research/prereg/lab_tme_confirm.md` (forward 2026-12 → 2029-11, verdict ≥ 2029-12-01). §3.6 holds.

## 9. Trial accounting

No new registry rows: a lab sleeve change runs no backtest. LAB-TME's 9 exploration rows are already in
`research/trials.csv`. Lab-change counter: slot7 #1 (this change).
