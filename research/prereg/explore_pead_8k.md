# Pre-registration: E-PEAD8K `pead_8k` (EXPLORATION track)

Copy of `research/prereg/TEMPLATE.md`, filled in and **committed before the first run**. Nothing
below may change after a result is seen. Amendments are allowed only before any result, must be
dated, and may only make the bars stricter.

Registered: 2026-10-31, before any results. Results seen so far for this idea: **none for this
spec**. Related, already seen: the old month-end SUE signal (quarterly net income keyed to the
10-Q/10-K *filing* date, weeks after the announcement) was one input of A3/E1 and had a near-zero
IC (RESEARCH.md → Strategy library, E1). That signal was stale by construction; this study re-times
it to the announcement. The only thing looked at for this file is a filing count (no prices): the
1,145 top-500 issuer CIKs (with predecessors) filed 26,149 8-Ks carrying Item 2.02 in 2016–2022
(submissions JSON). Source idea: RESEARCH.md → Stock-selection signals, shortlist item 5 ("SUE …
keyed to the 8-K Item 2.02 date … plus the 3-day announcement return") and the PEAD debate link.

## 1. Hypothesis
Among point-in-time top-500 US stocks, names in the top quintile of the 3-day earnings-announcement
return (EAR) earn a positive abnormal return vs SPY over the following 60 sessions [d0+2, d0+61]
after 10 bps, with month-clustered t ≥ 2.0. Expected size if PEAD survives on large caps
(2025 papers): about +0.5% to +1.5% per 60 sessions; if Martineau (2022) is right: about 0.

## 2. Causal mechanism: who pays us, and why
- **Story (underreaction / limited attention).** Investors anchor on old earnings and update slowly
  to the news in an announcement (Bernard & Thomas 1989/1990; Chan, Jegadeesh & Lakonishok 1996 for
  the announcement-return version). The drift is concentrated where attention and arbitrage capital
  are scarce.
- **Other side:** slow-updating investors and those who sell winners early (disposition effect,
  Frazzini 2006) who keep holding/selling against the news.
- **Why it might be gone (the test):** Martineau (2022, "Rest in Peace Post-Earnings Announcement
  Drift", *Critical Finance Review*) finds that since about 2006 prices fully absorb earnings news on
  the announcement day for large caps (algorithmic trading, cheaper arbitrage). Two 2025 papers
  dispute this (RESEARCH.md → Stock-selection signals → PEAD debate). Large caps are the hardest case.
- **No post-outcome conditioning:** EAR uses returns through d0+1's close; SUE uses EPS known (in
  the press release) by d0; the CAR window starts at d0+1's close.

## 3. Berkin-Swedroe criteria (each: evidence + source)
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Bernard-Thomas (1989) 1974–86; Chan-Jegadeesh-Lakonishok (1996) 1977–93; decayed after ~2006 for large caps (Martineau 2022). |
| Pervasive | Documented in most developed markets (Hung, Li & Wang 2015); stronger in small caps. |
| Robust | SUE and EAR versions both work historically; CJL (1996) find EAR adds to SUE. |
| Investable | 60-session holds, ~4 events/name/year; turnover ≈ 4× a year per sleeve; speed limit OK at 10 bps if the gross edge is ≥ ~1%/quarter. |
| Intuitive | Underreaction to news (§2). |

## 4. Exact spec (frozen)
- **Window:** acceptance in 2016-01-01 → 2022-12-31 (DEV). No price after 2022-12-30 is used.
  Code refuses later events or panels (`HoldoutViolation`). An event whose window needs a session
  after the DEV end is dropped from that statistic (late-2022 events have no CAR).
- **Universe:** issuers in the top-500 universe CIK map (`stock_inputs_dev.pkl` cik_map plus
  `edgar.cik_history` predecessors), mapped to the universe instrument alive at the filing date.
  The instrument must be **in the point-in-time top-500 universe on d0**.
- **Events:** form `8-K` (not 8-K/A) whose submissions-JSON `items` contain **Item 2.02**.
  To save requests, the SEC header is only fetched for 8-Ks whose issuer instrument is in the
  top-500 universe on some session within ±7 calendar days of the JSON acceptance date (the final
  universe test on d0 is applied afterwards, so this pre-filter cannot change which events count).
- **Acceptance time:** `ACCEPTANCE-DATETIME` from the submission's SEC header (Eastern, to the
  second; first 8 KB of the full submission `.txt`). If the header can't be fetched or parsed, use
  the submissions JSON `acceptanceDateTime` (UTC → America/New_York). Report the fallback count and
  header-vs-JSON disagreements > 1 s.
