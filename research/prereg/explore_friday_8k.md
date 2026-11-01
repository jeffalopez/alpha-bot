# Pre-registration: E-FRI8K `friday_8k_dump` (EXPLORATION track)

Copy of `research/prereg/TEMPLATE.md`, filled in and **committed before the first run**. Nothing
below may change after a result is seen. Amendments are allowed only before any result, must be
dated, and may only make the bars stricter.

Registered: 2026-10-31, before any results. Results seen so far for this idea: **none**. The only
thing looked at is a filing count to size the download (no prices): 16,746 8-Ks of top-500 issuers
in 2016–2022 carry ≥ 1 of the six bad-news items and no Item 2.02; 2,740 of them were accepted on a
Friday at or after 16:00 ET (submissions JSON time). Source idea: ISSUES.md backlog "Freakonomics
exploration round" → "Friday-8-K veto" (exploration item 5). Its RESEARCH.md section is only an
Index entry in this checkout, so this file is the spec.

## 1. Hypothesis
Among top-500 US stocks, bad-news 8-Ks accepted after the close on a Friday (or on the eve of a
market holiday) that are followed by a negative first session drift **further down** over the
next 15 sessions than equally negative bad-news 8-Ks released Mon–Thu during market hours: the
difference in 15-session CAR is negative with clustered |t| ≥ 2.0. Expected size if Niessner
(2015) is right: about −1% to −2% over 15 sessions. Segal & Segal (2016) predict about 0.

## 2. Causal mechanism: who pays us, and why
- **Story (limited attention, strategic timing).** Managers release bad news when attention is
  lowest. DellaVigna & Pollet (2009) find Friday earnings get a ~15% weaker immediate response and
  ~70% more drift. Niessner (2015, "Strategic Disclosure Timing and Insider Trading") finds negative
  8-Ks filed Friday evening are underpriced for about 3 weeks, and that insiders sell before the
  price fully adjusts.
- **Other side:** investors who aren't watching on Friday night and over the weekend, and keep
  holding into the drift.
- **Why it might not exist (the test):** Segal & Segal (2016, "Are managers strategic in
  reporting non-earnings news? Evidence on timing and news type") find that managers do time bad
  news, but the market isn't fooled. Since 2016, machine-read EDGAR feeds have made Friday-night
  8-Ks visible within seconds. Either way the long-only use is avoidance, not a short.
- **No post-outcome conditioning:** the "negative" label uses only the first full session after
  acceptance. The CAR window starts after that session closes.

## 3. Berkin-Swedroe criteria (each: evidence + source)
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Niessner (2015) 1994–2012 8-Ks; DellaVigna-Pollet (2009) 1984–2006 earnings. Not shown post-2016. |
| Pervasive | US only; mostly small-cap evidence. Our test is top-500 only (harder). |
| Robust | Unknown; Segal-Segal (2016) disagrees on the price effect. |
| Investable | Long-only use = skip/exit a name for 15 sessions; few events per year in a 50-name sleeve. |
| Intuitive | Limited attention plus insider incentives (§2). |

## 4. Exact spec (frozen)
- **Window:** acceptance in 2016-01-01 → 2022-12-31 (DEV). No price after 2022-12-30 is used.
  Code refuses later events or panels (`HoldoutViolation`). A CAR that would need a session after
  the DEV end is dropped for that horizon.
- **Universe:** issuers in the top-500 universe CIK map (`stock_inputs_dev.pkl` cik_map plus
  `edgar.cik_history` predecessors), mapped to the universe instrument alive at the filing date.
  The instrument must be **in the point-in-time top-500 universe on the classification session**.
- **Filings:** form `8-K` (not 8-K/A). Items come from the submissions JSON `items` field (e.g.
  "5.02,9.01"), parsed as a set of `N.NN` codes. **Drop any filing with Item 2.02.**
  **Bad-news items:** 1.02 (termination of a material agreement), 2.05 (exit costs), 2.06
  (impairment), 4.01 (auditor change), 4.02 (non-reliance), and 5.02 **departure only**. A 5.02
  counts only if its Item 5.02 section (primary document text, `item_section`, with the item's
  heading stripped) has a sentence with a departure verb: resign(ed/s/ation), retire(d/s/ment),
  step(ped) down, will leave/depart, departed, terminated (his/her) employment, was terminated,
  or "not to stand for re-election". A 5.02 that only appoints people or changes pay is not bad
  news. A filing must have ≥ 1 bad-news item to be an event.
- **Acceptance time:** `ACCEPTANCE-DATETIME` from the submission's SEC header (Eastern local time,
  to the second, first 8 KB of the full submission `.txt`). If the header can't be fetched or
  parsed, use the submissions JSON `acceptanceDateTime` (UTC → America/New_York, DST-aware).
  Report how often the fallback was used.
- **Exchange calendar:** NYSE full-day holidays by rule (New Year's Day with the Friday-before /
  Monday-after observance, MLK Day, Presidents' Day, Good Friday, Memorial Day, Juneteenth from
  2022, Independence Day, Labor Day, Thanksgiving, Christmas, with weekend observance) plus the
  special closure on 2018-12-05. It's checked in tests against the SPY session index for
  2016–2022. Possible early-close days (July 3, the day after Thanksgiving, December 24) are
  flagged.
