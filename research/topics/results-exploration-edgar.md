# Results: EDGAR event studies (E-13D, E-VETO, E-PEAD8K, E-FRI8K)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** C / FAIL (also CL-1 SEC comment letters, 2026-11-03: ❌ → [sec-comment-letters](sec-comment-letters.md))
> **Related slots:** none
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → EDGAR event studies, E-PEAD8K, E-FRI8K.

### EDGAR event studies E-13D and E-VETO (EXPLORATION, DEV only, run 2026-10-31)

Spec fixed before any result: `research/prereg/explore_events.md` (committed first). Code:
`data/events.py`, `backtest/events.py`, `scripts/build_events.py`, `scripts/explore_events.py`.
Entry is the first 09:30 open at least 30 minutes after EDGAR acceptance. CAR_h is the sum of
daily abnormal returns over sessions 1…h (day 1 = open→close). All CARs below are **net of 10
bps round trip**. t-stats are clustered by event month. Size-matched ETF by $-volume rank among
all Alpaca names (≤500 SPY, ≤1500 IJH, else IWM). No price or event after 2022-12-31 was used.
**Registry: 6 new `exploration` rows** (3 E-13D, 1 red-flag event study, 2 A1 runs).

**Event counts (accepted 2016–2022):** 9,021 initial SC 13Ds parsed, 2,504 activist by the Item 4
filter. Of the activist 13Ds, 47.6% had a filer with a prior 13G and 37.6% were repeat activists.
Red flags for the ~1,150 top-500 issuers: 287 CFO exits without a named successor, 201 NT 10-K/10-Q,
85 going-concern 10-Ks (from 450 full-text hits), 11 auditor resignations, and 120 IPO lockups.
By year, initial 13Ds (activist / other) ran 2016 376/1034, 2017 361/975, 2018 347/942, 2019 333/784,
2020 356/792, 2021 395/1163, 2022 336/827. Ticker mapping: 64% of 13D subjects mapped to an
Alpaca instrument (Forms 3/4/5 tickers 4,944, universe 454, SEC map 357, unmapped 3,266, mostly
funds, SPACs, OTC and foreign issuers); 3,771 kept after the $1 / 20-session filter and dedupe.

**E-13D, net CAR vs the size-matched ETF (mean / clustered t / n):**

| Set | 5d | 20d | 60d (primary) | 120d | 250d | Years CAR60 > 0 |
|---|---|---|---|---|---|---|
| **Broader, 13G filers excluded (primary)** | +0.6% / 1.59 / 650 | +1.7% / 1.95 | **+2.25% / 1.57 / 634** | +3.8% / 1.65 | +7.1% / 1.92 | 5/7 |
| Universe (top-500) | −1.0% / −0.59 / 22 | −6.4% / −1.96 | −3.5% / −1.09 | +4.4% / 0.63 | +4.0% / 0.50 | 4/7 |
| Broader, repeat activist | +1.5% / 2.28 / 191 | +2.2% / 1.49 | +1.1% / 0.58 | +4.9% / 2.19 | +5.6% / 1.32 | 4/7 |
| Broader, first-time activist | +0.3% / 0.58 / 459 | +1.5% / 1.25 | +2.8% / 1.40 | +3.4% / 1.10 | +7.8% / 1.49 | 4/7 |
| *Sensitivity: no 13G exclusion* | +1.0% / 3.16 / 1,410 | +1.9% / 3.21 | +2.4% / 2.61 / 1,368 | +2.8% / 1.93 | +5.0% / 2.12 | 5/7 |
| *Reference: non-activist SC 13D* | | | −0.1% (vs SPY) | −3.3% (vs SPY) | −7.0% (vs SPY) | |

Versus SPY, the primary set's CAR60 is +1.8% (t 1.16). Per year, the primary set's CAR60 was 2016
+2.9%, 2017 −3.3%, 2018 +10.1%, 2019 +1.4%, 2020 +6.6%, 2021 +0.7%, 2022 −3.2%. Winsorizing at 1/99
still gives +2.0%, so outliers don't drive it. A hand recomputation of one event (SFLY, accepted
Fri 19:22, entered Mon open) matches the harness exactly.

