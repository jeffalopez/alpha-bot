# Pre-registration: CL-1 SEC comment letters, next-open exit/avoid filter (EXPLORATION track)

Copy of `research/prereg/TEMPLATE.md`, filled in and **committed alone before the first run** (no code, no data
pulled for returns yet). Nothing below may change after a result is seen. Amendments are allowed only before any
result, must be dated, and may only make the bars stricter. Hand-run script like EAP-1 / E-VETO
(`scripts/explore_comment_letters.py`), not the YAML runner: the runner cannot feed a dissemination-dated event table
to a top-500 strategy. No front-matter block for that reason.

Registered: 2026-11-02, before any results (venue `mac_sandbox`, research agent). Results seen so far for this idea:
**none**. No comment-letter (UPLOAD/CORRESP) return, count or date of any kind has been computed on DEV. Seen for
related ideas: the E-VETO / E-FRI8K red-flag event studies on the same top-500 universe (1–5 day reaction, then
nothing; `research/topics/results-exploration-edgar.md`), and the A1 / EW top-500 parents' DEV results. The only
EDGAR facts looked at are the dating checks in `research/topics/sec-comment-letters.md` (one 2015 Apple conversation
and three 2015 quarterly index files, all pre-DEV).

Family tag: **`comment_letters`** (new; no registry row carries it). Related but distinct families: E-VETO's 60-day
red-flag entry veto on A1 (`EVETO_*` / `quality_core` exploration rows, untagged) and the A1 hype veto
(`quality_core_hype_veto`). Those vetoed different events; this one is counted on its own and the selection across
it and them is disclosed, not hidden.

## 1. Hypothesis
For point-in-time top-500 US stocks, the public release of an SEC filing-review comment-letter conversation
(UPLOAD + CORRESP, dated by EDGAR's **dissemination** day) is followed by negative abnormal returns over the next 50
sessions (Dechow-Lawrence-Ryans 2016: −1% to −5%), so (a) the event's net CAR(1..50) from the next open is ≤ −1% with
clustered t ≤ −2, and (b) selling such names at the next open and staying out for 50 sessions raises the
excess-of-T-bill Sharpe and CAGR of both EW top-500 and A1 `quality_core` versus the unfiltered parent, after costs.
**Prior: weak** (release-day reaction ≈ 0 in the literature; the drift evidence is one mid-cap study read only at
abstract level; large caps priced red flags within 1–5 days in E-VETO). Expected effect if real: ≈ +0.2–0.6 %/yr
vs the parent (≈ 150 events/yr × 1–2% / 500 names for EW); not enough to beat SPY on its own.

## 2. Causal mechanism: who pays us, and why
- **Limited attention** (Dechow et al. 2016; Ryans 2021): letters are rarely downloaded after release, so bad news
  in them (revenue recognition, impairments, segment and non-GAAP questions) is impounded slowly. The SEC lag
  (≥ 20 business days after the review closes) means insiders know first (they sell ≈ 70% more before release).
- **Who is on the other side:** holders who do not read EDGAR's correspondence (passive and benchmarked funds,
  retail) and keep holding through the drift.
- **Why it might not survive:** large caps are heavily covered; the paper has been public since 2014 (before DEV);
  the serious letters go to smaller, weaker firms (Cassell et al. 2013). Johnston & Petacchi (2017) find little sign
  investors treat letters as bad news.
- Nothing is conditioned on outcomes: the event date is the public dissemination day; the letter's content filter
  uses only the released documents.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | One sample, 2006–2012 (Dechow et al. 2016) [C, abstract]; nothing later found |
| Pervasive | Not shown across sizes; mean issuer cap ≈ $4.6B; REIT study only 10-K business comments (search summary) [C] |
| Robust | Unknown; plateau on the exit length below |
| Investable | Next-open exit of a held name, one round trip per event; speed limit below |
| Intuitive | §2 (attention, insider lead) |

