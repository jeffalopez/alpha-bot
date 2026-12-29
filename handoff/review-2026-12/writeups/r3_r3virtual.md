# r3virtual: the five simulated books that start at the Dec 31 close (round 3, Dec 29 2026, code at 4f377f84)

Scripts and outputs: `r3virtual_scripts/`. Simulated prices only: no real 2023+ data, and the rules were never run on real history in its real order. My worktree is clean.

## Decide before Thu Dec 31, 16:00 ET, in this order
| # | What | Why it can't wait | My pick |
|---|---|---|---|
| 1 | FWD-TLH: same-morning swap (patch + dated note) | A mechanical failure found after day 0 means "restart the clock with a new prereg" | **Do it** |
| 2 | FWD-LEAN: it will most likely be stopped or fail on its exposure limit; it can also pass without testing anything | Limits can only be tightened, and only before day 0 | **Add the note and the extra bar**, or withdraw it |
| 3 | FWD-LEAN / TURN / MF: say whether the one-day buying delay stays | After day 0 an engine change to them is arguable | **One line: it stays, for both books of each pair** |
| 4 | FWD-TLH: also require the netted tax value >= 0 (round 2) | Tightening is only allowed before day 0 | Optional; changes few verdicts |

The **text** has the deadline. The TLH **code** does not, strictly: curves are replayed from the decisions on every run, and the patch changes no decision. No number differs
until the first swap fills (Jan 5 at the earliest). Merge it before then.

**Safe to leave:** config vs spec, start dates, DBMF's history, the frozen FWD-TURN numbers, all evaluators (none exists yet; due before look 1, about 2028-01-03).

## 1. FWD-TLH: the cash day is real; "it fails its own bar" is a raised risk, not a certainty (P1; no orders)
**I could not disprove the mechanism.** `virtual.py:276` passes no post-open flag, and `shadow.py:550` budgets buys from cash held before the open. On a swap the book sells everything,
buys about 1%, and buys the rest at the NEXT open. I re-ran round 2's example and got the same numbers. My own fast simulator matches the real engine to 7 digits.

**What I correct in r2fresh.** The gap cuts both ways. The day in cash moved the result by a median 1.5% per swap. A rising day hurts the book, a falling day flatters it. On average it hurts
(+0.9% per swap day), because in 1993-2022 SPY tended to bounce right after such falls.

**How often.** 3,000 two-year paths built from shuffled blocks of 1993-2022 SPY days, SCHX with its stated 1.27% tracking noise:
a harvest happens by session 252 in 57% of paths and by session 504 in 63%. When any happens, the average is about 2.2, the most 9.

| Path (SPY over 2 years) | No harvest | Cash-day effect on pre-tax return: average (5% worst / 5% best) | FAIL as shipped | FAIL with the patch |
|---|---:|---:|---:|---:|
| All | 37% | -0.7% (-7.6 / +6.9) | **27%** | **10%** |
| Normal (-10% to +40%) | 31% | -0.8% (-7.5 / +6.3) | 30% | 14% |
| Bull (over +40%) | 71% | -1.8% (-8.4 / +3.3) | 10% | 3% |
| Bear (under -10%) | 0% | +0.1% (-7.0 / +8.2) | **52%** | 1% |

- The effect column covers paths with a harvest. FAIL is a share of all paths, with bar 1 judged on the book's **own fills**. Bar 3 is only 2.0% wide.
- The bear FAILs are nearly all bar 1: the rule measures "5% below cost" from a price the book never paid.
- If the evaluator uses the rule's own price for bar 1, as shipped it still FAILs in 16% of paths, against 10% patched.
- I expected the split purchase to create false wash sales. It does not (0 in 3,000 paths).

**The patch (`tlh_same_open.patch`): right fix, one small leftover.**
- It applies cleanly, also on top of `measurement_fixes.patch`.
- I ran 12 books through old and new code on one synthetic market: all 12 have identical decisions, and **only `fwd_tlh_spy`'s curve changes**. No running book's past or future moves.
- Leftover: the post-open step reserves cash at a 2% price limit, so about 1.3% of the book is still bought a day later. That moved my test results by 1 to 6 bp. Acceptable; the note says so.
- Even patched, about 1 path in 10 FAILs. Two causes: a last swap less than a year before the look, and ordinary tracking noise. That is the registered design, and loosening it is not allowed.

**What the prereg says.** "Nothing below may change after day 0; an amendment before day 0 must be dated and may only make the bars stricter." There is no plumbing clause. Bar 1 says "FAIL on 1 → fix the code, restart the
clock with a new prereg." The rule is "sell all of it at the next open and buy the other fund", and the promise is "while staying invested". So the patch makes the code match the registered text and moves no bar.
One phrase cuts the other way: §4 also says fills use "the virtual runner's engine model". That is why it needs a dated note, not a silent fix.

**Text to add at the end of `fwd_tlh_2026-12.md`:**
> **Amendment 1 (2026-12-__, before day 0; no forward session exists).** *Implementation correction, no bar changed.* §4 requires the harvested fund to be sold and the other bought at the same open. The virtual
> runner funded a swap's buys only from cash held before the open, leaving ~99% of the book in cash until the next session. From this commit the runner replays `tlh_swap` ledgers with the post-open buy leg
> (`simulate_equity(postopen=True)`): sale and purchase fill at the same open, 5 bps each; up to ~1.5% of the book may still be bought at the next open. Decisions, threshold, pair, costs, looks and the plain-SPY
> control are unchanged, and no other ledger is affected. *Stricter:* bar 1's "≥ 5% below cost" and "no swap at a gain" are judged on the ledger's own average fill cost, as well as on the rule's open price.
> *Optional, stricter:* bar 2 also requires tax value ≥ 0 with short- and long-term results netted and at most $3,000 a year of net loss used against other income.

