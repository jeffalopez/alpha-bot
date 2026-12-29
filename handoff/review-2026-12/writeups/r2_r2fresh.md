# r2fresh: virtual books, allocator, checkpoints, live path (round 2, Dec 29 2026, code at 4f377f84)

Everything here ran on synthetic data or the read-only record. Scripts and patches: `r2fresh_scripts/`. My worktree is clean.

## Findings, ranked

### 1. P1, fix before the Dec 31 close: virtual books sit in cash for a day whenever they swap funds, and the tax-loss test is built on such swaps
- **What happens.** `execution/virtual.py:276` calls `simulate_equity` without the post-open leg. `shadow.py`'s never-borrow budget counts only
  cash held *before* the open, so buys paid for by that morning's sales wait until the NEXT session. The paper accounts had
  the same lag; it was removed for them on Nov 1 (`99b57a5e`, the post-open buy leg). The virtual books never got that fix.
  No decision I can find accepts it for them. The leaderboard still says "fills at the next open, 5 bps".
- **FWD-TLH (day 0 = Dec 31).** The registered rule: "sell all of it at the next open and buy the other fund", "while staying invested".
  What runs: sell everything, 1% into the new fund, ~99% cash until the next open. `tlh_cash_day.py`, SCHX made identical to SPY,
  one harvest, +4% on the swap day:

  | | before tax | after tax |
  |---|---:|---:|
  | harvest book | -6.04% | -3.58% |
  | plain SPY | -2.27% | -1.34% |

  D = -2.24%, which **fails bar 3 (D >= -2.0%) on two identical funds**. A fall that day would flatter it instead. Harvests happen
  right after a 5% drop, when daily moves are largest.
- **It also breaks bar 1.** The rule measures "5% below cost" from the swap-day open (94.00); the book really paid the next open (97.81).
  After a down day the next harvest can come much less than 5% below the real cost.
- **Running books.** On 11-06 `core_growth` cut UPRO and moved about 0.51 of equity into SPY and EFA. slot5's own record has the opens:
  SPY 734.82 -> 741.95, EFA 101.30 -> 103.85. One day late cost the twin about **0.60% of equity**. slot5 bought most of it the same morning.
  So "slot5 = its twin within 0.2 pp" is partly two errors cancelling (slot5 lost 58 bp to late fills that day).
- **Next.** `bench_gem_dual_mom` switches whole funds: on its real config a SPY -> EFA switch filling Jan 4 earns -0.03% on a day both rise 2%
  (`gem_cash_day.py`). `ai_q5` / `ai_q1` / `ai_tilt_top100_h3` have their first monthly rebalance on Jan 4.
- **Fix.** `tlh_same_open.patch` (one argument, TLH only): D goes to -0.09%, 13 TLH tests pass. For all books: `postopen=True` there; the GEM
  case then earns +1.87%. Decisions don't change. Past equity curves would, because they are replayed every run. FWD-BENCH section 3 allows engine fixes that
  leave decisions unchanged. Do all books together so twins stay comparable, log it, and keep the old curves.
- Touches trading: no (simulated books only). Confidence: high. The severity on the running books is a judgment.

### 2. P1 for the Jan 4 rebalance if it triggers: slot6's insider signal can silently become zero for everyone, and the bad result is cached for the trade
- `data/live_inputs.py:809-824`: if the live Form 4 source raises once, the code falls back to SEC's quarterly files, adds a warning, and
  **caches the result for the month-end** (`incomplete` only looks at failed company facts, line 893). The night prewarm builds it; the morning trade gets
  a cache hit. Nothing in the engine, report or monitor reads `meta["warnings"]` (checked by grep).
- **Dec 31 is the first month-end where this wipes the signal.** The quarterly files end Sep 30 and the window is 90 days, so all of
  it now comes from the live source. On Oct 30 and Nov 30 part of it was still covered.
- It takes one failure: this SEC client (`edgar.py`) does not retry a dropped connection or a 403 (the main one does).
- Second silent path: `form4_live.index_days` turns a 403 on ANY quarter's listing into "no filings" and the coverage still says
  complete, with no warning. New days since the last sync are then missing.