- **Verdict E-13D: not promising under the pre-registered rule.** The primary t is 1.57, short of
  2.0, though the other two conditions held (CAR20 and CAR60 > 0; 5/7 years positive).
- **The 13G exclusion is the likely culprit.** It removes about half the activist events,
  including many real activists (Legion, Ancora, Pershing Square, B. Riley, Saba file 13Gs on other
  names). Without it, drift is +2.4% at 60d with t = 2.6 and positive at every horizon. That's a
  sensitivity row, not the test, and it was chosen with DEV in view, so it **can't be promoted on
  this evidence.** A confirmation would need new data. Alpaca has no pre-2016 bars, so the options
  are the holdout (one look, only as a final candidate) or a forward/paper log.
- **Universe names (22 events) show no drift.** The edge, if any, is a small/micro-cap effect (536
  of 650 primary events are benchmarked to IWM). That's costlier and less liquid to trade than the
  10 bps assumed.
- **Filter precision is low.** A 20-event spot check found about 7 clear activist campaigns. Most
  of the rest are PE/VC sponsors with board-nomination rights after an IPO, which matched on
  "nominate" or "discussions".
- **2024 rule change** (13D deadline 10 → 5 business days, from Feb 2024): it's inside the locked
  holdout, so it can't be tested here. Future test: the same harness on 2024+ filings, forward only.

**E-VETO (A1 `quality_core` with vs without a 60-day red-flag veto):**

| Run | CAGR | Sharpe | Vol | Max DD | Alpha | Turnover | PSR |
|---|---|---|---|---|---|---|---|
| A1 baseline (reproduces the registered A1) | 11.16% | 0.590 | 22.1% | −38.8% | −0.8% | 2.01 | 0.934 |
| A1 + red-flag veto | 10.71% | 0.572 | 22.1% | −38.8% | −1.2% | 2.10 | 0.928 |
| SPY, same window | 11.6% | 0.683 | | −33.8% | | | |

Per year (baseline / veto): 2016 +4.2/+4.3, 2017 +23.8/+23.2, 2018 +4.2/+4.1, 2019 +31.1/+29.3,
2020 +22.1/+21.1, 2021 +24.2/+24.6, 2022 −23.6/−23.9. The veto masked 9,255 universe-days and hit
46 baseline holdings at decisions. Through the buffer, that changed 332 (decision, name) holdings.

Red-flag event study, top-500 names, net CAR vs size ETF (mean / t / n):

| Flag | 5d | 20d | 60d | 120d | 250d |
|---|---|---|---|---|---|
| **Pooled** (excl. lockups) | −0.8% / −1.79 / 458 | −0.1% / −0.10 | **+0.9% / 0.51 / 447** | +3.9% / 1.32 | +7.6% / 1.44 |
| CFO exit, no successor | −0.3% / −0.92 / 270 | +0.3% | +1.9% / 1.39 | +3.1% | +7.0% |
| NT 10-K / 10-Q | −1.3% / −1.17 / 131 | +0.2% | +0.1% | +2.8% | −2.4% |
| Going concern 10-K | −2.1% / −1.67 / 48 | −3.2% | −1.7% | +13.1% | +29.6% |
| Auditor resignation | −3.4% / −2.41 / 9 | +0.5% | −3.7% | −10.0% | +46.6% |
| Lockup (from expiry − 30d) | −1.0% / −1.32 / 120 | −4.4% / −2.12 | +1.7% | +12.7% / 2.31 | +23.2% / 2.73 |

- **Verdict E-VETO: not promising.** Sharpe fell by 0.018, where the bar was a gain of at least
  0.02. Drawdown was unchanged, and pooled flag CAR60 is positive (+0.9%), not negative. With 46
  holdings touched it's conclusive, not "too rare".
