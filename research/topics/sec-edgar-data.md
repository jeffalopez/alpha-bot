# SEC EDGAR fundamentals, insider data and Lazy Prices text signal data

> **Last reviewed:** 2026-11-22 (semiannual-reporting proposal) · **Re-verify by:** 2027-04-30 (semiannual rule status: 2027-02-28)
> **Grade summary:** A for SEC endpoint facts (re-read and probed); Lazy Prices literature B
> **Related slots:** slot3 A1, slot6 SM-1 (fundamental inputs)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "SEC EDGAR free fundamentals and insider data" and "Lazy Prices signal data (10-K text similarity)".

## SEC EDGAR free fundamentals and insider data

**Researched:** 2026-10-31 · **Re-verify by:** 2027-04-30

- `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json` returns every XBRL
  fact a company has reported (balance sheet, income statement). The CIK must be
  zero-padded to 10 digits. A submissions endpoint lists filings.
- Free, with no API key. A **User-Agent header with contact info is required**, and
  missing it returns 403. The rate limit is **10 requests per second**, and going over it
  can get your IP blocked.
- We still have to handle ticker → CIK mapping, amended filings, and point-in-time
  correctness (use the *filing date*, not the period end, to avoid look-ahead).
- **Update 2026-10-31 (hands-on, built `data/edgar.py`):**
  - companyfacts keeps each fact once **per filing** that reported it (`accn`, `form`,
    `filed`), so comparatives and restatements show up again under later filing dates.
    That makes it point-in-time usable: take the latest `filed <= date` per period.
    `filed` is a date with no time of day, and filings often land after the close, so
    we lag by 1 day by default.
  - 10-Q income lines come as 3-month and YTD figures, but cash-flow lines are **YTD
    only**. TTM = last FY + current YTD − prior-year YTD handles both.
  - Tag drift is real: AAPL moved `SalesRevenueNet` → `RevenueFromContractWith...`
    around 2018. JPM's 10-Qs use `RevenuesNetOfInterestExpense` after 2014 while its
    10-Ks use `Revenues`. Banks have no `GrossProfit` or `CostOfRevenue`.
  - **The ticker map is not point-in-time.** `company_tickers.json` lists only current
    registrants. In 2026 **XOM moved to a new holding company (CIK 2115436, "ExxonMobil
    Holdings Corp", first filing 2026-08-03)**, so the ticker map no longer finds old
    Exxon (CIK 34088). We handle it with `PREDECESSOR_CIKS`. Delisted companies are
    missing entirely, so pass their CIKs explicitly.
  - **Insider data: use the bulk "Insider Transactions Data Sets"**
    (sec.gov/data-research/sec-markets-data/insider-transactions-data-sets). That's one
    zip per quarter, 2006q1 → latest (2026q3 as of today), about 13 MB each, holding
    SUBMISSION, REPORTINGOWNER, NONDERIV_TRANS, FOOTNOTES, etc. as TSVs. That's about
    47 downloads for 2015+, versus millions of per-filing XML fetches. Zip URLs moved
    from `/files/structureddata/...` to `/files/datastandardsinnovation/...` in 2026q2,
    so scrape the links from the listing page. Dates look like `31-JAN-2024`.
  - The data has no acceptance time of day, only `FILING_DATE`. **The latest quarter
    lags**: the bulk set is published after quarter end. For the current quarter we
    built `data/form4_live.py` (next bullet).
  - **Update 2026-10-31 (hands-on, built `data/form4_live.py`): live Form 4 feed.**
    - Discovery: `https://www.sec.gov/Archives/edgar/daily-index/YYYY/QTRn/master.YYYYMMDD.idx`
      (`CIK|Company|Form Type|Date Filed|File Name`). The dir's `index.json` lists the
      published days, and there's no file on weekends or holidays. Each day's file is
      posted at about **10 pm ET** that day (`last-modified`), so a pre-open run on D+1
      sees all of D. A filing is listed once per filer (the issuer plus each reporting
      owner), so de-dupe on the accession in the path. "Date Filed" equals the bulk
      `FILING_DATE`. In late Sep 2026, per-day accession counts matched the bulk
      SUBMISSION Form 4/4-A counts. Volume is about 300–700 unique Form 4/4-A a day,
      with spikes (1,502 on 2026-10-02).
    - Fetch: the full submission `edgar/data/<cik>/<accession>.txt` (one request,
      about 5–20 KB) contains the `<ownershipDocument>` XML inside `<XML>` tags. It also
      has `<ACCEPTANCE-DATETIME>`, which we don't use yet. The submissions API isn't
      needed. The cost is one request per filing, so at ≤5 req/s a day takes about
      1–2 minutes (300–600 filings) and up to about 5 minutes on spike days. The index
      itself takes under a second. Passing `issuer_ciks=` fetches only filings that
      list the universe's CIKs.
    - **Bulk conventions** (from SEC's data-set readme, checked against the 2026q3
      TSVs): relationship = comma-joined `Director,Officer,TenPercentOwner,Other`;
      `RPTOWNER_TITLE` = `officerTitle` (and `otherText` goes to `RPTOWNER_TXT`); `*_FN`
      = cited footnote ids joined by `", "`, with `transactionCoding` footnotes going to
      `EQUITY_SWAP_TRANS_CD_FN`; dates as `DD-MON-YYYY`; `AFF10B5ONE` copied verbatim
      (`0/1/true/false`). **Numbers are stored rounded to 2 decimals** (price 63.167 →
      63.17), and we round half-up to match, which the cross-source amendment de-dupe
      needs. FOOTNOTE_TXT and REMARKS are VARCHAR(4000).
    - **Validation**, 2026-09-14 → 09-30 (13 index days, 5,722 Form 4/4-A
      filings, about 1,170 s to fetch at about 4.9 req/s, 0 failures, every filing had
      XML):
      **5,225 of 5,225 bulk P/S rows reproduced (100%), with 0 extra rows.** Code,
      dates, shares, price, value, the 10b5-1 flag, and the CEO/CFO and officer/director
      flags match on every row. 88.6% of rows are identical in all 28 columns, and
      99.5% once co-owner tie-breaks are excluded. The remaining differences are all
      bulk-side:
      1. **Co-owner tie-break** (571 rows, 77 filings): joint filings by several
         equally ranked owners (fund families, 10% groups). SEC's bulk REPORTINGOWNER
         row order is arbitrary (the same owner set appears in three different orders
         across three filings), and `parse_form345` takes the first. The live feed takes
         the first owner in the XML. This changes `owner_cik/name` and sometimes
         `relationship`/`is_ten_pct_owner`, never the trade.
      2. Bulk CSV-quoting artifact in `security_title`, e.g. `"Common Stock (""CS"")"`
         (15 rows).
      3. One bulk filing whose owner titles are attached to the wrong owners (11 rows).
    - **Timings** (5 req/s):
      - **Backfill** of 2026-10-01 → 10-30 (21 index days, 9,314 filings, 6,340 P/S
        rows): 1,955 s, 0 failures. That's a one-time job.
      - **Daily incremental run** (1 new day of 318 filings): 68 s.
      - **No-op re-run:** 0.3 s. Parsed trades are memoized per day, and a cold
        re-parse of the month takes about 20 s.
      - **Full bulk 2015+ plus feed** (`load_insider_trades_live`): about 20–40 s for
        edgar's bulk load, plus about 15–30 s to combine, which is mostly
        `edgar.flag_routine` over 1.3M rows.
    - Implication: the live feed is a faithful continuation of the bulk set, so signals
      computed on bulk + live match bulk-only logic. When SEC publishes the next
      quarter's bulk set, `load_insider_trades_live` switches those days to bulk
      automatically.
  - **10b5-1:** `SUBMISSION.AFF10B5ONE` (filing-level checkbox) exists only from
    about April 2023 (the SEC rule amendments). Earlier years need footnote text. We
    link footnotes to transactions via the `*_FN` columns and skip "not pursuant to"
    phrasing. Flag rates: about 58% of sales and 9% of purchases in 2024q1, versus 44%
    and 3% in 2015q1, when only footnotes were available. Pre-2023 plan coverage is
    therefore incomplete.
- **Update 2026-10-31 (built `data/events.py`, EDGAR event harness):**
  - `full-index/{year}/QTR{q}/master.gz` (about 3 MB per quarter) lists every filing under
    **every party** (a 13D appears under both filer and subject), so roles need the
    submission's SGML header (SUBJECT COMPANY / FILED BY).
  - The header's `ACCEPTANCE-DATETIME` is **Eastern local time**. The submissions JSON
    `acceptanceDateTime` ends in "Z" and **really is UTC** (checked on the same filing:
    11:19:30 ET = 15:19:30Z).
  - Submissions JSON keeps about the last 1,000 filings in `recent`. Older ones are in
    `CIK…-submissions-NNN.json` files listed under `filings.files`. 8-K `items` (e.g.
    "5.02,9.01") are there for all years.
  - EDGAR full-text search (`efts.sec.gov/LATEST/search-index`) covers 2016–2022. It accepts
    comma-separated `ciks` (60 per query works) and occasionally returns an error body
    without `hits` (retry).
  - ASU 2014-15 put "substantial doubt … going concern" boilerplate into most 2016–17 10-Ks, so
    a hit needs sentence-level verification.
  - 8-K headers (E-FRI8K, 2026-10-31): fetching the first 8 KB of `edgar/data/{cik}/{accession}.txt`
    gives ACCEPTANCE-DATETIME. For 8,323 8-Ks of top-500 issuers (2016–22) it agreed with the
    submissions-JSON `acceptanceDateTime` (UTC → Eastern) to within 1 second every time, so the JSON
    time is a safe substitute. The fetch ran at about 3 per second (about 50 minutes).
  - Item 2.02 8-Ks (E-PEAD8K, 2026-10-31): the 1,145 top-500 issuer CIKs filed 26,149 of them in
    2016–22. 13,768 were near a universe-membership date, and their headers again matched the JSON time
    to within 1 s every time. Four threads behind one shared 4.5 req/s limiter fetched 12,741 new
    headers in about 49 minutes. About half are accepted before 09:30 ET and half after 16:00; only 4%
    are accepted during market hours.
  - companyfacts `EarningsPerShareDiluted` (unit `USD/shares`): facts filed before a stock split stay
    on the old per-share basis, while later filings restate the comparatives (AAPL 4:1 in 2020). Any
    point-in-time EPS series needs a split factor (`data.events.split_factor`).
  - Volume and time: SC 13D initial filings run about 1,300 a year. Fetching all 9,021
    (2016–22, first 600 KB each) took about 33 minutes at 5 req/s.
- **Implication:** fundamentals and insider signals are free and point-in-time. The
  insider signal also needs a "routine trader" filter (Cohen-Malloy-Pomorski), which we
  compute from the same data.
- **Audit 2026-11-01** (SEC pages re-read, plus 8 polite requests):
  - 10 req/s and the declared User-Agent are **A**: a request without a UA got 403. companyfacts rows
    carry `accn, filed, form, fp, fy, frame, start, end, val` (**A**). XOM → CIK 2115436 (**A**).
    Insider zips: 2026q1 is under `/files/structureddata/`, 2026q2+ under `/files/datastandardsinnovation/` (**A**).
  - Daily index posted at about 22:00 ET: **A**. The master files for 10-28, 10-29 and 10-30 have
    `last-modified` 02:01 GMT, which is 22:01 EDT. SEC says "updated nightly starting about 10:00 p.m."
  - **Added (B):** SEC's page says submissions that begin after **17:30 ET** are disseminated the next
    business day, but **Forms 3/4/5 have a 22:00 cutoff**. So a Form 4 dated D can be accepted as late as
    22:00 on D, and a 10-K accepted on the evening of D is dated D+1 (later, so no leak). The 1-day
    `lag_days` default covers both.
  - Correction: the submissions JSON holds "at least one year **or** 1,000 filings, whichever is more", not
    "about the last 1,000" (**B**). The bulk `companyfacts.zip` and `submissions.zip` are rebuilt nightly
    at about 03:00 ET (**B**). The API updates in under a minute.
- *✎ 2026-11-18 (FP1, **A**, own data):* the DEV fundamentals caches were rebuilt with the staleness-fixed
  `fundamentals_panel` (3,519 of 91,449 rows had kept > 15-month-old values; 0.3–0.6% of ranked cells changed); no
  verdict changed. Companyfacts has no dimensional facts: per-class share counts (META A/B, ...) are only in each
  filing's XBRL instance (`*_htm.xml`, probed) → [fundamentals_panel_fix_2026-11](../results/fundamentals_panel_fix_2026-11.md),
  [survivorship-universe → share counts](survivorship-universe.md#research-defaults-delisting-haircut-by-end-reason-mlp-units-share-counts-2026-11-18).

Sources: [arkolith EDGAR API guide](https://arkolith.com/blog/sec-edgar-api-guide) ·
[edgartools docs](https://edgartools.readthedocs.io/en/latest/configuration/) ·
[Kestra companyfacts plugin](https://kestra.io/plugins/plugin-edgar/sec-edgar-xbrl/io.kestra.plugin.edgar.xbrl.companyfacts) ·
[SEC Insider Transactions Data Sets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets) ·
[Data set readme (PDF)](https://www.sec.gov/files/insider_transactions_readme.pdf) ·
[EDGAR daily index](https://www.sec.gov/Archives/edgar/daily-index/) (hands-on, 2026-10-31)

## Weekly research scout 2026-11-22: semiannual reporting proposal

**What [A, SEC fact sheet for Release 33-11414, read 2026-11-22]:** proposed 2026-05-05 (FR 2026-05-07, file
S7-2026-15). Companies could elect, by a check box on the 10-K cover (or S-1/S-3/S-4/S-11/Form 10), to file **one
semiannual report on a new Form 10-S** instead of three 10-Qs; same content as a 10-Q but for six months,
auditor-reviewed, due 40/45 days after the half. Quarterly 10-Q stays the default.
**Status [B, Skadden 2026-09-24 and other law-firm notes]:** comments closed 2026-07-06 with 200,000+ letters, the most
ever, mostly opposed; no final rule or vote as of the latest notes found; commentators expect adoption in time for
calendar-year companies to use it as early as FY2027 (others say elections from 2028). 8-K Item 2.02 applies only if a
company still releases quarterly results; many are expected to keep quarterly releases. One mega-cap pharma said it
would opt in.
**What it means for the bot:** no effect on DEV/holdout data (all pre-2027). Live and forward pipelines hard-code
10-Q form types (`data/edgar.py` PERIODIC_FORMS, `data/edgar_filings.py` FORMS, `data/top100.py`,
`strategies/round2.py`, `data/events.py` EPS_FORMS, `research/ai_scores.py` KINDS), so a semiannual filer would
silently lose two interim fundamentals updates a year and its 10-S text would not be scored (FWD-AI-1/2). Quarterly
TTM sums would also mis-add a six-month period. Backlog (docs/BACKLOG_LATER.md): if a final rule is adopted, add
`10-S`/`10-S/A` as periodic forms, handle 6-month duration facts in TTM math, and flag opt-in names. Re-check the rule
status by 2027-02-28.
Sources: [SEC fact sheet 33-11414](https://www.sec.gov/files/33-11414-fact-sheet.pdf) ·
[Proposing release (PDF)](https://www.sec.gov/rules/proposed/2026/33-11414.pdf) ·
[Federal Register 2026-05-07](https://www.federalregister.gov/documents/2026/05/07/2026-09095/semiannual-reporting) ·
[Skadden 2026-09](https://www.skadden.com/insights/publications/2026/09/insights-september-2026/sec-semiannual-reporting)

## Lazy Prices signal data (10-K text similarity)

**Built:** 2026-10-31 (our own data build, no web search; the method comes from the
*Timing, allocation, ML, and intraday* row below and Cohen, Malloy & Nguyen, JF 2020) ·
code `data/filing_text.py` · **signal data only: no backtest, no forward returns looked at,
0 trials logged.** Round 2 has to pre-register one spec first (ISSUES.md backlog).

**What it is:** for every 10-K, how similar the text is to the same firm's 10-K a year
earlier (270–450 days back). The paper (10-Ks and 10-Qs, 1995–2014) finds that low similarity
predicts underperformance: up to 188 bp/month long-short alpha, arriving slowly through later
news, earnings and bankruptcies, with no announcement effect [B: no post-publication OOS test
found]. ✎ Audit 2026-11: the abstract singles out changes in **executive (CEO/CFO) language,
litigation and Risk Factors**; MD&A (Item 7) is not named, so `cos_tfidf_7` is our extension
([NBER w25084](https://www.nber.org/papers/w25084)). Measures, each for the full document,
Item 1A, and Item 7: `cos_tf`, `cos_tfidf` (IDF from **documents accepted strictly before**
the current one), `jaccard`, `edit` (sentence-level diff ratio, the "simple similarity"),
and `len_chg` (log length ratio). Tokens are lowercase words of ≥ 2 letters, with numbers
and about 130 stop words dropped, so restated figures don't count as text changes.

**Point-in-time:** a score is usable from the filing's acceptance date (New York time) + 1
day. It's forward-filled to the next 10-K and dropped after 456 days. A newer 10-K with no
comparable prior hides the older score (NaN), rather than letting it show through. The
holdout guard refuses any filing filed or accepted on or after 2023-01-01, both when
listing and before every download.

**Build (full, not a subset):** 999 instruments ever in the top-500 by 2022 → 964 CIKs (868
via Form-4 issuer CIKs, 105 via the ticker map, 5 manual, 21 unresolved) → 889 CIKs with
10-Ks → **7,596 10-Ks filed 2013–2022, 0 download errors, 6,680 scored year-over-year
pairs.** It took 68 minutes to fetch (≈ 1.9 filings/s at ≤ 5 req/s, 4 threads) and 4 minutes
to score. Cache: 1.3 GB in `~/alpha-bot/data/cache/edgar/text/` (gzipped stripped text +
features, no raw HTML). Rebuild or resume with
`PYTHONPATH=src .venv/bin/python -m alpha_bot.data.filing_text all`. Cached filings are
skipped; bump `TEXT_VERSION` to re-extract without re-downloading.

**Extraction success** (share of 10-Ks where the section was found rather than falling back
to the full text): **Item 1A 98.9%, Item 7 97.5%**, flat across 2013–2022 (1A 98.6–99.1%,
Item 7 96.6–98.4%, improving over time). The fixes that mattered: ignoring running page
headers ("Item 1A. RISK FACTORS (Continued)"), "ITEM" on its own line, and fetching
**Exhibit 13** when MD&A or risk factors are incorporated by reference (banks such as USB, and PM
2013–14). Remaining failures: cross-reference-index formats (e.g. ILMN MD&A), MD&A
incorporated from an exhibit that isn't typed EX-13 (MOS), and stray characters in headers.
The `ok_1a` / `ok_7` columns flag pairs where both years were extracted natively.

**Coverage** (share of month-end top-500 members with a score): 2016 90.4%, 2017 91.2%,
2018 91.6%, 2019 91.7%, 2020 90.8%, 2021 89.6%, 2022 91.9%. With both sections natively
extracted: 84–88%. Missing member-months (41,000 total): foreign filers with no 10-K
(20-F/40-F) 3.8%, latest 10-K has no prior-year 10-K (IPOs, spin-offs, de-SPACs) 2.3%, no
10-K yet or stale 1.9%, no CIK 0.9%.

**Descriptive diagnostics (no returns):**
- Similarity is high and left-skewed, as in the paper. Median (10th percentile):
  `cos_tf_full` 0.988 (0.961), `cos_tfidf_1a` 0.970 (0.850), `cos_tfidf_7` 0.947
  (0.835), `edit_full` 0.644 (0.376). TF-IDF spreads the cross-section more than raw TF.
- The extreme lows are genuine: de-SPACs (shell 10-K vs operating-company 10-K: SOFI, LCID,
  SPCE), mergers (FTI), and Realty Income's property schedule. Only 1.3% of pairs have
  `cos_tf_full` < 0.9.
- Measures are related but distinct (Spearman): `cos_tf_full`/`cos_tfidf_full` 0.81;
  `cos_tfidf_1a`/`cos_tfidf_7` 0.39; edit vs cosine 0.2–0.4; `len_chg` ≈ 0 with all of them.
- Year-over-year persistence (same firm, consecutive pairs): `cos_tfidf_1a` 0.39,
  `cos_tfidf_7` 0.44, `edit_full` 0.55, `len_chg` 0.08. "Changers" partly persist, so the
  signal turns over slowly (once a year per firm, ~0.4 rank autocorrelation).
- Mean monthly cross-sectional Spearman vs our other signals: gross profitability +0.09 to
  +0.11, net issuance +0.06 to +0.12, accruals ≈ 0, SUE ≈ 0.02. It's nearly orthogonal to
  our existing inputs, which is what an add-on needs. Diversifying, not redundant.
- Reproduce: `PYTHONPATH=src .venv/bin/python scripts/lazy_prices_diagnostics.py`.

**Limitations:**
- 10-Ks only. The paper also uses 10-Qs (phase 2 in the backlog).
- The IDF corpus is "our universe's filings so far": it includes firms that only *later*
  enter the universe. The text itself was public at the time, so this leaks no
  information, just a slightly different corpus.
- Filing lists come from today's `submissions` JSON (filings never disappear, so this is
  safe). The CIK map uses Form-4 history.
- 10-K/A amendments and 10-KT transition reports are ignored.
- The first 10-K after an IPO has no prior, so there's no score in a firm's first public
  year.
- Section rules are regex heuristics. ~1–2.5% fall back to the full text (flagged). A few
  "found" sections may be imperfect spans; the longest-span rule favors the body over the
  table of contents.

**Item 1 (Business) added 2026-10-31 (TEXT_VERSION 6, for Freakonomics X1/X2):** re-extracted locally
from the cached text (no downloads; v5 docs keep their appended Exhibit 13). It's natively found in 95.6%
of 10-Ks. Its term counts are stored in the feature files under key `"1"`, and it is not
year-over-year scored. The 1A/7 spans and the scores file are unchanged.

**Tested 2026-10-31 (R4-1): ❌ FAIL.** 3-month IC +0.010 (Newey-West t 1.2), Q5−Q1 ≈ 0, and the
A1 exclusion overlay adds +0.02 Sharpe (PSR 0.60). See *Our backtest results → Round 4*. DEV
has now seen this signal's returns.

**Implication for round 2 (written before the test):** pre-register **one** measure and **one** use before looking at
returns. Suggested: `cos_tfidf_1a` (fall back to `cos_tfidf_full` when `ok_1a` is false),
used to exclude or underweight the bottom quintile inside the S1 quality strategy, on a monthly
rebalance. Count it in the trial registry. Sweeping 5 measures × 3 sections would be 15
trials against a ~5-trial DEV budget.
