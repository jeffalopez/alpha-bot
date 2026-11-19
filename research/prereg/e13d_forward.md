# Pre-registration: FWD-13D activist Schedule 13D drift, forward test (EXPLORATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. When an activist investor buys 5%+ of a company and says it wants changes (board seats, a sale, a proxy fight),
   it must file a "Schedule 13D" with the SEC. Studies find those stocks keep rising for weeks after the filing.
2. Our 2016–2022 study found that drift only in a version we picked after looking at the data, so the old data can't
   prove it. This test uses only filings made in **2027 and 2028**, which nobody has seen yet.
3. Nothing trades. In 2029 a script measures how the stocks did in the 60 trading days after each filing,
   compared with a same-size index fund, after costs.
4. Rules are written now, before any 2027 filing exists. Single look on or after **2029-04-01**, after an audit.
5. A pass only earns a study of whether small-cap trades this size are practical. It never moves money by itself.

Registered: **2026-11-18, before any initial Schedule 13D accepted on or after 2027-01-01 exists**, and before any
13D event return dated after 2022-12-31 has been computed (none ever was: `backtest/events.py` refuses panels or
entries after 2022-12-31). The design was frozen in `research/topics/forward-data-archive.md` → *Ideas that need no
archive* (2026-11-18); this file implements it. Nothing below may change after a forward result is seen.
Amendments are allowed only before 2027-01-01, must be dated, and may only make the bars stricter or the event
filter narrower.

**Results seen so far (DEV, 2016–2022, cannot count as evidence):** the pre-registered E-13D exploration
(`research/prereg/explore_events.md`, primary = activist 13Ds *with* the 13G exclusion) was **not promising**. Its
sensitivity row *without* the 13G exclusion showed net CAR60 +2.37% vs the size ETF (clustered t 2.61, 1,368 events
with a CAR60, 81 month clusters, ≈ 200 a year), mostly small/micro caps (1,152 of 1,411 events benchmarked to IWM;
re-read from the cached DEV results 2026-11-18), keyword-filter precision ≈ 35% on a spot check
(`research/topics/results-exploration-edgar.md` → E-13D). That variant was chosen with DEV in view, which is why
only forward data can test it. **DEV is never re-tested for this idea** (no new DEV rows in family `e13d`).

## 1. Hypothesis

Initial Schedule 13Ds accepted 2027-01-01 → 2028-12-31 whose Item 4 shows activist intent (the frozen E-13D keyword
rule, no 13G exclusion, post-IPO sponsor filings excluded, §4.3) are followed by a positive abnormal return: mean
net CAR over the 60 sessions from the next open after acceptance, vs the size-matched ETF, after 10 bp per side,
is > 0 with a month-clustered t ≥ 2.0. Expected effect (honest prior): +1% to +3% per event (Brav-Jiang-Partnoy-
Thomas 2008 and later work report ~+5–7% around the filing, a large part before and on the filing day, with
smaller post-filing drift; the Feb 2024 rule cut the filing deadline from 10 to 5 business days, so less of the
move should precede the filing).

## 2. Mechanism, and why forward-only

- **Who pays:** sellers who under-react to the information that a capable, committed shareholder will push for
  value-raising changes (board refresh, sale, capital return), and the slow resolution of the campaign's odds.
  Holders who sell into the filing-day pop give up the expected value of the campaign.
- **What would kill it:** faster disclosure (5 business days since 2024-02-05) moving the reaction to the filing
  day itself; crowding by funds that read EDGAR in real time; the keyword filter's low precision diluting the
  sample with passive or deal-related filings.
- **Why forward-only:** the only variant with a DEV signal was picked after seeing DEV. The 2023–2026 period stays
  untouched for this idea (it is inside the locked holdout and is not used: no 13D accepted before 2027-01-01 is an
  event). Every counted event is filed after this registration. EDGAR keeps every filing and its acceptance time
  permanently, so no archive is needed (forward-data-archive.md, G5 rule).

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | Activist announcement returns 1994–2007 (Brav et al. 2008) and 2008+ (Brav-Jiang-Kim 2015 survey) [B]; post-filing drift weaker and contested [C] |
| Pervasive | Documented in the US, Europe and Japan (Becht et al. 2017) [B]; concentrated in small caps here (DEV) |
| Robust | One filter, one horizon, one benchmark rule (§4); no variants, no plateau (forward, no free parameter is tuned) |
| Investable | Doubtful: small/micro caps cost more than 10 bp; a PASS earns a tradability study only (§7) |
| Intuitive | §2 |

## 4. Exact spec (frozen)

### 4.1 Events
- **Form:** initial Schedule 13D only, never an amendment: `SCHEDULE 13D` (the structured XML form SEC requires
  since 2024-12-18; Item 4 = `<item4><transactionPurpose>`), or `SC 13D` (legacy HTML/text; Item 4 by
  `events.extract_item4`) if any still appear. Same parsing as `data/live_13d.py`.
- **Window:** ACCEPTANCE-DATETIME (Eastern, from the submission header) in [2027-01-01 00:00, 2028-12-31 23:59].
  Source: EDGAR daily indexes (`master.YYYYMMDD.idx`) or quarterly `full-index`, both permanent.
- **Subject:** the SUBJECT COMPANY CIK of the header. One event per (subject CIK, entry session); the first accepted
  is kept (as DEV).
- **Activist intent:** `events.classify_item4(item4)["activist"]` exactly as committed at the git SHA of this file
  (ACTIVIST_PATTERNS, DEAL_PATTERNS, the clause-(d) boilerplate strip). Any later edit to those patterns does not
  apply to this test: the look runs the classifier from this file's commit.