- On large caps, red flags carry a small negative **1–5 day** reaction after the next open, then
  nothing: the market prices them fast. Going-concern and auditor-resignation names even rebound
  over 120–250 days (tiny n, bankrupt-name survivorship: no haircut).
- Lockups show the textbook pre-expiry weakness (−4.4% over the 20 sessions from expiry − 30d,
  t = −2.1) and then a strong recovery. A veto would have to be short-dated (about 30 days) to
  help, which is a new hypothesis, not tested.
- **Don't build a red-flag veto into A1.** Revisit only with a pre-registered short-window version
  that includes lockups only.

**Limitations:** the 13D activist filter is keyword-based (about 35% precision on a spot check).
The 13G-filer flag can't tell filer from subject in index rows: issuer CIKs are assumed to be
subjects. 36% of 13D subjects are unmapped. The CFO heuristic gave about 11/16 true positives on a
spot check (misses: "as previously announced" repeats, successor named in another 8-K). The
going-concern search depends on EDGAR full-text search recall and keeps one document per filing.
Abnormal returns are 0 after a delisting (no bankruptcy haircut; an opt-in `delist_haircut=` exists since 2026-11-18, off for these logged rows), and CARs assume 10 bps, which is
optimistic for micro-caps. Today's universe CIK map was used for issuers.

### E-PEAD8K: post-earnings drift keyed to the 8-K Item 2.02 (EXPLORATION, DEV only, run 2026-10-31): ❌ not promising

Spec fixed before any result: `research/prereg/explore_pead_8k.md` (committed first, plus one dated
amendment before any result: pre-8-K EPS is put on the post-split basis). Code: `data/events.py`
(`earnings_8k`, `announcement_sessions`, `sue_at_announcement`), `strategies/explore_pead.py`
(`PeadTopQuintile`, `ear_table`, `drift_cars`), `scripts/explore_pead_8k.py`. **Question:** our old SUE was
keyed to the 10-Q/10-K filing date, weeks after the news. Timed properly to the announcement, is there
still drift on large caps (Martineau 2022: gone since ~2006), or did the 2025 papers find it again?
**Registry: 4 new rows** (`EPEAD8K_ear_top_q` and `EPEAD8K_sue_top_q`, `exploration` at 5 bps plus a 10 bps
`stress` row each, daily returns saved). The registry now holds 324 trials (DSR N).

**Setup:** every 8-K (not /A) with Item 2.02 of the 1,145 top-500 issuer CIKs, 2016–2022. Times come from
the SEC header ACCEPTANCE-DATETIME for all 13,768 candidate filings: no JSON fallback was needed, and the
header and the submissions-JSON time never differed by more than 1 s. d0 = the acceptance session if accepted
before 09:30 ET, else the next session (NYSE rule calendar = all 1,762 SPY sessions). Timing: 6,747
pre-open, 6,170 after the close, and only 602 during market hours. The name must be in the point-in-time
top-500 on d0. One event per issuer and d0, and later 2.02s within 30 days were dropped. **EAR** =
stock − SPY buy-and-hold return over d0−1..d0+1. **SUE** = (EPS_q − EPS_q−4) / std of the 8 prior seasonal
changes (≥ 6), using XBRL diluted EPS. EPS_q comes from the matching 10-Q/10-K (filed ≤ 75 days after the 8-K)
but is **dated at the 8-K**. All history uses only facts filed before the 8-K. **CAR** = Σ(stock − SPY) over
[d0+2, d0+61], i.e. close(d0+1) → close(d0+61), net of 10 bps, clustered by month.

**Counts:** 13,951 instrument-mapped events, 13,519 in the universe on d0, 13,395 unique (issuer, d0), and
12,674 after the 30-day rule. 12,671 have an EAR (10,769 also have a SUE). 12,215 have a full 60-session CAR
(456 late-2022 events need 2023 prices and are dropped). Events with a CAR by year: 2016 1,394 · 2017 1,874 ·
2018 1,869 · 2019 1,894 · 2020 1,907 · 2021 1,892 · 2022 1,385.

