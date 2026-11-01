# Pre-registration: LAB-TME `tlt_month_end` (EXPLORATION track, then lab sleeve)

Registered: **2026-11-01, before any results.** Finalized from `draft_20261101_tlt_month_end.md` (research
audit `research/audit/2026-11_literature_intraday_altdata_audit.md`, grade B). Results seen so far for this
idea: **none**. No month-end-window return of TLT, VUSTX or any Treasury series has been computed in this
repo (registry grep for `tlt_month_end`: 0 rows; R2I-3 used IEF month-to-date returns only as a signal for
SPY, never TLT/IEF month-end-window returns). The only data looked at before registration is plumbing,
listed in §8 (dividend *dates*, no returns).

Registry when registered: N = 297 (`trial_stats()`, deduplicated), SR variance 0.00127.

## Amendment log (2026-11-01, before any result; changes vs the draft)

The draft was reviewed critically before the run. Every change below either fixes a flaw or makes a bar
stricter; none loosens one.

| # | Draft | Problem | Fix (frozen here) |
|---|---|---|---|
| A1 | k = 3 "OPEN ITEM: check the paper" | Unresolved | Resolved from the paper (Hartley-Schwarz 2019 WP, text read 2026-11-01): the strategy is "buying … *t* trading days before the end of the month, and selling it on the last day of the month (at the close of business)" (§2.1). Table 1: excess returns "largest and most significant over the last 3 to 5 days"; the worked example is the 10-year over the last 3 days, 0.25 %/month. §2.2/Table 3: Sharpe-optimal over "the final 2 to 3 days". So **k = 3** (buy at the close of T−3, sell at the close of T: 3 close-to-close days) is the paper's own highlighted window; plateau k ∈ {2, 4} (±33%). |
| A2 | Expected +20–40 bp gross | Not tied to a table | Paper, 1990–2018, last 3 days: 10-yr zero 0.25 %, 30-yr futures 0.27 % (Table 8 upper panel, cumulative 0.15/0.21/0.27 for t = 1/2/3). TLT (≈ 17-yr duration) sits between: **expected ≈ +20–30 bp gross per trade**, smaller in 2015–2018 (Table 4: "smaller than most of the other periods, but they remain significant"). |
| A3 | Falsified if t < 2.0 | Mislabels a low-power non-result as falsification | **Power, stated in advance:** a 3-day TLT return has σ ≈ 1.5–2 %, so with ≈ 84 DEV trades SE(mean) ≈ 17–22 bp; the expected 20–30 bp effect gives t ≈ 1–1.7. DEV alone will likely *not* reach t = 2 even if the effect is real (power ≈ 25–40 %). Verdict labels are therefore three-way (§7): PASS / INCONCLUSIVE / FALSIFIED. The PASS bar (t ≥ 2.0) is unchanged. |
| A4 | DEV starts 2016-04-01 | Copied from R2I's 60-session warm-up; this rule needs none | DEV = first SIP session **2016-01-04 → 2022-12-30** (all 84 month-ends, Jan-2016 … Dec-2022). |
| A5 | No PRE_DEV (later prereg) | The task asks for PRE_DEV now; also, DEV 2016–18 is inside the paper's own sample | PRE_DEV added now (§8), frozen at the DEV parameters, run once. It overlaps the paper's 1990–2018 sample, so it is a **replication with our instrument and costs, not independent evidence**. Added stricter bar: the **post-publication sub-window 2019-01 → 2022-12** (the only data the paper never saw) must have mean net > 0. |
| A6 | Primary = mean per trade > 0 | A positive mean could be TLT's bond-bull drift (2016–2020), not month-end concentration | Added bar: the **mean gross return per held session in the window must exceed the mean TLT return per session outside the window** (the paper's claim is concentration: "not significantly different from zero at other times"). |
| A7 | Costs 2.5 bp base, stress 5 | Audit: auction fills cost more than 1 bp (Lachance 2021; Bogousslavsky-Muravyev 2023); TLT's tick is ≈ 1 bp of price | Base **2.5 bp per side** (5 bp round trip, the §6 floor); stress **5 and 10 bp per side** (10 / 20 bp round trip, the template's stress levels). Pass bars judged at 2.5 bp/side **and** the per-trade mean must stay > 0 at 5 bp/side. |
| A8 | No SPY comparison ("a sleeve") | CLAUDE.md §4 requires every backtest next to SPY over the same dates | Reported vs SPY B&H on identical dates: excess-of-T-bill Sharpe, CAGR, max DD, per-year. Two cash conventions, both pre-declared: (i) **lab** = 0 % on idle cash (what slot7 holds), (ii) **T-bill when flat** = DTB3 accrual on days with no TLT exposure, so the xT-bill Sharpe isn't penalised for idle cash. No Sharpe-vs-SPY *pass* bar (a 14%-time-in-market sleeve isn't a SPY replacement). |
| A9 | No Newey-West lag | Unspecified | Non-overlapping monthly trades: `validation.newey_west_t(trade_net, lags=2)`. |
| A10 | Draft silent on the decision being made | The question is "replace `o_tlt`?" | One reference row: `overnight_hold` on TLT (= slot7 `o_tlt`: buy every CLS, sell every OPG) over the same DEV window at 2.5 bp/side, so both are judged on the same data and costs. Counted as a trial. |
| A11 | Proxy undefined | Pre-2002 has no TLT | PRE_DEV-proxy = Vanguard Long-Term Treasury fund **VUSTX** (`data/longhist.PROXIES["TLT"]`), with an income-timing fix decided before any return was seen (§8). Report-only (no bar): a mutual fund can't be traded in and out monthly (Vanguard's 30-day frequent-trading rule), and NAV ≠ an auction print. |

