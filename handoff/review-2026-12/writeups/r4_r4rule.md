# What should the go-live rule be? (`r4rule`, round 4, Dec 29 2026)

Draft for the owner's Jan 1 review. Nothing was pushed; the forward exam is untouched. Patch: `golive_rule_draft.patch` (applies to origin/main fee46bf3).
Scripts: `r4rule_scripts/` (`calib.py`, `rules_sim.py`, `breakeven.py`; outputs `out_seed*.txt`). No 2023+ history used, only the 37 paper days.

## Answer
1. **The exam can't tell Jeff whether a book beats SPY, on any date he'd wait for.** A rule that weighs the evidence properly says "SPY" in May 2027
   0% of the time, even for a book that truly earns 4 pp a year more than SPY.
2. **Recommended rule: plain SPY by default. A book gets money only if Jeff chose it beforehand, in writing, as a smoother ride expected to cost him money.**
   Its lead over SPY is reported and moves nothing. Project stop date: 2027-11-03.
3. **The current rule is worse than round 1 said on frequency, and less harmful than it sounds on money.** With its second look, a no-edge book is proposed
   **66%** of the time by November 2027 (52% in May). But it isn't irrational: if you think the books average no worse than about 1 pp behind SPY, its try-and-revert design
   makes money on average. It fails because the project's own history says they are worse than that.
4. **The "smoother ride" has a competitor with no bot:** 40% SPY + 60% T-bills came out within 1-2 points of core's falls and about 1% of its typical end money (5% of its average).

