# Allocation research: does the evidence support what the bot runs, and what is the best shot at beating SPY?

Reviewer: macro / asset-allocation. Web research 2026-12-29, repo at 4f377f84. **No backtest was run.** Every number is
from a paper, a fund's published record, the repo's own results, or arithmetic shown here.
Key: **[R]** page text read (via a text extractor; charts not visible) · **[A]** abstract or secondary summary only · **[F]** published
fund record · **[M]** my arithmetic or judgement. Fund records run through 2026, so nothing here may *pass* an idea on 2023+ data.

## 1. The short answer

1. **The biggest news is the price of money, not a new signal.** The Fed has hiked twice since September (target
   4.00-4.25%, two more pencilled in for 2027) [R1]; the 3-month bill is about 4.4% [R2, R3]; 10-year TIPS yield about 2.9%
   [R4]; Shiller CAPE is about 37-41 [R2]. Vanguard's 10-year range for US stocks is 5-7% nominal [R5]. So the reward
   for holding US stocks *with borrowed money* is thin or negative today. The repo's "growth" case (R7-1, SB-3) rests on
   1993-2022, when bills averaged far less. Its docs never do this forward sum. Section 3 does.
2. **Best single idea for an IRA:** keep about 100% equity and stack about 30% of a diversified *long/short* trend
   programme on top, using a fund with futures inside (for example 70% IVV + 30% RSST, or RSST/MATE split), not
   leveraged ETFs. Expected **+0.2 to +1.1 pp/yr**, centre about +0.7 [M]. Evidence: trend exists (strong), its
   size today (moderate, B), beats SPY (unproven). At that size it needs roughly 90 years to reach t = 2: a decision on priors.
3. **"No deeper drawdown" is not guaranteed even there.** It helps in slow bears (SG Trend +20.9% in 2008, +27.4% in 2022
   [R6]) and hurts in whipsaws: RSST fell 30.8% into April 2025 vs SPY 18.8% [F1], and 16.9% vs 11.6% this autumn [F5]. At a 30% weight that is
   about 3-4 points deeper [M]. A 90% equity + 30% trend version costs about 0.3 pp/yr and gives back about half of that.
4. **Second best, and nearly certain in sign:** if a growth book ever goes live, get the leverage from futures, not
   daily-reset funds. Saves about 0.6-1.0 pp/yr per unit borrowed. Needs a broker that allows futures in an IRA
   (Schwab, IBKR); Alpaca doesn't offer that route.
5. **Reject for this goal:** long-term reversal, country-CAPE value, levering plain SPY, box spreads inside an IRA,
   levered low-vol, industry-trend rotation.

## 2. What the bot runs: evidence for and against

"Edge" = my best estimate of after-cost return vs SPY going forward, in an IRA, pp/yr [M]. DD = drawdown.

| Component | Edge | DD vs SPY | Evidence | Since publication / 2023-26 | Fails when |
|---|---|---|---|---|---|
| **Vol targeting of SPY** (B1) | **-0.3 to -0.8** | about 0.85x | Return: against (A). DD: B | see 2.1 | V-shaped falls; calm bulls with a cap of 1 |
| **Long-only ETF trend + vol core** (R4-1) | **-1 to -3** | about 0.2-0.4x | DD: A (own tests). Return: against | see 2.2 | calm US bull; stocks, bonds and gold falling together |
| **Long/short trend, stacked** | **+0.2 to +1.1** at 30% | slightly shallower in slow bears, deeper in whipsaws | existence A, size today B | see 2.3 | choppy reversals (2011-13, 2018, Apr 2025) |
| **60/40-type core levered to equity risk** (R7-1, SB-3) | **-1 to +1**, centre 0 | about 0.8x hoped | B-, two live analogues against | see 2.4 | joint stock/bond/gold fall; rising financing cost |
| **LETFs as the leverage source** | **-1.4 to -1.9 per unit borrowed** vs bills | path drag on top | A (costs) | cost rose with rates | high vol, high rates |
| **20% gold sleeve** | **-0.5 to -1.3** (at 20-55% exposure); diversification offsets part | helps in many equity bears | B diversifier, B against return | GLD -34.9% in 2026 | high real yields, ETF outflows |
| **25% small-value tilt** | **0 to +0.3** | slightly deeper | B (long run), C vs SPY since 1993 | AVUV -1.3 pp/yr since 2019-09 | mega-cap growth markets |