## 4. Exact spec (frozen)
**Events (built from EDGAR only, free, repo SEC client: User-Agent, ≤ 5 req/s).**
- Source: EDGAR **daily index** `https://www.sec.gov/Archives/edgar/daily-index/<yyyy>/QTR<q>/master.<yyyymmdd>.idx`
  ("Daily Index of EDGAR Dissemination Feed") for every calendar weekday 2016-01-01 → 2022-12-31; days with no file
  (EDGAR closed) have no events. Rows with form `UPLOAD` or `CORRESP`. The **public date D** of a row is the daily
  index's date, never its "Date Filed" (the letter date, often months earlier: look-ahead). Nothing disseminated
  after 2022-12-31 is read (holdout lock): a conversation released in 2023 does not exist for this test.
- **Conversation** = all UPLOAD/CORRESP rows of one CIK with the same D. Kept only if it holds ≥ 1 UPLOAD (a staff
  letter; drops stand-alone CORRESP such as acceleration requests).
- **Primary set "periodic review":** at least one UPLOAD in the conversation whose SGML header's
  `PUBLIC REFERENCE ACCESSION NUMBER` is a filing of that CIK (issuer submissions JSON) with form in {10-K, 10-K/A,
  10-KT, 10-Q, 10-Q/A, 8-K, 8-K/A, 20-F, 20-F/A, 40-F, 40-F/A, 6-K} (filing reviews of periodic/current reports, the
  Dechow et al. setting; registration-statement, merger and proxy reviews are excluded). A conversation whose
  reference cannot be resolved is not primary.
- **Secondary sets (descriptive only, no bar):** (i) all conversations with ≥ 1 UPLOAD; (ii) "revenue recognition":
  primary conversations where any CORRESP document (primary document text, first 600 kB) matches
  `revenue recognition|ASC\s*60[56]|Topic\s*60[56]` (case-insensitive), a keyword proxy for Dechow et al.'s topic
  coding; its share of the primary set is reported.
- **Issuer → instrument:** the TM-1/EAP-1 CIK chains (`scripts/explore_theme_mom.cik_chains`, incl.
  `edgar.cik_history` predecessors) of the top-500 v2 instruments; the event maps to the instrument alive on D
  (first bar − 5 days ≤ D ≤ last bar). Must be in the point-in-time top-500 universe at the decision session.
- One event per (instrument, D); a later conversation of the same instrument inside an open window re-starts it
  (portfolio) and is kept as its own event (event study; overlapping windows are disclosed by count).

**Timing.** EDGAR disseminates until ≈ 22:00 ET, and the daily index has no time, so every event is treated as
public at **D 22:00 ET**. Entry (event study) = the first session open ≥ 30 min later (`backtest.events.entry_sessions`),
i.e. the next session's open. Portfolio decision row = the last session before that entry session (decision at close,
fill at the next open, `backtest/vector.py`).

**(a) Event study** (`backtest.events`): daily abnormal returns vs the size-matched ETF (E-VETO rule: month-end $-volume
rank ≤ 500 SPY, ≤ 1500 IJH, else IWM) and vs SPY, from the entry open; CAR_h for h ∈ {1, 5, 20, 50}; net of 10 bps
round trip; t clustered by entry month; per-year table. **Primary statistic: periodic-review CAR(1..50) vs the size
ETF.**

**(b) Exit/avoid overlay** (`strategies/rq_comment_letters.py`), long-only, no shorts:
- Parents (unchanged specs): `EqualWeightUniverse` (`explore_geo`, every top-500 member at each month-end, equal
  weight, 10% cap) and A1 `quality_core` (`rq_ni_quarterly.QualityCoreDevPanel`, the slot3 spec on the DEV fundamentals
  panel).
- Overlay: take the parent's daily target weights; for a primary event of instrument i with decision row d, set i's
  weight to 0 on rows d … d + `exit_sessions` − 1 and scale the other names on those rows up to the parent row's total
  (fully invested as the parent). Rebalance dates = the parent's month-ends ∪ every event decision row ∪ every
  re-entry row (d + `exit_sessions`). A name not held by the parent is unaffected except that it cannot be bought in
  its window (avoid). The band is the parent's (`resolve_band`).

| Parameter | Value | Source |
|---|---|---|
| `exit_sessions` | 50 | Dechow et al. (2016): drift measured over the 50 days after release |
| Event set | periodic review (fixed above, not free) | Dechow et al. study 10-K filing reviews |
| Entry | next open after D 22:00 ET (fixed) | EDGAR dissemination hours; E-VETO entry rule |

