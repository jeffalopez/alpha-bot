# Survivorship and Alpaca's historical universe

> **Last reviewed:** 2026-11-18 · **Re-verify by:** 2027-04-30 (2026-11-18 section: 2027-05-18)
> **Grade summary:** A (hands-on probes, re-probed 2026-11-01)
> **Related slots:** slot2, slot3, slot6 (stock universes)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Survivorship: does Alpaca have delisted stocks?" and "Alpaca historical universe data (delisted names, survivorship)". The first is the original probe, the second the deeper universe build; where they disagree, the dated Audit 2026-11-01 notes win.

## Survivorship: does Alpaca have delisted stocks?

**Researched:** 2026-10-31 (hands-on API test, paper keys) · **Re-verify by:** 2027-04-30

- `TradingClient.get_all_assets(status=inactive, us_equity)` returns about 19,160
  inactive assets, but about 16,300 of them are OTC/CUSIP-style junk (CVRs, escrows).
  It is **incomplete for well-known delistings**. XLNX, CELG, RHT, TIF, WORK and KSU
  are in it. **TWTR, FRC, SIVB, ATVI, BBBY, YHOO, LNKD, CTXS and ANTM are not**, and
  FB isn't either. SBNY shows as *active* (now OTC). So the asset list can't be the
  historical universe.