**(a) Event-time CAR[d0+2, d0+61] vs SPY, net 10 bps (mean / clustered t / n), quintiles within calendar quarter:**

| Quintile | EAR (all events) | SUE | EAR, SUE events only |
|---|---|---|---|
| Q1 (worst) | −0.24% / −0.29 / 2,433 | −0.16% / −0.35 / 2,063 | +0.18% / +0.34 |
| Q2 | −0.33% / −1.02 | −0.38% / −1.01 | +0.14% / +0.46 |
| Q3 | −0.10% / −0.34 | −0.07% / −0.20 | −0.10% / −0.30 |
| Q4 | +0.01% / +0.03 | +0.36% / +1.12 | +0.05% / +0.16 |
| **Q5 (best)** | **−0.10% / −0.14 / 2,454** | **+0.79% / +1.82 / 2,086** | +0.31% / +0.67 |
| Q5 − Q1 | +0.14% / +0.23 | +0.95% / +1.63 | +0.13% / +0.25 |

With the portfolio's point-in-time rule (prior-quarter 80th-percentile breakpoint), the EAR top group gets
−0.18% (t −0.24, n 2,467). Top-quintile net CAR by year, EAR / SUE: 2016 +0.0% / −0.0%, 2017 +1.3% / +0.9%,
2018 −0.1% / −0.1%, 2019 −0.8% / −0.0%, 2020 +5.8% / +2.2%, 2021 −4.9% / +0.2%, 2022 −2.6% / +2.8%. Under EAR,
Q1 and Q5 move together (2020 +5.4% / +5.8%, 2021 −4.4% / −4.9%). The extremes are high-volatility names, not
news direction.

**(b) Calendar-time top-quintile portfolio** (enter at d0+2's open, hold 60 sessions, EW, about 80–90
names; from 2016-04 so SPY and the EW universe cover the same dates):

| | Sharpe | CAGR | Max DD | β | Monthly excess vs SPY (t) | vs EW universe (t) | PSR excess | Turnover |
|---|---|---|---|---|---|---|---|---|
| EAR @ 5 bps | 0.44 | 7.8% | −39% | 1.15 | −0.24%/mo (−1.04) | −0.20%/mo (−1.42) | 0.23 | 11.5×/yr |
| EAR @ 10 bps | 0.42 | 7.2% | −39% | 1.15 | −0.29%/mo (−1.23) | −0.25%/mo (−1.70) | 0.18 | |
| SUE @ 5 bps | 0.71 | 13.2% | −37% | 1.06 | +0.15%/mo (+0.78) | +0.19%/mo (+1.01) | 0.77 | 13.5×/yr |
| SUE @ 10 bps | 0.67 | 12.5% | −37% | 1.06 | +0.10%/mo (+0.50) | +0.14%/mo (+0.74) | 0.68 | |
| SPY / EW universe | 0.68 / 0.61 | 11.7% / 10.9% | | | | | | |

Year excess vs SPY at 5 bps, EAR: −6.2, +2.8, −3.8, −2.9, +16.8, −14.1, −11.8 pp (2016…2022). SUE: −6.5,
+0.7, +0.4, −0.3, +4.4, +7.9, +4.3 pp.

**Monthly IC, lag 1** (latest event score within 60 sessions, next-open entry): EAR +0.003 (t +0.35),
SUE +0.008 (t +0.71), over 79 months. The SUE IC was positive only in 2017 (+0.049) and 2022 (+0.033).

- **Verdict: not promising (FAIL under both pre-registered bars).** EAR, the clean primary signal, shows
  **no drift at all** on top-500 names: the top quintile earns −0.1% over 60 sessions (t −0.1), and its
  calendar-time portfolio lags SPY and the EW universe. This matches Martineau (2022): for large caps the
  market prices the announcement within d0..d0+1.
