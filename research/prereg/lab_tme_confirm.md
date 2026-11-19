# Pre-registration: LAB-TME-C, confirmation of `tlt_month_end` and the auction-cycle alternative (CONFIRMATION track, forward data only)

Registered: **2026-11-18, before any forward data.** Family `tlt_month_end` (with LAB-TME's 9 exploration rows).
Filed by the intraday/alt-data audit follow-up 2 (`research/audit/2026-11_literature_intraday_altdata_audit.md`) and
the LAB-TME results' caveat 1 (`research/results/lab_tme_tlt_month_end.md`). It is the confirmation prereg that the
slot7 swap draft requires before the first TME entry (`research/prereg/draft_20261101_slot7_tlt_month_end.md` §3.6;
it is a separate file, not that draft's §6). **No code is written and nothing is run now.**

Results seen so far for this idea: the LAB-TME exploration on DEV 2016–2022 and PRE_DEV 1993–2015 (PASS on all
seven exploration bars; DSR 0.012; Carver speed limit FAIL at 10 bp/side; day shape: most of the return in session
T−2). DEV and PRE_DEV therefore cannot count as evidence here. No TLT return after 2026-11-18 has been computed for
this idea, and no Treasury-auction-date analysis has been run on any window.

**Plain English (3 lines):** the TLT month-end trade looked good on old data, but most of its gain sat on one day
that also follows the monthly 2/5/7-year Treasury note auctions. This test waits three years for new data and asks
two things: does the trade still earn money, and is it the month-end effect or the auction effect? It never moves money.

## 1. Hypotheses

- **H1 (persistence):** long TLT from the official close of T−3 to the official close of T (T = the month's last
  NYSE session) earns a positive mean net return per trade, ≈ +20–30 bp gross (Hartley-Schwarz 2019; our DEV
  +33 bp net), on forward data.
- **H2 (mechanism):** the month-end return comes from benchmark index extension at T (Hartley-Schwarz), and not
  from the Treasury auction cycle (Lou-Yan-Zhang RFS 2013: prices sag into a note auction and recover after it).
  The two predict different days: index extension predicts the return on sessions T−1 and T whatever the auction
  dates; the auction cycle predicts it on the two sessions after the month's last 2/5/7-year note auction,
  wherever those sit relative to T.

## 2. Mechanism and who pays

- Index extension: benchmark Treasury indices lengthen duration at month-end; index-tracking and liability-driven
  buyers (life insurers, Hartley-Schwarz) buy coupons into T. Dealers who warehouse the flow are paid by them.
- Auction cycle: primary dealers must absorb the new supply at the auction and hedge it beforehand by selling
  duration; prices recover once the supply is distributed (Lou-Yan-Zhang 2013, 2-year note ≈ 9 bp lower 5 days
  before vs after). The 2-, 5- and 7-year notes auction in the last week of most months and settle at month-end, so
  in most months the two windows overlap. That is the confound this test separates.
- Either effect could fade: publication (2019 and 2013), a change in index rules, or a change in the auction
  calendar.

## 3. Data (frozen)

- **Window: sessions 2026-12-01 → 2029-11-30** (36 month-ends, Dec 2026 … Nov 2029). Everything is forward of the
  registration date.
- TLT daily official closes and distributions (total return; Alpaca SIP daily bars cross-checked against Yahoo, as
  `scripts/data_crosscheck.py` does). The VUSTX income-timing fix doesn't apply (TLT's ex-dates are real).
- T and T−k from the NYSE calendar (Alpaca `get_calendar`), as in the research's `month_position`.
- Auction dates: TreasuryDirect auction results for the 2-, 5- and 7-year notes. A = the session of the month's
  **last** of those three auctions in the 10 sessions before and including T (if none, the month has no U days).
  Schedules are announced in advance, so the dummy uses no future information.
- Risk-free: FRED DTB3, daily accrual.
- Report-only: IEF (same rule), and the same regression on DEV and PRE_DEV TLT (already seen: descriptive, not
  evidence).

## 4. Exact spec (frozen)

- **Trade (H1):** buy at the official close of T−3, sell at the official close of T; net return per trade after
  **2.5 bp per side** (base) and 5 and 10 bp per side (stress). Non-overlapping monthly trades.
- **Regression (H2):** on every forward session, r_t = TLT total return close-to-close minus the DTB3 daily rate;
  r_t = a + b_ext · E_t + b_auc · U_t + e_t, where E_t = 1 on sessions T−1 and T, U_t = 1 on sessions A+1 and A+2.
  A session may carry both dummies (months where the windows overlap); the months where they don't overlap
  identify the split. Newey-West standard errors, 5 lags. Also report the overlap count and each dummy's mean on
  non-overlapping days only.
- Plateau (report-only): k = 2 and k = 4 for H1; U on A+1 only and A+1..A+3 for H2.

## 5. Bars (decided now; verdict labels are three-way, as in LAB-TME's amendment A3)

| # | Question | PASS | INCONCLUSIVE | NO SUPPORT |
|---|---|---|---|---|
| 1 | H1 persistence (primary) | mean net/trade > 0 at 2.5 bp/side with NW t (lags 2) ≥ 2.0, **and** mean > 0 at 5 bp/side | mean > 0, t < 2.0 | mean ≤ 0 |
| 2 | H2 mechanism (secondary) | "index extension": b_ext > 0 with t ≥ 2.0 and b_ext > b_auc; "auction cycle": b_auc > 0 with t ≥ 2.0 and b_auc > b_ext | neither reaches t ≥ 2.0, or both do | — |

**Power, stated in advance:** a 3-session TLT return has σ ≈ 1.2–1.5%, so 36 trades give SE ≈ 20–25 bp and the
expected 20–30 bp effect gives t ≈ 1–1.5: **power for bar 1 ≈ 20–35%**. The daily dummies are weaker still
(≈ 72 E days, σ ≈ 0.9%/day, SE ≈ 11 bp vs ≈ 10–15 bp/session effects). INCONCLUSIVE is the most likely outcome
even if the effect is real; it is not a failure of the sleeve, and it is not a reason to extend the window
after the fact (a longer window needs a new prereg written before 2029-12-01).

## 6. What each outcome does (decided now)

- Nothing here can make TME a real-money candidate: the sleeve fails the Carver speed limit at 10 bp/side and
  DSR is 0.012, and the labs are measurement only (docs/GO_LIVE.md → "How each book is judged"). A go-live use
  would need its own prereg with SPA vs SPY and the speed limit (CLAUDE.md §6).
- Bar 1 PASS: TME stays the slot7 sleeve and is reported as "survived publication, forward" (grade B as a lab
  edge). INCONCLUSIVE or NO SUPPORT: the sleeve keeps running as a measurement only; NO SUPPORT makes it
  REPLACE-eligible at the next lab quarter (slot checkpoints prereg, at most one change per lab per quarter).
- Bar 2 "auction cycle": a *new* prereg may propose an auction-timed sleeve (buy close of A, sell close of A+2);
  until it is registered and the quarterly window comes, nothing changes. "Index extension" or INCONCLUSIVE: no change.
- Losses alone never change anything (lab cadence rule).

## 7. Blinding and process

- Nobody aggregates or tests month-end TLT window returns, or the auction dummies, on data after 2026-11-18 before
  **2029-12-01**. The lab's own trip rows (`trips.csv`, once slot7 runs TME) are visible in lab reports, but the
  cadence rule already bars reading them as evidence; quarterly lab reviews use execution columns only.
- Before the look: a script written and tested on synthetic data (it may not change any number here), then a fresh
  independent audit of code, data and reproducibility (CLAUDE.md §6), then one run. Results go to
  `research/results/lab_tme_confirm.md` and one row in `research/trials.csv` (`kind="trial"`, family
  `tlt_month_end`; report-only rows as `exploration`).
- Amendments: dated, before 2029-12-01, and only stricter.

## 8. Sources

- Hartley & Schwarz (2019), "Predictable End-of-Month Treasury Returns", Wharton RWC working paper 17-19 (read for
  LAB-TME, `research/prereg/lab_tme_tlt_month_end.md`).
- Lou, Yan & Zhang (2013), "Anticipated and Repeated Shocks in Liquid Markets", *Review of Financial Studies* 26(8)
  (as graded in `research/topics/sweep_2026-11.md` #10).
- Auction timing (last-week 2/5/7-year auctions settling at month-end): TreasuryDirect auction results; re-check the
  actual dates when the script is written (grade B until then).
