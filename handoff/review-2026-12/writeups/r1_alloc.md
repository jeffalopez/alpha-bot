# Allocator (CIO) and SPY-advocate review, round 1

Reviewer `alloc`, 2026-12-29. Code at 4f377f84, record through the 12-24 close. Read-only: no trade, no commit, no backtest.
Scripts: `alloc_calc.py` (forward record), `alloc_calc2.py` (arithmetic from the repo's saved numbers).
[J] = my judgement. Everything else is computed or quoted.

## Bottom line
- **CIO: decline all books as "beats SPY". Keep core on watch as a lower-risk book only.** The research discipline is much
  better than usual: counted trials, logged holdouts, a null result published. The product doesn't meet its mandate.
- **SPY advocate: the default (T4, plain SPY) is right.** The remaining danger is the table's other branch. The only two books
  it can choose first (B1, core) both have *lower* long-run returns than SPY in the repo's own history.
- Nothing here is a P0. No fix below changes what a running slot trades.

## Findings, ranked

**F1 (P1, process; confidence high). The go-live gate can only select a book whose own history trails SPY.**
- `docs/GO_LIVE_PLAN.md` §2 and `golive_plan.py` `ORDER = ("b1","core")`.
- Long-run CAGR vs SPY: B1 9.4 vs 9.8 (1926-2022), core 8.7 vs 10.0 (1961-2022) (`regret_profile`). Holdout: 18.1 and 12.3 vs 21.0.
- "Beats SPY" there means excess > 0 over 126 sessions. In the repo's calibration JSON that happened in 20.9% of windows for B1
  and 25.8% for core. By the block-bootstrap bands it is 71% / 90% when SPY's half-year is in its bottom third, and 5% / ~1% in
  its top third. The test mostly detects that the market fell.
- Weight the result deserves: the 126-session excess has an annualised sd of 8% (B1) and 16% (core). Against a prior edge sd of
  1.5 pp/yr, Bayes gives it 3% and 1% weight (12% / 4% if the prior sd is 3 pp). It can't overturn the prior.
- So P(GO_BOOK) is roughly 25-35% [J], and given GO_BOOK the expected future edge is still about -1 (B1) to -2 (core) pp/yr.
- A trailing book also gets a second look at 12 months, so there are up to four chances to be lucky.
- Harm is bounded: $1,000 start, ladder freeze at 12 months, revert at 24.
- Fix (document only, before May): say GO_BOOK means "less risk at an expected cost", or require a prior case for return > SPY.

**F2 (P1, process; high). No return-seeking book has a workable path to real money.**
- *SB-3 (slot2)* is "the **flagship**: the one book we would put real money in first" (`superbot_2026-11.md`:99), and the same
  file (:28) sets a condition for its real money. It is not in `golive_plan.BOOKS`, and D3 says "no separate exam for SB-3".
  Under every outcome the table's answer for it is no.
- *Growth (slot5)*: `leverage_allowed` needs growth to have fallen no deeper than slot9 over its window. It is already at
  **-15.2% vs -10.0%**. The 126- and 252-session windows both contain that fall, so growth can't qualify at either look unless
  SPY itself falls more than about 15.2% and growth goes no deeper.
- It also needs an unlevered book to qualify first and then beat SPY live for 252 sessions. Chain [J]: 0.30 x 0.2 x 0.1 x 0.8 = 0.5%.
- That may be the right outcome, but it should be stated, because slots 2 and 5 are described as routes to money.

**F3 (P1, needs a ruling before the verdict; high on arithmetic, medium on outcome). Growth is one 33 bp day from failing exam A1.**
- A1: tracking error vs the simulator <= 1.00%/yr over sessions 1-126. After excluding day 0 it is 1.70% on the 35 of 37 sessions
  I could reconstruct. That uses **79%** of the whole-window allowance. The other 89 sessions must average <= 0.55%/yr.
- 58 bp of it is one day (11-06): paper has no opening auction, so 3x funds filled at about 10:03. The book has held no 3x funds
  lately, so tracking looks calm. It will recur when it re-levers.
- FAIL makes a book "ineligible for live money permanently in this form" (prereg §9); §8.3 allows a restart for documented plumbing
  faults, but this one can't be fixed on paper. Reviews say "Nothing to do before the verdict" (weekly_2026-12-04).
- Ask for an outcome-blind written ruling now, as was done for A4. Don't change the bar. B1 (0.37%) and core (0.28%) are fine.

**F4 (P1, wrong number; high). The decision journal's only grade on the slot2 switch compares different windows.**
- `research/decisions.md`:20 (D1): "account −2.5% vs SPY −7.7% (same report window)". Not the same window. -2.4% is slot2 from
  11-27 to 12-14; SPY's -7.7% is from **10-30** to 12-14. Over slot2's window SPY was **-4.2%**.
- The lead was 1.8 pp, not 5.2. From 10-30 to 12-14 SB-3's own twin was -10.3% vs SPY -7.7%, i.e. **behind**.
- By 12-24 slot2 is -0.9% vs SPY +2.0% since the switch. Add a dated correction note to D1 (the journal's own rule).

**F5 (P1, understated; high). The strongest contrary evidence isn't in RESEARCH.md.**
- `evidence_map_2026-11.md` R10 calls live risk-parity funds the "closest live analogue to `core_growth`": AQRIX **-1.72 pp/yr**
  vol-matched over 16.1 years, ABRZX **-3.85** over 17.4. Its text says "**This is the most important caution in the map for slot5/slot8.**"
- RESEARCH.md's conclusions and slot table never mention it. That file is the one read first.

**F6 (P1, overstated; high). Core's crash number is a pooled figure dominated by correlated foreign episodes.**
- RESEARCH.md:75-76, :167: "median ≈ 0.22× the market's drop over 99 US + intl bears", "Drawdown **A** in all 99 tested bears".
- 85 of the 99 are foreign, 56 of those in 2000-02 / 2008, and all share the same US-listed trend sleeve.
- US only: median **0.34** (14 bears), 0.43 excluding 2000-02 / 2008, max 0.55. 10-20% corrections: 0.46 US, max 0.78.
  This November: 0.57.
- `round8` lines 13-14, "never more than about half", is contradicted by its own table (1987: 0.55).
- Fair wording: "about a third to a half of SPY's fall in the US". Still a real, useful property.

**F7 (P2). Stale reason for walking B1 first.** GO_LIVE_PLAN:41-42: "the core skips trades under the $25 minimum". Fixed 12-28
(minimum now scales, $1-$25); line 134 of the same file says core passes at $1,000. On the repo's evidence core is the better book
(INTL-R Sharpe 12/12 vs 4/12). B1's remaining reasons are capacity and simplicity. Changing the order after 37 seen days needs a
dated entry; correcting the reason doesn't.

**F8 (P2). B1's crash grade contradicts itself.** RESEARCH.md:76 C; `results-audit-holdouts.md`:4 "B1 DD A"; exam prereg:30 "grade-A
claim for B1 and the core". R8 cut it to C.

**F9 (P2). Capital ladder vs the IRA cap.** The plan funds by direct contribution. The limit is $7,500 for 2027 (IRS), 2026 the same.
Starting with 2026 money, $25,000 isn't reachable before January 2029. $100k+ needs an account transfer, which the docs leave open.
So the "21 months to $1M" ladder is notional, and the relevant size for years is under about $25k.

**F10 (P2). Stale after the repo went public (12-22).** README:94 and GO_LIVE:149 say private; GO_LIVE:199 lists public as "rejected";
:48 recommends GitHub Pro (~$4/mo) for protections its own table lists as available on public repos on any plan.

**F11 (P2, medium). Two calibrations disagree.** P(B1 beats SPY over 252 sessions): 13.9% in the exam calibration (real windows),
32.5% from `expected_bands.json` (21-day-block bootstrap); p95 +3.0% vs +8.9%. Core 20.1% vs 38.1%. The short blocks probably break
up trends, so long-horizon bands look too generous on the upside. Growth agrees (56%).

## (a) Case for and against each book
Forward = 10-30 to 12-24, dividend-adjusted, SPY total return -1.7%, SPY max fall -10.2%.

| Book | Strongest honest case for | Strongest case against | Forward |
|---|---|---|---|
| B1 slot1 | Shallower fall in 26 of 28 US bears since 1929. Cheap, high capacity, tracks its model (0.37%/yr). Gave up only 0.4 pp/yr since 1926 | Median US bear ratio 0.85; de-risks after ~61% of the fall. Trails SPY in ~75% of 3-10y windows. Failed holdout. Abroad beats local Sharpe 4/12 | -2.5%, fall -8.0% |
| Core slot8 | Best risk-adjusted book: beats a same-risk SPY+T-bill mix by ~0.8-1.3 pp/yr (median windows). Fall 0.34x US; Sharpe 12/12 abroad | Edge ex 2000-02 and 2008 is +0.02 Sharpe. Trailed SPY 5 pp/yr on DEV, 8.7 in holdout. Unlevered, can't meet "more money" except through a bear | -2.6%, fall -5.8% |
| Growth slot5 | 11.1 vs 8.9%/yr 1993-2015, 12.7 vs 11.6 DEV; more return than local B&H in 12/12 foreign markets | Active +2.2 with CI [-1.5, +6.0], designed after seeing data. US bear ratio 0.94, 1.17 ex 2000/08. Live analogues lost 1.7-3.9 pp/yr | -9.2%, fall -15.2% |
| SB-3 slot2 | 12.9 vs 8.9 and 11.9 vs 11.6, falls -34 / -28 vs -55 / -34. Shallower than growth in both windows | DSR ~0 at N=554. DEV gain over growth is +0.025 Sharpe. About half the account in gold on DEV | twin -8.7%; slot since 11-27 -0.9% vs +2.0% |
| Quality slot3 | Real large-cap fill data | Below SPY on DEV; failed its bar; fall already deeper than SPY's | -3.2%, fall -10.8% |
| Small/mid slot6 | Beats IWM (PSR 0.95); real small-cap fill data | Beats SPY grade C; costs about 2x model on 24 fills | -0.9%, fall -8.6% |
| Labs 4, 7 | Execution measurement only | Documents already say never evidence | n/a |

## (b) Other claims
- *Overstated:* README:15 "The forward exam decides whether any book is good enough for real money". The prereg (line 7) says it
  "does **not** check 'beats SPY'".
- *Overstated:* RESEARCH.md:206 on growth's +2.2%/yr: "Only forward paper can tell (years, not months)". At its 12.7%/yr tracking
  error, 80% power takes about **150 years**, 50% about 55. No forward test here can settle a return edge.
- *Overstated:* core "−17%" max fall, 1961-2022 (`regret_profile`) uses monthly data before 1993. The daily figure from 1980 is
  -20.4% (`results-round5`:55). SPY's is flattered too (-51 vs -55).
- *Overstated as a negative:* RESEARCH.md:72 grades "No strategy we tested beats SPY" A. Its own power study says to call edges
  under 2 pp "underpowered", not "no edge".
- *Understated:* the round-5 levered core (next section) is the closest thing to the goal, and is one line, "partial".

## (c) Which book could meet both halves of the goal?
| | More money? | No deeper fall? | Both, in principle |
|---|---|---|---|
| B1, core unlevered | No, except through a bear | Yes | No |
| Growth, SB-3 (20% vol, moving leverage) | Maybe | Not reliably: growth 1.17x in US bears ex 2000/08 | Weak |
| **Core at steady ~2x** (not running anywhere) | About a tie | Yes with margin before 2023 | **Best structural fit** |

Already tested by the repo (R5, leverage capped at 2, after financing), CAGR and max fall vs SPY:
- Margin at T-bill + 2.6: 1993-2015 **10.3 vs 8.9**, -29 vs -55. DEV **10.5 vs 11.6**, -22 vs -34. 1980-2022 10.6 vs 10.4, -29 vs -55.
- Via a 2x fund on the SPY leg only (IRA-compatible): 9.7, 10.4, 10.2; falls -31, -21, -31.

My arithmetic on constant leverage (not a backtest), financing at T-bill + 1.5 pp:
- 2.0x: 10.8 / 10.3; 2.5x: 12.1 / 11.8 (1993-2015 / DEV), falls ~-26 to -32 vs SPY -55 / -34.
- The logged 2023-26 look says it would have trailed: core excess Sharpe 0.87-0.89 vs 1.06. At SPY's risk that is ~2.6 pp/yr short *before* financing.

**Verdict: after financing, levered core is roughly a tie with SPY at about half to two-thirds of the fall, not a winner.** It wins across bears, loses in bulls.
Side finding: growth's leverage design leaks. Core's excess Sharpe 0.631 becomes 0.494 in growth, worth ~2.7 pp/yr at 20% vol, and its
max fall is -46% vs about -30% for the slower round-5 version. Setups differ, so this is a lead, not proof.
Don't change slot5: it is in a frozen exam.

## (d) Gates
- *Lucky loser through?* Exam PASS alone: yes, by design (in-sample false-fail 1-3%, no edge test). With "beats SPY" added: still yes, see F1.
- *Good book blocked?* Yes: growth and SB-3 (F2, F3). The table would also reject a true +2 pp book about 45% of the time on return alone.
- *Good:* SPY default, tiny start, no P&L-based promotion, written stop rules, mechanical table.
- *Loose end:* the play-money exception allows core or B1 before any verdict. On hold. If revived, "spy" is the option that fits Goal 1.

## (e) "Nothing more is worth building now": partly right
**Right:** no changes to exam slots or rules; no more DEV strategy trials (N is 797, a 7-year window has 27% power for +1 pp); no new
return-seeking ledgers expected to prove anything by May. **Wrong as a blanket:** evidence comes from more independent years, not from waiting.
Work with no risk to the record, best first:
1. **One pre-registered test on 1870-2020 multi-country annual returns** (Jorda-Schularick-Taylor: stocks, bonds, bills, 18 countries).
   Question: does a levered diversified mix beat 100% stocks after financing, with shallower falls? This is the premise under core, growth and
   SB-3. A +1 pp edge at 10% tracking error needs ~450 years for 80% power; only a panel like this comes close (countries are correlated, so
   effective years are far fewer than 18 x 150). It can't test trend or daily vol rules. I confirmed the dataset exists, not its licence or fields.
2. Outcome-blind rulings now: growth A1 (F3), SB-3's status, B1/core order wording.
3. Correct F4-F8 and F10, and add the R10 caution to RESEARCH.md.
4. Judge *implementation* pairs (FWD-LEAN vs SB-3), where tracking error is small enough for a result in years.
5. Write a project stop date: if no book qualifies at the 12-month look (Nov 2027), hold SPY and shrink to maintenance.
Also: 119 commits since 12-20, much of it live-money code for a $1,000 account that the table expects to hold SPY. That sits oddly with the claim.

## (f) Dollars vs SPY
My long-run edge estimates in an IRA [J], pp/yr (mean, sd). Haircut basis: anomaly decay, the live analogues, the failed holdouts.

| Book | Edge | P(edge > 0) | $1k /yr | $25k /yr | $250k /yr | $25k after 10y, 5th-95th pct |
|---|---|---|---|---|---|---|
| B1 | -1.0, 1.0 | 16% | -$10 | -$250 | -$2,500 | -$20k to +$15k |
| Core | -2.3, 1.5 | 6% | -$23 | -$575 | -$5,750 | -$32k to +$22k |
| Growth | 0.0, 2.5 | 50% | $0 | $0 | $0 | -$30k to +$50k |
| SB-3 | +0.3, 2.7 | 54% | +$3 | +$75 | +$750 | -$31k to +$59k |
| Core ~2x (not running) | +0.2, 1.8 | 54% | +$2 | +$50 | +$500 | -$25k to +$40k |

- Following the plan as written (~30% chance of B1 or core, else SPY): about -$4, -$100 and -$1,000 a year at the three sizes, before running costs.
- Break-even edge if the project costs $100/month of usage: **120%/yr at $1k, 4.8 pp at $25k, 0.48 pp at $250k.** At $20/month: 24%, 0.96, 0.10.
- Effort so far: ~1,000 commits in eight weeks, 61k lines of source, 51k of tests. Below about $250k this pays as learning or enjoyment, not as money.
- In a taxable account every book is worse (B1 / core ~2.0 / 4.6 pp/yr behind on DEV after tax). Core's case is comfort: someone who would sell in a
  -50% crash may do better in core. That is a different goal from the written one.

## (g) Decisions made after bad results
- **slot2 to SB-3 after 20 sessions: process sound.** Conditions were written 11-02, before any fill. It dropped a book that was *ahead* (+2.6 pp vs
  control) for one whose twin was at -10.0% vs SPY -5.2%, so it wasn't return-chasing. Weak spots: "looks sound" had no number, and F4.
- **Holdout gate replaced by the forward exam, the same day look #2 failed: disclosed, but a loosening.** The bar went from "better Sharpe than SPY" to
  "behaves like its model". GO_LIVE_PLAN's "beats SPY" half restores the words, not the statistical content.
- **R7-1 designed after both failures:** labelled grade C honestly.
- **Goal changed 11-17 to "more money, no deeper fall":** the books weren't re-chosen for it. They had been picked for Sharpe and drawdown. Root of F1-F2.
- **Safety holds relaxed (D4, D6) after they cost trading days:** reasoned, reviewable, not performance-driven.

## Checked and sound
- Holdout numbers match `holdout_log.csv` and the erratum. Exam thresholds use pre-2023 data only.
- `golive_plan.decide` matches the written table; missing figures give "unscored", never a pass; levered or wrong-amount proposals are refused.
- Current rows of the 12-27 review match my recomputation within the dividend / one-day basis difference.
- B4 (SPY fall >= 10%) has already triggered: B1 0.78, core 0.57, growth 1.52, all inside the exam's bounds (1.05, 0.85, 2.25).

Sources: https://irs.gov/newsroom/401k-limit-increases-to-25500-for-2027-ira-limit-remains-7500 ;
https://www.nber.org/research/data/jorda-schularick-taylor-macrohistory