## 1. Hypothesis
Long TLT from the closing auction of T−3 to the closing auction of T (T = last NYSE session of the month)
earns a positive mean net return per trade after auction costs, ≈ +20–30 bp gross per trade (12 a year),
concentrated in those 3 sessions relative to the rest of the month, over DEV 2016-01 → 2022-12.

## 2. Causal mechanism: who pays us, and why
- **Story (Hartley-Schwarz 2019, Wharton RWC WP 17-19, 1990–2018):** coupon Treasuries richen in the last
  days of each month, "due to window dressing and portfolio rebalancing"; benchmark bond indices
  (Bloomberg Treasury / Aggregate) extend duration at month-end, and life insurers are "large net buyers of
  Treasury securities on benchmark index rebalancing dates". Dealers warehouse the predictable demand and
  are paid for balance sheet.
- **Other side:** index-tracking and duration-matched buyers who must trade by the month-end close
  regardless of price.
- **Why it might survive:** a benchmark-rule constraint, not a behavioural bias; arbitrage needs dealer
  balance sheet, which is scarcest exactly at month/quarter ends. **Why it might not:** published 2019; the
  authors themselves flag 2015–18 as weaker and suggest regulators' attention to month-end snapshots may
  weaken it; passive funds may pre-trade. The 2019–2022 sub-window tests this.
- No conditioning on outcome variables: the trading calendar is known in advance.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Positive in every 5-year window 1990–2018 (Table 4) [B: working paper]; post-2018 unknown → §8 sub-window |
| Pervasive | Cash Treasuries at all maturities, Treasury futures, swaps (Tables 1, 8) |
| Robust | Last 1–5 days all positive (Table 1); plateau k ∈ {2, 4} below |
| Investable | 24 auction sides a year in a $40B+ Nasdaq-listed ETF; ~$30k lab sleeve; tested at 2.5/5/10 bp per side |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Instrument:** TLT. **Calendar:** sessions of the SPY daily series (same exchange calendar); T = last
  session of each calendar month; T−k = k sessions before T. Half-days are traded (the lab would need
  `trade_early_close` for them; noted, not modelled).
- **Entry:** buy at the official close of T−k (CLS; decision needs nothing but the calendar). **Exit:** sell
  at the official close of T (CLS). Exposure 1.0 while held, 0 otherwise. No signal, no filter.
- Simulator: `backtest/intraday.run_auction` with exposures night(T−k … T−1) = 1, day(T−k+1 … T) = 1;
  this gives close(T−k) → close(T) with one cost per side. Strategy: `strategies/intraday.py::tlt_month_end`.
