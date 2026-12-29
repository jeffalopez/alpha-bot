# Second audit of the numbers (`r2measure`, round 2, Dec 29 2026)

Job: try to disprove round 1's numbers in record / costs / stats / alloc, then fix what is pure measurement.
Every figure below was recomputed with my own scripts (`r2measure_scripts/`) from the raw files. Patch: `measurement_fixes.patch`.

**Bottom line.** No headline number was wrong. Four claims were stronger than the evidence. One new risk came out of it:
**if the paper broker credits DBC's Dec 28 payment, growth breaks a second exam limit the same night.**

## New: two findings meet (P1, watch the 12-29 morning cash)
DBC paid $0.8643 on 12-28. Slot5 was owed $2,757.74 (3,190.72 shares). The exam compares *raw* paper with a simulator that has no
dividends, so a credit is pure tracking gap:

| Growth (slot5) | Now | DBC credited | DBC + SPY (Jan 29) | Limit |
|---|---:|---:|---:|---:|
| A2 end gap | +0.24% | **+0.52%** | **+0.67%** | 0.50% |
| A1 at session 126, everything else perfect | 0.88% | 0.98% | 1.00% | 1.00% |

- Core and B1 stay inside (+0.32% / +0.24% at worst). At 16:47 ET on 12-28 slot5's cash had not moved; earlier credits arrived overnight, so that settles nothing.
- I think a credit is **unlikely**. No ETF dividend has ever arrived: BIL (four slots, ex 12-01) and AVUV (paid 12-18) never came, and no credit of any kind has shown since 12-04.
- The prereg says dividends are ones paper accounts "don't receive". It has no rule for one that is received. Write that ruling before anyone sees the number.

## record.md

