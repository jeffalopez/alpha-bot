# Research Log

> **Check here before searching the web.** Every topic lists the date it was researched,
> its sources, and the findings. If a topic is time-sensitive (prices, regulations, API
> limits) and older than **90 days**, re-verify it online, then update the entry in place.
> Don't add a duplicate.
>
> Format: `## Topic` → **Researched:** date · **Re-verify by:** date (for time-sensitive
> topics) → findings → sources. Newest topics go at the top. Mark retracted findings ~~like this~~.

## Index

- [Long price history (pre-2016) for ETF robustness checks](#long-price-history-pre-2016-for-etf-robustness-checks)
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
  2017-11-30, so Alpaca shows a fake **+100% day**. Any DEV strategy that uses Alpaca BIL as
  cash is off by that much (see ISSUES.md → Known Bugs). Yahoo has it right.
- **Alpaca misses two SPY dividends** (ex-dates 2016-03-18 and 2018-06-15, about 0.5% each):
  the Alpaca adjusted/raw ratio doesn't step on those dates. That accounts for SPY's
  +15 bp/yr, so our DEV SPY benchmark is understated by about 1% in total. The effect is
  small and slightly favors strategies when they're compared with SPY.
- **On volatile days, Alpaca's daily close isn't the official close.** On 2020-03-12 Alpaca's
  raw SPY close is 255.24 vs the official 248.11 (Yahoo); on 03-18 it's 235.69 vs 240.00.
  This fits post-close prints being included in the SIP daily bar (likely, not confirmed).
  It's noise rather than bias: IWM, EFA, EEM, GLD, and VNQ CAGRs agree to <1 bp. It
  explains every large single-day diff in March 2020.
- DBC 2018-12-26: a one-day 136 bp disagreement around the Dec-2018 distribution (ex
  12-24). It's unresolved which vendor is right. Cost: −21 bp/yr over DEV.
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
- Fix the Alpaca BIL bug before trusting any DEV result that holds BIL.

Sources: [pandas-datareader #1012 (Stooq key)](https://github.com/pydata/pandas-datareader/issues/1012) ·
[Fund Manager forum: Stooq limits](https://fundmanagersoftware.com/forum/viewtopic.php?p=28786) ·
[Stooq on API Evangelist](https://providers.apievangelist.com/providers/stooq/) ·
[Tiingo docs: rate limits](https://www.tiingo.com/documentation/general) ·
[QuantStart: Tiingo coverage](https://www.quantstart.com/articles/evaluating-data-coverage-with-tiingo/) ·
[yfinance README (points to Yahoo's terms)](https://github.com/ranaroussi/yfinance) ·
[FRED DTB3](https://fred.stlouisfed.org/series/DTB3) ·
[Faber, A Quantitative Approach to Tactical Asset Allocation](https://papers.ssrn.com/abstract=962461)

---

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
| **Intraday** | Retail day traders lose (Taiwan: losses in all 15 years; Brazil: 1.1% earned more than minimum wage). Opening-range breakout nets to about 0 after costs | Low priority. Test only the Gao et al. 2018 last-half-hour SPY momentum on 1-minute bars with 2+ bps per side. A cost drag of 2–5% a year eats most of the edge. **Tested 2026-10-31 (Gao + noise-area, 6 trials): all fail after costs. See [Our backtest results → Intraday](#intraday-s3--pre-registered-trials-2026-10-31)** |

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
e.g. Yahoo/Stooq) as an extra robustness check for ETF-level strategies. *Built 2026-10-31:
Yahoo + FRED, PRE_DEV 1993–2015. See [Long price history](#long-price-history-pre-2016-for-etf-robustness-checks).*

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
