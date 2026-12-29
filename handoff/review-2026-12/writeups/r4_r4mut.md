# r4mut: what would the tests miss? Mutation run (round 4, Dec 29 2026, code at fee46bf3)

**Method.** I read the 19 listed files for dangerous lines and wrote 220 one-line bugs (flipped comparison, one day off, wrong
price, dropped check, swapped sign). Each was put in alone, the tests that actually execute that line were run, and the
file restored. A per-test line map (`linemap_plugin.py`) picks the tests; every bug that got through was tried again on 66 further test files
(chaos, dry run, research). `strategies/core/round4.py` in the task is `strategies/round4.py`.
Not run: `tests/test_fallback.py` (hangs here at its 11th test, known from round 2).

**Result.** 149 of 220 caught (68%). 71 got through:
- 52 are correct behaviour with no test. All 52 are now caught by the 33 new tests in `missing_tests.patch`.
- 19 are left (list below): same result either way, stopped by a second guard, or not worth pinning.
- None of the 71 is itself proof that today's code is wrong. Reading around three of them turned up one real defect, next.

## Finding: the paper-vs-live ledger is wrong in three ways after a stock split (P2 today; P1 once a held name splits)
Where: `monitor/paper_adjust.py`, `build_slot` / `series` / `cross_check`. Measurement only, no order depends on it. But the
slot checkpoints' pre-registered statistic, the "vs control" column and the weekly page read it. No split has happened on a held name
so far (all nine ledgers: `splits: []`). Slots 3 and 6 hold about 150 stocks and slots 2 and 5 use leveraged funds, so one will come.

1. **The extra shares outlive the position.** After a 2:1 split the ledger holds the 100 shares paper never got. When the slot sells its 100,
   a live account would have sold all 200. The ledger keeps valuing the other 100 at every later close and pays them dividends, forever.
   The engine's own ledger does drop them (`corpactions.settle`), so the two disagree.
   Input: 100 shares at $200, 2:1 on 11-04, all sold 11-05 at $100, price then $150. Adjusted equity: $25,100; right answer: $20,000.
   Day labs hit this on any split of a fund they hold overnight, because they sell at that same open ($600 too high on a 10-share QQQ lot).
2. **If Yahoo has no answer for that name one evening, the split value becomes $0.** `sv += q * (px or 0.0)`. Same input, source down:
   adjusted equity falls from $25,000 to $15,000 for that run. The note only says "nothing accrued for it this run". The next good run repairs it,
   but a checkpoint read that day is wrong.
3. **The new cross-check calls the split a missing dividend.** On the ex-date morning the prior close is already halved, so broker equity
   minus holdings leaves a gap of the whole split value. Same input: "about $10,000 more that the broker's prices imply, symbol unknown",
   printed on the weekly page. `adjusted_return_checked` itself is not moved (the amount is unattributed).

Proof: `r4mut_scripts/split_after_exit.py` and `split_cross_check.py` (both run on fee46bf3). Tried to disprove: the module text says the owed shares
are valued "at each later close" and says nothing about a sale; the existing split test never sells. Reverse splits are consistent (paper keeps
the phantom shares, the ledger keeps the negative). ISSUES.md has no decision on it. Confidence: high.
Fix (not made; tests-only task): (1) when the broker's count reaches 0, freeze the split value at that session's price and stop its dividends;
(2) with no price, use the last stored one and say so; (3) skip step 2 of the cross-check for a day with a booked split.
Touches trading: no. It does change the checkpoint statistic, so it needs a dated note in the prereg before Feb 3.

## A look-ahead test that cannot fail (P2)
`test_smallmid.py::test_range_cost_has_no_lookahead` passes even when the one-day shift is removed from `range_cost_bps`: it uses a 3-day
median, and one shocked day doesn't move a median. The code is right; the guard was empty. The patch adds one that works.