- **Historical bars DO exist for delisted symbols.** SIP daily bars with
  `Adjustment.ALL` came back for TWTR (to 2022-10-27), FRC (to 2023-04-28), SIVB (to
  2023-03-09, last close $106, so the wipe-out after the halt isn't in the bars), ATVI,
  XLNX, CELG (to 2019-11-20), BBBY (to 2023-05-02, $0.08), YHOO and LNKD. Renames show
  up under both symbols: FB to 2022-06-08, and META back to 2016.
- **Gotcha:** alpaca-py 0.44's `get_all_assets` crashes with a pydantic error on the
  new `TXSE` (Texas Stock Exchange) exchange value. Use `TradingClient(..., raw_data=True)`.
- *Audit 2026-11-01 (**A**, re-probed):* 19,160 inactive assets, 2,883 of them not OTC. TWTR, FRC, SIVB,
  ATVI, CTXS, ANTM and FB are missing; XLNX, CELG, TIF and KSU are present. The 0.44 `AssetExchange` enum
  has no `TXSE`, which fits the crash.
- **Implication:** prices for delisted names are available, so a survivorship-free
  backtest is possible. The *list* of what existed on each date has to come from
  elsewhere. Delisting returns aren't in the bars (e.g. SIVB): model the last price plus
  a delisting haircut.
- **Update 2026-10-31: the list now comes from EDGAR (`data/delisted.py`).** Hands-on, all
  free, SEC User-Agent required, ≤ 5 requests/s:
  - **Best source: the Insider Transactions Data Sets' `SUBMISSION.tsv`** (every Form 3/4/5:
    `ISSUERCIK`, `ISSUERNAME`, `ISSUERTRADINGSYMBOL`, `FILING_DATE`). That's 47 quarterly zips
    for 2015q1–2026q3, about 10 MB each, downloaded in under a minute; only a symbol summary
    is cached. Officers, directors and 10% owners of every US-listed operating company must
    file, so this gives **ticker by date** for nearly all of them. The symbol field is free
    text ("NYSE: XYZ", "brk/b", "N/A", typos), so we normalize it and require ≥ 2 filings
    and ≥ 0.5% of the CIK's filings. Insiders often report a share class (VIACA, PARAA),
    which a stricter share filter dropped.
  - **Coverage check:** XBRL frames `dei/EntityPublicFloat/USD/CY{year}Q2I` (every 10-K
    filer's public float) vs our CIKs: **98–99% of issuers with a float of $1B or more,
    and 98% at $100M or more, every year 2016–2022.** The misses are unlisted (Publix,
    non-traded REITs, commodity and crypto trusts), foreign (Shire), or Federal Home Loan
    Banks. Banks that file with the FDIC or the Fed instead of the SEC (FRC, SBNY) aren't
    in EDGAR at all.
  - **Dead or alive:** compare each (ticker, CIK) with today's `company_tickers.json`:
    *active* (same pair), *renamed* (CIK alive, other ticker), *gone*. Result for
    2016–2022: 10,953 rows, of which 3,905 active, 1,428 renamed, 5,620 gone. 5,011
    non-active rows have Alpaca raw bars.
  - **Shadow rows:** subsidiaries and operating partnerships file under the parent's
    ticker (T-Mobile USA as TMUS, Digital Realty LP as DLR, old Google Inc. CIK as GOOG),
    and some foreign filers quote another company's US ticker (AirXpanders as "AXP").
    Rows that overlap a live company's use of the ticker by more than 90 days are dropped.
  - **End reason** from per-CIK `data.sec.gov/submissions/CIK##########.json`. The
    `filings.recent.items` field lists 8-K items:
    - **1.03** (bankruptcy, from 18 months before to 1 year after the last insider
      filing) → bankruptcy;
    - **5.01** (change in control), DEFM14A/PREM14A, SC 14D9, SC TO-T or SC 13E3 → merger;
    - Form 15 or 25 only → deregistration.

    Counts for non-active rows: merger 2,139, renamed 2,133, deregistration 700, unknown
    420, bankruptcy 357. Pitfalls found:
    - filers mis-tick 1.03: Ping Identity 2022 was a buyout, so a merger proxy or tender
      offer filed *after* the 1.03 overrides it;
    - a wide window mislabels companies that emerged from Chapter 11 and were acquired
      later (WLL 2020 → 2022), hence 18 months;
    - companies that went bankrupt and relisted under the same CIK with a new ticker
      (FTR → FYBR, DNR → DEN, WFT) look "renamed", so renamed rows are re-checked for 1.03.
  - **Raw bars of bankrupt names sit under the final OTC "Q" ticker.** SIVB raw returns
    nothing; SIVBQ holds the listed history. `attach_bars()` falls back to `TICKERQ`.
    *Audit 2026-11-01 (**A**, probe): no longer true.* SIVB raw now returns the same 1,808 bars as SIVBQ
    (2016-01-04 → 2023-03-09, last close 106.04). The fallback is harmless, but don't rely on "raw returns
    nothing" to detect a bankruptcy.
  - **Not fixable from these sources:** when a company emerges from bankruptcy under the
    *same* ticker (CHK 2021, OAS, WLL), Alpaca shows one continuous instrument across
    the equity cancellation, and EDGAR shows one (ticker, CIK). The wipe-out is
    invisible.
  - Other free sources, not used: the EDGAR full-index quarterly filer lists have no
    tickers and include non-equity filers, so they only work as a coverage denominator.
    The public-float frames do that job better because they're equity issuers with a
    size. SEC's ticker files are current-only. Third-party delisting lists weren't
    evaluated (terms and reliability unknown).

Sources (2026-10-31): [Insider Transactions Data Sets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets) ·
[EDGAR APIs (submissions, frames)](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) ·
[Form 8-K items](https://www.sec.gov/files/form8-k.pdf) · SEC fair-access policy (User-Agent, ≤ 10 req/s):
[Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data).
Terms: public US government data, free to use; declared User-Agent required.

## Alpaca historical universe data (delisted names, survivorship)

**Researched:** 2026-10-31, by probing the API directly · **Re-verify by:** 2027-04-30

- **History starts 2016-01-04.** SIP daily bars requested from 2015 come back starting
  2016-01-04, so a 12-month signal can't trade before about January 2017, and a 60-day
  liquidity rank can't start before about April 2016. *(Audit 2026-11-01: **A**, re-probed. IEX bars
  start 2018-11-01. A batch with one unknown symbol still returns HTTP 400 `invalid symbol`, **A**.)*
- **Delisted tickers still have bars.** For example TWTR (to 2022-10-27), ATVI, CTXS, CERN,
  CELG, FRC (to 2023-04-28, at $3.51), SIVB (to 2023-03-09), MON, TWX, and LLL.
- **The asset list is incomplete for dead names.** `/v2/assets?status=inactive` lists about
  19.2k US equities. About 2.9k of them are on a listed exchange; the rest are OTC. It
  includes XLNX, CERN, CELG, KSU, TIF, RHT, AGN, and some `XXX_DELISTED` entries. It is
  **missing** many large delistings (TWTR, ATVI, CTXS, SIVB, FRC, MON, TWX, COL, LLL,
  DISCA, CBS, VIAC, ANTM). The corporate-actions endpoint (mergers, renames,
  worthless removals) has almost nothing before mid-2018 and is sparse until mid-2020.
- **Filler bars:** dead tickers are padded with **zero-volume bars repeating the last price**,
  sometimes for years (MON sat at 127.95 from 2018 to 2021). Drop bars with volume 0.
- **Ticker reuse:** the same ticker can carry two different securities back to back, e.g.
  MON (Monsanto, then a SPAC from 2021), LLL, CA, and FB (Facebook history, then a
  ProShares ETF). After removing filler bars, split on gaps longer than 30 days.
- **Renames:** with `adjustment=raw`, history sits under the *current* ticker (META raw
  starts 2016; FB raw returns nothing). With `adjustment=all`, the old ticker *also* returns
  the history (FB all = Facebook 2016–2022), so the same security can show up twice.
  Build the universe from raw bars, and de-duplicate tickers whose recent bars are identical.
  *Audit 2026-11-01 (**A**, probe), correction:* **FB raw now returns data too**: Facebook from 2016-01-04
  to 2022-06 (identical to META), then the ProShares ETF to today ($45, about 1k shares a day). So the same
  security appears under both tickers in raw as well. `dollar_volume_ranks` de-duplicates on the last
  5 bars at each date, and FB is now an active ARCA fund (non-common), so builds stay correct. Only the
  "FB raw returns nothing" fact was wrong.
- **Adjustment matters for filters:** `adjustment=all` prices are split- and
  dividend-adjusted. For example, NVDA on 2016-01-04 is $0.79 adjusted vs $32.37 raw. Use
  raw close for "price > $5" and raw close × raw volume for dollar volume. Use adjusted
  bars for returns.
- **API mechanics:** a multi-symbol request (we use 100 symbols per request) returns
  10,000-bar pages in symbol order. One unknown symbol (e.g. `CA_DELISTED`) fails the whole
  request with HTTP 400 `invalid symbol`.
- **Bad adjustments:** `adjustment=all` sometimes misapplies spin-offs and reverse splits.
  NVS on the 2019-04-09 Alcon spin-off shows −82% adjusted but −12% raw. CNX (2017), SRC
  (2018), DB (2017 rights issue), AA (2016), and APTV/DLPH (2017) are similar.
  `reconcile_adjusted()` fixes these days by matching the adjusted return to the raw return
  (7 cases). When the ticker itself passed to the spun-off company (ARNC 2020-04-01, RTX
  2020-04-03, DLPH, HRI, OCGN), it splits the series into two instruments (5 cases).
  Unadjusted *splits* (the adjusted series still jumps by a clean ratio, raw agrees) are a third
  case, repaired in the loaders since 2026-10-31 (`data/corporate_actions.py`) when Alpaca's
  corporate-actions feed confirms the split: only BIL 2017-11-30 in DEV.
  Spin-offs Alpaca **didn't** adjust at all (raw = adjusted, e.g. TNL 2018-06-01 −55%,
  EQT 2018-11-13) stay as losses, which is conservative.
  *✎ 2026-11-01 P9 (**A**, hands-on: Alpaca feed + raw prices, checked against Yahoo):* research now loads the
  `dq1` data-fixed panels by default (`data/panel_fixes.py`; `load_universe(fixes=None)` gives the panels as
  downloaded). The fixes cover three defect classes, DEV only. (1) Spin-offs and stock dividends Alpaca ignored
  or mis-factored are corrected from the corporate-actions feed (mid-2018 onward) plus a 22-event hand list:
  28 corrections in the top-2000 build, e.g. YUM 2016 −29.7%, TGNA −35%, PNR −33%, BGC −38%, UHAL −90%,
  SAN +58.5%. (2) Same-day ticker handoffs are cut into two instruments (BHVN 2022-10-04). (3) Late off-exchange
  prints taken as the daily close are replaced, when both minute bars and Yahoo confirm them: 690 cases, 418 of
  them in March 2020 (CCL 2020-03-12 −15% → −31%). Caveat (**A**): Alpaca's minute bars also miss some *genuine*
  official closing prints (BIIB 2016-12-19), so minute bars alone can't be the reference. Re-running SM-1, A1 and
  R2-1 changed no verdict (ΔSharpe ≤ 0.004) → [data_fixes_2026-11](../results/data_fixes_2026-11.md). Follow-up
  (`scripts/rerun_dq1.py`): 83 more Alpaca-data registry rows (every other family on these panels plus the SPY+BIL
  B1 family) re-run as `kind="rerun"`. No verdict changed. Paper-slot families moved by ≤ 0.006 Sharpe; the LightGBM
  ranker moved most (−0.05). The stock slots' bands moved by ≤ 0.6 pp (no rebuild) →
  [data_fixes_followup_2026-11](../results/data_fixes_followup_2026-11.md). Suspicious holdout-era jumps
  (AZN +103% 2026-02-02, MRNA +177% 2026-08-19, CTVA −84% 2026-10-01) haven't been
  investigated.
