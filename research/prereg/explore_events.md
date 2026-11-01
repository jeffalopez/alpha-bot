# Pre-registration: E-13D and E-VETO (EXPLORATION track)

Registered 2026-10-31, before any event return was computed. Source: RESEARCH.md →
"Unconventional and alternative-data edges", exploration list #1 (activist 13D) and #2
(red-flag veto). Exploration results are labeled exploratory and are never deployed
directly; a promising result only earns a separate CONFIRMATION pre-registration.

## Shared data rules (both studies)

- **Window:** events with acceptance time in 2016-01-01 → 2022-12-31 (DEV). EDGAR is
  indexed only through 2022Q4 (2014–2015 too, for filer history only). Code refuses any
  event or price after 2022-12-31 (`HoldoutViolation`). A horizon that would need a
  session after 2022-12-30 drops that event from that horizon (no truncation into 2023).
- **Sources:** EDGAR quarterly `full-index/master.gz` (13D/13G), the full submission text
  header (`ACCEPTANCE-DATETIME`, SUBJECT COMPANY, FILED BY), submissions JSON
  (`acceptanceDateTime` in UTC, 8-K `items`, `primaryDocument`), primary documents, and
  EDGAR full-text search (going concern only).
- **Ticker mapping (point-in-time first):** universe instruments use the CIK map already
  built in `stock_inputs_dev.pkl` (Form 4 issuer CIK while the ticker traded → SEC ticker
  map → manual), plus `edgar.cik_history` predecessors. Non-universe names: the ticker
  insiders reported on Forms 3/4/5 for that CIK in a window containing the event (±180
  days), else SEC's current ticker map; the ticker must have Alpaca bars covering the
  entry session (the segment containing it, `bulk.split_segments`).
- **Entry:** the first session whose 09:30 ET open is at least 30 minutes after the
  acceptance timestamp (accepted ≤ 09:00 ET → same-day open; otherwise next session).
- **Returns:** adjusted Alpaca bars (repaired with `universe.reconcile_adjusted`). Day 1 =
  entry open → entry close; day k > 1 = close-to-close. Benchmark returns use the same
  days (day 1 = benchmark open → close).
- **CAR_h** = Σ_{k=1..h} (r_stock,k − r_bench,k), h ∈ {5, 20, 60, 120, 250} sessions. If
  the stock stops trading before h, abnormal returns after its last bar are 0 (cash-out at
  the last close, no haircut: flagged as a limitation). **Net CAR** = CAR − 10 bps (5 bps
  each way). Benchmarks: **SPY**, and a **size-matched ETF** by the name's rank on trailing
  60-session median raw dollar volume among all Alpaca names at the last month-end before
  entry: rank ≤ 500 → SPY, 501–1500 → IJH, otherwise (or unranked) → IWM.
- **Statistics:** mean, median, hit rate, and a t-stat with standard errors clustered by
  event calendar month (CR1, G/(G−1) correction). Counts per year. Events on the same
  (issuer, entry session) are de-duplicated (first one kept).
- **Data filter:** prior-session raw close ≥ $1 and ≥ 20 sessions of history before
  entry.

## E-13D: activist Schedule 13D drift

- **Event:** initial `SC 13D` (never `SC 13D/A`) whose subject company maps to a ticker
  with Alpaca bars.
- **Activist-intent filter (Item 4, "Purpose of Transaction", text up to Item 5):**
  activist if it matches ≥ 1 of: nominat(e/ion), proxy contest / solicit proxies /
  solicitation, board representation / board seat(s), strategic alternatives, sale of the
  company/issuer, maximize shareholder/stockholder value, undervalued, special meeting,
  cooperation/nomination/settlement agreement, letter to the board / sent/delivered a
  letter, engage(d) in discussions/dialogue with (management|the board), changes to/in the
  board or management (beyond the clause-(d) boilerplate). **Excluded** if Item 4 is about
  a deal: merger agreement, agreement and plan of merger, tender offer, voting agreement,
  support agreement, exchange agreement.
