# Alternative-data and behavioral edges

> **Last reviewed:** 2026-11-01 (short-interest data check 2026-11-02, re-verify 2027-05-01) · **Re-verify by:** 2027-11-01 (yearly)
> **Grade summary:** mostly B (peer-reviewed, gross); several C; our alt-data tests FAILED
> **Related slots:** slot2 STMOM (behavioral), none else (exploration)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Unconventional and alternative-data edges (exploration scouting)" and "Behavioral and pattern-recognition edges (round-2 scouting)".

## Unconventional and alternative-data edges (exploration scouting)

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check yearly.
**Audit 2026-11:** key numbers re-checked on primary pages (abstracts/journal pages; PDF bodies
not parsed); corrections marked ✎, grades [A/B/C] inline (A = peer-reviewed + replicated/OOS).

- **⚠️ Alpaca may charge $100 per client per voluntary corporate action** (Broker API
  docs; check whether it applies to the Trading API). If so, it kills odd-lot tenders and
  small SPAC redemptions.
- **Congressional trading:** average members are uninformed and lag the index (Chen &
  Sacerdote 2026; Eggers-Hainmueller), but **leaders beat matched peers by about 47
  pp/yr after taking the role** (Wei & Zhou 2025). NANC beat SPY 2023–26, but with a beta
  of 1.16 and mega-cap tech; that's mostly beta. Disclosures lag up to 45 days, and
  usage terms restrict scraping. [Wei-Zhou, Chen-Sacerdote: NBER WPs, C; Eggers-Hainmueller J. Politics 2013, B]
  - ✎ **Our test, CG-1 (2026-11-01, exploration, DEV 2016–22, House only): ❌ FAIL, 8 of 9 bars.** Leaders'
    (Speaker, floor leaders, whips, standing-committee chairs/ranking members) common-stock purchases from parsed
    e-filed PTRs, top-1000 names, bought at the open after the **filing** date: net CAR₁₂₆ vs SPY +0.18 % (t 0.26,
    n 761); all members +0.08 % (n 6,444). EW "recent leader buys, else SPY" portfolio: excess-of-T-bill Sharpe
    0.57 vs SPY 0.63, 3-factor (SPY, IWM−SPY, XLK−SPY) alpha +0.8 %/yr (t 0.39), PSR 0.30. Only 11 leaders traded,
    6 make 95 % of events. Pelosi-only (30 events, post-hoc) CAR₁₂₆ +6.6 % (t 1.8): tiny, tech-heavy, not a test.
    **Copy-after-disclosure doesn't work on this data [our result, C].**
    Results: [explore_congress_leaders](../results/explore_congress_leaders.md).
  - **Data (fresh check 2026-11-01 · re-verify 2027-11-01):** House Clerk bulk index
    `disclosures-clerk.house.gov/public_disc/financial-pdfs/<Y>FD.zip` (PTRs from 2015 only; 2012–14 zips list
    none) + PTR PDFs `.../ptr-pdfs/<Y>/<DocID>.pdf` (DocID 2… = e-filed text, parsable; 8…/9… = scanned images,
    ≈ 40 % of 2015–18 filings, ≈ 17 % of 2020–22). Leadership roster: GPO Congressional Directory on govinfo
    (`www.govinfo.gov`, `api.govinfo.gov`). Senate eFD needs an in-session legal attestation (skipped). **5 U.S.C.
    app. § 105(c) bars use "for any commercial purpose"** except by news media: a legal question before any live use.
    Median disclosure lag 28 days, p90 137, 17 % past the 45-day limit. Hosts for an allow-list:
    `disclosures-clerk.house.gov`, `www.govinfo.gov`, `api.govinfo.gov`.
