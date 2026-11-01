# Literature audit 2026-11: strategy, signal, and method sections of RESEARCH.md

**Date:** 2026-11-01 · **Scope:** the nine RESEARCH.md sections listed below; other sections were audited
separately. Docs only: no code, config, trials or holdout were touched.

**Method.** We listed each section's key factual claims and checked each one against its primary source (the
journal page, SSRN/NBER/arXiv full text or abstract, an issuer or regulator page, the SEC/FINRA filing, or the
author's own blog for book claims). Search snippets and third-party blogs were not accepted as confirmation.
Full texts were read for Novy-Marx 2013, McLean-Pontiff, Chen-Velikov, Novy-Marx-Velikov, DeMiguel et al. 2020,
Harvey et al. 2018, Cederburg et al. 2020, Medhat-Schmeling 2022, Božović 2024, Gao et al. 2018, Jiang-Kelly-Xiu
2023 (Tables 3–4), the SPIVA YE2025 report, Rev. Rul. 2008-5, SR-FINRA-2026-021 and the arXiv pages. Where only
an abstract was available, the grade says so.

**Grades used inline in RESEARCH.md:**
- **[A]**: replicated, net of costs, out of sample. For a fact rather than an effect (a fee, a rule, a formula,
  an official statistic), [A] means verified from the official source.
- **[B]**: one credible study, or gross of costs, or in-sample only.
- **[C]**: unverified, abstract-only, vendor or blog source, or no source found.

## Totals

| Section | Claims checked | A | B | C | Errors found and fixed |
|---|---|---|---|---|---|
| Strategy evidence: what actually beats the market | 12 | 0 | 8 | 4 | 4 |
| Stock-selection signals: what survives | 14 | 6 | 6 | 2 | 3 (+1 internal inconsistency flagged) |
| Timing, allocation, ML, and intraday | 15 | 2 | 9 | 4 | 3 |
| Deflated Sharpe ratio | 5 | 5 | 0 | 0 | 0 (citation detail added) |
| Behavioral and pattern-recognition edges | 17 | 0 | 12 | 5 | 5 |
| Structural edges: taxes, leverage, costs | 16 | 7 | 5 | 4 | 4 |
| How professional quant funds work | 12 | 7 | 4 | 1 | 3 |
| Frontier AI/ML for market prediction | 13 | 1 | 9 | 3 | 3 |
| Books: actionable lessons | 13 | 4 | 6 | 3 | 3 |
| **Total** | **117** | **32** | **59** | **26** | **28** |

The main takeaway: only about a quarter of the claims reach grade A. The A-grade claims are mostly the
meta-evidence on decay and costs, plus formulas and fees. Most effect sizes that drove strategy choices are
gross, long-short and in-sample (B). That fits the bot's existing stance: assume small net edges, count every
trial, and use SPA and DSR.

## Per section

### Strategy evidence: what actually beats the market

**Checked:**
- Novy-Marx 2013 (profitability)
- DFA's 4.4% premium figure
- Novy-Marx & Medhat 2025
- Lakonishok-Lee 2001
- Jeng-Metrick-Zeckhauser 2003
- Cohen-Malloy-Pomorski 2012
- Insider selling
- Brock-Lakonishok-LeBaron 1992
- Moskowitz-Ooi-Pedersen 2012
- Huang et al. 2020
- Grimes
- arXiv 2101.07410 and Osler 2000

**Errors fixed:**
1. "Holds in 19 international markets." It is one pooled sample of 18 developed markets, 1990–2009.
2. "DFA ≈ 4.4%/yr, 1982–2014" has no primary source; it is a vendor figure. Removed.
3. "Insider signal strongest for CEO buys" is contradicted by the sources. JMZ found no difference for top
   executives, and CMP found the most informed traders are local, non-senior insiders.
4. The S/R paper (arXiv 2101.07410) was cited as evidence that support/resistance is weak. It actually finds
   that S/R levels interrupt intraday trends, though it never tests profits.

**Also:**
- The trend and TSMOM claims marked "from memory" are now verified.
- The Huang-Li-Wang-Zhou 2020 rebuttal was added.
- All blog sources were replaced with primary ones.

**Missing evidence added:** Novy-Marx & Medhat 2025. Profitability subsumes quality. Its premium doubled after
2006, which the authors call unsustainable; the authors are DFA-affiliated.

### Stock-selection signals: what survives (cross-sectional)

