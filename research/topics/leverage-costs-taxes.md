# Leverage, costs, taxes and leveraged ETFs

> **Last reviewed:** 2026-12-13 (weekly scout: ProShares closures, stock/bond/gold vol control, Q4 trend; 2nd pass: LETF funding spreads, conditional vol targeting, stock-bond correlation) · **Re-verify by:** 2027-01-31 (rates, fees); 2027-10-15 (tick/access-fee compliance date); 2027-02-01 (LETF expense ratios); 2027-05-15 (18f-4, fund closures); 2027-10 (tax rules)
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

**Second pass, 2026-12-13 (manual re-run of the scout, same week; items 4–8).** RESEARCH.md and every topic file were
checked first: vol targeting (Cederburg, Harvey et al., Wang-Yan, arXiv 2603.01298), R6-1, LETF fees/financing (our
`levered_etf_tracking_2026-11`) and AQR's stock-bond paper are covered and fresh; only new material is below. PDFs
were read as extracted text (arXiv, Erasmus repository).

4. **Murray-Sammon, "The Costs and Benefits of Leveraged ETFs" (HBS, arXiv 2611.01392 v2, 2026-11-03) [B; an
   independent cross-check of our A measurement].**
   - *Source (read: abstract, §1–4, Tables 1, 2, 7, 8):* working paper. CRSP + Bloomberg daily data, US long/inverse
     daily-reset LETFs 2006 → 2025-09 (AUM ≥ $30 M once), ≈ 50 large unlevered ETFs as controls. Not a strategy test:
     no trading costs, taxes or OOS split (descriptive).
   - *Results:* funding spread over the risk-free rate on the borrowed (L−1)×, estimated from daily tracking residuals
     (same identity as `data/levered.py`): **2× equity-index 0.4% (EW, t 1.5) / 0.5% (cap-weighted, t 2.5); 3×
     equity-index 0.5% (EW, t 4.8) / 0.9% (cap-weighted, t 4.7)**; single-stock 2× 6.8–9.8%. AUM-weighted expense
     ratios: equity-index 0.90%, bond LETFs 0.63%. Breakeven (2×, rf 4%, ER 1%, spread 0.5%): underlying must return
     8.4%/yr at 1% daily vol, 16.9% at 2%. Investors in equity-index LETFs made $107.6 bn vs $61.1 bn in the
     same-timed unlevered counterfactual, but their within-fund timing cost −8.8 pp/yr (flows contrarian, no skill).
   - *For us (slot5 R7-1, slot2 SB-3):* our model's 0.50% swap spread sits at their equal-weighted 3× estimate and
     below their cap-weighted 0.9%; our own UPRO measurement was 0.64. Worst case (0.9%) costs R7-1 ≈ 0.4 pp per
     borrowed unit, i.e. ≈ 0.1–0.2 pp/yr at its typical borrowed exposure (rough). **No change**; the 1.0% stress
     variant already in the evidence map brackets it. Leverage helps only on the low-vol, diversified underlyings we
     use (their < 1.5% daily-vol bucket); it confirms that we never lever single stocks or high-vol sectors.
5. **Murray-Sammon, "Measuring Longer-Horizon Leveraged ETF Performance" (arXiv 2610.39097, 2026-10-28) [A for the
   identities (math, checked against their examples); B for the advice].**
   - *Source (read: abstract and §1):* a methods note. Compounding a sample *arithmetic* mean overstates LETF wealth,
     can rank funds backwards and makes infinite leverage look optimal; expected terminal wealth from simulations
     depends on iid vs block resampling and is driven by a few infeasible paths. Judge ex post by realized terminal
     wealth, ex ante by expected log return.
   - *For us:* a check on our own measurement, not a strategy. Our verdicts use realized CAGR / terminal wealth and
     drawdown on actual paths, and the SPA/CI bootstrap is a stationary block bootstrap of daily excess *means*
     (`backtest/validation.py`), not compounded iid draws. **No issue found.** Rule kept for future work: never quote a
     compounded arithmetic mean or iid-simulated terminal wealth for a levered book.
6. **Bongaerts-Kang-van Dijk, "Conditional Volatility Targeting" (FAJ 76(4) 2020, 54–71) [B: peer-reviewed, net of
   costs, 10 markets, but only 2 significant and no post-publication test].**
   - *Source (read: full text, Exhibit 1, Tables 1 and 3):* equity-index futures in 10 markets, strategy period
     1982–2019 (US factors 1973–2019); monthly rebalance; target = expanding-window long-run vol (no look-ahead);
     costs 3–5 bps on futures, 25 bps on factors. Rule: scale by target/σ̂ (previous month, capped at 2×) only when
     last month's vol is in the top or bottom expanding quintile, else hold 1×.
   - *Results:* Sharpe +0.07 on average across markets (US +0.16, the only significant one besides Hong Kong), max DD
     −6.6 pp on average (US −8.3 pp), turnover 1.4×/yr vs 2.1× for conventional vol targeting; momentum factor +0.23.
     The conventional strategy raised Sharpe in 8/10 markets with deeper drawdowns in some.
   - *For us (slot1 B1, slot5):* **not a new idea for our books.** Its unlevered half (de-risk only in extreme vol) is
     our R6-1 `spy_crash_only`, which FAILED its drawdown bar (results-rounds6-7); its levered half (lever up in calm
     months) is what R7-1/SB-3 already do through LETFs at a 20% vol target. The 2× cap in calm markets would add
     LETF financing (item 4) for a 0.16 Sharpe gain that is one in-sample US number. Supports keeping B1 at half speed
     (INTL-R); no draft.