## The most dangerous gaps, now tested
What each bug would have done with every test green:
| Bug | Effect |
|---|---|
| `drift`: `jump > limit` instead of `abs(jump)` | a sudden LOSS against the simulator no longer halts, only a gain does |
| `postopen.gate`: weekday `< 4` | no post-open pass on any Friday, no trace |
| crash re-run of a clipped morning | trade called complete, leftover cash never invested |
| `_cash_for_buys` ignores open buys | after a crash, new buys spend cash already promised to resting orders (margin multiplier 4) |
| morning plan forgets the split sell cap | first trim after a split aborts every order of the slot, daily |
| `check_data`: bad SPY print only freezes SPY | the other names trade on a broken feed |
| `check_orders` looser by 1 share / 1% / the ETF cap for a stock | oversell, small leverage, 30% of one stock pass |
| re-baseline with orders open; oldest state wins on a strategy switch | wrong share counts adopted; the switch's first trade aborts |
| `flatten` in the file, `halt` in the variable | the exit asked for never happens |
| day lab sizes on buying power, not cash | overnight positions on margin |
| virtual catch-up without the end date / with another lookback | look-ahead, or different weights than the daily run |
| universe `<` instead of `<=` month end | slots 3 and 6 trade last month's universe on Dec 31 |
| MF sleeve drift a day late, or active before the base | FWD-MF's weights off from its prereg §3 |
| `paper_adjust`: double-counted dividend added, not removed; unknown zero frozen | the corrected return is wrong, forever |

## The patch: `round4/missing_tests.patch`
Tests only, 6 files, +500 lines, 33 tests (37 cases) in about 4 s, ruff clean, applies to origin/main. Existing files on purpose: a new test
file that imports the engine must be listed in `src/alpha_bot/monitor/selftest.py`. The order-path ones sit in `test_order_path_gaps.py`,
which is on the trading-critical list, so a failure there would hold the slots, as for the rest of that file.
Checked: all pass on fee46bf3, each of the 52 bugs makes one fail (`kill_check.py`), and the six files also pass with `ship_trading_final`, `monitor_holds` and
`monitor_reports` applied first. ISSUES.md still needs its line when this is pushed. Full suite not run.

## The 19 left alone
- **Same result either way (10):** R02 and S04 (exactly at the limit), L35 (the cutoff second), O02 (tick at exactly $1.00), A03 (blend is 0.5), A07, E09,
  L33 (ids carry the date), S02 (no bar after the decision date is ever fetched), X03.
- **A second guard stops it (5):** L20 (the clip also applies the cap), L49 (budget is ≤ 0 anyway), L51 (a still-open sell nearly always means
  clipped buys), L54, R15.
- **Tiny or a weak bug (3):** B13 (5 bp cost inside the drift), J18, L58.
- **Left open on purpose (1):** L25, the turnover limit on a `resume` trade. r3fresh F1 proposes changing exactly that; pinning today's rule would block it.

## Checked and found sound
- **Prereg vs code.** FWD-MF §3, FWD-TURN §4 and R4-1 §4 (budgets, blend, quarter ends, bands, states, 252/42 sessions, 0.8 reset,
  frozen alphas): code matches, and the main constants are pinned (budgets swapped, alphas swapped, wrong lookback: all caught).
- **Well covered:** allocator and SB-3 weights (the golden replay catches nearly everything), collar and tick maths, never-short / never-lever in
  the planner, day-lab timing and signals, corporate-action explanations, alert lifecycle, the kill switch.
- **Weakest files:** `drift.py` (4 of 6 bugs got through), `safeguards.py` (8 of 16), `paper_adjust.py` (8 of 18), `live.py` (23 of 61: mostly crash
  re-runs, the capital cap and open orders).

## Limits
Bugs were chosen by reading, so 68% is not a random-sample score. `shadow.py`, `live_mode.py`, `live_locks.py` and the bar engine were not mutated.
Property tests ran at the normal 50 examples, not `thorough`.
Files: `r4mut_scripts/mutants.py` (all 220), `results.json` (T02, T03, I01 were settled by hand:
module-level constants, which the line map misses), `run_mutants.py`, `kill_check.py`.