**Checked:**
- McLean-Pontiff
- Hou-Xue-Zhang
- Jensen-Kelly-Pedersen (JKP)
- Chen-Velikov
- Novy-Marx-Velikov
- DeMiguel et al. 2020
- Lewellen 2015
- Avramov-Cheng-Metzker
- Residual momentum
- Fundamental momentum
- Accruals
- Betting-against-beta (BAB) critique
- Sharpe standard error
- The Ken French table (our own computation; kept as is)

**Errors fixed:**
1. McLean-Pontiff decay "35–58%". The paper says 26% lower out-of-sample and 58% lower post-publication.
2. DeMiguel et al. "cuts costs 65%, doubles the significant signals". The paper says turnover falls 72%
   (24% → 6.7% a month), and jointly significant characteristics rise from 6 to 15.
3. Avramov's "−62% without microcaps" is a press figure. The abstract only says "considerably attenuates".

**Flagged (not changed):** the shortlist lists low accruals as a "Core" signal. Green-Hand-Soliman (2011) find US
accrual returns are no longer reliably positive. A warning is now next to the signal.

**Missing evidence added:**
- Chen, Lopez-Lira & Zimmermann (WP): post-sample returns are about 50% of in-sample, for peer-reviewed and
  data-mined signals alike.
- Israel & Moskowitz (JFE 2013): long-leg shares of size, value and momentum profits; value is weak in large
  caps.
- JKP caveats: the test is CAPM alpha, and profitability is displaced in the tangency portfolio.
- Chen-Velikov detail: price impact is excluded, so the true net figure is likely lower.

### Timing, allocation, ML, and intraday: evidence review

**Checked:**
- Harvey et al. 2018
- Cederburg et al. 2020
- Hurst-Ooi-Pedersen 2017
- SG Trend index figures
- Huang 2020
- Dual momentum (GEM)
- Faber 2007
- Pre-FOMC drift
- Gu-Kelly-Xiu
- Lazy Prices
- Taiwan day traders
- Brazil day traders
- Opening-range breakout (ORB)
- Gao et al. 2018
- MinBTL arithmetic

**Errors fixed:**
1. Volatility targeting was rated "moderate-strong (Sharpe 0.40 → 0.50)". The Harvey result is *uncapped*
   (exposure above 1 in calm markets), shows no gain in 1957–1987, and the Cederburg out-of-sample market test
   loses (0.42 vs 0.46). It is now rated: drawdown benefit [B], Sharpe gain not reliable [A].
2. "Taiwan day traders lost in all 15 years" is unverified. Replaced with the verified "< 1% reliably
   profitable net of fees".
3. "Lazy Prices up to 188 bps/month" is the best specification's long-short gross alpha, 1995–2014. Now
   labelled as such, with a pointer to our own failed R4-1 test.

**Also:**
- SG Trend figures are trade-press only [C]. Full-year 2025 (+2.4%) was added.
- The "DSR formulas from memory" warning was removed (they are now verified).
- MinBTL recomputed: 5.7 years for 5 trials and 9.9 years for 10.

**Missing evidence added:** Bongaerts-Kang-van Dijk (FAJ 2020). Plain vol targeting does not reliably raise
equity Sharpe; conditional (extreme-regime) scaling trims drawdowns.

### Deflated Sharpe ratio (multiple-testing correction)

**Checked:**
- PSR formula
- DSR SR₀ formula
- The worked example, re-derived independently: SR₀ = 1.789 annualized, DSR = 0.9004
- PSR venue: J. of Risk 2012
- Block-length correction: the code already applies Patton-Politis-White 2009, confirmed in
  `backtest/validation.py`

**Errors:** none.

**Context added:**
- Harvey-Liu 2020: the t-hurdle depends on the false-discovery rate you accept.
- Chen 2021: the counter-view that most published factors are true at |t| > 2.6.

### Behavioral and pattern-recognition edges

**Checked:**
- Medhat-Schmeling (STMOM): 5 sub-claims
- Božović
- Jiang-Kelly-Xiu (JKX)
- Lo-Mamaysky-Wang
- Head-and-shoulders claim
- Fischer-Krauss
- Robinhood herding
- Index-addition effect
- Buyback drift
- Earnings-announcement premium
- Large-cap reversal
- MAX effect
- VIX term structure

**Errors fixed:**
1. **STMOM "large-cap version nets 0.62%/month".** That figure is a different strategy: stocks above the NYSE
   median, 3×3 sorts. The top-500 result (0.42%/month, t = 4.91) is long-short and gross.
