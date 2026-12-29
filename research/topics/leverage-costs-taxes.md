# Leverage, costs, taxes and leveraged ETFs

> **Last reviewed:** 2026-12-20 (weekly scout: TAF/CAT/Section 31 fees, Alpaca 605 costs, API changes, FRED access) · 2026-12-13 (ProShares closures, stock/bond/gold vol control) · **Re-verify by:** 2027-01-31 (rates, fees); 2027-03-31 (Section 31); 2027-10-15 (tick/access-fee compliance date); 2027-02-01 (LETF expense ratios); 2027-05-15 (18f-4, fund closures); 2027-10 (tax rules)
> **Grade summary:** fees/rules mostly A (issuer and regulator pages); TYD fee A since 2026-11-01 (SEC 497K); cost/turnover estimates B; execution vehicles → [research/results/execution_vehicles_2026-11.md](../results/execution_vehicles_2026-11.md)
> **Related slots:** slot5 R7-1 core_growth (LETF legs), slot1 B1 (tax drag), slots 1/5/8 live vehicle map
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Structural edges: taxes, leverage, costs, and pre-2016 stock data" and "Leveraged ETFs for the core's legs".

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
    about +6–7 bps/yr.** ✎ *2026-11-01, superseded by the execution-vehicle study*
    ([research/results/execution_vehicles_2026-11.md](../results/execution_vehicles_2026-11.md)): issuer 5-y
    tracking difference SPY −0.14, VOO −0.04, **IVV −0.02** pp/yr **[A]** (SPY = UIT: no lending, dividends held
    in cash), so the S&P leg gains ≈ 12 bps/yr, not 6–7. Live map: SPY→**IVV**, EFA→IEFA, GLD→GLDM, BIL→SGOV;
    keep IEF/TLT (cheap substitutes have ~0.63/0.94 the duration), UPRO, TMF, UGL; DBC→PDBC only if taxable (1099
    vs K-1). Net of execution ≈ +11 bps/yr B1, +10 core, +5 growth (≈ $1.1k / $1.0k / $0.5k per $1M) **[B]**.
    **EFO and TYD (R7-1) are too thin for live money ≥ ≈ $100k** (ADV $0.2M / $0.7M, opening auction on 3 / 20
    of 30 days, 15–19 bp spreads) **[A]**. Paper keeps the current symbols.
  - Keep cash in SGOV/BIL (SGOV 30-day SEC yield 3.79% on 2026-10-29, Treasury interest usually state-tax-exempt)
    rather than Alpaca's 3.56% sweep: +2–10 bps. (2026-11 study: SGOV, 0.09%, auction $40M vs BIL $12M **[A]**.)
  - SEC fee is $20.60/M of sales (from 2026-04-04; $0 before) and FINRA TAF $0.000195/share, capped at
    $9.79/trade (passed through), so about 0.3 bps/yr for B1 [A]. *Audit 2026-11:* TAF is **paused 2026-10-01 →
    12-31** (SR-FINRA-2026-021); ~~2027: $0.000232/share, cap $11.61~~ ✎ 2026-12-29: 2027 and 2028 stay at $0.000195 / $9.79;
    $0.000232 / $11.61 starts in 2029 (SR-FINRA-2026-020, scout 12-20 item 1).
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

## Leveraged ETFs for the core's legs (funds, fees, inception, data quality)

**Researched:** 2026-11-01 (fresh web search + Yahoo chart API; nothing on this was in RESEARCH.md) ·
**Re-verify by:** 2027-02-01 (expense ratios, waivers and fund closures change).

| Leg | Fund (multiple) | Inception | Expense ratio | Notes |
|---|---|---|---|---|
| SPY | UPRO ProShares UltraPro S&P500 (3×) | 2009-06-23 | **0.88%** gross = net (Audit 2026-11: was "0.89/0.91%") | ≈ $5.2B; swaps + E-minis + stocks; SSO (2×, 0.84% net) from 2006-06-19 |
| EFA | EFO ProShares Ultra MSCI EAFE (2×) | 2009-06-02 | 1.28% gross, 0.95% net (waiver to 2027-09-30) | AUM ≈ $25M, thin trading; total-return swaps on EFA, no futures |
| IEF | TYD Direxion Daily 7-10Y Treasury Bull 3X | 2009-04-16 | ≈ 1.06–1.08% net (third-party; issuer page not fetchable, unverified) ✎ 2026-11-01: **1.08% gross / 1.07% net** (incl. 0.12% AFFE, cap to 2027-09-01; SEC 497K 2026-02-27) **[A]** | small, thin; UST (ProShares 2×, 0.95% net, ≈ $16M) from 2010-01-19 |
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