- Proof (`insider_silent.py`, the repo's own test world): prewarm with the feed down -> 0 of 3 names have insider buys, `incomplete False`; morning
  with the feed healthy -> `cache_hit True`, still 0; truth is 3 of 3.
- Size: insider buying is 1 of 6 signals. In a rough simulation, losing it changes about 23 of the top 100 names; the exit buffer (rank 250) softens that.
- Fix: `insider_incomplete.patch`: a failed live source marks the result incomplete (not cached, so the morning retries), and
  a 403 counts as "quarter not started" only in a quarter's first 7 days. 44 tests pass, including the cache-format fingerprint, so no cold rebuild.
- The patch repairs data plumbing and changes slot6's orders only when the feed failed. Without a release: after the prewarm, look in its log for "warnings:" and
  "insider_opp > 0: 0". How likely: low, a few percent at most (my guess). Confidence: code path certain.
- Different from calendar's C1 (a 403 that *crashes* both stock slots); both can happen on the same morning.

### 3. P1 before any real money: a live account's own dividends will trip the safety halt
- `execution/live.py:2793` replays the simulator on split-only prices, because paper pays no dividends. A live account is paid
  dividends in cash. `monitor/live_shadow.py` never adds them to the simulator or takes them out of the account, and
  `get_cash_flows` leaves them out on purpose.
- So the "live minus simulator" gap grows by the yield. Beyond +1.0% it raises `live_shadow_break`, tier HALT_SAFE (no new orders). The
  gap is cumulative, so it would not clear by itself.
- Proof (`live_dividend_halt.py`; flat prices, perfect fills, SPY 1.1% / BIL 3.7% yield): 80/20 SPY/BIL -> investigate alert after about 90
  sessions, **halt after about 155**; 40/60 -> halt after about 110.
- GO_LIVE's G3 already says "dividends added back" for the paper test; the live monitor lacks the same step.
- Fix: run the live replay on dividends-included prices, or take DIV activities out as the breaker does with deposits. Inactive today. Confidence: high.

### 4. P2: a virtual book that has stopped deciding looks healthy
If a required fund has no bar, the book waits (no more decisions) but its equity is still marked and its "Days" keep counting. The weekly
page and leaderboard print a normal row, and no alert reads `waiting` or `error` (grep over `monitor/`). Real case to expect: EFO or TYD
closing would freeze `core_growth`, `sb3_superbot` and `fwd_mf_sb3` this way. Fix: print "waiting since ..." and raise a LOG alert after 2 sessions.

### 5. P2, trigger not verified: losing a ticker's history rewrites a past equity curve
Curves are replayed from day 0 on freshly downloaded bars. If the data vendor stops serving an old ticker's history (a rename), `max_missing` tolerates the
name and the replay simply never bought it. `virtual_missing.py`: Dec 15 equity reads 101,508 one day and 99,975 the next, no wait, no
flag. It affects the seven `top100` / `next400` books. I could not check how Alpaca serves renamed tickers. It has not happened so
far (below). Fix: refuse to overwrite `equity.csv` when a past day moves by more than about 5 bp.

### 6. P2, inactive: `config/live.json`'s `book` is never checked against the strategy
`live_locks.parse_live_file` accepts `spy_voltarget` with `book: growth`, which raises the one-day-loss breaker from 25% to 55%. It also accepts
`core_growth` with `book: unlevered` at $100,000, which skips this file's $25,000 cap (the go-live table still refuses a levered first book).
Fix: require `golive_plan.BOOKS[...]["book"] == book`.

## Checked and sound (no need to repeat)
- **The Dec 31 entries**, real config, one synthetic seed, through May 14 2027 (`virtual_props.py`): first decision 12-31, first fill
  01-04; cash + positions = equity to 1e-16; cash and shares never negative; weights sum <= 1; a run a day at a time gives the same decisions as one
  catch-up run (every session for TLH, 20 sessions sampled for the others); changing prices after Mar 31 changes no earlier decision. Applies to FWD-LEAN, TURN, MF, TLH and its control.
- **Allocator**, 60 random cases (`allocator_props.py`): fractions sum to 1, no future data, caps equal RiskManager's, and Dec 31 is
  recognised as a quarter end (the calendar runs 45 days ahead). Shrinkage was not compared with scikit-learn (not installed).
- **Dividends in virtual books**: prices include them once. Across all 59 stored versions of every `equity.csv`, no past day
  was removed and the largest later change is 2.9 bp (KMLM), usually under 1 bp. But FWD-BENCH's audit bar is 1 bp a day, so audit on one data vintage.
- **TLH rule**: same result on every run; 31-day block and fresh-start date correct. Its tax credit problem is in costs.md, finding 1.
- **slot_checkpoints**: runs on the real record; slots 1, 3, 5, 6, 7, 8, 9 reach session 63 on Feb 3, slot4 Feb 4, slot2 Mar 3. Every trading slot has a band
  for its current strategy. No quarter-end reading falls due on Dec 31.
- **forward_bench**: read in full; refusal order, session dates, Holm and Newey-West use match the prereg. Not run.
- **circuit_breaker, live_gate, live_rehearsal**: read; deposit netting, fail-closed paths and the re-check are consistent.
- cache_format, session_bars, share_counts (research only), fwd_mf, rq_core_turn, superbot: read, nothing found.

## Only skimmed or not covered
`monitor/selftest.py`, parts of `digest.py`, `heartbeat.py`, `drift.py`, `combined.py` and `golive.py`; `golive_plan.py` beyond the table; IEX vs SIP
handling beyond what round 1 did; Alpaca's behaviour for renamed tickers.