2. **STMOM "all profits on the long side, so it fits a long-only bot".** That comes from the full-universe
   decile strategy. The paper never tests long-only or top-500 long legs. A long-only sleeve is mostly market
   beta.
3. Božović's Sharpe gains are **not statistically significant**. This was omitted before; the journal is IRFA.
4. Index effect "7.4% → 0.3%". The paper says 7.6% (1990s) → 0.8% (2010s), and "< 1%" in the JF version.
5. "Head-and-shoulders loses before costs" has no source. Marked C.

**Also:**
- The −2 bps large-cap reversal figure is now sourced (Medhat-Schmeling, t = −0.19).
- The EA-premium claim is now sourced (Heater et al., CAR 2025).
- JKX numbers verified in the paper's tables (2.35 is the I5/R20 equal-weight Sharpe; I20 is 2.16).

**Missing evidence added:** no US out-of-sample replication of STMOM after 2018. A China replication finds
only reversal (2023).

### Structural edges: taxes, leverage, costs, and pre-2016 stock data

**Checked:**
- B1 tax drag (still [C], to be measured)
- Chaudhuri-Burnham-Lo
- Vanguard TLH
- AQR 30% cap on harvested losses
- Wealthfront
- Parametric
- Wash-sale rules
- 2026 tax rates
- Alpaca margin
- Alpaca lot method
- SSO / UPRO expense ratios
- VOO vs SPY
- SEC and FINRA fees
- SGOV yield
- OSAP signal count
- Leveraged-ETF volatility drag

**Errors and updates fixed:**
1. Wealthfront "tracks within 0.63%" is a *realized tracking error* figure.
2. "≈ 200 names for ≈ 1% TE (Parametric)" has no source. Removed.
3. **FINRA TAF is paused 2026-10-01 → 12-31** (SR-FINRA-2026-021). The 2027 rate was added. The SEC fee date
   was added.
4. OSAP "209 signals" is not confirmed; now "≈ 205".

**Confirmed:**
- SSO net expense ratio 0.84% (gross 0.88%); UPRO 0.88%.
- Alpaca margin 6.50%.
- CBL's 0.82% (1.08% unconstrained).
- Rev. Rul. 2008-5 (IRA repurchase makes the loss permanently disallowed).

**Missing evidence added:** Avellaneda-Zhang volatility drag, ≈ ½(L²−L)σ²/yr. No peer-reviewed live study of
vol-targeted leveraged-ETF portfolios was found, so the idea is grade C.

### How professional quant funds work, and a target architecture

**Checked:**
- Suhonen et al.
- Quantopian study
- Smart-beta decay
- SPIVA
- QUAL / USMV
- AQR Style Premia
- DeMiguel-Garlappi-Uppal 2009
- Ledoit-Wolf
- Gârleanu-Pedersen
- Knight Capital
- The 44-year arithmetic
- Harvey-Liu

**Errors fixed:**
1. Smart-beta "2.77%". The primary source is Huang-Song-Xiang, JFQA 2024: about 3% before ETF listing vs
   −0.5% to −1% after.
2. SPIVA "84%" is the year-end-2024 figure. Year-end 2025 is 85.6%.
3. "QUAL trailed SPY over 10 years" is unverified. Marked.

**Confirmed:** AQR Style Premia lost 12.4%, 8.2% and 22.0% in 2018–2020 (SEC filing).

### Frontier AI/ML for market prediction (2023–2026)

**Checked:**
- Sarkar-Vafa
- Gao-Jiang-Yan
- Lopez-Lira-Tang-Zhu
- Glasserman-Lin
- ChronoBERT / ChronoGPT
- The 54% figure
- Kim-Muhn-Nikolaev withdrawal
- TradingAgents
- FINSABER
- arXiv 2608.31041
- Time-series foundation models (TSFM)
- Kelly-Malamud-Zhou, with the Nagel and Buncic critiques
- Reinforcement learning (RL) and graph neural networks (GNN)

**Errors fixed:**
1. The Gao-Jiang-Yan title is "Detecting Lookahead Bias in LLM Forecasts".
2. arXiv 2608.31041 is an agentic-trading survey, not an alpha-mining survey.
3. The TSFM paper reports no LightGBM figure, and CatBoost's R² is also slightly negative. "Beaten by
   LightGBM/CatBoost" was reworded.

