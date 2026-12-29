# Strategy evidence: what the literature says beats the market

> **Last reviewed:** 2026-11-01 (EAP section 2026-11-02) · **Re-verify by:** 2027-11-01 (literature, yearly); Alpaca/regulatory bullets of the 2026-11 scout: 2027-01-31
> **Grade summary:** mostly B (gross, long-short, in-sample); A only for meta-evidence on decay and costs (McLean-Pontiff, Chen-Velikov, Cederburg); support/resistance C
> **Related slots:** slot1 B1 (vol targeting), slot2 STMOM, slot3 A1 quality, slot6 SM-1; SCV-1 exploration (small-value tilt; SCV-INTL confirmation FAIL narrowly, 2026-11-01); TM-1 theme momentum (FAIL, 2026-11-02)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Strategy evidence: what actually beats the market", "Stock-selection signals: what survives (cross-sectional)", "Timing, allocation, ML, and intraday: evidence review" and "Monthly research scout, 2026-11". The first two overlap on profitability/quality and insider buying: the first is the short verdict, the second the detailed per-signal evidence.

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
  sales not, mainly in small firms. Jeng-Metrick-Zeckhauser (REStat 2003): purchases earn ~~≈ 40 bps/month~~ > 6%/yr abnormal
  (✎ 2026-12-29: 40 bps/month is the 1999 NBER draft), **for the insiders themselves from the day after the trade, not for a reader of the later filing**;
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
- Most *themes* replicate ~~globally~~, except seasonality, leverage, and size (Jensen-Kelly-Pedersen, JF 2023;
  judged on CAPM alpha, weaker in micro caps) [A]. ✎ 2026-12-29: that by-theme result (10 of 13 themes ≥ 75%) is for the
  **US**; the world figure, 84.9%, isn't split by theme in the text read. In their tangency portfolio, profitability, investment and
  size are the themes other factors displace.
- **Net of costs and decay, the average anomaly earns about 4 bps/month (strongest ≈ 10 bps), and
  combinations about 20 bps/month (≈2.4%/yr)** (Chen & Velikov, JFQA 58(3) 2023, online 2022; 204 anomalies; price impact
  excluded, so truth is likely lower) [A]. That's the realistic ceiling.