- **13F copying:** ✎ best ideas beat the market by ≈ 1–2.5% **per quarter** in the
  Cohen-Polk-Silli paper (strongest in illiquid, unpopular stocks; small funds' best ideas
  beat large funds' by ≈ 15%/yr) [B]; the "2.8–4.5%/yr" was a vendor blog figure. A
  1,500-fund study finds the edge decayed. GURU returned 11.8%/yr over 10 years, likely below SPY.
- **Activist 13D filings:** ≈ +7% at announcement, +7–8% over ±20 days, no reversal
  within a year (Brav-Jiang-Partnoy-Thomas JF 2008) [A]. **The SEC rule adopted 2023-10-10
  (effective ≈ 2024-02-05) cut the filing deadline from 10 days to 5 business days** [A],
  an untested natural experiment.
- **Short-seller report targets:** ✎ ≈ −4% to −7% around the announcement, drifting to
  ≈ −12% to −22% over 3–6 months (Appel-Bulka-Fos; Paugam-Stolowy-Gendron) [B]; the old
  "−11% in 3 days" isn't in the cited source. For a long-only bot, use them only as a veto.
- **Free alternative data:**
  - **Wikipedia pageview changes** (free API since Oct 2015) give unexplained alphas
    over 2016–2023 (✎ primary: Pyun, SSRN 2025, short-lived, weekly > monthly) [C].
    The best free attention signal.
  - Google Trends isn't reproducible. WallStreetBets lost predictive power after
    Jan 2021.
  - **Technology links** (patent similarity, Lee et al. JFE 2019): 117 bps/month, t = 5.47
    ✎ **equal-weighted**; value-weighted 69 bp (t 3.19), strongest in low-attention stocks [B].
  - Customer momentum decayed after publication. Auditor resignations (8-K 4.01)
    precede drift.
- **Special situations:** SPAC open-market arbitrage is about T-bill + a little
  (✎ redemptions typically 75–95%; the "99.6% median" is unverified) [C]. Merger arbitrage
  is about 4%/yr excess after costs with a short-put payoff (Mitchell-Pulvino 2001) [A]; the
  live ETF MNA did about 2.7%/yr. CEF discounts mean-revert (half-life about 7.7 months,
  Patro-Piccotti-Wu) [B]. ✎ The index effect is **gone** (Greenwood-Sammon JF 2025: deletions
  −16.1% in the 1990s → −0.6% in 2010–20; additions 7.4% → < 1%) [A]; "reversed" overstated. Spin-offs: Alpaca adjustments
  are unreliable.
- **Macro:** Goyal-Welch-Zafirov 2024 find most equity-premium predictors fail out of
  sample, and a handful survive. VRP evidence is mixed. Cross-asset carry is strong but
  futures-based.
- **Options on Alpaca:** Level 1 (covered calls, cash-secured puts) works in paper.
  Index options (SPX/XSP etc.) are live in the Trading API (✎ launch date ambiguous in
  sources, 2026). **Historical options data exists only from Feb 2024** (docs) [A], so skew
  signals can't be backtested. Cboe PUT index: Sharpe 0.67 vs 0.47 over 1986–2015 (Cboe) [A];
  ✎ the 2007–2025 "0.49 vs 0.60" is our own calculation from the Cboe CSV, not a published
  figure. Either way the edge has eroded.

**Free data for ideas #3 and #5 (checked 2026-10-31, fresh probing; re-verify by 2027-04-30):**
- **SEC Form 13F data sets:** quarterly zips (by *filing* quarter) from **2013q2**; since 2024
  they cover irregular 3-month windows (e.g. `01jun2024-31aug2024`). ~40 MB per quarter, TSVs
  SUBMISSION/COVERPAGE/SUMMARYPAGE/INFOTABLE with `FILING_DATE`. `VALUE` is in $ thousands
  before 2023-01-03, dollars after. **Data quality:** some filers report VALUE in dollars or
  mistype share counts (one Noble Corp row had 145 bn shares), and convertible bonds appear
  as SH rows, so aggregates need a median-price filter and an equity-CUSIP filter.
- **OpenFIGI v3 mapping, keyless:** 25 requests/min, 10 CUSIPs per request (`ratelimit-policy:
  25;w=60`); in practice ~125 CUSIPs/min with 429 back-offs. Delisted CUSIPs often have no
  `exchCode=US` row (e.g. Twitter: only foreign venues), so take the plain ticker from other
  venues and **verify by price** (13F-implied price vs Alpaca raw close). A free API key
  (needs an account → Jeff) raises the limit 10×.
- **Wikidata:** 3,211 items with P5531 (CIK) and an enwiki article; P414/P249 ticker
  qualifiers cover more (NYSE ~2.1k, Nasdaq ~2.0k items). Our DEV top-500 instruments: 76%
  via CIK, 14% via ticker, 10% unmapped (e.g. FITB, EPAM, DBX lack both).
- **Wikimedia pageviews REST API:** per-article daily from 2015-07-01. Despite the documented
  100 req/s, it returned **HTTP 429 (Retry-After 11 s) at ~10 req/s** from one client; ~3–4
  req/s is sustainable. Article + all redirects = ~13k requests for ~900 articles.

**Exploration list (shared EDGAR event harness, next-open entry after acceptance):**
1. Activist 13D drift, before vs after the 2024 rule. *Tested 2026-10-31 (E-13D, DEV): not
   promising by the pre-registered rule (t 1.57); see Our backtest results.*
2. **Red-flag veto overlay:** auditor resignation, CFO exit without a successor,
   going-concern language, lockup expiry, late filings. Low regret. *Tested 2026-10-31
   (E-VETO): it lowered A1's Sharpe 0.590 → 0.572; rejected.*
3. Wikipedia attention shock. ❌ Tested 2026-11-01 (XWIKI): IC +0.015 (t 1.5), long-only legs lag SPY. See Our backtest results.
4. Technology-link momentum (patents, or a 10-K text-similarity fallback).
5. 13F best ideas of concentrated small managers. ❌ Tested 2026-11-01 (X13F): best ideas lag SPY and the managers' other holdings; IC ≈ 0.
6. Cash merger arbitrage as a T-bill substitute when trend is off.
7. Congressional *leaders'* purchases. ❌ Tested 2026-11-01 (CG-1): post-disclosure CAR₁₂₆ ≈ 0, portfolio below SPY.
8. CEF discount-z rotation.

Honourable mention: the surviving Goyal-Welch predictors plus VRP as a combined
exposure modifier.

**Data sources for #6, #8 and the GWZ modifier (fresh search, 2026-10-31 · re-verify by
2027-04-30).** Results: [Exploration X-CEF / X-MA / X-MM](results-exploration-stocks.md#exploration-x-cef--x-ma--x-mm-cef-discounts-cash-merger-arb-b1-macro-modifier-2026-10-31).
- **CEF NAV history.** SEC can't supply it point-in-time: N-PORT has net assets but **no NAV per
  share**, is public only for each quarter's 3rd month, with a 60-day lag, and only from late 2019;
  N-CSR gives NAV/share twice a year in HTML. CEFConnect (Nuveen/TIAA) **blocks automated access**
  (request returned a block page); Nuveen's site terms grant personal use only. The only free daily
  source found is the Nasdaq Fund Network NAV symbol `X{TICKER}X` on Yahoo's chart API (same
  gray-zone, personal-research terms as `data/longhist.py`). **It is survivor-only:** dead funds
  (e.g. DDF, CTF, EFF, HYV) return 404, and the `X{T}X` convention fails for many live funds
  (ADX is `XADEX`, 4-letter tickers vary). Measured coverage of eligible DEV fund-months: 68.5%,
  0% for funds that died in DEV.