| Claim | Verdict | My number |
|---|---|---|
| R1 ledger misses DBC and AVUV | **CONFIRMED** | DBC $0.8643, ex and record 12-21, paid 12-28. AVUV $0.5969, ex 12-16, paid 12-18 (dates from the issuer's 2026 calendar). Broker-equity gaps match: $2,744.02 / $2,097.66 / $1,455.48 / $471.87 |
| R1 corrected returns | **CONFIRMED** | slot5 -8.92%, slot8 -2.40%, slot2 -0.64%. Round 1's $0.86 and $0.60 are cent-rounded; the exact amounts move nothing by more than 0.2 bp |
| R2 paper pays some dividends | **CONFIRMED** | Five credits: FANG 108.56, EXE 123.62, EXE 51.18, CAKE + VRSN 50.91, DHI 51.00 (the $0.50 rate and 11-12 ex-date now checked). All booked between the close and the next pre-open. Alpaca's docs and a staff post of July 2026 still say paper never pays |
| R2 "SPY could be paid in January" | **OVERSTATED** as a likelihood | Size right (31 bp on slot9). Likelihood low, see above |
| R3 paper already takes the fees | **CONFIRMED** | slot8 $11.46 vs $11.46, slot5 $26.39 vs $26.34, slot1 $1.48 vs $1.47, slot2 $24.08 vs $24.37 |
| R4 entry night | **CONFIRMED** | Control -0.74% vs SPY from 10-30, +0.01% from the 11-02 close; slot5 -7.18 -> -5.29 pp |
| R5 mixed ranking basis | **CONFIRMED**, small | Fixed in the patch: the seven stock accounts move 0.02-0.20 pp and a few swap places; slot8 -0.98 -> -0.82 (-0.67 with DBC) |
| R6 "within 5 cents" covers 4% | **CONFIRMED** | $139,835 of $3.53M judged; the other 96% cost 13.1 bp |

## costs.md

| Claim | Verdict | My number |
|---|---|---|
| 1 FWD-TLH credits about 3x what the law gives | **CONFIRMED** | $1,700 vs $510 on the -10% case, by hand and by module |
| 1 the bar "cannot fail in the usual case" | **OVERSTATED** | It fails when the last swap is under a year before the look and SPY then rises: the gain is short-term while plain SPY's is long-term. 504-day simulation of the exact rule: harvest in 66-95% of paths, bar 2 passes **88-94%** of those |
| 1 fix: also require the netted value >= 0 | **WEAK FIX** | Netted passes 85-92%; the extra test changes the result in only 3-5% of harvest paths. The useful fix is *reporting* the netted size: average gain $460-$900, not $1,500-$4,200 |
| 2 post-open cost, missed orders | **CONFIRMED** | 545 orders, 511 filled, 3 / 11 / 20 missed; 18% of slots 2/3/6 money unjudged. The size of the missed-order cost stays unknown |
| 3 EFO | **CONFIRMED** | 5 fills, $191k, +77 bp vs mid, +59 vs open |
| 4 weekly cost line | **CONFIRMED** | "The backtest assumed" prints SM-1's model for slots 2, 3 and 6. Fixed |
| 7 trading pace | **CONFIRMED** | Since day 0, two-sided over equity: slot1 9.6x, slot5 19.3x, slot8 7.8x a year |
| 5, 6, 8 | not re-derived | Needs fund prices. I confirmed the drag table entries for UPRO and the 10.76 vs 10.94 miss exist in the repo |

Wider than finding 1: the weekly page's "after tax" column credits every loss at 40.8%. Slot5 shows -5.58% after tax for a book down 9.19%.
On its own (losses netted, $3,000 a year usable) it is **-9.17%**. The patch adds that figure beside the old one.

## stats.md

| Claim | Verdict | My number |
|---|---|---|
| 1 zero-edge book proposed 52% of the time | **CONFIRMED** | **49-55%**. Own simulation: resampled 1993-2022 SPY days, B1's exact rule, exam items judged on the joined window, the plan's own `decide()`. Exams passed for certain: 59% |
| 1 at history's own mean | **CONFIRMED** | 36-41% (theirs 43%) |
| 1 a GO_BOOK says almost nothing | **slightly OVERSTATED** | Likelihood ratio 1.29 at +2%/yr, 1.45 at +4% (theirs 1.13 / 1.28): B1 is quieter than they assumed. A sceptic at 10% goes to 13-14%, still not evidence |
| 2 growth and A1 | **CONFIRMED** | 1.64% now, 78% of the allowance used, 0.88% if perfect from here, one-day room 33 bp, the rest must stay under 0.56% |
| 2 growth's odds on A1, A2, A4, turnover | **CONFIRMED** | 35% / 14% / 1% at backtest pace / 60% of pace / pace so far (theirs 37 / 15 / 2) |
| 2 exposure floor | **CONFIRMED** | Needs 0.80 average; last 17 sessions 0.62 |
| 3 A4 luck | **CONFIRMED** | From today B1 85%, core 95%. The fresh-start table was not re-run |
| 3 turnover on pace | **CONFIRMED** | 4.81 / 3.88 / 9.67 vs caps 4.04 / 3.67 / 6.95. "All three breach" needs the Nov-Dec pace to last; the last 20 sessions ran at 0.50 / 0.58 / 1.09x, already slower for B1 and growth |
| 4 one $1,000 fill can void all exams | **CONFIRMED** | A4 base is 3 fills, $1,081 |
| 5 best of 22 ledgers by luck | **CONFIRMED** | Median +15% at 6 months, 72% chance one is > 10% ahead (bootstrap of the real 38 days) |
| 6 PSR ignores autocorrelation; 35% chance some forward test passes by luck | **CONFIRMED** | By formula 6.8% / 9.0% at +0.1 / +0.2 (theirs, simulated, 7.2 / 8.1); 35.2% |
| Years table | **CONFIRMED** | Formula and all B1 / core / growth cells match; simulated power at the stated length 80% |

Growth's A1 failure is a *plumbing* reading: 13 fill days carry a 17 bp rms gap, the other 24 days 0.6 bp.

## alloc.md

| Claim | Verdict | My number |
|---|---|---|
| F1 the gate picks books that trailed SPY; it mostly detects a falling market | **CONFIRMED** | Ahead of SPY over 126 sessions when SPY is in its worst / best third: B1 71% / 5%, core 90% / 1% |
| F1 P(GO_BOOK) 25-35% | **too low** | 36-41% at history's mean, 39-44% with B1's rule left alone |
| F1 weight of the result, 3% and 1% | **roughly right** | B1 2-8%, core 1%, depending on the noise estimate |
| F2 growth can't qualify | **CONFIRMED** in code | `leverage_allowed` needs a fall no deeper than slot9's; -15.2 vs -10.0. SB-3 is in no go-live table |
| F3 | **CONFIRMED** | as stats 2 |
| F4 decision D1 compares two windows | **CONFIRMED** | slot2 -2.45% vs SPY **-4.24%** from 11-27 to 12-14, not -7.7%. Lead 1.8 pp, not 5.2 |
| F5, F6 | **CONFIRMED** | RESEARCH.md never mentions the AQRIX / ABRZX caution; US-only bear median is 0.34, not 0.22 |
| F7 | not re-checked | |
| (b) growth "about 150 years" | **right only at a looser test** | 150 years is one-sided 10%; at stats' 5% it is 206. Use one convention |

## The patch (`measurement_fixes.patch`; applies to origin/main; ruff clean; no ISSUES.md edit)
Nothing in it can place, size, hold or stop an order. `paper_adjust`, `after_tax` and the ranking run only in the combined report job;
that job's tier comes from the slots' own alerts, and the ledger can add only the existing log-level "stale" note. I ran old and new code on the same
copy of the record: every existing health and ledger value is identical except the ranking; tiers, flags and alerts did not move.

| Change | Alters a number the frozen exam reads? | Allowed? |
|---|---|---|
| `paper_adjust`: new `cross_check` block (missing dividends, credits counted twice, fees paper took, corrected return) | **No.** Extra keys only; `dividends`, `series`, `adjusted` untouched | Exam notes: the ledger "is informational and is not an input to any exam rule" |
| `after_tax` + `virtual`: netted tax beside the old figure | **No** for the exam. **No** for FWD-TLH: `tax_due` and `after_tax_return` unchanged | FWD-TLH freezes "`monitor/after_tax.py` with `config/tax_rates.yml` as committed today"; the old output is kept |
| `forward_exam.offline_progress`: Feb 29 crash | **No.** Progress printout only, on 2028-02-29; same session dates | Prereg §4: the evaluator "may not change any number in it". It touches the evaluator file, so merge before the audit names its commit |
| `combined`: rank paper accounts on total return, like the virtual rows | No | Not a rule input |
| Wording: cost line, "5-cent" line, weekly page on dividends and fees | No | Text only |

On the real record the cross-check finds exactly the DBC and AVUV gaps, the FANG, EXE and CAKE + VRSN credits, and nothing else (labs are not covered).
The wrong "live fees" subtraction (at most 0.3 bp) is now stated on the page, not removed, because removing it would change `adjusted`.

**Tests:** every affected file passes, about 975 tests including the rehearsals and the golden replay. `tests/test_fallback.py` hangs at its 11th test here with or without
the patch (this sandbox); its one test of the combined report job passes when run alone. The full suite was not run. No overlap with `jan4_fixes.patch` or `security_fixes.patch`.

## Left out: Jeff's call
1. **Booking the missing dividends into the adjusted return.** The slot checkpoints (SC-2026-11 §4) use the "dividend-adjusted series from
   `monitor/paper_adjust.py`". Adding DBC / AVUV lifts slot2 by 0.26 pp there. It is a data fix and I would do it, but dated, before Feb 3 (session 63 for slots 3 and 6).
2. **How the exam treats a dividend paper does pay.** §4 adds back "Dividends paper accounts don't receive". Netting a paid one fits those words, but it needs an auditor's note.
3. **Growth's A1 / A2 ruling** under §8.3 (broker plumbing), written before the result is known.
4. **FWD-TLH:** require the netted value >= 0 as well. Allowed only as a dated, stricter amendment before the Dec 31 close. It rarely changes the verdict.
5. **GO_LIVE_PLAN sentence.** Suggested: "Ahead of SPY over six months is close to a coin flip: a book with no edge would be proposed about half
   the time. GO_BOOK means the bot works and we choose a smoother ride, not that the book beats SPY."
6. D1's correction note (alloc F4) and the RESEARCH.md wording (F5, F6).

## Limits
Core's future is a beta-plus-noise model, not its real rule. Fill luck is resampled from 5 to 13 fill days per book. No market prices were reachable, so
the exam's own `status` was rebuilt from the daily reports' simulator values (12-10 is missing and spans two days). DBC's amount comes from three secondary pages; the issuer page did not turn up.

Sources: [Avantis 2026 calendar](https://res.avantisinvestors.com/docs/avantis-distribution-calendar.pdf) ·
[AVUV amount](https://uk.investing.com/etfs/avuv-dividends) · [DBC amount](https://econotimes.com/Invesco-DBC-ETF-Sets-0-8643-Annual-Distribution-for-Dec-28-1788389) ·
[DBC dates](https://finspry.com/etf/dbc/dividends) · [SPY pay date](https://www.dividendvision.com/dividends/spy-dividend-calendar) · [DHI](https://chartrow.com/quote/dhi/dividends) ·
[Alpaca paper docs](https://docs.alpaca.markets/us/docs/paper-trading) · [Alpaca staff](https://forum.alpaca.markets/t/corporate-actions-handeling/19325)