- **Announcement day d0:** if accepted on a session day strictly **before 09:30:00 ET**, d0 = that
  session; otherwise (during market hours, after the close, or on a weekend/holiday) d0 = the next
  session. Sessions are the SPY session index (checked against the NYSE rule calendar).
- **De-duplication:** one event per (issuer, d0) — the earliest acceptance. Then, per issuer in
  time order, an event whose d0 is < 30 calendar days after the previously kept event's d0 is
  dropped (pre-announcements / amended results; keeps the first). Counts of drops are reported.
- **Signal (i) EAR** = Π_{s=d0−1}^{d0+1}(1 + r_stock,s) − Π(1 + r_SPY,s), close-to-close adjusted
  returns from close(d0−2) to close(d0+1). Known at the close of d0+1. Data filter (harness):
  prior raw close ≥ $1 and ≥ 20 sessions of bars before d0−1; all four closes must exist.
- **Signal (ii) SUE** = (EPS_q − EPS_{q−4}) / std(the previous 8 seasonal changes EPS_j − EPS_{j−4},
  j < q; ≥ 6 required, ddof 1), EPS = XBRL quarterly **diluted EPS** (`us-gaap:EarningsPerShareDiluted`,
  USD/shares, 10-Q/10-K family). **Matching filing:** the earliest 10-Q/10-K (amendments excluded:
  originals only) of the issuer with `filed` in [d(accept), d(accept) + 75 days] whose fiscal period
  end is within 0–120 days before the acceptance date. EPS_q = that filing's 3-month value for its
  period end (for a 10-K: FY − the 9-month YTD value known before the 8-K, if no 3-month fact).
  **Dated at the 8-K** (the number is public in the press release). All history (EPS_{q−4} and the 8
  earlier changes) uses only facts filed **before** the 8-K acceptance date, so the only value taken
  from a later document is EPS_q itself. ⚠️ Mild **look-ahead-of-format** risk: the XBRL value can
  differ from the press-release figure (rare restatement between release and 10-Q, or GAAP vs the
  release's headline), and requiring a matching 10-Q/10-K within 75 days conditions on the filing
  existing (a firm that never files is dropped). EAR has none of this, so EAR is the **primary**
  signal and every SUE result is also shown next to the EAR result on the same events.
- **Quintiles:** within each calendar quarter of d0, events are sorted into EAR quintiles (and,
  separately, SUE quintiles among events with a SUE) using that quarter's breakpoints.
  Descriptive extra: prior-quarter breakpoints (the point-in-time version used by the portfolio).
- **(a) Event-time outcome:** **CAR[d0+2, d0+61]** = Σ of the 60 daily abnormal returns
  (stock − SPY, close-to-close) from close(d0+1) to close(d0+61), net of 10 bps round trip. After a
  stock's last bar its abnormal return is 0 (harness rule). t-stats: CR1 clustered by the calendar
  month of d0 with a G/(G−1) correction (`backtest.events.clustered_t`); top − bottom via
  `clustered_diff_t`. Tables: by quintile (all years) and by quintile × year.
- **(b) Calendar-time portfolio:** long-only, equal weight. A name enters when its event's EAR is ≥
  the **previous calendar quarter's** top-quintile breakpoint (80th percentile of that quarter's
  event EARs; point in time) and it was in the universe on d0: decision at the close of d0+1, fill at
  the open of d0+2; it is held for 60 sessions (exit decision at the close of d0+61). Targets are
  updated daily (equal weight over held names, rebalance band 0.2%; cash when nothing is held).
  Costs 5 bps (base) and 10 bps (stress) per trade, delisting haircut as the strategy library.
  Benchmarks over exactly the same dates: SPY buy-and-hold and the monthly equal-weight top-500
  universe (`ew_universe_v2`, same costs). Reported: Sharpe, CAGR, max DD, monthly calendar-time
  excess returns vs SPY and vs EW with their t, alpha/beta, turnover, per-year table, PSR of
  daily excess vs SPY. The same portfolio is built for SUE (descriptive).