- **A CEF list from SEC data works:** CIKs filing N-CSR/N-CSRS (quarterly `master.idx`) ∩ the
  Form 3/4/5 ticker history (Section 30(h) of the 1940 Act makes CEF insiders file Forms 3/4/5):
  625 listings with Alpaca bars over 2016–2022, 435 non-muni.
- **Merger deals:** EDGAR full-text search (`efts.sec.gov/LATEST/search-index`, 2001+, public, SEC
  fair-access rules) returns each matching document with filing date, all CIKs, form, file type and
  **8-K item numbers**, so "8-K item 1.01 + 'Agreement and Plan of Merger' + 'in cash, without
  interest'" is one query per month. Its `display_names` tickers are today's, so map CIK → ticker
  by date with `data/delisted.py`.
- **Goyal-Welch-Zafirov data:** Amit Goyal's site links "all data up to 2025" (GW 2008 + GWZ 2024
  variables, monthly/quarterly/annual sheets) on Google Drive; no stated terms (academic data posted
  for reuse; cite the papers). Its readme flags `tchi`, `shtint`, `ogap`, `cay`, `pce` as
  **full-sample versions** ("needs recomputation every period"): look-ahead if used as is. GWZ's
  favorites per Welch's 2023 slides: Cochrane's I/K, the 14 technical indicators, short interest,
  Q4 consumption growth, accruals (accruals' OOS gain is mostly 2000–02). Macro series are final
  vintage.

Sources: [Goyal data page](https://sites.google.com/view/agoyal145) · [Welch 2023 GWZ slides](https://www.ivo-welch.org/research/presentations/99-sse.pdf) ·
[GWZ 2024 (RFS)](https://academic.oup.com/rfs/article/37/11/3490/7749383) · [SEC N-PORT data sets](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets) ·
[N-PORT readme](https://sec.gov/files/nport_readme.pdf) · [EDGAR full-text search](https://efts.sec.gov/LATEST/search-index) ·
[Nuveen terms](https://www.nuveen.com/en-us/terms)

**Fun but don't:** odd-lot tenders and SPACs (fees), WSB, Google Trends, GitHub
activity, NANC-style congress clones, index-addition front-running, customer momentum,
option-skew stock picking, naked put-writing, shorting.

Sources: [Alpaca voluntary CA fee](https://docs.alpaca.markets/us/v1.4.2/docs/voluntary-corporate-actions) ·
[Chen-Sacerdote](https://www.nber.org/papers/w35041) · [Wei-Zhou](https://www.nber.org/papers/w34524) ·
[Eggers-Hainmueller](https://www.mit.edu/~jhainm/Paper/CL.pdf) · [GURU](https://globalxetfs.com/funds/guru/) ·
[Best Ideas](https://personal.lse.ac.uk/polk/research/BestIdeas.pdf) · [Brav et al.](https://www.ecgi.global/sites/default/files/working_papers/documents/ssrn-id913362.pdf) ·
[13D rule 2024](https://www.olshanlaw.com/Securities-Law-Blog/sec-adopts-updates-to-schedule-13d-and-13g-reporting) ·
[Short campaigns](https://corpgov.law.harvard.edu/2018/10/01/public-short-selling-by-activist-hedge-funds/) ·
[Paugam et al.](https://repec.cepr.org/repec/cpr/ceprdp/DP13788.pdf) ·
[Wikipedia attention (secondary)](https://alphainacademia.substack.com/p/recent-academic-research-fd2) ·
[WSB](https://www.ebsco.com/articles/business-and-management/cf6a3620-b1a9-5907-94b9-b492bd0db320/place-your-bets-the-value-of-investment-research-on-reddit-s-wallstreetbets) ·
[Tech links (JFE)](https://ideas.repec.org/a/eee/jfinec/v132y2019i3p76-96.html) ·
[Customer momentum decay](https://arxiv.org/pdf/2301.11394) · [SPAC returns](https://site.warrington.ufl.edu/ritter/files/SPACs.pdf) ·
[Merger arb](https://ideas.repec.org/a/bla/jfinan/v56y2001i6p2135-2175.html) · [MNA](https://ns1.myplaniq.com/invest/quote/MNA) ·
[CEF discounts](https://hedgefundalpha.com/strategies/closed-end-fund-discounts/) ·
[Index effect gone (Greenwood-Sammon)](https://ideas.repec.org/a/bla/jfinan/v80y2025i2p657-698.html) ·
[13D rule (SEC)](https://www.sec.gov/newsroom/press-releases/2023-219) ·
[Goyal-Welch-Zafirov](https://www.sfi.ch/en/publications/a-comprehensive-2022-look-at-the-empirical-performance-of-equity-premium-prediction) ·
[Alpaca options](https://docs.alpaca.markets/docs/options-trading) · [Alpaca options data](https://docs.alpaca.markets/docs/historical-option-data) ·
[Cboe PUT](https://cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_PUT-Index.pdf)

## Behavioral and pattern-recognition edges (round-2 scouting)

**Researched:** 2026-10-31 by the research agent (fresh web search plus full-text reads of
JKX 2023, Medhat-Schmeling 2022, and Božović 2024) · re-check yearly · **audited 2026-11-01** (A/B/C grades: see Strategy evidence)

- **Short-term momentum (STMOM; Medhat-Schmeling 2022 RFS): the key finding.** Last
  month's return × turnover. High-turnover winners continue; low-turnover stocks reverse.
  - **The effect grows with size** (NYSE size quintiles: −0.34 micro → 0.53%/month mega). Top-500 value-weighted
    median sorts: **+0.42%/month, t = 4.91, long-short, gross** [B]. The 0.62%/month *net* figure is a different
    strategy: stocks above the NYSE median, 3×3 sorts, skipping the last 3 days (gross 0.77, half-spread cost
    0.15, t = 3.14, 1983+).
  - *Audit 2026-11: corrected.* The "all profits on the long side" result is from the full-universe decile
    strategy (winners 1.36%/month excess, losers 0.00), **not** a top-500 long-only test; the paper never tests
    long-only. A long-only sleeve mostly carries market beta plus part of the spread. Turnover ≈ 83–84%/month.
  - Sample 1963–2018, so only 2019+ is out of sample. No US out-of-sample replication found; China shows only
    reversal (Yue-Li-Ruan, PBFJ 2023) [B].
  - → **Pre-registered as R2-1** (`research/prereg/round2_stmom.md`). **Tested 2026-10-31:
    FAILED** (DEV Sharpe 0.52 vs SPY's 0.68, PSR excess 0.41). See Our backtest results → Round 2.
- **VIX-managed market exposure (Božović, *IRFA* 95, 2024; 1990–2023):** Sharpe +0.10 vs +0.05 for
  realized-vol scaling (market 0.54), **neither statistically significant**, gross [B]; the robust claim is
  steadier, cheaper-to-trade weights. Testable on 1993–2015, outside DEV.
  → **Pre-registered as R2-2** (`research/prereg/round2_vixtarget.md`). A conditional
  R2-3 halves exposure when VIX/VIX3M stays above 1 for 5 days. **Tested 2026-10-31: FAILED**
  vs B1 (Sharpe 0.66 vs 0.80 on DEV, 0.60 vs 0.63 on 1993–2015, with 3–4× less turnover), so
  R2-3 is not registered.
- **CNN chart images (Jiang-Kelly-Xiu, JF 2023):** I5/R20 long-short equal-weight Sharpe 2.35 (I20: 2.16),
  value-weight 0.45–0.49, 175%/month turnover, OOS 2001–2019, gross [B] (verified in the paper's Tables 3–4). Weak in large caps (2026
  study). A 20-stock replication got AUC 0.517. We can't train on a pre-DEV era. ❌
- **Classic chart patterns** (Lo-Mamaysky-Wang, JF 2000: patterns shift return distributions; profits not
  tested [B]; "head-and-shoulders loses before costs" has no source found [C]) ❌. **LSTM / deep learning on
  prices:** Fischer-Krauss (EJOR 2018): 0.46%/day before costs 1992–2009, "arbitraged away" from 2010 [B] ❌.
- **Attention and herding:** Robinhood herding is followed by −4.7% over 20 days (Barber et al., JF 2022) [B], but the
  data feed ended in 2020 ❌. Google Trends isn't reproducible point-in-time ❌. The MAX
  lottery effect is a short-leg, low-institutional-ownership effect [C, not re-checked] ❌. High-volume
  premium is subsumed by STMOM.
- **Sentiment:** Baker-Wurgler (stale, lagged) ❌, AAII (weak) ❌, put-call ratio (no
  post-2010 evidence) ❌. Variance risk premium: quarterly regression signal, unproven as
  an exposure rule. VIX term structure: inversions don't predict direction but widen
  dispersion about 60% [C, vendor blog], so it's a sizing input only.
- **Events:** S&P addition effect fell from 7.6% (1990s) to 0.8% (2010s) (Greenwood-Sammon, NBER w30748;
  JF 2025: "less than 1%") [B] ❌. *Audit 2026-11: corrected (was 7.4% → 0.3%).* Buyback drift is gone in large
  caps [C, no primary source] ❌. Spin-off ETF lagged and Alpaca's spin-off adjustments are unreliable ❌.
  Earnings-announcement returns went from +0.30% (1990s) to −0.30% (2010s) (Heater-Liu-Tan-Zhang, CAR 2025)
  [B] ❌. Top-500 low-turnover reversal earns −2 bps/month, t = −0.19 (Medhat-Schmeling) [B] ❌.

Sources: [JKX](https://www.aidf.nus.edu.sg/wp-content/uploads/2022/02/Xiu-Re-Imagining-Price-Trends.pdf) ·
[CNN large-cap weakness](https://www.sciencedirect.com/science/article/abs/pii/S1544612326001169) ·
[BSIC replication](https://bsic.it/technical-analysis-on-steroids/) · [Lo-Mamaysky-Wang](https://web.mit.edu/~alo/www/Papers/techanal.html) ·
[Fischer-Krauss](https://arxiv.org/pdf/1801.01777.pdf) · [Robinhood herding](https://www.smallake.kr/wp-content/uploads/2020/12/SSRN-id3715077.pdf) ·
[Da-Engelberg-Gao](https://rady.ucsd.edu/faculty/directory/engelberg/pub/portfolios/GOOGLE.pdf) ·
[Bollerslev-Tauchen-Zhou VRP](https://public.econ.duke.edu/~boller/Published_Papers/rfs_09.pdf) ·
[VIX term structure study](https://flashalpha.com/articles/vix-term-structure-inversions-since-2018-data-study) ·
[Božović 2024 (EFMA version)](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2024-Lisbon/papers/EFMA%202024_stage-6443_question-Full%20Paper_id-25.pdf) ·
[Index effect decay](https://www.nber.org/system/files/working_papers/w30748/w30748.pdf) ·
[Buyback decay](https://cxoadvisory.com/buybacks-secondaries/market-adapted-to-buybacks-and-secondaries) ·
[Medhat-Schmeling STMOM](https://openaccess.city.ac.uk/id/eprint/31278/1/MS_short_term_mom_v27.pdf)

## Short interest and fails-to-deliver: free point-in-time data check (2026-11-02)

**Researched:** 2026-11-02 (fresh web check of official pages; nothing on this in RESEARCH.md before) · **Re-verify
by:** 2027-05-01 (data products change) · **Verdict: BLOCKED. There is no free point-in-time short interest for
exchange-listed stocks in 2016–2022, so ideas SI-a (avoid the top days-to-cover decile in the top 500) and SI-b
(aggregate short interest timing the SPY sleeve) were stopped before any pre-registration or backtest.**

- **FINRA equity short interest** (Rule 4560, twice a month) [A, fact: official page read 2026-11-02]: the files
  page says "Prior to June 2021, the data contains short interest positions in over-the-counter securities only"
  and "does not reflect short interest data in exchange-listed securities". The archive goes back to 2014, but only
  for OTC securities. So FINRA's free data covers top-500 names only from June 2021: about 36 bi-monthly
  observations inside DEV, all in one regime (2021–22). That is too short for a cross-sectional test with t ≥ 2,
  and useless for an aggregate timing series (Rapach-Ringgenberg-Zhou use 1973–2014).
- **NYSE Group Short Interest** (NYSE, Arca, American; semi-monthly, history from 1988) is a listed **data
  product** in NYSE's catalog (licensed; not free) [B, catalog page via search, pricing not shown]. **Nasdaq**: the
  full short interest file is delivered by secure FTP through Nasdaq sales [B, Nasdaq fact sheet via search];
  Nasdaq.com shows a short per-stock recent history, which is not a point-in-time bulk archive. **Cboe**: a free
  summary covering only Cboe-listed securities, with the current month online [A, page read].
- **Goyal-Welch `shtint`** (the aggregate series in the GWZ dataset) is a full-sample-detrended version, so using it
  is look-ahead. It was already dropped in the R4 macro test (results-exploration-stocks.md) [A, fact].
- **SEC fails-to-deliver** (free, Feb 2004 →, half-monthly; first half posted at month-end, second half "at about
  the 15th of the next month", posting date not guaranteed) [A, fact: sec.gov page read]. It is **not short
  interest**. The SEC says fails "are not necessarily the result of short selling", and the figure is a cumulative
  settlement-fail balance whose age can't be read. Before 2008-09-16 only fails ≥ 10,000 shares were listed. The
  papers in the task (Asquith-Pathak-Ritter 2005; Boehmer-Huszar-Jordan 2010; Hong et al. days-to-cover, NBER
  w21166; Rapach-Ringgenberg-Zhou 2016) test short *interest*, not fails. An FTD sort would be a new, weakly grounded
  hypothesis (large-cap fails are mostly ETF and settlement noise), not a test of theirs. **Not substituted.**
- **FINRA Reg SHO daily short-sale volume** (free since 2009) is short *volume* (including market-maker hedging),
  not positions, so it isn't a substitute either.
- **What would unblock it:** a licensed NYSE/Nasdaq short interest history (paid: Jeff's call, CLAUDE.md §3), or
  waiting until FINRA's post-June-2021 exchange-listed series is long enough, which only adds holdout-period data
  (2023+, locked) and so can't be used for design.

Sources: [FINRA short interest files](https://finra.org/finra-data/browse-catalog/equity-short-interest/files) ·
[FINRA short interest data](https://www.finra.org/finra-data/browse-catalog/equity-short-interest/data) ·
[NYSE Group Short Interest](https://www.nyse.com/data-products/catalog/nyse-group-short-interest) ·
[Nasdaq Trader short interest](https://nasdaqtrader.com/trader.aspx?id=ShortInterest) ·
[Cboe short interest](https://www.cboe.com/us/equities/market_statistics/short_interest) ·
[SEC fails-to-deliver](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data) ·
[Days to cover (NBER w21166)](https://nber.org/papers/w21166)