## The rules compared
- **CUR**: today's table. B1 then core, ahead of SPY and no deeper fall, second look at 12 months, back to SPY if behind at 24 months.
- **A, belief rule**: start from a sceptical belief (half of 1993-2022's same-risk edge, sd 1 pp), learn from the same-risk comparison only, subtract the
  return given up by holding fewer stocks. Go at 80% belief, drop below 50%. Looks at 6 and 12 months, then yearly.
- **B, choice rule (recommended)**: SPY, unless Jeff chose one book in advance and it passed the exam with no deeper fall.

Three runs of 2,500 ten-year paths each, starting from today's record; SPY from 126-day blocks of 1993-2022 with stocks at T-bills + 5%. "True edge" is
given to both books. "Zero" means the same expected ten-year money as SPY. Dollars are the average gap vs SPY after 10 years; multiply by 10 for $250k.

| True edge, pp/yr | CUR proposes by May / Nov | CUR reverts | CUR $ per $1k / $25k | A proposes: May / within 10 y | A $ per $1k | B, no choice | B, core chosen: $ per $1k / $25k |
|---|---|---|---|---|---|---|---|
| -2 | 38% / 49% | 26% | -104 / -2,600 | 0 / 0% | 0 | SPY, 0 | -367 / -9,200 |
| 0 | **52% / 66%** | 26% | +6 / +150 (noise ±4) | 0 / 0% | 0 | SPY, 0 | +5 / +120 |
| +2 | 71% / 82% | 14% | +350 / +8,700 | 0 / 2% | +5 | SPY, 0 | +459 / +11,500 |
| +4 | 80% / 88% | 6% | +926 / +23,200 | 0 / 37%, median 6 y | +176 | SPY, 0 | +1,014 / +25,300 |

- A looser prior (sd 2 pp) lets A find a +4 pp edge 86% of the time, after a median **4 years**; at +2 pp 29%, after 6. Still ≤1% within the first year.
- To reach 80% belief after six months, B1 would need a same-risk lead running at **121 pp a year** (core 164). With the looser prior, 43 and 52.
- Add a $20-a-month running cost and A at $25k needs 1 pp more edge: it finds +4 pp in 7% of paths. At $1k the cost alone is 24% a year, so no edge pays for it.

**Averaged over what one might believe** (10-year $ per $1k)

| Belief about the books' edge | CUR | A | B, core chosen |
|---|---|---|---|
| Sceptic: half of history. B1 -1.3 ± 1.1, core -2.3 ± 1.4 | **-73** (76% of proposals lose money, median -$119) | 0 | -399 |
| Neutral: 0 ± 2 | **+156** | +15 | +50 |
| Hopeful: +1 ± 2 | +304 | +38 | +263 |

CUR beats plain SPY only if your average belief is above **-0.6 pp (sd 1) or -1.5 pp (sd 2)**. The allocator's independent guesses were -1.0 and -2.3.
At a stock premium of 3% instead of 5%, CUR is about even (-$5); at 7% it is -$102.

**Cost of a wrong call, per year on average over ten years** (true edge -2 / +2 pp, held throughout)

| Capital | Wrong yes: always holding a -2 pp book | Wrong no: missing a +2 pp book |
|---|---|---|
| $1k | about $40 | about $50 |
| $25k | about $1,000 | about $1,275 |
| $250k | about $10,200 | about $12,750 |

The two mistakes cost about the same. So the case for SPY isn't "yes is riskier"; it is that history leans to "no" and the exam can't move that.

**What the smoother ride looks like** (sceptic's belief, 10 years, $25k)

| | Typical worst fall | 1-in-10 worst fall | Typical end money | Average end money |
|---|---|---|---|---|
| SPY | -35% | -54% | $51,800 | $57,200 |
| B1 | -26% | -39% | $47,000 | $50,600 |
| Core | -13% | -19% | $43,800 | $46,000 |
| 40% SPY + 60% T-bills, no bot | -14% | -21% | $43,300 | $43,800 |

## New findings
- **P1, `GO_LIVE_PLAN.md` §2 / `golive_plan.py:classify`: the second look raises the no-edge odds from 52% to 66%.** Round 1 mentioned the extra chance but didn't size it.
- **P1, §5: "trails SPY at 24 months -> revert" would stop a working book most of the time.** From the exam's own calibration file, core was behind SPY in 78% of past
  24-month windows and B1 in 90%. For a book chosen as a smoother ride, that isn't a failure sign. The draft turns it into one question to Jeff with the cost in dollars, SPY if no clear yes.
- **P2: the plan contradicts its neighbours.** GO_LIVE.md Part B says judge B1 on falls and "a winning [quarter] doesn't replace any" gate; exam prereg §2 says going live means
  "crash-protection at an expected cost, not a proven edge". Only the table asks for a lead over SPY. The draft brings it into line.

## What Jeff actually decides
Not "did a book win?" It is three questions, and the first two don't need the exam:
1. *Where does money meant for stocks go?* SPY, whatever the verdict. Waiting for May adds nothing to that, and buying SPY needs no bot.
2. *Would you pay about $23 a year per $1,000 for falls well under half as deep?* If yes: the bot's core, or two funds by hand?
3. *Is the project still worth its time after November 2027?*

**The page he'd read (8 lines)**

> 1. The six-month test is over. It checked that the bot does what it's meant to. It couldn't check whether any book beats the S&P 500, because that takes decades.
> 2. So the answer on real money is the same as before the test: the plain S&P 500 fund (SPY) is the default, and you don't need a bot to buy it.
> 3. If a book is ahead or behind right now, ignore it. One with no advantage at all would be ahead about half the time.
> 4. The one good reason to use a book is comfort. In a crash like 2008, SPY can halve; the core book has usually fallen well under half as far.
> 5. That comfort should cost you: our best guess is $23 a year for every $1,000, or about $575 a year on $25,000. It could be less, or more.
> 6. You can get nearly the same comfort by putting 40% in SPY and 60% in T-bills yourself. The bot's version may earn slightly more; we can't prove it.
> 7. If you chose the core book before May, and it passed, we can start it with $1,000 on your yes. If you chose nothing, it's SPY and there's nothing to do.
> 8. In November 2027 we stop looking for a winner unless there's a new kind of evidence. Another six good months isn't one.

## The case against my own proposal
- **It gives up real upside.** If a book truly earns 2 pp more, "SPY" misses about $350 per $1,000 over ten years that the current rule would have caught; at 4 pp, $926. For someone neutral about
  the books it is worse by $156 per $1k ($3,900 at $25k). I choose it because the history isn't neutral, and that is a judgement, not a measurement.
- **If Jeff picks core, he does worse in money than under today's rule** (-$399 vs -$73 per $1k on the sceptic's belief). That option fails half of his stated goal on purpose. If he means
  the goal literally, the right choice is no choice.
- **It makes the exam nearly irrelevant to money.** With no choice, no result changes anything. True, but he may find it deflating after eight months of work.
- **It closes the door on forward returns alone.** Something new, like a test on other countries or older decades, needs its own plan written first. If that never comes, a real edge stays unused.
- **"Chosen beforehand" rests on a date in a file** that Claude writes from his words. The commit date backs it up; no code checks it. His separate approval line is still needed.
- **The rule is being changed after 37 days were seen.** Both books are slightly behind, and the change moves toward SPY whatever happens, so it can't favour a book. It still needs his dated yes.
- **Why not A?** For years it gives B's answer with more code and three made-up numbers. It is useful as an explanation, not as a rule.

## The draft patch
- `GO_LIVE_PLAN.md`: plain-English section, §1 and §2 replaced (exact text in the patch), one row of §5, step 1 of §6. 11,433 characters (limit 12,000). `<DATE>` waits for his yes.
- `golive_plan.py`: `Evidence.chosen`, `parse_choice`, `lower_risk`, new `decide`. `go_live_status.py` reads `config/golive_choice.json`; no file = SPY, a broken file stops with an error.
  Live lock L5 needs no change, because the choice travels in the evidence file. A choice counts only if dated before the look it uses.
- Tests: on a clean copy with the patch, the five files that cover it pass (87). Live-path, release and property tests pass in my worktree. All six bugs I planted were caught. 723,168 input
  combinations: never a book without a dated choice and a PASS, and the lead over SPY never changes the answer. The full suite was not run.
- No running slot, schedule, exam rule or order path changes. **Not included:** GO_BOOK while the small-account check has never been run (round 3, F10), and `leverage_allowed`, which still asks for a
  one-year lead over SPY (the same luck test, though practically unreachable).

**Row for `research/decisions.md`, on his yes:** `| D<n> | <DATE> | Real money holds plain SPY; a book goes live only if Jeff chose it in writing before the look, as a lower-risk holding expected to
trail SPY; lead over SPY reported, never used; stop date 2027-11-03 (replaces D7's "beats SPY" test) | keep D7's test (proposes a no-edge book 52% by May, 66% by November); a belief rule (same answer for years) |
\`--plan\` prints T4 on 2027-05-07 unless a choice is on file; if core is live, it trails SPY at 24 months with ~65-80% chance and never falls deeper than 1.05 x SPY | 2027-11-05 | | |`

## Limits
- Core is a stand-in (stock exposure that shrinks with volatility and in downtrends, plus noise), tuned to the exam's own volatility and tracking error. It has 0.69 correlation with SPY against the real 0.79,
  so core's noise is slightly overstated. B1 is its exact rule and matches the calibration closely.
- Exam pass odds are round 1's (75% / 90%), assumed independent of returns. Growth and SB-3 are left out, as in the table. Taxes and the $1k-a-step ladder are ignored; the ladder makes every dollar figure smaller.
- Priors are mine. The break-even line above shows how far they'd have to move to flip the answer.