**Confirmed:** the Kim et al. withdrawal (arXiv comment quoted).

**Missing evidence added:** Lopez-Lira & Tang. LLM news predictability is concentrated in small stocks and short
positions, so large-cap long-only use needs a haircut. DatedGPT is already covered in the 2026-11 monthly scout.

### Books: actionable lessons (Book Playbook)

**Checked:**
- Carver's "live = 0.75× backtest"
- Speed limit
- Forecast scaling
- Forecast diversification multiplier (FDM)
- 95% correlation rule
- 10% buffer
- Kelly
- Half-Kelly
- Fundamental-law arithmetic
- Transfer coefficient (TC)
- Aronson
- Berkin-Swedroe
- Meta-labeling / causal factor investing
- *The Art and Science of Trading* release date

**Errors fixed:**
1. **"Live Sharpe ≈ 0.75× backtest (Carver)" has no Carver source.** The nearest data point, Suhonen, is about
   0.25×. B1's conclusion ("drawdown control, about 0 Sharpe edge") stands and gets stronger.
2. Fundamental-law arithmetic: about 830 years at TC = 1, not about 600.
3. Clarke et al.: the 0.3 transfer coefficient is the multi-constraint case, not long-only alone.

**Confirmed:** *The Art and Science of Trading* (Harriman House) is out on 1 December (Carver's 2026-09-04 post).

## Implications for running strategies

These are review notes in ISSUES.md Backlog, not config changes.

| Strategy (slot) | What the audit changes | Suggested review |
|---|---|---|
| B1 `spy_voltarget` (slot1, champion) | With a 1.0 cap, the literature supports drawdown and left-tail control, not a Sharpe gain. The 0.75× haircut was unsourced; real decay may be larger. | Judge B1's paper and live record on max drawdown, worst month and time underwater vs SPY, not Sharpe. Keep expectations at "about 0 Sharpe edge". |
| `b1_trend_blend`, `spy_carver`, `core_portfolio` (slot8) | Trend evidence is [B]: century-long and multi-asset but gross; single-asset predictability is contested (Huang 2020); recent CTA years are weak. The Carver rules mostly check out [B]. | No change. `core_portfolio`'s diversification across return sources is the best-supported design. Don't add trend variants (trial budget). |
| `core_growth` (slot5, leveraged ETFs) | Volatility-drag theory [A] supports de-levering when vol rises, which the design does. No peer-reviewed live evidence exists for vol-targeted leveraged-ETF portfolios [C]. The fee table is confirmed (SSO 0.84% net, UPRO 0.88%). The sim already models a 0.50% swap spread and was checked against real funds. | Treat R7-1's pass as backtest-only evidence. In the G3 shadow test, track the real-vs-synthetic gap per fund (TMF and TYD differed by about 1 pp a year in our data check). |
| `stmom_top500_long` (slot2, learning) | **Most consequential.** The paper's net-of-cost number is a different strategy. The long-side result is full-universe. Long-only top-500 was never tested, and there is no out-of-sample replication. | Keep it as a learning slot only. Never promote it on the paper's evidence. If it is ever re-registered, the bar is excess return vs SPY, not the long-short spread. |
| `quality_core` (slot3, learning) | Profitability is the best-supported stock signal, but recent premia look unsustainably high (Novy-Marx & Medhat), it is displaced in JKP's tangency portfolio, and the accruals leg is dead in the US. | No change (already failed its bar). For any v2, expect about half the backtest return (Chen-Lopez-Lira-Zimmermann). |
| `smallmid_composite` (slot6, learning) | Chen-Velikov's ceiling of about 20 bps/month for combinations, net, is confirmed [A]. Small caps are where gross anomalies are strongest, but costs eat most of it. | No change. Expect forward excess return near 0. |

## Plain-English summary

1. We checked 117 facts in nine research notes against the original papers; 28 were wrong, overstated or
   unsourced, and all are fixed in place.
2. The most important fix: the short-term momentum study behind slot2 never tested the long-only version the bot
   runs, and its "after costs" number belongs to a different strategy, so slot2 stays a learning test.
3. Volatility targeting (B1) is well supported for cutting crashes, but not for raising return per unit of
   risk once leverage is capped at 1×, so B1 should be judged on drawdowns.
4. The general research says published stock signals keep about half their backtest return, and roughly
   2% a year at best after costs, so "small edge or none" is the honest expectation.
5. Nothing in the running config needs to change; the notes are filed in ISSUES.md for review.