- Costs: 5 bps per side base (top-500 names), 10 and 20 bps stress; speed limit at 10 bps.
- Windows: DEV only. EW: `run_dev(start=None)`; A1: `start="auto"` (its registered first decision 2016-03-31); each
  overlay over exactly its parent's dates. Panels: `explore_theme_mom.load()` (top-500 v2, dq1, delisting haircut,
  CASH column), as EAP-1.
- Code path: `data/comment_letters.py` (loader), `strategies/rq_comment_letters.py`, `scripts/explore_comment_letters.py
  --phase build | study`.

## 5. Plateau test
`exit_sessions` at 38 and 62 (×0.75 / ×1.25), both parents, 5 bps, all logged. Each neighbour must keep the sign of
bar P1 (overlay excess-of-T-bill Sharpe > parent's) for the overlay to be called robust.

## 6. Primary metric
(a) periodic-review net CAR(1..50) vs the size ETF; (b) overlay minus parent, excess-of-T-bill Sharpe and CAGR, DEV
at 5 bps. Secondary: daily (overlay − parent) mean and t, PSR(excess vs SPY), max drawdown, turnover, per-year,
events and holdings touched, revenue-recognition and all-UPLOAD subsets.

## 7. Pass bars (all decided now)
- **E1 (event):** primary net CAR(1..50) vs the size ETF ≤ −1.0% with clustered t ≤ −2.0, and negative in ≥ 5 of 7
  entry years.
- **P1 (vs parent):** for BOTH parents, overlay excess-of-T-bill Sharpe > parent's AND overlay CAGR > parent's (5 bps).
- **P2 (plateau):** P1's Sharpe sign holds at `exit_sessions` 38 and 62 for both parents.
- **P3 (vs SPY, CLAUDE.md §6, A1 overlay at 5 bps unless stated):** PSR(daily excess vs SPY) ≥ 0.80; DSR > 0.95
  with N = the full registry after logging (661 rows before this run); Hansen SPA vs SPY over family
  `comment_letters` (6 overlay configs at 5 bps: 2 parents × 3 exit lengths) p ≤ 0.10; Carver speed limit at 10 bps
  (excess basis) passes; Sharpe (excess of T-bills) > SPY's at 20 bps.
- **Verdict:** PASS = E1 + P1 + P2 + P3. **"Overlay-promising"** (not a pass) = E1 + P1 + P2 with P3 failing: it would
  justify a forward-only confirmation prereg of the overlay on slot3, nothing more. Anything else: **FAIL**, and the
  lead is closed on DEV for large caps.

Exploration only: no result deploys anything or changes any live config.

## 8. Data windows
DEV 2016-01-01 → 2022-12-31 only. No PRE_DEV (the Alpaca universe and our price panels start 2016; EDGAR letters
exist from 2005 but we have no free point-in-time pre-2016 stock panel). **Holdout (2023+) not touched in any form:**
the daily index after 2022-12-31 is never fetched and the loader refuses it.

## 9. Track
Exploration (the parents' DEV results are seen; the comment-letter signal is not).

## 10. Trial accounting
Counted rows: 1 event-study row (primary, exploration) + 1 descriptive revenue-recognition event row (exploration)
+ 2 overlay bases @5 (exploration) + 4 plateau rows + 4 stress rows (bases @10, @20) = **12 counted rows**. Parents
@5: 2 rows `kind="rerun"` (not trials). Registry N after the run ≈ 673. Every row's notes carry
`[family:comment_letters]` and `explore_comment_letters.md`.

## Amendment 2026-11-02 (before any result; no comment-letter data or return computed yet)
Implementation detail of §4(b), found while coding: the vector engine trades every name whose target differs from
its holding by more than the band on any rebalance date, so using the parent's constant month-end targets on the
overlay's extra (event / re-entry) dates would silently re-balance the whole book ~daily. On those extra dates the
target is therefore the parent's weights **drifted with close prices since its last month-end** (row total kept;
`rq_comment_letters.drifted_weights`), with the event name zeroed and the rest scaled pro rata. The pro-rata top-up is
far below the band, so in practice only the exited / re-entered name trades and the proceeds sit in cash until the
parent's next month-end. Parent month-ends keep the parent's own targets (minus names in a window). Bars unchanged.
