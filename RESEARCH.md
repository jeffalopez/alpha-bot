# Research Log

> **Check here before searching the web.** Every topic lists the date it was researched,
> its sources, and the findings. If a topic is time-sensitive (prices, regulations, API
> limits) and older than **90 days**, re-verify it online, then update the entry in place.
> Don't add a duplicate.
>
> Format: `## Topic` → **Researched:** date · **Re-verify by:** date (for time-sensitive
> topics) → findings → sources. Newest topics go at the top. Mark retracted findings ~~like this~~.

## Index

- [Research quality standard](#research-quality-standard) (grades A/B/C, primary sources, net of cost, OOS, reproducibility) and the [audit erratum and evidence grades, 2026-11](#-audit-erratum-and-evidence-grades-2026-11-01-own-research-audit)
- [Monthly research scout, 2026-11](#monthly-research-scout-2026-11-anomaly-decay-vol-targeting-llm-look-ahead-pdtalpaca-attention)
- [Leveraged ETFs for the core's legs (funds, fees, inception, data quality)](#leveraged-etfs-for-the-cores-legs-funds-fees-inception-data-quality)
- [Our backtest results → Round 7: R7-1 `core_growth` (core × 20% vol via leveraged ETFs) ✅ PASS](#round-7-r7-1-core_growth-core--20-vol-via-leveraged-etfs-run-once-2026-11-01--pass)
- [Freakonomics-style incentive and linkage edges](#freakonomics-style-incentive-and-linkage-edges-exploration-scouting) (incl. [FR-X4 geographic lead-lag results](#fr-x4-geographic-lead-lag-exploration-dev-run-2026-10-31-fail))
- [SM-1 small/mid-cap composite (ranks 501–2000, spread costs)](#sm-1-smallmid-cap-composite-ranks-5012000-spread-costs-exploration-run-once-2026-10-31--fail-ic-t-199-vs-bar-20-beats-iwm-not-spy)
- [Freakonomics-style incentive and linkage edges](#freakonomics-style-incentive-and-linkage-edges-exploration-scouting)
- [Live readiness: small accounts, protective orders, GitHub live-key isolation](#live-readiness-small-accounts-protective-orders-github-live-key-isolation)
- [Books: actionable lessons](#books-actionable-lessons-book-playbook)
- [Macro, cross-asset, and options edges](#macro-cross-asset-and-options-edges)
- [Unconventional and alternative-data edges](#unconventional-and-alternative-data-edges-exploration-scouting)
- [Frontier AI/ML for market prediction](#frontier-aiml-for-market-prediction-20232026)
- [Intraday round 2: auction fills, overnight drift, and flow effects](#intraday-round-2-auction-fills-overnight-drift-and-flow-effects)
- [Behavioral and pattern-recognition edges](#behavioral-and-pattern-recognition-edges-round-2-scouting)
- [Structural edges: taxes, leverage, costs, and pre-2016 stock data](#structural-edges-taxes-leverage-costs-and-pre-2016-stock-data)
- [How professional quant funds work, and a target architecture](#how-professional-quant-funds-work-and-a-target-architecture)
- [Long price history (pre-2016) for ETF robustness checks](#long-price-history-pre-2016-for-etf-robustness-checks)
- [Lazy Prices signal data (10-K text similarity)](#lazy-prices-signal-data-10-k-text-similarity)
- [Stock-selection signals: what survives](#stock-selection-signals-what-survives-cross-sectional)
- [Timing, allocation, ML, and intraday: evidence review](#timing-allocation-ml-and-intraday-evidence-review)
- [Alpaca historical universe data (delisted names, survivorship)](#alpaca-historical-universe-data-delisted-names-survivorship)
- [Deflated Sharpe ratio (multiple-testing correction)](#deflated-sharpe-ratio-multiple-testing-correction)
- [Key results restated (excess-of-T-bill Sharpe)](#key-results-restated-excess-of-t-bill-sharpe): which "beats SPY risk-adjusted" claims survive net of T-bills
- [Our backtest results](#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 ETF portfolios](#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31), [Round 5 levered core (exploration)](#round-5-exploration-levered-core-portfolio-run-once-2026-10-31-beats-spy-only-partially))
- [Our backtest results](#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 ETF portfolios](#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31), [Round 5 broad trend sleeve](#round-5-r5-1-broad_trend_sleeve-33-etfs-9-groups-run-once-2026-10-31--fail))
- [Our backtest results](#our-backtest-results) (incl. [R4-1 robustness gates before holdout look #2](#r4-1-robustness-gates-before-holdout-look-2-2026-10-31--both-gates-pass), [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 ETF portfolios](#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31))
- [Our backtest results](#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 C3 growth-trend](#round-4-macro-c3-b1_growth_trend-run-once-2026-10-31))
- [Our backtest results](#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 Lazy Prices](#round-4-r4-1-lazy-prices-10-k-text-ic-test--a1-exclusion-overlay-run-once-2026-10-31--fail))
- [Our backtest results](#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Exploration X-CEF / X-MA / X-MM](#exploration-x-cef--x-ma--x-mm-cef-discounts-cash-merger-arb-b1-macro-modifier-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31))
- [Our backtest results](#our-backtest-results) (incl. [Validation toolkit: SPA, PBO, haircuts, speed limit, IC](#validation-toolkit-on-the-round-1-registry-run-2026-10-31), [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31))
- [Our backtest results](#our-backtest-results) (incl. [13F best ideas and Wikipedia attention](#alternative-data-13f-best-ideas-x13f-and-wikipedia-attention-xwiki--exploration-dev-only-run-2026-11-01), [Pre-2016 signal check (OSAP/French)](#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31))
- [Our backtest results → E-PEAD8K: post-earnings drift keyed to the 8-K Item 2.02 ❌ not promising](#e-pead8k-post-earnings-drift-keyed-to-the-8-k-item-202-exploration-dev-only-run-2026-10-31--not-promising)
- [Our backtest results → Round 6: R6-1 `spy_crash_only` (crash-only vol overlay) ❌ FAIL](#round-6-r6-1-spy_crash_only-crash-only-vol-overlay-run-once-2026-11-01--fail)
- [Strategy evidence: what actually beats the market](#strategy-evidence-what-actually-beats-the-market)
- [Reference: "Investing 101" deck (Roni's long-term approach)](#reference-investing-101-deck-ronis-long-term-approach)
- [SEC EDGAR free fundamentals and insider data](#sec-edgar-free-fundamentals-and-insider-data)
- [Survivorship: does Alpaca have delisted stocks?](#survivorship-does-alpaca-have-delisted-stocks)
- [Alpaca paper trading: keys and simulation limits](#alpaca-paper-trading-keys-and-simulation-limits)
- [Alpaca order types for the daily run (OPG, fractional, client ids)](#alpaca-order-types-for-the-daily-run-opg-fractional-client-ids)
- [Broker choice: Alpaca vs IBKR vs Tradier](#broker-choice-alpaca-vs-ibkr-vs-tradier)
- [Alpaca market data plans (free IEX vs paid SIP)](#alpaca-market-data-plans-free-iex-vs-paid-sip)
- [Pattern Day Trader (PDT) rule status](#pattern-day-trader-pdt-rule-status)

---

## Monthly research scout, 2026-11 (anomaly decay, vol targeting, LLM look-ahead, PDT/Alpaca, attention)

**Researched:** 2026-11-01 (first pass snippet-level) · **Audit 2026-11 (same day): redone against the primary
papers/abstracts and Alpaca's US changelog; corrections marked ✎, grades in brackets** (A = peer-reviewed and
replicated/OOS, B = peer-reviewed or strong WP, not replicated, C = abstract/industry/unverifiable) ·
**Re-verify by:** 2027-01-31 for the Alpaca/regulatory items. Every other `Re-verify by` date was still in the future.

- **Anomaly decay.**
  - ✎ Bowles-Reed-Ringgenberg "Predicting Anomalies" (BYU WP; listed as forthcoming JFE) [B]: anomaly *signals* built
    from quarterly statements can be forecast *before the firm releases them* (not "before academic publication", as
    first written); trading on predicted signals earns ≈ 2.8%/yr in the pre-release quarter, and recently more of it
    accrues several quarters early and in hard-to-forecast signals.
  - Tobek-Hronec (JFM 2021, 153 anomalies) [A−]: gross OOS returns fall sharply; anomalies that are significant in
    both the US and Europe decay ≈ 47% more; mostly gross of costs. ✎ Their ML *combination* stays profitable even in
    liquid stocks.
  - ✎ Brogaard-Nguyen-Putniņš-Zhang "What Drives Anomaly Decay?" (SSRN 4934042, 204 OSAP anomalies, 1956–2021) [B]:
    decay clusters at structural liquidity jumps (e.g. decimalization), more than at publication.
  - Anchors added (standard references, not re-read this pass) [A]: McLean-Pontiff (JF 2016: 97 predictors, −26% out
    of sample, −58% after publication); Jensen-Kelly-Pedersen (JF 2023: most factors replicate, smaller post-publication);
    Chen-Velikov (JFQA 2023: after costs and decay the average anomaly earns a few bp a month).
  - *For us:* reinforces the §6 stance (5 bps floor, SPA, count trials); no rule change.
- **Vol targeting / trend.**
  - "Volatility Targeting Is Trendy" (✎ Benjamin Hood, MCFAM seminar abstract; no paper found) [C]: in equities the
    vol-targeting gain is mostly trend; ✎ *not* in commodity, bond or FX futures.
  - ✎ Cederburg-O'Doherty-Wang-Yan (JFE 2020) [A] is the stronger anchor: Moreira-Muir vol-managed gains mostly vanish
    in real-time out-of-sample tests.
  - ✎ arXiv 2603.01298 "Single-Asset Adaptive Leveraged Volatility Control" is by Stanford-affiliated authors (Boyd,
    Candès, Hastie, Kochenderfer et al.), **not BlackRock**; a feedback controller in simulation only, no after-cost
    market results [C]. NextVoL (Distaso-Mele-Zarattini, Concretum, 2026-04-15) is a vendor paper [C].
  - *For us:* consistent with B1 holdout look #1 and R6-1 (`spy_crash_only`). Nothing new to test; a trend-vs-vol
    decomposition of existing returns is a free diagnostic (no trial).
- **LLM look-ahead.** Gao-Jiang-Yan (arXiv 2512.23847 v2, 2026-06) [B]: the "lookahead propensity" of Llama-3.3-70B
  (cutoff Dec 2023) collapses to ≈ 0 after the cutoff, and the look-ahead interaction loses significance (news t 3.64 →
  1.06). DatedGPT (Yan, Tang, Gao, Jiang, Lu; arXiv 2603.11838) [method B, Sharpe C]: twelve 1.3B models with annual
  cutoffs 2013–2024; Sharpe 3.20 is a daily equal-weight long-short on 61k headlines, **no costs, no holdout**.
  ✎ **Checkpoints are released** (hf.co/datedGPT), so point-in-time LLM tests are now feasible for free;
  exploration track only.
- **Attention.** ✎ Da-Hua-Hung-Peng, "Market Returns and a Tale of Two Types of Attention" (Mgmt Sci 2025) [B]:
  retail attention predicts *lower* next-week market returns, **institutional attention before major announcements
  predicts higher**; OOS per the authors. The Indonesia paper (attention → volume, not direction) is not checked [C].
  Our Wikipedia-attention trials already failed (X-WIKI).
- **Alpaca / regulation** [A]. PDT: see [the PDT entry](#pattern-day-trader-pdt-rule-status) (SEC approval
  2026-04-14, effective 2026-06-04, broker phase-in to 2027-10-20). ✎ Alpaca's **US** changelog: PDT/DTBP fields
  deprecated 2026-06-03 and **removed 2026-07-06**; our code reads none of them. ✎ The "v1 trade-events endpoint
  removed" and "on-chain activity type" claims were not found in either changelog: dropped. Alpaca Derivatives LLC
  registered as an FCM (✎ 2026-08-17; prediction markets, out of scope). No fee change found for Oct 2026.
- **Queued (drafts only, not run):** `research/prereg/draft_202611_sector_rs_rotation.md` (industry momentum on 9
  SPDR sector ETFs; prior: probably fails) and `research/prereg/draft_202611_lowvol_top500.md` (low-vol top-500 sleeve;
  ✎ prior lowered from coin flip to *probably a lower-beta effect, not alpha*: Li-Sullivan-Garcia-Feijóo find the
  value-weighted anomaly largely vanishes once sub-$5 stocks are dropped and costs bite). Both checked against
  `research/trials.csv`: no relative-strength sector rule or low-vol stock sleeve has been tried.
- Literature for the drafts: Moskowitz-Grinblatt 1999 [A; ✎ horizon claim softened: the abstract gives none]
  (industry momentum; replications mixed ex-US); Baker-Bradley-Wurgler 2011 [A]; Li-Sullivan-Garcia-Feijóo 2014
  (FAJ, 1963–2010) [B].

Sources: [Bowles-Reed-Ringgenberg](https://scholarsarchive.byu.edu/facpub/8595) ·
[Tobek-Hronec](https://ideas.repec.org/a/eee/finmar/v56y2021ics1386418120300574.html) ·
[Brogaard et al.](https://www.aeaweb.org/conference/2024/program/paper/SNQSBFkB) ·
[McLean-Pontiff](https://doi.org/10.1111/jofi.12365) · [Jensen-Kelly-Pedersen](https://doi.org/10.1111/jofi.13249) ·
[Chen-Velikov](https://doi.org/10.1017/S0022109022001223) · [Cederburg et al.](https://doi.org/10.1016/j.jfineco.2020.04.015) ·
[MCFAM seminar](https://cse.umn.edu/node/165016) · [arXiv 2603.01298](https://arxiv.org/abs/2603.01298) ·
[NextVoL white paper](https://concretumgroup.com/wp-content/uploads/2026/04/NextVol_WhitePaper.pdf) ·
[Gao-Jiang-Yan](https://arxiv.org/abs/2512.23847) · [DatedGPT](https://arxiv.org/html/2603.11838) ·
[Da et al.](https://pubsonline.informs.org/doi/10.1287/mnsc.2023.01294) ·
[Indonesia attention paper](https://journal.unnes.ac.id/journals/jcs/article/view/53895) ·
[Alpaca US changelog](https://docs.alpaca.markets/us/changelog/2026-06-03-pdt-651df23) ·
[Alpaca FCM registration](https://secure.businesswire.com/news/home/20260806991651/en/Alpaca-Registers-as-Futures-Commission-Merchant-with-the-CFTC-and-NFA-to-Advance-Launch-of-Prediction-Markets) ·
[BBW 2011](https://www.cfainstitute.org/en/research/financial-analysts-journal/2011/benchmarks-as-limits-to-arbitrage-understanding-the-low-volatility-anomaly) ·
[Li et al. 2014](https://aqr.com/Insights/Research/Journal-Article/The-Limits-to-Arbitrage-and-the-Low-Volatility-Anomaly) ·
[Moskowitz-Grinblatt 1999](https://ideas.repec.org/a/bla/jfinan/v54y1999i4p1249-1290.html)

---

## Leveraged ETFs for the core's legs (funds, fees, inception, data quality)

**Researched:** 2026-11-01 (fresh web search + Yahoo chart API; nothing on this was in RESEARCH.md) ·
**Re-verify by:** 2027-02-01 (expense ratios, waivers and fund closures change).

| Leg | Fund (multiple) | Inception | Expense ratio | Notes |
|---|---|---|---|---|
| SPY | UPRO ProShares UltraPro S&P500 (3×) | 2009-06-23 | **0.88%** gross = net (Audit 2026-11: was "0.89/0.91%") | ≈ $5.2B; swaps + E-minis + stocks; SSO (2×, 0.84% net) from 2006-06-19 |
| EFA | EFO ProShares Ultra MSCI EAFE (2×) | 2009-06-02 | 1.28% gross, 0.95% net (waiver to 2027-09-30) | AUM ≈ $25M, thin trading; total-return swaps on EFA, no futures |
| IEF | TYD Direxion Daily 7-10Y Treasury Bull 3X | 2009-04-16 | ≈ 1.06–1.08% net (third-party; issuer page not fetchable, unverified) | small, thin; UST (ProShares 2×, 0.95% net, ≈ $16M) from 2010-01-19 |
| TLT | TMF Direxion Daily 20+Y Treasury Bull 3X | 2009-04-16 | **1.01% gross / 0.90% net** (Direxion page text; Audit 2026-11: the old range mixed gross and net) | liquid; UBT (ProShares 2×, 0.95% net) from 2010-01-19 |
| GLD | UGL ProShares Ultra Gold (2×) | 2008-12-01 | **0.95%** (issuer page; the 1.19% third-party figure is wrong) | swaps + COMEX futures, not bullion; AUM ≈ $0.62B |
| DBC | none: ProShares UCD (2× Bloomberg Commodity) was **liquidated in 2016** (last trade 2016-08-25, SEC 424B3) | | | |
| Japan | EZJ ProShares Ultra MSCI Japan (2×) | 2009-06-02 | 2.46% gross / 1.18% net (waiver to 2027-09-30) | ≈ $11M, thinner than EFO; the only single-country 2× fund among the 7 gate countries |

**What daily reset means for us:** a fund returns m × the index *each day*, so over longer periods it compounds
daily (volatility decay: +10% then −9.09% leaves the index flat and a 3× fund down ≈ 5.4%). A fund can fall at most
100% (a 3× fund at a −33.3% index day). Held in a cash account, the leverage needs no loan: no margin call, max loss =
capital. Financing inside the fund ≈ T-bill + a swap spread (we model 0.50%/yr on the borrowed (m−1)×).
**Synthetic vs actual (2010–2022, our data check):** UPRO −0.09 pp/yr, TMF +0.90, UGL −0.61, TYD +1.33, EFO −0.14;
daily correlation 0.999 / 0.997 / 0.996 / 0.84 / 0.81. EFO and TYD Yahoo prints include stale, zero-volume days and
erroneous reverting spikes (EFO 2014-12-04 −25% then +28%; TYD 2014-11-26 −13% then +16%), so research uses their
synthetic series (`data/levered.ACTUAL_MIN_CORR`). **For this bot:** used by R7-1 `core_growth` (Round 7 below);
EFO and TYD are a live-liquidity risk (wide spreads), the others are fine at our size.

**Audit 2026-11 (issuer pages re-read 2026-11-01): grade A** for the ProShares rows (UPRO/SSO/EFO/UGL/UST/UBT/EZJ),
B for TMF, C for TYD's fee (Direxion pages return 403 to scripts). Decay arithmetic re-checked: 1.30 × 0.727 = 0.945,
−5.45%. R7-1 is unaffected: `data/levered.FUNDS` uses the *higher* figures (UPRO 0.91%, TMF 1.04%, UGL 1.19%, EFO gross 1.28%), so its
simulated fees are conservative by ≤ 0.24 pp/yr per fund.

Sources: [ProShares UPRO](https://www.proshares.com/our-etfs/leveraged-and-inverse/upro) ·
[ProShares EFO](https://www.proshares.com/our-etfs/leveraged-and-inverse/efo) ·
[ProShares UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl) ·
[etfdb UPRO](https://etfdb.com/etf/UPRO/) · [ETF Central TMF vs TYD](https://www.etfcentral.com/compare-etfs/TMF-vs-TYD) ·
[etfdb UGL](https://etfdb.com/etf/UGL/) · [DividendVision UGL](https://www.dividendvision.com/assets/tickers?ticker=UGL) ·
[ProShares SSO/UST/UBT/EZJ](https://www.proshares.com/our-etfs/leveraged-and-inverse/sso) ·
[Direxion TMF](https://www.direxion.com/product/daily-20-year-treasury-bull-3x-etf) ·
[UCD liquidation (SEC)](https://www.sec.gov/Archives/edgar/data/1415311/000119312516656774/d206529d424b3.htm) ·
Yahoo chart API first bars (checked 2026-11-01).

## Freakonomics-style edges: geographic lead-lag (item 4)

**Researched:** 2026-10-31 (this entry covers exploration item 4, geographic lead-lag; items 1–3 are
pre-registered in `research/prereg/explore_freakonomics_r1.md` and get their own entries) · no
re-verify date (academic findings; the HUD access note below is time-sensitive, re-check by
2027-01-31 if HUD data is ever needed).

The scouting round's exploration list (task brief; this section's body was missing when its index
link was committed, so it's reconstructed here): 1 text-peer lead-lag, 2 hype "talk without walk"
veto, 3 opportunistic insiders, 4 geographic lead-lag, 5 Friday-8-K veto. One pre-registered
exploration trial each, never deployable directly.

### Item 4: geographic lead-lag (Parsons, Sabbatucci & Titman, RFS 2020)
- **Finding:** firms headquartered in the same city but in *different sectors* show a return lead-lag;
  a long-short on it earns ~5–6%/yr risk-adjusted, about half the industry lead-lag effect
  (Audit 2026-11: confirmed on the RFS abstract [B]; no independent out-of-sample replication found). Unlike
  industry lead-lag (strongest in small, thinly traded, low-coverage stocks), the geographic effect is
  *unrelated* to those investor-scrutiny proxies, which is why it looked promising for a large-cap
  universe. Proposed mechanism: analysts and investors are organized by sector, not region (analysts
  common to the leader and the lagger matter, whatever the total coverage).
- **Free data route (built, `data/geo.py`):** HQ = business address in each 10-K's SEC header
  (`<acc>-index-headers.html` / `.hdr.sgml`; address and assigned SIC as of the filing date, so it's
  point-in-time and catches HQ moves). ZIP → CBSA from US Census public-domain files: 2020 ZCTA–county
  relationship, Vintage 2021 CBSA population estimates (March 2020 OMB delineation), 2020
  place-by-county. HUD's USPS ZIP–CBSA crosswalk now sits behind an account/API token (plain download
  returned an empty HTTP 202 on 2026-10-31), so it isn't used. EDGAR address state code `X1` means
  "UNITED STATES"; other non-state codes are countries or provinces (e.g. `2Q` is the *country*
  Georgia, `L2` Ireland, `D0` Bermuda).
- **Our test (DEV, exploration): ❌ FAIL.** IC +0.017, Newey-West t 1.69 vs the 2.0 bar; Q5 − Q1
  ≈ +7.9%/yr gross (t 2.2, descriptive); top quintile Sharpe 0.77 vs SPY 0.69 at 5 bps, but the
  excess speed limit fails and the edge sits mostly in 2020 Bay Area holdings. Details: Our backtest
  results → FR-X4.
- **What it means for the bot:** not a standalone signal at top-500 breadth. With ~19 metros carrying
  the signal, the cross-section has few independent bets, and in tech-heavy metros "different SIC-2"
  peers are still mostly tech (San Jose members are 94% SIC-2 35/36/38/48/73), so part of the
  "geographic" signal is sector co-movement. Worth revisiting only as a *new* hypothesis with a much
  wider peer pool (top-1000+) and a coarser sector exclusion (e.g. same GICS / Fama-French 12 sector).

Sources: [IDEAS/RePEc entry, RFS 33(10) 4721–4770](https://ideas.repec.org/a/oup/rfinst/v33y2020i10p4721-4770..html) ·
[RFS DOI 10.1093/rfs/hhz145](https://doi.org/10.1093/rfs/hhz145) ·
[SEC EDGAR state and country codes](https://www.sec.gov/submit-filings/filer-support-resources/edgar-state-country-codes) ·
[Census 2020 ZCTA–county relationship](https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt) ·
[Census Vintage 2021 CBSA estimates](https://www2.census.gov/programs-surveys/popest/datasets/2020-2021/metro/totals/cbsa-est2021-alldata.csv) ·
[Census 2020 places by county](https://www2.census.gov/geo/docs/reference/codes2020/national_place_by_county2020.txt) ·
[HUD USPS crosswalk (token required)](https://www.huduser.gov/portal/datasets/usps_crosswalk.html)

---

## Live readiness: small accounts, protective orders, GitHub live-key isolation

**Researched:** 2026-10-31 (fresh search + our own simulations) · **Re-verify by:** 2027-01-31 (fees,
GitHub plan features)

**Regulatory fees (sales only).** SEC Section 31: $20.60 per $1M of sale proceeds (FY2026 rate). FINRA
TAF 2026: **$0.000195/share, capped at $9.79 per trade** (up from $0.000166 / $8.30 in 2024–25; scheduled
to rise to $0.000232 / $11.61 in 2027). Alpaca passes both through on sells, charges CAT on equity buys and
sells, and **rounds fees up to the cent** (its example: a $0.00083 fee becomes $0.01); the docs don't say
whether rounding is per order or per day, so we model per order (conservative). Rates sit in Alpaca's
brokerage fee schedule, not its docs page.

**GitHub Actions environments on a private repo** (this repo is private on GitHub Free). From GitHub's
deployment-environments reference:
- Free: environment secrets, deployment-branch restrictions, required reviewers, wait timers and
  custom protection rules are **public repos only**.
- Pro / Team: environment secrets and deployment-branch restrictions work on private repos;
  **required reviewers and wait timers are still public-only** (private repos need Enterprise). Up to 6
  reviewers, one approval is enough; "prevent self-review" exists.
- GitHub Pro is about $4/month (third-party sources; GitHub's pricing page not checked directly).
- *Implication:* a "manual approval environment" isn't available to us without Enterprise or a public
  repo, and a per-run approval would break the no-human-in-the-loop rule anyway. Design in
  `docs/GO_LIVE.md` Part C: arm once (four locks), environment secrets + main-only branch on Pro
  (Jeff's $4/mo decision), free fallback with repo secrets plus a test that only `live-trade.yml` may
  reference `ALPACA_LIVE_*`.

**Audit 2026-11-01** (primary pages re-read): SEC $20.60/$1M from **2026-04-04** (it was $0.00 before
that), and FINRA TAF 2026/2027: **B**. Alpaca's fee page says fees accrue intraday, are **charged at the end
of the day per trading day**, and the *total* is rounded up. So per-order rounding is conservative, as
modeled. GitHub environment rules: **B** (verbatim). Pro's price is still C ($4 isn't on github.com/pricing).
**Team** is listed at $4/user/month and also unlocks private-repo environment secrets. The plans page lists
Actions compute as dollars: Free **$12/month** (= 2,000 min at Linux 2-core $0.006/min), Pro $18 (= 3,000 min).
With no payment method, usage is **blocked** once that's used up (**B**).
The small-account and collar numbers are our own simulations (internal, not re-run).

**Small-account simulation** (`backtest/small_account.py`, `scripts/live_readiness_study.py`, DEV
2016–2022, cash traded through BIL; full tables in `reports/live_readiness/`):
- Fees are negligible: B1 0.35–1.2 bps/yr ($2.56 over 7 years at $2k, $9.43 at $25k); blend ≤ 3.3 bps/yr.
- Drag vs the research backtest (5 bps) is about **15 bps/yr for B1, 7 for `spy_carver`, 9.5–14 for
  `b1_trend_blend`, nearly independent of size**; tracking error 12–19 bps. For B1 about 8 bps is the
  engine's 1% cash buffer and about 7 bps is sizing at the prior close and filling at the open.
- Size matters only through whole shares and the $25 minimum: whole-shares-only B1 at $2k drags 69 bps
  with ≈ 100 bps tracking error (5.6% idle cash), at $10k 28 bps / 27 bps. The blend skips 217 sub-$25
  trades at $2k, 70 at $5k, 1 at $10k.
- *Implication:* first live size **$5k** if Alpaca accepts the fractional `day` leg, **$10k** if not.

**Protective order policy** (`execution/orders_policy.py`): collared limit orders around the prior close
(OPG limit for whole shares, `day` limit for the fractional leg, retry next run).
- SPY open vs prior close (1993-02 → 2022, 7,535 sessions): gap > 1% on 8.7% of sessions, > 2% on 1.8%,
  > 3% on 0.46%, > 5% on 0.15%.
- B1 fill-day flash crash at the open (recovers by the close): market orders lose 2.4–3.2% of equity
  (−20%) or 1.2–1.6% (−10%); any collar from 1% to 5% cuts that to ≈ 0 (saved +2.4% to +3.8%). A
  persistent gap: the collar only delays the trade (saved −0.1% to +0.5%).
- Normal days, B1 1993–2022: unfilled-leg days 8.9% / 1.8% / 0.7% / 0.4% of order days at 1/2/3/5%
  collars; CAGR effect vs market within noise (a handful of gap days, TE 8–85 bps).
- **Selected 2%** by a rule fixed before the run (tightest collar with B1 normal-day cost ≤ 2 bps/yr and
  ≤ 5% missed days). Caveat: `spy_carver` missed a leg on 6.9% of DEV order days at 2%; re-check for any
  challenger.

Sources: [SEC fee rate advisory 2026](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) ·
[FINRA fee adjustment schedule](https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule) ·
[FINRA Information Notice 2026-03-17](https://www.finra.org/rules-guidance/notices/information-notice-20260317) ·
[Alpaca regulatory fees](https://docs.alpaca.markets/us/docs/regulatory-fees) ·
[GitHub: deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) ·
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) ·
[GitHub plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans) ·
[GitHub Pro price (third-party)](https://creditforstartups.com/resources/github-pro-pricing)

## Books: actionable lessons (Book Playbook)

**Researched:** 2026-10-31 by the research agent, from free author papers, blogs, and
reviews (no copyrighted text) · re-check when Carver's *The Art and Science of Trading*
comes out (2026-12-01, Harriman House, per Carver's 2026-09-04 post [A]), since it covers unleveraged stock
and ETF systems, exactly our setting · **audited 2026-11-01** (A/B/C grades: see Strategy evidence)

- **Carver** (*Systematic Trading*, AFTS, qoppac blog):
  - ~~Live Sharpe is about 0.75× backtest~~ *Audit 2026-11: no Carver source found for 0.75× [C]; the nearest
    data point is Suhonen et al.'s median live ≈ 0.25× backtest for bank alt-beta products, mostly complex ones.*
    Even at 0.75×, B1: 0.80 × 0.75 ≈ 0.60, below SPY's 0.72, so **B1's honest purpose is drawdown control**
    (expected live Sharpe edge about 0 or below); the conclusion stands and gets stronger.
  - **Speed limit:** annual cost in Sharpe units ≤ ⅓ of the expected pre-cost Sharpe (qoppac 2020) [B].
  - Scale forecasts to an average absolute value of 10, cap at ±20, and combine with a
    forecast diversification multiplier (FDM) [B]. Drop variants more than 95% correlated [C, not checked
    against the book].
  - Buffer about 10% (✅ our band) [C, not checked against the book]. Use handcrafted risk weights. Beware
    "methodology shopping".
- **Kelly / Thorp / Chan [A, math; inputs are estimates]:** Kelly-optimal vol ≈ Sharpe. SPY excess Sharpe is about
  0.40 pre-2016, haircut to 0.30, and **half-Kelly comes out at about 15% vol**, which
  justifies our 16% target. Half-Kelly keeps about 75% of maximum growth at half the
  vol. Over-betting is punished more than under-betting. Half-Kelly leverage would be
  about 1.25×, a policy change.
- **Grinold & Kahn, fundamental law** (IR = TC·IC·√breadth) [A]: B1 has IC about 0.02 at
  about 12 bets a year. **Detecting its edge at t = 2 would take about 830 years at TC = 1** (IR 0.069), longer
  with TC < 1. *Audit 2026-11: corrected (was ~600).* Constrained long-only portfolios realize 0.3–0.8 of the
  unconstrained law (Clarke-de Silva-Thorley, FAJ 2002; 0.3 is the multi-constraint case) [B], giving an
  expected IR of about 0.15–0.2 for 50-name stock selection. Round-1 failure is what the law predicts. → Evaluate
  stock signals by **monthly cross-sectional IC** (all 500 names), not 50-name backtests.
- **Aronson (2006):** data-mining bias (6,402 rules on the S&P 500, none significant after White's Reality
  Check) [B]. → Add a **White's
  Reality Check / Hansen SPA on excess-over-SPY returns** across the registry, because
  DSR only tests Sharpe > 0.
- **Ilmanen / Pedersen:** expect small, cost-sensitive edges, and diversify across
  return *sources*. Every pre-registration names **who pays us and why**.
- **López de Prado:** meta-labeling (AFML 2018; exploration only; too few B1 events in DEV).
  Causal stories, and never condition on post-outcome variables (*Causal Factor Investing*, 2023) [B].
- **Berkin-Swedroe checklist:** persistent, pervasive, robust, investable, intuitive.
- **Zuckerman / Kahneman / Taleb:** one combined model and no overrides (✅ hands-off).
  Survive fat tails first. Vol targeting can't protect against a one-day gap, so run a
  **1987 stress test**.
- **Recommended reading for Jeff:** Carver, *The Art and Science of Trading* (or
  *Systematic Trading*); Ilmanen, *Investing Amid Low Expected Returns*; Kahneman,
  *Thinking, Fast and Slow*.

Sources: [CXO notes on Systematic Trading](https://www.cxoadvisory.com/big-ideas/a-few-notes-on-systematic-trading) ·
[Carver handcrafting](https://qoppac.blogspot.com/2018/12/portfolio-construction-through.html) ·
[Carver FDM](https://qoppac.blogspot.com/2016/01/correlations-weights-multipliers.html) ·
[Carver AAST](https://qoppac.blogspot.com/2026/09/not-another-one-my-fifth-book.html) ·
[Ilmanen](https://www.getabstract.com/en/summary/investing-amid-low-expected-returns/46288) ·
[Efficiently Inefficient review](https://rpc.cfainstitute.org/research/financial-analysts-journal/2016/efficiently-inefficient) ·
[Fundamental law](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2025/analysis-active-portfolio-management) ·
[Transfer coefficient](https://ideas.repec.org/a/taf/ufajxx/v58y2002i5p48-66.html) ·
[Meta-labeling critique](https://www.quantconnect.com/forum/discussion/14706/why-meta-labeling-is-not-a-silver-bullet/) ·
[Causal factor investing](https://papers.ssrn.com/abstract=4205613) ·
[Aronson review](https://www.cxoadvisory.com/technical-trading/evidence-based-technical-analysis-applying-the-scientific-method-and-statistical-inference-to-trading-signals-chapter-by-chapter-review) ·
[Swedroe factor criteria](https://www.etf.com/sections/index-investor-corner/swedroe-what-makes-factors-endure) ·
[Thorp Kelly](https://sites.oxy.edu/lengyel/M330/thorp/paper.htm) ·
[Zuckerman lessons](https://awealthofcommonsense.com/2019/11/non-intuitive-lessons-from-the-man-who-solved-the-market/)

## Macro, cross-asset, and options edges

**Researched:** 2026-10-31 by the research agent (fresh web search plus DEV calculations
on cached Alpaca bars) · **Re-verify by:** 2027-04-30 for Alpaca options details ·
**Audit 2026-11:** GWZ 2024 (RFS; 29 new + 17 old predictors to 2021, a handful survive) [A],
Israelov-Nielsen (FAJ 2014) [B], Pathetic Protection (AQR WP) [C]; corrections ✎.

- **Options on Alpaca:**
  - Options are enabled by default on paper (✎ the docs name no level); live needs approval.
  - Assignments are only available by **polling** the REST API (they show up the next
    day on paper).
  - Index options can't be sold naked, so cash-secured SPX/XSP puts are probably
    impossible, which rules out the §1256 tax route.
  - **Historical options data starts Feb 2024, entirely inside the holdout**, so we can't
    develop options strategies on it.
  - **Free proxy:** Cboe strategy-index CSVs (`cdn.cboe.com/api/global/us_indices/daily_prices/{SYM}_History.csv`):
    PUT (1991+), PPUT, BXM, BXMD (1986+), CLL, WPUT.
  - One SPY put ties up about $75.6k, so options are impractical below about $500k.
- **Put-writing:** Bondarenko 1986–2018: PUT had the higher Sharpe with vol 9.95% vs
  14.93% (Cboe summary; ✎ the "0.65 vs 0.49" wasn't verifiable from the PDF) [B]; Cboe's own
  1986–2015 figure is 0.67 vs 0.47. **Our calculation on the Cboe CSV, 2007–2026: Sharpe
  0.52 vs 0.61**, a 20-year loss (✎ labelled as ours; the alt-data entry's 0.49/0.60 used
  a 2007–2025 window). In DEV, PUT is correlated 0.82 with B1, and a
  **50/50 blend with PUT diluted B1** (0.74 vs 0.81). Covered calls are a myth for
  income (Israelov-Nielsen). Protective puts lose to simply holding less equity
  (Israelov). ❌ for us.
- **Macro timing:**
  - Goyal-Welch-Zafirov 2024 found most predictors fail. Yield-curve exits lost in 24/24
    tests. FRED high-yield OAS now has only about 3 years of history (unusable), but
    BAA10Y and T10Y3M have full history. **NFCI is revised: use ALFRED vintages
    (2011+).**
  - Growth-trend timing (unemployment trend + 10-month SMA) is plausible but in-sample.
    Tested as C3 on 2026-10-31: PRE_DEV Sharpe 0.93 vs B1 0.63, but DEV 0.60 vs 0.755 (fail).
  - **DEV contains only 1 recession, so macro filters must be judged on pre-2016 data.**
- **Cross-asset sleeves (DEV correlation with B1):**
  - **GLD 0.11**, IEF 0.06 (it flipped positive in 2022), DBC 0.43, EFA 0.81 (no
    diversification).
  - Informal DEV blends (**7 logged as `exploration_informal`**): **B1/GLD 80/20 Sharpe
    0.89** vs B1's 0.81, B1/DBC 0.85, B1/IEF 0.78.
  - Managed-futures ETFs: DBMF and KMLM show huge manager dispersion and too little DEV
    history.
- **Crypto trend** (Liu-Tsyvinski RFS 2021) [B]: momentum is real (✎ "weakened after
  Dec 2017" isn't in the paper's abstract; unverified). Alpaca
  fees are 15–25 bps and drawdowns 75–85%. Exploration only, ≤ 3–5% weight.

**Plan:**
- **C2 B1+gold is pre-registered** (`research/prereg/round2_b1_gold.md`). Because DEV was
  already seen, it's judged on 2005–2015 plus the holdout only. *Run 2026-10-31: ✅ PASS on 2005–2015
  (Sharpe 0.74 vs B1 0.63, max DD −26% vs −35%); see Our backtest results → Round 4.*
- **C3** (unemployment trend × 10-month SMA overlay on B1, ALFRED vintages): **run once
  2026-10-31, ❌ FAIL** (DEV non-inferiority). Strong on PRE_DEV, worse than B1 on DEV. See
  "Our backtest results" → Round 4.
- Exploration: an own-ETF trend sleeve as a managed-futures proxy, a BAA10Y-change
  credit filter, and a BTC weekly-trend 3% sleeve.

Sources: [Alpaca options](https://docs.alpaca.markets/us/docs/options-trading) · [Alpaca index options](https://docs.alpaca.markets/us/docs/index-options) ·
[Alpaca options data](https://docs.alpaca.markets/docs/historical-option-data) ·
[Bondarenko PUT study](https://cdn.cboe.com/resources/education/research_publications/PutWriteCBOE19_v14_by_Prof_Oleg_Bondarenko_as_of_June_14.pdf) ·
[Cboe PUT factsheet](https://cdn.cboe.com/resources/indices/factsheet/CboeGlobalIndices_PUT-Index.pdf) ·
[Covered call myths](https://www.aqr.com/Insights/Research/Journal-Article/Covered-Call-Strategies-One-Fact-and-Eight-Myths) ·
[Pathetic Protection](https://www.aqr.com/Insights/Research/White-Papers/Pathetic-Protection-The-Elusive-Benefits-of-Protective-Puts) ·
[Goyal-Welch-Zafirov](https://ideas.repec.org/a/oup/rfinst/v37y2024i11p3490-3557..html) ·
[Yield curve timing](https://www.dimensional.com/us-en/insights/is-a-yield-curve-inversion-bad-for-stock-returns) ·
[Growth-trend timing](http://www.philosophicaleconomics.com/2016/01/gtt/) · [NFCI revisions](https://www.chicagofed.org/publications/blogs/chicago-fed-insights/2020/nfci-revisions) ·
[Crisis alpha](https://hedgenordic.com/2023/03/bringing-back-crisis-alpha/) · [DBMF/KMLM](https://www.financecharts.com/compare/DBMF,KMLM/performance/total-return) ·
[Liu-Tsyvinski crypto](https://ideas.repec.org/a/oup/rfinst/v34y2021i6p2689-2727..html) · [Alpaca crypto fees](https://alpaca.markets/support/crypto-maker-taker-gmt-faq)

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
7. Congressional *leaders'* purchases.
8. CEF discount-z rotation.

Honourable mention: the surviving Goyal-Welch predictors plus VRP as a combined
exposure modifier.

**Data sources for #6, #8 and the GWZ modifier (fresh search, 2026-10-31 · re-verify by
2027-04-30).** Results: [Exploration X-CEF / X-MA / X-MM](#exploration-x-cef--x-ma--x-mm-cef-discounts-cash-merger-arb-b1-macro-modifier-2026-10-31).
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

## Freakonomics-style incentive and linkage edges (exploration scouting)

**Written:** 2026-10-31 (the scouting commit e0a8fe0 added only the index link; this body was
reconstructed from that round's brief, no new web search) · re-check yearly. The idea: look at what
people are paid to do or can't help doing, not what they say. Each item is one cheap,
pre-registered exploration trial.

**Exploration list:**
1. **Hidden text-peer lead-lag** (Hoberg & Phillips text-based network industries; Cohen & Frazzini
   2008 customer momentum; Menzly & Ozbas 2010; Lee, Sun, Wang & Zhang 2019 technology links) [A/B].
   10-K Item 1 product descriptions find rivals that SIC codes miss. Investors who sort by
   industry code under-react to news at those hidden peers. → **X1, tested 2026-10-31: ❌ FAIL.**
2. **Hype "talk without walk" veto** (Cooper, Dimitrov & Rau 2001 dot-com name changes; Cheng et
   al. 2019 blockchain pivots; SEC "AI-washing" cases 2024). A buzzword surge in the 10-K
   without matching R&D and capex is cheap talk, catering to attention. Use it as a veto on
   the long book. → **X2, tested: ❌ FAIL (wrong sign).** ✎ Audit 2026-11: Cheng-De Franco-Jiang-Lin
   is *Management Science* 65(12) 2019 [B]; its blockchain pop **mostly reverses within 30 days**
   rather than drifting down, which fits the wrong sign we found.
3. **Opportunistic-only insider buys** (Cohen, Malloy & Pomorski JF 2012). Drop "routine"
   insiders, who trade in the same month every year. Opportunistic trades carry the
   information, and cluster buys add confirmation (opportunistic-only: 82 bp/month value-weighted,
   routine ≈ 0) [A−]. → **X3, tested: ❌ FAIL.**
4. Geographic lead-lag (Parsons-Sabbatucci-Titman RFS 2020). ✎ Audit 2026-11: was "Not tested"; it was →
   **FR-X4, tested 2026-10-31: ❌ FAIL** (IC t 1.69; see the geographic lead-lag entry).
5. Friday or after-hours 8-K bad-news veto (DellaVigna & Pollet JF 2009: Friday **earnings**
   announcements get ≈ 15% less immediate and ≈ 70% more delayed response, 1984–2006 [B]; ✎ the paper
   covers earnings only, not all 8-Ks; a selection-bias critique exists, Michaely-Rubin-Vedrashko JFE 2016,
   not re-read). Not tested.

**Status:** items 1–3 failed in our large-cap DEV window (see *Our backtest results →
Freakonomics round 1*); item 4 failed as FR-X4. Item 5 remains in the backlog. Sources: Hoberg & Phillips (JPE 2016;
"Text-Based Industry Momentum", JFQA 2018); Cohen & Frazzini (JF 2008); Menzly & Ozbas (JF
2010); Cohen, Malloy & Pomorski (JF 2012); Cooper, Dimitrov & Rau (JF 2001); DellaVigna & Pollet
(JF 2009). Primary links: [Cohen-Malloy-Pomorski](https://www.nber.org/papers/w16454) ·
[DellaVigna-Pollet](https://www.nber.org/papers/w11683) ·
[Cheng et al.](https://ideas.repec.org/a/inm/ormnsc/v65y2019i12p5901-5913.html).

## Frontier AI/ML for market prediction (2023–2026)

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check every 6
months (fast-moving) · **audited 2026-11-01** (arXiv pages opened; grades as in
[Strategy evidence](#strategy-evidence-what-actually-beats-the-market))

- **⚠️ Frontier LLM backtests on 2016–2026 are invalid by construction.** Models trained
  on text through mid-2026 "remember" outcomes:
  - Sarkar-Vafa "Lookahead Bias in Pretrained Language Models" (ICML 2025) [B]; Gao-Jiang-Yan "Detecting
    Lookahead Bias in LLM Forecasts" (lookahead propensity ≈ 0 right after the cutoff) [B];
  - Lopez-Lira-Tang-Zhu "Memorization Problem" (anonymizing doesn't stop recall) [B];
  - Glasserman-Lin distraction effect, strongest in large caps [B].
  - **Fix:** time-stamped models (ChronoBERT/ChronoGPT, one vintage per cutoff
    1999–2024, open weights, MIT license) [B]. At least 54% of news-return predictability survives
    without leakage (a lower bound vs leaky larger models; arXiv 2510.11677) [B]. Or forward-only shadow logging with Claude.
- **Kim-Muhn-Nikolaev "LLMs beat analysts" (2024) was WITHDRAWN** (arXiv v3, 2025-02-20: "a co-author
  identified inconsistencies in the data and analyses"; still withdrawn, never published) [A].
- Agent trading frameworks (TradingAgents: Jan–Mar 2024 backtest on a few tech stocks [C]; FINSABER
  2004–2024, 100+ symbols: FinAgent Sharpe −0.38 in bear markets, earlier LLM edges "deteriorate
  significantly" [B]) ❌. LLM/agentic alpha search overfits to validation regimes (survey, arXiv 2608.31041
  [C]; *audit: it is an agentic-trading survey, not an alpha-mining survey*) ❌.
- **Time-series foundation models** have negative zero-shot OOS R² on daily stock returns (Chronos-large
  −1.37%, TimesFM −2.80%; CatBoost −0.03 to −0.10%, i.e. nothing predicts well) [B] ❌. *Audit 2026-11: the
  paper reports no LightGBM figure.* They're possibly useful as
  volatility forecasters, which is unproven.
- **Kelly-Malamud-Zhou "Virtue of Complexity" (JF 2024):** Nagel (NBER w34104) shows it mechanically produces
  vol-timed momentum, and Buncic attributes the gains to a zero-intercept restriction [B] ❌.
  RL portfolio agents are not robust (arXiv 2306.10950) [B] ❌. GNN lead-lag: Ridge beat GCN/GAT in a student-club
  test [C] ❌. LLM news signals are stronger in small stocks and shorts (Lopez-Lira & Tang, arXiv 2304.07619) [B],
  so large-cap long-only use needs a haircut.
- **Best ML practice (Numerai-style):** era-wise Spearman IC, partial neutralization of
  the riskiest features, era-split CV with purging and embargo, and seed/window
  ensembles. Net-of-cost large-cap gains over linear rank composites are mixed.

**Exploration-track experiments (ranked):**
- **E1:** a LightGBM ranker on about 25 point-in-time rank features vs an equal-weight
  composite. Fixed hyperparameters, 5 seeds × 3 windows, walk-forward with purge and
  embargo. **1 trial**, $0, minutes on a laptop. **Run 2026-10-31: ❌ no edge.** Model IC was about 0
  (paired t vs composite −0.80), and its Sharpe was 0.32 vs the composite's 0.39 vs SPY's 0.52 at 10 bps.
  See [Our backtest results](#our-backtest-results) → E1.
- **E2:** "Lazy Prices 2.0," the ChronoBERT embedding change of 10-K Item 1A/7, using a
  vintage with cutoff before the filing year. $0, CPU-hours.
- **E3:** a forward-only Claude filing reader, logged and never traded for 12–24 months.
  About $8–10/month with Sonnet 5.5 batch and a $25 cap. **Needs Jeff's spending
  approval.**
- **E4:** Chronos-Bolt vs HAR/EWMA as the volatility forecaster for B1. Low priority.

**LLM anti-contamination protocol:**
- Count evidence only after the model's training cutoff + 3 months.
- Backtest only with time-stamped models.
- Pin exact model IDs; any model or prompt change is a new series.
- Use append-only, hashed logs written before outcomes are known.
- No tools or web access during scoring.
- Anonymize as defense in depth only.
- Run a LAP canary test first.

Sources: [Sarkar-Vafa](https://www.semanticscholar.org/paper/e5097ccd4477c454e0df52945cef4ba74d255b91) ·
[Gao-Jiang-Yan LAP](https://arxiv.org/abs/2512.23847) · [Memorization problem](https://arxiv.org/html/2504.14765v2) ·
[Glasserman-Lin](https://arxiv.org/abs/2309.17322) · [ChronoBERT/GPT](https://arxiv.org/abs/2502.21206) ·
[≥54% survives](https://arxiv.org/html/2510.11677v1) · [Kim et al. withdrawn](https://arxiv.org/abs/2407.17866) ·
[TradingAgents](https://arxiv.org/html/2412.20138v5) · [FinAgent eval](https://arxiv.org/html/2505.07078v5) ·
[Alpha-mining survey](https://arxiv.org/html/2608.31041v1) · [TSFMs in finance](https://arxiv.org/abs/2511.18578) ·
[Nagel critique](https://www.nber.org/system/files/working_papers/w34104/w34104.pdf) ·
[Buncic critique](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5239006) ·
[RL robustness](https://www.arxiv.org/abs/2306.10950) · [BSIC GNN test](https://bsic.it/trading-the-network-ii-what-should-an-edge-mean/) ·
[Numerai models](https://docs.numer.ai/numerai-tournament/models) · [Krauss-Do-Huck](https://ideas.repec.org/a/eee/ejores/v259y2017i2p689-702.html)
## Intraday round 2: auction fills, overnight drift, and flow effects

**Researched:** 2026-10-31 (fresh web search, full text of Baltussen-Da-Soebhag 2025) · **Audit 2026-11-01**
(primary papers, NY Fed, exchange/Alpaca docs; ✎ = corrected, [A/B/C] = grade; details in
`research/audit/2026-11_literature_intraday_altdata_audit.md`) · **Re-verify by:** 2027-01-31 for Alpaca
order rules; academic findings yearly. **Audit headline: the overnight drift behind R2I-2 and the labs has
≈ vanished since 2021 by its authors' own account (item 2); Lou-Polk-Skouras was mis-cited (item 3).**

**Question:** round 1 found intraday edges of ≈ 5–8 bp against ≈ 5 bp costs. Are there
intraday-style edges > 10 bp a trade, or with very low turnover, that still work after 2015?
Can we trade more cheaply? Ranked by usefulness to this bot:

1. **Auction orders are the main cost lever.** [A, Alpaca docs]
   - Alpaca `time_in_force="opg"` / `"cls"` route to the primary exchange's auction. OPG is rejected
     09:28–19:00 ET, CLS 15:50–19:00; whole shares only. Exchange cutoffs are later (Arca MOC to 15:59,
     Nasdaq 15:55), so Alpaca's 15:50 binds.
   - No spread is crossed; SEC fee on sells ✎ ≈ 0.21 bp (FY2026 $20.60/M; was 0.28); impact ≈ 0 at $100k.
     ✎ **But the auction price isn't free:** closing prices deviate from the midquote and revert overnight
     (item 11) [A], and ETF close→open returns are inflated by more than 6%/yr by imbalances and wide
     overnight spreads (Lachance, JFM 2021) [A]. Daily-bar overnight returns overstate what auction
     orders capture; our 1 bp/side base is optimistic.
   - **Caveat: Alpaca *paper* fills OPG/CLS like market orders** at the bid/ask, not the auction price
     (✎ forum reports only [B]; the paper docs are silent on auctions).
   - Our check: the SIP daily `open` matches the first minute's open within 0.2 bp, and the
     daily `close` is the official close. Daily bars can therefore price auction fills.
2. **Overnight drift, conditional (Boyarchenko-Larsen-Whelan 2023, RFS)** [A in sample, **C today**].
   - Close → open earns more than half the E-mini S&P return (✎ 1998–2020, 3.6% of 5.9%/yr), mostly
     at 2–3 a.m. ET (European open; also Bondarenko-Muravyev, JFQA 2023 [A]).
   - Concentrated after end-of-day sell-offs, ✎ measured as *signed futures volume* 15:15–16:15 (not a
     price return): ✎ ≈ +17%/yr overnight (not "+20%"); after buy imbalances the reversal is ✎ "much
     more modest" (not negative). It scales with VIX (≈ 0 at VIX 12).
   - Mechanism: dealers who absorbed the selling are paid for holding inventory overnight.
   - ✎ **Decay:** BLW, "The Disappearing Overnight Drift" (NY Fed, 2026-07-01): 2021–2025 the 2–3 a.m.
     return ≈ 0 in ES, NQ and YM; closing-imbalance dispersion fell 6.5% → 2.9% and the link "much
     narrower". The NightShares overnight ETFs (NSPY/NIWM) closed after 14 months.
   - Tradable with one CLS buy and one OPG sell. → **R2I-2** (our SPY/QQQ 15:00 → 15:50 return is a
     price *proxy* for BLW's volume signal; its DEV edge leaned on 2020).
3. **Unconditional overnight ("night trading")** (Cliff-Cooper-Gulen 2008 [B]; Lou-Polk-Skouras
   JFE 2019 [A]; Knuteson, self-published [C]).
   - Cliff-Cooper-Gulen (1993–2006): overnight beat daytime in all 14 ETFs studied.
   - ✎ **Lou-Polk-Skouras don't say the market's intraday return is ≈ 0.** Their result is
     cross-sectional (momentum earns overnight, other anomalies intraday); with an opening VWAP ≈ 40%
     of the equity premium is intraday, and "all overnight" is partly an ETF-open artefact.
   - ✎ No paper documents a Treasury overnight drift (Hendershott-Livdan-Rösch, JFE 2020 [A]: beta is
     priced overnight only).
   - Alpha Architect (SPY 1993–2020): the edge holds gross and net in sample but is
     statistically weak, and smaller after 2000.
   - Pays 2 sides every day. → **R2I-1** (the baseline for R2I-2).
4. **Calendar rebalancing flows (Harvey-Mazzoleni-Melone 2025)** [B].
   - About $20T follows fixed stock/bond targets. When stocks are overweight, equity returns are about
     **−17 bp** (bonds +3 bp), ✎ resolving within ≈ two weeks (EDHEC 2026 slides; "next day" not
     confirmed). Strongest in the last week of the month.
   - Long-only reading: own SPY into month-end only when stocks lagged bonds month-to-date. → **R2I-3.**
5. **Turn of the month.**
   - Long-run evidence (1980–2024 rule: buy the close of T−1, sell the close of day 3)
     persists. Post-ETF work finds it concentrated in the first day of the month. [B]
   - Only 24 sides a year, so it's cost-insensitive. → **R2I-4.**
6. **Cross-sectional end-of-day reversal (Baltussen-Da-Soebhag 2025)** [A].
   - Stocks that fell from the open to 15:30 rebound in the last 30 minutes: **3.78 bp/day**
     VW L-S (t 10.7; 1993–2019); ✎ 3.41 bp is a six-factor alpha in the top size quintile.
   - ✎ The authors: "might not be exploitable by many investors after transaction costs". ❌
7. **Leveraged-ETF and gamma end-of-day flows.**
   - LETF rebalancing explains about ⅓ of late-day volatility (2006–2011, Rodier et al.); Barbon et al.:
     the sign is set by dealer gamma (paid OptionMetrics data). Market-level intraday momentum
     (✎ Gao-Han-Li-Zhou JFE 2018, SPY 1993–2013 [A]; Baltussen-Da-Lammers-Martens JFE 2021, gamma-driven
     [A]) has no peer-reviewed post-2013 test; our round 1 found ≈ 0 net. ❌
8. **Pre-FOMC drift:** it disappeared after 2015 (Kurov-Wolfe-Gilbert 2021, FRL) [B]. ❌
9. **Opening-gap fade / gap fill:** there are only blog base rates. ❌
10. **ORB / Zarattini follow-ups:** no spread, no slippage, 4× leverage; an independent 2015–2026
    replication on five indices nets ≈ 0. ❌
11. **Closing-auction price pressure reverses overnight** (Bogousslavsky-Muravyev, ✎ "Who trades at the
    close?", JFM 66, 2023; stocks 2010–2018) [A]. Deviations from the midquote revert half soon after
    the close and fully overnight. It supports the R2I-2 mechanism and warns that buying in the close
    auction on heavy-buy days pays that pressure.
12. ✎ **Month-end Treasury returns** (Hartley-Schwarz, Wharton WP 2019, 1990–2018) [B]: Treasuries earn
    their excess return in the last few days of the month (≈ 20–25 bp/month at 10y) from index-extension
    rebalancing; post-2018 evidence is blog-level. Needs a multi-night hold with a CLS exit
    (draft `research/prereg/draft_20261101_tlt_month_end.md`).

**What it means for the bot:** auction fills plus ≤ 1 round trip a day (or monthly) is the
only way intraday-style ideas clear costs. **Tested as R2I-1 … R2I-5. Nothing graduated**
([results](#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)). ✎ **Audit: all six slot4/slot7
lab sleeves grade C as edges** (decayed conditional drift; an unconditional drift partly due to the ETF
open; no primary support for `r_spy`, `o_iwm`, `o_tlt`). They stay useful as auction-fill meters and decay
monitors, the labs' stated purpose.

Sources: [Baltussen-Da-Soebhag EOD reversal](https://academicweb.nd.edu/~zda/EOD.pdf) ·
[Barbon et al. LETF/options flows](https://papers.ssrn.com/abstract=3925725) ·
[LETF end-of-day (CXO)](https://www.cxoadvisory.com/?p=22247) ·
[BLW: The Disappearing Overnight Drift (2026)](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) ·
[BLW staff report](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf) ·
[Lou-Polk-Skouras](https://personal.lse.ac.uk/polk/research/TugOfWar.pdf) ·
[Lachance JFM 2021](https://ideas.repec.org/a/eee/finmar/v52y2021ics138641812030032x.html) ·
[Overnight costs (Alpha Architect)](https://alphaarchitect.com/trading-costs-wipe-out-the-overnight-return-anomaly/) ·
[Harvey et al. slides (EDHEC)](https://www.edhec.edu/sites/default/files/2026-03/slides_EDHEC_Michele%20Mazzoleni%20%281%29.pdf) ·
[TOM 1980–2024](https://www.etftrends.com/etf-strategist-channel/turn-month-effect/) ·
[Pre-FOMC drift disappearing](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) ·
[ORB replication](https://www.mql5.com/en/blogs/post/776235) ·
[Bogousslavsky-Muravyev (JFM)](https://ideas.repec.org/a/eee/finmar/v66y2023ics1386418123000502.html) ·
[Hartley-Schwarz](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2019/12/17-19.Schwarz.pdf) ·
[Alpaca OPG/CLS rules](https://docs.alpaca.markets/docs/orders-at-alpaca) ·
[Alpaca paper OPG/CLS fills](https://forum.alpaca.markets/t/accurate-opg-and-cls-prices-for-paper-trading/3762)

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

## Structural edges: taxes, leverage, costs, and pre-2016 stock data

**Researched:** 2026-10-31 by the research agent (fresh web search) · **Re-verify by:**
2027-01-31 for rates and fees, 2027-10 for tax rules · **audited 2026-11-01** (A/B/C grades: see Strategy evidence)

- **⚠️ B1's edge may vanish in a taxable account.** Its 2.7× annual turnover realizes
  gains (many short-term) that buy-and-hold SPY never does. Estimated tax drag is
  30–100 bps/yr (unverified, to be measured), versus a Sharpe edge of only 0.08. In an
  IRA it doesn't matter. → **Account type is decisive.**
- **Alpaca can't choose which tax lots to sell** [C: its docs describe compressed FIFO only for average entry
  price; no explicit statement on lot selection]. It uses compressed FIFO, and its 1099
  flags wash sales only on an exact symbol in the same account. Any tax-aware strategy
  needs its own lot ledger.
- **Tax-loss harvesting / direct indexing (taxable only):**
  - Chaudhuri-Burnham-Lo (FAJ 2020; CRSP top 500, 1926–2018, before trading costs): 1.08%/yr unconstrained,
    0.82%/yr under wash-sale rules [B]. Vanguard (2024; 400-stock, 15-year simulation): 0.47–1.27%/yr across
    four investor profiles, as low as 0.12% in an ETF-like case [B].
  - The benefit decays without new cash: AQR's cumulative harvested losses level off near 30% of initial
    capital after years 5–10 (JBIS 2023) [B].
  - Wealthfront's S&P 500 Direct: *realized tracking error* ≈ 0.63% (Dec 2024–2025) [C, vendor]. Parametric
    typically holds 300–400 names. *Audit 2026-11: "≈200 names for ≈1% TE" has no source; removed.*
  - Realistic value: +50–100 bps/yr for years 1–5, then +20–40.
  - Wash-sale window is 61 days, applies across your own and your spouse's accounts,
    and an IRA repurchase permanently disallows the loss.
  - 2026 long-term rates are 0/15/20% plus 3.8% NIIT. Net losses offset $3k/yr of
    ordinary income, and the rest carries forward.
- **Leverage (a policy change):**
  - Alpaca margin is 6.50% (support page, Sep 2026; about T-bill + 2.6 pp), and Reg T allows 2× overnight [A].
  - SSO (2× S&P, net expense ratio 0.84%, gross 0.88%, waiver to 2027-09-30; UPRO 0.88%) is cheaper leverage, at
    roughly 1.2–1.3 pp per unit of extra exposure (embedded swap financing not disclosed as one number) [B].
  - Daily-reset funds lose ≈ ½(L² − L)σ² a year to volatility drag (Avellaneda-Zhang, SIAM J. Fin. Math 2010)
    [A, theory]; no peer-reviewed live study of vol-targeted leveraged-ETF portfolios found [C for the idea].
  - Levering B1 to SPY's vol (about 1.43× cap) adds an estimated **+30–90 bps/yr with
    wide error bars**. It's negative if B1's true Sharpe edge is 0. Max drawdown goes
    back to about SPY's.
  - Box-spread financing on Alpaca is not yet confirmed for retail.
  - **Tested 2026-10-31 on the R4-1 core portfolio** (round 5 exploration, Our backtest results → Round 5):
    levered to SPY's vol with a 2× cap at T-bill + 2.6 pp, it beat SPY in 1993–2015 (10.3% vs 8.9% CAGR)
    but not in DEV (10.5% vs 11.6%), with no margin calls in 1980–2022. The 2× ETF route was within
    0.1–0.6 pp of margin. (That run charged SSO 0.89%/yr, the prereg's conservative figure, vs 0.84% here.)
- **Free cost wins:**
  - **Trade VOO/IVV (0.03%) instead of SPY (0.0945%), keeping SPY as the benchmark:
    about +6–7 bps/yr.**
  - Keep cash in SGOV/BIL (SGOV 30-day SEC yield 3.79% on 2026-10-29, Treasury interest usually state-tax-exempt)
    rather than Alpaca's 3.56% sweep: +2–10 bps.
  - SEC fee is $20.60/M of sales (from 2026-04-04; $0 before) and FINRA TAF $0.000195/share, capped at
    $9.79/trade (passed through), so about 0.3 bps/yr for B1 [A]. *Audit 2026-11:* TAF is **paused 2026-10-01 →
    12-31** (SR-FINRA-2026-021); 2027: $0.000232/share, cap $11.61.
  - Real SPY-class slippage is likely 1–2 bps vs our 5 bps assumption, so our
    backtests are conservative.
  - Securities lending: skip. It's near 0 for mega-caps, payments-in-lieu are taxed as
    ordinary income, and lent shares lose SIPC coverage.
- **Pre-2016 stock-level testing:**
  - **Best free path: Open Source Asset Pricing (Chen-Zimmermann, CFR 2022, CRSP-based, ≈ 205 predictors'
    portfolio returns; 98% of 161 originally significant ones reproduce, gross, in-sample [A]) plus Ken French
    portfolios.** Test our signal
    definitions on value-weighted top quintile minus market, 1990–2015, **post-
    publication months only**. That's 25 extra years for free.
  - Tiingo's free tier includes some dead tickers but has tight limits; check coverage
    first. Yahoo and Stooq lack delisted names. Clean paid options (Sharadar, Norgate,
    CRSP) would be Jeff's decision.

Sources: [Chaudhuri-Burnham-Lo](https://dspace.mit.edu/bitstream/handle/1721.1/135992/SSRN-id3351382.pdf) ·
[AQR direct indexing](https://www.aqr.com/-/media/AQR/Documents/Journal-Articles/AQR-JBISFall23-Beyond-Direct-Indexing-Dynamic-Direct-LongShort-Investing.pdf?sc_lang=en) ·
[Vanguard TLH](https://corporate.vanguard.com/content/dam/corp/research/pdf/tax_loss_harvesting_why_a_personalized_approach_is_important.pdf) ·
[Wealthfront S&P direct](https://research.wealthfront.com/whitepapers/s-p-500-direct/) ·
[Parametric position counts](https://parametricportfolio.com/blog/how-position-counts-can-affect-direct-indexing-potential) ·
[Kitces wash sales](https://www.kitces.com/blog/irs-shuts-down-wash-sale-evasion-technique/) ·
[2026 cap-gains thresholds](https://www.kiplinger.com/taxes/irs-updates-capital-gains-tax-thresholds) ·
[Alpaca lot methods](https://docs.alpaca.markets/us/docs/position-average-entry-price-calculation) ·
[Alpaca 1099 FAQ](https://alpaca.markets/support/frequently-asked-questions-about-your-2025-1099-tax-statements) ·
[Alpaca fractional](https://docs.alpaca.markets/us/docs/fractional-trading) ·
[Alpaca margin rate](https://alpaca.markets/support/determine-margin-account) ·
[Alpaca margin rules](https://docs.alpaca.markets/us/docs/margin-and-short-selling) ·
[SSO](https://www.proshares.com/our-etfs/leveraged-and-inverse/sso) ·
[SEC fee 2026](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) ·
[FINRA TAF pause](https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-021.pdf) ·
[Alpaca reg fees](https://docs.alpaca.markets/us/docs/regulatory-fees) ·
[Alpaca high-yield cash](https://alpaca.markets/blog/alpaca-launches-high-yield-cash-program-for-trading-api-users-enabling-growth-on-deposits/) ·
[Alpaca securities lending](https://docs.alpaca.markets/us/docs/fully-paid-securities-lending) ·
[Open Source Asset Pricing](https://www.openassetpricing.com/) ·
[BAB](https://research-api.cbs.dk/ws/portalfiles/portal/60082899/lasse_heje_pedersen_et_al_betting_against_beta_publishersversion.pdf)

## How professional quant funds work, and a target architecture

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check yearly · **audited 2026-11-01** (A/B/C grades: see Strategy evidence)

**Key evidence:**
- **Backtest → live decay is brutal.**
  - 215 bank alt-beta strategies: median Sharpe fell from **1.20 in backtest to 0.31
    live** (≈ 73% decay), and the most complex decayed the most (Suhonen-Lennkh-Perez, JPM 2017) [B].
  - 888 Quantopian algorithms: backtest Sharpe predicted live Sharpe with **R² < 0.025** (Wiecki et al. 2016) [B].
  - Smart-beta indexes earned ≈ 3%/yr market-adjusted before ETF listing vs −0.5% to −1% after (Huang-Song-Xiang,
    "The Smart Beta Mirage", JFQA 2024) [B]. *Audit 2026-11: attribution fixed (2.77% was a press figure).*
- **The industry record:** 85.6% of active US large-cap funds trailed the S&P 500 over 10 years to YE2025
  (SPIVA) [A] (*audit: was 84%, the YE2024 figure*), and persistence decays toward random. USMV trailed SPY over
  10 years [C, third-party data; QUAL unverified], and AQR Style Premia lost 12.4%, 8.2% and 22.0% in 2018–2020
  (SEC filing) [A].
- **Our round-1 result is the expected outcome, not a bug.**
- **Allocation:** 1/N beats optimizers (DeMiguel-Garlappi-Uppal 2009), so never estimate
  expected returns for the allocator. Use risk-based weights with shrinkage (Ledoit-Wolf).
  HRP is pointless for fewer than 5 sleeves.
- **B1 and a quality sleeve are both US-equity beta** (correlation likely > 0.9), so real
  diversification needs a different return source, e.g. a multi-asset trend sleeve
  (GTAA-5).
- **Costs:** at our size, market impact is about 0. Trading partway toward an "aim"
  portfolio with bands (Gârleanu-Pedersen) is right, and our buffers and bands are crude
  versions of it.
- **Detecting a +0.3 Sharpe edge live at t = 2 takes about 44 years** ((2/0.3)², iid) [A]. So live kill
  rules must target *implementation drift* and distribution breaks, not "is the alpha
  significant".
- **Unattended operation, lessons from Knight Capital** (SEC 2013) [A]: 97 unread error emails and no
  aggregate pre-send limit. Every alert must change the system's state automatically:
  - **HALT-SAFE:** freeze orders and hold positions (reconciliation mismatch, bad data,
    failed validation, caps exceeded, missed heartbeat);
  - **DEGRADE:** skip the rebalance and retry;
  - **LOG:** weekly digest.

**Process rules adopted (see ISSUES.md backlog):**
1. A committed pre-registration file before every trial, with the primary metric being
   PSR of excess-over-SPY returns.
2. At most 3 free parameters, set to literature defaults. A plateau test: ±25%
   neighbors must also pass.
3. Evidence from outside DEV is required: pre-2016 history plus CSCV/PBO < 0.5, and a
   Harvey-Liu haircut using the global trial count.
4. A new sleeve is admitted on its *marginal* contribution: it must raise the combined
   portfolio's excess PSR, survive 20 bps, and have correlation < 0.7 with existing
   sleeves.
5. Pre-committed incubation and kill rules: at least 3 months of paper before live,
   pass/fail on implementation tracking, and demotion only at quarterly review on
   99th-percentile Monte Carlo drawdown or time-underwater breaches. Never demote on
   short-run underperformance.

*Built 2026-10-31:* the allocator (`portfolio/allocator.py`: fixed budgets, Ledoit-Wolf
inverse-vol, a 50/50 blend, quarterly with a 5% band, an optional vol overlay, no expected returns), the deployment
registry (`research/deployments.csv`), and Monte Carlo drawdown/underwater bands for rule 5
(`backtest/stress.py`; B1's numbers are in *Our backtest results → Stress rehearsals*).

**Honest target:** Sharpe about +0.05 to +0.15 over SPY, max drawdown 50–70% of SPY's,
and CAGR 1–3 points/yr *below* SPY in bull markets, catching up in bear markets. The
bot's real edge is discipline (no behavior gap, low cost, risk control), not a hidden
alpha source.

Sources: [Suhonen via CXO](https://www.cxoadvisory.com/big-ideas/live-performance-of-alternative-beta-products/) ·
[Quantopian OOS](https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/) ·
[Smart Beta Mirage](https://doi.org/10.1017/S0022109023000674) ·
[SPIVA YE2025](https://www.spglobal.com/spdji/en/spiva/article/spiva-us-year-end-2025/) ·
[SPIVA persistence](https://www.spglobal.com/spdji/en/documents/spiva/persistence-scorecard-year-end-2025.pdf) ·
[Factor ETFs vs SPY](https://stockanalysis.com/etf/compare/spy-vs-qual-vs-mtum-vs-usmv/) ·
[DeMiguel et al.](https://ideas.repec.org/a/oup/rfinst/v22y2009i5p1915-1953.html) ·
[Ledoit-Wolf](https://econ-papers.upf.edu/papers/691.pdf) · [HRP](https://papers.ssrn.com/abstract=2708678) ·
[Gârleanu-Pedersen](https://www.nber.org/papers/w15205) · [AQR trading costs](https://papers.ssrn.com/abstract=3229719) ·
[Craftsmanship alpha](https://www.aqr.com/Insights/Research/Journal-Article/Craftsmanship-Alpha-An-Application-to-Style-Investing) ·
[Asness on factor timing](https://quantpedia.com/cliff-asnesss-aqr-view-on-factor-timing/) ·
[Harvey-Liu backtesting](https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF) ·
[JKP replication](https://www.nber.org/papers/w28432) · [Knight Capital SEC](https://www.sec.gov/news/press-release/2013-222)
## Long price history (pre-2016) for ETF robustness checks

**Researched:** 2026-10-31 (fresh web search plus direct probing of each source; RESEARCH.md
had no entry) · **Re-verify by:** 2027-01-31 (free endpoints change without notice)

**Why:** DEV has about 6 usable years, which allows only about 5 independent trials (see
[Timing… → trial budget](#timing-allocation-ml-and-intraday-evidence-review)). ETF-level
strategies can also be checked on 1993–2015, which includes 2000–02 and 2008. The code is
`data/longhist.py` (`load_long_history`, `long_panels`); the period is
`backtest/periods.py → PRE_DEV`.

**Source comparison (probed 2026-10-31):**

| Source | Status | Adjustment | Terms | Verdict |
|---|---|---|---|---|
| **Yahoo chart API** (`query1.finance.yahoo.com/v8/finance/chart/SYM?period1=0…&events=div,split`) | Works with plain `requests` and a browser User-Agent. No key; full history back to inception (SPY 1993-01-29) | OHLC is split-adjusted. Dividend events (including mutual-fund capital-gain distributions) carry ex-dates. `adjclose` = split + dividend | Unofficial. Secondary summaries of Yahoo's terms: personal, non-commercial use only; redistribution and automated collection "without permission" are forbidden (primary text not re-read). A gray zone: acceptable for private research at low request rates, never for redistribution | ✅ **Chosen** (ETFs + proxies) |
| **FRED** (`fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3`) | Works, no key. DTB3 daily since 1954 | n/a (yield series) | US-government data, public domain (cite FRED) | ✅ **Chosen** for the cash proxy |
| Stooq CSV (`stooq.com/q/d/l/?s=spy.us&i=d`) | **Blocked.** Returns a JavaScript proof-of-work page. Since early 2026, downloads need a CAPTCHA-issued API key and have undisclosed quotas (pandas-datareader issue #1012) | Stooq's US data is split- and dividend-adjusted | Personal use | ❌ Can't be automated now |
| Tiingo free tier | Needs an account and an API key (a CLAUDE.md §3 credentials trigger). About 500 symbols/month, 50 requests/hour, 1,000/day (third-party figures) | Good adjusted OHLC | Personal use, no redistribution | Backup only. Jeff would have to create a key |
| yfinance (Python library) | Wraps the same Yahoo endpoint | Same | Same | Not needed: one `requests` call does the job without a new dependency |

*Audit 2026-11-01 (**A**, re-probed):* the Yahoo chart call still works (SPY from 1993-01-29, 8,497 bars,
136 dividends). FRED DTB3 CSV works with no key. Stooq still serves a JavaScript challenge page. Yahoo's
terms and the Tiingo limits are **C**. "Alpaca's SIP daily close includes post-close prints" is **C**
(it fits the data but isn't confirmed by Alpaca). Re-verify by stays 2027-01-31.

**Adjustment method (ours):** we start from Yahoo's split-adjusted OHLC and its dividend
events. Every bar before an ex-date is multiplied by `1 − D/close(ex−1)` (the CRSP/Yahoo
method), using only ex-dates ≤ the requested `end`, and the series is normalized so the last
close is the real price. Over 1993–2015 this reproduces Yahoo's own `adjclose` to **0.0 bp**
on every ETF and proxy, except where we repaired a bad record (see the next list). Volume is
split-adjusted shares.

**Data defects found and handled:**
- **Misdated distributions.** Yahoo stamped VUSTX's 6.4% Dec-1992 distribution on 12-31
  instead of the real ex-date, 12-11, which creates a fake −5.7% day and a fake +6.8% day.
  `repair_dividend_dates()` moves a ≥2.5% distribution to the matching NAV drop within 30
  days, but only when that drop is ≥4σ of the window's other daily moves. It fires once
  across all 23 series (VUSTX 1992). A looser rule made false moves in Dec-2008 (VGTSX, VNQ),
  so the σ guard matters.
- Mutual-fund proxies are NAV-only: open = high = low = close, volume 0. Because the vector
  engine fills at the next open, these fill at the next day's NAV, a one-day delay.

**Cross-validation vs Alpaca (adjustment=all).** DEV 2016-01-04 → 2022-12-30: 1,761 daily
close-to-close returns per ETF, on identical calendars (no missing days on either side).

| ETF | Max \|daily diff\| | Date | Days > 10 bp | Corr | CAGR Yahoo | CAGR Alpaca | CAGR diff |
|---|---|---|---|---|---|---|---|
| SPY | 269 bp | 2020-03-13 | 44 | 0.9948 | 11.63% | 11.48% | **+15.4 bp** |
| QQQ | 18 bp | 2022-09-19 | 2 | 1.0000 | 14.45% | 14.50% | −5.4 bp |
| IWM | 140 bp | 2020-03-17 | 47 | 0.9989 | 8.23% | 8.23% | +0.1 bp |
| EFA | 216 bp | 2020-03-17 | 7 | 0.9983 | 4.83% | 4.83% | +0.0 bp |
| EEM | 126 bp | 2020-03-17 | 28 | 0.9994 | 4.97% | 4.97% | +0.1 bp |
| TLT | 18 bp | 2016-08-01 | 3 | 0.9999 | −0.66% | −0.69% | +2.7 bp |
| IEF | 14 bp | 2016-08-01 | 1 | 0.9999 | 0.22% | 0.20% | +2.0 bp |
| AGG | 263 bp | 2020-03-13 | 6 | 0.9377 | 0.84% | 0.79% | +5.0 bp |
| GLD | 321 bp | 2020-03-17 | 8 | 0.9912 | 7.42% | 7.42% | 0.0 bp |
| DBC | 139 bp | 2018-12-26 | 6 | 0.9992 | 9.82% | 10.04% | −21.4 bp |
| VNQ | 957 bp | 2020-03-17 | 16 | 0.9735 | 4.72% | 4.72% | +0.3 bp |
| BIL | **10,003 bp** | 2017-11-30 | 1 | 0.0004 | 0.89% | 11.41% | **−1,052 bp** |
| SHY | 5 bp | 2016-08-01 | 0 | 0.9970 | 0.58% | 0.57% | +0.9 bp |

What explains the gaps (checked against raw bars and dividend records):
- **Alpaca's adjusted BIL series is broken.** It doesn't apply BIL's 1-for-2 reverse split on
  2017-11-30, so Alpaca shows a fake **+100% day**. Yahoo has it right. **Fixed 2026-10-31 in
  the loaders** (`data/corporate_actions.py`, used by `BulkBars` and `AlpacaDataSource`): Alpaca's
  own corporate-actions feed lists the split (`reverse_splits`, ex 2017-11-30, old_rate 2 →
  new_rate 1), so the repair is evidence-based. Repaired Alpaca BIL: DEV CAGR 0.89% (Yahoo 0.89%),
  max daily move 0.06%. A scan of all 1,252 cached adjusted symbols found no other unadjusted
  split in DEV (52 clean-ratio jumps checked; the rest are real moves or already adjusted).
- **Alpaca misses two SPY dividends** (ex-dates 2016-03-18 and 2018-06-15, about 0.5% each):
  the Alpaca adjusted/raw ratio doesn't step on those dates, and Alpaca's corporate-actions feed
  doesn't list them either. That accounts for SPY's +15 bp/yr, so our DEV SPY benchmark is
  understated by about 1% in total. The effect is small and slightly favors strategies when
  they're compared with SPY. **Fixed 2026-10-31** (`data/benchmark.py`,
  `benchmark_total_return`): Alpaca bars are kept and only the missed distributions are patched
  from longhist's Yahoo dividend calendar (detected where the adjusted/raw factor fails to step by
  `1 − D/close`). It patches exactly those two dates; patched SPY DEV CAGR is 11.633% vs Yahoo
  11.634% (unpatched 11.480%), on identical calendars. We patch Alpaca rather than use Yahoo total
  return directly so the benchmark keeps the same SIP closes as the strategy panels (Yahoo's
  official closes differ by up to ~2.9% on single March-2020 days, which would add noise to
  excess returns). `research.run_dev` and `holdout.run_holdout` patch by default.
  **⚠ Prior DEV SPY benchmark figures were understated by ~15 bp/yr.** Every registry row and
  every SPY CAGR/Sharpe quoted in this file before 2026-10-31 used unpatched Alpaca SPY (e.g. SPY
  DEV CAGR ≈ 11.48% should read ≈ 11.63%). Those rows were not re-run or edited; strategy edges
  vs SPY quoted there are ~0.15%/yr too generous. Rows from patched runs carry
  `[bench:spy_tr_patched]` in `notes`.
- **On volatile days, Alpaca's daily close isn't the official close.** On 2020-03-12 Alpaca's
  raw SPY close is 255.24 vs the official 248.11 (Yahoo); on 03-18 it's 235.69 vs 240.00.
  This fits post-close prints being included in the SIP daily bar (likely, not confirmed).
  It's noise rather than bias: IWM, EFA, EEM, GLD, and VNQ CAGRs agree to <1 bp. It
  explains every large single-day diff in March 2020.
- DBC 2018-12-26: a one-day 136 bp disagreement around the Dec-2018 distribution (ex
  12-24). It's unresolved which vendor is right. Cost: −21 bp/yr over DEV.
- **22 more ETFs checked 2026-10-31** (round 5: MDY, EWJ, EWG, EWU, EWC, EWA, EWZ, FXI, the nine
  sector SPDRs, TIP, LQD, HYG, SLV, UUP; `longhist_checks.py crossval --symbols … --fetch`, which
  downloads missing Alpaca DEV bars): identical calendars, CAGRs within ±12 bp/yr (sector SPDRs
  +5 to +12 bp, consistent with Alpaca missing some distributions, as for SPY). Two Alpaca defects:
  **XLF's adjusted bars ignore the 2016-09-19 XLRE spin-off** (a fake −17.8% day, CAGR −282 bp/yr;
  Yahoo treats the spin-off as a price adjustment and is continuous), and **EWA has a bad
  2019-03-06 print** (+10.0%, then −9.3% the next day). Large March-2020 one-day gaps (EWZ 922 bp,
  XLE 577 bp, MDY 318 bp) are the known SIP-close timing noise; two-day sums agree. Any live or DEV
  path that uses Alpaca XLF across 2016-09 needs a repair first (ISSUES → Known bugs).
- Bond ETFs: 5–18 bp one-day differences on a few ex-dates (dividend timing).

**Proxies for pre-inception history** (`extend=True`, Yahoo tickers), with tracking measured
over each overlap (ETF inception → 2022):

| ETF | Proxy | Starts | Monthly corr | Tracking error (ann.) | CAGR proxy − ETF |
|---|---|---|---|---|---|
| SPY | VFINX (Vanguard 500) | 1980 | 0.998 | 0.9% | +0.9 bp |
| QQQ | ^NDX (price only, no dividends) | 1985-10 | 0.999 | 0.9% | −55 bp |
| IWM | NAESX (Vanguard Small-Cap) | 1980 | 0.990 | 2.9% | +102 bp |
| EFA | VGTSX (Total International, includes EM) | 1996-04 | 0.987 | 2.9% | +44 bp |
| EEM | VEIEX | 1994-05 | 0.982 | 4.1% | +45 bp |
| TLT | VUSTX (active long Treasury) | 1986-05 | 0.991 | 2.4% | −9 bp |
| IEF | VFITX (active intermediate Treasury) | 1991-10 | 0.981 | 2.3% | −47 bp |
| AGG | VBMFX | 1986-12 | 0.970 | 1.0% | +4 bp |
| VNQ | VGSIX | 1996-05 | 0.9995 | 0.7% | −9 bp |
| SHY | VFISX | 1991-10 | 0.957 | 0.5% | +26 bp |

There's no proxy for **GLD** (starts 2004-11) or **DBC** (starts 2006-02). The free
candidates track badly: GC=F is front-month futures from 2000 with roll jumps, and ^SPGSCI is
a spot index with no roll yield or collateral. For **BIL** (starts 2007-05), use `CASH`
instead. `CASH` is built from DTB3 (bond-equivalent yield, accrued daily at the previous
day's rate). Against BIL over 2007–2022 it returns 0.78% vs 0.65% CAGR; the 13 bp gap is
about BIL's expense ratio.

**What it means for the bot:**
- PRE_DEV = 1993-01-29 → 2015-12-31, SPY's own history. With `extend=True`, SPY and IWM reach
  back to 1980 through proxies. Proxies are second-best: use them to ask "does it survive the
  1980s and 1987?", not for headline numbers.
- A multi-asset ETF strategy's window is limited by its youngest ETF. GTAA-5 with DBC and VNQ
  has a real window of 2006-02 → 2015 (which still covers 2008); it's longer only with
  proxies.
- Run each finished DEV candidate on PRE_DEV **once**, log it as `kind="robustness_predev"`
  (`periods.run_predev`), and never re-tune after seeing the result.
- The Alpaca BIL bug is fixed in the loaders (2026-10-31); DEV results that held BIL before
  `stock_inputs.repair_unadjusted_splits` existed are still suspect.

Sources: [pandas-datareader #1012 (Stooq key)](https://github.com/pydata/pandas-datareader/issues/1012) ·
[Fund Manager forum: Stooq limits](https://fundmanagersoftware.com/forum/viewtopic.php?p=28786) ·
[Stooq on API Evangelist](https://providers.apievangelist.com/providers/stooq/) ·
[Tiingo docs: rate limits](https://www.tiingo.com/documentation/general) ·
[QuantStart: Tiingo coverage](https://www.quantstart.com/articles/evaluating-data-coverage-with-tiingo/) ·
[yfinance README (points to Yahoo's terms)](https://github.com/ranaroussi/yfinance) ·
[FRED DTB3](https://fred.stlouisfed.org/series/DTB3) ·
[Faber, A Quantitative Approach to Tactical Asset Allocation](https://papers.ssrn.com/abstract=962461)

---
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

## Stock-selection signals: what survives (cross-sectional)

**Researched:** 2026-10-31 by the research agent (fresh web search, plus our own recomputation
of Ken French factor data) · re-check yearly

> ⚠️ **Holdout contamination note:** this recomputation covered **2016-01 → 2026-09**, which
> overlaps our locked holdout (2023+). It used market-wide factor returns, not our
> strategies, but it can still bias signal choice. **Mitigation:** choose signals mainly
> on their **1963–2015** record (column 1 below). Read the eventual holdout result as
> slightly weaker evidence than a fully clean test.

**Meta-evidence** (*audited 2026-11-01 against primary sources; grades as in
[Strategy evidence](#strategy-evidence-what-actually-beats-the-market)*):
- Anomaly returns are 26% lower out of sample and **58% lower after publication** (McLean & Pontiff, JF 2016,
  97 predictors) [A]. *Audit 2026-11: corrected (was "35–58%").* Chen, Lopez-Lira & Zimmermann (arXiv 2212.10317,
  WP): post-sample returns are ≈ 50% of in-sample for peer-reviewed *and* data-mined signals alike [B]. **Plan on
  half the backtest return.**
- 65% of 452 anomalies fail |t| ≥ 1.96 (82% fail t ≥ 2.78) with NYSE breakpoints and value weights
  (Hou-Xue-Zhang, RFS 2020) [A].
- Most *themes* replicate globally, except seasonality, leverage, and size (Jensen-Kelly-Pedersen, JF 2023;
  judged on CAPM alpha, weaker in micro caps) [A]. In their tangency portfolio, profitability, investment and
  size are the themes other factors displace.
- **Net of costs and decay, the average anomaly earns about 4 bps/month (strongest ≈ 10 bps), and
  combinations about 20 bps/month (≈2.4%/yr)** (Chen & Velikov, JFQA 58(3) 2023, online 2022; 204 anomalies; price impact
  excluded, so truth is likely lower) [A]. That's the realistic ceiling.
- Long-only: long legs supply nearly all of size, ≈ 60% of value and ≈ half of momentum profits; value is weak in
  the largest stocks (Israel & Moskowitz, JFE 2013) [B].
  *Our own small/mid test (SM-1, 2026-10-31, ranks 501–2000 with spread costs):* the composite beats IWM after
  conservative costs (excess Sharpe 0.59 vs 0.42) but not SPY (0.63), and only net issuance has a t ≈ 2 IC; see
  [Our backtest results → SM-1](#our-backtest-results).
- Low turnover (< 50% a month) plus **buy/hold buffers** is the main cost fix
  (Novy-Marx & Velikov, RFS 2016) [A].

**Ken French, large-cap or long-leg returns vs the market (gross):**

| Signal | 1963–2015 | 2016–2026 |
|---|---|---|
| Big high-profitability leg | +0.9%/yr | +1.8% (t=1.6) |
| Low-accruals quintile | +2.1% (t=2.7) | +2.4% (t=1.3) |
| Heavy issuers (avoid) | −3.6% (t=−4.2) | −4.5% (t=−1.3) |
| Big momentum winners | +3.1% (t=3.4) | −0.2% |
| Value (HML long-short) | +4.2% | +0.2% |
| Low-beta quintile | +0.1% | −5.4% |
| Short-term reversal | +5.8% | −0.5% |

Over 2016+ only profitability, low accruals, and avoiding issuers pointed the right way,
and **none is statistically significant**. The standard error of the Sharpe ratio over 7
years is about 0.38, so **a Sharpe edge of 0.1–0.2 over SPY can't be detected in our
development window.** Favor signals with long out-of-sample histories.

**Shortlist (free data, code-ready).** Universe: top 1,000 US stocks by market cap,
point-in-time, price ≥ $5, 60-day median dollar volume ≥ $5M. Score: percentile ranks,
winsorized 1/99, equal-weight composite. Portfolio: long-only top ~50, monthly, **buy in
the top 5% / sell below the top 15% (buffer)**. Fundamentals usable from the XBRL `filed`
date + 1 trading day.

1. **Gross profitability:** (Revenue TTM − COGS TTM) / assets. Core.
2. **Low accruals / cash profitability:** −(NI TTM − CFO TTM) / average assets. Core. ⚠️ Green-Hand-Soliman
   (Mgmt Sci 2011): US accrual hedge returns "no longer reliably positive" [B]; keep only as part of the composite.
3. **Avoid net issuers:** −ln(split-adjusted shares_t / shares_t−12m), and hard-exclude
   the top 20%. Core. ⚠️ Split-adjust, or splits look like issuance.
4. **Insider cluster buys:** ≥2 insiders with open-market buys (code P) within 30 days.
   Overlay, held 3–6 months.
5. **Earnings momentum:** SUE from XBRL EPS (seasonal random walk, 8-quarter std), keyed to
   the **8-K Item 2.02 date**, not the 10-Q date, plus the 3-day announcement return.
   Largely subsumes price momentum (Novy-Marx, NBER w20984, unpublished WP [C]; "twin momentum" work finds both
   carry separate information).
   *Tested 2026-10-31 (E-PEAD8K, DEV, top-500): EAR shows no drift (Q5 −0.1%/60d, t −0.1); SUE dated at
   the 8-K is monotone but not significant (Q5 +0.8%, t 1.8; portfolio +1.2%/yr vs SPY at 10 bps, t 0.5).
   Not promising. See [E-PEAD8K](#e-pead8k-post-earnings-drift-keyed-to-the-8-k-item-202-exploration-dev-only-run-2026-10-31--not-promising).*
6. **52-week-high proximity:** close / 252-day max high.
7. **Residual 12-1 momentum, volatility-scaled** (FF3 residuals, 36 months). About double
   raw momentum's Sharpe (≈ 0.90 vs 0.45 gross, 1926–2009; Blitz-Huij-Martens, JEF 2011) [B]; crash-prone.
8. **Industry momentum** (6-month, FF-49 industries via SIC). Low weight.

Optional: FINRA days-to-cover (free, using the publication date). Also Lazy Prices
(10-K similarity), from the timing review above.

**Don't bother:** analyst revisions (not free), short-term reversal, calendar
seasonality, low-beta/BAB as alpha (use for sizing only), standalone Piotroski, asset
growth, size, standalone value, deep learning stock pickers (Avramov-Cheng-Metzker, Mgmt Sci 2023: excluding
microcaps, distressed firms or high-vol periods "considerably attenuates" ML profits [B]; the "−62%" figure is
press-only [C]), and microcap-only anomalies. BAB's returns come mostly from hidden equal-weighting
(Novy-Marx & Velikov, JFE 2022) [B].

**Combining:** equal-weight rank composites are the default. Trading the characteristics jointly cuts turnover
≈ 72% (24% → 6.7%/month) and raises the number of jointly significant characteristics from 6 to 15 once costs are
included (DeMiguel-Martin-Utrera-Nogales-Uppal, RFS 2020) [B]. *Audit 2026-11: corrected (was "cuts costs 65%,
doubles").* Lewellen (CFR 2015) finds simple combined forecasts work out of sample, gross, strongest in small
stocks [B].
Gradient boosting on ranks is at most a later comparison, counted as a separate trial.

Sources: [McLean-Pontiff](https://Www.Gwern.net/doc/economics/2016-mclean.pdf) ·
[Chen-Zimmermann](https://www.federalreserve.gov/econres/feds/files/2018033pap.pdf) ·
[Open Source AP](https://arxiv.org/abs/2209.13623v3) · [Hou-Xue-Zhang](https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2019-2133..html) · [Chen-Lopez-Lira-Zimmermann](https://arxiv.org/abs/2212.10317) · [Israel-Moskowitz](https://doi.org/10.1016/j.jfineco.2012.11.005) ·
[JKP replication](https://www.nber.org/papers/w28432) ·
[Chen-Velikov JFQA](https://doi.org/10.1017/S0022109022000874) ·
[Novy-Marx & Velikov](https://www.nber.org/papers/w20721.pdf) · [Fama-French 2008](https://ideas.repec.org/a/bla/jfinan/v63y2008i4p1653-1678.html) ·
[Ken French data](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) ·
[Accruals demise](https://pure.psu.edu/en/publications/going-going-gone-the-apparent-demise-of-the-accruals-anomaly/) ·
[Momentum crashes](https://www.nber.org/papers/w20439) ·
[Residual momentum](https://www.cxoadvisory.com/momentum-investing/idiosyncratic-pure-or-residual-momentum-as-a-stock-return-predictor) ·
[Fundamental momentum](https://mysimon.rochester.edu/novy-marx/research/FMFM.pdf) ·
[52-week high](https://alphaarchitect.com/the-secret-to-momentum-is-the-52-week-high/) ·
[PEAD debate](https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again/) ·
[Industry momentum](https://ideas.repec.org/a/bla/jfinan/v54y1999i4p1249-1290.html) ·
[BAB critique](https://mysimon.rochester.edu/novy-marx/research/BABAB.pdf) ·
[Piotroski reversal](https://www.cxoadvisory.com/fundamental-valuation/revisiting-performance-of-piotroskis-fscore/) ·
[Days to cover](https://nber.org/papers/w21166) · [FINRA short interest](https://www.finra.org/finra-data/browse-catalog/equity-short-interest/data) ·
[Combining characteristics](https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2180-2222..html) ·
[Lewellen 2015](https://nowpublishers.com/article/Details/CFR-0024) ·
[Avramov-Cheng-Metzker](https://doi.org/10.1287/mnsc.2022.4449)

## Timing, allocation, ML, and intraday: evidence review

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check yearly · **audited 2026-11-01**
against primary sources (A/B/C grades: see Strategy evidence);
the DSR formulas were verified (see [Deflated Sharpe ratio](#deflated-sharpe-ratio-multiple-testing-correction))

**Bottom line:** no credible timing or allocation overlay reliably beats SPY's *CAGR* in a
bull decade like 2016–2026. The realistic win is a **higher Sharpe and smaller drawdown**.
Beating SPY's CAGR from there requires leverage, which our risk policy currently forbids.

| Approach | Evidence | Verdict / spec |
|---|---|---|
| **Volatility targeting (SPY)** | **Drawdown/left-tail benefit [B]; Sharpe gain not reliable [A].** Harvey et al. (JPM 2018): US equities 1927–2017 Sharpe 0.40 → ≈ 0.48–0.51, net ≈ gross, but *uncapped* (exposure > 1 in calm markets) and no gain in 1957–1987. Cederburg et al. (JFE 2020): 53 of 103 vol-managed strategies beat unmanaged (8 significant); real-time market combination Sharpe 0.42 vs 0.46. Bongaerts-Kang-van Dijk (FAJ 2020): plain vol targeting doesn't consistently help equity Sharpe; scaling only in extreme regimes trims max DD. *Audit 2026-11: was "moderate-strong"; with our 1.0 cap the expected benefit is drawdown, not Sharpe* | **#1 overlay.** `w = min(cap, σ_target/σ̂_20d)`, σ_target set from development-period SPY volatility, cap 1.0, rebalance only if \|Δw\| > 0.10 |
| **Multi-lookback trend, partial exposure** | Trend is strong over a century, multi-asset, gross (Hurst-Ooi-Pedersen, JPM 2017) [B], weak recently (SG Trend ≈ −4% 2023, −10.5% to 26 Jun 2025, +2.4% full-year 2025 [C, trade press]). Huang et al. (JFE 2020): single-asset time-series predictability is weak [B] | **#2.** `exposure = mean over n∈{1,3,6,9,12} months of 1[P > SMA_n]`, monthly, optional 2% band. Targets our 200-day whipsaw problem |
| Trend × volatility combination | Hurst-Ooi-Pedersen construction | **#3.** `w = exposure × min(1, σ_target/σ̂)` |
| Dual momentum (GEM) | Practitioner, in-sample; no audited post-2016 record [C] | #4. SPY vs BIL hurdle → SPY/VEU, else AGG. Test 12-month and blended 1/3/6/12-month as 2 pre-registered trials |
| Faber GTAA-5 (10-month SMA) | Robust across 6–12 month lookbacks, in-sample 1972–2005 plus an 11-year OOS update (Faber 2007/2013) [B] | #5. SPY, EFA, IEF, VNQ, DBC, cash in BIL. Better Sharpe and drawdown, lower CAGR |
| Turn-of-month and May–Oct tilt | Mixed | #6, only as a modifier (exit veto, 0.7× in summer) |
| Pre-FOMC drift | Gone after 2015 (Kurov-Wolfe-Gilbert, FRL 2021) [B] | ❌ skip |
| Sector rotation, overnight-only, ML timing of SPY | Weak; too few observations (about 120 months) | ❌ skip |
| **ML cross-sectional** (Gu-Kelly-Xiu 2020) | Real in-sample [B], but profits shrink a lot outside microcaps/distressed names (Avramov-Cheng-Metzker 2023) [B]; our E1 found none | LightGBM on 20–40 free features, monthly, rank target, long top decile. Purged walk-forward. Later phase |
| **Lazy Prices** (10-K text changes, Cohen-Malloy-Nguyen, JF 2020) | Up to 188 bps/month *alpha*, best specification, long-short, gross, 1995–2014 [B]. Our R4-1 IC test failed | Cheap: TF-IDF cosine similarity of Item 1A/7 year over year from EDGAR, **no LLM needed**. Underweight the bottom quintile. Selection add-on for S1 |
| LLM news sentiment | Real but decaying and crowded; needs a paid news feed | ❌ for now |
| **Intraday** | Retail day traders lose (Taiwan 1992–2006: < 1% reliably profitable net of fees, Barber-Lee-Liu-Odean [B]; Brazil: 1.1% of persistent traders earned more than minimum wage, Chague et al. [B]). Opening-range breakout ≈ 0 after costs [C, blog]. *Audit 2026-11: "losses in all 15 years" unverified, replaced* | Low priority. Test only the Gao et al. (JFE 2018; SPY 1993–2013, R² 1.6%, 0.8% ex-crisis days [B]) last-half-hour SPY momentum on 1-minute bars with 2+ bps per side. A cost drag of 2–5% a year eats most of the edge. **Tested 2026-10-31 (Gao + noise-area, 6 trials): all fail after costs. See [Our backtest results → Intraday](#intraday-s3--pre-registered-trials-2026-10-31)**. **Round 2 (auction-only fills, overnight and month-end flows, R2I-1 … R2I-5): nothing graduates. See [round 2](#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)** |

**Validation methodology (adopted for the harness):**
- Pre-register specs and count every trial.
- Run walk-forward inside development, with purged k-fold plus an embargo for ML.
- Compute **PSR and DSR**. Accept only if DSR > 0.95, and also compute PSR of the
  *excess-over-SPY* returns.
- Check **PBO via CSCV** and reject if it's > 0.5.
- **Cost stress test** at 5, 10, and 20 bps; reject anything that only survives at 5.

**⚠️ Key constraint, the trial budget:** the development window is effectively about 6
years (2017–2022, after lookback warm-up). For a realistic +0.5 Sharpe edge over SPY,
the **minimum backtest length allows only about 5 independent trials**. 10 trials would
need about 10 years (MinBTL, Bailey et al. 2014; recomputed 5.7 and 9.9 years) [A]. → Keep the shortlist small, and use **pre-2016 ETF history** (free,
e.g. Yahoo/Stooq) as an extra robustness check for ETF-level strategies. *Built 2026-10-31:
Yahoo + FRED, PRE_DEV 1993–2015. See [Long price history](#long-price-history-pre-2016-for-etf-robustness-checks).*

Sources: [AQR century of trend](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) ·
[Huang et al. 2020](https://ideas.repec.org/a/eee/jfinec/v135y2020i3p774-794.html) ·
[SG Trend H1 2025](https://www.alternativeswatch.com/2025/07/01/trend-following-hedge-funds-loss-h1-societe-generale-index/) ·
[Moreira-Muir](https://www.nber.org/papers/w22208.pdf) · [Cederburg et al.](https://www.lehigh.edu/~xuy219/research/COWY.pdf) ·
[Harvey et al. 2018](https://people.duke.edu/~charvey/Research/Published_Papers/P135_The_impact_of.pdf) ·
[Antonacci GEM](https://files.advisorperspectives.com/articles/2019/05/06/global-equity-momentum-a-craftsmans-perspective) ·
[Faber via CXO](https://www.cxoadvisory.com/?p=1115) · [Pre-FOMC gone](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) ·
[Turn of month](https://quantpedia.com/strategies/turn-of-the-month-in-equity-indexes) ·
[Overnight costs](https://alphaarchitect.com/trading-costs-wipe-out-the-overnight-return-anomaly/) ·
[Halloween](https://www.bnains.org/backtest/periode/The_Halloween_Indicator_everywhere_and_all_the_time_-_Ben_Jacobsen_%26_Cherry_Y._Zhang.pdf) ·
[Gu-Kelly-Xiu](https://www.nber.org/papers/w25398.pdf) · [PBO](https://papers.ssrn.com/abstract=2326253) · [PSR/DSR](https://papers.ssrn.com/abstract=2460551) ·
[Lazy Prices](https://www.nber.org/papers/w25084) · [LLM sentiment](https://arxiv.org/abs/2304.07619v5) ·
[Taiwan day traders](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf) ·
[Brazil day traders](https://ideas.repec.org/p/fgv/eesptd/525.html) ·
[Intraday momentum](https://c.mql5.com/forextsd/forum/173/intraday_momentum_-_the_first_half-hour_return_predicts_the_last_half-hour_return.pdf) ·
[ORB replication](https://www.mql5.com/en/blogs/post/776235) · [MinBTL via CXO](https://www.cxoadvisory.com/big-ideas/insidiousness-of-overfitting-investment-strategies-via-iterative-backtests)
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
  EQT 2018-11-13) stay as losses, which is conservative. Suspicious holdout-era jumps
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
    missing after 2018-10 (ETE covers it before that). That's a pre-existing filter issue.

Sources: direct API probes (`/v2/assets`, `/v2/stocks/bars`, `/v1/corporate-actions`) on
2026-10-31. Code in `src/alpha_bot/data/bulk.py` and `data/universe.py`.

## Deflated Sharpe ratio (multiple-testing correction)

**Researched:** 2026-10-31 (from memory of the paper, then checked against its worked example) · **audited
2026-11-01:** formulas and the worked example re-derived independently (SR₀ = 1.789 annualized, DSR = 0.9004) [A]

- PSR (Bailey & López de Prado, *J. of Risk* 15(2), 2012, "The Sharpe Ratio Efficient Frontier"): `Φ((SR − SR*)·√(T−1) / √(1 − γ₃·SR + (γ₄−1)/4·SR²))`,
  with per-period SR, skewness γ₃, and raw kurtosis γ₄.
- DSR (Bailey & López de Prado 2014) is PSR with `SR* = SR₀ = √V[SR]·((1−γ)Φ⁻¹(1−1/N) +
  γΦ⁻¹(1−1/(N·e)))`, where N = number of trials, V = variance of the trials' Sharpe
  estimates, and γ = Euler–Mascheroni.
- Our implementation reproduces the paper's example: annual SR 2.5, T = 1250, skew −3,
  kurtosis 10, N = 100, V = 0.5 gives SR₀ = 0.1132 and DSR = 0.9004. This is a unit test.
- We use the **whole trial registry** as N (the conservative choice), and also report N
  for the single strategy family.
- **Counting rule (implemented in `trial_stats()`, 2026-10-31):** N = every registry row except
  `walk_forward` summaries and `rerun` rows (identical-spec re-runs); the Sharpe variance uses only
  daily-return strategy rows (`dev`, `exploration`, `robustness_predev`, plus `sweep`/`wf_candidate`).
  Consequence: the intraday DEV rows (Sharpe −2.6 … +0.2) dominate the variance, so DSR is ≈ 0 for
  every round-1 trial at N = 64 (see *Validation toolkit* below). DSR only tests "Sharpe > best of N
  unskilled"; the excess-vs-SPY question is answered by Hansen SPA (`backtest/validation.py`).
- Companion tools (`backtest/validation.py`): Hansen (2005) SPA / White (2000) Reality Check with
  the Politis-Romano (1994) stationary bootstrap and Politis-White (2004) block length (with the Patton-Politis-White
  2009 correction, as implemented); Harvey & Liu
  (2015) haircut Sharpe (Bonferroni, Holm, BHY); Bailey, Borwein, López de Prado & Zhu (2017)
  CSCV/PBO. Implemented from the papers' definitions; unit tests use synthetic data with known answers
  (noise → SPA rejects ≈ 5%, PBO ≈ 0.5; planted edge → p ≈ 0, PBO ≈ 0).
- Context: Harvey & Liu (JF 2020, "False (and missed) discoveries") tie the t-hurdle to a chosen false-discovery
  rate; Chen (2021 WP) argues most published factors are true at |t| > 2.6. Our SPA + DSR on the full registry is
  on the conservative side of that debate [B].

Sources: Bailey & López de Prado, "The Deflated Sharpe Ratio", *Journal of Portfolio
Management* 40(5), 2014 ·
[SSRN 2460551](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)

## Research quality standard

**Adopted 2026-11-01 (own-research audit, `research/audit/2026-11_own_research_audit.md`).** It applies to every
result in this file and to every literature entry used to justify a trial.

- **Grade every claim.**
  - **A (strong):** net of costs, out of sample (holdout or genuinely unseen history), survives the family's
    multiple testing (SPA or DSR with the family N), and holds in more than one regime.
  - **B (suggestive):** real in history, but regime-dependent, or not confirmed out of sample.
  - **C (weak or unsupported):** inside the noise (the CI spans zero), or no independent test (designed after
    seeing the data).

  "Beats SPY" needs A. Paper slots may run B or C strategies as learning or forward tests, labeled as such.
- **Primary sources.** A literature claim cites the paper or official document actually read, not a blog's or a
  model's summary. Unread claims are marked "unverified".
- **Net of cost, excess of T-bills.** At least 5 bps per side (per-name spread costs below the top 500). Sharpe in
  excess of T-bills (DTB3) next to rf = 0, against SPY total return over the same days and costs. Leverage in
  comparisons is financed at T-bills (`excess_matrix(mode="vol_matched_rf")`), never at 0%.
- **Out of sample.** Design on DEV only. Say which windows were seen before a test was designed. A test on seen
  data is reported as such and can't earn grade A.
- **Uncertainty.** Report the Sharpe SE or a bootstrap CI of the difference vs SPY, plus the family's trial count
  (N distinct configurations), next to every headline number.
- **Reproducibility.** Every registry row saves its daily returns (`returns_hash`). Headline results are re-run
  from the frozen spec before they're relied on (`kind="rerun"`, max daily difference 0). An error gets a dated
  erratum with before/after numbers; rows and text are never silently overwritten.

## Our backtest results

### 🔧 Audit erratum and evidence grades (2026-11-01, own-research audit)

Full report: `research/audit/2026-11_own_research_audit.md`. No 2023+ data was touched. **No pass/fail verdict
and no paper slot changes.**

- **Reproducibility ✅:** B1, R4-1, R7-1, SM-1 and A1 re-run from their frozen specs reproduce the registry and
  the saved daily series exactly (max daily difference 0 to 7e-16). Nine `rerun` rows were added. End-to-end
  truncation tests on the real 1993–2015 panel (weights, change-date schedules and engine) show zero look-ahead
  for B1, R4-1 and R7-1.
- **Bug B-1 (latent): `resolve_rf` took the stock CASH (Pathward, in the top-2000 v2 universe) as the T-bill
  index.** Fixed. It affected only an audit rerun row: SM-1 `sharpe_excess` −0.282 in registry row 449,
  corrected 0.588 in row 452. No published figure used that path.
- **Bug B-2: `trial_stats()` double-counted 49 duplicated registry rows.** N 346 → **297** (variance 0.00107 →
  0.00127). Every N quoted below before this date is the old count. Every DSR stays ≈ 0.
- **B-3 (method): the vol-matched SPA financed the leverage at 0%,** which counts a low-vol book's T-bill income
  as alpha. Before → after with rf-financed matching:

  | Test | rf = 0 | rf-financed |
  |---|---|---|
  | R4-1 G-plateau family (K = 7) | 0.024 | 0.039 |
  | R7-1 family (K = 7) | 0.145 | 0.164 |
  | Whole ETF family 1993–2015 (K = 23) | 0.001 | 0.027 |
  | Whole ETF family 2007–15 (K = 18) | 0.035 | 0.063 |
  | Whole ETF family DEV (K = 30) | 0.212 | 0.370 |

  The raw-return SPA vs SPY over the whole family is p = 0.18 / 0.43 / 0.73 on these windows. **No configuration
  beats SPY on return after the search.**
- **The risk-adjusted edge is regime-dependent.** Excess-of-T-bill Sharpe minus SPY's over 1993–2015, with 95%
  bootstrap CI:
  - B1 +0.03 [−0.11, 0.18]
  - R4-1 core +0.24 [−0.01, 0.48]
  - R7-1 +0.09 [−0.12, 0.28]

  Excluding 2000–02 and 2008: B1 +0.00, core +0.02, growth −0.09. The whole edge is the two slow bear markets,
  consistent with both holdout failures in the 2023–26 calm bull.

**Grades** (Research quality standard, above):

| Strategy | Claim | Grade |
|---|---|---|
| B1 `spy_voltarget` | Smaller drawdowns than SPY | A |
| B1 `spy_voltarget` | Sharpe ≥ SPY's | C (holdout failed) |
| R4-1 `core_portfolio` | Much smaller drawdowns | A |
| R4-1 `core_portfolio` | Higher excess Sharpe than SPY | B− (historical, bear-market only, failed holdout look #2) |
| R7-1 `core_growth` | More return at SPY-like risk | **C**: active +2.2%/yr [−1.5, +6.0], designed after seeing the core's history, no holdout |
| SM-1 | Beats IWM | C+ |
| SM-1 | Beats SPY | C |
| A1, R2-1 STMOM, R3-1, trend sleeve | Beats SPY | C |
| R3-2 | Beats SPY | B− (as the core) |


### Round 7: R7-1 `core_growth` (core × 20% vol via leveraged ETFs), run once 2026-11-01: ✅ PASS

Prereg `research/prereg/round7_growth.md` (44b8af5, before any run; dated data-integrity amendment fc619fb before
any strategy result). Code `strategies/round7.py` (`CoreGrowth`, registered `core_growth`), `data/levered.py`;
runner `scripts/round7_growth.py --log` (each window once). Raw JSON `reports/robustness/core_growth_results.json`;
stress report `reports/stress/core_growth.md`. **Jeff asked for a "growth" book that beats SPY's return by taking
more risk; the request came after the holdout and DEV had been seen, so 2023+ was never evaluated** and forward
paper trading is the only out-of-sample test.

**Rule:** the frozen R4-1 core, exposure × L with L = 20% / σ̂ (σ̂ = 63-day vol of the core's own simulated
returns, re-evaluated daily, 10% relative band), gross exposure ≤ 2.5×. Leverage comes from daily-reset ETFs, not
a loan: SPY → UPRO (3×), EFA → EFO (2×), IEF → TYD (3×), TLT → TMF (3×), GLD → UGL (2×), DBC 1× (no fund). One
uniform fraction of each leg goes through its fund so capital sums to 1 (no borrowing, no margin call, max loss =
capital). Fund returns: actual Yahoo total return from inception (UPRO 2009-06, TMF 2009-04, UGL 2008-12) and
synthetic daily-reset before (m·r − (m−1)·T-bill − (gross ER + (m−1)·0.50% swap spread)); EFO and TYD are synthetic
throughout (their Yahoo prints are illiquid and erroneous, correlation 0.81/0.84 with m × underlying; the
amendment's rule). Kelly check: full-Kelly vol ≈ excess Sharpe ≈ 0.4–0.5 forward, so 20% ≈ ½ Kelly or less
(Books → Kelly). Free params σ* 20%, cap 2.5, window 63.

**Data check (not a bar), synthetic vs actual 2010–2022:** UPRO gap −0.09 pp/yr (corr 0.999), TMF +0.90 (0.997),
UGL −0.61 (0.996), TYD +1.33 (0.84), EFO −0.14 (0.81). The synthetic model is within ±1 pp/yr of real funds.

**(a) PRE_DEV 1993-01-29 → 2015-12-31, 10 bps (gate): ✅ all bars**

| | CAGR | Sharpe (rf 0) | Excess Sharpe | Vol | Max DD | Worst day | Turnover/yr |
|---|---|---|---|---|---|---|---|
| **Growth** | **11.12%** ✅ (bar 10.94%) | 0.626 | **0.494** ✅ (bar 0.407) | 20.1% | **−46.0%** ✅ (bar −55.2%) | −9.8% | 6.5× |
| Core, unlevered | 7.62% | 0.965 | 0.631 | 7.9% | −12.8% | −4.0% | 3.3× |
| SPY | 8.94% | 0.548 | 0.407 | 18.9% | −55.2% | −9.8% | |

5 / 20 bps: 11.48% / 10.41% CAGR, excess Sharpe 0.510 / 0.462, max DD −45.4% / −47.0%. Mean L 2.80, mean gross
1.97 (at the 2.5 cap 25% of days), 51% of capital in leveraged funds, L changed ~10×/yr. Speed limit (excess vs
SPY) ✅ **narrowly**: cost 0.051 SR vs limit 0.056. Plateau ✅ all six neighbors beat SPY on excess Sharpe and
max DD: σ* 15% / 25% → CAGR 9.9% / 12.2%, excess Sharpe 0.510 / 0.502, DD −37.1% / −50.9%; cap 1.875 / 3.125 →
10.9% / 11.4%, 0.522 / 0.497, −39.6% / −48.3%; window 47 / 79 → 10.9% / 11.5%, 0.484 / 0.513, −46.2% / −45.4%.
Reported: SPA vs SPY over the 7-run family p = 0.088 (vol-matched 0.145; *audit 2026-11: 0.164 rf-financed, and
raw p = 0.177 over the whole ETF family, K = 23*); PSR(excess vs SPY) 0.80; DSR ≈ 0
(N = 327); excess-vs-SPY Sharpe 0.17; correlation with SPY 0.79. Episodes: 2000–02 −42.5% (SPY −47.2%), 2008 GFC
−35.1% (SPY −54.8%), 2011-08 −13.7% (−17.5%), 2015-08 −13.6% (−9.1%). Calendar 2008 −18.7% vs −36.8%; worse than
SPY in 1994 (−8.3 vs +0.4), 2001 (−18.4 vs −11.8), 2005, 2007, 2009 (+10.8 vs +26.4), 2015 (−10.6 vs +1.2).

**(b) International 2000–2022, 10 bps (gate): ✅** CAGR > buy-and-hold in **6/7** (bar 5), max DD smaller in
**7/7** (bar 5). The country leg is a synthetic 2× fund (only Japan has a real one, EZJ): an economic test, not an
investable one.

| ETF | CAGR growth / B&H | Excess Sharpe | Max DD | 2008 |
|---|---|---|---|---|
| EWJ | 2.7% / 0.8% | 0.15 / 0.08 | −48% / −59% | −8% / −27% |
| EWG | 4.3% / 2.4% | 0.23 / 0.16 | −50% / −68% | −21% / −43% |
| EWU | 2.9% / 2.4% | 0.16 / 0.15 | −44% / −64% | −15% / −46% |
| EWC | 8.2% / 6.1% | 0.42 / 0.31 | −49% / −61% | −7% / −44% |
| EWA | **7.6% / 7.7%** ❌ | 0.39 / 0.35 | −38% / −67% | −16% / −48% |
| EWL | 8.2% / 6.0% | 0.42 / 0.31 | −36% / −52% | −9% / −27% |
| EWQ | 4.5% / 3.8% | 0.24 / 0.22 | −43% / −61% | −16% / −42% |
| US ref (SPY) | 8.3% / 6.3% | 0.42 / 0.33 | −46% / −55% | |

**(c) Deep history 1970–1992, monthly proxy (report):** "consistent" ✅. Growth proxy CAGR 12.7% / excess Sharpe
0.314 / max DD −38.1% vs market 11.4% / 0.277 / −46.5% and the unlevered core 11.5% / 0.393 / −16.5%. 1973–74
−38.1% (market −46.5%), 1987-08 → 11 −29.7% (market −27.1%). Mean L 2.18, at its 2.5 cap 46% of months (the proxy
caps L, not gross: conservative).

**(d) DEV 2016–2022, 10 bps (report; seen for the core and R5-X1):** CAGR **12.7%** vs SPY 11.6%, excess Sharpe
0.660 vs 0.613, max DD −29.1% vs −33.7%. Years (growth / SPY): 2016 +12.7/+13.3, 2017 +49.9/+21.7, 2018
−16.7/−4.6, 2019 +40.5/+31.2, 2020 +11.4/+18.3, 2021 +37.6/+28.7, 2022 −23.9/−18.2. 2018-Q4 −23.3% (SPY −18.7%),
COVID −23.1% (SPY −33.4%), 2022 bear −24.8% (SPY −24.1%). Worst day −9.1% (2018-02-05).

**Stress rehearsal 1980–2022, 5 bps (not trials):** CAGR 11.4% vs SPY 10.4%, excess Sharpe 0.43 vs 0.41, max DD
−47.8% vs −55.2%, longest underwater 1,184 sessions.
- Episodes: **1987 −32.7%** (SPY −32.9%; gross 1.91 going in), 2000–02 −41.8%, 2008 GFC −34.7%, COVID −23.0%, 2022
  bear −24.5%. Calendar 1981 −28.0% vs SPY −8.6% (levered bonds in the Volcker rate shock), 1987 −9.9% vs +4.7%.
- **Worst single day −18.8% (1987-10-19**; SPY −20.5%). Analytic one-day shocks on the book actually held at every
  close: a correlation-1 day (SPY/EFA −8%, bonds −3/−5%, gold −5%) costs median −13.6%, 1-in-100 days −19.8%,
  worst −20.2%; a **1987-style day (SPY/EFA −20.5%) costs median −30%, worst −52%** at full gross. That is the
  realistic worst case; the hard bound is −100% of capital (no loan), never more.
- **Monte Carlo 1-year 1-in-100 max DD: −41.3% (SPY −39.0%)**; 3-year −55.3% (SPY −50.4%). On short-horizon
  tails it is as risky as SPY or slightly worse, by design (vol target ≈ SPY's vol).

**Evidence grade (audit 2026-11): C.** The PASS is real under the frozen rule, but the bars were set after the
core's 1993–2015 and DEV results were seen, and the margin is noise-sized. Active return vs SPY is +2.2%/yr
(95% CI −1.5 to +6.0); the Sharpe difference is +0.09 (CI −0.12 to +0.28), and −0.01 without 2008. Forward paper
trading is the only real test.

**What it means (plain English):** this is "SPY-sized risk, more return" *(an expectation, not a demonstrated edge)*. Over 1993–2015 it earned 11.1%/yr vs
SPY's 8.9% with the same day-to-day swings (20% vs 19% vol) and a smaller worst crash (−46% vs −55%). In 2008 it
lost 35% peak to trough (SPY 55%); in calendar 2008, −19% vs −37%. But it is **not** a smooth ride: in a 1987-style
crash it loses as much as SPY, it lagged SPY in rate shocks (1981, 1994, 2022) and in V-shaped rebounds (2009,
2020), and in a bad year it can fall ~40%. Margins over the bars are thin (CAGR +0.18 pp above the +2 pp bar, speed
limit 0.005 SR inside). The edge is the core's Sharpe advantage, levered; it disappears if that advantage does.

**Decision:** passes → paper slot5 "growth" + virtual list (ISSUES.md → Decisions). Not live without Jeff, and
leveraged ETFs should be his explicit choice at go-live.

**Limitations:** PRE_DEV and DEV were seen for the core and for R5-X1, so the *direction* was known (§0 of the
prereg); no holdout. Most of 1993–2015 uses synthetic funds (real ones exist only from 2008–09), with no tracking
error and a fixed 0.50% swap spread. Before 1993 the underlyings are mutual-fund NAVs (1987 fills land a day late).
EFO and TYD are illiquid (AUM ≈ $25M / small): live spreads will be wider than 10 bps, and their open prints can be
stale (collared limit orders mitigate). International uses non-investable synthetic 2× country funds. Taxes ignored
(turnover 6–8×/yr). The 21-day block bootstrap understates multi-year bears. Registry: 21 rows, **19 trials + 2
`rerun`**; N (`trial_stats()`) is now 346 *(297 after the audit's duplicate-row fix, 2026-11-01)*.

### Round 6: R6-1 `spy_crash_only` (crash-only vol overlay), run once 2026-11-01: ❌ FAIL

Prereg `research/prereg/round6_crash_only.md` (a654a0d, committed before any run); code and runner committed
(30abdc0) before the single run, `scripts/round6_crash_only.py --log`. Raw JSON:
`reports/robustness/spy_crash_only_results.json` (its `dev` block is superseded, see the harness bug below) and
`reports/robustness/spy_crash_only_dev_corrected.json`. Stress report: `reports/stress/spy_crash_only.md`.
**The idea was motivated by holdout looks #1/#2** (calm-bull opportunity cost), so **2023+ was never evaluated**.

**Rule:** 100% SPY while the 20-day realized vol σ̂ ≤ 25%. Above that, SPY = min(1, 20%/σ̂), rest in T-bills.
B1's band (0.10) applies, evaluated daily. The 25% threshold ≈ the p95 of 1980–1992 VFINX 20-day vol (25.0%), and
20% ≈ its p90 (20.3%). The vol window and band are inherited from B1.

**(a) PRE_DEV 1993-01-29 → 2015-12-31, 10 bps (gate): ❌ FAIL on the drawdown bar only**

| | CAGR | Sharpe (rf 0) | Sharpe (excess of T-bills) | Vol | Max DD | Turnover/yr | Time 100% in | Switches/yr |
|---|---|---|---|---|---|---|---|---|
| Crash-only | 8.58% ✅ (bar 8.44%) | 0.605 ✅ (bar 0.567) | 0.435 ✅ (bar 0.407) | 15.6% | **−50.1% ❌ (bar −44.2%)** | 1.66× | 87.9% | 4.2 |
| B1 | 7.83% | 0.617 | 0.424 | 13.8% | −45.3% | 2.48× | 18.1% | 8.8 |
| SPY | 8.94% | 0.548 | 0.407 | | −55.2% | | | |

At 5 / 20 bps, crash-only scores 0.610 / 0.594 Sharpe and −49.8% / −50.9% max DD. Speed limit ✅ (cost 0.011 SR
vs limit 0.154). SPA over {crash-only, B1} vs SPY: p = 1.00 on raw excess and 0.156 vol-matched (reported, not a bar).
Mean exposure was 95%, so crash-only gave up only 0.36 pp/yr of SPY's CAGR (B1 gave up 1.1 pp). It beats SPY's Sharpe on
both conventions, and on excess Sharpe it also beats B1 (0.435 vs 0.424). But it keeps most of the slow-bear
drawdown:

| Episode | Crash-only | B1 | SPY |
|---|---|---|---|
| 2000–02 dot-com | −48.8% | −43.4% | −47.2% |
| 2008 GFC | −39.5% | −34.7% | −54.8% |
| 2011-08 | −17.8% | −15.3% | −17.5% |
| Calendar 2001 / 2002 | −18.0% / −23.2% | −17.5% / −18.9% | −11.8% / −21.6% |
| Calendar 2013 (calm bull) | +32.3% | +31.7% | +32.3% |

**In 2000–02 it did worse than SPY.** Vol was above 25% on 34% of the days, so the rule whipsawed: 43
switches in three years (≈ 14/yr), cutting to ≤ 0.8 on spikes and buying back after rebounds. In 2008 its mean
exposure was 0.97 from the 2007-10-09 peak to 2008-09-12, when SPY was already −22%, and 0.43 only after that.
The prereg named both risks in advance (§1 prior, §2).

**(b) International 2000–2022, 10 bps (gate): ❌ FAIL.** Excess Sharpe beat B&H in only 2/7 countries (bar ≥ 5),
rf = 0 Sharpe in 2/7 (bar ≥ 5), and CAGR came within 1 pp in 5/7 ✅.

| ETF | CAGR CO / B&H | Excess Sharpe CO / B&H | Max DD CO / B&H | Time 100% in |
|---|---|---|---|---|
| EWJ Japan | 0.3% / 0.8% | 0.02 / 0.07 | −58% / −59% | 81% |
| EWG Germany | 1.5% / 2.4% | 0.09 / 0.16 | −60% / −68% | 70% |
| EWU UK | 1.6% / 2.4% | 0.09 / 0.15 | −47% / −64% | 79% |
| EWC Canada | 5.7% / 6.1% | **0.31 / 0.31** ✅ | −46% / −61% | 79% |
| EWA Australia | 5.5% / 7.7% | 0.29 / 0.35 | −43% / −67% | 73% |
| EWL Switzerland | 6.1% / 6.0% | **0.34 / 0.31** ✅ | −43% / −52% | 83% |
| EWQ France | 2.7% / 3.8% | 0.15 / 0.21 | −50% / −61% | 70% |
| US reference (SPY) | 6.0% / 6.3% | 0.35 / 0.33 | −50% / −55% | 85% |

Country ETFs (in USD) run hotter than SPY, so they crossed 25% more often (6–11 switches/yr), and each crossing
trades ≥ 20% of the book. B1 alone beat crash-only on excess Sharpe in 4/7 countries. Lower max DD than B&H in
all 7, but at a Sharpe cost.

**(c) Deep history 1970–1992, monthly proxy, 10 bps (report only):** CAGR 11.0% / excess Sharpe 0.259 / max DD
−45.3% vs market 11.4% / 0.277 / −46.5% and B1 11.1% / 0.268 / −41.0%. 1973–74: −45.3% (market −46.5%: the
slow bear barely triggered the rule). 1987-08 → 11: −26.8% (market −27.1%, B1 −24.0%). 97% of days fully invested, 1.5
switches/yr. No crash protection worth the name before 1993.

**(d) DEV 2016-01-04 → 2022-12-30, 10 bps (report; corrected harness):** CAGR 10.7% / Sharpe 0.734 / excess
0.662 / max DD −23.5% vs SPY 11.6% / 0.672 / 0.613 / −33.7% and B1 9.5% / 0.745 / 0.662 / −19.6%. Calm bulls
(crash-only / B1 / SPY): 2017 +21.7 / +21.7 / +21.7, 2019 +28.6 / +25.0 / +31.2, 2021 +28.7 / +26.4 / +28.7.
COVID 2020-02/03: −20.1% vs B1 −19.1% vs SPY −33.4%.

**Stress rehearsal 1980–2022, 5 bps (not trials):**
- Episodes: 1987 −33.0% (B1 −25.6%, SPY −32.9%), 2008 −39.3%, COVID −20.1%, 2018-Q4 −18.7% (= SPY), 2022 −22.3%.
- One-day SPY −8% shock on 60 quarterly dates 2008–2022: median loss −8.0% (B1 −7.6%), because it's usually
  fully invested going in.
- **Flash crash at the open on a fill day:** −6.9% impact (B1 −2.3 to −3.2%). Its switches are big jumps (it sold
  68% of the book at the crashed open), so the collared-order policy matters even more here.
- Block-bootstrap 1-year p99 max DD: −34.4% (SPY −39.0%).

**What it means:**
- The calm-bull cost is gone, as designed: crash-only matched SPY to the decimal in 2013, 2017 and 2021. But a
  25%-vol trigger fires too late and too rarely to cut the bears that set max drawdown (2000–02, 1973–74,
  first-leg 2008).
- It does keep **about half of B1's 2008/2020 protection**.
- Around the threshold it whipsaws: a 1.0 → 0.8 jump on every crossing. The rule's own spec created that
  discontinuity.
- The result **matches Harvey et al. 2018 / Moreira-Muir**: the benefit sits in the highest-vol tail and is small.
  With a V-shaped recovery (2020) or a gap (1987), the timing costs about what it saves.
- **No variants** (prereg §7). It doesn't go to the virtual list. A smoother or lower trigger would be a new
  hypothesis on windows already seen.

**Harness bug found and fixed during this run** (commit a748c8f). `research.run_dev`, `periods.run_predev` and
`holdout.run_holdout` passed a change-date `rebalance` list to the engine without a decision at the window start.
A strategy whose last exposure change came before the window sat **flat (no SPY, no cash yield)** until its next
change inside the window. For crash-only on DEV that was 2016-01-04 → 2018-02-12, which gave the first DEV result
(CAGR 5.9%). For B1 on DEV with longhist warm-up, the flat stretch was 2016-01-04 → 01-07, which inflated B1
(Sharpe 0.779 vs a correct 0.745). New helper `vector.with_initial_decision`. `round3_trials.evaluate` (used by
every PRE_DEV/international gate here and in rounds 3–5) already forced the start, so those rows are unaffected.
Alpaca-panel DEV rows of B1 (start 2016-02-02, no pre-history) are unaffected too. **Holdout looks #1/#2 may
have been affected** for at most their first sessions of 2023 (until B1's first exposure change, or the core's
first sleeve or month-end decision). This wasn't sized, because sizing it needs 2023 data. See ISSUES.md.

**Registry:** 20 rows from the run plus 2 corrected DEV rows (the 2 buggy DEV rows are kept, since the registry
is append-only). Trials: 2 `robustness_predev`, 1 `stress`, 8 `robustness_intl`, 1 `robustness_deephist`,
2 `dev` (buggy + corrected; prereg planned 1), so **14 trials** + **10 `rerun`** (9 planned + the corrected B1 DEV).
Registry N (`trial_stats()`) is now 224.
### SM-1 small/mid-cap composite (ranks 501–2000, spread costs), EXPLORATION, run once 2026-10-31: ❌ FAIL (IC t 1.99 vs bar 2.0; beats IWM, not SPY)

Question: do the anomalies that failed in large caps (A1–A3, X3, the E-13D universe set) work in
small/mid caps once realistic costs are charged? Pre-registration: `research/prereg/explore_smallmid.md`
(commit 894f81b, before any result). Code: `backtest/costs.py`, `strategies/smallmid.py`,
`scripts/explore_smallmid.py` (universe → inputs → run). Results: `~/alpha-bot/data/cache/explore/smallmid/`
(`results.pkl`, `runs.pkl`, `ew_benchmark.pkl`). **Registry: 2 rows** (`exploration` 1× costs, `stress` 2× costs),
plus 1 post-hoc `exploration_informal` benchmark row (below). N is now 227.

**Universe (survivorship-improved v2, top-2000 build `universe_top2000v2_2000_2026-10-30.pkl`):** 14,196
candidates (1,197 EDGAR dead tickers), 12,221 instruments with bars, **4,369 names ever in the top 2000**
(4,386 instruments after adjustment splits), of which 1,472 no longer trade. Eligible = dollar-volume rank
501–2000 at the latest month-end, about 1,498 names a month from 2016-03-31. Share of each year's eligible set
that stopped trading **inside DEV**: 2016 27%, 2017 23%, 2018 19%, 2019 14%, 2020 10%, 2021 6%, 2022 2% (by
2026: 36% → 17%). Build ~10 min (3,118 adjusted downloads); the inputs ~35 min (2,850 new companyfacts CIKs).
Signal coverage of eligible names: GP 50%, accruals 65%, issuance 68% (0% in 2016: the split check needs 12 months
of bars, which start 2016-01), insider and 13D 97% (CIK mapped; ~228 names a month with ≥ 1 opportunistic buyer,
~8.5 with an activist 13D in the last 60 days), momentum from 2017.

**Portfolio results, 2016-04-01 → 2022-12-30 (same dates for all rows; Sharpe in excess of DTB3 T-bills):**

| | Excess Sharpe | Sharpe rf=0 | CAGR | Vol | Max DD | Turnover/yr | Avg cost/side | Cost drag/yr |
|---|---|---|---|---|---|---|---|---|
| **SM-1, modeled costs** | **0.588** | 0.633 | 13.6% | 25.2% | −46.7% | 4.06 | 37.1 bps | 1.50% |
| SM-1, 2× costs | 0.529 | 0.574 | 11.9% | 25.2% | −46.8% | 4.06 | 73.9 bps | 3.00% |
| IWM (Yahoo TR, 5 bps) | 0.416 | 0.464 | 8.5% | 23.8% | −41.1% | | | |
| SPY (TR-patched, 5 bps) | **0.625** | 0.686 | 11.7% | 18.7% | −33.8% | | | |
| *Post-hoc: EW all eligible 501–2000, same costs* | 0.387 | 0.435 | 7.7% | | −43.2% | 1.69 | 40.7 bps | |

Per year (SM-1 1× / IWM / SPY): 2016 (from Apr) +16.0 / +24.5 / +11.1; 2017 +19.9 / +14.6 / +21.7; 2018 +4.4 /
−11.1 / −4.5; 2019 +21.6 / +25.4 / +31.1; 2020 +19.6 / +20.0 / +18.5; 2021 +29.8 / +14.5 / +28.6; 2022 −13.8 /
−20.5 / −18.2. Excess over IWM +4.9%/yr, tracking error 7.7%, daily correlation 0.95.

**Composite IC (lag 1, next-open entry, eligible names): mean +0.0177, t 2.03, t_NW(3) 1.99**, hit 54%, 80
months; by year 2016 −0.008, 2017 +0.018, 2018 +0.012, 2019 −0.001, 2020 −0.003, 2021 +0.053, 2022 +0.053.
Individual signals (descriptive): **net issuance +0.036 (t_NW 2.07, 70 months)**, GP +0.010 (0.89), momentum
12-1 +0.010 (0.60), insider opportunistic +0.001 (0.17), activist 13D flag +0.001 (0.25), accruals −0.001 (−0.14).

**Pre-registered bars:**
1. Excess Sharpe > IWM's at modeled costs: 0.588 > 0.416 ✅
2. Same at 2× costs: 0.529 > 0.416 ✅
3. Composite IC t_NW(3) ≥ 2.0: **1.99 ❌** (by 0.01; the naive t is 2.03)
4. Speed limit, excess vs IWM, at the realized 37.1 bps: cost 0.194 vs limit 0.207 (pre-cost excess SR 0.83) ✅;
   at the house 10 bps: 0.052 ✅

**Verdict: FAIL** under the frozen rule (one bar missed, narrowly). No variants on DEV.

Report-only: PSR of daily excess vs IWM 0.948, vs SPY 0.73; SPA_c p = 0.050 vs IWM, 0.27 vs SPY (single
config); DSR with N = 226 ≈ 0.001. **Capacity:** positions are $1k / $10k; at $100k the median trade is 0.003% of
the name's 60-day median dollar volume (95th pct 0.018%), at $1M 0.032% (95th pct 0.18%, 0.06% of trades > 1%).
Capacity is not the constraint at our size. **Costs:** modeled cost on held names at decisions has a median of
28.9 bps per side vs a Corwin-Schultz half-spread median of 18.4 bps (90th pct 55.8 bps), so the model is about
1.6× CS at the median: conservative for typical names, not for the tail. **Survivorship in holdings:** 26% of
held (month, name) pairs are names that no longer trade today; 27 holdings delisted inside DEV, 23 of them EDGAR
mergers (takeover exits at the last close), 2 renames, 2 unclassified; **only 1 haircut hit** (WLL 2022, wrongly:
the post-reorganization Whiting merged into Chord, but the `KNOWN_BANKRUPTCIES` rule fires; ~−0.3% one-off,
conservative). Across all DEV delistings in the build: 879, 81 haircut, 46 EDGAR bankruptcies, and the EDGAR merger
evidence lifted the < $5 price rule 17 times.

**Post-hoc benchmark (added after seeing the result; not in the prereg, not a bar; logged as
`exploration_informal`):** equal weight in all ~1,500 eligible names with the same costs and haircut earns excess
Sharpe 0.387, *below* IWM. So SM-1's beat of IWM isn't the equal-weight/size tilt: versus EW it adds +5.7%/yr (PSR
of the daily difference 0.97). Part of that is the ≥ 3-signal requirement, which drops names without filings
history (recent IPOs/SPACs, which did badly in 2021–22). It is a point-in-time filter, not look-ahead, but it is not
the "signal" the IC measures.

**What it means:**
- Small/mid caps are where these signals look *better* than in large caps (A1 excess Sharpe vs SPY was negative;
  here SM-1 beats its own-size benchmark by 0.17 excess Sharpe after conservative costs, and 2× costs barely dent
  it). But **the bot's goal is SPY**, and SM-1's excess Sharpe (0.588) is still below SPY's (0.625), with a −47%
  drawdown. Over 2016–2022 small caps as a class lagged large caps, so even a good small-cap selector trails SPY.
- The cross-sectional evidence is thin: only **net issuance** has a t ≈ 2 IC on its own. Insider buying and the
  13D flag, the two "small-cap-only" stories from E-13D and X3, carry no monthly cross-sectional IC here (≈ 0.001).
  The 13D drift (t 2.6, ~400 events/yr across all sizes) is too sparse for a 1,500-name monthly rank: ~8 flagged
  names a month.
- Costs were not the killer: realized 37 bps per side × 4× turnover = 1.5%/yr drag; doubling it costs 0.06 Sharpe.
  The Chen-Velikov warning bites less here because ranks 501–2000 by dollar volume aren't microcaps.
- Honest follow-up (new hypothesis, new pre-registration, can't use DEV as evidence): a net-issuance-led
  small/mid sleeve, tested on pre-2016 data (CRSP-like small-cap data we don't have; OSAP/French small-cap issuance
  portfolios are the cheap check) or forward on paper. Not as a SPY replacement: as a diversifier, it would need to
  beat SPY on a blended basis.

**Limitations:** the IC drops names that stop trading before the next open (mild optimism). GP coverage is 50%
(financials and missing revenue/COGS tags). SIC is today's. Issuance is absent in 2016 and momentum until 2017, so
2016 ranks rest on 3–4 signals. 310 instruments have no CIK (no fundamental/insider/13D signals; they can't reach
3 signals before momentum exists). The cost model ignores market impact beyond what k = 0.10 absorbs; at $1M the
trades are tiny, so that's fine. IWM is Yahoo total-return bars aligned to the Alpaca calendar. Sharpe SE over 6.75
years ≈ 0.38, so 0.588 vs 0.625 vs 0.416 are all within noise of each other; PSR vs IWM 0.95 is the strongest
number here.

### R4-1 robustness gates before holdout look #2 (2026-10-31): ✅ both gates PASS

Pre-committed in ISSUES.md → Decisions (8faa59f) before any result; code and run spec committed (1a0a43a)
before the single run, `scripts/robustness_gates.py --log`. Full report: `reports/robustness/core_portfolio_gates.md`
(raw JSON beside it). **28 registry rows:** 6 `plateau`, 16 `robustness_intl`, 5 `robustness_deephist` (27 trials)
and the center as `rerun`. The registry now has 204 rows, N = 183. Plateau rows count toward N. No 2023+ data.
**Stricter amendment applied:** the coordinator's pre-committed rule (ISSUES.md) requires each Sharpe gate to pass
on rf = 0 Sharpe **and** on Sharpe in excess of T-bills (`CASH`/DTB3). Both gates pass both ways
(`scripts/robustness_gates_extra.py`, `excess_gates()`). Disclosure: the excess Sharpes had already been computed
as a descriptive add-on before the amendment arrived; the amendment only swaps the metric inside the same bars.

- **G-plateau ✅** (PRE_DEV 2007-02-28 → 2015, 10 bps; each knob ±25%, one at a time). Center Sharpe 0.796 /
  max DD −10.4%. Neighbors:
  - σ_target 12% / 20% (both B1 and R3-1): 0.731 / 0.794 Sharpe, −9.6% / −12.1% DD.
  - Budgets 70/30 / 50/50 (equity bucket vs trend sleeve, B1:R3-1 kept 2:1): 0.774 / 0.819, −12.0% / −9.3%.
  - Vol window 15 / 25 days: 0.802 / 0.828, −10.4% / −10.1%.

  Worst Sharpe ratio 0.92× (bar 0.8×), and on excess-of-T-bills Sharpe 0.644 vs center 0.717 = 0.90×; worst DD
  ratio 1.17× (bar 1.5×). Three of six neighbors beat the center: a flat surface, not a tuned peak. SPA over the 7-run family: p = 1.00 on raw excess vs SPY, 0.024 vol-matched. *(Audit 2026-11: 0.039 with the leverage financed at T-bills; the rf = 0 match flattered it.)*
- **G-international ✅** (frozen core with EWJ/EWG/EWU/EWC/EWA/EWL/EWQ in place of SPY in the B1 and R3-1
  sleeves, trend sleeve unchanged, US T-bills; USD view; 2000-01-03 → 2022-12-30, 10 bps). Core Sharpe beat the
  country's buy-and-hold in **7/7** (Japan 0.45 vs 0.15 … Canada 0.70 vs 0.37). Median max DD −15.0% vs −61.4%.
  2008: −1% to −7% vs −27% to −48%. Also 7/7 on excess-of-T-bills Sharpe (narrowest margin: Australia, 0.46
  vs 0.35). But **B1 alone** beat buy-and-hold in
  only 3/7 (median DD −41%), so the vol dial alone doesn't travel. The win comes from combining it with the
  multi-asset trend sleeve, which is the same US-listed sleeve in every country, so the seven tests aren't
  independent. Core CAGR was below buy-and-hold in Canada, Australia and Switzerland (and the US reference:
  core 0.77 / −12.8% / 5.8% vs SPY 0.41 / −55.2% / 6.3%).
- **Deep history 1970–1992 (report only):** a monthly proxy (data list below). B1/R3-1 use their actual daily
  rules on French daily data; the trend sleeve runs monthly on equity/bond/gold, and the allocator monthly.
  - **Core** 11.5% CAGR, 9.5% vol, −16.5% max DD vs **market** 11.4% / 16.6% / −46.5%, excess-of-cash Sharpe
    0.39 vs 0.28. The rf = 0 Sharpe is meaningless here: T-bills paid 7.8%/yr and score 9.0 on it.
  - **1973–74 bear:** core −9.0%, market −46.5%, B1 alone −41.0% (the vol dial barely de-risked a slow,
    moderately volatile bear), R3-1 −15.3%, trend sleeve +20.8%.
  - **Stagflation 1973–81, real CAGR:** core +0.2%, market −2.8%, 60/40 −3.5%.
  - **The whole excess-Sharpe gap comes from 1970–74:** T-bills plus gold during the bear. Gold contributed
    6.2%/yr of the sleeve's return then (roughly half of the core's 1970–74 return), and US persons couldn't
    legally own it until 1975. In 1975–81 and 1982–92 the core
    ties the market on excess Sharpe (0.43 vs 0.49; 0.52 vs 0.54) with ~60% of its vol and smaller drawdowns, at a
    lower CAGR (13% vs 16%).
  - B1 and R3-1 alone don't beat the market on excess Sharpe (0.27, 0.24 vs 0.28). Their modern-era rf = 0 edge
    is partly a low-rate artifact.
- **Correlated shocks (report only, not trials):** 60 quarterly base dates 2008–2022, 5 bps.
  - **Correlation-1 day** (SPY/EFA −8%, TLT −5%, IEF −3%, GLD −5%, DBC −6%): core shock-day loss median −5.5%,
    worst −6.9%, vs SPY −8.0%.
  - **2022-style month** (Sep-2022 moves over 21 sessions): core median −6.4%, worst −8.2%, vs SPY −9.2%.
  - So the core takes **~70% of SPY's loss** when everything falls together (vs ~0.4× SPY's everyday vol). The
    monthly/quarterly rules can't act within the month. This is the known weak spot: positive stock–bond
    correlation. Size the live core so a −7% day and a −8% month are tolerable.
- **Decision:** R4-1 may spend holdout look #2 (rule pre-committed: Sharpe ≥ B1's − 0.10 and max DD ≤ B1's),
  once the registered `core_portfolio` wrapper and parity test exist. The R3-2 blend's gates weren't needed.

**Data sources** (fetched 2026-10-31; re-verify the URLs by 2027-04-30; all free, cached under
`~/alpha-bot/data/cache/{longhist,deephist}/`, never committed):

- Yahoo chart API for EWJ, EWG, EWU, EWC, EWA, EWL, EWQ, EWN, EWD. All start 1996-03-18 and are clean, with no
  bad prints > ±25%; one EWD distribution date was repaired.
- [Ken French data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), monthly
  and daily `F-F_Research_Data_Factors`.
- [FRED DGS10](https://fred.stlouisfed.org/series/DGS10), DTB3 and CPIAUCSL.
- [datahub.io core/gold-prices](https://datahub.io/core/gold-prices), monthly averages, dollar-rounded. FRED's
  LBMA gold series were withdrawn in 2022, the Bundesbank gold API returned 404, and the World Bank Pink Sheet is
  xlsx-only (it would need a new dependency).

Proxy checks: the 10y par-bond proxy vs IEF 2002–2022 has monthly correlation 0.990 (2.9% vs 3.5%/yr). French
market vs SPY 1993–2022: 0.987. Monthly-average gold vs GLD: 0.59, with vol 13% vs 17% (averaging smooths), so the
gold trend signal is lagged one extra month.

### 🔧 Erratum (2026-11-01): holdout looks #1 and #2 recomputed with the harness fix. **Verdicts unchanged.**

The `with_initial_decision` bug (found by R6-1) could have left a strategy flat at the start of an
evaluation window. Both looks were recomputed on identical data with the fix applied. This is a
pure recomputation that mirrors `run_holdout`. `holdout_log.csv` is unchanged (verified by md5),
so it is **not** a new look.

| 10 bps, 2023-01-03 → 2026-10-30 | Sharpe (rf = 0), buggy → fixed | excess Sharpe | Max DD | Jan-2023 return |
|---|---|---|---|---|
| B1 | 1.344 → 1.337 | 1.002 → 0.996 | −16.0% | +5.8% → +5.5% |
| Core | 1.407 → 1.395 | 0.885 → 0.874 | −10.1% | +3.6% → +3.3% |
| SPY | 1.356 | 1.056 | −18.8% | +6.0% |

Both strategies were already invested going into 2023, because of earlier decisions inside the
warm-up. The fix only adds an explicit first-day rebalance, which costs a few bps. **Look #1
(B1): still FAIL. Look #2 (core): still FAIL.**

### 🔒 HOLDOUT look #2: R4-1 `core_portfolio` (2026-11-01): ❌ FAIL (narrowly, on excess Sharpe)

The pre-committed rule, including the stricter amendment added before the gates ran: Sharpe
≥ B1's − 0.10 **on both rf = 0 and excess-of-T-bills**, and max DD ≤ B1's, at 10 bps, over
2023-01-03 → 2026-10-30. Data: Alpaca SPY/EFA/IEF/TLT/GLD/DBC/BIL (BIL split repaired);
cash = BIL; the excess measure uses BIL daily returns as the T-bill rate. B1's figures are a
recomputation of look #1 on identical data (matches 1.344), not a new look.

| | CAGR | Sharpe (rf = 0) | Sharpe (excess of T-bills) | Max DD |
|---|---|---|---|---|
| Core | 12.3% | 1.407 ✅ (bar 1.244) | **0.885 ❌ (bar 0.902)** | −10.1% ✅ |
| B1 | 18.1% | 1.344 | 1.002 | −16.0% |
| SPY | 21.0% | 1.356 | 1.056 | −18.8% |

By year (core / SPY): 2023 +12.9/+25.8 · 2024 +16.8/+25.6 · 2025 +11.1/+18.0 ·
2026 YTD +6.7/+11.5. **Interpretation:** the core did what it was built for, with the
smallest drawdown (−10%). But in a strong 2023–26 bull market its large T-bill and
diversifier holdings cost return, and once cash interest is credited properly its
risk-adjusted edge disappears. The amendment is exactly what caught this; under rf = 0 alone
it would have "passed".
### Key results restated (excess-of-T-bill Sharpe)

**Run 2026-11-01. Restatement only: no new trials, no new registry rows, no new holdout look.**
Until now every Sharpe in this file used rf = 0 (the house convention). That flatters books that sit
partly in T-bills or short bonds: at a 5% T-bill yield, cash alone earns 5%/yr with almost no
volatility (Round 5 showed it). "Sharpe xT-bill" below is mean(r − rf) / std(r − rf) · √252 with rf =
the daily 3-month T-bill return (longhist `CASH`, FRED DTB3; `data/riskfree.py`). In plain English:
return per unit of risk, after counting the interest cash earns. From now on `compute_metrics`,
the research / holdout CLIs, the registry (`sharpe_excess` column), the paper report and the weekly
digest show both figures.

Sources: the registry's saved daily returns (`returns_hash`), all 5 bps, longhist data (Yahoo
total return + DTB3). No reruns were needed. SPY = buy-and-hold over the same days, same data.
Holdout look #1 = a pure recomputation of the already-logged look (cached Alpaca SPY+BIL, 10 bps,
same code path as `run_holdout` but nothing appended to `research/holdout_log.csv`). It reproduces
the logged Sharpe 1.3443 / 1.3561, CAGR and max DD exactly.

| Strategy | DEV 2016–22: Sharpe rf 0 | DEV: Sharpe xT-bill | PRE_DEV 2007-02-28 → 2015: rf 0 | PRE_DEV: xT-bill |
|---|---|---|---|---|
| B1 `spy_voltarget` | 0.755 (+0.08) | 0.672 (+0.06) | 0.587 (+0.18) | 0.542 (+0.17) |
| R3-1 `spy_carver` | 0.755 (+0.08) | 0.654 (+0.04) | 0.651 (+0.25) | 0.593 (+0.22) |
| R3-2 `b1_trend_blend` | 0.902 (+0.23) | 0.750 (+0.14) | 0.788 (+0.38) | 0.710 (+0.34) |
| R4-1 `core_portfolio` | 0.899 (+0.23) | 0.751 (+0.14) | 0.819 (+0.42) | 0.740 (+0.37) |
| C2 `b1_gold` | 0.878 (+0.21) | 0.776 (+0.16) | 0.650 (+0.25)¹ | 0.598 (+0.23)¹ |
| **SPY** | **0.672** | **0.614** | **0.404** | **0.375** |

(+x) = minus SPY's figure on the same convention. Mean T-bill rate: 1.1%/yr in DEV, 0.6%/yr in
2007–15. ¹ C2 was only run from 2005-01-03; this is that run's returns from 2007-03-01 on (SPY on that
slice: 0.399 / 0.369). On its registered 2005–15 window C2 is 0.742 / 0.628 vs B1 0.625 / 0.526 and
SPY 0.441 / 0.375.

Longer windows and the holdout:

| Window | Curve | Sharpe rf 0 | Sharpe xT-bill | Mean T-bill |
|---|---|---|---|---|
| PRE_DEV 1993-01-29 → 2015 | B1 | 0.626 (+0.08) | 0.433 (**+0.03**) | 2.7%/yr |
| | R4-1 core (exploration row) | 0.986 (+0.44) | 0.652 (+0.24) | |
| | SPY | 0.548 | 0.407 | |
| PRE_DEV 2008-01-02 → 2015 | R3-2 blend | 0.748 (+0.35) | 0.717 (+0.33) | 0.2%/yr |
| | B1 | 0.598 (+0.20) | 0.581 (+0.19) | |
| | SPY | 0.398 | 0.387 | |
| DEV, Alpaca data (B1's registered row, 2016-02-02 →) | B1 | 0.795 (+0.07) | 0.711 (+0.05) | 1.1%/yr |
| | SPY | 0.722 | 0.662 | |
| **HOLDOUT look #1**, 2023-01-03 → 2026-10-30, 10 bps | B1 | 1.344 (**−0.012**) | 0.990 (**−0.056**) | 4.6%/yr |
| | SPY | 1.356 | 1.045 | |

Holdout with BIL's total return as the risk-free rate instead of DTB3: B1 1.002 vs SPY 1.056 (−0.054).
B1 held about 4% BIL on average over the holdout.

**Takeaway: which "beats SPY risk-adjusted" claims survive?**
- **Every in-sample "Sharpe above SPY's" claim survives on the excess basis, but smaller.** On DEV,
  the edge of the bond- and cash-heavy books (R3-2 blend, R4-1 core) shrinks by about 40%, from
  +0.23 to +0.14. C2 shrinks least (+0.21 to +0.16) because it holds gold rather than T-bills. B1
  and R3-1 keep a thin edge (+0.06, +0.04). In 2007–15, with T-bills near zero, the edges barely
  move (+0.17 to +0.37).
- **The 1993–2015 claims lose the most**, because T-bills paid 5% in the 1990s: B1's edge over SPY
  almost disappears (+0.08 to +0.03), and R4-1's halves (+0.44 to +0.24). The Round 5 crash
  rehearsal saw the same thing for the broad sleeve.
- **B1's holdout shortfall gets bigger:** −0.012 at rf = 0 becomes −0.056 net of T-bills (4.6%/yr).
  The look #1 verdict (FAIL) doesn't change. It's now clearer than "narrowly".
- **What this doesn't change:** none of these were ever established as "beats SPY" on return.
  Hansen SPA vs SPY on excess-over-SPY returns is p = 1.00 for the whole round-3/4 ETF family
  (Round 4). Only the ex-post vol-matched version (p = 0.037, not implementable without leverage; *at rf = 0: financed at
  T-bills the whole-family figure is 0.063 for 2007–15, see the audit erratum*)
  supports a risk-adjusted edge, and it was computed at rf = 0. Every candidate earns a lower CAGR
  than SPY in DEV (B1 9.6%, C2 9.5%, R3-1 8.0%, R3-2 / R4-1 about 6.6–6.7%, vs 11.6%). The honest claim is still "about the same
  or better return per unit of risk, with much smaller drawdowns", and from now on it's stated net
  of T-bills. Per the gate amendment (ISSUES.md), holdout look #2 must pass on both conventions.

Limitations: the T-bill series is the 3-month secondary-market rate (DTB3, bond-equivalent, accrued on
calendar days). A retail cash sweep or BIL earns a little less (BIL's net-of-fee return was about
0.2 pp/yr lower over the holdout). The restatement uses saved 5-bps returns, while the gates use 10 bps.
At 10 bps every Sharpe is about 0.01–0.03 lower, and the deltas vs SPY barely change. The C2 2007 slice
starts already invested, so it skips about one day of entry costs. Registry backfill: 86 of 223 rows
(every row with saved returns) now carry `sharpe_excess`. The other 137 rows (older trials without
saved series, stock and intraday rows) stay blank and would need deterministic reruns to fill.

### 🔒 HOLDOUT look #1: B1 `spy_voltarget` (2026-10-31): ❌ FAIL (narrowly)

The pre-committed rule was **Sharpe ≥ SPY's AND max DD smaller, at 10 bps**, over
2023-01-03 → 2026-10-30 (Alpaca SPY+BIL with the BIL split repaired and the SPY
total-return patch, via `backtest/holdout.run_holdout`; logged in
`research/holdout_log.csv`).

*Restated 2026-11-01 (recomputed from the same data, no new look; see "Key results restated"):
in excess of T-bills (4.6%/yr over the holdout) the Sharpe is B1 0.990 vs SPY 1.045, so the
shortfall is −0.056 rather than −0.012. The verdict is unchanged.*

| | CAGR | Sharpe | Max DD | Vol |
|---|---|---|---|---|
| B1 | 18.1% | **1.344** | **−16.0%** | 13.0% |
| SPY | 21.0% | 1.356 | −18.8% | 14.9% |

By year (B1 / SPY): 2023 +25.0/+25.8 · 2024 +24.0/+25.6 · 2025 +11.2/+18.0 ·
2026 YTD +10.1/+11.5. The drawdown condition passed, but **Sharpe fell short by 0.012**, so
the rule fails. Interpretation: a strong, mostly calm bull market is B1's worst case. It
stayed close to SPY's risk-adjusted return with a smaller drawdown, which is consistent
with its purpose (drawdown control, an expected live Sharpe edge of about 0), but it
didn't clear the bar. **No re-tuning.** Per the sequential holdout rule (ISSUES.md), the next
candidate in line (R4-1 core portfolio) is eligible for look #2 once its registered
wrapper and parity test exist. *(Built 2026-10-31: `core_portfolio` is a registered strategy with exact
parity to `core_portfolio()` on PRE_DEV and DEV. Holdout look #2 not run yet.)*


### Freakonomics round 1 (X1 text peers, X2 hype veto, X3 opportunistic insiders), EXPLORATION, run once 2026-10-31: ❌ all three FAIL

Pre-registration: `research/prereg/explore_freakonomics_r1.md` (commit 62e64cd, before any return
was computed; it includes the frozen 44-phrase lexicon and its SHA-256). Code:
`data/text_peers.py`, `data/hype_text.py`, `strategies/freakonomics.py`, and Item 1 extraction in
`data/filing_text.py` (TEXT_VERSION 6). Runner: `scripts/explore_freakonomics_r1.py`. Results
pickles: `~/alpha-bot/data/cache/explore/freak_r1/x{1,2,3}_results.pkl`. Universe: v2 point-in-time
top 500, DEV 2016–2022, delisting haircut as A1, next-open entry, 5 bps base cost. **Registry: 14
trials + 3 reruns, as pre-registered (N = 170 now).** IC t-stats are Newey-West with 3 lags.

**Data built (no returns):** Item 1 is natively extracted in **95.6%** of 7,596 10-Ks (7,227 by item
header, 33 by heading, 336 fallbacks). The 1A/7 spans are unchanged by the re-extraction, which
ran locally from the cached text with no downloads. **X1 peers:** 7,254 focal 10-Ks have
cross-SIC-2 peers (72,491 rows, mean cosine 0.23). Spot checks look sensible: TSLA → RUN, FSLR,
ENPH; UNH → CVS, HCA; NFLX → VIAB, TWX, CMCSA. **X2:** buzzword Δ for 6,661 filings, R&D + capex
growth for 6,469, both for 5,727. The median buzz density rose every year, from 1.6 (2013) to
4.1 (2022) matches per 10k words. About 19 names are flagged each month, 2.7 of them among A1's
holdings. **X3:** 311,961 non-plan open-market buys from 2012–2022 Form 4s. Only **5.1% are
routine**, so the opportunistic set is almost the whole set.

**Monthly cross-sectional Spearman IC (1-month, next open):**

| Signal | Mean IC | t (naive) | t (NW 3) | Hit | Months | Bar |
|---|---|---|---|---|---|---|
| **X1** peer − own past-month return | **+0.0251** | +1.61 | **+1.96** | 55.0% | 80 | t_NW ≥ 2 → ❌ (just short) |
| X1 component: peer return alone | +0.0043 | +0.34 | +0.31 | 47.5% | 80 | descriptive |
| X1 component: −own return (reversal) | +0.0227 | +1.19 | +1.32 | 52.5% | 80 | descriptive |
| **X3** opportunistic buyers (90 d) | **−0.0000** | −0.00 | **−0.00** | 56.2% | 80 | t_NW ≥ 2 and > all-trades → ❌ |
| X3 comparator: all non-plan buyers (90 d) | −0.0009 | −0.11 | −0.14 | 56.2% | 80 | — |

X1 by year: 2016 +0.076, 2017 +0.006, 2018 +0.047, 2019 +0.067, 2020 +0.000, 2021 −0.020,
2022 +0.007. X3's difference from the all-trades score is +0.0009 (t_NW 1.63). Removing 5%
routine trades barely changes a signal that is itself ≈ 0.

**X2 (a): calendar-time flagged − unflagged monthly return** (bar: < 0 with t_NW ≤ −2). **+1.05%/month,
t_NW +0.96**, the **wrong sign** (12-month CAR +12.6%). Flagged +2.18%/month vs others +1.14%. Almost
all of it is 2020 (+6.5%/month, the work-from-home and tech rally). The other years are −0.8% to
+1.0%. The descriptive event-level 12-month market-adjusted CAR is flagged −2.6% (n = 111) vs
others −1.5% (n = 2,214). The calendar-time spread is dominated by a few hype names that ran in
2020. **❌ FAIL.**

**Portfolios vs SPY (same window):**

| Strategy | Costs | Sharpe | CAGR | Max DD | Turnover/yr | SPY Sharpe / CAGR | PSR(excess) | Speed limit (excess, 10 bps) |
|---|---|---|---|---|---|---|---|---|
| X1 top quintile, quintile buffer | 5 bps | 0.505 | 10.1% | −42.3% | 15.0 | 0.686 / 11.7% | **0.503** | ❌ cost 0.119 vs limit 0.015 |
| | 10 / 20 bps | 0.475 / 0.416 | 9.3% / 7.6% | −42.5% / −43.1% | | | | |
| X3 opp. cluster buys, 3 m, rest SPY | 5 bps | 0.557 | 11.8% | −50.0% | 8.7 | 0.724 / 12.5% | **0.576** | ❌ cost 0.057 vs limit 0.025 |
| | 10 / 20 bps | 0.540 / 0.507 | 11.3% / 10.3% | −50.0% / −50.1% | | | | |
| X2 A1 + hype veto | 5 bps | 0.603 | 11.5% | −39.7% | 2.1 | 0.686 / 11.7% | 0.566 | ❌ cost 0.024 vs limit 0.019 |
| A1 on v2 (rerun, identical to R4-1) | 5 bps | 0.597 | 11.4% | −38.8% | 2.0 | 0.686 / 11.7% | — | — |

**X2 (b): veto vs A1** (bar: ΔSharpe ≥ 0.05 at 10 bps and PSR(diff) ≥ 0.80). **ΔSharpe +0.005, PSR(diff)
0.56** at 10 bps (+0.007 / 0.58 at 5 bps; +0.003 / 0.54 at 20 bps). Daily correlation with A1 is
0.996. **❌ FAIL.** The A1 comparator reproduced R4-1's numbers exactly (0.597 / 0.593 / 0.585), which
confirms identical data.

Per year at 5 bps, strategy − SPY excess: **X1** +9.3 / −5.5 / −1.0 / +10.5 / +10.3 / −11.1 /
−14.4 pts (2016…2022). **X3** +4.5 / +1.9 / −3.8 / +2.9 / −0.3 / −2.7 / −4.3. **X2** −4.3 / +4.5 /
+9.3 / +2.0 / +3.9 / −7.1 / −7.2. Reported, not bars: DSR (N = 170) ≈ 0 for all three; Harvey-Liu
BHY excess Sharpe 0; SPA vs SPY p = 0.52 (X1), 0.44 (X2), 0.43 (X3). Absolute-basis speed limits
pass for all three.

**Verdicts and lessons:**
- **X1 ❌.** The 1-month IC looks close to the bar (t_NW 1.96), but **the peer term contributes
  nothing** (IC +0.004). The IC is the firm's own 1-month reversal, a known and already-tested
  effect (R2-1 STMOM). The hidden-peer lead-lag, which is the actual hypothesis, isn't there in
  large caps after 2016. At 15× turnover the portfolio's excess Sharpe is 0.003, and the excess
  speed limit fails by 8×.
- **X2 ❌, wrong sign.** In 2016–2022, firms that ramped up AI/cloud/"innovation" language without
  spending more *outperformed*, mostly in 2020. In this window, hype talk was momentum, not a tell.
  As a veto it changes about 3 of A1's 50 names and is a coin flip (PSR 0.56).
- **X3 ❌.** In the top 500, insider buying has no 1-month cross-sectional IC at all (all-trades
  −0.001, opportunistic −0.000). Routine buys are only 5% of the set, so the CMP filter can't
  matter here. The cluster-buy book roughly tracks SPY with
  a −50% COVID drawdown (likely because insiders buy after large price falls, so the book loads on falling names).
- None of the three is a candidate. **Not to be re-run as variants on DEV** (other peer counts,
  lexicons, cuts, or the peer term alone): DEV has now seen these returns. Honest follow-ups would
  be a fresh pre-registration on a different universe (small caps, where all three papers find
  their effects) with PRE_DEV data. We don't have that text or price data yet.
- Limitations: SIC codes are today's, not point-in-time. The IDF corpus is our universe's filings so
  far (public text, so no leak). Peer candidates are limited to firms that were ever in our top
  500, not the full TNIC universe. The ICs drop names that stop trading before the next open. Capex
  must be tagged in the 10-K's own XBRL, which leaves out some financials. The routine flag uses
  `trans_date`; trades are keyed by filing date. Sharpe uses rf = 0.
### Exploration X-CEF / X-MA / X-MM: CEF discounts, cash merger arb, B1 macro modifier (2026-10-31)

**EXPLORATION track, nothing deployable.** Pre-registration `research/prereg/explore_cef_merger_macro.md`
(committed before any run; one dated data-cleaning amendment for X-MA, made before its backtest).
Runner `scripts/explore_cef_merger_macro.py`; code `data/{cef,merger_deals,macro_predictors,edgar_search,xlsx}.py`,
`strategies/explore_special.py`. **19 registry trials** (X-MM 10, X-MA 9, X-CEF 0) + 1 `rerun` row
(X-MM base DEV, after a crash in the summary code had already logged it); registry N = 148 after.
5 bps base cost. DEV only for X-CEF and X-MA (Alpaca bars start 2016); X-MM also on PRE_DEV.
Data sources and terms: [Unconventional edges → data sources](#unconventional-and-alternative-data-edges-exploration-scouting).

**X-CEF (CEF discount-z rotation): ⛔ STOPPED at the pre-registered data gate, no backtest run.**
- CEF list from SEC data (N-CSR filers ∩ Form 3/4/5 ticker history, Alpaca bars): 625 listings,
  435 non-muni; ≈ 150 eligible funds per month (ADV > $1M).
- Daily NAV: Yahoo `X{T}X` found for 276 of 632 tickers. **Coverage of eligible DEV fund-months:
  68.5% (gate: ≥ 90%)**, and **0% for the 31 eligible funds that died during DEV** (Yahoo deletes
  dead funds; the `X{T}X` convention also misses live ones, e.g. ADX = `XADEX`).
- Finding: **there is no free, point-in-time-complete daily CEF NAV history.** SEC N-PORT lacks NAV
  per share and is quarterly-public with a 60-day lag from late 2019; CEFConnect blocks automation.
  A survivor-only NAV panel would bias exactly this signal (funds that die often had persistent wide
  discounts or got open-ended at NAV). Revisit only with a paid point-in-time CEF dataset (needs Jeff:
  spending money) or by archiving daily NAVs ourselves from now on.

**X-MA (cash merger arbitrage vs BIL, DEV 2016-01-04 → 2022-12-30): ❌ FAIL (PSR 0.73 < 0.80).**
- Deals: EDGAR FTS 2015-06 → 2022-12, 4,315 filings → 2,865 parsed all-cash prices → **353 deals**
  (> $500M, median $2.0B; 34 targets still trading at the end, i.e. broken/pending deals are in).
  Parse accuracy (hand check vs filing text and known terms): 1st random sample 20/22 correct
  prices before fixes, 2nd random sample 22/22 after; acquirer/mixed-deal leaks fixed by rules or
  `HAND_EXCLUDE` (amendment in the prereg).

| Run | CAGR | Sharpe | Vol | Max DD | Excess vs BIL /yr | PSR(excess vs BIL) | Turnover/yr | Avg in deals |
|---|---|---|---|---|---|---|---|---|
| **base** (T-bill + 2%, cap 15%, 120 d) | 1.30% | 0.74 | 1.8% | −3.0% | +0.41% | **0.73** | 16.3× | 43% (4.4 deals) |
| premium 1.5% / 2.5% | 1.47% / 1.31% | 0.82 / 0.76 | | −2.8% / −2.8% | +0.57% / +0.42% | 0.80 / 0.74 | 16.9× / 15.4× | |
| cap 11.25% / 18.75% | 1.15% / 1.32% | 0.73 / 0.67 | | −2.8% / −3.8% | +0.25% / +0.42% | 0.67 / 0.72 | | |
| horizon 90 d / 150 d | 1.25% / 0.89% | 0.75 / 0.45 | | −2.6% / −4.0% | +0.36% / 0.00% | 0.72 / 0.51 | | |
| base @10 bps / @20 bps | 0.48% / −1.14% | 0.28 / −0.62 | | −5.0% / −9.8% | −0.40% / −2.01% | 0.28 / 0.00 | | |
| BIL / SPY | 0.89% / 11.6% | — / 0.68 | 0.25% / 18.7% | −0.2% / −33.8% | | | | |

- Per year (strategy vs BIL): 2016 +3.5% vs 0.1%, 2017 +2.3/0.7, 2018 +3.2/1.8, 2019 +2.3/2.0,
  **2020 −1.8/0.4**, 2021 +0.8/−0.1, **2022 −1.0/1.4**. Beta to SPY 0.03.
- **Crashes:** 2018-Q4 **+1.5%** (BIL +0.5%, SPY −13.4%); 2020-02-19 → 03-31 **−1.7%** (BIL +0.2%,
  SPY −23.1%): the short-put payoff shows up, but small at ~43% average deal exposure. Both pass the
  −5% crash bar and max DD passes −10%; the PSR bar fails, 1 of 6 neighbors reaches 0.80.
- Why it fails: **turnover 16×/yr** (weekly in/out of the band, with re-entries) eats most of the
  spread: +0.4%/yr excess at 5 bps, negative at 10 bps. Carver's speed limit fails badly
  (≈ 1.6%/yr cost at 10 bps against 1.8% vol). A buy-and-hold-to-close variant (enter once, exit only
  on close/break) would trade far less: that is a **new hypothesis** for a future pre-registration,
  not a re-tune of this one. As a cash substitute today it is not better than BIL after realistic costs.

**X-MM (B1 × 0.5 when ≥ 3 of 5 point-in-time GWZ/VRP signals are bearish): ✅ PASS (exploration bar),
but weak and not deployable.**
- Signals: recomputed `tchi` (8 MA/MOM rules), Cochrane `i/k` (+3-month lag), `gpce` (end-Mar
  next year), `accrul` (end-Jun next year), VRP = VIX² − 22d RV; bearish vs the median of values
  released so far. Short interest dropped (only a full-sample-detrended series exists). Bearish
  share 1993–2022: tchi 22%, i/k 51%, gpce 36%, accrul 61%, VRP 50%; **≥ 3 bearish (halved) 40% of
  PRE_DEV months, 36% of DEV months.**

| Window | B1 Sharpe / CAGR / Max DD | **Modified (base)** | thr 2 | thr 4 | scale 0.375 | scale 0.625 |
|---|---|---|---|---|---|---|
| PRE_DEV 1993-03 → 2015 | 0.63 / 8.0% / −44.9% | **0.79 / 8.8% / −30.3%** | 0.82 / 7.5% / −20.1% | 0.74 / 9.1% / −35.1% | 0.85 / 9.2% / −26.2% | 0.76 / 8.7% / −30.6% |
| DEV 2016 → 2022 | 0.80 / 10.2% / −19.9% | **0.82 / 9.2% / −19.9%** | 0.93 / 7.9% / −10.6% | 0.79 / 9.7% / −19.9% | 0.81 / 8.8% / −19.9% | 0.82 / 9.5% / −19.9% |

- SPY: PRE_DEV 0.55 / 8.9% / −55.2%; DEV 0.73 / 12.6% / −33.8%. Turnover 3.1×/yr (PRE_DEV) and
  4.1× (DEV) vs B1 2.5× / 2.7×.
- Bar: base Sharpe > B1 in both windows ✓, max DD no worse in both ✓ (DEV: same 2020 trough, equal to
  1e-16; the verdict code needed a 1e-9 float tolerance, documented in the runner), 3 of 4 neighbors
  ≥ B1 in both ✓ (thr 4 misses on DEV, 0.79 vs 0.80).
- **Read it skeptically:** (1) almost all of the gain is PRE_DEV (2000–02 and 2008); on DEV the
  modifier *costs* 1.0%/yr CAGR and PSR(modified − B1) is only 0.23. (2) **The signals were chosen
  because GWZ found them to survive through 2021**, so PRE_DEV and DEV are not out-of-sample for the
  *choice* of signals (look-ahead in selection), and macro values are final vintage. (3) Accruals'
  OOS gain is known to be concentrated in 2000–02. The only clean test is the holdout or live data;
  promoting it needs a separate CONFIRMATION pre-registration and should compete with B1 + gold /
  R3-2 for B1's holdout slot, not jump ahead.
### Alternative data: 13F best ideas (X13F) and Wikipedia attention (XWIKI) — EXPLORATION, DEV only, run 2026-11-01

Pre-registration `research/prereg/explore_13f_wiki.md` (committed before any data was looked at,
plus two data-cleaning amendments before results and one disclosed engine-plumbing amendment for
X13F-2). Code: `data/thirteenf.py`, `data/wikiviews.py`, `backtest/xsection.py`,
`scripts/explore_13f.py`, `scripts/explore_wiki.py`. **10 registry rows** (4 `exploration`,
4 `stress`, 2 IC rows with blank Sharpe); the registry in this branch has 134 rows. Costs 5 bps
(base) / 10 bps (stress). SPY buy-and-hold over the same window.

#### X13F — best ideas of concentrated small 13F managers

- **Coverage:** SEC 13F data sets 2013q2–2022q4 (filings ≤ 2022-12-31): 186k original holdings
  reports from 9.4k managers. Filter (13F total $20M–$2B, ≥ 8 consecutive quarters, no umbrella
  filers, ≥ 5 positions, top-10 ≥ 50%, mean 4-quarter weight turnover ≤ 0.25, unit check):
  **24,618 eligible filings from 2,532 managers.** Their best idea was most often an **ETF**
  (10.9k filings) — those filings are skipped, as registered. **9,036 filings (37%) from 1,144
  managers had an investable best idea** (price-verified US common stock/REIT, raw close ≥ $5).
  CUSIPs held by eligible managers: 17,758; **6,810 mapped and price-verified** (OpenFIGI +
  13F-implied price vs Alpaca raw close within 5%), covering 81% of holding rows. The portfolio
  held ~207 names on average (93% gross).
- **Results (2016-01-04 → 2022-12-30; SPY Sharpe 0.67, CAGR 11.4%, max DD −33.8%; GURU ETF
  Sharpe 0.41, CAGR 6.7%, max DD −38.5%):**

| Trial | Cost | Sharpe | CAGR | Max DD | Beta | Turnover/yr | PSR(excess) | Excess Sharpe | Years excess > 0 |
|---|---|---|---|---|---|---|---|---|---|
| X13F-1 best ideas (EW per manager) | 5 bps | 0.55 | 9.3% | −35.3% | 1.00 | 3.5× | 0.20 | −0.32 | 2/7 |
| X13F-1 | 10 bps | 0.55 | 9.1% | −35.4% | 1.00 | 3.5× | 0.18 | −0.35 | 2/7 |
| X13F-2 same managers' non-best holdings | 5 bps | 0.66 | 11.8% | −37.7% | 1.02 | 4.6× | 0.60 | +0.09 | 3/7 |
| X13F-2 | 10 bps | 0.65 | 11.5% | −37.7% | 1.02 | 4.6× | 0.56 | +0.05 | 3/7 |

  X13F-1 excess by year (5 bps): 2016 −3.1, 2017 −0.0, 2018 +1.4, 2019 −5.2, 2020 +1.5,
  2021 −8.7, 2022 −2.1 pp. X13F-2: +3.4, −0.3, −0.8, −1.8, +2.1, −3.1, +1.9 pp.
- **IC (best-idea count, monthly Spearman, top-500, 80 months):** mean **−0.001**, t = −0.16,
  46% of months positive; ~94 of 500 names had a count > 0 in a typical month. Per year:
  −0.003, +0.002, −0.003, +0.022, −0.021, +0.012, −0.020.
- **Verdict: ❌ does not graduate.** Best ideas *underperformed* both SPY (−2.1 pp/yr CAGR) and
  the same managers' other holdings (−2.5 pp/yr), the opposite of Cohen-Polk-Silli. After a
  45-day disclosure lag, conviction carries no information in 2016–2022, consistent with the
  "edge decayed" finding in our scouting notes. The best-idea basket also beat GURU, which itself
  lagged SPY badly, so 13F cloning is not a source of excess return here.
- **Limitations:** CUSIP mapping covers 38% of CUSIPs (81% of rows; the gaps are mostly
  delisted small caps, which could bias X13F against small best ideas); OpenFIGI security types
  are today's; amendments are ignored; holdings rows exist only for filers < $2.5B; instruments
  outside the top-500 use Alpaca adjusted bars without the universe's reconciliation; the ~7%
  average cash in X13F-1 comes from names whose bars ended before the next filing.

#### XWIKI — Wikipedia attention shock

- **Coverage:** 901 of the 1,000 instruments ever in the DEV top-500 mapped to an enwiki
  article (758 via Wikidata CIK P5531, 143 via the NYSE/Nasdaq ticker fallback); 886 distinct
  articles, ~12.7k titles incl. redirects (9.7k API requests in the final pass). A valid signal
  existed for 94% of monthly members on average (92% in 2016 → 97% in 2022).
- **Results (2016-04-01 → 2022-12-30, SPY B&H Sharpe 0.67, CAGR 11.4%, max DD −33.8%):**

| Trial | Cost | Sharpe | CAGR | Max DD | Beta | Turnover/yr | PSR(excess) | Excess Sharpe | Years excess > 0 |
|---|---|---|---|---|---|---|---|---|---|
| XWIKI-1 top quintile, 1 week | 5 bps | 0.52 | 9.1% | −37.6% | 1.06 | 45.7× | 0.31 | −0.19 | 2/7 |
| XWIKI-1 | 10 bps | 0.41 | 6.7% | −37.7% | 1.06 | 45.7× | 0.11 | −0.47 | 1/7 |
| XWIKI-2 bottom quintile, 4-week tranches | 5 bps | 0.35 | 5.6% | −40.7% | 1.17 | 12.4× | 0.14 | −0.42 | 1/7 |
| XWIKI-2 | 10 bps | 0.32 | 4.9% | −40.7% | 1.17 | 12.4× | 0.11 | −0.48 | 1/7 |

  XWIKI-1 excess by year (5 bps): 2016 +0.2, 2017 −3.5, 2018 −7.0, 2019 −5.5, 2020 +8.3,
  2021 −5.5, 2022 −1.5 pp. XWIKI-2: −1.4, −6.2, −3.6, −9.7, +2.1, −10.8, −8.9 pp.
  Context (plumbing check, not a trial): the equal-weight top-500 itself had Sharpe 0.62 and
  CAGR 10.9%, so part of the gap is equal- vs cap-weighting.
- **IC (monthly Spearman, 81 months):** mean **+0.015**, t = 1.53, 63% of months positive.
  Per year: 2016 −0.000, 2017 +0.024, 2018 −0.004, 2019 +0.002, 2020 +0.055, 2021 +0.006,
  2022 +0.021. Descriptive weekly Q5 − Q1 (close-to-close from the decision close):
  1 week **+14.2 bp** (t 1.86), 4 weeks +34.3 bp (t 1.29, non-overlapping).
- **Verdict: ❌ does not graduate.** The sign is continuation (high attention → slightly higher
  next-week/next-month return), not reversal, but the IC t of 1.5 is below 2, and the long-only
  leg only captures the top-vs-average part of the 14 bp/week spread (~half), which ~46×
  annual turnover (≈ 2.3–4.6%/yr, 4–9 bp/week at 5–10 bps) consumes, and the basket is
  equal-weighted and high-beta (1.06), which lagged cap-weighted SPY over 2016–2022. The 2020 IC
  (+0.055) carries most of the mean.
- **Limitations:** mapping is today's Wikidata (10% of instruments unmapped, typically
  mid-caps without a CIK statement); redirect lists are today's (old titles that were separate
  articles before a merge add some unrelated views); English Wikipedia only, `user` agent only.

**Overall:** neither free alternative-data source adds a detectable, investable edge on DEV.
Wikipedia attention has the only hint (IC +0.015, t 1.5, continuation sign), too weak and too
turnover-hungry for a long-only book. Not worth a confirmation pre-registration unless combined
with a slower attention measure (e.g. monthly abnormal views as one feature in a composite), and
that would be a new hypothesis.

### Stress rehearsals: B1 vs SPY on 1980–2022 (2026-10-31, not trials)

Crash rehearsals with `backtest/stress.py` (`scripts/stress_rehearsal.py`). Full tables are in
`reports/stress/spy_voltarget.md` and `reports/stress/spy_buy_hold.md`. B1 = `spy_voltarget` with
its frozen params (σ* 16%, 20-day vol, 0.10 band), cash in `longhist` `CASH`, 5 bps. SPY = Yahoo
total return, extended with VFINX before 1993-01-29. **These are rehearsals, not trials.** Nothing
was selected or tuned and nothing went into `research/trials.csv`. The 1980–1992 rows are new
out-of-DEV data, but they're read here as risk description, not as a gate.

| Period | B1 CAGR / Sharpe / Max DD | SPY CAGR / Sharpe / Max DD | Longest underwater, B1 / SPY (sessions) |
|---|---|---|---|
| 1980-01 → 2022-12 (full) | 9.4% / 0.72 / −44.9% | 10.4% / 0.64 / −55.2% | 1,609 / 1,656 |
| 1980–1992 (VFINX proxy) | 12.1% / 0.88 / −25.9% | 12.6% / 0.80 / −33.1% | 509 / 472 |
| 1993–2015 (PRE_DEV, matches the gate) | 8.0% / 0.63 / −44.9% | 9.0% / 0.55 / −55.2% | 1,609 / 1,656 |
| 2016–2022 (DEV, Yahoo data) | 9.7% / 0.76 / −19.5% | 11.6% / 0.67 / −33.7% | 250 / 250 |

**Historical episodes** (return and max drawdown inside the window; recovery = sessions from the
trough back to the pre-episode high):

| Episode | B1 return | B1 max DD | B1 recover | SPY return | SPY max DD | SPY recover |
|---|---|---|---|---|---|---|
| 1987-10 crash (08-25 → 12-04) | −25.6% | −25.9% | 396 | −32.9% | −33.1% | 401 |
| 2000–02 dot-com | −43.0% | −43.8% | 1,085 | −47.2% | −47.5% | 1,020 |
| 2008 GFC (2007-10-09 → 2009-03-09) | −34.5% | −35.1% | 460 | −54.8% | −55.2% | 869 |
| 2011-08 debt ceiling | −15.2% | −16.0% | 111 | −17.5% | −18.4% | 85 |
| 2015-08 China deval | −7.9% | −9.9% | 48 | −9.1% | −11.1% | 48 |
| 2018-Q4 | −14.9% | −15.5% | 84 | −18.7% | −19.3% | 75 |
| 2020-02/03 COVID | −19.1% | −19.5% | 113 | −33.4% | −33.7% | 97 |
| 2022 bear (→ 10-12) | −18.8% | −19.3% | not by 2022-12 | −24.1% | −24.5% | not by 2022-12 |

**Synthetic shocks** were injected into SPY on three calm base dates (1995-06-01, 2005-06-01,
2017-06-01; B1 was 95–100% invested going in), and B1 was re-run on the shocked path. The ranges
below are across those dates. *Impact* is the shocked minus the unshocked 63-session return.

| Shock | B1 impact | SPY impact | B1 max DD | SPY max DD | B1 / SPY recover (sessions) |
|---|---|---|---|---|---|
| −10% gap at the open | −9.8 to −11.5% | −10.2 to −10.6% | −9.6 to −10.4% | −9.9 to −11.0% | 118–199 / 99–200 |
| −20% gap at the open | −19.5 to −22.0% | −20.3 to −21.1% | −19.1 to −20.0% | −19.9 to −20.9% | 242–532 / 178–476 |
| Five −3% days | −12.8 to −13.9% | −14.4 to −14.9% | −12.6 to −13.5% | −14.0 to −15.1% | 126–334 / 131–346 |
| Vol spike ±4%/day for 20 days, no trend | −1.8 to +0.2% | 0.0% | −3.4 to −3.6% | −5.0 to −5.8% | 1 / 1 |
| −20% flash crash at the open, close unchanged, on a non-trade day | 0.0% | 0.0% | — | — | — |
| **−20% flash crash at the open on a B1 fill day** | **−2.3 to −3.2%** (B1 sold 22–33% of equity at the crashed open) | n/a (B&H doesn't trade) | −3.2 to −7.1% | — | 13–44 / 1–3 |
| −10% intraday flash crash (low only) | 0.0% | 0.0% | — | — | — |

**Monte Carlo** (B1 daily returns 1980–2022, circular block bootstrap, 21-session blocks, 10,000
paths, seed 0). For max DD, p99 is the 1-in-100 bad drawdown. For underwater (the longest run
below the high), pXX is the XX-th percentile in sessions. SPY is in brackets.

| Horizon | Max DD p50 | p90 | p95 | p99 | Underwater p50 | p95 | p99 |
|---|---|---|---|---|---|---|---|
| 63 sessions (1 quarter) | −5.3% [−6.3%] | −11.0% [−13.4%] | −13.0% [−16.8%] | **−19.0%** [−29.0%] | 29 [29] | 62 [62] | 63 [63] |
| 126 | −7.8% [−9.2%] | −14.5% [−18.7%] | −17.1% [−23.6%] | **−24.1%** [−32.7%] | 57 [57] | 122 [122] | 126 [126] |
| 252 (1 year) | −10.8% [−13.0%] | −19.2% [−25.8%] | −23.0% [−30.7%] | **−29.5%** [−39.0%] | 107 [107] | 241 [242] | 252 [252] |
| 756 (3 years) | −16.7% [−21.4%] | −27.7% [−35.8%] | −31.8% [−40.9%] | **−40.0%** [−50.4%] | 265 [273] | 673 [689] | **749** [751] |
| 1,260 (5 years) | −19.9% [−26.0%] | −31.0% [−40.1%] | −35.0% [−45.2%] | **−43.0%** [−54.8%] | 379 [400] | 997 [1,044] | **1,211** [1,225] |

**What it means for the bot:**
- **Vol targeting cuts fast crashes, not gaps or slow bears.** B1 lost −34.5% vs −54.8% in 2008
  (and recovered in 460 vs 869 sessions) and −19.1% vs −33.4% in the COVID crash. But it fell
  43% in 2000–02, recovered *later* than SPY there, and took the full hit of any overnight gap,
  because it can only react after the move. After a −20% gap it de-risks and then recovers more
  slowly than SPY (up to 532 vs 476 sessions).
- **The real execution risk is the open fill.** The engine (and a market-on-open order) fills at
  the open, so a flash crash at the open on a day B1 trades locks in the crash on the traded
  slice: −2.3 to −3.2% of equity in one day, with SPY B&H untouched. Live orders should not be plain
  market-on-open. Use limit orders collared to the prior close (or MOC) and skip/retry when the
  open is more than X% from the prior close (backlog item). An intraday-only flash crash can't
  touch a daily-bar strategy.
- **1987 limitation:** before 1993 the "SPY" series is VFINX NAV (open = close), so fills land at
  the next close. B1 entered 1987-10-19 at 70% exposure. Its 10-16 decision to cut was filled at the
  10-19 *close*, and its 10-20 cut to 21% was filled near the low, so it missed part of the
  rebound. A real ETF could have sold at the 10-19 open, which was itself far down (many NYSE stocks
  didn't open for an hour). Treat the 1987 row as roughly right, not exact. A few VFINX days show
  exactly 0.0% returns (likely stale NAV records). Their effect is small.
- **Draft kill/demotion thresholds for B1**, applied at the quarterly review only (see *How professional
  quant funds work*). Demote if the drawdown since deployment, measured over the elapsed
  horizon, is worse than the p99 above (−19% in a quarter, −29.5% in a year, −40% in three years),
  **or** the longest underwater stretch exceeds 749 sessions (3y) / 1,211 sessions (5y).
  Underwater percentiles saturate at horizons ≤ 1 year (p95–p99 = the whole window), so they're
  useless as short-horizon triggers. The draft row is in `portfolio/deployments.py`; nothing is
  recorded in `research/deployments.csv` until B1 actually goes to paper.
- **Bootstrap caveat:** 21-session blocks keep monthly vol clustering but break multi-year regimes,
  so the 3–5-year tails (a 2000–02-style bear) are probably too mild. Real B1 did −44.9% in
  2000–02, which is past the 5-year p99 (−43%). For long horizons, read p99 as a floor, not a
  ceiling.
### Round 2 confirmation: R2-1 STMOM and R2-2 VIX target (2026-10-31): ❌ both FAIL

Both trials were pre-registered before any result (`research/prereg/round2_stmom.md` and
`round2_vixtarget.md`), implemented in `strategies/round2.py`, run **once** with
`scripts/run_round2.py`, and logged: 5 new registry rows, for **N = 45** rows in total. DSR uses
N = 45 and the variance of per-period Sharpe across all rows (0.0148). Nothing was tuned, and
the holdout wasn't touched. No Sharpe was above 1.5.

**R2-1 `stmom_top500_long`** (Medhat-Schmeling 2022). The rules:
- Universe: point-in-time top 500 excluding SIC 6000–6999.
- Signals: formation-month return r over sessions 1…n−3, and turnover TO = Σ volume over the
  same window ÷ split-adjusted shares.
- Portfolio: long the names above the median on both r and TO, value-weighted with a 5% cap,
  rebalanced monthly. The 30% delisting haircut applies as in A1–C1.
- On average it held 87 names (53–110), with turnover of 14.9×/yr (about 62% of the book
  traded per month, each way).

| Run | Window | CAGR | Sharpe | Vol | Max DD | Beta | Alpha | Turnover/yr | Costs ($100k) | SPY (CAGR / Sharpe / DD) | PSR | PSR excess vs SPY | DSR (N=45) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DEV @ 5 bps | 2016-03-31 → 2022-12 | 9.7% | 0.52 | 22.8% | −34.2% | 1.08 | −2.0% | 14.9 | 8,113 | 11.6% / 0.68 / −33.8% | 0.91 | **0.41** | **0.00** |
| stress @ 10 bps | same | 8.9% | 0.49 | 22.8% | −34.7% | 1.08 | −2.7% | 14.9 | 15,774 | 11.6% / 0.68 | 0.89 | 0.34 | 0.00 |
| stress @ 20 bps | same | 7.2% | **0.42** | 22.8% | −35.6% | 1.08 | −4.2% | 14.9 | 29,824 | 11.6% / **0.68** | 0.86 | 0.22 | 0.00 |
| *2019–2022 (from the DEV run; after the paper's sample)* | 2019-01 → 2022-12 | 11.8% | 0.55 | | −34.2% | | | | | 13.1% / 0.67 / −33.8% | | 0.50 | |
| *2016–2018 (from the DEV run)* | 2016-03 → 2018-12 | 6.8% | 0.50 | | −24.1% | | | | | 9.6% / 0.80 / −19.3% | | 0.30 | |

Per year, strategy vs SPY (%): 2016 (partial) +13.8 / +11.1 · 2017 +18.6 / +21.7 · 2018 −11.3 /
−5.0 · 2019 +21.0 / +31.1 · 2020 +52.3 / +18.5 · 2021 +12.5 / +28.6 · 2022 −24.9 / −18.2.

**Pre-registered bar** (all three must hold):

| Test | Result | Verdict |
|---|---|---|
| PSR(excess) ≥ 0.80 | 0.41 | ❌ |
| DSR > 0.95 | 0.00 | ❌ |
| Sharpe > SPY's at 20 bps | 0.42 vs 0.68 | ❌ |

**R2-1 FAILS.** It beat SPY in only 2 of 7 years. 2020 accounts for nearly all of its
relative return: TSLA, NVDA, AMZN, NFLX and MELI were high-turnover winners. We checked for a
bug: the largest daily moves fall on market-wide days in March 2020, and the top contributors
are real names. It's a high-beta (1.08), high-volatility, momentum-growth tilt. Costs of
~0.75%/yr at 5 bps also hurt. That is consistent with the paper's sample ending in 2018.

**R2-2 `spy_vixtarget`** (Božović 2024). The rules:
- Volatility estimate: σ̂ = κ · mean₂₁(VIX)/100, with **κ = 0.7464**. κ is frozen in code: the
  median over 1990-01-02 → 2015-12-01 of 21-day forward realized vol ÷ VIX, using S&P 500 total
  returns (VFINX before 1993-01-29) and FRED VIXCLS, over 6,529 dates. The mean ratio was 0.793
  and the quartiles 0.616 / 0.902.
- Weight: w = min(1, 0.16/σ̂), traded only when |Δw| > 0.10.
- Cash: the rest goes to BIL on DEV, or to the `CASH` T-bill index on PRE_DEV.
- VIX comes from FRED VIXCLS via `longhist` (VIX), with the same holdout refusal.
- B1 comparison: B1's existing registry rows were **reused**. An unlogged reproduction
  matched them exactly (DEV Sharpe 0.7952, PRE_DEV 0.6279 / 0.6190 at 5 / 10 bps). The R2-2
  PRE_DEV run used B1's window (start 1993-03-01) so the comparison is like-for-like.

| Run | Window | CAGR | Sharpe | Vol | Max DD | Beta | Turnover/yr | SPY (CAGR / Sharpe / DD) | PSR excess | DSR (N=45) | B1 same window (CAGR / Sharpe / DD / turnover) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DEV @ 5 bps | 2016-02-02 → 2022-12 | 9.3% | **0.66** | 15.3% | −27.7% | 0.80 | **0.89** | 12.4% / 0.72 / −33.8% | 0.03 | 0.00 | 10.2% / **0.80** / −19.9% / **2.70** |
| PRE_DEV @ 5 bps (`robustness_predev`) | 1993-03-01 → 2015-12 | 8.2% | **0.60** | 15.2% | −44.6% | 0.78 | **0.61** | 8.9% / 0.55 / −55.2% | 0.14 | 0.00 | 8.0% / **0.63** / −44.9% / **2.49** |

Per year on DEV, R2-2 vs B1 vs SPY (%): 2016 +17.0 / +16.5 / +18.6 · 2017 +20.2 / +21.7 / +21.7 ·
2018 −4.5 / −6.5 / −5.0 · 2019 +29.2 / +25.7 / +31.1 · **2020 +4.0 / +10.1 / +18.5** · 2021 +26.8 /
+26.3 / +28.6 · **2022 −19.3 / −15.7 / −18.2**. On PRE_DEV, 2008 was −31.3% vs SPY's −36.8%.

**Pre-registered bar:**

| Test | Result | Verdict |
|---|---|---|
| Sharpe ≥ B1's on DEV | 0.66 vs 0.80 | ❌ |
| Sharpe ≥ B1's on PRE_DEV | 0.60 vs 0.63 | ❌ |
| Turnover ≤ B1's | 0.89 vs 2.70 (DEV); 0.61 vs 2.49 (PRE_DEV) | ✅ |

**R2-2 FAILS**, so the conditional R2-3 (term-structure halving) is **not** registered.

It does trade about 3–4× less than B1, and it beats SPY's Sharpe on PRE_DEV (0.60 vs 0.55). It
loses to B1 because a 21-day mean of VIX reacts slower than 20-day realized volatility to a
crash that starts from calm (Feb–Mar 2020): VIX averaged over the prior month was still low
when SPY fell. With κ < 1, it is also fully invested more often. Its 2022 drawdown was worse
than B1's. This doesn't contradict Božović's 1990–2023 result, which is a monthly
mean-variance comparison, not a banded daily implementation against our specific B1.

**Bugs and data fixes made before any R2-1 result** (inputs only; the engine is unchanged):
1. **Multi-class filers had no share count.** Firms such as META, MA, CMCSA, UPS, F and LEN tag
   their cover-page counts by class, and companyfacts drops dimensional facts, so the
   fundamentals panel had no `shares_out` for them. R2-1 now builds its own per-filing count
   (`round2.share_events`): the largest fresh value (dated ≤ 120 days before the filing) among
   dei EntityCommonStockSharesOutstanding, us-gaap CommonStockSharesOutstanding and us-gaap
   WeightedAverageNumberOfSharesOutstandingBasic. Coverage of non-financial universe members
   rose from 87% to **91%**. Still missing: V, and most 20-F foreign filers such as TSM, AZN
   and BP.
2. **Split timing.** GOOGL's July 2022 10-Q reported the post-20:1 count dated before the
   ex-date, which put its market cap at $30T. The same bug class appeared in A1–A3's issuance
   signal. The builder now tries both the period-end and the filing-date split basis and keeps
   the one closer to the last accepted count; 1,080 of 70,707 counts used the filing basis.
3. **XBRL unit errors** (EIX, YUM, FOXA, CNX… 10³–10⁶×). A count more than 10× away from the
   last accepted one is dropped until a second filing confirms the new level (129
   name-months). A market cap outside $0.1B–$5T is dropped (847 name-months, mostly small
   names with bad or pre-IPO counts).

**Limitations:**
- Share classes (GOOG/GOOGL, FOX/FOXA) each get the company-wide count. That double-weights
  the company (each class is still capped at 5%) and understates each class's TO.
- Weighted-average counts lag by up to a quarter.
- SIC codes are today's, not point-in-time.
- Turnover uses Alpaca SIP volume, including off-exchange prints. The paper used CRSP volume,
  and Nasdaq double-counting before 2004 doesn't apply here.
- About 9% of eligible names have no usable count and are excluded each month.
- VIXCLS is the 4:15 pm VIX close. It's known before the next open, so a decision at the
  4:00 close is a small timing liberty, and fills are at the next open anyway.
- The PRE_DEV SPY uses Yahoo total return; the cash leg is DTB3 T-bills.
> **Benchmark note (2026-10-31):** SPY benchmark figures in rows and sections below that
> predate 2026-10-31 use Alpaca's adjusted SPY, which misses two DEV dividends: they are
> understated by ~15 bp/yr (see Long price history → cross-validation). New runs patch it.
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
Abnormal returns are 0 after a delisting (no bankruptcy haircut), and CARs assume 10 bps, which is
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

### B1 pre-2016 robustness gate (2026-10-31, rule pre-committed in ISSUES.md)

B1 `spy_voltarget` over PRE_DEV 1993-03 → 2015-12, with cash in `longhist` CASH (T-bills),
vs SPY buy-and-hold:

| Slippage | CAGR | Sharpe | Max DD | Turnover/yr | SPY CAGR | SPY Sharpe | SPY Max DD |
|---|---|---|---|---|---|---|---|
| 5 bps | 8.0% | **0.63** | **−44.9%** | 2.5× | 8.9% | 0.55 | −55.2% |
| 10 bps | 7.9% | **0.62** | **−45.3%** | 2.5× | 8.9% | 0.55 | −55.2% |

**✅ PASS:** Sharpe is higher and drawdown smaller at both cost levels. This is consistent
with DEV: about 1 point/yr less CAGR in exchange for better risk-adjusted returns. Note
that B1 still fell about 45% across 2000–02 and 2008. Vol targeting cushions slow bear
markets but doesn't prevent them. (Faber's 10-month SMA cut 2008 to −10% in the sanity
run, which is a different trade-off.)


> Our own experiments. Before re-running one, check here. Every row assumes 5 bps
> slippage, $100k starting capital, and Alpaca SIP daily bars adjusted for splits and
> dividends.

| Date run | Strategy | Universe | Period | CAGR | Sharpe | Max DD | vs SPY B&H (14.7% CAGR, 0.88 Sharpe, −33.8% DD) |
|---|---|---|---|---|---|---|---|
| 2026-10-31 | `trend_sma` (200d) | SPY | 2016-01 → 2026-10 | 9.7% | 0.84 | −22.1% | ❌ Lower return and slightly lower Sharpe. Smaller drawdown |
| 2026-10-31 | `trend_sma` (200d) | SPY, QQQ, IWM, EFA, TLT, GLD (1/6 each) | 2016-01 → 2026-10 | 7.4% | 0.90 | −13.1% | ≈ Sharpe edge of 0.02, which is noise. Less than half SPY's return. Drawdown about ⅓ of SPY's |

| 2026-10-31 | `momentum_12_1` top 50, monthly, equal weight (**pipeline smoke test**, not a candidate) | Monthly top-500 liquid US stocks, survivorship-aware | DEV 2017-01-31 → 2022-12 | 18.7% | 0.68 | −42.6% | ≈ vs SPY's 11.0% CAGR, 0.63 Sharpe, −33.8% DD over the same window. Higher return, but the Sharpe edge is noise: it's almost all 2020 (+72% vs +19%). It lagged badly in 2017 (+6% vs +19%). Beta 1.17, volatility 33%, turnover 7.3×/yr. PSR 0.95, DSR 0.95 with 3 registry trials |

**PRE_DEV sanity runs (2026-10-31, `scripts/longhist_checks.py sanity --log`, logged as
`robustness_predev`, 3 trials).** These check the long-history data; none is a candidate.
SPY uses Yahoo total return with 5 bps slippage. The common window is 1993-11-11 →
2015-12-31 (after both warm-ups). Sharpe uses rf = 0 (house convention); T-bills averaged
2.7%/yr over the window.

| Strategy | CAGR | Sharpe | Max DD | DD 2000–02 | DD 2007–09 | 2000 / 2001 / 2002 | 2008 |
|---|---|---|---|---|---|---|---|
| SPY buy & hold | 8.9% | 0.54 | −55.2% | −47.5% | −55.2% | −9.7% / −11.8% / −21.6% | −36.8% |
| Faber 10-month SMA: SPY, else 3-month T-bill (monthly) | 10.1% | 0.81 | −20.2% | −11.4% | −9.9% | +0.4% / +3.6% / −4.3% | +1.5% |
| `trend_sma` 200d: SPY, else 0% cash (daily, reference engine) | 6.8% | 0.59 | −28.6% | −23.0% | −22.8% | −15.6% / 0.0% / −6.2% | −4.1% |

SPY B&H over the full PRE_DEV window (from 1993-01-29): 8.9% CAGR, Sharpe 0.55, −55.2% DD.
Excess-of-T-bill Sharpe: SPY 0.40, Faber 0.60 (49 trades, 2.2×/yr turnover). These match the
literature (Faber 2007: about the same return with about a third of the drawdown), so the
data behave. They also show why DEV alone can mislead. The daily 200d filter, which lost to
SPY over 2016–2026, cut the 2000–02 and 2008 drawdowns by more than half. It still trailed
SPY's CAGR by 2.1 pp/yr because of whipsaws and 0% cash. The monthly version with T-bill cash
beat SPY on both CAGR and Sharpe in this window. That is **not** evidence for adopting it:
this was one pre-specified check, and 1993–2015 contains two of the largest bear markets on
record, which flatters any trend filter.

The smoke test is logged three times in `research/trials.csv`. Row 1 ran on data before
adjustment repairs (Sharpe 0.66). Row 2 was the fixed data (0.68). Row 3 was the fixed
"auto" start date (0.68). They count as three trials.

### E1 LightGBM ranker vs equal-weight composite (EXPLORATION, DEV only, run 2026-10-31)

Pre-registration: `research/prereg/explore_e1_lgbm.md`, committed before any model was trained.
Code: `ml/features.py`, `ml/ranker.py`, `strategies/ml.py`; runner `scripts/run_e1_lgbm.py`.
**Exploration track: not deployable whatever the result.**

**Setup:** the same top-500 PIT universe and delisting haircut as A1–A3. 25 month-end features: 16
fundamental (5 `stock_inputs` signals, plus ROA, CFO/assets, leverage, asset growth, revenue growth,
B/M, E/P, S/P, CFO/P, R&D/mcap, log mcap) and 9 price (vol-scaled 12-1, 6-1, 52w-high, 1-month return,
60d vol, 252d beta, 60d idio vol, MAX, log dollar volume), as per-era winsorized percentile ranks.
Target = per-era rank of the next month's return. LightGBM (500 trees, lr 0.01, depth 5, fixed), 5 seeds
× 3 training windows (expanding / 24 / 12 eras), 50% neutralization of the top-5 riskiest features
(computed on training eras only). Annual retrain at each December, 2017–2021, with purge plus a 1-month
embargo (the first model trains on 2016-03 → 2017-10, about 10k rows; the last on about 34k rows). Baseline
= equal-weight composite of the same 25 features, with signs fixed in advance. Both portfolios: top-50
long-only, buffer 50/100, 10% cap, a fresh start at 2017-12-29, evaluated 2017-12-29 → 2022-12-30.

**Per-era Spearman IC, 60 test eras (Dec 2017 → Nov 2022):**

| Score | Mean IC | Std | t-stat | Hit rate |
|---|---|---|---|---|
| `lgbm_ranker` (neutralized, traded) | −0.0005 | 0.143 | −0.03 | 53% |
| ensemble before neutralization (diagnostic) | −0.0099 | 0.166 | −0.46 | 47% |
| `ml_feature_composite` | +0.0311 | 0.203 | +1.19 | 50% |
| model − composite (paired) | −0.0317 | 0.306 | **−0.80** | 50% |

| IC by year (mean) | Dec 2017 (1 era) | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|
| model | +0.185 | −0.003 | +0.021 | +0.010 | −0.036 | −0.012 |
| composite | −0.092 | +0.007 | −0.022 | −0.109 | +0.144 | +0.156 |

**Portfolios vs SPY (same window, SPY: 9.1% CAGR, Sharpe 0.52, max DD −33.8%):**

| Trial | Cost | CAGR | Sharpe | Vol | Max DD | Beta | Alpha | Turnover/yr | PSR | PSR excess vs SPY | DSR (N=46, all rows) | DSR (N=6, E1 rows) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `lgbm_ranker` | 5 bps | 5.6% | 0.33 | 28.9% | −45.0% | 1.23 | −3.9% | 8.5 | 0.77 | 0.41 | 0.00 | 0.73 |
| `lgbm_ranker` | 10 bps | 5.1% | 0.32 | 28.9% | −45.1% | 1.23 | −4.3% | 8.5 | 0.76 | 0.39 | 0.00 | 0.72 |
| `lgbm_ranker` | 20 bps | 4.3% | 0.29 | 28.9% | −45.4% | 1.23 | −5.0% | 8.5 | 0.74 | 0.34 | 0.00 | 0.70 |
| `ml_feature_composite` | 5 bps | 6.2% | 0.40 | 19.7% | −37.1% | 0.85 | −1.4% | 4.9 | 0.81 | 0.21 | 0.00 | 0.78 |
| `ml_feature_composite` | 10 bps | 5.9% | 0.39 | 19.7% | −37.1% | 0.85 | −1.7% | 4.9 | 0.81 | 0.19 | 0.00 | 0.77 |
| `ml_feature_composite` | 20 bps | 5.4% | 0.37 | 19.7% | −37.1% | 0.85 | −2.1% | 4.9 | 0.79 | 0.16 | 0.00 | 0.75 |

Per-year return at 5 bps (strategy / SPY), model then composite: 2018 −7.4 / −5.3 and −1.7; 2019 +38.7 /
+31.1 and +15.8; 2020 +32.4 / +18.5 and +2.1; 2021 +10.0 / +28.6 and +26.0; 2022 −29.9 / −18.2 and −8.0.
The house DSR (N = all 46 rows) is 0.00 for everything. The registry's Sharpe variance is dominated by
the intraday failures (annual Sharpe −6 to +0.8), so the expected-max benchmark SR₀ is about 4.3 annualized.
The E1-only DSR is shown for context only.

**Feature importance** (mean normalized gain over 75 models): insider 0.115, beta_252d 0.066, high_52w
0.062, ret_1m 0.053, mom_12_1_vs 0.049, revenue_growth 0.046, earnings_yield 0.044, mom_6_1 0.042,
book_to_market 0.040, … log_dollar_volume 0.019 lowest. Insider importance rises from 0.06 (2018) to
0.15 (2022). The insider feature is mostly zeros, so the gain probably comes from splitting off rare
buyers. Features neutralized as "riskiest" changed every year: value/yield features (E/P, CFO/P, B/M)
appeared in all 5 years, beta in 3.

**Verdict (pre-registered rule): ❌ the model does NOT beat the composite.** The paired IC t-stat is
−0.80 (needs ≥ +2.0), and its 10 bps Sharpe of 0.32 is below the composite's 0.39. Neither beats SPY:
both Sharpes are below SPY's 0.52, both alphas are negative, and PSR excess is 0.16–0.41. The model's
portfolio is a high-beta (1.23), high-turnover (8.5×) tilt that won 2019–20 and lost 2021–22. Its IC is
about 0 every year, so the return pattern is mostly market beta plus a growth/momentum tilt, not
selection skill. This matches the prior (RESEARCH.md → Stock-selection signals): on large caps,
gradient boosting over rank composites adds little or nothing net of costs. The composite's +0.03 IC is
also insignificant and came from 2021–22 (value rebound) after a −0.11 2020.

**Limitations:** short history (Alpaca bars from 2016-01, so 12-month features are NaN in the first
model's training and the 2018 model saw only about 20 eras); 60 test eras (IC standard error about
0.02–0.03); one fixed hyperparameter set (by design); SIC and the exchange/common-stock status are
today's; market cap uses the latest filed share count × raw close (a split between the filing and
the date distorts it briefly); SUE keyed to the 10-Q date, not the 8-K. **No follow-up variant is
planned on DEV.** A different ML idea would be a new pre-registered trial.

**Compute:** 75 LightGBM fits (5 retrains × 15) in 257 s on this Mac (4 threads); the whole
run took 289 s. macOS needs `brew install libomp` for LightGBM.

### Strategy library, pre-registered trials A1–C1 (DEV only, run 2026-10-31)

Six trials were fixed before any result was seen: A1 `quality_core`, A2 `quality_plus`, A3
`quality_plus_mom`, B1 `spy_voltarget`, B2 `spy_trend_vol`, C1 `best_A_voltarget`. Code:
`strategies/library.py`, inputs `data/stock_inputs.py`, runner `scripts/run_strategy_library.py`.

**Setup (A, C):** point-in-time monthly top-500 universe, monthly decisions, long-only, 50 names
equal weight, buffer (enter in the top 50, exit only outside the top 100), 10% cap, 5 bps.
Composite = mean of percentile ranks (winsorized 1/99 per date), ≥ 2 signals. Fundamentals by
filing date + 1 day. Financials (SIC 6000–6999, today's SIC) get no GP/accruals, so A1 holds
almost no financials. SUE uses quarterly net income keyed to the 10-Q/10-K filing date, not the
8-K date (that would need each company's filing index). **Delisting haircut:** −30% on the exit
when a held name stops trading with a last raw close < $5, a "Q" ticker, or a known bankruptcy
(9 instruments in DEV: AKS, FTR, GPOR, JCP, OAS, OCGN(old), QEP, VAL, WLL(2020)). Other delistings
exit at the last close. **B:** SPY with the rest in BIL, σ_target = **16% fixed up front**
(not estimated from DEV), exposure traded only when it moves > 0.10. **C1** = the best A by DEV
Sharpe (a selection step): A3 at 0.590 vs A1 at 0.590 and A2 at 0.580, a coin flip. It is scaled
by the B1 rule on the sleeve's own 20-day vol.

| Trial | Window | CAGR | Sharpe | Vol | Max DD | Beta | Alpha | Turnover/yr | Costs ($100k) | SPY same window (CAGR / Sharpe / DD) | PSR | PSR excess vs SPY | DSR, N=16 all rows | DSR, family N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 `quality_core` | 2016-03-31 → 2022-12 | 11.2% | 0.59 | 22.1% | −38.8% | 1.09 | −0.8% | 2.0 | 1,160 | 11.6% / 0.68 / −33.8% | 0.93 | 0.53 | 0.86 | 0.92 (A, N=5) |
| A2 `quality_plus` | 2016-03-31 → 2022-12 | 10.1% | 0.58 | 20.0% | −36.9% | 1.00 | −1.1% | 4.8 | 2,343 | 11.6% / 0.68 / −33.8% | 0.93 | 0.35 | 0.86 | 0.92 |
| A3 `quality_plus_mom` | 2016-03-31 → 2022-12 | 10.4% | 0.59 | 20.2% | −34.3% | 0.97 | −0.5% | 4.4 | 2,087 | 11.6% / 0.68 / −33.8% | 0.93 | 0.40 | 0.86 | 0.92 |
| B1 `spy_voltarget` | 2016-02-02 → 2022-12 | 10.2% | **0.80** | 13.3% | −19.9% | 0.67 | +1.6% | 2.7 | 1,490 | 12.4% / 0.72 / −33.8% | 0.98 | 0.17 | 0.949 | 0.97 (B, N=4) |
| B2 `spy_trend_vol` | 2016-12-30 → 2022-12 | 6.9% | 0.70 | 10.4% | −14.8% | 0.35 | +2.9% | 5.3 | 2,093 | 11.1% / 0.64 / −33.8% | 0.95 | 0.20 | 0.90 | 0.94 |
| C1 `best_A_voltarget` (A3) | 2016-03-31 → 2022-12 | 6.9% | 0.53 | 14.8% | −20.1% | 0.65 | −0.4% | 7.1 | 3,157 | 11.6% / 0.68 / −33.8% | 0.91 | 0.12 | 0.83 | 0.90 |
| *stress* B1 @ 10 bps | | 10.0% | 0.79 | | −20.0% | | | | 2,964 | 12.4% / 0.72 | 0.98 | 0.16 | 0.95 | |
| *stress* B1 @ 20 bps | | 9.7% | 0.76 | | −20.1% | | | | 5,864 | 12.4% / 0.72 | 0.98 | 0.14 | 0.94 | |
| *stress* B2 @ 10 bps | | 6.7% | 0.67 | | −15.1% | | | | 4,149 | 11.1% / 0.64 | 0.95 | 0.19 | 0.89 | |
| *stress* B2 @ 20 bps | | 6.1% | 0.62 | | −15.6% | | | | 8,151 | 11.1% / 0.64 | 0.93 | 0.17 | 0.87 | |

Per-year return, strategy / SPY:

| Trial | 2016 (partial) | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| A1 | +4.2 / +11.1 | +23.8 / +21.7 | +4.2 / −5.0 | +31.1 / +31.1 | +22.1 / +18.5 | +24.2 / +28.6 | −23.6 / −18.2 |
| A2 | +7.9 / +11.1 | +19.7 / +21.7 | −3.9 / −5.0 | +22.1 / +31.1 | +10.0 / +18.5 | +30.9 / +28.6 | −12.5 / −18.2 |
| A3 | +7.9 / +11.1 | +16.2 / +21.7 | −5.0 / −5.0 | +19.0 / +31.1 | +18.4 / +18.5 | +26.7 / +28.6 | −8.5 / −18.2 |
| B1 | +16.5 / +18.6 | +21.7 / +21.7 | −6.5 / −5.0 | +25.7 / +31.1 | +10.1 / +18.5 | +26.3 / +28.6 | −15.7 / −18.2 |
| B2 | — | +19.7 / +20.9 | −4.6 / −5.0 | +12.7 / +31.1 | +9.9 / +18.5 | +22.6 / +28.6 | −13.8 / −18.2 |
| C1 | +5.0 / +11.1 | +16.3 / +21.7 | −6.1 / −5.0 | +14.9 / +31.1 | +8.8 / +18.5 | +21.7 / +28.6 | −9.8 / −18.2 |

Sub-periods, top 2 by Sharpe (CAGR / Sharpe / max DD vs SPY's): **B1** 2017–19 12.5% / 1.10 /
−17.0% vs 14.7% / 1.14 / −19.3%; 2020–22 5.1% / 0.40 / −19.9% vs 7.3% / 0.41 / −33.8%. **B2**
2017–19 8.8% / 0.92 / −14.5%; 2020–22 4.8% / 0.48 / −14.8%. In both halves B1's Sharpe is about
equal to SPY's. Its whole-period edge comes from cutting the 2020 and 2022 drawdowns.

**Registry:** 16 rows. 3 smoke rows, 6 trials, 3 bug-fix reruns (B1, B2, C1 after the BIL repair
below, with identical results), and 4 stress rows. The DSR with N = all rows is deliberately
conservative. Note that DSR tests "Sharpe > the best of N unskilled trials", **not "beats SPY"**.

**Bugs found and fixed before or during the runs (inputs only; the engine is unchanged):**
1. Net issuance: when the post-split share count was dated a few days *before* the price
   ex-date, GOOGL's 2022 20:1 split read as a 20× issuance. Now the split candidate that best
   explains the share change is chosen from the exact and ±30-day windows, never past the
   decision date.
2. XBRL unit errors in share counts (EIX, PSA, AJG ~10⁶×; WTW, RMD ~10³×). |log change| > ln 10 is
   now dropped.
3. **BIL:** Alpaca's `adjustment=all` bars leave BIL's 1-for-2 reverse split (2017-11-30)
   unadjusted, a +100% day. `repair_unadjusted_splits()` fixes it. It didn't affect results: every
   BIL-using sleeve was 100% SPY that day, since 2017 vol was about 7%.
4. Six delisted names had no CIK (CBS, VIAC, VIAB, DISCK, LBRDK, pre-merger RTX). They were
   mapped by hand and verified against EDGAR entity names. 23 instruments remain unmapped
   (mostly foreign filers, SPAC remnants, and failed banks).

**Takeaway (honest):**
- **None of the six beats SPY with statistical confidence.** PSR of excess-over-SPY returns is
  0.12–0.53 everywhere.
- The quality composites (A1–A3) had a *lower* Sharpe than SPY (0.58–0.59 vs 0.68) and slightly
  negative alpha. Adding insider, SUE, 52-week-high, and momentum signals didn't help (A1 ≈ A3),
  consistent with the "≈ 4–20 bps/month after decay" prior above. A1 did beat SPY in 2017–19
  (Sharpe 1.26 vs 1.14), then lost it in 2020–22. That is one regime, not evidence.
- B1 (SPY vol targeting at 16%) is the only result consistent with the literature: Sharpe +0.07
  over SPY, max drawdown −20% vs −34%, about 2 points/yr less CAGR. It survives 20 bps
  (Sharpe 0.76 > 0.72). Its DSR is 0.949 with N = 16, just under the 0.95 bar.
- B2's extra trend filter cut the drawdown further but gave up too much in 2019–2020, and at
  20 bps its Sharpe drops to SPY's.
- C1: vol-scaling the stock sleeve cut the drawdown but also the Sharpe (0.53). It kept only
  +8.8% of A3's +18.4% in 2020 by de-risking after the crash.
- **Final candidate (DEV evidence only): B1 alone, 100% weight.** See ISSUES.md for the reasoning.
  It doesn't beat SPY's CAGR. The goal it addresses is risk-adjusted. Read the holdout result as
  roughly a coin flip on "Sharpe above SPY's".

**Takeaways:** a plain trend filter cuts losses in crashes but gives up a lot of return
in a strong bull decade. Its whipsaws (selling, then rebuying higher) cost more than the
crashes it dodged. It's a risk reducer, not a market beater, on its own. Next we'll test
it as a *timing filter on top of* stock selection (S1), not as a standalone strategy.

### Validation toolkit on the round-1 registry (run 2026-10-31)

Tools: `backtest/validation.py`, runner `scripts/validation_round1.py`. DEV only; nothing touches the
holdout. To get daily return series, A1–A3, B1, B2 and C1 were **re-run once with identical specs**
(same code path, Sharpe reproduced to 4 decimals) and logged as `kind="rerun"`. Re-runs of an
identical spec are not new trials, so `trial_stats()` excludes them from N (ISSUES.md Decisions).
Registry after the re-runs: **N = 64 trials** (70 rows − 6 reruns), per-period Sharpe variance 4.6e-3 from the 23 daily-return strategy rows.

**1. Hansen SPA / White Reality Check vs SPY** (stationary bootstrap, B = 5,000, Politis-White
block length, common window 2016-12-30 → 2022-12-30, 1,510 days):

| Set | Mode | Best | p(SPA_c) | p(SPA) lower / upper | p(RC) |
|---|---|---|---|---|---|
| B family (B1, B2) | excess (r − SPY) | B1 | **1.000** | 1.000 / 1.000 | 0.93 |
| B family | vol-matched (r·σ_SPY/σ_r − SPY) | B1 | **0.47** | 0.47 / 0.47 | 0.47 |
| Round 1 (6 trials) | excess | A1 | 0.77 | 0.54 / 0.77 | 0.75 |
| Round 1 | vol-matched | B1 | 0.82 | 0.70 / 0.82 | 0.79 |

Excess-over-SPY means are negative for B1 (−3.0%/yr) and B2 (−5.2%/yr), so there is nothing to
test (p = 1). Vol-matched (the Sharpe-equivalent comparison), B1's edge is +0.8%/yr, t ≈ 0.4:
**no evidence any round-1 trial beats SPY**, consistent with PSR(excess) 0.12–0.53.

**2. PBO (CSCV, 16 blocks, 12,870 splits, 6 round-1 configs):** on raw Sharpe **PBO = 0.80**
(degradation slope −0.83: the in-sample Sharpe winner — usually B1/B2 — tends to rank below the OOS
median of this tiny set), on excess-over-SPY Sharpe PBO = 0.29 but P(OOS excess Sharpe < 0) = 0.66.
With N = 6 heterogeneous configs PBO is coarse; read it as "selection among round-1 trials adds no
reliable information", not as a precise probability.

**3. Haircut Sharpe** (N = 64; Harvey-Liu with the other trials' own p-values; excess version
padded, so Holm = Bonferroni):

| Trial | DEV Sharpe | Carver ×0.75 | HL Bonferroni / Holm / BHY | Excess Sharpe vs SPY | HL excess (Bonf.) | DSR (rule) | DSR, round-1 variance* | PSR excess |
|---|---|---|---|---|---|---|---|---|
| A1 | 0.59 | 0.44 | 0.00 / 0.00 / 0.07 | +0.03 | 0.00 | 0.00 | 0.82 | 0.53 |
| A2 | 0.58 | 0.44 | 0.00 / 0.00 / 0.06 | −0.15 | — | 0.00 | 0.81 | 0.35 |
| A3 | 0.59 | 0.44 | 0.00 / 0.00 / 0.07 | −0.10 | — | 0.00 | 0.82 | 0.40 |
| B1 | 0.80 | **0.60** | 0.00 / 0.00 / 0.30 | −0.36 | — | 0.00 | 0.93 | 0.17 |
| B2 | 0.70 | 0.52 | 0.00 / 0.00 / 0.15 | −0.35 | — | 0.00 | 0.87 | 0.20 |
| C1 | 0.53 | 0.40 | 0.00 / 0.00 / 0.01 | −0.46 | — | 0.00 | 0.78 | 0.12 |

\* Context only: N = 64 but the Sharpe variance of the 6 round-1 trials alone. Under the registry
rule the variance is dominated by the intraday rows (Sharpes −2.6 … +0.2), which pushes the
expected-max Sharpe far above any round-1 result, so **DSR = 0.00 for every round-1 trial**. B1's
earlier "DSR 0.949 at N = 16" predates the intraday merge and no longer holds. Harvey-Liu on
absolute Sharpe (rf = 0) is also near-total: 6.8 years of DEV give t ≈ 2.1 for B1, which doesn't
survive 64 tests. (Long-only absolute Sharpes mostly measure the equity premium; the excess column
is the honest one, and it is ≤ 0.)

**4. Carver speed limit at 10 bps** (cost in Sharpe units vs ⅓ × 0.75 × pre-cost Sharpe):

| Trial | Turnover/yr | Absolute: cost / limit | Pass | Excess basis: cost / limit | Pass |
|---|---|---|---|---|---|
| B1 | 2.7 | 0.020 / 0.201 | ✅ | 0.034 / −0.087 | ❌ (no pre-cost excess edge) |
| B2 | 5.3 | 0.052 / 0.181 | ✅ | 0.036 / −0.083 | ❌ |
| A1 / A2 / A3 | 2.0 / 4.8 / 4.4 | 0.009–0.024 / ~0.15 | ✅ | 0.023–0.064 / ≤ 0.011 | ❌ |
| C1 | 7.1 | 0.048 / 0.138 | ✅ | 0.066 / −0.106 | ❌ |

B1 and B2 are cheap to run (cost ≈ 0.02–0.05 Sharpe/yr); they fail the excess basis only because
their pre-cost excess Sharpe vs SPY is already negative.

**5. Monthly cross-sectional IC (Spearman, top-500 PIT universe, entry at next open, DEV, 69–80
months):**

| Signal | IC lag 1 | t | hit rate | IC lag 3 | IC lag 6 | Comment |
|---|---|---|---|---|---|---|
| A1 composite | +0.015 | 1.40 | 55% | +0.025 (t 2.4) | +0.023 (t 2.2) | slow; peaks at 3–4 months |
| A2 composite | +0.020 | 1.54 | 54% | +0.028 (t 2.3) | +0.014 | |
| A3 composite | +0.023 | 1.34 | 58% | +0.026 (t 1.7) | +0.012 | |
| gross_profitability | +0.009 | 0.71 | 54% | +0.019 | +0.018 | |
| accruals | +0.003 | 0.26 | 50% | +0.002 | −0.004 | ≈ 0 |
| net_issuance | +0.024 | 1.45 | 55% | +0.031 (t 1.9) | +0.038 (t 2.5) | best, slow |
| insider | −0.002 | −0.27 | 55% | −0.001 | −0.005 | ≈ 0 |
| sue | +0.004 | 0.46 | 55% | +0.012 | −0.002 | ≈ 0 |
| high_52w | +0.030 | 1.03 | 59% | +0.029 | +0.006 | volatile (std 0.24) |
| momentum (vol-scaled 12-1) | +0.013 | 0.50 | 50% | +0.010 | +0.003 | |

No signal reaches the lag-1 bar (t ≥ 2). By year the composites' IC is driven by 2017, 2018 and
2021, and is negative in 2016 and 2019. Net issuance and the A1 composite have a slow, persistent IC
(t ≈ 2–2.5 at lags 3–6), so a quarterly-horizon quality/issuance signal is the only stock-selection
lead worth a *new* pre-registration (multiple lags were looked at here: treat it as exploration).
Diagnostics on already-counted definitions; not logged as trials.

**Verdict:** the new gates confirm the round-1 conclusion. Nothing beats SPY on excess return after
the search (SPA p ≥ 0.47). B1 remains a risk-reduction sleeve (cheap, speed-limit pass on the absolute
basis, Carver-haircut Sharpe 0.60 < SPY's 0.72) whose pre-committed holdout rule stays as written.

### Pre-2016 signal check (OSAP/French), round 1 (run 2026-10-31)

**Pre-registered** in [`research/prereg/round1_osap_check.md`](research/prereg/round1_osap_check.md)
(committed before any return was downloaded). Code: `backtest/academic.py`, `scripts/osap_check.py`.
Data: Open Source Asset Pricing release 2026.10 (Chen-Zimmermann, CRSP-based, CC-BY-4.0),
`PredictorAltPorts_QuintilesVW` (top quintile, value-weighted, original paper's breakpoints and
filters; all-stock breakpoints for these signals), plus Ken French VW portfolios. **Metric:**
long leg minus French market (Mkt-RF + RF), monthly, **gross of costs**. Window 1990-01 → 2015-12,
**post-publication months only** (January after the publication year). Pass = annualized excess
≥ 0 and t ≥ 1.0 and long-leg Sharpe ≥ market's; fewer than 36 months = INCONCLUSIVE. Every series
is clipped at 2022-12 on load (holdout untouched). 17 registry rows, `kind=robustness_osap`
(10 academic checks, 7 DEV legs). OSAP has **no insider predictor**, so insider buying is untested.

| Our signal → OSAP predictor (pub.) | Post-pub window | Ann. excess vs mkt (t) | Sharpe leg / mkt | Max DD leg / mkt | Verdict | 1990s / 2000s / 2010–15 (post-pub months) | Post-2005 | Secondary: post-original-sample | Full 1990–2015 (descriptive) |
|---|---|---|---|---|---|---|---|---|---|
| gross profitability → GP (2013) | 2014–15, 24 mo | +3.2% (1.03) | 0.83 / 0.56 | −8% / −9% | **INCONCLUSIVE** | — / — / +3.2% | +3.2% (1.03) | 2011–15: +1.8% (0.98), FAIL | +2.5% (2.10) |
| accruals → Accruals, Sloan (1996) | 1997–2015, 228 | −0.1% (−0.06) | 0.33 / 0.41 | −59% / −50% | **FAIL** | +5.0% / −0.4% / −2.1% | −1.3% (−0.77) | 1992–2015: +0.3% (0.22), FAIL | −0.2% (−0.18) |
| net issuance → ShareIss1Y (2008) | 2009–15, 84 | −0.7% (−0.79) | 1.01 / 1.02 | −14% / −18% | **FAIL** | — / −3.3% (12 mo) / −0.2% | −0.7% (−0.79) | 2004–15: −0.3% (−0.52), FAIL | +1.6% (1.84) |
| SUE → EarningsSurprise (1984) | 1990–2015, 312 | +1.3% (1.59) | 0.58 / 0.49 | −50% / −50% | **PASS** | +1.9% / +1.2% / +0.7% | +0.7% (0.58) | same window, PASS | +1.3% (1.59) |
| 52-week high → High52 (2004) | 2005–15, 132 | −1.1% (−0.64) | 0.44 / 0.47 | −50% / −50% | **FAIL** | — / +0.2% / −2.2% | −1.7% (−0.91) | 2002–15: −0.5% (−0.31), FAIL | +0.4% (0.29) |
| 12-1 momentum → Mom12m (1993) | 1994–2015, 264 | +1.2% (0.52) | 0.43 / 0.48 | −53% / −50% | **FAIL** | +4.8% / +0.8% / −1.9% | −1.9% (−0.77) | 1990–2015: +2.2% (1.13), PASS (Sharpe tie 0.49) | +2.2% (1.13) |
| vol-scaled momentum → ResidualMomentum (2011) | 2012–15, 48 | −1.5% (−0.90) | 1.27 / 1.37 | −9% / −9% | **FAIL** | — / — / −1.5% | −1.5% (−0.90) | 2010–15: −1.3% (−0.85), FAIL | +2.6% (2.39) |
| **COMP-A1** (GP, Accruals, ShareIss1Y legs, EW; post-pub legs only, ≥ 2) | 2009–15, 84 | −0.3% (−0.48) | 1.00 / 1.02 | −17% / −18% | **FAIL** | — / +0.8% / −0.5% | −0.3% (−0.48) | — | fixed legs: +1.3% (2.62) |
| **COMP-A2** (+ EarningsSurprise, High52) | 1997–2015, 228 | +0.5% (0.59) | 0.42 / 0.41 | −52% / −50% | **FAIL** (t < 1) | +3.4% / +0.3% / −0.6% | −0.4% (−0.39) | — | fixed legs: +1.1% (2.26) |
| COMP-A3 (+ ResidualMomentum), secondary | 1997–2015, 228 | +0.5% (0.56) | 0.42 / 0.41 | −52% / −50% | FAIL | +3.4% / +0.3% / −0.7% | −0.4% (−0.43) | — | fixed legs: +1.4% (2.65) |

Robustness rows (don't change verdicts), post-publication windows: OSAP **VW deciles** agree on
every verdict except SUE, which drops to +0.5% (t 0.45, FAIL), and momentum, whose top decile is
+3.7% (t 1.05) but Sharpe 0.43 < 0.48. **Ken French:** low accruals (`Lo 20`) +1.4% (t 0.95),
Sharpe 0.42 vs 0.41, FAIL by a hair; net repurchasers (`< 0`) −0.3%; high operating profitability
(`Hi 20`, related to GP) +0.6% (2014–15) and +0.5% (t 0.37) over 2011–15; momentum winners
(`Hi PRIOR`, top decile) **+4.1% (t 1.50), Sharpe 0.54 vs 0.48, PASS**.

**DEV sanity (2016-01 → 2022-12): do our pipeline's signals look like the academic ones?** Ours =
equal-weight top quintile of our top-500 universe at each month-end, held one month, gross, with the
30% delisting haircut (insider: names with ≥ 1 insider buyer, since the count is mostly 0; this
deviates from the prereg's "top quintile"). "Excess corr" = corr(ours − SPY, academic − Mkt), the
pre-registered measure (≥ 0.3 = agrees). Raw-return correlations are 0.77–0.97 everywhere (both
are mostly market). The last column replaces SPY with the equal-weight universe average (which
itself trailed SPY by 0.6%/yr), to strip out our EW-vs-VW size tilt.

| Signal (ours) | Ours vs SPY, ann. | OSAP leg vs mkt, ann. | Excess corr vs OSAP | vs French | Excess corr vs OSAP, EW-universe benchmark |
|---|---|---|---|---|---|
| gross profitability | +0.4% | +0.4% (French OP Hi 20: +2.8%) | **0.16** ⚠️ | −0.08 | 0.37 |
| accruals | +6.6% (t 0.99) | −0.2% (French Lo 20: +2.7%) | 0.30 | −0.07 | 0.36 |
| net issuance | +0.6% | +1.2% (French < 0: +1.2%) | 0.52 | 0.30 | 0.72 |
| SUE | −0.9% | +1.0% | **0.17** ⚠️ | — | 0.32 |
| 52-week high | +0.6% | −2.3% | 0.62 | — | 0.69 |
| vol-scaled momentum vs Mom12m / ResidualMomentum | +5.2% (t 0.83) | −1.6% / +0.2% (French Hi PRIOR: +0.7%) | 0.45 / 0.38 | 0.45 | 0.51 / 0.47 |
| insider (no academic match) | +3.9% | — | — | — | — |

**Takeaways (honest):**
- **Only SUE passes post-publication** (+1.3%/yr, t 1.6, 1990–2015), and it isn't robust: the
  decile version fails and it fades to +0.7% after 2005. Accruals, net issuance, 52-week high and
  both momentum versions **fail** after publication. GP is inconclusive (24 months).
- **Every signal's edge is concentrated in the 1990s and gone by 2006–2015** (post-2005: all
  between −1.9% and +3.2%, none with t > 1.1). This is the McLean-Pontiff decay, and it matches
  our DEV finding that A1–A3 didn't beat SPY: the composites are not unlucky in a short window,
  their long legs simply haven't beaten a VW market for about 15 years.
- **The composites fail.** COMP-A1 is −0.3%/yr (2009–15) and COMP-A2 +0.5% (t 0.6, 1997–2015).
  The fixed-membership versions do have t ≈ 2.3–2.7 over 1990–2015, but that window is mostly
  in-sample for the original papers, and post-2005 it's ≈ 0 for all three.
- **Sanity:** net issuance, 52-week high and momentum behave like the academic versions
  (excess corr 0.45–0.62). **GP (0.16) and SUE (0.17) don't**, and accruals only borderline
  (0.30, and −0.07 vs French's). Using the EW universe as benchmark raises all of them to
  0.32–0.72, so part of the gap is our EW size tilt, but GP and SUE need an implementation check
  before anything is concluded from their DEV numbers (GP covers only ~57% of names; our SUE
  uses the late 10-Q filing date and NI instead of EPS). Our accruals and momentum legs did far
  better than the academic ones in DEV (+6.6%, +5.2%), with t < 1: noise, not evidence.
- **Round 2 implication:** the long-only "top quintile of a cross-sectional anomaly" approach
  has had no detectable large-cap edge since ~2005, so tweaking the composite is unlikely to
  produce a holdout winner. Keep B1 as the round-1 candidate. If stock selection is revisited,
  it needs a new hypothesis (e.g. a hedged or factor-timing design, or a signal with a post-2005
  out-of-sample record), not a re-weighting of these.

Sources: [Open Source Asset Pricing](https://www.openassetpricing.com/) (Chen & Zimmermann,
"Open Source Cross-Sectional Asset Pricing", *Critical Finance Review* 2022; data release 2026.10 on
[Hugging Face](https://huggingface.co/datasets/OpenSourceAP/CrossSection), CC-BY-4.0) ·
[Ken French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)

### Intraday (S3) — pre-registered trials, 2026-10-31

**Setup:** Alpaca SIP 1-minute bars (`adjustment=all`), regular session from the exchange
calendar (390 bars, or 210 on the 13 half-days), DEV window 2016-02-03 → 2022-12-30 (after
a 21-session warm-up), 1,741 sessions. `backtest/intraday.py`: a decision at clock time T
uses only bars that closed by T and **fills at the open of the bar starting at T**. MOC exits
fill at the 15:59 bar's close (12:59 on half-days). Costs: 2 bps per side, plus 1 bp extra on
MOC fills (so 5 bps per round trip), no leverage (|exposure| ≤ 1), flat every night,
fractional shares. SPY buy-and-hold over the same window: **12.5% CAGR, Sharpe 0.71,
max DD −33.8%**. The specs were fixed before any run (`strategies/intraday.py`,
`scripts/intraday_trials.py`), and nothing was tuned afterwards.

- **I1** `intraday_momentum_gao` (Gao-Han-Li-Zhou 2018): r1 = prior close → 10:00; at
  15:30 (12:30 on half-days) go sign(r1), exit MOC. **I1b** = long-only (r1 > 0 days).
- **I2** `intraday_momentum_gao_filtered`: as I1, but only when |r1| > the median |r1| of
  the prior 20 sessions. **I2b** = long-only.
- **I3** `noise_area_momentum` (Zarattini-Aziz-Barbon 2024): σ(m) = mean |close/open − 1|
  at minute m over the prior 14 sessions; UB/LB = max/min(open, prev close)·(1 ± σ). Checks
  every 30 min from 10:00: long if price > max(UB, VWAP), short if price < min(LB, VWAP);
  exit when price crosses back over VWAP at a check, else MOC. Exposure fixed at 1.0 (the
  paper uses up to 4×). **I3b** = long-only.

| Trial | CAGR | Sharpe | Vol | Max DD | % days | Avg trade net (gross) | Corr SPY | PSR | DSR | Sharpe @4 bps | Sharpe @6 bps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| I1 Gao L/S | −13.5% | −2.60 | 5.5% | −63.3% | 99.7% | −5.7 bp (−0.7) | 0.02 | 0.00 | 0.00 | −4.41 | −6.23 |
| I1b Gao long-only | −8.5% | −2.50 | 3.5% | −46.1% | 54.8% | −6.4 bp (−1.4) | 0.25 | 0.00 | 0.00 | −3.99 | −5.40 |
| I2 Gao filtered L/S | −8.0% | −1.81 | 4.5% | −43.6% | 49.9% | −6.5 bp (−1.5) | 0.03 | 0.00 | 0.00 | −2.88 | −3.92 |
| I2b Gao filtered long-only | −4.5% | −1.59 | 2.9% | −28.2% | 29.4% | −6.2 bp (−1.2) | 0.18 | 0.00 | 0.00 | −2.56 | −3.46 |
| I3 Noise area L/S | −0.6% | −0.05 | 7.4% | −21.0% | 59.6% | −0.2 bp (+4.3) | −0.04 | 0.45 | 0.00 | −1.07 | −2.06 |
| **I3b Noise area long-only** (best) | **+0.8%** | **0.20** | 4.4% | −11.4% | 32.7% | +0.9 bp (+5.4) | 0.31 | 0.70 | 0.00 | −0.69 | −1.54 |
| I3b on **QQQ** (robustness) | +3.1% | 0.57 | 5.8% | −7.9% | 32.2% | +3.5 bp (+8.0) | 0.31 | 0.94 | 0.00 | — | — |

Cost-stress CAGRs (4 / 6 bps per side): I1 −21.8% / −29.3%, I1b −13.4% / −18.1%,
I2 −12.5% / −16.8%, I2b −7.3% / −10.0%, I3 −7.9% / −14.7%, I3b −3.1% / −6.8%.

Per-year returns (%, 2016 → 2022). SPY: +19.5, +21.7, −4.9, +31.1, +18.3, +28.7, −18.2.

| Trial | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| I1 | −13.1 | −14.2 | −13.0 | −12.0 | −5.5 | −19.0 | −16.2 |
| I1b | −5.7 | −9.0 | −11.2 | −6.5 | −1.2 | −15.1 | −9.4 |
| I2 | −7.2 | −6.7 | −10.1 | −4.9 | −2.9 | −11.4 | −11.6 |
| I2b | −3.5 | −4.5 | −7.7 | −2.6 | +0.1 | −9.5 | −3.4 |
| I3 | −11.6 | −10.5 | +12.8 | −7.1 | +1.3 | +3.9 | +9.8 |
| I3b | −2.6 | −4.7 | −0.2 | −2.6 | +0.3 | +7.1 | +8.9 |
| I3b QQQ | −2.4 | +0.2 | +0.3 | +3.7 | +4.5 | +2.9 | +13.2 |

**Trial count and DSR:** 19 registry rows from this campaign (6 DEV + 12 stress + 1
robustness), plus 3 earlier rows, give **N = 22**. *(The agent was told "9 rows on main"
and used N = 31. That was a briefing error: main had only the 3 smoke rows. The correction
doesn't change any verdict.)* The
variance of per-period Sharpe across the registry is 0.0163; it's inflated by the very
negative Gao rows, which makes the deflation harsh. DSR rounds to 0.00 for every row. The
verdict doesn't depend on that choice, though: no SPY trial even reaches **PSR ≥ 0.95**
against a zero Sharpe.

**Sanity checks (no Sharpe > 1.5 to investigate):**
- Gao's gross edge is ≈ 0. The correlation of r1 with the last-half-hour return is 0.05
  over DEV, and it's positive only in 2020 (+0.16) and negative in 2017, 2018, 2021 and
  2022. That's consistent with the documented post-2013 decay of the effect.
- The 15:59 close, our MOC proxy, differs from Alpaca's official daily close by 1.8 bp on
  average (absolute), with no bias (mean −0.01 bp).
- Look-ahead tests use perturbation, and mutation-testing them confirms they catch one-bar
  leaks in price, VWAP, and the bands.

**Honest takeaway:**
- **No intraday strategy passes.** None clears DSR > 0.95, none survives 4 bps per side,
  and none beats SPY risk-adjusted (best: I3b Sharpe 0.20 vs SPY's 0.71, with a 0.8% CAGR).
- Gao last-half-hour momentum loses money in every year: about 5 bps of round-trip cost
  against a gross edge of about 0.
- The noise-area breakout has a real but small gross edge: +4 to +5 bp per trade on SPY and
  +8 bp on QQQ. Our ≥ 5 bp round-trip cost eats it, and so does the lack of the paper's 4×
  leverage, which only multiplies the edge, not the cost ratio.
- The edge is concentrated in 2018 and 2020–2022, the high-volatility years.
- QQQ looks better (Sharpe 0.57, PSR 0.94), but it was a single robustness look chosen
  *after* SPY. It's still below SPY B&H risk-adjusted, and it doesn't qualify as a
  candidate. Testing it as one would be a new trial.
- **Decision: S3 stays research-only.** No paper deployment, and no reason to buy the
  $99/month SIP plan.
- Any future deployment would be **long-only** (the "b" variants) unless Jeff changes the
  no-shorts policy.
- Revisit only with a new pre-registered hypothesis, for example noise-area on a
  higher-volatility instrument, or with cheaper execution evidence.

**Limitations:**
- **IEX vs SIP:** the backtest uses consolidated SIP bars, but the free live feed is
  IEX-only (about 2.5% of volume). Signals such as VWAP, 10:00 prices, and bands would differ
  live unless we pay for SIP. That's moot while nothing passes.
- **MOC realism:** we fill at the 15:59 bar close plus 1 bp, not at the actual closing-auction
  price. A real MOC order must be in by about 15:50 (NYSE cutoff) and gets the auction price.
  The average gap is about 1.8 bp, so it's noise, not bias.
- **Fills:** entries and intraday exits take the next bar's open with fixed bps. There's no
  queue, market-impact, or latency model. That's fine for SPY/QQQ at $100k but optimistic
  for larger size.
- **Shorts:** there's no borrow cost or locate on short legs, which flatters I1, I2 and I3.
- **Exit rule:** I3's exit follows the pre-registration (VWAP cross). The paper's trailing
  stop is max(UB, VWAP), and that variant wasn't tested.
- **Trial budget:** about 6.9 years of daily observations. The deflation is harsh by design.
- **Cost floor:** CLAUDE.md §6 asks for ≥ 5 bps. Our base case is 2 bps per side plus 1 bp
  MOC, which is 5 bps per round trip, and the stress runs go to 12–13 bps per round trip.

### Intraday round 2 (R2I-1 … R2I-5) — exploration trials, 2026-10-31

**Pre-registration:** `research/prereg/round2_intraday.md`, committed (c31761b) before any
code or result. Exploration track: a pass would only allow a confirmation-track
pre-registration. Ideas came from the Phase A review
([Intraday round 2: auction fills and flow effects](#intraday-round-2-auction-fills-overnight-drift-and-flow-effects)).
**Theme:** round 1 failed on edge-vs-cost, so these trials trade only in the
**opening/closing auctions** (no spread) or about once a month.

**Setup:**
- **Window:** 2016-04-01 → 2022-12-30 (DEV), identical for every trial.
- **Auction prices:** the daily SIP bar (`adjustment=all`). Its `open` is the opening print:
  it matches the first minute bar's open within 0.16 bp on SPY and 0.26 bp on QQQ. Its
  `close` is the official closing-auction price, 1.8 bp (abs) from the 15:59 bar, unbiased.
- **Simulator:** `backtest/intraday.run_auction`. Exposure is set at each auction; a change
  of |Δw| costs |Δw| × cost.
- **Costs:** the base is 1 bp per side for auction fills (justified in the prereg), but
  **pass bars are judged at the §6 floor: 2.5 bp per side, a 5 bp round trip**. A second
  stress run uses 5 bp per side. R2I-5 enters with market orders at ≥ 2 bp.
- **Benchmark:** SPY buy-and-hold over the same window: **11.5% CAGR, Sharpe 0.68,
  max DD −33.8%**.

| Trial | Sym | Cost (per side) | CAGR | Sharpe | Vol | Max DD | Time in mkt | Trades | Avg trade net (gross) | Corr SPY | PSR | DSR | Yrs > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R2I-1 overnight hold | SPY | 1 auction | +3.2% | 0.32 | 12.3% | −33.0% | 50% | 1700 | +1.5 bp (+3.5) | 0.68 | 0.79 | 0.00 | 5 |
| | SPY | **2.5 (floor)** | −4.3% | −0.30 | | −36.2% | | | −1.5 bp | | 0.21 | 0.00 | 4 |
| | SPY | 5 | −15.7% | −1.32 | | −68.7% | | | −6.5 bp | | 0.00 | 0.00 | 0 |
| R2I-1 overnight hold | QQQ | 1 auction | +4.5% | 0.39 | 14.0% | −29.0% | 50% | 1700 | +2.2 bp (+4.2) | 0.65 | 0.84 | 0.00 | 5 |
| | QQQ | **2.5 (floor)** | −3.1% | −0.15 | | −34.0% | | | −0.8 bp | | 0.35 | 0.00 | 5 |
| | QQQ | 5 | −14.5% | −1.05 | | −65.4% | | | −5.8 bp | | 0.00 | 0.00 | 0 |
| R2I-2 overnight after late sell-off | SPY | 1 auction | +4.2% | 0.66 | 6.6% | −8.3% | 17% | 584 | +5.0 bp (+7.0) | 0.37 | 0.96 | 0.00 | 7 |
| | SPY | **2.5 (floor)** | +1.6% | 0.27 | | −11.5% | | | +2.0 bp | | 0.76 | 0.00 | 3 |
| | SPY | 5 | −2.8% | −0.39 | | −21.0% | | | −3.0 bp | | 0.16 | 0.00 | 1 |
| R2I-2 overnight after late sell-off | QQQ | 1 auction | +6.4% | 0.77 | 8.4% | −14.7% | 17% | 588 | +7.5 bp (+9.5) | 0.35 | 0.98 | 0.00 | 5 |
| | QQQ | **2.5 (floor)** | +3.6% | 0.46 | | −18.8% | | | +4.5 bp | | 0.89 | 0.00 | 5 |
| | QQQ | 5 | −0.8% | −0.05 | | −25.2% | | | −0.5 bp | | 0.45 | 0.00 | 2 |
| R2I-3 month-end rebalancing | SPY | 1 auction | +1.2% | 0.24 | 5.9% | −11.2% | 5% | 25 | +37.9 bp (+39.9) | 0.32 | 0.73 | 0.00 | 3 |
| | SPY | **2.5 (floor)** | +1.1% | 0.22 | | −11.5% | | | +34.9 bp | | 0.71 | 0.00 | 3 |
| | SPY | 5 | +0.9% | 0.19 | | −12.1% | | | +29.9 bp | | 0.69 | 0.00 | 3 |
| R2I-4 turn of month | SPY | 1 auction | +2.7% | 0.38 | 7.8% | −8.7% | 19% | 82 | +23.6 bp (+25.6) | 0.42 | 0.83 | 0.00 | 4 |
| | SPY | **2.5 (floor)** | +2.3% | 0.33 | | −8.8% | | | +20.6 bp | | 0.80 | 0.00 | 4 |
| | SPY | 5 | +1.7% | 0.25 | | −9.1% | | | +15.6 bp | | 0.74 | 0.00 | 4 |
| R2I-5 noise area L/O, CLS exit | SPY | 2 mkt + 1 CLS | +1.6% | 0.39 | 4.4% | −8.9% | 33% of days | 662 | +1.8 bp (+5.2) | 0.30 | 0.85 | 0.00 | 4 |
| | SPY | **2 + 3 (floor)** | +0.6% | 0.15 | | −12.2% | | | +0.7 bp | | 0.66 | 0.00 | 2 |
| | SPY | 4 + 4 | −2.8% | −0.62 | | −25.5% | | | −2.8 bp | | 0.06 | 0.00 | 2 |
| R2I-5 noise area L/O, CLS exit | QQQ | 2 mkt + 1 CLS | +4.3% | 0.76 | 5.8% | −5.1% | 32% of days | 639 | +4.6 bp (+8.1) | 0.31 | 0.98 | 0.00 | 6 |
| | QQQ | **2 + 3 (floor)** | +3.2% | 0.58 | | −6.9% | | | +3.5 bp | | 0.94 | 0.00 | 6 |
| | QQQ | 4 + 4 | −0.1% | 0.01 | | −15.1% | | | +0.1 bp | | 0.51 | 0.00 | 3 |

Per-year returns at base cost (%, 2016 from April). SPY over the same window: +10.5, +21.8,
−5.0, +31.1, +18.5, +28.6, −18.2.

| Trial | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| R2I-1 SPY | −0.9 | +8.0 | +9.1 | +9.0 | +5.2 | +11.8 | −17.5 |
| R2I-1 QQQ | −0.3 | +13.9 | +10.0 | +9.3 | +18.6 | +10.6 | −24.6 |
| R2I-2 SPY | +4.9 | +4.3 | +1.0 | +0.2 | +18.2 | +0.5 | +0.5 |
| R2I-2 QQQ | +3.8 | +6.0 | −1.4 | −4.7 | +25.0 | +12.2 | +4.7 |
| R2I-3 SPY | +5.0 | +1.9 | +12.0 | −1.3 | −3.3 | −3.1 | −2.0 |
| R2I-4 SPY | −1.4 | +4.4 | −1.6 | +3.0 | +15.9 | +1.6 | −2.7 |
| R2I-5 SPY | −1.9 | −3.7 | +0.4 | −2.0 | +0.1 | +8.7 | +10.4 |
| R2I-5 QQQ | −2.5 | +1.8 | +2.1 | +4.6 | +6.0 | +4.0 | +13.7 |

**Trial count and DSR:** 24 registry rows this round (8 `exploration` + 16 `stress`). With the
35 rows already on main when this branch was cut, **N = 59**. The per-period Sharpe variance
across the registry is 0.0115. DSR rounds to 0.00 for every row. No result has Sharpe > 1.5.

**Sanity checks:**
- **R2I-1 matches a direct decomposition.** SPY close → open averages +3.5 bp a night
  (8.4%/yr compounded, 12.3% vol) vs +1.5 bp open → close (2.9%/yr). QQQ: +4.1 vs +2.5 bp.
- **R2I-5's gross edge agrees with round 1:** +5.2 bp vs I3b's +5.4 (SPY), +8.1 vs +8.0 (QQQ).
- **Tests:** offline look-ahead (perturbation) tests cover the sell-off signal (nothing after
  15:50, and today excluded from the threshold), month-end MTD signals (nothing after T−4),
  and the simulator's hand-computed returns and costs (`tests/test_intraday_round2.py`).

**Verdict: nothing graduates.** No trial clears all three pre-registered bars at the §6
floor (Sharpe ≥ SPY's 0.68, PSR ≥ 0.90, ≥ 4 positive years). What we learned:
- **The night effect is real but too thin to trade daily.** About +3.5 bp of gross edge per
  night pays 2–5 bp of costs. At the 5 bp floor it loses money, and it took the full 2022
  drawdown (−17.5%).
- **Conditioning on late-day selling doubles the overnight edge**, as Boyarchenko-Larsen-
  Whelan predict: +7.0 bp (SPY) and +9.5 bp (QQQ) gross per night vs +3.5 / +4.2
  unconditionally, at 17% time in market.
  - At the floor it falls short: Sharpe 0.27 (SPY) and 0.46 (QQQ, PSR 0.89).
  - About half the return is 2020.
- **The calendar-flow trials (R2I-3, R2I-4) have large per-trade edges (+20 to +40 bp)
  and almost no cost sensitivity**, because they trade 12–24 sides a year. But they're
  in the market only 5–19% of the time, so Sharpe stays at 0.2–0.4 and returns are lumpy:
  - R2I-3 is positive in only 3 of 7 years (just 25 trades);
  - R2I-4's edge is mostly 2020.
- **The cost re-test (R2I-5) confirms round 1's diagnosis.** On QQQ, pricing the MOC exit
  at the real auction gives 0.58 at the floor, PSR 0.94, and 6 of 7 positive years. That
  fails only the Sharpe-vs-SPY bar, but QQQ was already the round-1 robustness look, so
  it's not independent evidence. SPY is 0.15.
- **Near misses** (exploration notes, not candidates):
  - R2I-2 QQQ and R2I-5 QQQ beat SPY's Sharpe at the 1 bp base cost (0.77, 0.76).
  - Both need costs below the §6 floor to win, and both have DSR ≈ 0.
  - They'd be worth revisiting only with **measured** auction-fill costs from real fills.
    Alpaca paper doesn't simulate auctions (it fills OPG/CLS like market orders), so that
    evidence needs live fills.
- **Deployable form:** long-only, as tested; no long/short variant was run.

**Limitations:**
- **Auction prices:** the daily SIP open/close, rounded to the cent after adjustment
  (≈ 0.6 bp on SPY, 1 bp on QQQ). Noise, not bias.
- **Order timing:** the R2I-2 signal uses prices to 15:50, which matches the CLS order cutoff
  per Alpaca's docs. In practice the order must be in before 15:50, so a live version would
  have to use 15:49 or earlier.
- **Paper fills:** Alpaca paper fills OPG/CLS as market orders, not at auction prices
  (forum reports), so a paper shadow test can't validate auction costs.
- **Trials share history:** R2I-1 and R2I-2 overlap (R2I-2's nights are a subset of
  R2I-1's), as do R2I-5 and round-1's I3b. The trial count treats them as independent, which
  is conservative for the DSR.
- **Short window:** 6¾ years of DEV dominated by 2020. Every conditional effect leans on that
  year.
- **Shared cache side effect (fixed):** the first `load_daily_auction_bars` call asked for
  2016-01-01, which missed the cache manifest's 2016-01-04 start. That re-downloaded SPY and
  QQQ daily bars for DEV only, replacing the shared `bulk_all` files that ran to 2026.
  - The loader now asks from 2016-01-04.
  - BulkBars re-downloads automatically when a later range is requested, so nothing is lost.
    No 2023+ data was evaluated.
  - IEF's file had already been rewritten DEV-only, earlier, by another process.
### Round 3 (ETF sleeves): pre-registered R3-1 and R3-2, run once 2026-10-31

Pre-registrations: `research/prereg/round3_spy_carver.md` and `round3_etf_trend_sleeve.md`
(committed 37dd948 before any run). Code: `strategies/round3.py`; runner
`scripts/round3_trials.py` (one run, `--log`). Data: longhist (Yahoo + FRED DTB3, `extend=True`)
for **both** PRE_DEV and DEV, cash = `CASH` T-bills. Weights are computed causally on all
history ≤ the window end (proxy history serves as warm-up), and evaluation starts at the
window's first session. B1 is re-run on identical data, windows, and costs as the comparator.
Sharpe uses rf = 0. **30 registry rows** were added (trials + stress + B1 comparators), bringing
the registry to 94.

**R3-1 `spy_carver`:** w = min(1, 16%/σ̂₂₀ × max(F, 0)/10), where F = FDM × (0.5·10 +
0.5·mean of EWMAC 16/64, 32/128, 64/256), with Carver's published scalars (3.75/2.65/1.87),
caps of ±20, and a 0.10 band. **FDM = 1.13**, estimated once on VFINX 1981–1992 (uncentered
forecast correlations: constant vs EWMAC 0.50/0.61/0.73, EWMACs with each other 0.72–0.92).
The mean |forecast| came out at 8.5/9.4/10.6 before 1993 and 8.5/9.5/11.2 in PRE_DEV, so the
published scalars are about right for SPY.

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | 2000–02 | 2008 | 2020 | 2022 | COVID crash (2/19–3/23) |
|---|---|---|---|---|---|---|---|---|---|---|
| PRE_DEV 1993-01-29 → 2015, 5 | 8.3% | **0.77** | 11.2% | **−20.0%** | 3.4 | −17.3% | −10.6% | | | |
| B1, same window, 5 | 8.0% | 0.63 | 13.8% | −44.9% | 2.5 | −38.2% | −22.2% | | | |
| PRE_DEV, 10 | 8.2% | 0.76 | | −20.6% | | | | | | |
| B1, 10 | 7.8% | 0.62 | | −45.3% | | | | | | |
| PRE_DEV, 20 | 7.8% | 0.73 | | −21.8% | | | | | | |
| B1, 20 | 7.6% | 0.60 | | −46.0% | | | | | | |
| DEV 2016-01-04 → 2022, 5 | 8.0% | 0.755 | 11.1% | −16.6% | 3.9 | | | +5.5% | −15.6% | −15.7% |
| B1, DEV, 5 | 9.6% | 0.755 | 13.3% | −19.5% | 2.7 | | | +9.5% | −15.5% | −19.1% |
| DEV, 10 / 20 | 7.8% / 7.4% | 0.74 / 0.70 | | −16.8% / −17.2% | | | | | | |
| B1, DEV, 10 / 20 | 9.5% / 9.2% | 0.745 / 0.725 | | | | | | | | |

SPY B&H: PRE_DEV Sharpe 0.55, max DD −55%; DEV Sharpe 0.67, max DD −34%. Daily correlation
with B1 is 0.90 (PRE_DEV) and 0.94 (DEV); with SPY, 0.76 and 0.80.
**Speed limit:** cost in Sharpe units at 10 bps is 0.031, against a limit of ⅓ × 0.75 × 0.79
= 0.197 ✅.
**Verdict: ✅ PASS.** PRE_DEV Sharpe 0.77 ≥ 0.63 and max DD −20% vs −45%, at both 5 and 10 bps.
The speed limit is met. DEV is non-inferior (0.755 vs 0.755, bar ≥ 0.655).

**R3-2 `b1_trend_blend`** (B1 + `etf_trend_sleeve` at 70/30 *risk*; B1's capital share
averaged 0.49, range 0.39–0.58). The primary window starts **2007-02-28**, the first month-end
on which DBC has 12 months of history.

| Window, bps | Blend CAGR / Sharpe / DD | Sleeve CAGR / Sharpe / DD | B1 CAGR / Sharpe / DD | Blend / sleeve / B1 2008 | 2020 | 2022 | COVID crash |
|---|---|---|---|---|---|---|---|
| PRE_DEV 2007-02-28 → 2015, 5 | 6.2% / **0.79** / −13.6% | 4.9% / 0.82 / −9.2% | 7.6% / 0.59 / −35.1% | **−4.9%** / +13.8% / −22.2% | | | |
| PRE_DEV primary, 10 | 6.1% / 0.77 / −13.7% | 4.6% / 0.78 / −9.2% | 7.4% / 0.58 / −35.3% | −5.1% / +13.7% / −22.4% | | | |
| PRE_DEV primary, 20 | 5.7% / 0.72 / −14.0% | 4.1% / 0.70 / −9.3% | 7.1% / 0.56 / −35.9% | | | | |
| PRE_DEV 2003-01-31 → 2015 (secondary), 5 | 7.5% / 0.96 / −13.6% | 5.6% / 0.96 / −9.2% | 9.3% / 0.74 / −35.1% | | | | |
| DEV 2016 → 2022, 5 | 6.6% / 0.90 / −11.2% | 3.5% / 0.75 / −6.3% | 9.6% / 0.755 / −19.5% | | +8.7% / +6.6% / +9.5% | −7.6% / −0.5% / −15.5% | −9.6% / −0.5% / −19.1% |
| DEV, 10 / 20 | 0.88 / 0.83 Sharpe | 0.70 / 0.61 | 0.745 / 0.725 | | | | |

Correlation of daily sleeve returns with B1: **0.17** (primary), 0.26 (2003+), 0.30 (DEV;
monthly 0.40). With SPY: 0.03, 0.12, and 0.18. Turnover: sleeve 4.6×/yr, blend 3.7×/yr.
**Speed limit** (sleeve): 0.076 against a limit of ⅓ × 0.75 × 0.86 = 0.214 ✅.
**Verdict: ✅ PASS.** Every bar holds at 5 and 10 bps: Sharpe 0.79 > 0.59, correlation
0.17 < 0.5, and 2008 −4.9% > −22.2%. DEV is non-inferior (0.90 vs 0.755) and the DEV
correlation is 0.30 < 0.5.

**Multiple testing:** PSR is ≥ 0.97 for every 5-bps row. Under the registry convention
(N = 94, Sharpe variance from daily rows), DSR comes out at about 0 for **every** strategy,
B1 included. The cross-trial Sharpe dispersion is dominated by the intraday rows (Sharpe as
low as −2.6, so the annualized SD across trials is 0.93). Leaving those out (N kept at 94,
SD 0.12), DSR is: R3-1 PRE_DEV 0.987, DEV 0.878 (B1 0.879); blend PRE_DEV 0.923, DEV 0.938;
sleeve PRE_DEV 0.937. Only R3-1 on PRE_DEV clears 0.95. `trial_stats()` should apply the
ISSUES.md variance rule (see Backlog).

**Honest reading:**
- Both pass their pre-registered bars, but both are **risk reducers, not return enhancers**.
  R3-1 trades 1.6 points of DEV CAGR (8.0% vs 9.6%) for a smaller drawdown. Its PRE_DEV edge
  comes almost entirely from leaving 2000–02 and 2008 early, which is exactly what Faber's
  SMA showed on the same data. The blend cuts CAGR by 1.4 pp (PRE_DEV) and 3.0 pp (DEV) relative
  to B1, because half the capital sits in a 5–6% vol sleeve. Neither beats SPY's CAGR.
- R3-1 is a B1 variant (ρ = 0.90), not a new return source. On DEV its Sharpe merely ties B1's.
  It gave up 4 points in 2020 (re-entered late after the V-shaped recovery), and in 2022 it
  roughly equalled B1.
- The R3-2 primary window (2007–2015) was a secular Treasury bull market, so IEF and TLT carried
  the sleeve. The 2022 stock-bond regime (both falling) is only in DEV, where the sleeve was
  flat (−0.5%) because the trend rule exited bonds. That is the right behavior, but it's a
  single episode.
- The idea itself isn't independent of the windows: trend's 2000–02 and 2008 performance is
  famous, and that fame is why trend was proposed. PRE_DEV is out-of-sample for *our*
  parameters, not for the literature.
- **Next (not done; each needs its own registration):** holdout look(s) via
  `backtest/holdout.py` (counted as separate looks after B1's), and paper incubation. A
  combined R3-1 + sleeve portfolio has **not** been tested and would be a new trial. *(Done in Round 4:
  R4-1 `core_portfolio`, ✅ PASS.)*

### Round 5 (exploration): levered core portfolio, run once 2026-10-31: beats SPY only partially

**Information only. Leverage is a policy change Jeff hasn't approved; nothing here is deployable.**
Pre-registration: `research/prereg/round5_core_levered.md` (commit 29eae58, before the run). Code:
`backtest/leverage.py`, runner `scripts/round5_core_levered.py --log` (one run), report
`reports/leverage/round5_core_levered.md`. 11 registry rows: 9 trials (`exploration` / `stress`) and 2
`rerun`. Registry N = 165.

**Spec:** the registered R4-1 core (`CorePortfolio`, CASH, frozen FDM) levered by L = σ_SPY / σ_core
(trailing 252 days, set at month-ends, 0.10 band, **L capped at 2.0**, gross ≤ 2). (a) **Margin**: debit
at T-bill (FRED DTB3) + 2.6 pp, accrued daily on act/360; credit balance earns T-bills; 30% maintenance
on longs, with forced pro-rata selling back to 50% equity. (b) **2× ETF proxy**: only the SPY leg is
levered, through a synthetic SSO (2·r_SPY − r_T-bill − 0.89%/yr, daily reset) with the same capital;
other legs unlevered, no borrowing. 5 bps; longhist (Yahoo + DTB3). Sharpe uses rf = 0 (house
convention); "ex T-bill" = Sharpe of returns over T-bills.

| Window (5 bps) | Curve | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD |
|---|---|---|---|---|---|---|
| **PRE_DEV 1993-01-29 → 2015** | (a) margin | **10.3%** | 0.79 | 0.59 | 13.6% | −28.5% |
| | (b) 2× ETF leg | 9.7% | 0.77 | 0.57 | 13.2% | −30.7% |
| | core, unlevered | 7.8% | 0.99 | 0.65 | 7.9% | −12.5% |
| | SPY | 8.9% | 0.55 | 0.41 | 18.9% | −55.2% |
| **R4-1 window 2007-02-28 → 2015** | (a) margin | **10.0%** | 0.74 | 0.70 | 14.3% | −19.7% |
| | (b) 2× ETF leg | 9.4% | 0.72 | 0.68 | 13.8% | −22.7% |
| | core | 6.4% | 0.82 | 0.74 | 8.0% | −10.2% |
| | SPY | 6.6% | 0.40 | 0.38 | 21.7% | −55.2% |
| **DEV 2016–2022** | (a) margin | 10.5% | 0.80 | 0.72 | 13.7% | −21.8% |
| | (b) 2× ETF leg | 10.4% | 0.81 | 0.73 | 13.3% | −20.7% |
| | core | 6.7% | 0.90 | 0.75 | 7.5% | −11.3% |
| | SPY | **11.6%** | 0.67 | 0.61 | 19.0% | −33.7% |

PRE_DEV at 10 bps: (a) 10.1% / 0.77 / −28.9%, (b) 9.5% / 0.75 / −31.1%. Margin diagnostics: mean L 1.69
(PRE_DEV) / 1.79 (2007+) / 1.83 (DEV), but **mean gross only 1.27–1.34**, because the core holds ~25–35%
T-bills inside its sleeves and L multiplies only the risky part. Max gross 2.01–2.04 (drift between
trades), minimum equity / LMV 0.49–0.50, **no margin call in any window**. Financing cost (all debit
interest) 1.1–1.3% of equity per year. In (b), the mean SSO weight is 0.33–0.41.

**Margin stress, 1980–2022** (full longhist history from the core's first decision, 1980-01-30; a
rehearsal, not logged):

| Episode | (a) margin ret / max DD / worst day | (b) 2× ETF | Core | SPY | (a) L, gross at start | (a) min equity/LMV | Fall that would trigger a call (start → min) |
|---|---|---|---|---|---|---|---|
| 1987-08-25 → 12-04 | −20.8% / −22.3% / −12.1% | −20.8% / −22.3% | −18.1% / −20.4% | −32.9% / −33.1% / −20.5% | 1.10, 0.87 | 1.15 (no loan) | never (no loan) |
| 2007-10-09 → 2009-03-09 | −17.2% / −19.7% / −2.4% | −21.7% / −22.7% | −8.3% / −10.2% | −54.8% / −55.2% / −9.8% | 1.58, 1.55 | 0.64 | −49% → −48% |
| 2020-02-19 → 03-23 | −19.1% / −21.8% / −5.2% | −19.6% / −20.7% | −9.8% / −11.3% | −33.4% / −33.7% / −10.9% | 2.00, 1.80 | 0.54 | −37% → −35% |

Full 1980–2022: (a) 10.6% / Sharpe 0.78 / −28.5%, (b) 10.2% / 0.76 / −30.7%, core 8.3% / 0.94 / −20.4%,
SPY 10.4% / 0.64 / −55.2%. Zero margin calls and no wipe-out in 43 years.

**Pre-committed reading: NO, only partially.** (a) beats SPY on CAGR **and** Sharpe on PRE_DEV 1993–2015
(+1.4 pp CAGR, Sharpe 0.79 vs 0.55, half the drawdown), but **not on DEV** (CAGR 10.5% vs 11.6%; Sharpe
is still higher, 0.80 vs 0.67, and the drawdown smaller, −21.8% vs −33.7%). The rule needed both.

**Plain English:**
- Borrowing to scale the core up makes it *safer than SPY* (lower vol, about half SPY's worst drop),
  and it earned *more* than SPY in 1993–2015, a period with two −50% crashes. In 2016–2022, a strong bull
  market, it earned about 1 pp/yr *less* than SPY.
- The financing is real but isn't the main reason. The spread part (2.6 pp on the borrowed ≈ 25–35% of
  equity) costs about 0.7 pp/yr in PRE_DEV and 0.9 pp/yr in DEV. Even borrowing at the T-bill rate with
  no spread would have left DEV about 0.2 pp short of SPY (arithmetic from the reported drag, not a
  backtest). The bigger limit is the 2.0 cap on
  L: the core is so low-vol (≈ 8%) that matching SPY's vol needs ≈ 2.3–2.5×, so the levered core ran at
  ≈ 13.5% vol, not SPY's 19%. It's a higher-Sharpe, lower-vol portfolio. It isn't an "SPY-risk" one.
- **The 2× ETF route gives almost the same answer without a margin loan** (−0.1 to −0.6 pp CAGR vs
  margin). It can't get a margin call, but it carries the same crash exposure through the fund (1987:
  −20.8%, like margin).
- **Margin-call risk was small at this sizing.** The worst case was COVID: it entered at gross 1.8, and a
  one-day fall of ≈ 35% in the long book would have been needed for a call, against an actual worst day of
  −5.2%. In 1987 the strategy held no loan (calm markets had already pushed L to 1.1, and the trend
  sleeve held cash). Caveats: the trend and vol rules had already de-risked before these crashes.
  A 1987-style gap from a calm, fully levered start (gross 2 → a −28.6% one-day fall triggers a call) is
  the scenario to fear, and it didn't occur in the sample.

**Limitations:**
- One spec, no plateau. L cap = 2 was frozen, so the result can't say what 2.5× would have done (that
  needs portfolio margin, which isn't Reg T).
- Margin rate fixed at T-bill + 2.6 pp over 1980–2022. Real retail spreads were wider before ~2010 (an
  optimistic assumption for (a)).
- The synthetic SSO has no tracking error and charges the 0.89% fee from 1980 (SSO launched 2006).
  Pre-1993 SPY is VFINX NAV (no intraday gaps), so the open-gap check is weak before 1993.
- Liquidation is pro rata at the next open with 5 bps. A real broker can liquidate intraday at worse
  prices. Taxes are ignored (higher turnover and interest deductibility both matter in a taxable account).
- The DEV result was seen for the unlevered core, and the ex-post vol-matched SPA had previewed the
  frictionless direction (Round 4). The same R3-2 caveats apply: a secular bond bull, with 2022 as the
  only stock-bond-down year.
- **Decision (Claude):** no proposal to Jeff. The pre-committed answer is NO, and the case for margin is
  "lower risk at roughly SPY's return", not "beats SPY". Margin stays off. If Jeff ever wants a
  higher-return version of the core, the 2× ETF route is the one to consider first (no margin account, no
  call risk), and it would need its own confirmation pre-registration and holdout look.

### Round 4 (ETF portfolios): C2 `b1_gold` and R4-1 `core_portfolio`, run once 2026-10-31

Pre-registrations: `research/prereg/round2_b1_gold.md` (C2, registered in round 2) and
`research/prereg/round4_core_portfolio.md` (R4-1, committed 6dc2f21 before any run). Code:
`strategies/round4.py`; runner `scripts/round4_trials.py` (one run, `--log`). Data: longhist
(Yahoo + FRED DTB3, `extend=True`), cash = `CASH` T-bills, weights causal on all history ≤ the
window end, evaluation from the window's first session (same `evaluate` as round 3). Sharpe uses
rf = 0. **21 registry rows: 13 trials + 8 `rerun`** (round-3 specs re-run on identical data to save
return series for SPA; they reproduced round 3 to the 2nd decimal: B1 0.587, sleeve 0.817, blend
0.788). Registry now 156 rows, N = 142 under `trial_stats()`. Every row has saved returns.

**C2 `b1_gold`** (80% B1 sleeve + 20% GLD, reset at month-ends or on > 5 pp drift; B1's capital
fraction stayed in 0.75–0.83, mean 0.800). Registered PRE-2016 window 2005-01-03 → 2015-12-31:

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | 2008 |
|---|---|---|---|---|---|---|
| **C2, 2005–2015, 5** | 8.3% | **0.742** | 11.6% | **−25.7%** | 2.0 | −16.5% |
| B1, same data/window, 5 | 7.7% | 0.625 | 13.4% | −35.1% | 2.2 | −22.2% |
| **C2, 10** | 8.2% | **0.733** | | **−26.0%** | | −16.8% |
| B1, 10 | 7.6% | 0.617 | | −35.3% | | −22.4% |
| *DEV 2016–2022, 5 (already seen; descriptive, NOT evidence)* | *9.5%* | *0.878* | *11.0%* | *−17.2%* | *2.4* | *2020 +12.6%, 2022 −12.5%* |
| *B1, DEV, 5* | *9.6%* | *0.755* | *13.3%* | *−19.5%* | | *2020 +9.5%, 2022 −15.5%* |

SPY over 2005–2015: Sharpe 0.44, max DD −55%. Daily correlation with B1 0.94.
**Verdict: ✅ PASS** (registered bar: Sharpe > B1's and max DD ≤ B1's at 5 and 10 bps). Speed
limit (reported, not a C2 bar): 0.017 vs 0.188 ✅. Excess-vs-SPY Sharpe −0.02, SPA p = 1.00: like
B1, a risk reducer, not an excess-return claim. The edge (+0.12 Sharpe) is about the same size as
the informal DEV result (+0.08 there on Alpaca data, +0.12 here on longhist DEV), so the DEV
observation did replicate out of sample. Caveat: 2005–2011 was gold's great bull market (GLD
×4.3 from 2005-01 to the 2011-08 peak); by 2015-12 it was 45% below that peak. The whole-window
result held through that gold bear, but one secular gold cycle is most of the evidence (not
checked sub-period by sub-period).

**R4-1 `core_portfolio`** (allocator blend of B1 / R3-1 / trend sleeve, fixed budgets 40/20/40,
½ fixed + ½ Ledoit-Wolf inverse-vol, quarterly, 5% band, no overlay). Primary window
2007-02-28 → 2015-12-31:

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | 2008 |
|---|---|---|---|---|---|---|
| **Core, primary, 5** | 6.4% | **0.819** | 8.0% | **−10.2%** | 3.7 | −3.5% |
| B1 alone | 7.6% | 0.587 | 14.1% | −35.1% | 2.7 | −22.2% |
| R3-1 `spy_carver` alone | 6.8% | 0.651 | 11.0% | −17.7% | 3.5 | −10.6% |
| Trend sleeve alone | 4.9% | 0.817 | 6.0% | −9.2% | 4.6 | +13.8% |
| R3-2 blend (reference, not a bar) | 6.2% | 0.788 | 8.1% | −13.6% | 3.7 | −4.9% |
| **Core, primary, 10** | 6.2% | **0.796** | | −10.4% | | −3.7% |
| B1 / R3-1 / sleeve, 10 | 7.4% / 6.6% / 4.6% | 0.577 / 0.635 / 0.779 | | −35.3% / −18.1% / −9.2% | | |
| Core, primary, 20 | 5.8% | 0.749 | | −10.8% | | |
| Core, secondary 2003-01-31 → 2015, 5 (reported) | 7.6% | 0.969 | 7.9% | −10.2% | 3.4 | |
| Core, DEV 2016–2022, 5 (non-inferiority only) | 6.7% | 0.899 | 7.5% | −11.3% | 3.7 | 2020 +7.3%, 2022 −8.1%, COVID −9.8% |
| B1 / R3-1 / sleeve, DEV, 5 | 9.6% / 8.0% / 3.5% | 0.755 / 0.755 / 0.748 | | −19.5% / −16.6% / −6.3% | | |
| Core, DEV, 10 | 6.5% | 0.874 | | −11.4% | | |

SPY over the primary window: Sharpe 0.40, max DD −55%. Allocation over the primary window:
capital B1 31% / R3-1 25% / sleeve 44% (ranges 26–34 / 20–36 / 34–51%), approximate risk shares
45 / 28 / 27%, 6 allocator resets. Sleeve correlations: B1–R3-1 0.90, B1–sleeve 0.17, R3-1–sleeve
0.34. Core vs B1 daily correlation 0.91, vs SPY 0.72.
**Verdict: ✅ PASS**, every registered bar: Sharpe above each sleeve at 5 bps (0.819 vs 0.587 /
0.651 / 0.817) and 10 bps (0.796 vs 0.577 / 0.635 / 0.779); max DD −10.2% vs B1 −35.1%; speed
limit 0.047 vs 0.211 ✅ (absolute basis); DEV 0.899 ≥ 0.755 − 0.10.

**Reported, not bars** (N = 142 registry trials): PSR(excess vs SPY) 0.35; excess Sharpe −0.13;
DSR ≈ 0 (the intraday-dominated variance, see Backlog); Carver ×0.75 haircut Sharpe 0.61;
Harvey-Liu BHY 0.36. **Hansen SPA vs SPY** on daily excess returns, primary window (2,227 days):
core alone p(SPA_c) = 1.00; the round-3/4 ETF family (core, B1, R3-1, sleeve, R3-2 blend, C2)
p = 1.00, every member has negative mean excess (−0.5 to −3.8%/yr). Vol-matched (each series
levered ex post to SPY's vol, *not* implementable here, no leverage): p(SPA_c) = 0.037, best = R3-2
blend (t 2.3), core t 2.2. So the family's Sharpe edge over SPY survives the multiple-testing
search; its return edge does not exist.

**Honest reading:**
- **C2 passes, but it's B1 with a gold kicker** (ρ 0.94). Good evidence that 20% gold improves B1's
  risk-adjusted return in 2005–2015; weak evidence beyond one gold cycle.
- **R4-1 passes by a hair against the trend sleeve at 5 bps** (0.819 vs 0.817; 0.796 vs 0.779 at
  10). The pre-registered bar was set against the best sleeve precisely because the budgets were
  chosen knowing sleeve statistics, and it held, but the margin is noise-sized. The real gain is
  versus the equity sleeves: the same Sharpe as the trend sleeve at ~1.3× its vol and CAGR, and a
  max DD one third of B1's.
- **Core vs the simpler R3-2 blend:** better on the registered primary window (0.819 vs 0.788,
  −10.2% vs −13.6% DD), equal on DEV (0.899 vs 0.90), slightly worse on the long 1980–2022
  rehearsal (0.94 vs 0.96, *not* evidence, see below). Adding R3-1 buys the slow-bear exit at the
  cost of one more moving part; the two are near-equivalent.
- All are drawdown reducers with lower CAGR than SPY and B1 (core 6.4% vs B1 7.6% primary;
  6.7% vs 9.6% DEV). None is an excess-return claim. The R3-2 caveats (secular bond bull, 2022 as
  the only stock-bond-down episode) carry over to the core portfolio, 44% of whose capital is the
  trend sleeve.

**Crash rehearsals** (`scripts/stress_rehearsal.py --set round4`; `reports/stress/core_portfolio.md`,
`spy_carver.md`, `b1_trend_blend.md`; not trials, nothing logged). 1980–2022 on longhist, 5 bps;
synthetic shocks hit SPY and EFA only (bonds/gold untouched: optimistic for a 2008-10 or 2020-03
style "everything falls" day; *that correlated shock is now measured in the R4-1 robustness gates above: the core
loses ~70% of SPY's loss on such a day*). Before ~1996 the trend sleeve holds only the assets that exist (SPY;
TLT from 1986, IEF 1991, EFA 1996, GLD 2004, DBC 2006), so the 1980–1992 rows are mostly an
SPY/TLT trend book on VFINX/VUSTX NAVs.

| Curve | Full 1980–2022 CAGR / Sharpe / Max DD | 1987 | 2000–02 | 2008 GFC | COVID | 2022 | p99 DD 1y / 3y | Longest underwater |
|---|---|---|---|---|---|---|---|---|
| Core | 8.3% / 0.94 / −20.4% | −18.1% | −9.0% | −8.3% | −9.8% | −9.3% | −19.7% / −26.0% | 761 |
| R3-2 blend | 8.7% / 0.96 / −21.4% | −19.6% | −9.1% | −11.6% | −9.6% | −9.2% | −20.8% / −27.2% | 589 |
| R3-1 | 8.7% / 0.78 / −24.4% (from 1981) | −22.6% | −17.5% | −15.6% | −15.7% | −16.1% | −25.8% / −32.7% | 950 |
| B1 (earlier report) | 9.4% / 0.72 / −44.9% | −25.6% | −43.0% | −34.5% | −19.1% | −18.8% | −29.5% / −40.0% | 1,609 |
| SPY | 10.4% / 0.64 / −55.2% | −32.9% | −47.2% | −54.8% | −33.4% | −24.1% | −39.0% / −50.4% | 1,656 |

- **1987 is the worst episode for every curve with a trend sleeve** (core −20.4% max DD, its
  full-sample worst): a one-day crash out of a calm uptrend, which no monthly or vol-based rule can
  dodge, and pre-1993 fills are next-day NAVs. Equity-gap shocks: core loses ~−7.5% on a −10% gap
  and ~−15% on a −20% gap (SPY −10%/−20%); recovery after a −20% gap took 174–621 sessions vs
  SPY's 178–476, the same "de-risk, then recover slowly" pattern as B1.
- **R3-1 alone takes the full gap**: it was 100% invested on all three shock dates and doesn't
  trade on day 0 (−20.7 to −23.9% impact for a −20% gap). Flash crash at the open on a fill day:
  R3-1 −2.6 to −4.2% (it sold 25–40% at the crashed open); core and blend *gained* about +1%
  there, because their month-end fills on those dates were net equity purchases at the crashed
  price (the positive impact shows it), not sales.
  Open-fill risk cuts both ways; the live-order collar in the backlog still applies.
- **Draft demotion bands (p99, quarterly review):** core −12.2% in a quarter, −19.7% in a year,
  −26.0% over three years, underwater > 725 sessions (3y). Blend −13.0% / −20.8% / −27.2%.
  The 21-day-block bootstrap understates multi-year bears (see the B1 caveat).

### Round 4 (macro): C3 `b1_growth_trend`, run once 2026-10-31

Pre-registration: `research/prereg/round4_growth_trend.md` (commit df7bc01, before any run). Code:
`data/alfred.py` (ALFRED vintages), `strategies/round4_macro.py`; runner `scripts/round4_macro_trials.py`
(one run, `--log`). Data: longhist SPY (Yahoo, VFINX proxy before 1993-01-29 for warm-up) + `CASH`
(DTB3), and **UNRATE ALFRED vintages** (754 releases 1960-03-15 → 2022-12-31; every vintage in this
range adds a new month, none is a pure revision). Weights are causal on all history ≤ window end;
B1 is re-run on identical data, windows and costs (its numbers reproduce the R3 comparator exactly:
PRE_DEV 0.626 / −44.9%, DEV 0.755). **12 registry rows**: 6 C3 trials (`robustness_predev`, `dev`,
4 `stress`) + 6 B1 `rerun` rows, all with daily returns saved; registry N = 135 trials.

**Rule:** on the first session after each jobs report, E = 0 iff (latest UNRATE as published that
day > mean of its last 12 values) **and** (SPY's last month-end close < its 10-month-end SMA); else 1.
SPY weight = E × B1 weight, rest in T-bills.

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | Avg SPY wt | PSR(excess) | 2001 | 2008 | 2000–02 | 2020 | 2022 | COVID crash |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRE_DEV 1993-01-29 → 2015, 5 | 11.1% | **0.93** | 12.1% | **−16.3%** | 2.4 | 0.77 | 0.64 | +4.0% | −1.3% | −4.0% | | | |
| B1, same, 5 | 8.0% | 0.63 | 13.8% | −44.9% | 2.5 | 0.87 | 0.15 | −17.3% | −22.2% | −38.2% | | | |
| PRE_DEV, 10 / 20 | 11.0% / 10.7% | 0.92 / 0.90 | | −16.3% / −16.4% | | | | | | | | | |
| B1, 10 / 20 | 7.8% / 7.6% | 0.62 / 0.60 | | −45.3% / −46.0% | | | | | | | | | |
| DEV 2016-01-04 → 2022, 5 | 7.3% | **0.60** | 13.2% | −19.8% | 3.1 | 0.84 | 0.08 | | | | **+0.3%** | −15.5% | −19.1% |
| B1, DEV, 5 | 9.6% | 0.755 | 13.3% | −19.5% | 2.7 | 0.87 | 0.20 | | | | +9.5% | −15.5% | −19.1% |
| DEV, 10 / 20 | 7.1% / 6.8% | 0.59 / 0.56 | | −19.9% / −20.2% | | | | | | | | | |
| B1, DEV, 10 / 20 | 9.5% / 9.2% | 0.745 / 0.725 | | | | | | | | | | | |

SPY B&H: PRE_DEV Sharpe 0.55, max DD −55% (2001 −11.8%, 2008 −36.8%, 2000–02 −37.5%); DEV Sharpe
0.67, max DD −34% (2020 +18.3%, 2022 −18.2%). Daily correlation with B1: 0.88 (PRE_DEV), 0.99 (DEV).

**Gate episodes (exit → re-entry; "false" = SPY beat T-bills while out):**
- PRE_DEV (time in market 85.5%, 275 decisions, 5 exits, **1 false**): 1998-10-05 → 11-06 (SPY
  +15.6%, false); 2001-02-05 → 2002-04-08 (SPY −15.5%); 2002-05-06 → 10-07 (−24.4%); 2002-12-09 →
  2003-02-10 (−5.7%); 2008-01-07 → 2009-07-06 (−34.0%).
- DEV (time in market 95.1%, 84 decisions, 2 exits, **2 false**): 2019-01-07 → 03-11 (SPY +9.5%);
  2020-04-06 → 06-08 (SPY +22.0%). The 2020 exit came *after* the crash (the March report still showed
  4.4%; the April report on 2020-05-08 showed 14.7%), so C3 took the full COVID drawdown and then
  missed the rebound: 2020 +0.3% vs B1 +9.5%.

**Gates:** speed limit (absolute, PRE_DEV, 10 bps) cost 0.020 vs limit ⅓ × 0.75 × 0.94 = 0.235 ✅.
SPA vs SPY (excess, family = this one spec, B = 5000): PRE_DEV p(SPA_c) = 0.32 (mean excess +0.9%/yr;
vol-matched p = 0.002), DEV p = 1.00 (−4.9%/yr). Not a bar, but C3 does **not** show a significant
excess *return* over SPY anywhere; its PRE_DEV edge is risk-adjusted.

**Verdict: ❌ FAIL** on the pre-registered DEV non-inferiority bar (0.60 < 0.755 − 0.10 = 0.655). The
PRE_DEV bars all pass by wide margins (Sharpe 0.93 vs 0.63, max DD −16% vs −45% at 5 and 10 bps) and
the speed limit passes. No re-run, no variants (prereg §5).

**Honest reading:**
- PRE_DEV is where the rule shines, but it is the window the rule was *published on* (GTT's 2016
  write-up covers 1930s–2015), and it contains two slow, recession-led bear markets, the ideal case.
  Out of sample for our code, not for the idea.
- DEV shows the known failure mode: a fast, exogenous crash (COVID) is over before monthly
  unemployment data move, so the gate exits at the bottom and re-enters after the rebound. The
  2018-Q4 selloff plus a small UNRATE uptick above its 12-month mean also triggered a false exit.
- Overlap with R3-1 (`spy_carver`, PASS): both earn their PRE_DEV edge by leaving 2000–02 and 2008.
  C3 does it more cleanly on PRE_DEV (0.93 vs 0.77) but is clearly worse on DEV (0.60 vs 0.755). R3-1
  remains the trend-overlay candidate. A C3 re-design (e.g. a faster labour indicator) would be a
  new hypothesis with its own pre-registration, and DEV can no longer serve as evidence for it.
- Real-data look-ahead check (truncation at 6 dates incl. the 2001/2008/2020 switches) is clean; the
  gate table reproduces published UNRATE first prints (e.g. Oct-2008 6.5% as of 2008-11-07).

### Round 4: R4-1 Lazy Prices (10-K text) IC test + A1 exclusion overlay, run once 2026-10-31: ❌ FAIL

Pre-registration: `research/prereg/round4_lazy_prices.md` (committed d3d07b1 before any return
was computed; exploration track). Code: `strategies/round4_text.py`
(`QualityCoreLazyExcl`, `text_signal`, `quintile_spread`), `validation.cross_sectional_ic(horizon=)`
with a Newey-West `t_nw`; runner `scripts/round4_lazy_prices.py`. Results pickle:
`~/alpha-bot/data/cache/round4_lazy_prices_results.pkl`.

**Spec:** signal = `cos_tfidf_1a` (fallback `cos_tfidf_full` when Item 1A isn't natively extracted in
both years), usable from acceptance + 1 day, stale after 456 days. Universe = v2 point-in-time top 500
(`load_universe(tag="v2")`), DEV 2016–2022, delisting haircut as A1. Signal coverage of month-end
members: 90.5% on average. Entry at the next open after each month-end.

**Run note:** the first run logged the IC and Q5−Q1 rows, then crashed in `run_dev`'s DEV clipper
(it couldn't clip the ticker → CIK map). I fixed the clipper so undated identifier lists pass
through, and resumed only the overlay with `--resume-overlay`. The IC/Q5−Q1 numbers were recomputed
identically and not re-logged. The spec didn't change. **8 registry rows** were added (N = 137 now):
IC (dev), Q5−Q1 (dev, descriptive, no Sharpe), overlay and A1-on-v2 at 5 bps (dev) and at 10/20 bps
(stress).

**(a) Monthly cross-sectional Spearman IC, top-500 v2** (bar: 3-month mean IC > 0 with Newey-West
t ≥ 2):

| Horizon | Mean IC | t (naive) | t (NW, h−1 lags) | Hit rate | Months |
|---|---|---|---|---|---|
| Next 1 month | +0.0048 | +0.81 | +0.81 | 52.5% | 80 |
| **Next 3 months** | **+0.0097** | +1.60 | **+1.20** | 61.5% | 78 |

By year (mean IC, 1-month / 3-month): 2016 +0.000 / +0.017 · 2017 +0.025 / +0.042 · 2018 +0.024 /
+0.028 · 2019 −0.004 / −0.017 · 2020 −0.012 / −0.016 · 2021 +0.010 / +0.017 · 2022 −0.014 / −0.007.
The sign is right, but **all of it comes from 2017–2018.** It's negative in 2019, 2020, and 2022.
**FAIL** (t_nw 1.20 < 2.0).

**Descriptive Q5 − Q1** (equal weight, monthly, not a bar): +0.017%/month (t = +0.11), about
+0.1%/yr, annualized Sharpe 0.04, over 80 months. Top quintile +1.149%/month vs bottom +1.132%. By
year: +0.39%/month in 2017 and 2018, and −0.34% in 2020 and 2022. The paper reports roughly
30–60 bps/month for 10-K-based sorts in the broad 1995–2014 cross-section. In our post-publication,
large-cap-only sample the spread is essentially zero.

**(b) Overlay: A1 minus the bottom text quintile vs plain A1, identical v2 data** (bar: ΔSharpe ≥
0.05 at 10 bps AND PSR(overlay − A1 daily) ≥ 0.80):

| Costs | Sharpe overlay | Sharpe A1 | ΔSharpe | PSR(diff) | CAGR overlay / A1 | Max DD overlay / A1 | Turnover/yr | SPY Sharpe |
|---|---|---|---|---|---|---|---|---|
| 5 bps | 0.616 | 0.597 | +0.019 | 0.61 | 11.7% / 11.4% | −37.3% / −38.8% | 2.04 / 2.00 | 0.686 |
| **10 bps** | **0.611** | **0.593** | **+0.018** | **0.60** | 11.6% / 11.3% | −37.3% / −38.8% | 2.04 / 2.00 | 0.686 |
| 20 bps | 0.600 | 0.585 | +0.015 | 0.58 | 11.4% / 11.1% | −37.5% / −38.8% | 2.04 / 2.00 | 0.685 |

Daily return correlation with A1 is 0.992. Per-year at 10 bps (overlay / A1 / SPY): 2016 +5.9 /
+3.8 / +11.0 · 2017 +20.9 / +24.8 / +21.7 · 2018 +6.8 / +3.8 / −4.5 · 2019 +29.1 / +32.1 / +31.1 ·
2020 +33.1 / +22.1 / +18.5 · 2021 +19.4 / +24.2 / +28.6 · 2022 −25.2 / −23.7 / −18.2. The whole gain
is 2020 (+11 points) and 2018. The overlay lost to A1 in four of seven years. **FAIL** on both
parts (ΔSharpe +0.018 < 0.05, and PSR 0.60 < 0.80).

**Reported gates (not bars, exploration):** overlay at 5 bps PSR(excess vs SPY) 0.58, **DSR
(registry rule, N = 137) 0.000**. The registry's Sharpe variance is dominated by the intraday rows,
so the expected-max hurdle is far above any daily SR here. Harvey-Liu haircut Sharpe is 0. Carver
speed limit at 10 bps: absolute PASS (0.009 vs 0.155 SR/yr), **excess basis FAIL** (0.024 vs a
0.023 limit, because the excess-vs-SPY Sharpe is only 0.09). Hansen SPA vs SPY over the A family +
R4-1 (5 strategies, B = 5,000): p(SPA_c) = 0.755.

**Verdict and lessons:**
- **The 10-K Lazy Prices signal does not work in our large-cap DEV window.** The IC is +0.01 at
  3 months with t_nw = 1.2, the long-short spread is ≈ 0, and the overlay adds +0.02 Sharpe
  (a coin flip). This is consistent with post-publication decay plus a top-500-only universe,
  and with Grinold-Kahn: IC 0.01 at about 450 names gives a long-short IR of ≈ 0.2 before
  costs, and a long-only overlay with a low transfer coefficient (~5–10% of A1's names are
  touched) gets much less.
- Not tested, and **not to be re-run as variants on DEV:** other measures or sections, the
  10-Q signal, a different cut, value weighting. Those would be new pre-registrations against a
  DEV window that has now seen this signal's returns. If text gets revisited, the honest
  routes are (i) the 10-Q data (phase 2, more frequent, the paper's stronger signal) on a fresh
  pre-registration counted as a new trial, or (ii) the ChronoBERT E2 idea (RESEARCH.md → Frontier
  AI/ML).
- Limitations: v2 adds ~39 top-500 names (mostly 2016–18) that have no CIK map and no
  fundamentals, so they carry no score (coverage 88% in 2016). The IC drops names that stop
  trading before the next price point (mild survivorship optimism, the same in every IC here).
  Q5−Q1 is equal-weight and gross of costs. Sharpe uses rf = 0.

### Round 5: R5-1 `broad_trend_sleeve` (33 ETFs, 9 groups), run once 2026-10-31: ❌ FAIL

Pre-registration: `research/prereg/round5_broad_trend.md` (commit dc88559, before any run; code
committed de9bb41 before the run). Code: `strategies/round5.py`; runner `scripts/round5_trials.py`
(one run, `--log`). **The question:** does more *breadth* help the diversifying trend sleeve
(Grinold-Kahn IR ∝ IC·√breadth; Hurst-Ooi-Pedersen: trend Sharpe rises with the number of
markets)? Same trend rule and parameters as R3-2 (1/3/6/12-month return vs T-bills, 63-day vol),
on 33 US-listed ETFs in 9 groups: US equity (SPY, QQQ, IWM, MDY), international developed (EFA, EWJ,
EWG, EWU, EWC, EWA), emerging (EEM, EWZ, FXI), the nine original sector SPDRs, real estate (VNQ),
Treasuries (SHY, IEF, TLT, TIP), credit (LQD, HYG), commodities (GLD, SLV, DBC) and USD (UUP).
Weights: Carver handcrafting on vol-normalized assets, so every group carries the same standalone
risk, inverse 63-day vol within a group, and the weight of any "off" ETF goes to T-bills. Data:
longhist Yahoo, `extend=False` (no proxies needed). **30 registry rows: 12 trials + 18 `rerun`
comparators** (R3-2 sleeve, R3-2 blend, B1 on identical windows), all with daily returns saved;
registry N = 168.

**Inceptions (Yahoo first bars, checked before registration):** every requested ETF starts before
the 2007-06 cutoff, so none was dropped. SPY 1993-01-29, MDY 1995-05-04, EWJ/EWG/EWU/EWC/EWA
1996-03-18, XL* 1998-12-22, QQQ 1999-03-10, IWM 2000-05-26, EWZ 2000-07-14, EFA 2001-08-27,
SHY/IEF/TLT/LQD 2002-07-30, EEM 2003-04-14, TIP 2003-12-05, VNQ 2004-09-29, FXI 2004-10-08,
GLD 2004-11-18, DBC 2006-02-06, SLV 2006-04-28, UUP 2007-03-01, HYG 2007-04-11 (IYR 2000-06-19 also
qualified; VNQ was preferred for its lower fee). UUP becomes eligible at the 2008-02-29 month-end and
HYG at 2008-04-30. No calendar gaps. Zero-volume bars appear only before 2004 (EWC, EWU, EWZ, EWA).
**Alpaca cross-check, DEV** (22 added ETFs, `longhist_checks.py crossval --fetch`): CAGRs agree
within ±12 bp/yr except **XLF**, where Alpaca's adjusted bars miss the 2016-09-19 XLRE spin-off
(a fake −17.8% day, −282 bp/yr). Alpaca also has a bad **EWA** print on 2019-03-06 (+10.0%, then
−9.3%). Yahoo is right in both cases (see Long price history).

**Results** (rf = 0; PRE_DEV = 2008-01-02 → 2015-12-31, DEV = 2016-01-04 → 2022-12-30):

| Window, bps | Broad sleeve CAGR / Sharpe / vol / DD | R3-2 sleeve | Broad blend | R3-2 blend | B1 |
|---|---|---|---|---|---|
| PRE_DEV, 5 | 3.4% / **0.839** / 4.1% / **−5.0%** | 4.0% / 0.679 / 6.1% / −9.2% | 5.1% / 0.703 / 7.4% / −11.2% | 5.9% / **0.748** / 8.0% / −13.6% | 7.7% / 0.598 / 14.1% / −30.4% |
| PRE_DEV, 10 | 3.2% / **0.800** / / −5.0% | 3.8% / 0.645 / / −9.2% | 4.9% / 0.682 / / −11.4% | 5.7% / 0.726 / / −13.7% | 7.6% / 0.590 / / −30.6% |
| PRE_DEV, 20 | 2.9% / 0.723 / / −5.0% | 3.4% / 0.576 | 4.6% / 0.640 | 5.3% / 0.684 | 7.3% / 0.572 |
| DEV, 5 | 2.8% / **0.902** / 3.1% / −6.1% | 3.5% / 0.748 / 4.8% / −6.3% | 5.4% / 0.865 / 6.3% / −10.9% | 6.6% / 0.902 / 7.4% / −11.2% | 9.6% / 0.755 / 13.3% / −19.5% |
| DEV, 10 / 20 | 0.841 / 0.716 | 0.702 / 0.609 | 0.838 / 0.784 | 0.877 / 0.829 | 0.745 / 0.725 |

SPY B&H: PRE_DEV Sharpe 0.40, max DD −51.9%; DEV 0.67, −33.7%. Turnover per year: broad 3.3
(PRE_DEV) / 3.9 (DEV), R3-2 sleeve 4.2 / 4.5, broad blend 3.1 / 3.5, R3-2 blend 3.5 / 3.6.

**Correlations (daily, 5 bps):** broad vs B1 **0.588** PRE_DEV (monthly 0.540) and 0.655 DEV. R3-2
sleeve vs B1 0.144 and 0.301. Broad vs SPY 0.375 and 0.578. Broad vs R3-2 sleeve 0.684 and 0.645.

**Bars:**

| # | Bar | Result | |
|---|---|---|---|
| 1 | PRE_DEV Sharpe ≥ R3-2 + 0.05 at 5 and 10 bps | 0.839 vs 0.729; 0.800 vs 0.695 | ✅ |
| 2 | PRE_DEV max DD ≤ R3-2's + 3 pp | −5.0% vs −12.2% (both costs) | ✅ |
| 3 | Correlation with B1 < 0.5 | **0.588** | ❌ |
| 4 | Speed limit, absolute, 10 bps | 0.079 vs 0.220 (DEV 0.125 vs 0.241) | ✅ |
| 5 | DEV Sharpe ≥ R3-2's − 0.10 | 0.902 vs 0.648 | ✅ |
| S | Secondary: blend Sharpe > R3-2 blend's (PRE_DEV 5 and 10), DEV ≥ −0.10 | 0.703 vs 0.748; 0.682 vs 0.726; DEV 0.865 vs 0.802 | ❌ |

**Verdict: ❌ FAIL** on bar 3. The secondary blend comparison also fails. No re-run, no variants
(prereg §5).

**Reported gates (not bars):** SPA vs SPY on excess returns over the family {broad, broad blend,
R3-2 sleeve, R3-2 blend, B1}: p(SPA_c) = 1.00 on PRE_DEV and on DEV, because every member has a
negative mean excess (broad −5.4%/yr PRE_DEV). Vol-matched: p = 0.069 on PRE_DEV (best = R3-2 blend,
t 2.0; broad t 1.4) and 0.150 on DEV. PSR(excess vs SPY) is 0.23 PRE_DEV and 0.07 DEV. DSR
(registry) ≈ 0.001. Carver ×0.75 haircut Sharpe 0.63.

**Group contributions (broad sleeve, 5 bps):**

| Group | Mean capital PRE_DEV / DEV | Share of base "on" | Return contribution %/yr PRE_DEV / DEV | Variance share PRE_DEV / DEV |
|---|---|---|---|---|
| US equity | 4.6% / 4.3% | 76% / 75% | +0.38 / +0.42 | 17% / 17% |
| Intl developed | 2.9% / 3.7% | 56% / 63% | −0.03 / +0.07 | 13% / 11% |
| Emerging | 2.2% / 2.2% | 53% / 58% | −0.01 / +0.11 | 12% / 9% |
| US sectors | 4.8% / 4.3% | 76% / 78% | +0.42 / +0.38 | 15% / 14% |
| Real estate | 3.9% / 4.0% | 75% / 67% | +0.47 / +0.11 | 16% / 14% |
| Treasuries | 35.2% / 20.3% | 89% / 51% | +0.84 / +0.35 | 3% / 4% |
| Credit | 12.9% / 10.9% | 80% / 67% | +0.85 / +0.38 | 11% / 17% |
| Commodities | 2.8% / 3.2% | 48% / 59% | +0.24 / +0.26 | 9% / 7% |
| USD | 6.5% / 9.4% | 52% / 58% | +0.12 / +0.40 | 5% / 7% |
| CASH (off weight) | 24.1% / 37.3% | | +0.09 / +0.51 | 0% |
| Total (residual = costs, open fills) | | | 3.44 / 2.82 (+0.08 / −0.17) | |

Equal *standalone* risk per group means **73% of the PRE_DEV variance came from the five
equity-like groups** (their composites correlate 0.84 with each other, and 0.79–0.99 with SPY).
SHY makes up 72% of the Treasury group's capital (inverse vol), so the Treasury group carries little
duration.

**Crisis returns (5 bps; 2008 is measured from the 2008-01-02 close):**

| Episode | Broad | R3-2 sleeve | Broad blend | R3-2 blend | B1 | SPY |
|---|---|---|---|---|---|---|
| 2008 | +1.7% | **+12.4%** | −7.8% | −5.3% | −21.6% | −36.3% |
| 2011 | +2.3% | +9.3% | +0.7% | +3.1% | −1.7% | +1.9% |
| 2011-07-07 → 10-03 | −2.5% | +3.6% | −8.6% | −7.3% | −15.2% | −17.5% |
| 2015 | −0.6% | −3.5% | 0.0% | −1.4% | +1.2% | +1.2% |
| 2015-08-10 → 09-29 | −1.7% | −2.0% | −4.1% | −4.7% | −7.9% | −9.1% |
| 2018-Q4 (10-01 → 12-31) | −1.6% | −2.8% | −5.3% | −6.7% | −11.7% | −13.5% |
| 2018-09-20 → 12-24 | −1.8% | −2.9% | −6.6% | −8.2% | −14.9% | −18.7% |
| 2020 | +1.5% | +6.6% | +4.6% | +8.7% | +9.5% | +18.3% |
| COVID 2020-02-19 → 03-23 | −4.8% | −0.5% | −10.5% | −9.6% | −19.1% | −33.4% |
| 2022 | −0.1% | −0.5% | −5.5% | −7.6% | −15.5% | −18.2% |
| 2022-01-03 → 10-12 | +0.9% | −0.6% | −6.1% | −9.2% | −18.8% | −24.1% |

**Diagnostics (descriptive, same run, nothing logged):**
- **Breadth added no independent bets.** The participation ratio of the correlation-matrix
  eigenvalues (an "effective number of bets") is 2.83 for R3-2's 6 ETFs vs 2.68 for all 33 ETFs (2.72
  for the 9 group composites) on 2008-05 → 2015, and 3.27 vs 3.20 (2.91) on DEV. The fundamental law's
  breadth counts *independent* bets, and the 27 added ETFs are mostly more equity beta.
- **The rf = 0 convention flatters a half-cash book.** Sharpe on returns *in excess of T-bills*:
  broad 0.780 vs R3-2 sleeve 0.639 on PRE_DEV (the gain holds, +0.14), but 0.546 vs 0.516 on DEV
  (+0.03, vs +0.15 at rf = 0). The broad sleeve holds 24% CASH plus about 25% SHY on PRE_DEV (37%
  and about 14% on DEV).
- A real-data truncation check (2008-02, 2008-09, 2008-10, 2011-08, 2015-08, 2018-12, 2020-03,
  2022-06) is clean. B1's weights on the extend=False panel equal those on the registered
  extend=True panel from 2007 on (max difference 3e-15).

**Honest reading:**
- **The breadth hypothesis failed in the way bar 3 was written to catch.** Equal risk per group,
  with 5 of 9 groups equity-like, moves the sleeve's risk from bonds, gold and commodities to equity
  trend: correlation with B1 goes from 0.14 to 0.59. A sleeve meant to diversify B1 now mostly
  repeats it.
- The standalone Sharpe gain (+0.16 PRE_DEV, about +0.14 net of T-bills) is real on this window. But
  it doesn't come from breadth. It comes from a lower-vol mix of short Treasuries and credit (LQD/HYG
  contributed as much as all Treasuries) with smaller drawdowns. Where the bot needs the sleeve,
  inside the B1 blend and in fast equity crashes, it is **worse**: blend 0.703 vs 0.748, 2008 −7.8% vs
  −5.3%, COVID −10.5% vs −9.6%. Its crisis alpha shrank (2008 +1.7% vs +12.4%, 2011-08 −2.5% vs
  +3.6%) because Treasuries get 1/9 of the risk budget instead of R3-2's 1/3 (IEF + TLT), mostly as
  SHY, and gold 1/27 instead of 1/6. It did better in the slow
  2022 bear (+0.9% vs −0.6%), where USD (+2.1 points in 2022) did the work.
- **Decision:** the R3-2 sleeve stays as the trend sleeve in R4-1 / R3-2. Nothing in the paper
  slots changes.
- Side finding for R3-2: its Sharpe from 2008-01 is 0.679 vs 0.817 from 2007-02. The first 11
  months (gold and the H2-2007 bond rally) are worth 0.14 of Sharpe, so R3-2's registered window was
  a favorable start.
- **Lessons for any future breadth idea** (each would be a new pre-registration; PRE_DEV 2008–2015
  and DEV have now been seen for these ETFs, so neither can be the evidence): (i) nest the groups
  (one equity super-group with country/sector sub-groups) so breadth diversifies *within* the equity
  bet instead of adding to it; (ii) count effective bets, not tickers, before expecting the
  fundamental law to help; (iii) the return sources that would add real breadth (currency long/short,
  commodity sectors, short trend legs) mostly aren't available long-only in US ETFs.
- Limitations: an 8-year PRE_DEV window with one credit recovery and a secular bond bull; the
  group taxonomy and VNQ-over-IYR are judgment calls; the ETF menu was chosen in 2026 (all 33 still
  trade, so it has mild survivorship); 33 positions of about 1% each need fractional shares in a
  small account; Sharpe uses rf = 0 (see above).

**Crash rehearsal** (`scripts/stress_rehearsal.py --set round5`; `reports/stress/broad_trend_sleeve.md`,
`b1_broad_blend.md`; report only, not trials, nothing logged). Data: 1980–2022 on longhist
`extend=True`. Before ~1993 the sleeve is mostly an SPY/IWM trend book (VFINX/NAESX NAVs, plus QQQ
from 1985, TLT 1986, IEF/SHY 1991), and the rest enter at inception. Synthetic shocks hit all 23
equity-like ETFs. That is harsher than the round-4 rehearsals, which shocked only SPY and EFA, so
the shock rows aren't like-for-like with `b1_trend_blend.md`.

| Curve | Full CAGR / Sharpe (rf 0) / Sharpe (excess of T-bills) / Max DD | 1987 | 2000–02 | 2008 GFC | COVID | 2022 bear | p99 DD 1y / 3y |
|---|---|---|---|---|---|---|---|
| Broad sleeve (from 1981) | 7.1% / 1.24 / 0.54 / −13.7% | −9.2% | +16.8% | +4.9% | −4.8% | +0.9% | −14.0% / −16.6% |
| R3-2 sleeve (from 1981; recomputed here, descriptive) | — / 1.02 / 0.45 / — | | | | | | |
| Broad blend (from 1980) | 8.4% / 0.98 / 0.50 / −20.1% | −19.0% | −8.5% | −12.3% | −10.5% | −6.1% | −20.2% / −26.7% |
| R3-2 blend (round-4 report) | 8.7% / 0.96 / — / −21.4% | −19.6% | −9.1% | −11.6% | −9.6% | −9.2% | −20.8% / −27.2% |
| SPY | 10.2% / 0.62 / — / −55.2% | −32.9% | −47.2% | −54.8% | −33.4% | −24.1% | −38.9% / −49.1% |

- **rf = 0 again inflates the cash-heavy sleeves:** at 5–8% T-bill yields in 1980–2000, a book that's
  half T-bills and SHY earns a high rf-0 Sharpe without timing anything. In excess of T-bills, the
  broad sleeve is 0.54 vs R3-2's 0.45 over 1981–2022 (0.98 vs 0.75 on 1993–2015, 0.22 vs 0.16 on
  1980–92, 0.54 vs 0.52 on DEV). That's a standalone gain like the PRE_DEV one; it doesn't change
  the bar-3 failure.
- The blends are near-identical over 43 years (broad 0.98 vs R3-2 0.96, max DD −20.1% vs −21.4%).
  The broad blend lost less in 2022 (−6.1% vs −9.2%) and slightly more in 2008 and COVID. 1987 is
  still the worst episode for both.
- Equity gap shocks (all equity ETFs): −20% gap → sleeve −7.0 to −8.6% impact, blend −13.2 to −13.8%.
  Recovery after a −20% gap in 2017 took 652 sessions for the sleeve (SPY 476), because it de-risks and
  then re-enters slowly. Flash crashes on a fill day *helped* by +0.8 to +3.3% (month-end buys at
  the crashed open), the same open-fill caveat as round 4.
- Draft demotion bands (p99): sleeve −8.3% in a quarter, −14.0% in a year, −16.6% over three years.
  Blend −12.4% / −20.2% / −26.7%.
### FR-X4 geographic lead-lag (exploration, DEV, run 2026-10-31): FAIL

**❌ FAIL on the pre-registered IC bar.** Pre-registration `research/prereg/explore_geo_leadlag.md`
(committed before any data was fetched; one dated pre-result amendment defining "US address" by EDGAR
state code). Code: `data/geo.py`, `strategies/explore_geo.py` (`geo_leadlag`, comparator
`ew_universe_v2`), runner `scripts/explore_geo_leadlag.py`; results pickle
`~/alpha-bot/data/cache/explore/geo_leadlag_results.pkl`. Run once; 6 registry rows; registry N = 162
by the DSR rule (182 rows).

- **Setup.** v2 top-500 for both focal stocks and the peer pool (no top-1000 build is cached, so
  fewer peers per metro: reduced power). HQ = business address in each 10-K's SEC header: 7,771
  10-Ks for 923 CIKs, 0 fetch errors; usable from acceptance + 1 day to the next 10-K (≤ 456 days).
  ZIP → CBSA: ZCTA 6,747, place 576, ZIP3 18, unmapped 430 (mostly foreign HQs: Ireland, Bermuda,
  Switzerland, UK, Canada, Israel; plus a few US addresses outside any CBSA or with a country code).
  SIC-2 from the same header (none missing). Signal at each month-end = equal-weight past-month
  return of ≥ 5 *firms* in the same CBSA with a different SIC-2 (share classes = one firm). 40 v2
  names were added to the CIK map from `data/delisted`; 23 of 1,030 DEV members have no CIK chain
  (foreign private issuers, FRC/SBNY).
- **Coverage.** 88.7% of month-end members have a CBSA and SIC-2; **60.6% have a signal** (by year
  58–65%); ~300 names per month in the IC (min 279). Top metros (covered stocks per month, mean
  peers): New York 57 (52), San Francisco 36 (26), San Jose 34 (25), Chicago 23 (21), Houston 21
  (16), Boston 19 (16), Dallas 14 (13), Seattle 13 (12), Washington DC 13 (11), Minneapolis 12 (10),
  Atlanta 10, Los Angeles 9, Philadelphia 8, Miami 6, Denver 6.
- **(a) IC (primary).** Lag-1 Spearman IC vs next-month return (open → open), 80 months
  2016-03 → 2022-11:

  | | mean IC | t | t NW(3) | hit rate |
  |---|---|---|---|---|
  | all | **+0.0172** | +1.62 | **+1.69** (bar 2.0) | 56% |
  | 2016 (10 mo) | −0.0316 | −1.09 | −1.46 | |
  | 2017 | −0.0052 | −0.17 | −0.18 | |
  | 2018 | +0.0386 | +1.22 | +1.36 | |
  | 2019 | +0.0008 | +0.04 | +0.05 | |
  | 2020 | +0.0392 | +1.45 | +2.01 | |
  | 2021 | +0.0394 | +1.49 | +1.71 | |
  | 2022 (10 mo) | +0.0341 | +1.05 | +1.03 | |

- **Descriptive Q5 − Q1** (equal weight, monthly, gross): +0.67%/month, t 2.22 (NW 2.12), ≈ +7.9%/yr,
  Sharpe 0.86; top quintile +1.47%/month, bottom +0.80%, all covered names +1.17%. Per year
  (%/month): 2016 −1.02, 2017 −0.01, 2018 +1.26, 2019 −0.31, 2020 +2.24, 2021 +1.14, 2022 +1.21.
  The rank IC is weaker than the quintile spread because the signal is nearly constant inside a
  metro (82% of its cross-sectional variance is between metros), so ~300 names are really ~19
  clusters, and the quintile sort only trades the extreme metros.
- **(b) Top-quintile portfolio** (enter top 20%, keep while top 40%, EW, monthly, 2016-03-31 →
  2022-12-30, same dates for all):

  | | Sharpe | CAGR | Max DD | turnover |
  |---|---|---|---|---|
  | `geo_leadlag` @5 bps | **0.770** | 15.1% | −34.3% | 14.2×/yr |
  | `geo_leadlag` @10 bps | 0.737 | 14.3% | −34.3% | 14.2×/yr |
  | EW universe @5 bps | 0.621 | 11.1% | −37.0% | 1.0×/yr |
  | EW universe @10 bps | 0.619 | 11.0% | −37.0% | 1.0×/yr |
  | SPY buy-and-hold | 0.686 | 11.7% | −33.8% | |

  PSR(daily excess vs SPY) 0.889 at 5 bps (0.837 at 10), excess Sharpe 0.47; vs the EW universe
  PSR of the daily difference 0.949 (0.911 at 10 bps), correlation 0.96; beta 1.07, alpha +2.7%/yr.
  Carver speed limit: absolute PASS (0.067 vs 0.201 SR/yr), **excess FAIL** (0.188 vs 0.142).
  Hansen SPA vs SPY p 0.109. DSR (N = 162) 0.002; Harvey-Liu BHY-haircut excess Sharpe 0.00.
  Per year @10 bps (geo / EW / SPY): 2016 +12.6 / +12.4 / +11.0%; 2017 +19.3 / +19.5 / +21.7%;
  2018 −4.8 / −7.8 / −4.5%; 2019 +32.5 / +29.4 / +31.1%; **2020 +35.6 / +26.1 / +18.5%**;
  2021 +23.3 / +21.7 / +28.6%; 2022 −12.8 / −17.7 / −18.2%.
- **Diagnostics (descriptive, not trials).** The book holds ~75 names in ~9 metros; the largest metro
  is ~35% of it (max 63%). San Jose or San Francisco is the largest metro in 49 of 82 months, and
  2020 (when the book leaned on the Bay Area, 42% average top-metro share) supplies +17 pp of the
  excess over SPY. San Jose members are 94% tech by SIC-2 (35/36/38/48/73), San Francisco 57%, Boston
  49%, so in those metros the "other-industry" peers are still largely tech: part of the signal is
  sector co-movement, not geography.
- **Verdict:** FAIL (bar (a)). Not "promising" either: that needed (a) plus the excess speed limit,
  which also failed (PSR ≥ 0.80 and beating the EW universe did hold). Directionally consistent with
  PST (positive IC in 5 of 7 years, spread of the paper's size), but not significant at our breadth,
  and the portfolio edge is concentrated in one year and one region. Not deployable; no confirmation
  pre-registration from this DEV window.
- **Limitations:** top-500 peer pool instead of the brief's top-1000 (fewer peers, ~40% of members
  without a signal); SIC-2 is a coarse and partly misleading sector split (tech spans 35/36/38/48/73);
  one fixed CBSA delineation (March 2020) for all of DEV; Census ZCTAs ≠ USPS ZIPs (unique and PO-box
  ZIPs go through the place or ZIP3 fallback); the header's business address is the filer's
  registered address, which for a few holding companies isn't the operating HQ; the IC drops names
  that stop trading before the next price point (as every IC here); Q5 − Q1 is gross and long-short.

## Strategy evidence: what actually beats the market

**Researched:** 2026-10-31 · **Audited 2026-11-01** against primary sources (grades: **[A]** replicated, net of
costs, out of sample; **[B]** one credible study, gross or in-sample; **[C]** unverified, abstract-only or blog;
details in `research/audit/2026-11_literature_strategy_audit.md`) · re-check yearly

- **Profitability/quality: the best-supported stock signal [B, replicated gross].** Novy-Marx (JFE 2013): gross
  profits ÷ assets has "roughly the same power as book-to-market"; US 1963–2010, value-weighted quintile spread
  0.31%/month (t = 2.49), gross, long-short. It also holds in one pooled sample of 18 developed markets
  (1990–2009). Novy-Marx & Medhat (NBER w33601, 2025) find profitability subsumes "quality" (QMJ, ROE and
  low-leverage variants) and its factor earned 30 bps/month 1963–2006 vs 60 bps/month 2007–2023, a pace they call
  unsustainable (authors are DFA-affiliated). *Audit 2026-11: corrected "19 international markets" (was a pooled
  18-market test); dropped "DFA ≈ 4.4%/yr 1982–2014" (no primary source; vendor figure).*
- **Insider buying: moderate evidence, gross [B].** Lakonishok & Lee (RFS 2001, 1975–1995): purchases informative,
  sales not, mainly in small firms. Jeng-Metrick-Zeckhauser (REStat 2003): purchases earn ≈ 40 bps/month abnormal;
  no significant difference by firm size or for top executives. Cohen-Malloy-Pomorski (JF 2012): "opportunistic"
  buys earn ≈ 82 bps/month (value-weighted), routine buys ≈ 0; the most informed are *local, non-senior* insiders.
  *Audit 2026-11: corrected "strongest for CEO buys" (contradicted by JMZ and CMP).* No net-of-cost large-cap
  test found.
- **Trend following [B; predictability contested].** Brock-Lakonishok-LeBaron (JF 1992): moving-average rules on
  the Dow 1897–1986, gross, with later decay. Moskowitz-Ooi-Pedersen (JFE 2012): 12-month time-series momentum in
  58 futures, 1985–2009, diversified Sharpe > 1 gross. Huang-Li-Wang-Zhou (JFE 2020): asset-by-asset
  predictability fails bootstrap tests, and much of TSMOM's profit is matched by a sample-mean strategy.
  *Audit 2026-11: verified (were "from memory").*
- **Support and resistance: no profitability evidence [C].** Grimes (2012) is a practitioner book, not a study.
  Chung & Bellotti (arXiv 2101.07410, 2021) and Osler (FRBNY EPR 2000, FX) find S/R levels *do* interrupt intraday
  trends somewhat, but neither tests net profits. *Audit 2026-11: the arXiv paper was cited as support for "weak";
  it actually finds an effect (untested for profit).* Use only as a backtested filter.
- **Implication (unchanged):** profitability is the core stock signal, insider buys an overlay, trend the timing
  filter. Our own tests since (A1 `quality_core`, SM-1) failed their bars, consistent with small net edges.

Sources: [Novy-Marx 2013](https://mysimon.rochester.edu/novy-marx/research/OSoV.pdf) ·
[Novy-Marx & Medhat 2025](https://www.nber.org/papers/w33601) ·
[Lakonishok-Lee 2001](https://doi.org/10.1093/rfs/14.1.79) ·
[Jeng-Metrick-Zeckhauser 2003](https://doi.org/10.1162/003465303765299837) ·
[Cohen-Malloy-Pomorski 2012](https://www.nber.org/papers/w16454) ·
[Brock et al. 1992](https://doi.org/10.1111/j.1540-6261.1992.tb04681.x) ·
[Moskowitz-Ooi-Pedersen](https://fairmodel.econ.yale.edu/ec439/jpde.pdf) ·
[Huang et al. 2020](https://ideas.repec.org/a/eee/jfinec/v135y2020i3p774-794.html) ·
[Chung-Bellotti (arXiv 2101.07410)](https://arxiv.org/abs/2101.07410) ·
[Osler 2000](https://www.newyorkfed.org/medialibrary/media/research/epr/00v06n2/0007osle.pdf)

## Reference: "Investing 101" deck (Roni's long-term approach)

**Source:** `~/Downloads/Investing 101.pptx`, by a friend of Jeff's (a software engineer
who runs a finance YouTube channel and says he's been profitable for 6 years). Read on
2026-10-31.

**Audit 2026-11-01:** grade **C**. The deck is no longer in `~/Downloads` (no copy was found on the Mac),
so this summary can't be checked against the source. The list has seven items: six research steps plus
the risk rules. Nothing in the code depends on it.

The method has six steps plus risk rules. Each is listed with how the bot could automate it:

1. **Read the 10-K:** business, risk factors, forward-looking statements, executive
   team. *Bot:* pull filings from SEC EDGAR; later, have an LLM summarize them and flag
   risks (optional, paid API).
2. **Earnings calls:** are risks materializing, are promises being kept, did the company
   beat expectations? *Bot:* earnings surprise data, plus an optional LLM read of
   transcripts.
3. **Balance sheet:** cash, short- and long-term investments, short- and long-term debt,
   and "more debt than assets?" *Bot:* EDGAR XBRL facts, e.g. a debt-to-assets screen.
4. **Income statement:** revenue, cost of revenue, R&D, net income. *Bot:* XBRL facts,
   e.g. gross profitability and growth. This lines up with the strongest academic factor.
5. **Insider buying** (openinsider.com): *Bot:* SEC Form 4 open-market purchases. Has
   moderate evidence, best for smaller companies.
6. **Timing with charts** (supply/demand, support/resistance on TradingView): *Bot:* trend
   filter. The evidence for S/R is weak, so backtest it before trusting it.
7. **Risk rules:** never go all-in at first (scale in), and don't get emotionally
   attached (rules-based exits). *Bot:* already enforced by the RiskManager's position
   caps.

**Caveat:** "profitable for 6 years" isn't the same as beating SPY. 2020–2025 was mostly
a bull market. The bot will measure this approach against SPY.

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

Sources: [arkolith EDGAR API guide](https://arkolith.com/blog/sec-edgar-api-guide) ·
[edgartools docs](https://edgartools.readthedocs.io/en/latest/configuration/) ·
[Kestra companyfacts plugin](https://kestra.io/plugins/plugin-edgar/sec-edgar-xbrl/io.kestra.plugin.edgar.xbrl.companyfacts) ·
[SEC Insider Transactions Data Sets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets) ·
[Data set readme (PDF)](https://www.sec.gov/files/insider_transactions_readme.pdf) ·
[EDGAR daily index](https://www.sec.gov/Archives/edgar/daily-index/) (hands-on, 2026-10-31)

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

## Alpaca paper trading: keys and simulation limits

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31

- Paper and live accounts have **separate API keys**, and every new paper account needs
  its own keys. The paper endpoint is `https://paper-api.alpaca.markets`;
  `alpaca-py`'s `paper=True` sets it for you.
- **How fills differ from reality:** orders fill only when marketable. About 10% of fills
  are randomly partial. Paper does **not** model market impact, latency slippage, queue
  position, price improvement, regulatory fees, or **dividends**. Paper-only accounts
  get IEX data only. *Implication:* our own backtester must add slippage and fees, and
  we compare paper results against SPY *price* return, or we add dividends back
  ourselves.
- To reset, create a new paper account from the account-number menu, or delete one under
  Account Settings.
- **Limit: 3 paper accounts per login** (plus 1 live), per an Alpaca staff forum answer.
  There's no official help page for it, so check in the dashboard. Separate logins could get more,
  and Alpaca staff say that's allowed. Initially we kept to 3 slots; on 2026-11-01 Jeff added
  slots 4–6 and 7–9 under a second and third login. (Researched 2026-10-31. Sources: [forum: 3 paper + 1 live](https://forum.alpaca.markets/t/live-trading-accounts/11141),
  [forum: more accounts request](https://forum.alpaca.markets/t/feature-request-more-paper-trading-accounts/18125))
- **Audit 2026-11-01** (A = docs + probe, B = docs, C = forum/unverified): keys, fill rules, partials,
  no dividends or fees, IEX-only: **B**. Account limit: **C**. Probe (**A**): `shorting_enabled` true and
  config `no_shorting` false, so only our own validation blocks a short. **Paper OPG (C, Alpaca staff,
  2024):** there's no auction. It fills like a market order at the opening *quote* (buy at ask, sell at bid),
  random partials apply, and the rest is **canceled 30 s after the open**. Expect shadow-test noise and
  partial legs. ([forum](https://forum.alpaca.markets/t/recently-seeing-partial-fills-on-market-opg-order-s-p500-stocks/13906))

Sources: [Alpaca paper trading docs](https://docs.alpaca.markets/us/docs/paper-trading)

## Alpaca order types for the daily run (OPG, fractional, client ids)

**Researched:** 2026-10-31 (fresh search + API probes with paper keys) · **Re-verify by:** 2027-04-30

- **OPG (market-on-open):** TIF `opg` with market or limit orders. Eligible only for the opening
  auction; anything unfilled is canceled after the open. Orders submitted **after 09:28 ET and
  before 19:00 ET are rejected**. Orders submitted after 19:00 queue for the next day's auction.
  Routed to the primary exchange, so the fill may not land exactly at 09:30.
- **Fractional / notional orders support TIF `day` only.** `opg`, `cls`, `gtc`, `ioc`, and `fok` are
  not supported. *Implication:* the engine sends the whole-share part as OPG and any fractional
  remainder as a `day` market order, which queues pre-market and fills at the open (in the
  continuous market, not the auction). The shadow test measures both legs against the official open.
  *Unverified until the first execute run:* that a pre-market fractional `day` order is accepted.
  If it's rejected, the run alerts, repair retries the next day, and `--order-style opg_whole`
  turns the fractional leg off.
- 2026-10-31 (no new search): the paper slots now send both legs as **limit** orders (collar policy:
  OPG limit = limit-on-open for whole shares, `day` limit for the fractional leg). The docs above say
  OPG takes market or limit orders; whether a pre-market fractional `day` *limit* is accepted, and
  how the paper simulator fills a limit-on-open, are unverified until the first execute run.
- `client_order_id`: optional. Orders can be fetched by it (`/orders:by_client_order_id`). The docs
  page didn't state a length limit or the duplicate behavior. From memory (unverified), it's ≤ 128
  chars and duplicates are rejected with HTTP 422 "client_order_id must be unique". The engine
  handles both: it looks the id up before and after errors, and uses ids ≤ 40 chars.
- **Bars API probe:** `end` as a plain date is **inclusive**. A range ending *today* returns
  HTTP 403 on the free SIP plan (recent data), so the live run requests bars through the decision
  date `t` (the previous session).
- alpaca-py 0.44: `Sort` lives in `alpaca.common.enums`, not `alpaca.trading.enums`. With
  `raw_data=True` every call returns dicts, which also avoids the `TXSE` exchange-enum crash in
  `get_all_assets`.
- Paper account probe (2026-10-31): margin multiplier 4 (`buying_power` 4× cash). The engine uses
  `non_marginable_buying_power` and its own cash check, so it never borrows.
- **Audit 2026-11-01** (docs + read-only probes; grades and detail: `research/audit/2026-11_data_broker_ops_audit.md`):
  OPG and CLS cutoffs and auction-only cancellation **B**. Early-close CLS cutoff isn't documented (C); the lab
  skips early closes (2026-11-27 and 12-24, calendar **A**). Fractional orders `day`-only **B**; the test symbols
  are `fractionable` (**A**). A pre-market fractional `day` *limit* is still unverified until 2026-11-02.
  **Missed rule (B):** outside market hours, a second fractional *sell* of the same symbol is rejected if it
  could go short, and any *notional* sell after a sell is rejected. Qty sells summing to at most the
  position are fine, and that's what the engine sends. Never make the fractional leg `notional`.
  `client_order_id` ≤ **128** chars (**B**, API reference). Duplicate-id text is still C, but the adapter
  looks the id up anyway. SIP `end`=today returns 403 even on a Sunday (**A**); the loader clips to now − 16 min.

Sources: [Orders at Alpaca](https://docs.alpaca.markets/docs/orders-at-alpaca),
[Fractional trading](https://docs.alpaca.markets/docs/fractional-trading),
[POST /v2/orders reference](https://docs.alpaca.markets/reference/postorder),
[Working with /orders](https://docs.alpaca.markets/docs/working-with-orders), alpaca-py 0.44
`TimeInForce` docstring.

## Broker choice: Alpaca vs IBKR vs Tradier

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31 · **Decision:** Alpaca (see ISSUES.md)

- **Alpaca:** an API-first broker with commission-free US stocks and ETFs. Paper trading is
  free and uses the same API as live; you switch by changing the API keys and endpoint.
  The official Python SDK is `alpaca-py`. The free tier allows about 200 API calls per
  minute. Paper accounts do **not** simulate dividends, which matters when comparing
  against SPY total return.
- **Interactive Brokers:** the broadest API, covering 150+ markets (stocks, options,
  futures, FX). The downside is that it needs the TWS desktop app or IB Gateway running
  for its session-based authentication, which is clunkier for a bot.
- **Tradier:** focused on options, with a subscription model (about $10/month for API
  access, $0.35 per options contract). Pricing varies by source.
- **Conclusion:** Alpaca is the best fit for a Python bot that starts with paper trading.
  IBKR is the upgrade path if we ever need futures, FX, or international markets. The
  broker sits behind the `Broker` interface, so switching later is contained.
- **Caveat:** many "best broker" rankings earn affiliate fees, so we relied on official
  docs where possible.
- **Audit 2026-11-01:** Alpaca's 200 calls/min is **A** (rate-limit header on the trading API). No
  dividends in paper is **B**. The IBKR and Tradier details are **C** (rankings only). They don't drive
  any code, so no recheck was needed.

Sources: [Alpaca paper trading docs](https://docs.alpaca.markets/us/docs/paper-trading) ·
[Alpaca Trading API](https://docs.alpaca.markets/us/docs/trading-api) ·
[alpaca-py](https://alpaca.markets/sdks/python/trading.html) ·
[broker-insight comparison](https://broker-insight.com/blog/best-brokers-for-algorithmic-trading) ·
[BrokerChooser algo brokers](https://brokerchooser.com/best-brokers/best-brokers-for-algo-trading) ·
[algodataindex](https://algodataindex.com/best/best-broker-api-for-algo-trading/)

## Alpaca market data plans (free IEX vs paid SIP)

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31

- **Basic (free, the default for paper and live):** real-time data comes from the **IEX
  exchange only**, which is about 2.5% of US equity volume. Limits are 30 websocket
  symbols and 200 historical API calls per minute. Consolidated (SIP) data is available
  only once it's 15+ minutes old; requesting fresher SIP data returns an error, so use
  `feed=iex` for that.
- **Algo Trader Plus ($99/month):** real-time data from all US exchanges, unlimited
  websocket symbols, and 10,000 historical calls per minute.
- **Implication:** free data works for **daily-bar** research and backtests (old SIP bars
  are allowed). Intraday and day-trading strategies need SIP-quality data, because IEX
  prices and volume differ from the consolidated tape. Budget for the paid plan, or
  another vendor, before running intraday strategies.
- **Audit 2026-11-01:** price, limits, and "since 2016" (that's the **SIP** history; daily SIP SPY starts
  2016-01-04) are **A** (docs, plus the `X-Ratelimit-Limit: 200` header and a 403 "subscription does not
  permit querying recent SIP data"). **Correction:** **IEX** daily bars start only **2018-11-01** (**A**).
  IEX share: SPY on 2026-10-30 was 2.47M of 77.9M shares, **3.2%**. The "2.5%" figure is C.

Sources: [Alpaca market data docs](https://docs.alpaca.markets/us/docs/about-market-data-api) ·
[Alpaca historical data guide](https://alpaca.markets/learn/fetch-historical-data) ·
[Massive vs Alpaca](https://massive.com/compare/massive-vs-alpaca) ·
[Alpaca API tutorial 2026](https://www.quantt.co.uk/resources/alpaca-api-tutorial)

## Pattern Day Trader (PDT) rule status

**Researched:** 2026-10-31 · **Audited 2026-11-01 against FINRA/SEC/Alpaca primary documents (grade A)** ·
**Re-verify by:** 2027-01-31

- The SEC approved FINRA's Rule 4210 amendments on **2026-04-14** (Release No. 34-105226, SR-FINRA-2025-017,
  91 FR 20731), effective **2026-06-04** (FINRA Regulatory Notice 26-10; interpretive follow-up Notice 26-11,
  2026-05-19). The day-trading margin provisions are deleted "in their entirety": the **pattern-day-trader label
  (defined by the 4-trades-in-5-days count) and the $25,000 minimum are gone.**
- **Replacement:** new Rule 4210(d)(2) "intraday margin deficit": checked after trades that reduce the excess over
  maintenance margin (once-a-day calculation allowed), to be met promptly and within 15 business days; repeat
  failures can bring a 90-day restriction. Maintenance margin is unchanged. A cash account (ours) never borrows.
- **Transition:** brokers that need more time may phase in over 18 months, ending **2027-10-20** (exact date,
  Notice 26-10; Audit 2026-11: was "roughly Oct 2027"), and can keep stricter house rules.
- **Alpaca:** switched live accounts on 2026-06-04 (no PDT label, no $25k minimum; margin accounts need $2,000 for
  4× intraday buying power). The account fields `daytrade_count`, `daytrading_buying_power`, `pattern_day_trader`
  and the configs `dtbp_check`, `pdt_check` were deprecated 2026-06-03 and **removed 2026-07-06** (US changelog).
  A grep of `src/`/`scripts/` finds no reads of them.
- **Implication:** regulation no longer blocks day trading in small accounts. Our day-trade labs are cash-account,
  one-round-trip-a-night auction trades, so neither the old nor the new rule binds them.

Sources: [FINRA Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10) ·
[FINRA Notice 26-11](https://www.finra.org/rules-guidance/notices/26-11) ·
[Alpaca: FINRA retires the PDT rule](https://alpaca.markets/blog/finra-retires-the-pdt-rule-introducing-alpacas-new-intraday-margin-framework/) ·
[Alpaca changelog 2026-06-03](https://docs.alpaca.markets/us/changelog/2026-06-03-pdt-651df23) ·
[Alpaca changelog 2026-07-06](https://docs.alpaca.markets/us/changelog/2026-07-06-pdt-db49dba)
