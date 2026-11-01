# Macro, cross-asset, and options edges

> **Last reviewed:** 2026-11-01 · **Re-verify by:** 2027-04-30 (Alpaca options details); literature yearly
> **Grade summary:** GWZ 2024 A (most predictors fail OOS); option overlays B/C
> **Related slots:** slot1 B1 (macro modifier X-MM failed), slot8 R4-1 core
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Macro, cross-asset, and options edges".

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