### 2.1 Volatility targeting
- For: Schwarz (*J. Empirical Finance* 2025, 45 countries) finds only the managed **market** and momentum portfolios stay
  partly profitable after costs [A, R7]. Agrees with Barroso-Detzel, already in the repo.
- Against: Cederburg et al. (JFE 2020) stands; no 2023-26 paper I found overturns it for a long-only, capped market book.
- Live: the S&P 500 Daily Risk Control 15% index returned 12.4% vs 15.7% for the S&P in the 12 months to 2026-09-30,
  *even with 116% average equity exposure* [R8].

### 2.2 / 2.3 Trend
- For: Hurst-Ooi-Pedersen, 67 markets 1880-2016, average single-market Sharpe about 0.4 gross, positive in 8 of the 10
  worst 60/40 falls [R9]. Across asset classes, momentum's post-sample Sharpe is 0.78 (gross) vs 1.04 in sample
  (Ilmanen et al., *JOIM*) [R10; that is cross-sectional momentum, a cousin]. Trend earned most in high-inflation regimes [R11].
- **Against, new and important:** Kurth, Eisler, Rej, Bouchaud (CFM, arXiv 2607.01550, July 2026), about 100 futures
  1995-2025 [R12]. Sharpe before vs after 2009:

  | Signal speed (EWM days) | 1995-2009 | 2009-2025 |
  |---|---|---|
  | 5/20 | 0.84 | 0.12 |
  | 10/40 | 0.83 | 0.22 |
  | 20/80 | 0.79 | 0.27 |
  | 50/200 | 0.70 | 0.40 (SE about 0.26) |

  Fast trend has nearly vanished, worst in equity indices and currencies; slow trend is down by about 40%. The authors call it structural.
- Live funds [F2]: AQMIX +4.7%/yr over 2010-26 (compounded from calendar years [M]). From 2022-03 to 2026-12: AQMIX
  +10.5%, DBMF +7.5%, CTA +4.4%, KMLM +0.3%, SPY +14.2%. **A 10-point spread between managers: the fund choice matters
  as much as the idea.** SG Trend fell 20.4% from May 2024 to May 2025, its second-worst drawdown [R6].
- **Two repo implications:**
  - `fwd_mf_2026-12.md` §2 grades the premium "A for existence". Fair, but its *current size* is B at best. Halve the
    1995-2009 numbers when setting expectations.
  - FWD-TURN gives weight 1.0 to the 2-month signal for TLT, GLD and DBC after a rebound. Kurth et al. say signals near
    that speed decayed most. Lower the prior. (It is frozen; report only.)

### 2.4 Levered diversified core
- For: AQR's levered-60/40 case; WisdomTree's update says 155% of 60/40 beat 100% equity by about 0.8 pp/yr in
  1926-93 and 2.8 pp/yr in 1994-2021 [R13, vendor], which ends right before the 2022 bond crash.
- Against, and decisive on costs: Anderson-Bianchi-Goldberg (FAJ 2012), 1926-2010 [R14]. Levered risk parity's excess return:
  6.87% financed at T-bills, **5.06%** at a realistic borrowing rate, **4.15%** with trading costs. Sharpe 0.42 -> 0.31 -> **0.25**,
  below an unlevered 60/40 (0.40). The edge was mostly the financing assumption.
- Stock-bond correlation rises with inflation and real rates (Molenaar et al., FAJ 2024 [R15]): +0.35 in 1970-99 vs
  -0.29 in 2000-23. PRE_DEV + DEV sit almost wholly in the kind regime. Real yields near 3% point to the unkind one.
- Live: NTSX beat SPY in 2019-20, then lost in 2021-24 and 2026, and led by 1.1 pp in 2025 [F1]. Risk-parity funds: evidence map R10.
- Bot's own forward record (38 sessions, noise): `core_growth` -9.1%, `sb3_superbot` -8.7%, SPY -1.7%.

