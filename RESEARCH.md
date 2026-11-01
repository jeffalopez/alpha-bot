# Research Log

> **Check here before searching the web.** Every topic lists the date it was researched,
> its sources, and the findings. If a topic is time-sensitive (prices, regulations, API
> limits) and older than **90 days**, re-verify it online, then update the entry in place.
> Don't add a duplicate.
>
> Format: `## Topic` → **Researched:** date · **Re-verify by:** date (for time-sensitive
> topics) → findings → sources. Newest topics go at the top. Mark retracted findings ~~like this~~.

## Index

- [Intraday round 2: auction fills, overnight drift, and flow effects](#intraday-round-2-auction-fills-overnight-drift-and-flow-effects)
- [Behavioral and pattern-recognition edges](#behavioral-and-pattern-recognition-edges-round-2-scouting)
- [Structural edges: taxes, leverage, costs, and pre-2016 stock data](#structural-edges-taxes-leverage-costs-and-pre-2016-stock-data)
- [How professional quant funds work, and a target architecture](#how-professional-quant-funds-work-and-a-target-architecture)
- [Stock-selection signals: what survives](#stock-selection-signals-what-survives-cross-sectional)
- [Timing, allocation, ML, and intraday: evidence review](#timing-allocation-ml-and-intraday-evidence-review)
- [Alpaca historical universe data (delisted names, survivorship)](#alpaca-historical-universe-data-delisted-names-survivorship)
- [Deflated Sharpe ratio (multiple-testing correction)](#deflated-sharpe-ratio-multiple-testing-correction)
- [Our backtest results](#our-backtest-results)
- [Strategy evidence: what actually beats the market](#strategy-evidence-what-actually-beats-the-market)
- [Reference: "Investing 101" deck (Roni's long-term approach)](#reference-investing-101-deck-ronis-long-term-approach)
- [SEC EDGAR free fundamentals and insider data](#sec-edgar-free-fundamentals-and-insider-data)
- [Survivorship: does Alpaca have delisted stocks?](#survivorship-does-alpaca-have-delisted-stocks)
- [Alpaca paper trading: keys and simulation limits](#alpaca-paper-trading-keys-and-simulation-limits)
- [Broker choice: Alpaca vs IBKR vs Tradier](#broker-choice-alpaca-vs-ibkr-vs-tradier)
- [Alpaca market data plans (free IEX vs paid SIP)](#alpaca-market-data-plans-free-iex-vs-paid-sip)
- [Pattern Day Trader (PDT) rule status](#pattern-day-trader-pdt-rule-status)

---

## Intraday round 2: auction fills, overnight drift, and flow effects

**Researched:** 2026-10-31 (fresh web search, plus a full-text read of Baltussen-Da-Soebhag
2025) · **Re-verify by:** 2027-01-31 for the Alpaca order rules; academic findings yearly

**Question:** round 1 found intraday edges of ≈ 5–8 bp against ≈ 5 bp costs. Are there
intraday-style edges > 10 bp a trade, or with very low turnover, that still work after 2015?
Can we trade more cheaply? Ranked by usefulness to this bot:

1. **Auction orders are the main cost lever.**
   - Alpaca supports `time_in_force="opg"` (market/limit-on-open) and `"cls"`
     (market/limit-on-close) for equities. Both route to the primary exchange's auction.
   - **Cutoffs:** OPG is rejected 09:28–19:00 ET; CLS is rejected after 15:50 ET.
   - Auction fills pay **no spread**. The remaining cost is the SEC fee on sells (≈ 0.28 bp)
     plus impact, which is ≈ 0 at $100k in SPY/QQQ.
   - **Caveat: Alpaca *paper* fills OPG/CLS like ordinary market orders** at the open or
     close bid/ask, not at the auction price, so paper can't measure auction costs.
   - Our check: the SIP daily `open` matches the first minute's open within 0.2 bp, and the
     daily `close` is the official close. Daily bars can therefore price auction fills.
2. **Overnight drift, conditional (Boyarchenko-Larsen-Whelan 2023, RFS).**
   - Close → open earns more than half the S&P 500 futures return (1998–2019). Most of it
     comes at 2–3 a.m. ET (the European open).
   - It's **concentrated after end-of-day sell-offs**: with a bottom-tercile closing order
     imbalance, overnight returns run about +20% annualized. After top-tercile imbalances
     the overnight return is negative.
   - Mechanism: dealers who absorbed the selling are paid for holding inventory overnight.
   - Tradable with one CLS buy and one OPG sell. → **R2I-2.**
3. **Unconditional overnight ("night trading")** (Cliff-Cooper-Gulen 2008; Lou-Polk-Skouras
   2019 "tug of war"; Knuteson 2016–2022).
   - Intraday returns are ≈ 0, and the premium is earned overnight.
   - Alpha Architect (SPY 1993–2020): the edge holds gross and net in sample but is
     statistically weak, and smaller after 2000.
   - Pays 2 sides every day. → **R2I-1** (the baseline for R2I-2).
4. **Calendar rebalancing flows (Harvey-Mazzoleni-Melone 2025, "The Unintended
   Consequences of Rebalancing").**
   - About $20T follows fixed stock/bond targets. When stocks are overweight, rebalancers
     sell, and equity returns are about **−17 bp the next day**. The effect is strongest in
     the last week of the month and in illiquid periods.
   - The paper's strategy pairs S&P and T-note futures (1997–2023). A long-only reading:
     own SPY into month-end only when stocks lagged bonds month-to-date. → **R2I-3.**
   - Figures come from secondary summaries; the SSRN full text wasn't read.
5. **Turn of the month.**
   - Long-run evidence (1980–2024 rule: buy the close of T−1, sell the close of day 3)
     persists. Post-ETF work finds it concentrated in the first day of the month.
   - Only 24 sides a year, so it's cost-insensitive. → **R2I-4.**
6. **Cross-sectional end-of-day reversal (Baltussen-Da-Soebhag 2025).**
   - Stocks that fell from the open to 15:30 rebound in the last 30 minutes: **3.78 bp/day**
     value-weighted L-S, and 3.41 bp/day among the largest 20% of stocks (1993–2019).
   - It comes mostly from the losers, and it's distinct from market-level momentum.
   - The authors concede it's not exploitable after costs except by market makers. ❌
7. **Leveraged-ETF and gamma end-of-day flows.**
   - LETF rebalancing explains about ⅓ of late-day volatility (2006–2011, Rodier et al.).
     Trading profits were concentrated in late 2008.
   - Barbon-Beckmeyer-Buraschi-Moerke: LETF flows and option delta-hedging drive end-of-day
     momentum or reversal, with the sign set by dealer gamma.
   - Gamma data (OptionMetrics) is paid, and the market-level effect is what round-1 Gao
     measured at ≈ 0. ❌
8. **Pre-FOMC drift:** it disappeared after 2015 (Kurov-Wolfe-Gilbert 2021, FRL). Ben
   Dor-Rosa disagree. ❌
9. **Opening-gap fade / gap fill:** there are only blog base rates. Small-gap "fill rates"
   are arithmetic, not edge. ❌
10. **ORB / Zarattini follow-ups:**
    - The QQQ/TQQQ ORB papers assume no spread, no slippage, and 4× leverage.
    - An independent 2015–2026 replication on five indices nets ≈ 0.
    - The SPY intraday-momentum paper's Sharpe 1.33 uses leverage. ❌
11. **Closing-auction price pressure reverses overnight** (Bogousslavsky-Muravyev 2023,
    JFM). Deviations from the 16:00 midquote fully reverse by the next open. It supports
    the R2I-2 mechanism, and it warns that buying in the close auction on heavy-buy days
    pays that pressure.

**What it means for the bot:** auction fills plus ≤ 1 round trip a day (or monthly) is the
only way intraday-style ideas clear costs. **Tested as R2I-1 … R2I-5. Nothing graduated**
([results](#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)).

Sources: [Baltussen-Da-Soebhag EOD reversal](https://academicweb.nd.edu/~zda/EOD.pdf) ·
[Barbon et al. LETF/options flows](https://papers.ssrn.com/abstract=3925725) ·
[LETF end-of-day (CXO)](https://www.cxoadvisory.com/?p=22247) ·
[Overnight drift, Liberty Street](https://libertystreeteconomics.newyorkfed.org/2021/05/the-overnight-drift-in-us-equity-returns/) ·
[Boyarchenko-Larsen-Whelan RFS](https://ideas.repec.org/a/oup/rfinst/v36y2023i9p3502-3547..html) ·
[Lou-Polk-Skouras](https://personal.lse.ac.uk/polk/research/TugOfWar.pdf) ·
[Overnight costs (Alpha Architect)](https://alphaarchitect.com/trading-costs-wipe-out-the-overnight-return-anomaly/) ·
[Knuteson 2022](https://arxiv.org/abs/2201.00223v1) ·
[Harvey et al. rebalancing (Duke)](https://www.fuqua.duke.edu/duke-fuqua-insights/what-do-pensions-lose-from-rebalancing) ·
[Rebalancing strategy (CXO)](https://cxoadvisory.com/calendar-effects/exploiting-predictable-institutional-portfolio-rebalancing) ·
[TOM in the ETF era](https://www.financialplanningassociation.org/article/journal/APR11-turn-month-anomaly-age-etfs-reexamination-return-enhancement-strategies) ·
[TOM 1980–2024](https://www.etftrends.com/etf-strategist-channel/turn-month-effect/) ·
[Pre-FOMC drift disappearing](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) ·
[Gap base rates](https://www.thetrading.tools/gap-analysis) ·
[ORB replication](https://www.mql5.com/en/blogs/post/776235) ·
[Bogousslavsky-Muravyev](https://aeaweb.org/conference/2021/preliminary/paper/H9T4hef7) ·
[Alpaca TIF enums](https://alpaca.markets/sdks/python/api_reference/trading/enums.html) ·
[Alpaca paper OPG/CLS fills](https://forum.alpaca.markets/t/accurate-opg-and-cls-prices-for-paper-trading/3762)

## Behavioral and pattern-recognition edges (round-2 scouting)

**Researched:** 2026-10-31 by the research agent (fresh web search plus full-text reads of
JKX 2023, Medhat-Schmeling 2022, and Božović 2024) · re-check yearly

- **Short-term momentum (STMOM; Medhat-Schmeling 2022 RFS): the key finding.** Last
  month's return × turnover. High-turnover winners continue; low-turnover stocks reverse.
  - **The effect grows with size.** Top-500 value-weighted median sorts: **+0.42%/month,
    t = 4.91**. The large-cap version skipping the last 3 days nets 0.62%/month after
    half-spread costs.
  - All profits are on the **long side**, so it fits a long-only bot. Turnover is about
    85%/month.
  - The paper's sample ends in 2018, so only 2019+ is truly out of sample.
  - → **Pre-registered as R2-1** (`research/prereg/round2_stmom.md`).
- **VIX-managed market exposure (Božović 2024, 1990–2023):** Sharpe +0.10 vs +0.05 for
  realized-vol scaling, with steadier weights. Testable on 1993–2015, outside DEV.
  → **Pre-registered as R2-2** (`research/prereg/round2_vixtarget.md`). A conditional
  R2-3 halves exposure when VIX/VIX3M stays above 1 for 5 days.
- **CNN chart images (Jiang-Kelly-Xiu 2023):** equal-weight Sharpe 2.35, but
  value-weight only about 0.5, with 175%/month turnover. Weak in large caps (2026
  study). A 20-stock replication got AUC 0.517. We can't train on a pre-DEV era. ❌
- **Classic chart patterns** (Lo-Mamaysky-Wang: informative but not profitable after
  costs; head-and-shoulders loses before costs) ❌. **LSTM / deep learning on prices:**
  Fischer-Krauss' edge was arbitraged away by 2010 ❌.
- **Attention and herding:** Robinhood herding is followed by −5% next month, but the
  data feed ended in 2020 ❌. Google Trends isn't reproducible point-in-time ❌. The MAX
  lottery effect is a short-leg, low-institutional-ownership effect ❌. High-volume
  premium is subsumed by STMOM.
- **Sentiment:** Baker-Wurgler (stale, lagged) ❌, AAII (weak) ❌, put-call ratio (no
  post-2010 evidence) ❌. Variance risk premium: quarterly regression signal, unproven as
  an exposure rule. VIX term structure: inversions don't predict direction but widen
  dispersion about 60%, so it's a sizing input only.
- **Events:** S&P addition effect fell from 7.4% to 0.3% ❌. Buyback drift is gone in
  large caps ❌. Spin-off ETF lagged and Alpaca's spin-off adjustments are unreliable ❌.
  Earnings-announcement premium has disappeared ❌. Large-cap short-term reversal earns
  −2 bps/month ❌.

Sources: [JKX](https://www.aidf.nus.edu.sg/wp-content/uploads/2022/02/Xiu-Re-Imagining-Price-Trends.pdf) ·
[CNN large-cap weakness](https://www.sciencedirect.com/science/article/abs/pii/S1544612326001169) ·
[BSIC replication](https://bsic.it/technical-analysis-on-steroids/) · [Lo-Mamaysky-Wang](https://web.mit.edu/~alo/www/Papers/techanal.html) ·
[Fischer-Krauss](https://arxiv.org/pdf/1801.01777.pdf) · [Robinhood herding](https://www.smallake.kr/wp-content/uploads/2020/12/SSRN-id3715077.pdf) ·
[Da-Engelberg-Gao](https://rady.ucsd.edu/faculty/directory/engelberg/pub/portfolios/GOOGLE.pdf) ·
[Bollerslev-Tauchen-Zhou VRP](https://public.econ.duke.edu/~boller/Published_Papers/rfs_09.pdf) ·
[VIX term structure study](https://flashalpha.com/articles/vix-term-structure-inversions-since-2018-data-study) ·
[Božović 2024](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2024-Lisbon/papers/EFMA%202024_stage-6443_question-Full%20Paper_id-25.pdf) ·
[Index effect decay](https://www.nber.org/system/files/working_papers/w30748/w30748.pdf) ·
[Buyback decay](https://cxoadvisory.com/buybacks-secondaries/market-adapted-to-buybacks-and-secondaries) ·
[Medhat-Schmeling STMOM](https://openaccess.city.ac.uk/id/eprint/31278/1/MS_short_term_mom_v27.pdf)

## Structural edges: taxes, leverage, costs, and pre-2016 stock data

**Researched:** 2026-10-31 by the research agent (fresh web search) · **Re-verify by:**
2027-01-31 for rates and fees, 2027-10 for tax rules

- **⚠️ B1's edge may vanish in a taxable account.** Its 2.7× annual turnover realizes
  gains (many short-term) that buy-and-hold SPY never does. Estimated tax drag is
  30–100 bps/yr (unverified, to be measured), versus a Sharpe edge of only 0.08. In an
  IRA it doesn't matter. → **Account type is decisive.**
- **Alpaca can't choose which tax lots to sell.** It uses compressed FIFO, and its 1099
  flags wash sales only on an exact symbol in the same account. Any tax-aware strategy
  needs its own lot ledger.
- **Tax-loss harvesting / direct indexing (taxable only):**
  - Chaudhuri-Burnham-Lo 2020 found 0.82%/yr under wash-sale rules (1926–2018), and
    Vanguard 2024 found 0.47–1.27%/yr.
  - The benefit decays without new cash: AQR's cumulative losses cap at about 30% of
    capital.
  - Wealthfront's S&P 500 direct index tracks within 0.63%. Use about 200 names to stay
    within about 1% tracking error.
  - Realistic value: +50–100 bps/yr for years 1–5, then +20–40.
  - Wash-sale window is 61 days, applies across your own and your spouse's accounts,
    and an IRA repurchase permanently disallows the loss.
  - 2026 long-term rates are 0/15/20% plus 3.8% NIIT. Net losses offset $3k/yr of
    ordinary income, and the rest carries forward.
- **Leverage (a policy change):**
  - Alpaca margin is 6.50% (about T-bill + 2.6 pp), and Reg T allows 2× overnight.
  - SSO (2× S&P, 0.84% expense ratio) is cheaper leverage, at roughly 1.2–1.3 pp per
    unit of extra exposure.
  - Levering B1 to SPY's vol (about 1.43× cap) adds an estimated **+30–90 bps/yr with
    wide error bars**. It's negative if B1's true Sharpe edge is 0. Max drawdown goes
    back to about SPY's.
  - Box-spread financing on Alpaca is not yet confirmed for retail.
- **Free cost wins:**
  - **Trade VOO/IVV (0.03%) instead of SPY (0.0945%), keeping SPY as the benchmark:
    about +6–7 bps/yr.**
  - Keep cash in SGOV/BIL (about 3.75%, Treasury interest usually state-tax-exempt)
    rather than Alpaca's 3.56% sweep: +2–10 bps.
  - SEC fee is $20.60/M of sales and FINRA TAF $0.000195/share (passed through), so
    about 0.3 bps/yr for B1.
  - Real SPY-class slippage is likely 1–2 bps vs our 5 bps assumption, so our
    backtests are conservative.
  - Securities lending: skip. It's near 0 for mega-caps, payments-in-lieu are taxed as
    ordinary income, and lent shares lose SIPC coverage.
- **Pre-2016 stock-level testing:**
  - **Best free path: Open Source Asset Pricing (Chen-Zimmermann, CRSP-based, 209
    signals' portfolio returns) plus Ken French portfolios.** Test our signal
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
[Alpaca reg fees](https://docs.alpaca.markets/us/docs/regulatory-fees) ·
[Alpaca high-yield cash](https://alpaca.markets/blog/alpaca-launches-high-yield-cash-program-for-trading-api-users-enabling-growth-on-deposits/) ·
[Alpaca securities lending](https://docs.alpaca.markets/us/docs/fully-paid-securities-lending) ·
[Open Source Asset Pricing](https://www.openassetpricing.com/) ·
[BAB](https://research-api.cbs.dk/ws/portalfiles/portal/60082899/lasse_heje_pedersen_et_al_betting_against_beta_publishersversion.pdf)

## How professional quant funds work, and a target architecture

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check yearly

**Key evidence:**
- **Backtest → live decay is brutal.**
  - 215 bank alt-beta strategies: median Sharpe fell from **1.20 in backtest to 0.31
    live**, and the most complex decayed the most (Suhonen et al.).
  - 888 Quantopian algorithms: backtest Sharpe predicted live Sharpe with **R² < 0.025**.
  - Smart-beta indexes earned about 2.77%/yr of alpha before launch, which mostly
    vanished afterward.
- **The industry record:** about 84% of active US large-cap funds trail the S&P 500 over
  10 years (SPIVA), and persistence decays toward random. QUAL and USMV trailed SPY over
  10 years, and even AQR Style Premia had 3 losing years in a row.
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
- **Detecting a +0.3 Sharpe edge live at t = 2 takes about 44 years.** So live kill
  rules must target *implementation drift* and distribution breaks, not "is the alpha
  significant".
- **Unattended operation, lessons from Knight Capital:** 97 unread error emails and no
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

**Honest target:** Sharpe about +0.05 to +0.15 over SPY, max drawdown 50–70% of SPY's,
and CAGR 1–3 points/yr *below* SPY in bull markets, catching up in bear markets. The
bot's real edge is discipline (no behavior gap, low cost, risk control), not a hidden
alpha source.

Sources: [Suhonen via CXO](https://www.cxoadvisory.com/big-ideas/live-performance-of-alternative-beta-products/) ·
[Quantopian OOS](https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/) ·
[Smart-beta decay](https://www.investmentnews.com/smart-beta-funds-dont-live-up-backtesting-196778) ·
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

## Stock-selection signals: what survives (cross-sectional)

**Researched:** 2026-10-31 by the research agent (fresh web search, plus our own recomputation
of Ken French factor data) · re-check yearly

> ⚠️ **Holdout contamination note:** this recomputation covered **2016-01 → 2026-09**, which
> overlaps our locked holdout (2023+). It used market-wide factor returns, not our
> strategies, but it can still bias signal choice. **Mitigation:** choose signals mainly
> on their **1963–2015** record (column 1 below). Read the eventual holdout result as
> slightly weaker evidence than a fully clean test.

**Meta-evidence:**
- Anomaly returns decay about 35–58% after publication (McLean & Pontiff 2016).
- 65% of 452 anomalies fail once microcaps are controlled (Hou-Xue-Zhang 2020).
- Most *themes* replicate globally, except seasonality, leverage, and size
  (Jensen-Kelly-Pedersen 2023).
- **Net of costs and decay, the average anomaly earns about 4 bps/month, and
  combinations about 20 bps/month (≈2.4%/yr)** (Chen & Velikov 2022). That's the
  realistic ceiling.
- Low turnover (< 50% a month) plus **buy/hold buffers** is the main cost fix
  (Novy-Marx & Velikov 2016).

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
2. **Low accruals / cash profitability:** −(NI TTM − CFO TTM) / average assets. Core.
3. **Avoid net issuers:** −ln(split-adjusted shares_t / shares_t−12m), and hard-exclude
   the top 20%. Core. ⚠️ Split-adjust, or splits look like issuance.
4. **Insider cluster buys:** ≥2 insiders with open-market buys (code P) within 30 days.
   Overlay, held 3–6 months.
5. **Earnings momentum:** SUE from XBRL EPS (seasonal random walk, 8-quarter std), keyed to
   the **8-K Item 2.02 date**, not the 10-Q date, plus the 3-day announcement return.
   Largely subsumes price momentum (Novy-Marx).
6. **52-week-high proximity:** close / 252-day max high.
7. **Residual 12-1 momentum, volatility-scaled** (FF3 residuals, 36 months). About double
   raw momentum's Sharpe; crash-prone.
8. **Industry momentum** (6-month, FF-49 industries via SIC). Low weight.

Optional: FINRA days-to-cover (free, using the publication date). Also Lazy Prices
(10-K similarity), from the timing review above.

**Don't bother:** analyst revisions (not free), short-term reversal, calendar
seasonality, low-beta/BAB as alpha (use for sizing only), standalone Piotroski, asset
growth, size, standalone value, deep learning stock pickers (Avramov et al. 2023: the
payoff drops 62% without microcaps), and microcap-only anomalies.

**Combining:** equal-weight rank composites are the default. Combining signals cuts costs
about 65% and doubles the number of signals that stay significant after costs
(DeMiguel et al. 2020). Lewellen 2015 finds simple combined forecasts work out of sample.
Gradient boosting on ranks is at most a later comparison, counted as a separate trial.

Sources: [McLean-Pontiff](https://Www.Gwern.net/doc/economics/2016-mclean.pdf) ·
[Chen-Zimmermann](https://www.federalreserve.gov/econres/feds/files/2018033pap.pdf) ·
[Open Source AP](https://arxiv.org/abs/2209.13623v3) · [Hou-Xue-Zhang](https://alphaarchitect.com/replicating-anomalies/) ·
[JKP replication](https://www.nber.org/papers/w28432) ·
[Chen-Velikov](https://www.federalreserve.gov/econres/feds/zeroing-in-on-the-expected-returns-of-anomalies.htm) ·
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
[ML limits](https://cbk.bschool.cuhk.edu.hk/the-limitations-of-using-ai-to-pick-stocks/)

## Timing, allocation, ML, and intraday: evidence review

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check yearly ·
deflated-Sharpe formulas are from memory, so verify against SSRN 2460551

**Bottom line:** no credible timing or allocation overlay reliably beats SPY's *CAGR* in a
bull decade like 2016–2026. The realistic win is a **higher Sharpe and smaller drawdown**.
Beating SPY's CAGR from there requires leverage, which our risk policy currently forbids.

| Approach | Evidence | Verdict / spec |
|---|---|---|
| **Volatility targeting (SPY)** | Moderate-strong for equities (Harvey et al. 2018: Sharpe roughly 0.40 → 0.50). Cederburg et al. 2020 find no systematic win across 103 strategies | **#1 overlay.** `w = min(cap, σ_target/σ̂_20d)`, σ_target set from development-period SPY volatility, cap 1.0, rebalance only if \|Δw\| > 0.10 |
| **Multi-lookback trend, partial exposure** | Trend is strong over a century (Hurst-Ooi-Pedersen), weak recently (SG Trend −4% 2023, −10.5% H1 2025). Huang et al. 2020: single-asset time-series momentum is weak | **#2.** `exposure = mean over n∈{1,3,6,9,12} months of 1[P > SMA_n]`, monthly, optional 2% band. Targets our 200-day whipsaw problem |
| Trend × volatility combination | Hurst-Ooi-Pedersen construction | **#3.** `w = exposure × min(1, σ_target/σ̂)` |
| Dual momentum (GEM) | Moderate; no audited post-2016 record | #4. SPY vs BIL hurdle → SPY/VEU, else AGG. Test 12-month and blended 1/3/6/12-month as 2 pre-registered trials |
| Faber GTAA-5 (10-month SMA) | Robust across 3–12 month lookbacks | #5. SPY, EFA, IEF, VNQ, DBC, cash in BIL. Better Sharpe and drawdown, lower CAGR |
| Turn-of-month and May–Oct tilt | Mixed | #6, only as a modifier (exit veto, 0.7× in summer) |
| Pre-FOMC drift | Gone after 2015 | ❌ skip |
| Sector rotation, overnight-only, ML timing of SPY | Weak; too few observations (about 120 months) | ❌ skip |
| **ML cross-sectional** (Gu-Kelly-Xiu 2020) | Real, but profits concentrate in illiquid names | LightGBM on 20–40 free features, monthly, rank target, long top decile. Purged walk-forward. Later phase |
| **Lazy Prices** (10-K text changes, Cohen-Malloy-Nguyen 2020) | Strong historically, up to 188 bps/month long-short | Cheap: TF-IDF cosine similarity of Item 1A/7 year over year from EDGAR, **no LLM needed**. Underweight the bottom quintile. Selection add-on for S1 |
| LLM news sentiment | Real but decaying and crowded; needs a paid news feed | ❌ for now |
| **Intraday** | Retail day traders lose (Taiwan: losses in all 15 years; Brazil: 1.1% earned more than minimum wage). Opening-range breakout nets to about 0 after costs | Low priority. Test only the Gao et al. 2018 last-half-hour SPY momentum on 1-minute bars with 2+ bps per side. A cost drag of 2–5% a year eats most of the edge. **Tested 2026-10-31 (Gao + noise-area, 6 trials): all fail after costs. See [Our backtest results → Intraday](#intraday-s3--pre-registered-trials-2026-10-31)**. **Round 2 (auction-only fills, overnight and month-end flows, R2I-1 … R2I-5): nothing graduates. See [round 2](#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)** |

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
need about 10 years. → Keep the shortlist small, and use **pre-2016 ETF history** (free,
e.g. Yahoo/Stooq) as an extra robustness check for ETF-level strategies.

Sources: [AQR century of trend](https://www.aqr.com/Insights/Research/Journal-Article/A-Century-of-Evidence-on-Trend-Following-Investing) ·
[Huang et al. 2020](https://ideas.repec.org/a/eee/jfinec/v135y2020i3p774-794.html) ·
[SG Trend H1 2025](https://www.alternativeswatch.com/2025/07/01/trend-following-hedge-funds-loss-h1-societe-generale-index/) ·
[Moreira-Muir](https://www.nber.org/papers/w22208.pdf) · [Cederburg et al.](https://www.lehigh.edu/~xuy219/research/COWY.pdf) ·
[Man: volatility targeting](https://www.man.com/maninstitute/the-impact-of-volatility-targeting) ·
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
  liquidity rank can't start before about April 2016.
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
- **Survivorship verdict:** much better than a current-constituents list, but **not
  survivorship-free.** Dead companies are included only if Alpaca's inactive list,
  corporate actions (from 2018), or our hand-written `KNOWN_DELISTED` list name them. Small
  and mid-caps that died before 2018 and aren't in the inactive list are missing, which
  biases results upward, most of all for small-cap, value, or distress strategies. Treat
  the 500 most liquid names as reasonably covered and anything smaller as suspect.
  Exchange and common-stock classification also come from today's asset metadata.

Sources: direct API probes (`/v2/assets`, `/v2/stocks/bars`, `/v1/corporate-actions`) on
2026-10-31. Code in `src/alpha_bot/data/bulk.py` and `data/universe.py`.

## Deflated Sharpe ratio (multiple-testing correction)

**Researched:** 2026-10-31 (from memory of the paper, then checked against its worked example)

- PSR (Bailey & López de Prado 2012): `Φ((SR − SR*)·√(T−1) / √(1 − γ₃·SR + (γ₄−1)/4·SR²))`,
  with per-period SR, skewness γ₃, and raw kurtosis γ₄.
- DSR (Bailey & López de Prado 2014) is PSR with `SR* = SR₀ = √V[SR]·((1−γ)Φ⁻¹(1−1/N) +
  γΦ⁻¹(1−1/(N·e)))`, where N = number of trials, V = variance of the trials' Sharpe
  estimates, and γ = Euler–Mascheroni.
- Our implementation reproduces the paper's example: annual SR 2.5, T = 1250, skew −3,
  kurtosis 10, N = 100, V = 0.5 gives SR₀ = 0.1132 and DSR = 0.9004. This is a unit test.
- We use the **whole trial registry** as N (the conservative choice), and also report N
  for the single strategy family.

Sources: Bailey & López de Prado, "The Deflated Sharpe Ratio", *Journal of Portfolio
Management* 40(5), 2014 ·
[SSRN 2460551](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)

## Our backtest results

> Our own experiments. Before re-running one, check here. Every row assumes 5 bps
> slippage, $100k starting capital, and Alpaca SIP daily bars adjusted for splits and
> dividends.

| Date run | Strategy | Universe | Period | CAGR | Sharpe | Max DD | vs SPY B&H (14.7% CAGR, 0.88 Sharpe, −33.8% DD) |
|---|---|---|---|---|---|---|---|
| 2026-10-31 | `trend_sma` (200d) | SPY | 2016-01 → 2026-10 | 9.7% | 0.84 | −22.1% | ❌ Lower return and slightly lower Sharpe. Smaller drawdown |
| 2026-10-31 | `trend_sma` (200d) | SPY, QQQ, IWM, EFA, TLT, GLD (1/6 each) | 2016-01 → 2026-10 | 7.4% | 0.90 | −13.1% | ≈ Sharpe edge of 0.02, which is noise. Less than half SPY's return. Drawdown about ⅓ of SPY's |

| 2026-10-31 | `momentum_12_1` top 50, monthly, equal weight (**pipeline smoke test**, not a candidate) | Monthly top-500 liquid US stocks, survivorship-aware | DEV 2017-01-31 → 2022-12 | 18.7% | 0.68 | −42.6% | ≈ vs SPY's 11.0% CAGR, 0.63 Sharpe, −33.8% DD over the same window. Higher return, but the Sharpe edge is noise: it's almost all 2020 (+72% vs +19%). It lagged badly in 2017 (+6% vs +19%). Beta 1.17, volatility 33%, turnover 7.3×/yr. PSR 0.95, DSR 0.95 with 3 registry trials |

The smoke test is logged three times in `research/trials.csv`. Row 1 ran on data before
adjustment repairs (Sharpe 0.66). Row 2 was the fixed data (0.68). Row 3 was the fixed
"auto" start date (0.68). They count as three trials.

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

## Strategy evidence: what actually beats the market

**Researched:** 2026-10-31 · (academic findings don't go stale quickly; re-check yearly)

- **Profitability/quality: strong evidence.** Novy-Marx (2012): gross profits ÷ assets
  predicts returns about as well as value does (US, 1962–2010) and holds in 19
  international markets. DFA measured the premium at about 4.4% a year in the US
  (1982–2014). Low debt is part of most "quality" definitions, but a 2025 Novy-Marx and
  Medhat study suggests it mostly overlaps with profitability, so profitability is the
  core signal.
- **Insider buying: moderate evidence.** Open-market purchases by insiders predict returns
  (Lakonishok & Lee 2001; Jeng, Metrick & Zeckhauser 2003; Cohen, Malloy & Pomorski
  2012). The signal is strongest for **small caps**, **clustered** buys (several insiders
  within days of each other), **CEO** buys, and **"opportunistic"** buys that break an
  insider's usual pattern. It's weak for mega-caps. Insider *selling* tells you little,
  since insiders sell for many reasons. Some recent studies find the effect is weaker than
  early papers claimed.
- **Trend following and momentum: strong evidence, though not from this search.** Brock,
  Lakonishok & LeBaron (1992) found moving-average rules worked historically, with
  data-snooping caveats. Moskowitz, Ooi & Pedersen (2012) document "time-series
  momentum" with 12-month lookbacks. These are from memory; verify against the
  originals before relying on exact numbers.
- **Support and resistance lines: weak evidence.** Mostly practitioner blogs. Grimes
  (2012) reportedly found no reliable effect. Use them only as a backtested filter, never
  as a core signal.
- **Implication:** build long-term strategies on profitability plus insider-buy signals,
  and use trend (e.g. price above its 200-day average) as the timing filter rather than
  hand-drawn support/resistance. Treat every claim as a hypothesis our own backtester
  must confirm after costs.

Sources: [Swedroe/ETF.com on quality](https://www.etf.com/sections/index-investor-corner/swedroe-getting-cause-quality) ·
[NBIM discussion note](https://www.nbim.no/contentassets/0660d8c611f94980ab0d33930cb2534e/nbim_discussionnotes_3-15.pdf) ·
[Alpha Architect: value & quality](https://alphaarchitect.com/value-and-quality-stocks/) ·
[Profitability factor, international](https://hedgefundalpha.com/strategies/the-profitability-factor-international-evidence/) ·
[WisdomTree quality & growth](https://www.wisdomtree.com/us/insights/blog/from-see-s-candies-to-a-systematic-strategy-the-case-for-quality-and-growth/pdf) ·
[IBKR: insider buying research](https://www.interactivebrokers.com/campus/traders-insight/securities/stocks/what-corporate-insider-buying-can-tell-investors-evidence-from-academic-research/) ·
[Ozkan, EFMA 2013](https://www.efmaefm.org/0efmameetings/EFMA%20ANNUAL%20MEETINGS/2013-Reading/papers/EFMA2013_0294_fullpaper.pdf) ·
[S&P Capital IQ insider study](https://press.spglobal.com/2013-10-28-S-P-Capital-IQ-Research-Finds-Hidden-Profits-in-Insider-Filings) ·
[Harvard CorpGov: opportunism](https://corpgov.law.harvard.edu/2015/09/22/opportunism-as-a-managerial-trait) ·
[S/R levels paper (arXiv 2101.07410)](https://ideas.repec.org/p/arx/papers/2101.07410.html)

## Reference: "Investing 101" deck (Roni's long-term approach)

**Source:** `~/Downloads/Investing 101.pptx`, by a friend of Jeff's (a software engineer
who runs a finance YouTube channel and says he's been profitable for 6 years). Read on
2026-10-31.

The method has six steps. Each is listed with how the bot could automate it:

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
    lags**: the bulk set is published after quarter end. Live trading would need daily
    EDGAR index or Form 4 XML for the current quarter (not built).
  - **10b5-1:** `SUBMISSION.AFF10B5ONE` (filing-level checkbox) exists only from
    about April 2023 (the SEC rule amendments). Earlier years need footnote text. We
    link footnotes to transactions via the `*_FN` columns and skip "not pursuant to"
    phrasing. Flag rates: about 58% of sales and 9% of purchases in 2024q1, versus 44%
    and 3% in 2015q1, when only footnotes were available. Pre-2023 plan coverage is
    therefore incomplete.
- **Implication:** fundamentals and insider signals are free and point-in-time. The
  insider signal also needs a "routine trader" filter (Cohen-Malloy-Pomorski), which we
  compute from the same data.

Sources: [arkolith EDGAR API guide](https://arkolith.com/blog/sec-edgar-api-guide) ·
[edgartools docs](https://edgartools.readthedocs.io/en/latest/configuration/) ·
[Kestra companyfacts plugin](https://kestra.io/plugins/plugin-edgar/sec-edgar-xbrl/io.kestra.plugin.edgar.xbrl.companyfacts) ·
[SEC Insider Transactions Data Sets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets) ·
[Data set readme (PDF)](https://www.sec.gov/files/insider_transactions_readme.pdf)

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
- **Implication:** prices for delisted names are available, so a survivorship-free
  backtest is possible. The *list* of what existed on each date has to come from
  elsewhere, e.g. EDGAR (insider SUBMISSION `ISSUERTRADINGSYMBOL` by filing date, or
  10-K filers by year). Delisting returns aren't in the bars (e.g. SIVB): model the
  last price plus a delisting haircut.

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

Sources: [Alpaca paper trading docs](https://docs.alpaca.markets/us/docs/paper-trading)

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

Sources: [Alpaca market data docs](https://docs.alpaca.markets/us/docs/about-market-data-api) ·
[Alpaca historical data guide](https://alpaca.markets/learn/fetch-historical-data) ·
[Massive vs Alpaca](https://massive.com/compare/massive-vs-alpaca) ·
[Alpaca API tutorial 2026](https://www.quantt.co.uk/resources/alpaca-api-tutorial)

## Pattern Day Trader (PDT) rule status

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31

- The SEC approved FINRA's Rule 4210 amendments on **2026-04-14**, and they took effect on
  **2026-06-04** (FINRA Regulatory Notice 26-10). The **$25,000 minimum and the
  "4 day trades in 5 days" count are gone**. They were replaced by intraday margin
  standards based on risk.
- Brokers get a transition period of up to about 18 months (sources say until roughly
  October 2027). They may keep applying the old rules until then, and they can set
  stricter house rules.
- **Implication:** day trading is no longer blocked for small accounts by regulation, but
  check how Alpaca currently treats PDT before running an intraday strategy live.

Sources: [TradeStation](https://www.tradestation.com/insights/2026/05/06/day-trade-rule-change/) ·
[E*TRADE](https://us.etrade.com/knowledge/library/margin/pattern-day-trading-rule-change) ·
[QuantInsti](https://www.quantinsti.com/articles/finra-pdt-rule-removal-2026/) ·
[TradeZero](https://tradezero.com/en-us/blog/the-usd25-000-day-trading-minimum-is-gone-here-s-what-it-means-for-you)