- **Groups (by acceptance time t on Eastern date D):**
  - **Dump (treatment):** t ≥ 16:00:00 and either D is a Friday, or D is a session whose next
    weekday is an exchange holiday (eve of a holiday).
  - **Weekday control:** D is Mon–Thu, a session, not a possible early-close day, and
    09:30:00 ≤ t < 16:00:00.
  - Anything else (pre-market, Mon–Thu evenings, early-close days) is in neither group.
- **Classification session** = the harness entry session: the first session whose 09:30 open is
  ≥ 30 minutes after t (`backtest.events.entry_sessions`). For dumps that is the next session
  (Monday or the post-holiday session); for controls it is D+1.
  **Reaction** = stock open→close return minus SPY open→close return on that session (adjusted
  bars). **Negative event:** reaction < −1%.
- **De-duplication:** one event per (issuer, classification session), the earliest acceptance.
  Bad-news items of same-day duplicates are pooled.
- **Outcome:** **CAR(+1..+15)** = Σ of daily abnormal returns over the 15 sessions *after* the
  classification session (close-to-close, so it starts at the classification close), versus
  the size-matched ETF (harness rule: $-volume rank ≤ 500 SPY, ≤ 1500 IJH, else IWM). Net of 10 bps
  round trip. If the stock stops trading, abnormal returns are 0 after its last bar. Data filter
  (harness): prior-session raw close ≥ $1, ≥ 20 sessions of history.
- **Primary statistic:** difference in mean net CAR(+1..+15), dump-negative minus
  weekday-negative. Its t-stat is OLS of CAR on [1, dump dummy], CR1 standard errors clustered
  by the classification session's calendar month, with a G/(G−1) correction.
- **Free parameters (3), all fixed by the task spec / literature:**

| Parameter | Value | Source |
|---|---|---|
| Negative threshold | reaction < −1% vs SPY | task spec (Niessner uses a negative-return split) |
| CAR window | 15 sessions after classification | Niessner "about 3 weeks" |
| After-hours cutoff | 16:00:00 ET | NYSE close |

- Costs: 10 bps round trip on CARs. The difference statistic is cost-neutral.
- Code path: `data/events.py` (`friday_8k` helpers), `backtest/events.py` (clustered difference,
  shifted CAR), `scripts/explore_friday_8k.py`.

## 5. Plateau test
Not run (exploration; one run only). Descriptive extra horizons +1..+5 and +1..+10, and the
non-negative events of both groups, are reported but are not tests.

## 6. Primary metric
Dump-negative minus weekday-negative mean net CAR(+1..+15) vs the size ETF, with its clustered t.
Also reported: each group's CAR vs 0 (clustered t) vs SPY and vs the size ETF; counts by year and
by item; the share of negative reactions in each group.

## 7. Pass bars (all must hold; decided now)
- Dump-negative mean CAR(+1..+15) < weekday-negative mean, **and** the difference's clustered
  t ≤ −2.0.
- Dump-negative mean CAR(+1..+15) < 0 itself.
- At least 30 dump-negative events (otherwise **inconclusive**).
- If the pass bars hold, the result only earns a separate CONFIRMATION pre-registration (a
  forward/paper log or the holdout as a final candidate). Exploration results are never deployed.

**Secondary (descriptive, no bar):** B1 holds SPY, so a veto is not applicable to B1. For A1
`quality_core` (registered spec: top-500, 50 names, buffer 50/100, 10% cap, 5 bps), report what the
sleeve would have gained by **selling a held name at the classification-session close and holding
SPY instead for 15 sessions**: for every dump-negative event on a name with A1 weight w > 0 (last
month-end decision before the classification session), gain ≈ −w × CAR(+1..+15 vs SPY) −
w × 10 bps. Totals per year (percentage points of sleeve return), and the count of events touched.

## 8. Data windows
- **DEV only**, 2016-01-01 → 2022-12-31. No PRE_DEV (Alpaca has no pre-2016 bars). No holdout.

## 9. Track
**Exploration.** Labeled exploratory, never deployable directly.

## 10. Trial accounting
One registry row with `kind="exploration"` (`EFRI8K_dump_vs_weekday`, the primary statistic and
the group CARs in notes). The A1 overlay is descriptive and computed from the registered A1
weights (no new backtest), so it is noted in the same row and not logged separately. Nothing
else is varied, and nothing will be changed after the results are seen.

Sources: Niessner, M. (2015), "Strategic Disclosure Timing and Insider Trading", working paper
(Yale/AQR). Segal, B. & Segal, D. (2016), "Are managers strategic in reporting non-earnings news?
Evidence on timing and news type", *Review of Accounting Studies* 21(4). DellaVigna, S. & Pollet,
J. (2009), "Investor Inattention and Friday Earnings Announcements", *Journal of Finance* 64(2).