- **SUE has the classic monotone pattern.** Q1 −0.2% to Q5 +0.8% per 60 sessions, Q5 − Q1 +0.95% (t 1.6).
  The top quintile has t 1.82, short of 2.0, and comes with the look-ahead-of-format caveat. Its portfolio
  beats SPY in 4 of 7 years, by about +1.2%/yr at 10 bps (t 0.5). PSR excess is 0.68–0.77, below the 0.80
  confirmation bar. This is the most PEAD-like result we have, but it's not significant. It's consistent with
  the 2025 papers' "small, earnings-surprise-based drift survives". It's not consistent with an
  announcement-return drift.
- **For the bot:** don't add an EAR or 8-K-timed SUE sleeve. Re-timing SUE to the 8-K improves it versus the
  stale 10-Q version (IC ≈ 0 in E1). The improvement is too small and noisy to promote on DEV. A SUE
  confirmation would need a new pre-registration on fresh data (the forward paper log), with the press-release
  EPS taken from the 8-K exhibit text to remove the format caveat.

**Limitations:** (1) SUE takes EPS_q from the 10-Q/10-K XBRL. It's dated at the 8-K, but it can differ from the
press-release figure, and it requires a periodic filing within 75 days (look-ahead of format; EAR has none).
Split detection also uses the matching filing's comparative column. (2) GAAP diluted EPS, not analyst-consensus
surprise (no I/B/E/S). Literature SUE-vs-consensus drift is stronger. (3) Q4 = FY − 9M YTD when no 3-month
fact exists. (4) Today's universe CIK map, the same as the earlier event studies. (5) The CAR benchmark is SPY,
not size/characteristic-matched, so the EAR extremes carry high-beta exposure (β 1.15 portfolio). (6) 7 years,
81 months: a +1%/yr edge can't be detected (RESEARCH.md → Stock-selection signals). (7) Run history: the first
study run crashed before any return (empty EPS history, fixed in `quarterly_eps`). The second crashed in the
portfolio per-year table after printing the event-time tables (a reporting bug). The identical, deterministic
spec was then re-run once; the event-time output was byte-identical and the 4 rows were logged then. Nothing
was changed between runs except those two crash fixes.

### E-FRI8K: bad-news 8-Ks dumped Friday night / holiday eve (EXPLORATION, DEV only, run 2026-10-31): ❌ not promising

Spec fixed before any result: `research/prereg/explore_friday_8k.md` (committed first). Code:
`data/events.py` (`bad_8k`), `backtest/events.py` (`window_cars`, `clustered_diff_t`),
`scripts/explore_friday_8k.py`. **Question:** do bad-news 8-Ks released after the close on a Friday
or a holiday eve drift further down than the same news released Mon–Thu during market hours
(Niessner 2015: underpriced for about 3 weeks), or is the market not fooled (Segal & Segal 2016)?
**Registry: 1 new `exploration` row** (`EFRI8K_dump_vs_weekday`).

**Setup:** top-500 issuers' 8-Ks from 2016–2022 with ≥ 1 of 1.02, 2.05, 2.06, 4.01, 4.02, or 5.02
(departures only, by text), and no 2.02. Times come from the SEC header ACCEPTANCE-DATETIME,
fetched for all 8,323 such 8-Ks. The header agreed with the submissions-JSON time to within 1
second on every one, and no fallback was needed. *Dump* = ≥ 16:00 ET on a Friday or holiday eve.
*Weekday control* = Mon–Thu 09:30–16:00, early-close days excluded. The NYSE rule calendar matched
all 1,762 SPY sessions. The classification session is the next session (Monday for a dump). An
event is *negative* if that session's open→close return minus SPY's is below −1%. The outcome,
CAR(+1..+15), is measured after that session closes, vs the size ETF and net of 10 bps. t-stats
are clustered by month.