7. **Li-Yoldas, "Government Bonds' Safe-Haven Property and Inflationary Pressures" (Fed FEDS Note, 2026-10-16) [B:
   official research note, descriptive, no strategy test].**
   - *Source (read: full note, Tables 1–2):* daily US/euro-area/UK equities vs 10-y yields, 1990 → 2026-07-31; 1-y
     rolling correlation of stock returns with yield *changes* (positive = bonds hedge).
   - *Results:* US correlation **−0.26 pre-2000, +0.40 in 2000–21, −0.09 after 2021** (bonds no longer hedge on
     average). Since 2021 a unit US inflation surprise moves the 10-y yield +0.155 pp (t 4.9; 0.048 before 2020) and
     stocks −1.7% (t −3.0; insignificant before). Early 2026 (Middle East conflict): stocks and long bonds fell together.
     Authors: a shock-mix change, not lost anchoring; hedging should improve if inflation pressures ease.
   - *For us (slot8 core, slot5 R7-1 TMF leg, slot1 B1 cash leg):* the 2000–21 negative stock-bond correlation that
     made Treasuries a crash hedge in our DEV and PRE_DEV windows has not held since 2022. Core's drawdown grade A comes
     from 99 bears, most before 2022; in 2022 itself core lost −8.1% (DEV run, results-round4) vs SPY ≈ −18%.
     Grade unchanged; this is a known risk for TMF in R7-1/SB-3, already noted 2026-11-15. B1 holds T-bills, not
     duration, so it is unaffected. No draft (any correlation-timing rule would be new parameters on a regime we saw).
8. **C items (not read in a primary source; may not drive a draft).**
   - Gayed-Bilello, "Leverage for the Long Run" (SSRN 2741701, 2016; 2016 Charles H. Dow Award): S&P 500 TR at 1.25/2/3×
     above its 200-day average, T-bills below, 1928–2015; reported 2× Sharpe 0.51 vs 0.30 buy-and-hold, with an assumed
     1% leverage cost and no switching costs (CXO summary; SSRN returned 403). Our own unlevered 200-day SPY rule made
     6.8% CAGR, Sharpe 0.59 vs SPY 8.9% CAGR on 1993-11 → 2015 (trials.csv `trend_sma`); the levered version is a member of the saturated
     trend/leverage family behind R7-1/SB-3 and the return-stack trials (P7 ❌). **[C]**, no draft.
   - Zhao, "Preying on Leveraged ETFs" (arXiv 2608.03703, 2026): speculators front-run Korean LETF close rebalancing
     (≈ 75% next-day reversal on LETF-tracked stocks). Abstract only, Korea only. **[C]**; consistent with the US
     rebalancing-pressure evidence in beat-spy-levers §2.1.
   - Campbell-Pflueger-Viceira, "Bond-Stock Comovements" (ARFE draft 2026-05-29): per search snippet, real-yield
     betas, not inflation, drove the rise in bond-stock betas since 2023. PDF returned 403; **unverified [C]**.

**Drafts queued: none** (both runs). One forward-only backlog line (item 2). Items 4–7 change no parameter.

Sources (second pass): [arXiv 2611.01392](https://arxiv.org/abs/2611.01392) · [arXiv 2610.39097](https://arxiv.org/abs/2610.39097) ·
[Bongaerts-Kang-van Dijk (Erasmus repository PDF)](https://repub.eur.nl/pub/130215) ·
[Fed FEDS Note 2026-10-16](https://www.federalreserve.gov/econres/notes/feds-notes/government-bonds-safe-haven-property-and-inflationary-pressures-20261016.html) ·
[CXO on Gayed-Bilello](https://www.cxoadvisory.com/volatility-effects/leveraging-the-u-s-stock-market-based-on-sma-rules/) ·
[arXiv 2608.03703](https://arxiv.org/abs/2608.03703) ·
[Campbell-Pflueger-Viceira draft](https://campbell.scholars.harvard.edu/sites/g/files/omnuum5881/files/2026-06/CampbellPfluegerViceira_ARFE_20260529.pdf)

Sources (first pass): [ProShares 2026-12-09 release](https://www.proshares.com/press-releases/proshares-announces-changes-to-etf-lineup-2026-dec) ·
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