### 2.5 Gold
- `research/topics/beat-spy-levers-2026-11.md` §2.4 ("Gold sizing after the 2024-26 rally") is **stale**: dated 2026-11-30, it never says
  gold had already crashed. GLD fell **34.9%** from 2026-01-29 to 2026-11-20 and is -17% this year;
  UGL fell 62%; GDE is -11.9% this year vs SPY +9.5% [F1, F3]. A July note had spot at about $4,000, 25% off the
  peak [R16]; November reports put it near $3,500 [headline only].
- Theory: if gold's long-run real return is about zero (Erb-Harvey), its nominal return is about 2.1% (breakeven
  inflation) vs bills at 4.4%, so **about -2.3 pp/yr excess before any mean reversion** [M]. SB-3 holds 34% in GLD today
  (sleeve plus trend) and averaged 0.55x on DEV: a 0.8 to 1.3 pp/yr drag that diversification must repay.
- Erb-Harvey-Viskanta (FAJ 2020): from a real price twice its average, reversion costs about 6 pp/yr over ten years [R17].
  Even after this fall gold is still well above that average [M].
- For: it rose in 8 of 11 big equity falls [A, R18]. So keep it as a diversifier, but don't count on it for return, and
  don't lever it through UGL (the repo measured about 2.1% financing spread).
- Don't change `gold_share` now: that would be selection on outcomes.

### 2.6 Small-cap value
- [F4] 2019-09 to 2026-12: SPY +15.0%/yr, AVUV +13.7, AVDV (international) +13.7, DFSVX +12.7, IJS +8.9. DD -49% vs -34%.
- Post-sample, US-stock value had a Sharpe of **-0.13** in Ilmanen et al. [R10].
- Vanguard's 10-year range for US value is about 2 pp above growth [R5]. That is the best case for it. Fund choice again
  dominates: AVUV beat IJS by about 5 pp/yr, so the live AVUV result is not evidence for the French-data tilt.

## 3. The forward sum the repo is missing: is leverage paid right now? [M]

