# Practitioner lessons: books, professional quant funds, the Investing 101 deck

> **Last reviewed:** 2026-11-01 · **Re-verify by:** 2027-11-01 (yearly); re-check Books when Carver's new book is out (2026-12-01)
> **Grade summary:** mixed: formulas/official stats A, effect sizes B, several book rules of thumb C; deck C (RONI-1 rules test 2026-11-01: ❌ FAIL, C)
> **Related slots:** all (allocator, monitor tiers, demotion rules)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Books: actionable lessons (Book Playbook)", "How professional quant funds work, and a target architecture" and "Reference: Investing 101 deck".

## Books: actionable lessons (Book Playbook)

**Researched:** 2026-10-31 by the research agent, from free author papers, blogs, and
reviews (no copyrighted text) · re-check when Carver's *The Art and Science of Trading*
comes out (2026-12-01, Harriman House, per Carver's 2026-09-04 post [A]), since it covers unleveraged stock
and ETF systems, exactly our setting (2026-12-13: publisher lists it as out 2026-12-01; not yet read) · **audited 2026-11-01** (A/B/C grades: see Strategy evidence)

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

**Tested 2026-11-01 (RONI-1, exploration, DEV only): ❌ FAIL, grade C** →
[roni_method_2026-11](../results/roni_method_2026-11.md), prereg `research/prereg/explore_roni_method.md`. Steps 3–7
as fixed rules on the point-in-time top 500 (debt/assets < 0.5; revenue and net income positive and growing; rank
by gross profitability; +0.10 rank boost for net insider buying; hold only above the 200-day average; 25 names,
scale in 1/3 a month, rest in T-bills); steps 1–2 omitted (need a paid LLM read).
- 2016-12-30 → 2022-12-30 at 5 bps: **6.7%/yr, Sharpe 0.40 vs SPY 11.2%, 0.57**; max DD −26% vs −34%. Profitable,
  yet ~4.5 points a year behind the index. 9 pre-registered variants, SPA p = 1.00 (all negative), DSR 0.02 (N 499).
- **Ablations:** the trend gate (step 6) costs the most (−3.5 pp/yr; `no_trend` 10.2%, Sharpe 0.51, ≈ SPY within
  noise); the insider boost (step 5) ≈ 0 (it touches 1–20 names a month; small-cap effect, consistent with X3).
- **Tech:** tech names were 19% of the portfolio but ~55% of its gains; the mega-cap leaders only 2.8% (equal
  weight underweights them), while XLK beat SPY by 7 pp/yr. A tech-led bull market favors the cap-weighted index.
- **Lesson for Jeff:** a sensible, disciplined screen still trails a cheap index fund; SPIVA YE2025: 85.6% of US
  large-cap funds trailed the S&P 500 over 10 years [A]. Roni's judgment (steps 1–2) is untested.
