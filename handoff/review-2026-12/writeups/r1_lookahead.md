# lookahead: is the backtest honest? (round 1, 2026-12-29)

Scope: `backtest/*`, the strategies behind the running books, the live / virtual decision path, and the git history of
what was seen before it was "tested". No 2023+ backtest was run. No real price data was reachable, so all numeric tests
use synthetic worlds (stochastic volatility, correlated ETFs, overnight gaps, leveraged funds built by the repo's code).
Scripts, failing test and patch are in `round1/lookahead/`; run with `PYTHONPATH=<worktree>/src`.

**In plain English:** I tried to make the simulator peek at tomorrow and could not. The backtest numbers are computed
correctly. What I did find: (1) a live-engine gap that can silently skip a rebalance for the main books if one morning's
run fails; (2) the "untouched" 2023+ test data was looked at once, before the lock, and that was never declared;
(3) live rebuilds some memory from a sliding window, so it is a close cousin of the backtest, not the same book.

## Findings

### F1 · P0 if a run fails on the Jan 4 morning, otherwise P1 · a failed decision-day run loses the rebalance for B1, core, growth and SB-3
- Where: `execution/live.py:499-507` `missed_rebalance` returns False for "custom dates"; the engine then holds
  (`live.py:1096-1112`). `monitor/run.py:222` sets RESYNC only for `missed_run` / `late_run`, not for
  `safeguard_abort`, `run_error` or `reconciliation_halt`. `heartbeat.py`'s table says "engine retries next run".
- Failure: slots 1, 2, 5, 8 use change dates. If every run on the morning after a decision close aborts (data API down,
  stale benchmark bar, turnover guard, window closed, reconciliation halt), next day is "not a rebalance day" and the old
  book is kept until the next change date. The 12-01 fix (slot3's abort) covers monthly schedules only.
- Proof: `test_lookahead_lost_rebalance.py`, real `LiveEngine` on the FakeBroker. SPY falls 7%, B1 must cut to ~60%.
  Normal: 0.59 SPY. Turnover abort, data 503, or no run (with no monitor flag): still **0.99 SPY six sessions later**, no orders.
- Why now: the Dec 31 close is a month-end and quarter-end, always a decision date for slots 2, 5 and 8 (trend sleeve).
  Their forward record averages a decision day about every 4 sessions, so a loss usually lasts days, but B1 went up to 15 days between changes.
- Softeners: same-morning reruns do retry after an abort. It has not happened yet: slots 1, 2, 5 and 8 have no aborted
  day, and on the one missed day (12-11) no book had a change. But no RESYNC catch-up ran on 12-14 either (the monitor
  had not evaluated 12-11, a bug fixed 12-13), so the flag alone is a thin safety net.
- Fix (`fix_lost_change_date.patch`, 8 lines): for custom dates, catch up when the latest change date ≥ `last_completed`
  (the last run that finished decided on the close before it). All 5 cases pass; 266 targeted engine / replay tests pass
  (full suite not run). It changes trading only after a failed or missing run. Forward exam §8.3 allows engine bug fixes.
- Already considered? 12-01 decision: "daily / banded schedules excluded" because the sliding window can move dates.
  The patch avoids that: with a completed run yesterday, no earlier date can qualify. Confidence: high.

### F2 · P2 (honesty of the record) · there was an undeclared look at 2023-2026 before the lock, on the core's own idea
- Commit `cd326362` (10-31 15:39) ran a 200-day trend filter on SPY, and on SPY/QQQ/IWM/EFA/TLT/GLD, over **2016-01 →
  2026-10** and published the results (Sharpe 0.84 and 0.90 vs SPY 0.88; drawdown -13% vs -34% for the six-ETF version).
  The holdout was defined 6 minutes later (`10d3574a`, 15:45). The trend sleeve (SPY, EFA, IEF, TLT, GLD, DBC) was
  pre-registered at 18:05.
- `research/prereg/round3_etf_trend_sleeve.md` says "no trend sleeve was ever run, and nothing was seen pre-2016". Both
  are wrong: the run above, plus B1, a 200-day filter and Faber's SMA on 1993-2015, logged 00:42-00:47 UTC, before the
  01:05 UTC registration.
- The two runs are not in `trials.csv` (0 rows end after 2022) or `holdout_log.csv`. RESEARCH.md:180 says "2 looks used",
  and the 2026-11 audit's holdout check (row 18) misses it. The table itself is still in `results-audit-holdouts.md:379-380`.
- Effect: no verdict changes. Both formal looks failed anyway, and the bias would have favoured passing. But look #2 was
  not a clean one-shot for the core. Fix: a dated erratum there and in the holdout count. No trading effect. Confidence: high.
- Same gap still open: `python -m alpha_bot.backtest` (README:131, `backtest/__main__.py:24-37`) defaults to 2016 → today
  with no guard and no log, although `holdout.py:1` says it is "THE ONLY code path allowed to evaluate the HOLDOUT".

### F3 · P2 · live is not quite the backtested book: banded state is rebuilt daily from a sliding window
- The backtest carries one state from the start of history. The engine and virtual runner recompute it every day from the
  last 320-1,400 sessions (`live.py` `SignalAdapter.decide`), so bands, sleeve shares and stock buffers can differ.
- Measured (`rolling.py`, `turnover_core.py`, `buffer_parity.py`; synthetic, few seeds): B1 mostly identical, tracking
  difference 0-36 bp/yr; core 18-33 bp/yr (sleeve share off by > 2 points in 31% of months, max 5); growth 21-68 bp/yr;
  SB-3 31-41 bp/yr. No consistent return sign.
- Stock slots rebuild the "keep if still ranked ≤ 100 / 250" buffer from ~15-18 months using today's universe only:
  89-97% same names, but turnover about 15% to 2× higher the more persistent the scores (toy scores, not real ones).
- The forward exam is safe: its re-run uses the same sliding window (`research/forward_exam.py` `research_rerun`).
- Fix: none needed before the exam. State it as a known difference; don't change running slots. Confidence: high that it
  exists, medium on size.

## What is truly out of sample

| Claim | Seen before the test? | Honest status |
|---|---|---|
| B1 Sharpe / drawdown, 1993-2015 | Rule fixed on 2016-22 data; bar committed 16 s before the run; SPY and two trend rules already seen there | Fair OOS for B1's parameters. Excess-Sharpe edge +0.03 = nothing |
| B1 2023-26 (look #1) | Rule and bar committed first; SPY and a trend filter had been seen on it (F2) | OOS for B1. **Failed** |
| B1 drawdown, 1926-60 US + international | Fresh | Clean OOS. Modest cushion (0.85× in the US) |
| R3-1 / trend sleeve, 1993-2015 | Prereg before run, but trend rules already seen on that window (F2) | OOS for parameters, not for the idea |
| Core, 2007-15 and 1993-2015 | Sleeves chosen and weighted after seeing them there (disclosed) | **In-sample** |
| Core 2023-26 (look #2) | Trend cousin seen on 2016-2026 (F2) | Nearly clean. **Failed** |
| Core drawdown, "99 of 99 bears" | 14 US + 85 overlapping country bears; the same US trend sleeve in all; ~40% equity at the peak | OOS in time and place, but far fewer than 99 independent tests; much of it is simply low equity exposure |
| b1_gold 2005-15 | Gold picked in 2026 after its DEV result | Weak OOS |
| Growth (R7-1), SB-3: every backtest window | All seen (disclosed) | **In-sample**. No OOS evidence before 2026-11-02 |
| quality_core, smallmid, 2016-22 | Single DEV runs; missed their bars | Not claimed as edges |

Only the forward record since 2026-11-02 is untouched for every book. The asset list (gold, long Treasuries) is also a
2026 choice, which no backtest window can correct.

## Checked and sound (no need to repeat)

- **No look-ahead** (`perturb.py`): all prices after 8 cut dates rewritten; weights, decision dates and equity up to the
  cut are bit-identical for spy_voltarget, spy_carver, etf_trend_sleeve, b1_trend_blend, b1_gold, core_portfolio,
  core_growth, superbot_growth.
- **Stock books** (`perturb_stocks.py`): same through the real EDGAR snapshot, split, dividend, Form 4, 13D, rank and cost
  code, with later filings and prices rewritten. Bit-identical at 3 cut dates for quality_core and smallmid_composite.
- **Known answers** (`iid.py`): buy-and-hold matches the closed form exactly; a 60/40 daily rebalance matches a separate
  ledger to 1e-15 including 10 bp costs; Sharpe 0.626 vs true 0.625 over 400 years.
- **Planted signals**: same-day momentum earns nothing in a random world; an overnight gap known at the close is not
  earned. The engine does pay weights that already contain tomorrow's open-to-close move, so protection rests on
  `check_no_lookahead`, which the running strategies' tests call.
- **Null world** (`null_b1.py`, `null_world.py`: every asset earns T-bills): 1,500 B1 paths give +0.015% ± 0.02%/yr after
  costs; core, growth and SB-3 (120 paths, noisy) are within 2 standard errors of costs + fund fees.
- **Live vs virtual on the real record**: slot8, slot5 and slot2 decided on the same dates as their virtual twins since each
  started, with weights within 0.0001. Virtual vs vector engine: every fill at the next open; gap ≤ 0.4% (cash buffer).
- Read and found right: CAGR, Sharpe and excess-Sharpe formulas; T-bill accrual on the earlier day's yield; fund financing
  and fees by calendar day; dividend back-adjustment (scale only); raw-price universe filters; filing date + 1 day; cost
  panel shifted to the fill row; Ledoit-Wolf and quarter-ends; frozen FDM 1.1316 (pre-1993 data, tested from 1993);
  turn_alphas (≤ 2022 data, forward test only). Drawdowns are close-to-close for book and SPY alike.
- R7-1's +2 pp CAGR bar passing by only 0.18 pp is already documented as fragile (`levered_etf_tracking_2026-11.md` §7).

Not checked: real-data reproduction of any headline number (no data here), survivorship coverage, DSR / SPA statistics.