## 2. FWD-LEAN: likely to be stopped by its own exposure limit (P1 for the design; new)
- The test stops at look 1 if LEAN's exposure is more than 2% below SB-3's on over 40% of sessions, and fails at look 2 above 15%. The prereg expects cuts "on few sessions".
- LEAN must hold international stocks and 7-10 year bonds with full capital. Using the real strategy classes on synthetic markets (8 paths):

| SB-3's own total exposure | Sessions where LEAN is cut by more than 2% |
|---|---:|
| up to 1.5x | 0% |
| 1.5-1.75x | 18% |
| 1.75-2.0x | 74% |
| over 2.0x | nearly 100% |

- Over 111 two-year paths (average exposure 1.8x): the median cut share is 58%. It is above 15% in 98% of paths and above 40% in 73%. LEAN passes everything in 2%.
- **Check that doesn't use my market assumptions:** SB-3's published 2016-2022 averages are 0.84x US stocks, 0.28x small value and 0.55x gold. Those three legs alone take 0.84/3 + 0.28 + 0.55/2 = 0.835 of LEAN's capital.
  Only 0.165 is left for all foreign stocks, all 7-10 year bonds, commodities and long bonds.
- The live record agrees. On Oct 30, SB-3 at 1.79x with **no** 7-10 year bonds already needed 1.00 of LEAN's capital.
- **The opposite hole:** since Nov 23 SB-3 has run below 1x, and there the two books are identical. If that lasted, LEAN would PASS with nothing tested. No bar requires the funds in question ever to be held.
- A FAIL on exposure would still be a true answer ("without EFO and TYD the book can't reach its exposure"), just a nearly known one. Loosening the 15% is not allowed.
- **How sure:** high on the mechanism and the table's shape. The 98% depends on volatility returning to normal.

**Text to add (its rule is the same: "must be dated and may only make the bars stricter"):**
> **Amendment 1 (2026-12-__, before day 0).** *Disclosure, no bar loosened:* arithmetic on SB-3's published average exposures and a synthetic-market check, neither a backtest of this twin, indicate that the feasibility cap binds on most
> sessions when SB-3's gross exposure is above ~1.75×. A KILL or FAIL on cap share is therefore the most likely outcome in normal volatility. *Stricter, new bar N4 (look 2):* SB-3 must have held EFO or TYD on at least 25% of
> sessions; otherwise FAIL ("not tested").

The 25% is my judgment, not a derived number.

## 3. The one-day delay in the other three pairs: small, safe to keep (P2)
Both books of a pair have it. On synthetic markets, same-morning buying changes the yearly gap between them by an average of 0.1 point or less (spread: LEAN 0.18, MF 0.38, TURN 0.10) and leaves the noise and the pass rates about the same.
Unlike r2fresh's advice to change all books together now, I would change **only TLH before Dec 31**. A single book that switches whole funds (`bench_gem_dual_mom`) does have the error;
its prereg allows engine fixes that leave decisions unchanged, so that can wait.

**Text for LEAN, TURN and MF:**
> **Note (2026-12-__, before day 0).** Purchases funded by same-day sales fill one session later in the virtual runner. This applies to the twin and its baseline alike and stays as is until look 2.

## 4. The other checks
| | LEAN | TURN | MF | TLH |
|---|---|---|---|---|
| Config = registered spec | yes | yes, and equal to the frozen file | yes | yes |
| Baseline starts the same day | no: SB-3 since Oct 30. The rule counts only sessions after day 0 | no: core since Oct 30, same rule | no: SB-3, same rule | **yes** |
| What it can say by about end-2027 | stop, or go on | stop, or go on | stop, or go on | nothing before session 504 |
| What it can say at session 504 (about Jan 2029) | PASS / FAIL | PASS / FAIL | PASS / FAIL | PASS / FAIL / inconclusive |
| Chance of PASS | about 2% (section 2) | about 10% if the idea is worthless; at most 23% at the top of its expected gain (+0.4) | about 7% if worthless; 14-17% at +1 to +1.5 points a year | 53% patched, 35% as shipped |

- **Different starts are fine.** Dec 31 is a month-end, so the baselines trade that day too. Session 1 differs by about 20-50 bp of noise with no clear lean. The evaluator must restart each drawdown at day 0, because SB-3 is already about 9% down.
- **TURN and MF have no "not proven" outcome.** Both preregs say "not proven" is most likely, yet the rule calls it FAIL and a FAIL "closes the idea". For MF, even the best hoped-for gain would FAIL more than 8 times in 10. Read such a
  FAIL as "not proven". Softening the rule itself would be a loosening, so I propose no text.
- **TURN's frozen numbers use data to 2022 only.** The loader is capped at 2022-12-31, the last month used ends 2022-12-30, and the file was made after the prereg commit. I re-estimated SPY from a second source: same after a correction (hold), nearly the same after a
  rebound (0.04 vs 0, which still means cash). The other five assets could not be re-checked here: their early prices are not available. The SPY numbers are noisy: resampling keeps the
  same answer 87% and 70% of the time.
- **DBMF's history is long enough.** 1,400 sessions before Dec 31 reaches mid-2021; its first bar is 2019-05-08. That date is from the repo's Yahoo check. I could not check Alpaca's own history for it.
- **Financing and cap.** No borrowing in any book. MF holds DBMF without leverage as registered, so it uses capital; the prereg discloses this.
- The 36 tests for these five books pass on the unpatched code.

## Limits
The synthetic markets use my own assumed volatilities and correlations (listed in `paired_mc.py`), so section 2-4 percentages are rough. The TLH paths reuse 1993-2022 days, which include 2008 and 2020. I did not run the full suite.