Assume SPY compounds at 6% (the middle of Vanguard's range), vol 16%, bills 4.4%. SPY's arithmetic premium over bills is then only
about 2.9%, a forward Sharpe of about 0.18. Cost per borrowed unit: LETF about 1.45% now. That is 0.90% fee + 0.5-0.9% swap spread
(Murray-Sammon, HBS, Nov 2026, data to Sep 2025 [R19]); the repo's 2023+ UPRO figure is 1.9%.

| SPY compounds at | 1.25x SPY via LETF | 1.5x via LETF | 1.5x via futures (0.8%) | growth-optimal exposure (LETF cost) |
|---|---|---|---|---|
| 5% | -0.6 pp/yr | -1.4 | -1.1 | 0.2x |
| **6%** | **-0.4** | **-0.9** | **-0.6** | **0.6x** |
| 7% | -0.1 | -0.4 | -0.1 | 0.95x |
| 10% (history) | +0.6 | +1.1 | +1.4 | 2.1x |

- **Levering SPY only pays if the next decade looks like the last century, not like the forecasts.**
- For SB-3/R7-1 (about 18.5% vol, about 1 unit borrowed): break-even core Sharpe vs a 6% SPY is **about 0.26** with
  LETFs, 0.22 with futures. That needs about 0.08 more Sharpe than SPY. PRE_DEV showed +0.09 to +0.20; DEV +0.05 to +0.07; the
  2023-26 holdout look at its core showed none. So "about SPY's return, a coin-flip either way" is the honest forecast.
- Caveat: valuation forecasts have been too low for 15 years. Use them to size leverage and expectations, not to time SPY.

**Financing routes for an IRA**

| Route | Cost over bills, per unit | In an IRA? | Note |
|---|---|---|---|
| Daily-reset LETF | 1.4-1.9% + path drag | yes, any broker | what the bot uses |
| Fund with futures inside (NTSX, GDE, RSSB, RSST) | about 0.3-0.8% + its fee (RSST 1.04%) | yes, any broker | fixed mixes only |
| Index futures (MES, ZN, MGC) | about 0.8%: June 2026 roll was SOFR + 81 bp, the richest June since 2007 [R20] | yes at Schwab (needs $25k, holds 125% of margin [R21]) and IBKR (about 2x margin [R22]) | one MES is about $37k: needs roughly $150k+ |
| SPX box spread | about 0.3-0.5% over Treasuries [R23] | **effectively no**: IBKR IRAs allow no debit balance or borrowing [R22] | cheapest, but for taxable margin accounts |

## 4. Designs to test, in order (none registered; no overlap found in trials.csv, RESEARCH.md or QUEUE.md)

**D1. ALPHA-STACK-30: 100% equity + 30% long/short trend, embedded futures.** *The recommendation.*
- *What is new:* P7's STK-T used SSO and a 6-ETF long-or-cash sleeve. FWD-MF puts DBMF inside the LETF engine. FWD-0 tracks
  RSST alone. None tests a small overlay on full equity with cheap financing.
- *Why it should work:* the overlay is paid by under-reaction and by non-profit traders (hedgers, central banks); it can
  be short, so it can earn in slow bears; equity beta stays at 1, which is how B1 and the core lost their holdouts.
- *P7 already hints that the wrapper was the problem:* STK-T beat SPY by 0.39 pp *after* about 1.5 pp of SSO cost.
  Re-priced at 0.7-1.2% per unit it would be about +1.3 to +1.5 pp [M; seen data, an upper bound, and P7 lost in 1970-92].
- *Rule (fix before running):* monthly; 1.0 x market + 0.30 x trend scaled to 12% vol, minus 0.30 x 0.8% financing and
  1.5%/yr of trend fee and costs. Trend leg = AQR's free TSMOM factor file (58 markets, from 1985 [R24]).
- *Windows:* gate on **2010-01 to 2022-12** (after the original paper's sample); report 1985-2009. Second source: BTOP50
  (from 1987) or SG Trend (from 2000), net of fees, to 2022.
- *Trials:* 3 (0.20 / 0.30 / 0.50). *Bars:* excess >= +0.3 pp/yr on both sources; max DD <= SPY + 1 pt; worst 3-year lag
  shallower than -2.5 pp/yr; still positive with the trend premium halved.
- *Size:* gross trend Sharpe 0.25 / 0.40 / 0.50 gives about +0.2 / +0.7 / +1.1 pp/yr after costs; tracking error 3.6%.
  If trend's Sharpe is zero it costs about 0.75 pp/yr.
- *Forward twin if it passes:* 70% IVV + 15% RSST + 15% MATE, monthly. Two managers because CTAP, built the same way, is
  -4% since 2025-12-17 while RSST is +23% and MATE +24% (SPY +12%) [F5]. One year; not evidence of skill.

**D2. FUT-FIN: SB-3 and R7-1 unchanged, legs financed by futures instead of LETFs.** *Implementation, not a signal.*
- Replace the LETF cost model with bills + a measured futures spread, no fund fee, no daily reset. 2 runs on PRE_DEV + DEV.
- *Size:* about +0.6 to +1.0 pp/yr per borrowed unit; most from the gold leg (UGL about 2.2% drag) and the equity leg.
  It also removes the EFO/TYD liquidity blocker.
- *Kill:* if the gain is < 0.4 pp/yr, or whole-contract rounding at $150k moves any leg by > 5% of capital.

**D3. PAID-DURATION: stack 50% intermediate Treasuries only when paid to.**
- *Why:* STK-B stacked bonds always and lost to the market in 1970-92. Slope and bond trend forecast bond excess returns: Baltussen-Martens-Penninga (FAJ 2021), Sharpe 0.87 since 1950, 6 countries [A, R25]; Ilmanen 1997 [A].
- *Rule:* overlay on only if (10y - 3m bill) > 0.5% **and** the 12-month bond excess return > 0. Monthly, 1954-2022, FRED yields.
- *Trials:* 2 (slope only; slope + trend). *Size:* +0.2 to +0.6 pp/yr. *Bars:* beats always-on STK-B **and** SPY on 1954-1992.
- *Against:* fixed-income carry's Sharpe fell from 1.26 to 0.37 post-sample [R10]. Slope alone would have stayed on for most
  of 2022, hence the trend leg. Slope is about 0.55% now: barely on. The regime gate is a hindsight-friendly idea, so prior 30%.

**D4. LEVERAGE HURDLE: allow equity exposure above 1x only when the expected premium exceeds the cost of borrowing.**
- Rule: earnings yield (1/CAPE) - real 10-year yield > LETF cost + half the variance; else cap US equity at 1x. 1926-2022, 1 trial,
  compared with LEV-0 and R7-1 at equal average leverage. It never cuts below 1x, so it is not a SPY-timing trial.
- For: Elm Wealth 1900-2021, Sharpe about 25% higher than static [R26], but no costs, and a *hypothetical* real yield before 1997. Against:
  Goyal-Welch-Zafirov, already in the repo. Prior 25%; the value is mainly fewer deep levered losses.
- Reading today: about 2.7% - 2.9% = **negative**, so no levered equity.

**Looked at and rejected**
- *Long-term reversal, country indices:* Zaremba-Kizys-Raza, 71 countries, 1830-2019 [R27]. Gap 1.24%/month in 1970-99 but 0.22% in
  other periods; the authors' own chart is **flat in the 21st century** and they call it "highly unstable". Long-short, gross.
- *Country value/CAPE:* post-sample Sharpe for equity-index value is 0.07 [R10].
- *Industry trend ("A Century of Profitable Industry Trends", 18.2%/yr claimed):* an independent rebuild found negative out-of-sample
  alpha in most variants and lagged the market walk-forward [R28].
- *All-in-one funds (AQR Fusion):* MS Fusion +14.7%/yr vs 15.3% and LSE Fusion +8.9% vs 15.3% since June 2025; $5M minimum unless
  through an adviser [R29].
- *Levered low-vol to beta 1:* Blitz et al. 2024 supports it [A], assuming financing at the risk-free rate, which is the assumption
  that breaks here; USMV already lags at equal risk (evidence map R11).

## 5. Findings against the repo

| # | Sev | Where | Problem | Touches trading? | Confidence |
|---|---|---|---|---|---|
| 1 | P2 | beat-spy-levers §2.4 (dated 11-30) | Describes a gold rally only; GLD had fallen 34.9% by 11-20. It argues "high real price" from an outdated picture | no | high |
| 2 | P2 (claim) | RESEARCH.md conclusion 7; results-rounds6-7; superbot_2026-11 | R7-1/SB-3's edge over SPY is quoted only from 1993-2022. No doc states a forward break-even at today's bill rate and CAPE (section 3). The LETF study does say "expect SPY-like return"; say about zero in the summary too | no | medium-high |
| 3 | P2 | data/levered.py:30 `SWAP_SPREAD = 0.005` | An independent source gives 0.9% asset-weighted but 0.5% equal-weighted for 3x index funds; the repo's own 2023+ and 38-day readings are higher. Known to the repo; use 0.9%+ in any new levered prereg | no (sims) | medium |
| 4 | P2 | fwd_mf prereg §2; FWD-TURN | Post-2009 decay of trend, worst at fast speeds, isn't reflected in the priors | no (frozen) | medium |
| 5 | P2 | leverage-costs-taxes "Box-spread financing ... not yet confirmed" | For an IRA, close it: no borrowing allowed (IBKR's rule; I infer the same elsewhere). Futures are the IRA route | no | medium-high |

**Checked and sound:** vol-targeting verdict (conclusion 8); P7's method and FAIL; the evidence map's "LETFs are the expensive
wrapper"; standalone managed futures as a poor substitute for equity; SCV graded B, not A; anomaly-decay stance.

**Not verified:** gold's exact November low; the bill/box snapshot's date (page shows none; likely late December); whether MATE trades on
Alpaca; UBTI and IRA tax treatment of futures (ask a tax adviser); AQR TSMOM gross/net status (page doesn't say; assume gross).

## 6. Sources
R1 [Truist, Fed 12-09](https://www.truist.com/wealth/insights/economic-commentary/ec-6) · R2 [RIA, 12-14: CAPE, bills](https://www.advisorperspectives.com/commentaries/2026/12/14/future-returns-wont-look-like-past?topic=fixed-income) · R3/R23 [SPX box rates](https://www.frenzycap.com/box-spreads) · R4 [TIPSwatch 12-06](https://tipswatch.com/2026/12/06/real-yields-continue-a-relentless-climb-higher/) · R5 [Vanguard VCMM, Oct 31 run](https://corporate.vanguard.com/vcmm) · R6 [Cambridge Associates on trend](https://publishedresearch.cambridgeassociates.com/?p=19140) · R7 [Schwarz 2025](https://ideas.repec.org/a/eee/empfin/v80y2025ics092753982400094x.html) · R8 [S&P Risk Control 15% dashboard](https://www.spglobal.com/spdji/en/documents/performance-reports/dashboard-sp-500-drc-15.pdf) · R9 [Hurst-Ooi-Pedersen](https://fairmodel.econ.yale.edu/ec439/hurst.pdf) · R10 [Ilmanen et al., a century of factor premia](https://www.aqr.com:443/-/media/AQR/Documents/Journal-Articles/JOIM_How-Do-Factor-Premia-Vary-Over-Time.pdf?sc_lang=en) · R11 [Man, trend and inflation](https://www.man.com/insights/trend-following-in-inflationary-environments) · R12 [Kurth et al. 2026](https://arxiv.org/pdf/2607.01550) · R13 [WisdomTree](https://www.wisdomtree.com/us/insights/blog/when-do-capital-efficient-strategies-disappoint), [AQR](https://www.aqr.com/insights/perspectives/why-not-100-equities) · R14 [Anderson-Bianchi-Goldberg](https://cdar.berkeley.edu/sites/default/files/2012_Anderson-et-al.-WillRiskStrategyOutperfom_1.pdf) · R15 [Molenaar et al.](https://top1000funds.com/wp-content/uploads/2024/11/Empirical-Evidence-on-the-Stock-Bond-Correlation.pdf) · R16 [Cambridge on gold, 07-28](https://publishedresearch.cambridgeassociates.com/?p=19889) · R17 [Erb-Harvey-Viskanta](https://people.duke.edu/~charvey/Research/Published_Papers/P148_Gold_golden_constant.pdf) · R18 [Quantpedia on "Understanding Gold"](https://quantpedia.com/understanding-gold-hedge-diversifier-or-overpriced-insurance/) · R19 [Murray-Sammon](https://arxiv.org/pdf/2611.01392) · R20 [CME, July 2026](https://www.cmegroup.com/articles/2026/funding-the-us-equity-market-to-new-heights.html) · R21 [Schwab futures FAQ](https://www.schwab.com/futures/faqs) · R22 [IBKR IRA permissions](https://www.interactivebrokers.com/support/faq/content/trading-permissions-ira-account-1136195127), [IRA information](https://www.interactivebrokers.com/en/trading/ira-information.php) · R24 [AQR TSMOM data](https://www.aqr.com/insights/datasets/time-series-momentum-factors-monthly) · R25 [Baltussen et al. summary](https://alphaarchitect.com/2020/09/08/predicting-bond-returns-focus-on-gdp-growth-and-inflation-indicators/), [Ilmanen 1997](https://www.aqr.com/Insights/Research/Journal-Article/Forecasting-US-Bond-Returns) · R26 [Elm Wealth](https://elmwealth.com/wp-content/uploads/2026/04/Elm-Man-Doth-Not-Invest-by-Earnings-Yield-Alone.pdf) · R27 [Zaremba-Kizys-Raza](https://eprints.soton.ac.uk/436972/2/Blind_manuscript_20191029.pdf) · R28 [arXiv 2412.14361](https://arxiv.org/html/2412.14361v1) · R29 [AQR MS Fusion](https://funds.aqr.com/funds/equities/aqr-ms-fusion-fund), [LSE Fusion](https://funds.aqr.com/funds/equities/aqr-lse-fusion-fund/qlfix)
Fund records, one site (totalrealreturns.com, to 2026-12-28): F1 [stacks](https://totalrealreturns.com/n/SPY,RSST,RSSB,GDE,NTSX,DBMF) · F2 [managed futures, UGL](https://totalrealreturns.com/n/SPY,DBMF,KMLM,CTA,AQMIX,UGL,TMF) · F3 [GLD, LETFs](https://totalrealreturns.com/n/SPY,AVUV,GLD,UPRO,SSO) · F4 [small value](https://totalrealreturns.com/n/SPY,AVUV,DFSVX,AVDV,EFA,IWN,IJS,VTV) · F5 [RSST, MATE, CTAP](https://totalrealreturns.com/n/SPY,RSST,MATE,CTAP)
Sellers of what they describe: Newfound ([100% equity + 20% trend 8.7% vs 7.7%, 2000-2025](https://hedgenordic.com/2026/04/stop-making-room-for-managed-futures/)), WisdomTree, AQR, Man, Elm.
