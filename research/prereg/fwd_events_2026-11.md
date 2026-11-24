# Pre-registration: FWD-EVENTS forward event log, dips and IPOs (EXPLORATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. Two kinds of market "events" people like to trade: a giant company's stock falling 8%+ in one day ("buy the dip"),
   and new stock listings (IPOs): the end of the IPO's quiet period, the day insiders may start selling (lockup end),
   and the quick entry of very large IPOs into index funds.
2. Old studies say some of these used to work, but the evidence is old and mostly faded. We won't re-test old data.
3. From 1 Dec 2026 a small script writes down every such event the day it happens, with pretend (simulated) trades.
   Nothing is bought or sold, no money moves. It costs a few seconds a day.
4. The rules below are frozen now, before the first event is recorded. One progress look on 2027-12-01 (it can only
   stop a test), one verdict on 2028-11-30. Most likely result: "not proven" (too few events, §6). That's expected.
5. A pass only lets a later, separate pre-registration design a strategy around the event. It never moves money.

Registered: **2026-11-24, before the recorder exists and before any event is recorded** (this file is committed
before `src/alpha_bot/research/event_log.py`). Nothing below may change after a forward event is recorded.
Amendments must be dated, made before 2026-12-01, and may only make bars stricter or the event filters narrower.
Allowed under the 2026-11-24 decision (ISSUES.md: forward-only, simulated, pre-registered tests may be added any time).

**Amendment 2026-11-24 (parser wording only; before the recorder ran or any event was recorded; no price seen):**
writing the 424B4 parser on four pre-window November 2026 texts (Medline, Janus Living, Anthropic, reAlpha; text
only) showed other standard wordings, so §2.3 reads: the share-count phrase is "… outstanding (immediately)
after / following / upon (the) completion of this offering"; each class's **first** figure counts even if tiny; an
unlabelled figure is dropped when class-labelled ones exist (no double count); the prospectus date also reads
"Prospectus dated Month D, YYYY" (never "preliminary"). Thresholds, windows and bars are unchanged.

**Results seen so far:** none for these rules. Background only (no test of these specs ever ran here):
`research/topics/news-shocks.md` (top-500 short-term reversal dead after 2016; DEV names vetoed after a news shock
rebounded ≈ +1% CAR60) and `research/topics/behavioral-psychology.md` → *IPO event plays* (2026-11-24: lockup,
quiet period, index fast entry; evidence pre-2010 and decayed; large IPOs ≈ fairly priced over 3 years). **No
backtest on past events is run for this family**, now or later: the point is unseen data.

## 1. Hypotheses (one-sided)

| Sub-test | Event | Claim | Prior (honest) |
|---|---|---|---|
| **D** dip | a top-100 US stock closes ≥ 8% below its prior close | buying at the next open and holding 60 sessions beats SPY after 10 bp round trip: mean net CAR60 > 0 | 0 to +1% (AQR "Hold the Dip": no alpha; our DEV veto finding ≈ +1%) |
| **Q** quiet period | a qualifying IPO's quiet period ends (25 calendar days) | buying at the close 2 sessions before day 25 and selling 5 sessions later beats SPY after 10 bp: mean net CAR5 > 0 | 0 to +1% (Bradley-Jordan-Ritter +4.1%, 1996–2000; Ritter 2004 +3.1%; decayed) |
| **L** lockup | a qualifying IPO's lockup expires | CAR(−5,+5) vs SPY is negative: an AVOID / sell-before signal (we never short) | −0.5% to −2% (Field-Hanka 2001: about −1% to −2%, volume +40%) |
| **X** index fast entry | a qualifying IPO reaches CRSP's 5-day or Nasdaq-100's 15-day fast-entry point | descriptive only (no verdict: expected n ≈ 0–5 for Nasdaq-100) | none |

Mechanism (who pays): D: forced/price-insensitive sellers and over-reaction to bad news in liquid names (if any
premium is left, it is a liquidity-provision premium, Nagel); Q: analyst initiations by the underwriters' banks
(mostly positive) after the 25-day quiet period; L: insiders' and VCs' supply hitting a stock with thin float;
X: index funds' predictable buying. What would kill each: crowding (all are well known), the 2010s decline of the
S&P-addition effect, and for D the fact that a single-day 8% fall in a mega cap is usually news that is priced fast.

## 2. Exact spec (frozen)

### 2.1 Data and clock
- **Counting window:** events whose decision date (D) or first trade date (Q, L, X) is **2026-12-01 or later**.
  Final look **2028-11-30**; a leg counts only if its whole return window ends on or before the look's cut-off
  (2027-11-30 for the first look, 2028-11-30 for the final), so the sample is cut mechanically, never by choice.