- Long-only: long legs supply nearly all of size, ≈ 60% of value and ≈ half of momentum profits; value is weak in
  the largest stocks (Israel & Moskowitz, JFE 2013) [B].
  *Our own small/mid test (SM-1, 2026-10-31, ranks 501–2000 with spread costs):* the composite beats IWM after
  conservative costs (excess Sharpe 0.59 vs 0.42) but not SPY (0.63), and only net issuance has a t ≈ 2 IC; see
  [Our backtest results → SM-1](backtest-results.md#our-backtest-results).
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

### Small-cap value tilt: own deep-history test (SCV-1, 2026-11-01)

*Exploration, prereg `research/prereg/explore_scv1_smallvalue_tilt.md`; full result
[explore_scv1_smallvalue_tilt](../results/explore_scv1_smallvalue_tilt.md); 7 registry rows `scv_tilt`.*
- 75% French market + 25% French 2×3 SMALL HiBM (value-weighted), December rebalance, net of 0.25%/yr (sleeve),
  0.09%/yr (market), era internal costs and 10 bps rebalance: **+1.22 pp/yr CAGR, t 3.34, 1926–2015**; Sharpe
  0.442 vs 0.412; max DD −84.7% vs −83.7%; 7/9 decades positive; plateau 15/35% both pass. ✅ PASS (exploration) [B].
- **Decay:** pre-1963 +0.94 (t 1.76), 1963–2015 +1.41 (t 3.67), **1994–2015 +0.88 (t 1.45)**, 2006–15 −0.51,
  DEV 2016–22 +0.02 (report only). Consistent with McLean-Pontiff decay; live DFSVX vs SPY +0.76 (t 0.6),
  −3.1 since 2016 (evidence map, already seen).
- Crashes: lost more than the market in 19 of 28 bears (median ratio 1.08), recovered faster in 20 of 28: a
  risk premium, not a shield. Rebalance tax ≈ 0.23–0.25 pp/yr at 15% in a taxable account.
- **For us:** a defensible long-run tilt for the equity leg (AVUV 0.25%, DFSV, VBR, IJS); post-publication
  evidence is not significant, so it cannot be graded A for "beats SPY". Confirmation would need unseen data
  (French international 2×3, forward paper).
- **International confirmation (SCV-INTL, 2026-11-01, prereg `research/prereg/scv_intl.md`, result
  [scv_intl](../results/scv_intl.md), 13 rows):** same rule on French international 2×3 (USD), 1990-07 → 2015-12.
  Excess positive in **4/4** disjoint regions (Europe +0.67, Japan +0.65, Asia Pacific ex Japan +0.65, North
  America +0.78 pp/yr; each t 1.0–1.6), Developed ex-US +0.90 (t 1.81), but **pooled t 1.96 < the pre-set 2.0
  → ❌ FAIL (narrowly)**; fresh ex-US regions only t 1.71; DEV 2016–22 pooled +0.03 (report only). Reading: the
  sign is pervasive, the size is not distinguishable from zero in 25 years at a 25% tilt. **Grade stays B**
  (cap: no A for "beats the market" until forward data; the 1990–2015 international window is now used up).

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
   Not promising. See [E-PEAD8K](results-exploration-edgar.md#e-pead8k-post-earnings-drift-keyed-to-the-8-k-item-202-exploration-dev-only-run-2026-10-31--not-promising).*
6. **52-week-high proximity:** close / 252-day max high.
7. **Residual 12-1 momentum, volatility-scaled** (FF3 residuals, 36 months). About double
   raw momentum's Sharpe (≈ 0.90 vs 0.45 gross, 1926–2009; Blitz-Huij-Martens, JEF 2011) [B]; crash-prone.
8. **Industry momentum** (6-month, FF-49 industries via SIC). Low weight.
   *Tested 2026-11-02 (TM-1, DEV, top-500, point-in-time SIC): PSR 0.51, IC t 0.9 → FAIL; see
   [Theme riding](#theme-riding-industry-momentum-and-crash-managed-stock-momentum-2026-11-02).*

Optional: ~~FINRA days-to-cover (free, using the publication date)~~ ✎ 2026-11-02: FINRA's free files cover exchange-listed stocks only from June 2021, so there's no free point-in-time history for DEV → [alt-data-behavioral](alt-data-behavioral.md#short-interest-and-fails-to-deliver-free-point-in-time-data-check-2026-11-02). Also Lazy Prices
(10-K similarity), from the timing review above.

**Don't bother:** analyst revisions (not free), short-term reversal, calendar
seasonality, low-beta/BAB as alpha (use for sizing only), standalone Piotroski, asset
growth, size, standalone value, deep learning stock pickers (Avramov-Cheng-Metzker, Mgmt Sci 2023: excluding
microcaps, distressed firms or high-vol periods "considerably attenuates" ML profits [B]; ✎ 2026-12-29: the same abstract says
the signals stay profitable on the long side and in recent years; the "−62%" figure is press-only [C]), and microcap-only anomalies. BAB's returns come mostly from hidden equal-weighting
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
the DSR formulas were verified (see [Deflated Sharpe ratio](validation-methods.md#deflated-sharpe-ratio-multiple-testing-correction))

**Bottom line:** no credible timing or allocation overlay reliably beats SPY's *CAGR* in a
bull decade like 2016–2026. The realistic win is a **higher Sharpe and smaller drawdown**.
Beating SPY's CAGR from there requires leverage, which our risk policy currently forbids.

| Approach | Evidence | Verdict / spec |
|---|---|---|
| **Volatility targeting (SPY)** | **Drawdown/left-tail benefit [B]; Sharpe gain not reliable [A].** Harvey et al. (JPM 2018): US equities 1927–2017 Sharpe 0.40 → ≈ 0.48–0.51, net ≈ gross, but *uncapped* (exposure > 1 in calm markets) and no gain in 1957–1987. Cederburg et al. (JFE 2020): 53 of 103 vol-managed strategies beat unmanaged (8 significant); real-time market combination Sharpe 0.42 vs 0.46 (✎ 2026-12-29: that is a *mix* of managed and plain market, p 0.64; scaling the market directly, as B1 does, gives 0.51 vs 0.42 in sample 1926–2016, p 0.30: also not significant). Bongaerts-Kang-van Dijk (FAJ 2020): plain vol targeting doesn't consistently help equity Sharpe; scaling only in extreme regimes trims max DD. *Audit 2026-11: was "moderate-strong"; with our 1.0 cap the expected benefit is drawdown, not Sharpe* | **#1 overlay.** `w = min(cap, σ_target/σ̂_20d)`, σ_target set from development-period SPY volatility, cap 1.0, rebalance only if \|Δw\| > 0.10 |
| **Multi-lookback trend, partial exposure** | Trend is strong over a century, multi-asset, gross (Hurst-Ooi-Pedersen, JPM 2017) [B], weak recently (SG Trend ≈ −4% 2023, −10.5% to 26 Jun 2025, +2.4% full-year 2025 [C, trade press]). Huang et al. (JFE 2020): single-asset time-series predictability is weak [B] | **#2.** `exposure = mean over n∈{1,3,6,9,12} months of 1[P > SMA_n]`, monthly, optional 2% band. Targets our 200-day whipsaw problem |
| Trend × volatility combination | Hurst-Ooi-Pedersen construction | **#3.** `w = exposure × min(1, σ_target/σ̂)` |
| Dual momentum (GEM) | Practitioner, in-sample; no audited post-2016 record [C] | #4. SPY vs BIL hurdle → SPY/VEU, else AGG. Test 12-month and blended 1/3/6/12-month as 2 pre-registered trials |
| Faber GTAA-5 (10-month SMA) | Robust across 6–12 month lookbacks, in-sample 1972–2005 plus an 11-year OOS update (Faber 2007/2013) [B] | #5. SPY, EFA, IEF, VNQ, DBC, cash in BIL. Better Sharpe and drawdown, lower CAGR |
| Turn-of-month and May–Oct tilt | Mixed. ✎ 2026-11-01: May–Oct has an out-of-sample record (Andrade et al. FAJ 2013) [B], see Queue refill 2026-11-01 below | #6, only as a modifier (exit veto, 0.7× in summer) |
| Pre-FOMC drift | Gone after 2015 (Kurov-Wolfe-Gilbert, FRL 2021) [B] | ❌ skip |
| Sector rotation, overnight-only, ML timing of SPY | Weak; too few observations (about 120 months) | ❌ skip |
| **ML cross-sectional** (Gu-Kelly-Xiu 2020) | Real in-sample [B], but profits shrink a lot outside microcaps/distressed names (Avramov-Cheng-Metzker 2023) [B]; our E1 found none | LightGBM on 20–40 free features, monthly, rank target, long top decile. Purged walk-forward. Later phase |
| **Lazy Prices** (10-K text changes, Cohen-Malloy-Nguyen, JF 2020) | Up to 188 bps/month *alpha*, best specification, long-short, gross, 1995–2014 [B]. Our R4-1 IC test failed | Cheap: TF-IDF cosine similarity of Item 1A/7 year over year from EDGAR, **no LLM needed**. Underweight the bottom quintile. Selection add-on for S1 |
| LLM news sentiment | Real but decaying and crowded; needs a paid news feed | ❌ for now |
| **Intraday** | Retail day traders lose (Taiwan 1992–2006: < 1% reliably profitable net of fees, Barber-Lee-Liu-Odean [B]; Brazil: 1.1% of persistent traders earned more than minimum wage, Chague et al. [B]). Opening-range breakout ≈ 0 after costs [C, blog]. *Audit 2026-11: "losses in all 15 years" unverified, replaced* | Low priority. Test only the Gao et al. (JFE 2018; SPY 1993–2013, R² 1.6%, 0.8% ex-crisis days [B]) last-half-hour SPY momentum on 1-minute bars with 2+ bps per side. A cost drag of 2–5% a year eats most of the edge. **Tested 2026-10-31 (Gao + noise-area, 6 trials): all fail after costs. See [Our backtest results → Intraday](results-intraday.md#intraday-s3--pre-registered-trials-2026-10-31)**. **Round 2 (auction-only fills, overnight and month-end flows, R2I-1 … R2I-5): nothing graduates. See [round 2](results-intraday.md#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)** |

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
Yahoo + FRED, PRE_DEV 1993–2015. See [Long price history](long-history-data.md#long-price-history-pre-2016-for-etf-robustness-checks).*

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
- **Alpaca / regulation** [A]. PDT: see [the PDT entry](broker-alpaca-live.md#pattern-day-trader-pdt-rule-status) (SEC approval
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
[Chen-Velikov](https://doi.org/10.1017/S0022109022000874) · [Cederburg et al.](https://doi.org/10.1016/j.jfineco.2020.04.015) ·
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

## Queue refill 2026-11-01: sources for the new research-queue ideas

**Researched:** 2026-11-01 by the main session (fresh web search after checking this file; abstracts, journal
records and author pages read; the two PDFs could not be text-extracted, so table numbers are marked unverified)
· **Re-verify by:** 2027-11-01. Used by `research/QUEUE.md` entries r31-oos … country-mom. No backtest was run for
any of them (ideas only, no peeking).

| Idea (queue id) | Source (what was read) | Grade | What it means for the bot |
|---|---|---|---|
| r31-oos, r31-iwm, trend-def-12m | Moskowitz-Ooi-Pedersen, JFE 2012 (already cited in R3/R4 preregs) · Georgopoulou & Wang, *Review of Finance* 21(4):1557–1592 (2017), doi 10.1093/rof/rfw048: time-series momentum in equity and commodity indices 1969–2015, developed and emerging; the DM/EM gap disappears once currency is controlled for (abstract read) | **B** (gross, futures/indices; full text unread) | Trend in equity indices is pervasive across countries, so R3-1 on unseen countries/years is a fair robustness test; it is not evidence that R3-1's *Sharpe* beats buy-and-hold (Huang et al. JFE 2020, single-asset predictability weak [B]; our 1970–92 deep check: R3-1 0.24 vs market 0.28) |
| core-tranche | Hoffstein, Sibears & Faber, "Rebalance(ing) Timing Luck: The Difference between Hired and Fired", *Journal of Index Investing* (2019; year from Newfound's link date): timing luck = dispersion between identical portfolios rebalanced on different dates; N equally weighted staggered sub-portfolios cut it ≈ 1/N; replicated factor index with > 40% calendar-year gaps from the schedule alone (abstract + CXO summary read) | **B** | Our core's PRE_DEV evidence is one rebalance-date path; tranching the monthly sleeve is an execution change with no expected cost in mean |
| core-tranche (size) | Newfound blog, Nov 2019 ("The Dumb (Timing) Luck of Smart Beta"): annualized timing luck 1.1–4.4% for 100-stock semi-annual factor books · Gabriel, Pagani & Zarattini 2025 (Concretum, GTAA rebalance-date variation, no numbers on the page) · Zarattini & Pagani, SSRN 5747964 (2026): monthly US momentum best-vs-worst schedule ≈ 350 bps CAGR; tranching costs can exceed benefits for small books | **C** (practitioner) | Effect is largest for concentrated, high-turnover books; for our 6-ETF sleeve expect a small effect. Per-trade fixed costs matter, per-dollar costs don't |
| core-lag1 | Volatility clustering (Bollerslev 1986; Moreira-Muir JF 2017 use last month's vol) [B, in repo] · delayed-execution checks: practitioner only (CXO SACEMS note; a 1-day skip cuts the Han-Zhou-Zhu trend factor, Aalto thesis) | **C** for the delay literature | An engineering robustness check, not a premium: the hands-off bot self-heals a missed run on the next session, so the core's evidence must survive a one-day slip |
| halloween-postpub | Bouman & Jacobsen, *AER* 92(5):1618–1635 (2002), doi 10.1257/000282802762024683: Nov–Apr returns above May–Oct in 36 of 37 markets (record + citing summaries) · Andrade, Chhaochharia & Fuerst, *FAJ* 69(4):94–105 (2013): out-of-sample on the same 37 markets, 14 more years, effect persists (≈ 10 pp half-year gap) · Jacobsen & Zhang, *J. Int. Money & Finance* 110 (2021): 108–114 markets, UK since 1693, present in all 37 countries 1998-09 → 2011-04 (working paper read) | **B** (gross, in-sample + one OOS decade; no cause agreed) | ✎ Updates "Turn-of-month and May–Oct tilt: Mixed" above: the May–Oct part has an out-of-sample record. A post-2002 test on country ETFs is genuinely unseen for us. Causal story weak (seasonal risk aversion), so even a PASS is B at best |
| b1-shy-riskoff | Frazzini & Pedersen, "Betting Against Beta", JFE 2014: Treasury BAB (long short maturities, short long ones) Sharpe ≈ 0.81–0.85, 1952–2009; risk-adjusted return falls with maturity (working-paper numbers; published table unverified) | **B** | De-risked B1 capital in 1–3y Treasuries instead of bills should earn a small premium (+0.1–0.3 pp/yr on B1); 1994 and 2022 are the risk |
| gem-dual-mom | Antonacci GEM (already above, row "Dual momentum (GEM)") | **C** | Never tested; lowest-prior trend-family member, queued for completeness |
| country-mom | Asness, Moskowitz & Pedersen, "Value and Momentum Everywhere", *JF* 68(3) 2013: momentum premia in all eight asset classes incl. country equity index futures (abstract and summaries read; country-index Sharpe **unverified**) | **B** (gross, long-short) | Long-only top-3 rotation of 8 markets keeps little of a long-short premium; sector RS already failed → prior: fails |

Sources: [Georgopoulou-Wang (IDEAS)](https://ideas.repec.org/a/oup/revfin/v21y2017i4p1557-1592..html) ·
[Hoffstein-Sibears-Faber (Newfound)](https://www.thinknewfound.com/rebalance-timing-luck) ·
[CXO on rebalance timing](https://www.cxoadvisory.com/calendar-effects/rebalance-timing-noise/) ·
[Newfound timing-luck posts](https://blog.thinknewfound.com/tag/rebalance-timing-luck/) ·
[Zarattini-Pagani tranching](https://concretumgroup.com/the-tranching-dilemma-a-cost-aware-approach-to-mitigate-rebalance-timing-luck-in-factor-portfolios/) ·
[Concretum GTAA](https://concretumgroup.com/global-tactical-asset-allocation/) ·
[Bouman-Jacobsen (EUR record)](https://pure.eur.nl/en/publications/the-halloween-indicator-sell-in-may-and-go-away-another-puzzle/) ·
[Andrade et al. FAJ 2013](https://ideas.repec.org/a/taf/ufajxx/v69y2013i4p94-105.html) ·
[Jacobsen-Zhang JIMF 2021](https://ideas.repec.org/a/eee/jimfin/v110y2021ics0261560620302242.html) ·
[Frazzini-Pedersen BAB](https://www.johnhcochrane.com/s/BettingAgainstBeta.pdf) ·
[AMP 2013](https://www.johnhcochrane.com/s/Value-and-Momentum-Everywhere.pdf)

## Theme riding: industry momentum and crash-managed stock momentum (2026-11-02)

**Researched:** 2026-11-02 for TM-1 (`research/prereg/explore_theme_mom.md`, Jeff's "chips while AI grows" question).
RESEARCH.md checked first: Moskowitz-Grinblatt was already graded here (2026-11-01 scout, [A], horizon claim softened);
Jegadeesh-Titman, Barroso-Santa-Clara and Daniel-Moskowitz were only linked, never graded, so they were looked up fresh
(journal records and abstracts read; full texts not read, so table numbers are marked unverified) · **Re-verify by:**
2027-11-02.

| Claim | Source (primary) | Grade | Use here |
|---|---|---|---|
| Stocks with high 3–12-month past returns keep outperforming for months; reverses in later years | Jegadeesh & Titman, "Returns to Buying Winners and Selling Losers", *JF* 48(1):65–91 (1993), doi 10.1111/j.1540-6261.1993.tb04702.x (record read; the oft-quoted ≈ 1%/month for 12/3 is from summaries: **unverified**) | **B** (replicated widely, but gross, long-short; large-cap long-only weaker per Israel-Moskowitz 2013) | TM-B's 12-1 top-decile rule |
| Industry momentum is strong and prevalent; individual-stock momentum is much weaker once industry momentum is controlled; holds after size, B/M and microstructure controls | Moskowitz & Grinblatt, "Do Industries Explain Momentum?", *JF* 54(4):1249–1290 (1999) (abstract re-read 2026-11-02) | **A** for the in-sample fact; **B** for investability (gross, long-short; replications mixed ex-US) | TM-A's FF-49 industry rule |
| Momentum's risk is predictable; scaling it to constant vol nearly eliminates crashes and nearly doubles its Sharpe | Barroso & Santa-Clara, "Momentum has its moments", *JFE* 116(1):111–120 (2015), doi 10.1016/j.jfineco.2014.11.010 (abstract read; the 6-month realized-variance window and 12% target are from secondary descriptions: **unverified**) | **B** (long-short WML, gross) | TM-B's vol scaling (126-day window) |
| Momentum crashes happen in "panic" states, after market falls and when the market rebounds; a dynamic strategy using forecasts of momentum's mean and variance roughly doubles static momentum's alpha and Sharpe | Daniel & Moskowitz, "Momentum crashes", *JFE* 122(2):221–247 (2016), doi 10.1016/j.jfineco.2015.12.002 (abstract via the journal record and NBER w20439) | **B** (long-short, gross; the crash is mostly a short-leg event) | Why a long-only test may gain less from crash protection |
| Lead-lag / theme spillover through customer-supplier links | Cohen & Frazzini, "Economic Links and Predictable Returns", *JF* 2008 (known from the literature; not re-read) | **C** here (needs Compustat segment data: paid) | Skipped (no free point-in-time link data) |

**What it means for the bot:** a mechanical "ride the winning theme" rule exists in the literature in two forms: buy
the winning *industries* (TM-A) or the winning *stocks* (TM-B; in 2016–2022 these overlap heavily with tech). The
evidence is long-short and gross; long-only large-cap versions keep less of it. Our own test is
[theme_momentum_2026-11](../results/theme_momentum_2026-11.md).

✎ 2026-11-19 (own test, LH family, unseen 1927–89 French data): TM-B's long-only VW winner decile × 20%-vol brake beat
the market by +4.6 pp/yr (t 2.9, SPA p 0.000 over 5 variants, DD −74% vs −84%) after 10 bps + constituent turnover;
but only +3.2 pp (t 1.41) before Jegadeesh-Titman's sample (1927–64), −1.5 pp at period costs, ≈ +1 pp 2008–15 and
−4.5 pp 2016–22. Momentum's long-only winner leg existed for decades (B); harvestable today is unproven →
[long-history-near-misses](../results/long-history-near-misses.md).

✎ 2026-11-19 (own test, TMB-I, DEV 2017-08 → 2022): the investable copy (VW top decile of the point-in-time top 1000,
caps from SEC filings, same brake) tracks `Hi PRIOR` (monthly corr 0.95; market-relative 0.85) and **fails**: 6.7% vs
SPY 10.4%/yr, SPA p 0.39, DD −32% vs −34%; unscaled 13.9% but DD −39% (one year, 2020). Harvestable today in a form
that beats SPY: no (C) → [tmb-investable](../results/tmb-investable.md).

Sources: [JT 1993](https://ideas.repec.org/a/bla/jfinan/v48y1993i1p65-91.html) ·
[MG 1999](https://ideas.repec.org/a/bla/jfinan/v54y1999i4p1249-1290.html) ·
[BSC 2015](https://ideas.repec.org/a/eee/jfinec/v116y2015i1p111-120.html) ·
[DM 2016 (NBER w20439)](https://www.nber.org/papers/w20439) ·
[French Siccodes49](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes49.zip)

## Earnings-announcement premium (EAP) (2026-11-02)

**Researched:** 2026-11-02 (fresh: abstracts and official pages read; full texts not opened, so the details are C
unless noted) · **Re-verify by:** 2027-11-01 · **Our test:** EAP-1 ❌ FAIL →
[explore_eap_8k](../results/explore_eap_8k.md) (C).

- **Frazzini & Lamont (2007), "The Earnings Announcement Premium and Trading Volume", NBER w13090** [B: gross,
  in-sample; abstract read on aqr.com]: monthly strategies earn 7–18%/yr excess. Buying every stock expected to
  announce next month and shorting the rest earns "over 60 basis points per month". The premium is "strong in large
  capitalization stocks", "not only confined to the three-day window", "lasts about 20 days", and appears "since
  1927". Expected announcers are predicted from past announcement months (the details are in the full text, not
  verified).
- **Savor & Wilson (2016), "Earnings Announcements and Systematic Risk", JF 71(1) 83–138** [B, abstract via
  secondary pages]: expected announcers earn ≈ 9.9%/yr abnormal. The authors call it a risk premium, since announcer
  returns forecast aggregate earnings.
- **Barber, De George, Lehavy & Trueman (2013), JFE 108(1) 118–138** [B, abstract]: significant in 9 of 20
  countries, larger where idiosyncratic volatility rises most at announcements.
- **Decay** [A, as general evidence]: McLean-Pontiff (see conclusion 9). No post-2016 large-cap study was found.
- **Our DEV test (EAP-1, 2016–22, top 500, predicted = last year's 8-K Item 2.02 session + 52 weeks, window
  [P−10, P+1]):** event-time mean net AR vs SPY −0.04% per window (t −0.26, n 12,363). The *actual*-date oracle is
  also ≈ 0 (t −0.64). The portfolio made 8.6%/yr vs SPY 11.6% at 5 bps, with 57 turns/yr. **The large-cap EAP is
  absent in DEV.** Any revisit needs a new population (small/mid caps with per-name spreads).

Sources: [Frazzini-Lamont (AQR page)](https://www.aqr.com/Insights/Research/Working-Paper/The-Earnings-Announcement-Premium-and-Trading-Volume) ·
[NBER w13090](https://www.nber.org/papers/w13090) · Savor-Wilson, JF 2016, DOI 10.1111/jofi.12361 ·
Barber et al., JFE 2013, DOI 10.1016/j.jfineco.2012.10.006