- **13G exclusion:** drop the event if any filer CIK appeared on an `SC 13G`/`SC 13G/A`
  filed before the event (index from 2014-01-01), unless that CIK is itself an issuer in
  SEC's ticker map (index rows can't tell a 13G filer from a 13G subject; an issuer CIK is
  probably there as a subject).
- **Repeat activist:** any filer CIK appears on ≥ 2 earlier initial SC 13D filings
  (2014-01-01 → before this event) with a different subject. Otherwise first-time.
- **Sets:** (a) *universe* = subject in the point-in-time top-500 universe on the entry
  day; (b) *broader* = every name passing the data filter.
- **Reported:** CAR tables for both sets, both benchmarks, all horizons; split by repeat
  vs first-time; counts per year; sensitivity without the 13G exclusion.
- **Primary metric:** broader set, net CAR_60 vs the size-matched ETF.
- **"Promising" (would earn a confirmation pre-reg) if all hold:** clustered t ≥ 2.0 on
  the primary metric; mean net CAR_20 and CAR_60 both > 0; CAR_60 mean > 0 in ≥ 5 of the
  7 years.
- **Not testable here:** the Feb 2024 rule change (13D deadline 10 → 5 business days) is
  2024+, inside the locked holdout. Documented as a future forward test only.

## E-VETO: red-flag veto on A1 `quality_core`

- **Red flags** (universe CIKs only, incl. predecessors):
  1. 8-K Item 4.01 where the auditor **resigned or declined** to stand for
     re-appointment/re-election (text: resign / declin… to stand / will not stand). A plain
     dismissal is not a flag.
  2. 8-K Item 5.02 where the CFO / principal financial officer departs (resign, retire,
     step down, depart, terminat-, separation, will leave) and **no successor is named**:
     no sentence pairs an appointment verb (appoint, name, elect, promote, hire, succeed,
     will serve/become, assume the role) with the CFO title (an interim CFO counts as
     named).
  3. `NT 10-K` or `NT 10-Q` (late filing notice).
  4. 10-K (not /A) with going-concern language: full-text hit, then the text must state
     that conditions raise substantial doubt, or that substantial doubt exists / was
     alleviated by management's plans; hypothetical "could/may/might raise" alone does not
     count.
  5. IPO lockup expiry: earliest 424B4 for a CIK whose ticker's first Alpaca bar is within
     −5…+10 days of it; expiry = 424B4 date + 180 days; flag window = expiry − 30 days →
     expiry + 30 days (known in advance).
- **Known time:** a flag accepted before 16:00 ET on session d is known at d's close,
  otherwise at the next session's close.
- **Veto rule:** at each A1 month-end decision, a name with a flag known in the prior 60
  calendar days (lockup: inside its window) is ineligible: held names are exited and it
  can't be bought; the next-best names fill the slots (same buffer rules). Implemented by
  masking the universe; `strategies/library.py` is unchanged.
- **Runs:** A1 baseline and A1 + veto, same setup as the pre-registered A1 (top-500, 50
  names, buffer 50/100, 10% cap, delisting haircut 30%, 5 bps), DEV, `kind="exploration"`.
- **Also reported:** CAR tables per flag type for universe names (both benchmarks), and
  how many A1 holdings/decisions the veto touched.
- **"Promising" if all hold:** veto Sharpe ≥ baseline + 0.02; max drawdown no worse by more
  than 1 pt; and pooled red-flag events have mean CAR_60 < 0 vs the size-matched ETF. If
  the veto touches < 10 holdings over DEV it is reported as **inconclusive** (too rare to
  matter for A1), whatever the Sharpe.

## Trial accounting

Rows logged to `research/trials.csv` with `kind="exploration"`: E-13D broader (primary),
E-13D universe, E-13D broader without the 13G exclusion, E-VETO A1 baseline rerun, E-VETO
A1 + veto, and one descriptive row for the pooled red-flag event study. Nothing else is
varied; no thresholds will be changed after seeing results.