- **No 13G exclusion** (the variant under test).

### 4.2 Mapping, entry, returns
- **Ticker:** `events.map_ticker` cascade at the acceptance date (universe CIK map → Form 3/4/5 issuer trading
  symbols, which SEC publishes per filing date, i.e. point-in-time → SEC's ticker map), bars must cover the
  entry. Unmapped events are dropped and counted. The ticker-map tier is today's map at look time (a known
  survivorship risk for names delisted before 2029; reported as a diagnostic: the share of events mapped only by
  that tier).
- **Entry:** the first session whose 09:30 ET open is ≥ 30 minutes after acceptance (`backtest/events.entry_sessions`).
  Day 1 = entry open → close; then close-to-close, Alpaca SIP adjusted bars (split repair + `KNOWN_BAR_PATCHES`).
- **Data filter:** prior-session raw close ≥ $1 and ≥ 20 sessions of bars before entry (the 20-session history may
  come from December 2026; it is a filter only, no return before entry is used).
- **Benchmark:** size-matched ETF by trailing 60-session median dollar-volume rank at the last month-end before
  entry, among Alpaca-listed US common stocks on that date: rank ≤ 500 SPY, 501–1500 IJH, else or unranked IWM
  (`events.size_benchmark`).
- **Delisting:** a name whose bars end inside the 60 sessions is cashed out at its last close, and **the delisting
  haircut is on**: `abnormal_paths(..., delist_haircut=...)` with `backtest/delisting.py`'s EDGAR end reason
  (bankruptcy 55%, other price / Q-ticker / known-bankruptcy failures 30%, mergers 0%; computed as of the look).
- **Costs:** 10 bp per side (20 bp round trip), subtracted from each CAR.

### 4.3 Post-IPO sponsor exclusion (the precision fix; mechanical, decided now)
Drop an event when **both** hold:
1. the subject filed its IPO prospectus (form `424B4` or `424B1` under the subject CIK, EDGAR submissions history)
   within 730 calendar days before acceptance; and
2. Item 4 matches `(stockholders?|shareholders?|investor\s+rights|director\s+nomination|nomination|sponsor)\s+agreement`
   or `initial\s+public\s+offering` (case-insensitive), i.e. the board-nomination rights come from a pre-IPO
   agreement rather than a campaign.
Reported: the number dropped by this rule, and the primary metric with them kept (diagnostic, no bar).

### 4.4 Free parameters
None estimated. Horizon 60, buffer 30 minutes, $1 filter, 20 bp round trip, rank cut-offs and the 730-day IPO window
are fixed above (the first five are the DEV harness values).

## 5. Primary metric and bars (single look; all must hold for PASS)

| # | Bar | Pass rule |
|---|---|---|
| P1 | Mean net CAR60 vs the size ETF over all counted events | mean > 0 and clustered t (CR1 by acceptance calendar month, `events.clustered_t`) ≥ **2.0** |
| P2 | Sample size | ≥ **300** events with a CAR60, else INCONCLUSIVE (not a pass, not a re-run: the idea closes) |
| P3 | Process integrity | every event's acceptance ≥ 2027-01-01 and ≤ 2028-12-31; no price after 2029-03-31 used; classifier = this commit's; mapping, filter and benchmark counts reported |
| P4 | Audit | a fresh independent audit (CLAUDE.md §6: code, data, reproducibility) committed before the look |

Diagnostics, no bar: CAR5/20/120 net; vs SPY; per calendar half-year; by size bucket (SPY / IJH / IWM); repeat vs
first-time activist; share mapped by the current-ticker-map tier; mean CAR60 with sponsor events kept.

**Look:** once, on or after **2029-04-01** (≥ 60 sessions after the last event). PASS (P1–P4) → a tradability study
(spreads and capacity of small caps at our size), never a slot or live money directly (CLAUDE.md §4). FAIL or
INCONCLUSIVE → the idea is closed; no further look, no variant on the same window.

## 6. Power
DEV pace without the 13G exclusion ≈ 200 mapped activist events a year, so n ≈ 350–400 expected (after the sponsor
rule). DEV's clustered standard error was 0.91% at n = 1,368 (cross-event sd ≈ 30%); scaled to n ≈ 400 it is ≈ 1.7%,
so t ≥ 2.0 needs a mean CAR60 of about **+3.4%**: above DEV's +2.4% and at the top of the prior. FAIL by power is
the likely outcome, accepted (no money, a few hours of compute in 2029).

## 7. Multiple testing and trial accounting
- Family `e13d` (with the DEV exploration rows). This forward test logs **one** registry row at the look
  (`kind="exploration"`, `prereg="e13d_forward"`, period 2027-01-01 → 2029-03-31). The audit and any
  identical-spec re-run are `kind="rerun"`.
- Any change to the filter, horizon, benchmark, costs or window is a new prereg with its own forward window; it
  can't reuse 2027–2028.

## 8. Integrity rules
- Code for the look is written before 2029-04-01 and may not read any return before it is complete; the harness
  extension that admits post-2022 entries must accept **only** this window (2027-01-01 → 2029-03-31) and refuse
  2023-01-01 → 2026-12-31 for events (holdout stays locked).
- Nothing here feeds any strategy, slot or research selection. SM-1's live `activist_13d` input (`data/live_13d.py`)
  is a separate, already-registered use of the same filings and is unaffected.