- **Prices:** Alpaca SIP daily bars, `adjustment=all` (total return), fetched once a day by the recorder after the
  close (monitor.yml combined job, ≈ 16:30 ET). Each fetch covers the last 7 sessions; a session's return is taken
  from **one fetch** (close / prior close of the same fetch, so later dividend re-adjustment can't mix bases). The
  first fetch that holds a (symbol, session) is used. Every file carries its fetch timestamp (`fetched_utc`).
- **Sessions** = the dates with an SPY bar in the archive. If the archive misses sessions (an outage longer than
  the 7-session look-back), the readout may fill **returns only** from a fresh Alpaca fetch at look time (returns
  after a decision are not decision inputs); events are never re-detected from such fills.
- **Abnormal return:** stock minus SPY, same session, same basis. Day 1 of a next-open entry = close / open − 1
  for both. **CAR** = the sum of daily abnormal returns over the window (BHAR reported as a diagnostic).
- **Missing stock bar** inside a window (halt, delisting, merger): the stock earns 0 (cash) that session and after its
  last bar; SPY still counts. Counted and reported.
- **Costs:** 10 bp per round trip (5 bp per side, the repo's minimum slippage), subtracted from each D and Q CAR.
  L is an avoid signal: no cost adjustment.

### 2.2 D: dips
- **Universe:** the newest `research/universe/top100_us_<asof>.csv` (the FWD-AI-1 universe, refreshed quarterly)
  with asof ≤ D present in the running release. Ticker as listed in the file.
- **Event:** close(D) / prior close − 1 ≤ **−0.08** (both from the same fetch). One event per (ticker, D). An event
  for a ticker whose earlier counted event's 60-session window is still open is recorded with `overlap=1` and
  **excluded from the primary pool** (diagnostic only).
- **Entry:** the open of the first session after D. **Exit:** the close of session 60 (entry session = 1).
- **News split (diagnostic):** `news8k=1` when the stock's CIK (universe file) filed an 8-K with EDGAR
  `Date Filed` = D in the daily form index (`form.<YYYYMMDD>.idx`), else 0; unknown if that index file is missing.
- **Late detection:** an event first recorded after its entry open is flagged `late=1` and **kept** (the rule is
  mechanical and the entry price is the fixed next open); the share of late events is reported.

### 2.3 IPOs (Q, L, X)
- **Source (free, point in time):** SEC EDGAR daily form index `form.<YYYYMMDD>.idx`, form type exactly `424B4`
  (the final prospectus), date filed ≥ 2026-11-25. For each, the first **3 MB** of the full submission text
  (`https://www.sec.gov/Archives/<File Name>`), tags stripped. First trade date and prices: Alpaca SIP daily bars.
- **IPO filter (all must hold):** the text contains "initial public offering"; a listing symbol is parsed
  (`under the symbol "XXXX"`) and an exchange (Nasdaq / New York Stock Exchange / NYSE American / Cboe); the text
  does **not** contain "blank check" or "American Depositary", the company name does not contain "Acquisition", and
  the offering is not of units ("units, each consisting"). The symbol's first Alpaca bar is at most 5 calendar days
  before the 424B4 date filed (a new listing, not a follow-on) and at most 10 calendar days after it.
- **Size threshold:** first-day market cap = shares outstanding after the offering (parsed from the text: the first
  "… outstanding (immediately) after this offering … N shares" figure per share class, summed over classes) × the
  first-day close ≥ **$1.0 bn**. Unparsed share counts → not qualified, reason `shares_unparsed`, counted; if more than
  25% of IPO-filter passes are unparsed, the readout flags the coverage as a limitation (no re-parse after the fact).
- **Q leg:** T25 = first trade date + 25 calendar days; S = the first session on or after T25. **Entry** = the close
  of the session 2 sessions before S; **exit** = the close 5 sessions after the entry. CAR5 = sum of the 5 daily
  abnormal returns. (S − 2 follows from the published NYSE holiday calendar, known in advance; the recorder resolves
  it from archived sessions, which gives the same session.)
- **L leg:** lockup days = the mode of the `N days after the date of (this|the final) prospectus` figures with
  60 ≤ N ≤ 400 (ties → the largest); none found → **180**, flagged `lockup_src=default`. Anchor = the prospectus date
  ("The date of this prospectus is Month D, YYYY"), else first trade date − 1 calendar day (flagged). Expiry E =
  anchor + lockup days; day 0 = the first session on or after E. CAR(−5,+5) = sum of the 11 daily close-to-close
  abnormal returns of sessions −5 … +5. Early releases (performance-based) are not modelled; reported as a caveat.
- **X (descriptive):** CRSP: CAR from the first-day close to the close of trading day 6 (5 sessions). Nasdaq-100
  fast entry (since 2026-05-01: top-40 by size, after 15 trading days): for Nasdaq-listed qualifying IPOs with
  first-day cap ≥ **$100 bn** (a frozen size proxy for the top-40 rank), CAR from the first-day close to the close of
  trading day 16. S&P 500: none (12-month seasoning kept, 2026-06-04). Announcement dates are not in free
  point-in-time data, so no announcement window is measured.

### 2.4 Free parameters
None estimated. The −8%, 60 sessions, $1 bn, 25 days, −2/+5 sessions, ±5 sessions, 180-day default, $100 bn proxy
and 10 bp are fixed here from the literature conventions and the task's own statement, not from any data.

## 3. Recorder (implementation contract)
`python -m alpha_bot.research.event_log run --out <paper-reports>/data/forward/events` (fail-soft; one step in
monitor.yml's combined job with slot4's data-only key pair, ≤ 60 s). Append-only files: `dip_events.csv`,
`ipo_events.csv`, `fills.csv` (simulated fills: event, leg, side, session, price basis, price, `recorded_utc`);
point-in-time snapshots `bars/<fetch date>.csv.gz` and `edgar_idx/<index date>.csv.gz` (8-K and 424B4 rows) with
fetch stamps. Decisions use only bars dated ≤ the decision session. Readout: `scripts/fwd_events_readout.py`;
before 2027-12-01 it prints counts only (no returns), and it refuses a final verdict before 2028-11-30.

## 4. Bars

**Minimum events** (else INCONCLUSIVE: not a pass, not a re-run; the sub-test closes): D ≥ **40** counted events in
≥ 6 distinct decision months; Q ≥ **30**; L ≥ **25**. Clusters = calendar month of the decision / entry / day-0
session; t = CR1 clustered t (`backtest/events.clustered_t`).

**Look 1 (2027-12-01, KILL only, no pass possible):** a sub-test with at least its minimum count is KILLED if its
mean has the wrong sign with |t| ≥ 1.0 (D, Q: mean net CAR ≤ 0 and t ≤ −1.0; L: mean CAR ≥ 0 and t ≥ +1.0).
Recording continues (it's cheap), but a killed sub-test gets no final verdict.

**Look 2 (final, 2028-11-30):**

| # | Sub-test | PASS rule |
|---|---|---|
| P-D | D | mean net CAR60 > 0 and clustered t ≥ **2.0** |
| P-Q | Q | mean net CAR5 > 0 and clustered t ≥ **2.0** |
| P-L | L | mean CAR(−5,+5) < 0 and clustered t ≤ **−2.0** (an avoid rule) |
| A | all | a fresh independent audit (CLAUDE.md §6: code, data, reproducibility) committed before the look |

Diagnostics, no bar: medians and hit rates; BHAR; D by news8k; D with overlaps kept; D CAR5/20; Holm-adjusted p
across the three sub-tests (family 3); late-event share; unparsed-IPO share; lockup default share; coverage.

**What a PASS means:** grade C forward evidence that the event mattered over two years. It only makes the event a
candidate for a **separate strategy pre-registration** (with SPA, the speed limit and its own forward window). It is
never a route to a paper slot or real money by itself (CLAUDE.md §4, GO_LIVE + Jeff).

## 5. Integrity
- No backtest of these rules on any pre-2026-12-01 data, ever (that would be selection on seen data).
- The recorder never reads a price dated after the decision session to make a decision; tests enforce it.
- Nothing here feeds a strategy, slot, gate or other prereg. Trial accounting: family `fwd_events`; at the final
  look one registry row per sub-test D, Q, L (`kind="exploration"`); audit re-runs are `kind="rerun"`.
- If the readout can't run on a look date, the look moves to the first day it can, with the cut-off unchanged.

## 6. Honest power
- **D:** about 50–100 qualifying one-day drops a year among the top 100 (mostly earnings days, clustered in
  sell-offs) → n ≈ 80–170 by the cut-off. Cross-event sd of CAR60 ≈ 15%; with clustering (design effect ≈ 2) the
  standard error is ≈ 1.6–2.4%, so t ≥ 2.0 needs a mean of about **+3.5% to +5%**. Against the prior (0 to +1%),
  power ≈ **5–15%**.
- **Q:** about 40–80 US IPOs a year reach $1 bn at the first close in normal markets (fewer in a closed window);
  after parsing losses n ≈ 50–120. CAR5 sd ≈ 9% → SE ≈ 0.8–1.3%, needing **+1.7% to +2.6%**; power ≈ **10–30%**.
- **L:** fewer complete windows (first trade by ≈ 2028-05) → n ≈ 35–90; CAR11 sd ≈ 10% → needs **−2.1% to −3.4%**;
  against Field-Hanka's −1% to −2%, power ≈ **10–35%**.
- The likely outcome is INCONCLUSIVE or FAIL by power, accepted: the log costs seconds a day and leaves a clean,
  untouched record for later decisions.