- **Build stats (top 500, data to 2026-10-30):**
  - 12,999 candidates: 5,164 active, 962 inactive listed, 246 inactive OTC "Q", 6,598 from
    corporate actions, 29 from `KNOWN_DELISTED`. 10,898 have data.
  - 1,183 names were in the top 500 at some point. 210 of them have since stopped trading.
  - Each year's monthly universes include this share of names that later died: 16% (2017),
    14% (2018), 11% (2019), 10% (2020), 8% (2021), 6% (2022).
  - First full universe is 2016-03-31.
  - Time: about 17 minutes and 1,137 requests from scratch (raw 8.5 min, adjusted 7 min),
    about 70 s from cache.
  - Residual leak: an old ETF segment that reused a ticker (RSX~20220304, VanEck Russia ETF)
    can't be caught by name.
- **Survivorship verdict (original build):** much better than a current-constituents list,
  but **not survivorship-free.** Dead companies were included only if Alpaca's inactive list,
  corporate actions (from 2018), or our hand-written `KNOWN_DELISTED` list named them. Small
  and mid-caps that died before 2018 were missing. Exchange and common-stock classification
  also come from today's asset metadata.
- **Update 2026-10-31: EDGAR-augmented `v2` build** (`data/delisted.py`, details in
  [Survivorship: does Alpaca have delisted stocks?](#survivorship-does-alpaca-have-delisted-stocks)).
  It adds 1,197 dead-ticker candidates from SEC Form 3/4/5 filings (14,196 candidates in
  total, 12,221 instruments with data). Cache: `universe_top500v2_2026-10-30.pkl`, loaded
  with `load_universe(tag="v2")`. The untagged default is unchanged.
  - **Top 500:** 1,218 names ever in the universe (+39 new, 4 marginal names pushed out),
    252 later dead (was 215). The new names are real 2016–18 large caps, e.g. BHI, TWC,
    SCTY, PNRA, KITE, MDVN, WFT, ENDP, CLVS, TSO, ETE. Later-dead share per year:
    2016 16.5→18.4%, 2017 16.1→17.0%, 2018 13.9→14.1%; 2019–2022 unchanged (11/10/8/6%).
    So the old top-500 gap was small and confined to 2016–17.
  - **Bigger universes had a real gap** (DEV month-ends, same rule, v1→v2):
    top 1000: 1,884→1,985 members ever, later-dead share 2016 20.7→25.1%, 2017 20.0→22.3%,
    2018 18.3→19.0%, 2019+ unchanged. Top 2000: 3,561→3,766 members, 2016 26.3→32.0%,
    2017 26.1→29.4%, 2018 25.6→26.9%, 2019 22.4→22.9%, 2020–22 within 0.3 pt.
    **Use `v2` for anything below the top 500 (small-cap, value, distress).**
  - Remaining gaps: banks that file with bank regulators rather than the SEC (FRC, SBNY),
    foreign issuers (Section 16 exempt: SHPG, ADRs), names with no Alpaca bars at all, and
    names whose Alpaca record is non-common by today's metadata. Example: **ET (Energy
    Transfer, "Common Units") is excluded by the `_NOT_COMMON` "Units" rule**, so it's
    missing after 2018-10 (ETE covers it before that). That's a pre-existing filter issue. *✎ 2026-11-18: fixed for future builds ([below](#research-defaults-delisting-haircut-by-end-reason-mlp-units-share-counts-2026-11-18)).*

Sources: direct API probes (`/v2/assets`, `/v2/stocks/bars`, `/v1/corporate-actions`) on
2026-10-31. Code in `src/alpha_bot/data/bulk.py` and `data/universe.py`.

## Research defaults, delisting haircut by end reason, MLP units, share counts (2026-11-18)

**Researched:** 2026-11-18 (code + cached data + 2 SEC probes; Shumway figures from a fresh search) ·
**Re-verify by:** 2027-05-18 · By Claude.

- **Delisting haircut by end reason (A, code).** `backtest/delisting.apply_delisting_haircut` already took an
  optional EDGAR classifier (SM-1 uses it). It now also takes `haircut_by_reason`; `EDGAR_HAIRCUTS` = **55% for an
  8-K Item 1.03 bankruptcy**, 30% (`DEFAULT_HAIRCUT`) for the price / Q-ticker / known-bankruptcy rules without a
  mapped reason, 0 for a merger. `edgar_end_reason` is the fail-soft lookup. Why 55%: Shumway-Warther (JF 1999)
  find that a −55% return corrects CRSP's missing performance-related Nasdaq delisting returns; Shumway (JF 1997)
  shows those returns are large and negative on NYSE/AMEX too (B: abstracts read; the often-quoted NYSE/AMEX "−30%"
  is the source of our default but was not re-found in the abstract, unverified). A bankruptcy confirmed by an
  8-K is the clearest performance delisting, so it gets the Nasdaq-size haircut; SIVB's last print ($106) shows a
  last listed price can be far above recovery.
- **Decision (Claude): every NEW pre-registration on Alpaca stock panels uses the v2 survivorship build and the
  EDGAR haircut** (`load_universe(n, tag="v2")` / `tag="v2_2000"`; prereg front-matter
  `data: {source: alpaca_universe, universe_size: 500, universe_tag: v2, delisting: edgar}`, read by the research
  runner through `research.load_research_panels(tag=, delisting=)`). Why: v2 adds the EDGAR dead tickers (the
  2016–17 top-500 gap, the large top-1000/2000 gap) at no cost, and an end-reason haircut is strictly better
  evidence than the price rule. **The code defaults stay v1 / uniform 30%** so every logged registry row and
  every paper slot's evidence reproduces bit for bit; switching the default would silently change every rerun.
  A rerun of an old spec keeps its old data; only new hypotheses get the new defaults.
- **MLP "Common Units" fixed (A, code + Alpaca asset list 2026-11-18).** `_NOT_COMMON`'s blanket `\bUnits?\b`
  dropped ET (Energy Transfer LP Common Units) after 2018-10 and every other MLP/LLC whose common equity trades
  as units. Units are now allowed when they are "Common Units", "Limited Partnership Units", "Units representing
  limited partner interests" or an LP/LLC's "Class A Units"; SPAC units, IPO units, trust units, equity-unit
  bundles and preferred units stay excluded. On today's asset list this re-admits 14 active (ET, PAA, PAGP, SUN,
  USAC, ARLP, KRP, BIP, OZ, ...) and 13 inactive names. Effect: future universe builds only; the cached builds
  (and every logged result) are unchanged until a universe is rebuilt.
