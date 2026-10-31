# Research Log

> **Check here before searching the web.** Every topic lists the date it was researched,
> its sources, and the findings. If a topic is time-sensitive (prices, regulations, API
> limits) and older than **90 days**, re-verify it online, then update the entry in place.
> Don't add a duplicate.
>
> Format: `## Topic` → **Researched:** date · **Re-verify by:** date (for time-sensitive
> topics) → findings → sources. Newest topics go at the top. Mark retracted findings ~~like this~~.

## Index

- [Alpaca historical universe data (delisted names, survivorship)](#alpaca-historical-universe-data-delisted-names-survivorship)
- [Deflated Sharpe ratio (multiple-testing correction)](#deflated-sharpe-ratio-multiple-testing-correction)
- [Our backtest results](#our-backtest-results)
- [Strategy evidence: what actually beats the market](#strategy-evidence-what-actually-beats-the-market)
- [Reference: "Investing 101" deck (Roni's long-term approach)](#reference-investing-101-deck-ronis-long-term-approach)
- [SEC EDGAR free fundamentals and insider data](#sec-edgar-free-fundamentals-and-insider-data)
- [Alpaca paper trading: keys and simulation limits](#alpaca-paper-trading-keys-and-simulation-limits)
- [Broker choice: Alpaca vs IBKR vs Tradier](#broker-choice-alpaca-vs-ibkr-vs-tradier)
- [Alpaca market data plans (free IEX vs paid SIP)](#alpaca-market-data-plans-free-iex-vs-paid-sip)
- [Pattern Day Trader (PDT) rule status](#pattern-day-trader-pdt-rule-status)

---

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

**Takeaways:** a plain trend filter cuts losses in crashes but gives up a lot of return
in a strong bull decade. Its whipsaws (selling, then rebuying higher) cost more than the
crashes it dodged. It's a risk reducer, not a market beater, on its own. Next we'll test
it as a *timing filter on top of* stock selection (S1), not as a standalone strategy.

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
- Form 4 (insider) endpoint details weren't found. Next step: check sec.gov's
  "Accessing EDGAR Data" page, or the `edgartools` library.

Sources: [arkolith EDGAR API guide](https://arkolith.com/blog/sec-edgar-api-guide) ·
[edgartools docs](https://edgartools.readthedocs.io/en/latest/configuration/) ·
[Kestra companyfacts plugin](https://kestra.io/plugins/plugin-edgar/sec-edgar-xbrl/io.kestra.plugin.edgar.xbrl.companyfacts)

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
