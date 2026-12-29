# datarisk: data-integrity and risk layer (round 1, Dec 29 2026)

Worktree at 4f377f84, no code changed. Scripts: `round1/datarisk_scripts/`. They drive the real `LiveEngine` with FakeBroker/FakeData
and the real slot params on synthetic prices. Run from a worktree: `PYTHONPATH=src python <script>`. No order, no market-data host.
The engine scripts run with the post-open pass OFF, so buys funded by same-day sells land a day later than in production.

## Findings, ranked

### 1. P0 risk for Jan 4: a decision-day run that aborts is never caught up on slots 1, 2, 5, 8
- **Where:** `execution/live.py:500-507` `missed_rebalance` returns False for "daily"/"custom dates"; these four slots all report
  "custom dates". `monitor/run.py` sets RESYNC only for `missed_run`/`late_run`, not for `aborted`, `halted` or `error`.
- **Failure:** SPY's bar is late on the morning after a -5% day, so the run aborts. Next morning the data is fine, but the day is not
  a decision day, `last_target.complete` is true and nothing is held: "holding". The safeguards docstring says the next run retries.
- **Proof:** `aborted_day.py`. SPY exposure for the next 6 sessions:
  | slot | normal | aborted once |
  |---|---|---|
  | slot1 | 0.99 -> 0.85 | stays 0.99 for the whole test |
  | slot8 | 0.55 -> 0.45 | 0.55 until the next decision date |
  | slot5 | 2.00 -> 0.76/1.17 | 2.00 until the next decision date, 6 sessions later |
- **Prior decision:** Decisions 2026-12-01 added the catch-up after slot3's abort and deliberately excluded banded schedules, because
  their dates are recomputed on a moving window. The cost of excluding them isn't discussed. Slots 2/5/8 decide on Dec 31
  (month-end trend sleeve, quarter-end allocator) and fill Jan 4. A miss is also a forward-exam A6 disagreement on slots 1/5/8.
- **Fix:** have the monitor call `request_resync` for aborted/halted/error sessions too. Verified: with the flag set, all three
  slots trade the next morning (reason `resume`). It reuses an existing path. It does change when orders are sent after an abort.
- **Until fixed:** if any slot's Jan 4 morning ends `aborted`, `halted` or `error`, set RESYNC for it that evening.
- Likelihood per day is low: no such abort on these four slots in the 2-month record (slot3 had one on 12-01). Confidence: high.

### 2. P1 (P0 if it hits on Jan 4): a symbol frozen for one morning on a rebalance day can be left untraded until the next rebalance
- **Where:** `live.py` `_reconcile` sets `lt["complete"]` from the orders that were sent. A frozen symbol sends none, so the trade
  counts as complete. `corpactions.py`/`_corporate` say an ex-date symbol is "not traded until ... (next session)": not so.
- **Failure:** one late or missing last bar, or a split ex-date on the fill day -> the leg is dropped with no alert and no repair.
- **Proof:** `test_frozen_never_retried.py` (2 of 3 tests fail on this code; the control passes). A monthly book going 15% -> 60%
  AAA stays at 15% with 70% cash and `complete=True`. If the frozen leg is a SELL that funds buys, the clipped buys mark the trade
  incomplete and it is repaired; frozen buys, and sells that fund nothing, are not.