## Weekly research scout 2026-11-15 (focus: risk / allocation / trend / vol targeting / leveraged ETFs)

**Researched:** 2026-11-15 by the weekly scout (fresh search). RESEARCH.md was checked first: vol targeting, trend,
GEM/GTAA, stacking and LETF fees are covered and inside their re-verify dates, and the SPY-timing and ETF-allocation
families are saturated (gap-analysis-2026-11). So this pass looked for what changes the risk of the books we run
(slots 1, 5, 8, 9). **Re-verify by:** 2027-05-15 (rule 18f-4 status, fund closures); C items whenever full texts can
be read. **Access limit this run:** the sandbox reached sec.gov, federalreserve.gov and FRED but not SSRN, arXiv, NBER,
journals or university pages. Every academic item below is therefore abstract or snippet level, graded **C**, and
cannot drive a draft.

1. **Rule 18f-4 caps new leveraged ETFs at 2×; our 3× funds are grandfathered and can't be replaced [A].**
   - *Source (primary, read):* SEC adopting release IC-34084 (2020), rule text 18f-4(c)(5), and the staff letter of
     2025-12-02 to Practus LLP for Themes ETF Trust (one of nine near-identical letters; this one covers the "Leverage
     Shares 3X Long" single-stock series). Regulator documents, US 1940-Act funds; costs and sample period don't apply.
   - *What it says:* a fund's VaR may not exceed 200% of its designated reference portfolio. For a fund that tracks a
     multiple of an index, that index **must** be the reference, so new funds can offer at most 2×. Funds that were
     in operation on **2020-10-28** and disclosed a multiple above 2× are exempt only while they **don't change their
     index or raise their multiple**, and they must disclose that they aren't subject to the limit. The release
     expects the number of above-2× funds "may fall over time" because the exemption never covers a new fund. In the
     2025-12-02 letters the staff said it would not review the new 3× filings until the funds were revised to 2× or
     withdrawn.
   - *For slot5 (R7-1):* UPRO, TMF and TYD (all 2009) are grandfathered 3× funds. If a sponsor closes one, no new 3×
     fund on the same index can launch. The substitutes are 2× funds (SSO, UBT, UST; table above), which need more
     capital for the same exposure under the 2.5 gross cap. EFO is 2×. UGL is 2× and a commodity pool, so 18f-4
     doesn't apply to it. An EDGAR full-text search (form 497, 2025-01-01 → 2026-11-15) found no liquidation
     supplement naming any of the five funds. The hits were full prospectuses and SAIs with generic "may liquidate"
     wording. TYD's 497K of 2026-02-27 shows it active at 1.07% net. TYD (≈ $0.7M/day) and EFO (≈ $0.2M/day) are
     the likeliest closure candidates because they are small and thin. *2026-11-18 (fresh FTS queries):* a 497
     search can't see UGL: it is a commodity pool (ProShares Trust II) that files 424B3 supplements and 8-Ks, never
     497. A 497/497K/424B3/8-K search 2024-12-18 → 2026-11-18 (fund name AND liquidation words) found only annual
     prospectuses (UGL: Trust II 424B3s each March; TMF also appears in GraniteShares filings). The weekly check is
     `scripts/fund_closure_watch.py`. FTS accepts a quoted phrase AND an `(a OR b OR "c d")` group.
   - *Code:* `strategies/round7.py` → `growth_weights(..., available=)` moves a leg back to 1× when its fund has no
     price. A closure would therefore cut feasible leverage on that leg rather than break the run. Two things are
     **unverified**: whether the live data path gives NaN (not a stale last price) for a delisted symbol, and how the
     broker treats a position in a liquidating fund. Backlog item added in ISSUES.md. No strategy or parameter
     changed.
2. **Fed Financial Stability Report, 2026-11-13 [A for what it reports; C for any implication].**
   - *Source (PDF, read):* equity valuations stay elevated (forward P/E well above its median; the earnings-yield-minus-real-10y
     gap is near the low end of its range). The Treasury term premium rose notably above its median. Swaption-implied
     rate volatility is above its median, while equity implied volatility is below its median. Equity-linked leveraged
     and inverse ETPs now hold more than **$170 bn** in net assets, and the report says their daily rebalancing can
     amplify declines. The most-cited risks in the NY Fed's dealer survey are an AI-led equity correction, a further
     rise in long-dated yields, cyberattacks and fiscal sustainability.
   - *For us:* this is not a forecast; macro predictors fail out of sample (RESEARCH.md conclusion 16). It names the
     scenario that hurts slot5 most: a **joint stock and long-bond sell-off** like 2022, where UPRO, TMF and TYD fall
     together. The core's monthly trend sleeve leaves bonds only after a bond downtrend has formed. slot8 carries
     that risk at 1×, slot5 at up to 2.5× gross. R8-BEAR's grade-A drawdown result for the core covers stock bear
     markets, and 2022 is the one DEV example of a joint sell-off. Nothing to change (hands-off, no loss-based
     pauses). The weekly review should read slot5's 2022-type exposure from the forward record rather than from
     history. The LETP note matters for the day labs (slot4/7 enter late in the day): LETF rebalancing flows are
     concentrated near the close [C].
3. **Vol-managed portfolios after costs [C, abstracts only].**
   - Barroso-Detzel (JFE 140(3) 2021): after transaction costs, vol-managing factors other than the market gives
     ≈ zero alpha and a lower Sharpe; the vol-managed **market** keeps its alpha after costs.
   - Wang-Yan (JBF 131, 2021, 106198): scaling by downside volatility beats scaling by total volatility in spanning
     tests, including real-time ones (results tables not read).
   - *For us:* consistent with B1 being the only cost-viable form (market-level vol scaling, conclusion 8). A
     downside-vol B1 would be one more trial in the exhausted SPY-timing family (~320 rows, holdout look #1 failed).
     Not drafted.
4. **Long-horizon LETF papers of 2026 [C, snippets only].** Forsyth-van Staden-Li (2026-03, dynamic LETF allocation
   with neural-network policies); "A Levered ETF Anomaly Explained" (arXiv 2604.27287, 2026-04-30: the long-horizon
   gap depends on index return, volatility and horizon); Trainor (JRFM 19, 2026: daily LETFs beat their multiple in
   high-return, low-volatility regimes). All three describe the volatility drag that `data/levered.synthetic_fund`
   already compounds exactly. No change.
5. **Trend following in 2026 [C, trade press].** The SG Trend Index was ≈ +15.8% YTD at the end of September 2026
   (TTU and ATS month-end reports), after −4% in 2023 and losses in H1 2025. A BarclayHedge estimate shows +12.4% YTD
   at 2026-11-05 (unverified). The worry that trend has been dead since 2022 looks premature, but one year is noise.
   The core's trend sleeve is unchanged.

**Drafts queued: none.** No in-scope, untested idea graded A or B came up. The A item is a vehicle and operations risk,
not a return hypothesis, and the B-candidate papers could not be read past their abstracts.

Sources: [SEC IC-34084 adopting release (rule 18f-4)](https://www.sec.gov/files/rules/final/2020/ic-34084.pdf) ·
[SEC press release 2020-269](https://www.sec.gov/newsroom/press-releases/2020-269) ·
[Staff letter 2025-12-02, Themes ETF Trust](https://www.sec.gov/Archives/edgar/data/1976322/000000000025011181/filename1.pdf) ·
[Staff letter 2025-12-02, ETF Series Solutions](https://www.sec.gov/Archives/edgar/data/1540305/000000000025011190/filename1.pdf) ·
[TYD 497K 2026-02-27](https://www.sec.gov/Archives/edgar/data/1424958/000119312526078521/d33665d497k.htm) ·
[Fed FSR November 2026](https://www.federalreserve.gov/publications/files/financial-stability-report-20261113.pdf) ·
[Barroso-Detzel (RePEc)](https://econpapers.repec.org/RePEc:eee:jfinec:v:140:y:2021:i:3:p:744-767) ·
[Wang-Yan (RePEc)](https://ideas.repec.org/a/eee/jbfina/v131y2021ics0378426621001576.html) ·
[arXiv 2604.27287](https://arxiv.org/html/2604.27287v1) · [Trainor JRFM 2026](https://mdpi-res.com/d_attachment/jrfm/jrfm-19-00020/article_deploy/jrfm-19-00020.pdf) ·
[TTU September 2026 report](https://www.toptradersunplugged.com/trend-following-performance-report-september-2026/) ·
[BarclayHedge SG Trend](https://portal.barclayhedge.com/cgi-bin/indices/displayHfIndex.cgi?indexCat=SG-Prime-Services-Indices&indexName=SG-Trend-Index)

## Weekly research scout 2026-12-13 (focus: risk / allocation / trend / vol targeting / leveraged ETFs)

**Researched:** 2026-12-13 by the weekly scout (catch-up run; fresh search, RESEARCH.md checked first: vol targeting,
trend, GEM/GTAA, risk parity, LETF fees and rule 18f-4 are covered and fresh). **Re-verify by:** 2027-05-15 (fund
closures). arXiv full text was readable this run.

1. **ProShares and Direxion closures: none of our vehicles [A].**
   - *Source (primary, read):* ProShares press release 2026-12-09 ("Changes to ETF lineup"). Issuer page, no sample or costs.
   - *What it says:* 11 funds close: BETE, BETH, BZQ, EMTY, EUDV, SBB, SDD, SKYU, TMDV, UBR, YXI. Last creation/redemption
     and last trading day 2027-01-05, halted before the open 2027-01-06, cash at NAV ≈ 2027-01-20 / 01-27. None of UPRO,
     UGL, EFO, SSO, UBT, UST, TQQQ, QLD is on the list (UBR ≠ UBT). Direxion's 2026 closures (10 funds, announced
     2026-03-13, closed 2026-04-10) were single-stock and crypto funds; nothing found for TMF/TYD, and no Direxion
     announcement found for 2026-12 (search, not exhaustive).
   - *For us:* no change. Closures keep hitting small niche funds, consistent with TYD/EFO (thin) being the likeliest
     of ours if any; `scripts/fund_closure_watch.py` stays the weekly check (ProShares Trust II funds such as UGL file
     8-K/424B3, not 497).
2. **Devanathan-Tzikas-Boyd, "Simple Dynamic Stock/Bond/Gold Portfolios" (arXiv 2609.07946, 2026-09-07) [B on
   drawdown control; C on beating SPY].**
   - *Source (read: main text and appendices C, E, G on arxiv.org/html):* working paper, not peer-reviewed. SPY/AGG/GLD
     + cash (fed funds), daily data 2006-01 → 2026-01, monthly rebalance, long-only, no leverage, 5 bps half-spread
     costs (Sharpe ranking unchanged at 10/20 bps; ETF expense ratios not stated). Public code (cvxgrp/simple-portfolio-code).
   - *Results (full period, CAGR/vol/Sharpe/maxDD):* SPY 10.8/19.4/0.46/55.2%; 60/40 8.1/11.3/0.56/33.7%; 50/30/20
     9.1/10.3/0.70/27.1%; 50/30/20 with vol control (scale down to 7% target, 11-day realized vol, never lever up)
     7.8/7.3/0.82/15.9%; "simple Markowitz" (EWMA 252-day-half-life return forecast, 7% vol cap, weights within ℓ1 1
     of 50/30/20) 10.4/9.3/0.91/15.8%; "Markowitz" (ridge forecast on 42 features) 11.6/9.0/1.08/18.1%, turnover 284%/yr.
   - *OOS?* No. The 7% target and the 11-day window were picked "after a modest search" on the same 2006–2026 data.
     Deflated Sharpe > 0.99 over 17 specs, but walk-forward hyperparameter selection did worse than the fixed spec
     (Sharpe 0.93 vs 1.00 over 2011–26). Best Sharpe in only 2 of 4 five-year subperiods (2011–16: 0.86 vs 0.99 for 60/40);
     the edge is largest in 2006–10 (2008).
   - *For us:* the return claim (11.6% vs SPY 10.8%) is one in-sample margin of 0.8 pp/yr, C; it does not clear the
     "beats SPY needs A" bar and sits in our saturated ETF-allocation family (gap-analysis-2026-11). The drawdown result
     (max DD ≈ 16–18% vs SPY 55%, from scaling down with short-window vol) agrees with the vol-managed-market literature
     we already rely on for B1 (conclusion 8): B. Gold as a third leg is the one ingredient our books don't share
     (UGL is only a slot5 leg). Because the spec is fully published with code, it can be frozen as-is and tracked
     forward without touching DEV or the holdout: proposed as a forward-only line in docs/BACKLOG_LATER.md (not drafted).
3. **Trend in the 2026 Q4 AI-led sell-off [C, trade press].** BarclayHedge's CTA index −0.55% in October 2026 (YTD
   +8.18%), IASG CTA index −0.63% (Institutional Investor, 2026-11-25): trend did not hedge the October equity drop.
   FTSE Russell's December note says global equities fell again in November on AI capex worries while major sovereign
   bonds rose, i.e. stock-bond diversification worked this time (no US numbers read). One-to-two-month data are noise;
   no change. It is a useful counterpoint to the 2022 joint sell-off risk noted for slot5 in the 2026-11-15 entry.

**Drafts queued: none.** One forward-only backlog line (item 2).

Sources: [ProShares 2026-12-09 release](https://www.proshares.com/press-releases/proshares-announces-changes-to-etf-lineup-2026-dec) ·
[Direxion closing ten ETFs (2026-03-13)](https://www.globenewswire.com/news-release/2026/03/13/3255820/0/en/Direxion-Closing-Ten-ETFs.html) ·
[arXiv 2609.07946](https://arxiv.org/html/2609.07946) · [Boyd project page](https://web.stanford.edu/~boyd/papers/stock_bond_gold_portfolios.html) ·
[AlphaMaven / BarclayHedge October](https://alpha-maven.com/story/managed-futures/currency-traders-help-ease-cta-losses-the-full-fx) ·
[Institutional Investor 2026-11-25](https://www.institutionalinvestor.com/index%2Ephp/article/premium/managed-futures-take-hit-are-still-track-strong-year) ·
[FTSE Russell December 2026 note](https://www.lseg.com/en/ftse-russell/market-insights/performance/december-2026)

## Weekly research scout 2026-11-22 (focus: data, broker, regulation, costs)

Catch-up run (the scheduled 11-22 run failed). Fresh search; every item below was read in its primary source. No
*Re-verify by* date in RESEARCH.md or any topic file had passed, so nothing was due for re-verification.

1. **Half-penny tick + lower access-fee caps delayed again, to November 2027 [A, SEC order].** SEC Release 34-105656
   (2026-06-11, FR 2026-06-15) extends temporary exemptive relief for amended Rules 612 ($0.005 tick for
   tick-constrained NMS stocks ≥ $1), 610(c) (access-fee cap $0.0030 → $0.0010/share) and 600(b)(89)(i)(F) to the
   **first business day of November 2027**. The first delay (2025-10-31 order) had moved them to November 2026. Reason
   given: overlapping 2026 projects (23/5 exchange trading, Rule 605). MEMX's request for a $0.0015 cap on half-penny
   names: no position taken. Context: Cboe et al. v. SEC (D.C. Cir. No. 24-1350) is pending. Sample/OOS: n/a (rule).
   **For the bot:** nothing changes in 2026–27. Our 5 bps slippage floor is far above any tick effect on the ETFs and
   large caps we trade (one cent on SPY ≈ 0.15 bp). If the rules take effect, half-penny ticks would narrow quoted
   spreads only on tick-constrained names, a small cost *reduction*; keep the floor, re-check in 2027-10.
2. **Alpaca IRA [A/B, issuer pages]:** limited-margin, no-credit IRA that can buy with unsettled proceeds; rollovers
   unclear → [alpaca-accounts-liquidity](alpaca-accounts-liquidity.md#alpaca-ira-accounts-what-an-ira-changes-for-the-bot-weekly-scout-2026-11-22).
   Alpaca changelog for 2026-11-12…20: nothing affecting us.
3. **SEC optional semiannual reporting (proposed, not adopted) [A, SEC fact sheet; B, law-firm status]** →
   [sec-edgar-data](sec-edgar-data.md#weekly-research-scout-2026-11-22-semiannual-reporting-proposal). Data-pipeline risk
   from FY2027 at the earliest; backlog line added.
4. **Kalshi crypto perpetuals (Jeff's unverified note, out of scope) [B, trade press; CFTC approval reported by The
   Block, CoinDesk, Fortune].** Confirmed: the CFTC approved KalshiEX's **BTCPERP** contract on 2026-05-29 (cash-settled
   on the CF Benchmarks BTC index, no expiry), trading from 2026-06-03; Coinbase Financial Markets got a no-action
   letter for perps the same day; more coins pending case-by-case review. Not tradable in this bot (no crypto in the
   IRA, Alpaca docs; no derivatives). Noted only for a separate funding-arb project.

**Drafts queued: none.** Nothing here is a return hypothesis; all items are cost, account or data facts.

Sources: [SEC Release 34-105656 (PDF)](https://www.sec.gov/files/rules/exorders/2026/34-105656.pdf) ·
[SEC adopting release 34-101070](https://www.sec.gov/rules/final/2024/34-101070.pdf) ·
[MEMX exemptive request](https://memx.com/insights/memx-request-for-exemptive-relief-access-fee-cap) ·
[The Block, 2026-05-29](https://www.theblock.co/news/regulation/2026-05-29-cftc-opens-door-for-crypto-perpetual-future-contracts-in-us-as-coinbase-kalshi-move-forward-403040) ·
[CoinDesk, 2026-05-28](https://www.coindesk.com/policy/2026/05/28/u-s-cftc-opens-crypto-perp-door-with-approval-of-first-regulated-firm)

## Weekly research scout 2026-12-20 (focus: data, broker, regulation, costs)

**Researched:** 2026-12-20 by the weekly scout (ISO week 51 → focus 3). RESEARCH.md checked first: no *Re-verify by*
date in the Index or any topic header had passed, so nothing was due; the items below are new facts, each read in its
primary source (FINRA rule-filing PDFs via `pdftotext`, Alpaca's fee-schedule PDF and Rule 605 CSVs, Alpaca's docs
markdown, SEC advisories) plus own read-only HTTP probes. **Re-verify by:** 2027-03-31 (Section 31 rate: changes 60 days
after the FY2027 SEC appropriation); 2027-05-15 (Alpaca 605 costs, monthly); 2028-10-31 (TAF schedule).

1. **FINRA TAF stays at 2026 rates through 2028 [A, SR-FINRA-2026-020] → ~~`paper_adjust.TAF_2027` is wrong~~ ✎ fixed (`TAF_2026` held to 2028, `TAF_STEPS` from 2029).**
   - *Source (primary, read: filing text + Exhibit 5 fee table):* SR-FINRA-2026-020 (filed Sept 2026, immediately
     effective under 19(b)(3)(A)(ii)): "from January 1, 2027 through December 31, 2028, fees would remain at 2026
     rates"; the 2027/2028/2029 steps of SR-FINRA-2024-019 move to 2029/2030/2031. Covered equity sales:
     **$0.000195/share, cap $9.79/trade in 2026, 2027 and 2028**; $0.000232/$11.61 from 2029; $0.000240/$12.05 in
     2030; $0.000249/$12.50 in 2031. Reason given: revenues above target (FINRA rebated $100m of 2025 fees, March 2026).
   - SR-FINRA-2026-021 (read): the TAF pause covers transactions **2026-10-01 → 12-31**, assessment resumes 2027-01-01
     (matches our `TAF_PAUSE`). Alpaca's fee schedule (revised 2026-12-11) shows TAF "$0 per share" now.
   - *For us:* `src/alpha_bot/monitor/paper_adjust.py` sets `TAF_2027 = (0.000232, 11.61)` for every year ≥ 2027, so
     from 2027-01-01 it would overstate live TAF by 19% (cap +$1.82). Dollar effect is tiny (a 1,000-share sale: $0.232
     vs $0.195), well under 0.1 bp/yr for every slot, but it's a wrong number in the measurement code. Fix: 2027–28 =
     2026 rates, 0.000232/11.61 from 2029 (backlog line; scouts don't edit `src/`).
2. **CAT fee: Alpaca passes through $0.000003/share now; CAT Fee 2027-1 = $0.000008 per executed equivalent share from
   January 2027 [A, SR-FINRA-2026-031 + Alpaca fee schedule].**
   - *Sources (read):* SR-FINRA-2026-031 (Dec 2026, immediately effective): CAT Fee 2027-1 replaces 2026-1
     ($0.000001), first invoice Feb 2027 for January trades, planned for six months; each of the buyer's and seller's
     executing broker pays shares × **one-third** × rate (≈ $0.0000027/share per side). Alpaca's Brokerage Fee Schedule
     (rev. 2026-12-11): equities pay SEC $0.0000206 × trade value (sells), TAF (sells), CAT $0.000003/share (buys and
     sells); "each fee type is aggregated separately at the daily, per-account level", then rounded **up** to the cent.
   - *For us:* not modeled in `paper_adjust` (documented). Size: ≤ $0.01 per fee type per trading day from the
     round-up, i.e. ≲ $5/yr for a daily-trading lab (< 1 bp/yr at $100k); keep unmodeled. Whether Alpaca's per-share
     CAT rate changes in January is not yet published (C).
3. **SEC Section 31 stays $20.60 per $1m of sales [A, SEC advisory 2026-2]; timing of the FY2027 change C.** The
   rate in force since 2026-04-04 "will remain in effect until 60 calendar days after" the FY2027 appropriation is
   enacted. Advisory 2027-1 (read) is the Section 6(b) registration fee only ($87.00/m from 2026-10-01), not Section 31.
   Search found FY2027 FSGG bills in committee and a further CR (2026-12-12) but no enacted SEC appropriation (C, not
   exhaustive), so the earliest change is late Feb 2027. *For us:* `SEC_RATE` is right; re-check by 2027-03-31.
4. **Alpaca's own Rule 605 execution-quality summaries (Aug–Oct 2026) [B: official, three months, retail-flow
   averages, regular-session market and marketable-limit orders only].**
   - *Source (primary, read):* alpaca.markets/disclosures/605-reports → monthly ZIPs (CSV + PDF) for reporter
     `APCA` (agency flow) and `ALPO` (fractional executions); first reports under amended Rule 605 (compliance
     2026-08-01). Fields: effective spread % (= 2 × |price − mid| / mid), quoted spread, % price improved, realized spread.
   - *Results (APCA, S&P 500 stocks, market orders, by notional bucket $1k–$50k):* effective spread **1.8–3.2 bp**
     (Aug 2.0–2.5, Sep 1.8–2.1, Oct 2.7–3.1), i.e. **≈ 1–1.6 bp per side**; E/Q 0.32–0.49; 95–99% of shares price
     improved; 1-min realized spread ≈ effective (little adverse selection). Non-S&P 500 stocks: effective 7–11 bp
     (≈ 4–5 bp per side) but average price $6–$35 (low-priced retail flow, not our small/mid universe). ALPO buckets
     are thin and noisy (some rows 600+ bp on a few orders): unusable.
   - *For us:* our 5 bp/side floor is ≈ 3–4× Alpaca's measured live market-order cost on S&P 500 names: conservative,
     keep it (CLAUDE.md §6 minimum). The non-S&P figure supports per-name spread costs below the top 500. Auction
     (OPG/CLS) orders are not separable in the summary, so it says nothing about our main live execution path (C).
     Useful as an external check for the GO_LIVE shadow test; a monthly archive of the summary CSV is proposed (backlog).
     ✎ 2026-12-27: built, `data/rule605.py` (summary CSV only; ZIP link format
     `files.alpaca.markets/disclosures/library/SEC+Rule+605/<APCA|ALPO><YYYYMM>.zip`, checked 2026-12-27; Oct 2026 APCA
     S&P 500 market orders $1k–$50k = 1.47 bp/side by `monthly_cost_bps`, matching item 4).
5. **Alpaca API changes Nov–Dec 2026: none breaks us [A, Alpaca changelog markdown + grep of `src/`].** Read: portfolio
   history `extended_hours`/`date_start`/`date_end` deprecated, removed **2027-05-31** (we don't call portfolio
   history yet; the planned equity-log backfill must use `start`/`end` with an explicit offset and
   `intraday_reporting`); clock `phase` gains `overnight`, calendar days gain `overnight_start/end` (v3 + broker v2;
   we use v2 trading clock/calendar); `easy_to_borrow` removed from assets (unused; `borrow_status` replaces it); orders
   gain `origin`/`broker_reason` (null for ours); global v3 stocks moved under `/v3/stocks/{feed}` (unused); new `bruce`
   overnight ATS feed; index data (SPX, VIX bars since 2026-09-21) **needs a paid subscription** (403 otherwise).
   Paper-trading page unchanged since 2026-07-07 (still no dividends, regulatory fees; conclusion 29 stands).
6. **FRED's keyless `fredgraph.csv` sits behind Akamai bot management [B, own probe 2026-12-20].** From this cloud
   session: DTB3 403 on 6/6 tries, VIXCLS 403 on 3 of 6 (`server: AkamaiGHost`, `_abck`/`bm_sz` bot cookies, "Access
   Denied"); the keyed API `api.stlouisfed.org` answers normally (400 "api_key is not set" without a key); Cboe's
   VIX_History.csv answers 307 → `cdn-api.cboe.com` 200 (requests follows it). Same symptom as the Mac's 12-20 403. No
   official FRED notice found (search: a Statalist thread ties keyless failures to the Nov 2025 API v2 launch, C).
   *For us:* `riskfree.py` already tries the keyed API first; but `longhist.Downloader.fred` (the VIX path in
   `execution/virtual.fred_vix`) uses the keyless CSV as its **primary** source, so it will fail often; the Cboe
   fallback covers VIX, nothing covers other keyless series. Backlog: keyed API first everywhere.
7. **SEC optional semiannual reporting (Form 10-S): still a proposal [C, search only].** Comment period closed
   2026-07-06 with a record ~200,000 letters (Skadden, Goodwin); no adopting release found on 2026-12-20. Nothing
   changes for EDGAR pipelines yet; [sec-edgar-data](sec-edgar-data.md) re-verify date (2027-02-28) stands.

**Network note:** lehigh.edu and dspace.mit.edu (blocked 12-13) now answer through the proxy; SSRN (Cloudflare) and
NBER (Varnish) return their own 403 to scripted fetches; not a proxy block.

**Drafts queued: none.** Every item is a cost, data or API fact; none is a return hypothesis.

Sources: [SR-FINRA-2026-020 (PDF)](https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-020.pdf) ·
[SR-FINRA-2026-021 (PDF)](https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-021.pdf) ·
[SR-FINRA-2026-031 (PDF)](https://www.finra.org/sites/default/files/2026-12/SR-FINRA-2026-031.pdf) ·
[Alpaca Brokerage Fee Schedule (PDF, rev. 2026-12-11)](https://files.alpaca.markets/disclosures/library/BrokFeeSched.pdf) ·
[Alpaca regulatory fees doc](https://docs.alpaca.markets/us/docs/regulatory-fees.md) ·
[Alpaca 605 reports](https://alpaca.markets/disclosures/605-reports) ·
[SEC fee rate advisory 2026-2](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) ·
[SEC fee rate advisory 2027-1](https://www.sec.gov/rules-regulations/fee-rate-advisories/2027-1) ·
[Alpaca changelog](https://docs.alpaca.markets/us/changelog) ·
[portfolio-history deprecation](https://docs.alpaca.markets/us/changelog/2026-12-02-portfolio-history-params-2734cfc.md) ·
[calendar overnight fields](https://docs.alpaca.markets/us/changelog/2026-12-03-calendar-markets-c195d7e.md) ·
[Alpaca historical index data](https://docs.alpaca.markets/us/docs/historical-index-data.md) ·
[Alpaca paper trading](https://docs.alpaca.markets/us/docs/paper-trading.md) ·
[Skadden on 10-S comments (2026-09)](https://www.skadden.com/insights/publications/2026/09/insights-september-2026/sec-semiannual-reporting)