- Prices: DEV = Alpaca SIP daily bars `adjustment=all` (`data/minute.load_daily_auction_bars`; the daily
  close is the official closing-auction print, checked in R2I). PRE_DEV = longhist total-return closes
  (Yahoo; TLT's ex-dates are the 1st session of the month, outside the window).

| Parameter | Value | Source |
|---|---|---|
| k (sessions held) | 3 | Hartley-Schwarz Table 1 / §2.1 worked example; Table 3 optimum 2–3 |
| Cost per side | 2.5 bp | CLAUDE.md §6 floor (5 bp round trip); audit says > 1 bp |

- Runner: `PYTHONPATH=src python scripts/explore_tlt_month_end.py --log`.

## 5. Plateau test
k = 2 and k = 4 at 2.5 bp/side. Pass requires both neighbours to have mean net per trade > 0.

## 6. Metrics
- **Primary:** mean net return per trade at 2.5 bp/side and its Newey-West t (lags = 2).
- Secondary: share of positive trades; per-year sum of trade returns; concentration (window per-session mean
  vs out-of-window per-session mean of TLT); correlation with TLT B&H and SPY; vs SPY B&H on the same dates
  (xT-bill Sharpe, CAGR, max DD, per-year) under both cash conventions (A8); the `o_tlt` reference row.
- **Lab sleeve view:** slot7 holds sleeves at fixed fractions of $100k (`config/paper_slots.yml`: 0.30 each,
  3% buffer, whole shares, idle cash at 0%). The sleeve's contribution to slot7 = 0.30 × the k = 3 lab-cash
  return series (a linear rescale of the base row, not a separate run, not logged). Also reported: nights per
  year the sleeve would block the other sleeves under today's "no entries while a lot is open" rule.

## 7. Verdict rules (decided now)
**PASS** (graduate: write a confirmation prereg + build the multi-night CLS-exit sleeve type) only if ALL hold
on DEV at 2.5 bp/side:
1. mean net per trade > 0 with NW t ≥ 2.0;
2. ≥ 4 of 7 DEV years with positive summed trade return;
3. k = 2 and k = 4 both have mean net > 0;
4. mean net per trade > 0 at 5 bp/side;
5. post-publication 2019-01 → 2022-12 mean net per trade > 0;
6. window per-session mean gross > out-of-window per-session mean;
7. PRE_DEV TLT (2002-08 → 2015-12) at k = 3, 2.5 bp/side: mean net > 0 with NW t ≥ 2.0 (a replication check
   inside the paper's sample; failing it means our implementation/instrument doesn't reproduce the paper).

**FALSIFIED** (stop; `o_tlt` replacement off the table) if any of: DEV mean net ≤ 0; k = 2 or k = 4 mean
net ≤ 0 (opposite sign); 2019–2022 mean net ≤ 0 together with DEV t < 1.0.

**INCONCLUSIVE** otherwise (e.g. positive everywhere but t < 2): no graduation from DEV alone. It may be
carried forward only by a separate confirmation prereg whose evidence is new data (paper incubation
counts as measurement, not as a test, given A3's power arithmetic).

Reported, not bars: DSR with N = the full registry; Carver speed limit at 10 bp (`basis="absolute"`, a
sleeve); Sharpe ≥ 1.5 on a 14%-in-market sleeve is treated as a probable bug and investigated first.

## 8. Data windows
- **DEV:** 2016-01-04 → 2022-12-30 (SIP). Holdout (2023+) is never loaded: loaders cap at 2022-12-31.
- **PRE_DEV-TLT:** 2002-08-01 → 2015-12-31, TLT (Yahoo total return, `longhist`), k = 3, 2.5 bp/side; SPY
  B&H from `longhist` on the same dates. Bar 7 above.
- **PRE_DEV-proxy:** 1993-02-01 → 2002-07-29, VUSTX, k = 3, 2.5 bp/side, report only.
  **Plumbing finding (dates only, before any return):** Yahoo dates *every* VUSTX income distribution
  1993–2002 on the **last session of the month** (120 of 120). Vanguard bond funds declare income daily and
  pay monthly, so the NAV does not drop on that date and `longhist.total_return_bars` books a whole month of
  income (≈ 0.4–0.6 %) on day T, inside every month-end window: a fake +40–60 bp per trade. Fix, frozen
  now: distributions < 1.5 % of NAV are treated as accrued income, spread over the following month's
  calendar days at the *previous* distribution's rate (no look-ahead: day d accrues prior-yield × calendar
  days since the previous session ÷ calendar days in the previous distribution's period); larger
  distributions (capital gains) keep the standard ex-date factor with `repair_dividend_dates`.
  (`data/longhist.accrued_income_returns`.) TLT itself is an ETF (NAV drops on the ex-date) and needs no fix.
- **Holdout:** not used (exploration).

## 9. Track
Exploration. A PASS → separate confirmation prereg, the multi-night sleeve engine change, and only then a
quarterly slot7 change replacing `o_tlt` (lab rule: ≤ 1 sleeve change per lab per quarter, via a committed
prereg). Never deployable directly.

## 10. Trial accounting
DEV: k = 3 base, k = 2, k = 4, k = 3 @ 5 bp, k = 3 @ 10 bp, k = 3 T-bill-when-flat, `o_tlt` reference = 7 rows.
PRE_DEV: TLT k = 3, VUSTX k = 3 = 2 rows. **9 registry rows**, N 297 → 306. Kinds: base/plateau/T-bill/
reference `exploration`, cost stress `stress`, PRE_DEV `robustness_predev`. All with daily returns saved.