- **IC:** month-end score = EAR (resp. SUE) of the name's latest event with d0+1 ≤ decision date and
  decision date ≤ d0+61 (else NaN); `validation.cross_sectional_ic` (next-open entry), lag-1 mean
  and t, over the point-in-time universe.
- **Free parameters (3), all fixed by the task spec / literature:**

| Parameter | Value | Source |
|---|---|---|
| EAR window | [d0−1, d0+1] | Chan-Jegadeesh-Lakonishok (1996); Brandt et al. (2008) |
| Drift window | 60 sessions [d0+2, d0+61] | Bernard-Thomas (1989), one quarter |
| SUE scaling | std of 8 prior seasonal changes (≥ 6) | Novy-Marx (2015) / our shortlist |

- Costs: 10 bps round trip on CARs; portfolio 5 bps base, 10 bps stress.
- Code path: `data/events.py` (`earnings_8k` helpers), `strategies/explore_pead.py`,
  `scripts/explore_pead_8k.py`.

## 5. Plateau test
Not run (exploration; one run only).

## 6. Primary metric
Top-EAR-quintile mean net CAR[d0+2, d0+61] vs SPY with its month-clustered t.

## 7. Pass bars (decided now)
- **EAR (primary):** top-quintile mean net CAR > 0 **and** clustered t ≥ 2.0. ≥ 500 top-quintile
  events with a CAR, else inconclusive.
- **SUE (secondary, look-ahead-of-format caveat):** the same bar on SUE quintiles.
- **Promising** = EAR bar holds **and** the EAR calendar-time portfolio has a positive mean daily
  excess over SPY at 10 bps. EAR bar alone = "partial". Otherwise **not promising**. Passing only
  earns a separate CONFIRMATION pre-registration; exploration results are never deployed.
- Descriptive (no bar): top − bottom spread and its t, bottom quintile (a long-only bot can only
  avoid it), per-year tables, IC.

## 8. Data windows
- **DEV only**, 2016-01-01 → 2022-12-31. No PRE_DEV (Alpaca has no pre-2016 bars). No holdout.

## 9. Track
**Exploration.** Labeled exploratory, never deployable directly.

## 10. Trial accounting
Four registry rows: `EPEAD8K_ear_top_q` (`exploration`, 5 bps portfolio returns saved, event-time
results in notes), `EPEAD8K_ear_top_q` at 10 bps (`stress`), `EPEAD8K_sue_top_q` (`exploration`,
5 bps) and its 10 bps `stress` row. Nothing else is varied; nothing will be changed after results.

Sources: Bernard, V. & Thomas, J. (1989), "Post-Earnings-Announcement Drift: Delayed Price Response
or Risk Premium?", *JAR* 27. Chan, L., Jegadeesh, N. & Lakonishok, J. (1996), "Momentum
Strategies", *JF* 51(5). Martineau, C. (2022), "Rest in Peace Post-Earnings Announcement Drift",
*Critical Finance Review* 11(3–4). Novy-Marx, R. (2015), "Fundamentally, Momentum is Fundamental
Momentum", NBER w20984. PEAD debate summary: UCLA Anderson Review (link in RESEARCH.md).

## Amendment 2026-10-31 (before any result; no prices or returns seen)
Implementation check on three issuers' SUE values (EDGAR only, no prices) showed that pre-8-K EPS facts are on
the **pre-split** per-share basis while the matching filing is post-split (AAPL 4:1, Aug 2020: SUE −5.6 that
should be ≈ −0.3). Fix, applied to the SUE definition above: when the most recent period reported both before
the 8-K and as a comparative in the matching filing differs by a ratio outside 1 ± 0.2 (same sign), all
pre-8-K EPS values are divided by that ratio (`data.events.split_factor`). Ordinary small restatements are
ignored, so the "history only from facts filed before the 8-K" rule is otherwise unchanged. The split ratio
is the one fact taken from the matching filing besides EPS_q (also printed in the press release's
year-ago column). Nothing else changes.