- **Still invisible (documented limits, no cheap fix):** banks that file with bank regulators rather than the
  SEC (FRC, SBNY: no EDGAR filings at all, so no end reason; the price rule and `KNOWN_BANKRUPTCIES` cover the big
  ones) and same-ticker bankruptcy emergences (CHK 2021, OAS, WLL: one continuous Alpaca series and one EDGAR
  (ticker, CIK) across the equity cancellation). A fix would need a CRSP-style delisting file (paid) or a
  hand list; `KNOWN_BANKRUPTCIES` is that hand list for large names.
- **Share counts (A, probe + cached data).** In the top 1000 of the v2_2000 build (DEV, every 3rd month-end)
  12% of instrument-months have no cover-page `shares_out`: 81 foreign 20-F/40-F filers (711 of 27,558) and 235
  domestic names (2,602), mostly multi-class filers (META, MA, V, BRK, CMCSA, UPS, F, LEN, NKE, FOXA, Z, UA...).
  companyfacts drops dimensional facts; a probe of META's 2026-10 10-Q confirms the per-class
  `dei:EntityCommonStockSharesOutstanding` (Class A 2,214M, Class B 342M) is in the filing's XBRL instance
  (`*_htm.xml`), reachable under SEC fair access (2 requests per filing, about 1 MB each). **Not built:** the 235
  names × ~28 periodic filings 2016–22 ≈ 13k requests and several GB, and pre-2019 filings use a different
  instance layout. A *total* share count is already reachable from companyfacts:
  `WeightedAverageNumberOfSharesOutstandingBasic` (all classes), the fallback R2-1 (`round2.share_events`) and
  TMB-I use. Per-class counts only matter for class-level caps (BRK.A vs BRK.B), which no signal needs. **20-F /
  40-F filers report ordinary shares, not ADSs** (the ADS ratio is not in companyfacts), so their caps are off by
  the ratio: exclude them (as TMB-I does; they are outside CRSP share codes 10/11 anyway). The cap sanity checks
  TMB-I wrote (cap in [$50M, $4T]; median dollar volume between 0.01% and 50% of cap, which catches 1,000× unit
  errors like VSLR 2020-08) and the foreign-filer test now live in `data/share_counts.py` for every cap-based
  signal.

Sources (2026-11-18): [Shumway 1997, JF 52(1)](https://econpapers.repec.org/RePEc:bla:jfinan:v:52:y:1997:i:1:p:327-40) ·
[Shumway & Warther 1999, JF 54(6)](https://ideas.repec.org/a/bla/jfinan/v54y1999i6p2361-2379.html) · EDGAR Archives
filing index + instance probe (META 0001628280-26-066773) · Alpaca `/v2/assets` (paper keys, read-only).