**Counts.** Of the 8,323 8-Ks, 1,326 were dumps, 597 were weekday controls, and 6,400 fell in
neither group (mostly Mon–Thu evenings and pre-market). After requiring the name to be in the
point-in-time top-500 on the classification session and de-duplicating, 1,019 events had
returns: dump 687 (149 negative), weekday 332 (58 negative). By year (dump neg/all, weekday
neg/all): 2016 10/58, 14/63 · 2017 15/94, 10/55 · 2018 10/114, 7/59 · 2019 15/104, 3/48 · 2020 33/101,
10/35 · 2021 35/120, 7/40 · 2022 31/96, 7/32. By item (dump / weekday events): 5.02 558/285, 1.02
113/27, 2.05 7/15, 2.06 7/5, 4.01 7/2, 4.02 3/0. 5.02 departures dominate. A larger share of dumps
than controls were negative (21.7% vs 17.5%). The mean reaction of the negatives was −2.5% for
dumps and −1.8% for controls.

**Net CAR after the classification session (mean / clustered t / n):**

| Group | +1..+5 | +1..+10 | **+1..+15 (primary)** |
|---|---|---|---|
| Dump, negative | −1.32% / −2.63 / 149 | −0.78% / −1.16 | **−1.03% / −0.96 / 149** |
| Weekday, negative | −0.49% / −0.75 / 58 | −0.66% / −0.76 | +0.37% / +0.39 / 58 |
| **Difference (dump − weekday)** | −0.83% / −1.12 | −0.12% / −0.11 | **−1.40% / −0.95** (70 clusters) |
| Dump, not negative | −0.12% / −0.67 / 536 | −0.03% | +0.10% / +0.26 / 532 |
| Weekday, not negative | −0.19% / −0.92 / 274 | −0.09% | −0.52% / −1.41 / 271 |

The results vs SPY are almost the same (193 of 207 negatives are benchmarked to SPY anyway): the
primary difference is −1.42%, t −0.96. Dump-negative CAR15 by year: 2016 −0.9%, 2017 −0.2%,
2018 −2.9%, 2019 −0.5%, 2020 +2.5%, 2021 −4.0%, 2022 −1.5% (negative in 6 of 7 years). A hand
recomputation of one event (BFH, accepted Fri 2019-06-07 16:31:01, classified on Mon 06-10)
matches the harness exactly.

- **Verdict: not promising (FAIL under the pre-registered bar).** The difference has the predicted
  sign and roughly the size Niessner reports (−1.4% over 15 sessions), but t = −0.95 is far from
  −2.0. The dump-negative CAR15 itself is −1.0% with t −0.96. The data are consistent with Segal &
  Segal: managers do time bad news (twice as many dumps as weekday-hours releases, and more of the
  dumps are negative), but on large caps any underreaction is small and noisy.
- The only clear effect is short: −1.3% over the 5 sessions after the classification session
  (t −2.6, descriptive, not the test). That matches the E-VETO pattern of a 1–5 day reaction after
  the next open, then nothing.
- **A1 overlay (descriptive, no new backtest):** 18 dump-negative events hit names A1 held. Selling
  them at the classification close and holding SPY for 15 sessions would have **cost** A1 0.94 pp
  of total return over DEV, because those names beat SPY by +2.5% on average afterwards. Per year:
  2017 +0.09, 2019 +0.23, 2020 −2.26, 2021 +0.37, 2022 +0.64 pp. **Don't add a Friday-8-K veto to
  A1.** B1 holds SPY, so a veto doesn't apply to it.

**Limitations:** the weekday control is small (58 negatives), so the difference test has little
power. A true −1.4% gap would need several times more events to reach t = 2. Most events are
5.02 departures (the departure regex wasn't hand-audited), and 4.01/4.02/2.06 are too rare to
study alone. The reaction excludes the Monday opening gap, so for dumps the overnight
repricing is outside the classification. The CAR also starts at the classification close, which
a real strategy could only approximate (MOC with near-close information, or the next open). Abnormal
returns are 0 after a delisting. Only top-500 names were tested; Niessner's effect is stronger in
small caps. Today's universe CIK map was used for issuers.