- **Size:** one name in slot3/6 (~1-2% for a month). In the ETF slots up to 20% of target, above which the run aborts (then #1).
- `check_frozen_weight` counts TARGET weight only, so a large HELD position that should be sold to 0 never trips it (see #3).
- **Fix:** if a frozen symbol is outside its band, mark the trade incomplete with the reason. Trading behaviour: yes. Confidence: high.

### 3. P1 (rare): after a SPY day of about -13.4% or worse, the bot freezes UPRO and the leverage stays on
- **Where:** `safeguards.py` `implausible_move=0.40` is one limit for every symbol; a 3x fund reaches it at SPY -13.4%. The freeze
  lasts 5 sessions and blocks sells. Repairs run out after 3, before the freeze ends.
- **Proof:** `crash_engine.py`, `crash_after.py` (synthetic, calm start). Equity exposure after the crash day:
  | slot5, SPY day | book that day | exposure as built | same engine, no freeze |
  |---|---|---|---|
  | -10% | -22.7% | 0.15-0.5x (works) | - |
  | -14% | -31.8% | about 1.4-1.8x for roughly 12 sessions | about 0.3x |
  | -20.5% | -46.6% | about 1.5-1.8x through the end of the test (8 sessions) | not run |
  In the one -14%-then-slide path tested, the freeze cost slot5 about 2 pp and slot2 about 1 pp; a different path would differ.
- Only 1987-10-19 qualifies in SPY-like history, so this matters for the tail claim, not day to day.
- **Same event, second trap (P2):** `heartbeat.equity_findings` multiplies END-of-day weights by the day's returns, so it can't explain a
  big levered loss. `equity_sanity_crash.py`: slot5's real Nov 2 book gives a false HALT_SAFE at SPY -15% and -20.5% (not at -12%).
  Correct term: end value x r/(1+r) / last equity. Monitor-only fix.
- **Third (P2):** `tracking_break` holds for 6 sessions after one >2% gap (`tracking_hold.py`), because the 5-report window keeps the
  jump. slot2 stepped -1.53% on 12-01 on an ordinary rebalance, so 2% is reachable in a violent de-lever filled at 09:45.
- **Fix:** scale the limit by the fund's multiple, or test the fund against multiple x its underlying. Trading behaviour: yes.

### 4. P1: the "likely bug" turnover guard can't catch a bad decision on a decision day
- **Where:** `live.py:~562` builds the history from `W.loc[dec[-24:]]`, and `dec` includes today. The limit is 1.5 x the maximum, so it
  is always at least about 1.5 x today's own model turnover.
- **Proof:** `one_bad_print.py`, `turnover_guard.py`. EFA's last close x10 (fixed next morning): slot5 trades 175% against a 205% limit,
  going 2.05x -> 0.12x, then buys back. SPY's close -20%: slot1 trades 154% and passes. In the real reports slot1's limit was
  0.51/0.58/0.57 with trades up to 0.37. The unit test that says a spike still aborts leaves the spike out of the history.
- **Care:** just dropping today would abort real crash cuts in calm periods (the floor is 25%), and by #1 they would never be retried.
  Fix #1 first. A better guard is a second price source before trading: Yahoo is already used, but only after the close, LOG only.
- Trading behaviour: yes. Confidence: high.

### 5. P1/P2: what bad data gets through `check_data` (`bad_bars.py`, plus a direct check of `check_data`)
- **Only the bad symbol is frozen, not the book computed from it.** EFA x10: slot5 risk goes from about 2.5x to 0.17x; only EFA is
  frozen. Six sessions later the move check no longer sees the print, and the book is still wrong.
- **One missing bar in the last 63 sessions silently drops that asset** from the trend sleeve at month-end (`rolling(63, min_periods=63)`).
  GLD or IEF missing one bar 30 sessions back -> weight 0, others scaled up, no check fires. Applies to the Dec 31 decision.
- **A jump is "explained" by any corporate action.** An adjusted series showing -50% on a split date means the split was NOT applied,
  yet it passes. A negative history passes the same way. Real case: slot6 on 12-07 logged IP's close as -42.73; not held or targeted.
- **40% is far too loose for low-vol funds:** IEF -30% (weight 0.168 -> 0 in slot8), TLT -10% and SPY -20% all pass. The repo's own audit
  found real Alpaca bad prints of +10% (EWA) and +2.9% (SPY 2020-03-12).
- `data/panel_fixes.py` (spin-off repairs) is research-only by design, so slot6's live momentum sees fake spin-off losses that the
  backtest does not. Documented, but not sized.
- **Fix:** log-only first: per-symbol move limits (e.g. 10x its own vol), a gap check on the last 253 sessions, and "explained" only
  if raw and adjusted moves differ by the action's ratio.

### 6. P2: core weights depend on where the lookback window starts
- slot8's DBC target fell 5.8% (0.05539 -> 0.05219) between the 11-30 and 12-08 decisions, though the trend sleeve only changes at
  month-end. slot5's embedded core (1400 sessions vs 1260) has a different SPY:DBC mix on every date (+5.5% to -5%).
- **Likely cause (inferred from the code and a simulation, not replayed on real prices):** the allocator restarts at the window's
  first row and keeps fractions inside a 5% band. `window_start.py`: 12-13% of synthetic dates are more than 2 pp from full history.
- The exam's re-run uses the same window, so A6 can't see it. The notes (11-18) cover this for held L only. Report, don't change.

## Questions asked, answered
- **Exposure at the 1st percentile: legitimate, not a bug.** I recomputed B1 from the recorded SPY closes: 16% / 26.5% = 0.604 on
  12-08 and 0.758 on 12-22, matching slot1's targets exactly. SPY's 20-day vol was 21-32%. Bonds, EFA and core gold are out of the
  trend sleeve. For slot5 the risk is cut twice: the core cut itself to 39% risky, while L (~1.9) still uses the 63-day vol from when it
  held more. Result: gross 0.75x, realized vol about 12% over 20 sessions against a 20% target. slot2's exposure isn't flagged (its vol is).
- **"Falls no deeper than SPY" vs a 20% vol target:** not consistent for slot5, and the repo's numbers say so (2018-Q4 -23.3% vs -18.7%,
  2022 -24.8% vs -24.1%, 1-in-100 year -41% vs -39%). It holds only in long bears that vol sizing can follow. Forward so far (39
  closes to 12-24): slot5 max fall **-15.2%** vs slot9 -10.0%; slot1 -8.0%; slot8 -5.8%. Under GO_LIVE_PLAN's "no deeper fall" test, slot5
  can't qualify at session 126 unless SPY itself falls past 15.2%. Its exam bound B4 (2.25x) allows it. Known ratio, unstated consequence.
- **Loss from today's targets** (my assumed betas: AVUV 1.15, DBC 0.4, GLD 0.2), SPY -10% / -20%: slot5 -6.9 / -13.8%, slot2 -5.6 / -11.3%,
  slot1 -7.6 / -15.2%, slot8 -3.6 / -7.2%. From a calm, fully levered start: slot5 -22.7% at -10%, -46.6% at -20.5%; slot2 -14.9% / -30.4%.
- **March 2020-like days** (approximate moves, calm start): slot5 cut to 0.14x equity the morning after the first -7.6% day; max fall
  about -19%. Days gapping past the 5% collar left sells unfilled, and later runs re-planned them.
- **Year-end distributions:** I found no false block. The 12-21 DBC payout (~3%) was already in Alpaca's adjusted bar that evening; Yahoo's
  close lacked it (LOG). Paper and the simulator both use price-only returns.
- **Fund events:** ProShares' Nov 3 splits and Dec 9 closures (issuer pages read) don't list UPRO, UGL or EFO. For Direxion (TMF, TYD) I
  only saw search headlines, none naming them; the repo's 12-13 scout covers its 2026 closures.
- **T-bill rate / FRED outage:** in the paper engine FRED feeds only the report's Sharpe (falls back to BIL). A BIL -5% typo moved
  weights by under 1 pp in slot8 and under 2 pp in slot5.

## Read and found no problem
RiskManager clamps; gross <= 1 in every path, so no loan; stale/missing SPY aborts; bad last close freezes; split ledger and ex-date
marks; dead positions; one price time for sizing; equity-log back-fill; self-test timeout is LOG; bar_guard and crosscheck are LOG only.
Ordinary crash cuts (-5%, -10%; vols 8-16%) pass the turnover guard on slots 1/2/5/8.
**Not covered:** form4_live.py and share_counts.py beyond a skim; IEX-vs-SIP differences; the live circuit breaker in detail; slot3/6 with
real inputs. I did not run the repo's test suite (a first attempt stopped: `hypothesis` isn't installed in that venv).
