# News and event shocks: how prices react, for how long, and whether "buy the dip" pays

> **Last reviewed:** 2026-11-14 · **Re-verify by:** 2027-11-14 (literature, yearly; the 2026-11 Nvidia items are news reports, re-check once the story settles)
> **Grade summary:** no A-grade edge. A only for negative claims: large-cap PEAD gone since ≈2006 (Martineau + our E-PEAD8K), and short-term reversal dead in the top 500 after 2016 (strategy-evidence). B: index-level short-horizon reversal since ≈2000 (Baltussen-van Bekkum-Da), liquidity-provision premium rising with VIX (Nagel), news→drift / no-news→reversal (Chan, Savor, Boudoukh et al., Jiang-Li-Wang, mostly small caps and long-short), executive-scandal drift (Cline-Walkling-Yore). Buy-the-dip at weekly-to-yearly horizons: no alpha (AQR 2025) [B]. Meme-squeeze aftermath: C (descriptive, a handful of episodes).
> **Related slots:** slot7 lab r_spy, FWD-AI-1/2
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Builds on (not repeated here): [strategy-evidence](strategy-evidence.md) (short-term reversal +5.8%/yr → −0.5%), [alt-data-behavioral](alt-data-behavioral.md) (STMOM, Robinhood herding, S&P additions, 13D, short-seller reports), [intraday-literature](intraday-literature.md) and [results-intraday](results-intraday.md) (overnight drift after sell-offs, R2I-2 near miss), [results-exploration-edgar](results-exploration-edgar.md) (E-PEAD8K, E-FRI8K), [ai-ml-prediction](ai-ml-prediction.md) (LLM news signals).

**Source of this entry:** fresh research on 2026-11-14 (RESEARCH.md had no entry on event/news shocks). Primary
texts read in full or in the relevant part: Baker-Bloom-Davis-Sammon (NBER w28687, rev. 2025), AQR "Hold the Dip"
(2025), Baltussen-van Bekkum-Da (JFE 2019, accepted manuscript), Brune-Hens-Rieger-Wang (2012 working paper),
Caldara-Iacoviello (AER 2022), Boudoukh-Feldman-Kogan-Richardson (NBER w18725), Martineau (CFR 2022),
Cline-Walkling-Yore (2013 working paper of the JFE 2018 article). **Abstract or bibliographic record only**
(numbers beyond the abstract are marked *unverified*): Chan (JFE 2003), Savor (JFE 2012), Nagel (RFS 2012),
Jiang-Li-Wang (JFE 2021), Tetlock (RFS 2011), Baker et al. (RAPS 2020, COVID), Jenter-Matveyev-Roth (ECGI 2023).
The event tables are **our own descriptive calculation** from Ken French's daily market return (CRSP value-weighted,
Mkt-RF + RF, file built from the 202609 CRSP database, cached in `data/cache/deephist/`) and adjusted Alpaca daily
closes (`data/cache/bulk_all/`). They are descriptions, not trials: no rule was fitted or scored, and nothing was
added to the registry.

---

## 1. The one-paragraph answer (for Jeff)

A strong shock is usually **priced within a day for large, liquid assets**. What happens next depends on **whether
the move carried real information**. Market-wide crashes driven by liquidity, panic or forced selling (1987, 1997,
2011, 2015, Brexit, Volmageddon, March 2020) tended to bounce within days to weeks. Crashes that were the *start*
of a fundamental problem (Iraq-Kuwait 1990, the 2001 Fed cut, Lehman and TARP in 2008, COVID's first leg in
February 2020, hot CPI in 2022) kept falling for months. Nobody can reliably tell which kind it is on day 0. That is
why **"buy the dip" over weeks to years adds no alpha** over just holding SPY (AQR, 196 rule variants, 1965–2025) [B],
while a **very short-horizon (1–5 day) index reversal** has existed since about 2000 (Baltussen et al.) [B], and it pays
like a liquidity-provision premium (Nagel) that is largest exactly when it is scariest (high VIX). For single
stocks, **moves with identifiable news tend to keep drifting; moves without news tend to reverse** (Chan, Savor,
Boudoukh et al., Jiang-Li-Wang) [B]. Both sides are much weaker in large caps and after 2010, and the classic
cost-free versions are long-short. For a long-only daily bot on free data, the usable pieces are small: an
index-level short-horizon "lean in after sell-offs" overlay (which slot7's r_spy already tests overnight), and a
**veto** that keeps us out of stocks after scandal or other bad-news shocks and after meme spikes. None of it is a
proven way to beat SPY.

---

## 2. Market-level shocks: wars, terror, pandemics, policy, crashes

### 2.1 What triggers big market days (Baker-Bloom-Davis-Sammon, NBER w28687, rev. April/May 2025) [B, read]

- Next-day newspaper accounts of **over 8,000 daily jumps in 19 markets**; US since 1900 (2.5% threshold in the
  US, 1,179 US jumps per the 2025 revision).
- **17% of US jumps since 1900 have no identifiable reason** in the next day's paper. Clarity has risen over the
  century; low-clarity jumps are followed by **higher volatility for at least two weeks** and more dispersion of
  firm returns.
- **Policy news drives a large share:** over 36% of US jumps are policy-related, more than macro news (23.5%) and
  corporate news (11.2%) combined. Since 1980, policy triggers **47% of upward US jumps but only 22% of downward
  ones**; upward policy jumps are about twice as common as downward ones.
- **The "put" is real and old:** upward jumps attributed to monetary policy or government spending become much more
  likely **after a crash** (a 20% drop raises their likelihood markedly). Monetary-policy jumps foreshadow much
  lower volatility than other jumps.
- **War and military action** were a big source of jumps before 1950 but are **rare since 1980**, and they are
  predominantly downward. The paper notes Schwert's "war puzzle": volatility is *low* in wartime.
- *For us:* a down-jump after a long fall makes a policy rescue (and an up-jump) more likely. That is the economic
  story behind short-horizon reversal at the index level. It does not say the average post-crash return is
  abnormally high after costs; the paper doesn't test returns.

### 2.2 Geopolitics and war

- **Caldara-Iacoviello, "Measuring Geopolitical Risk", AER 112(4) 2022** [B, read]: a news-based GPR index
  (spikes: world wars, Korea, Cuban missile crisis, 9/11). Higher GPR foreshadows lower investment and employment,
  higher disaster probability and larger downside risks; in their VAR a GPR shock comes with a VIX rise and a
  stock-price decline. Both **threats and acts** matter. It's a macro-risk measure, not a tested trading signal;
  the free monthly/daily series is on Iacoviello's site.
- **Brune-Hens-Rieger-Wang, "The war puzzle" (2012 WP)** [B, read]: in conflicts since WWII with a pre-war phase
  (Gulf War 1991, Iraq 2003), a rising war probability **depresses** stocks, but the actual outbreak **lifts**
  them ("buy on the cannons"); a **surprise** war (e.g., Korea) depresses them at outbreak. Risk aversion and
  "quick end" expectations don't explain it. Few events; in-sample.
- Berkman-Jacobsen-Lee's 440-crisis study (≈ −4%/yr during crises, 1918–2002) is cited secondhand only:
  *unverified*.
- **Our catalog agrees and adds the caveat:** the Gulf War air campaign (1991-01-17, +3.4% day 0, +19.7% over 60
  days) and the Iraq ultimatum (2003-03-17, +3.4%, +17.1%) are "uncertainty resolved" rallies; Iraq's surprise
  invasion of Kuwait (1990-08-02) fell −1.2% on day 0 and then −14% over 60 days (recession). Russia's invasion
  of Ukraine (2022-02-24) rallied +1.9% on day 0, then fell −10% over 60 days with the Fed hiking. The war was not
  the driver.

### 2.3 Pandemics and policy

- **Baker et al., "The Unprecedented Stock Market Reaction to COVID-19", RAPS 10(4) 2020** [B, abstract]: no
  earlier outbreak, the 1918 flu included, moved the US market as forcefully; the **policy response**
  (lockdowns) is the most compelling explanation. Our catalog: −3.4% on 2020-02-24, −30.9% further in 20 days;
  then the worst day (03-16, −12.0%) was the *opportunity* (+20% in 20 days, +80% in a year) and the CARES rally
  (03-24, +9.4%) kept going. In real time, 02-24 and 03-16 looked the same.
- Pfizer vaccine (2020-11-09) was a **factor** shock more than a market shock: market +0.8%, but French's
  value-weighted momentum deciles moved **Hi PRIOR −4.7%, Lo PRIOR +16.1% (spread −20.8%)**, HML +6.7%, and
  another −4.0% WML the next day (our calculation from French's 10 Prior-12-2 daily portfolios). The rotation
  partly reversed in the following months (Reuters retrospective, 2021, *unverified*). *For us:* this is the
  Daniel-Moskowitz "momentum crash on a rebound" pattern ([strategy-evidence](strategy-evidence.md)); it hits
  winner-heavy sleeves, not SPY.

### 2.4 Is "buy after a large index drop / VIX spike" an edge or a risk premium?

- **AQR, "Hold the Dip", Alternative Thinking 2025 Issue 4** [B, read; gross of costs; price returns 1965–2025,
  total returns 1989–2025]: **196 buy-the-dip rules** (dip −5/−10/−15/−20%, over 1 week to 1 year, held 1 month to
  5 years, T-bills otherwise). The average Sharpe was **−0.04 below buy-and-hold** 1965–2025 (over 60% of rules
  worse) and **−0.27 below** on the 1989–2025 total-return data. Regressed on the market, the average alpha is
  0.5%/yr; **only 16 of 196 (8%)** are significant, about what chance gives with correlated rules. During the four
  worst drawdowns since 2000 the average BTD rule **lost 18.4%** (trend-following gained +28.6%). Verdict: no
  reliable BTD alpha at horizons of a month and up.
- **Baltussen-van Bekkum-Da, "Indexing and stock market serial dependence around the world", JFE 132(1) 2019**
  [B, read]: across 20 indexes in 15 countries, index return serial dependence was **positive until the 1990s and
  negative since the 2000s**, linked to the growth of futures, ETFs and index funds (arbitrage spreads
  index-level noise). A strategy trading **against** the 5-day weighted lagged return (position 4r₋₁ + 3r₋₂ +
  2r₋₃ + r₋₄, sign flipped) earned an annual **Sharpe of 0.63 across all indexes, 0.67 on the S&P 500 alone, after
  1999-03-02**, versus an average index Sharpe of 0.36. Caveats in the paper: long-short timing, frequent
  rebalancing, "perhaps not exploitable to many investors after transaction costs". This is the best evidence for
  a *short-horizon* dip-buy at the index level.
- **Nagel, "Evaporating Liquidity", RFS 25(7) 2012** [B, abstract]: short-term reversal returns proxy the return
  to liquidity provision, and they are **highly predictable from the VIX**: expected returns and conditional
  Sharpe ratios rise sharply in market turmoil as liquidity supply is withdrawn. So buying after a panic is
  **compensation for bearing risk when intermediaries are constrained**, not free money; it comes with crash risk
  (2008-09-29 TARP: −8.2%, then −24% in 20 days).
- **Overnight-after-sell-off** (Boyarchenko-Larsen-Whelan, RFS 2023) is the same liquidity story at the
  overnight horizon; its authors report ~~it **≈ vanished 2021–2025**~~ ✎ 2026-12-29: its 2–3 a.m. ET part ≈ 0 in 2021–2025, no figure for the full night ([intraday-literature](intraday-literature.md)).
  Our R2I-2 (SPY/QQQ overnight after a late sell-off) was a DEV near miss whose edge leaned on 2020.
- **VIX spikes:** practitioner tallies (VIX > 30: higher 12-month returns since 1990) are vendor or blog numbers
  with no method [C]. The one academic item found (Bandelli-Wang 2018, implied-volatility rank, 1/5/20-day
  returns) reportedly concentrates the effect in the top <1% of days: *unverified*. Our R2-2 VIX-targeting test
  FAILED ([results-rounds2-3](results-rounds2-3.md)). Volatility-managed exposure (cutting risk when VIX is high)
  and buying the VIX spike point in **opposite** directions; Cederburg et al. found the former doesn't survive
  out of sample ([strategy-evidence](strategy-evidence.md)).
- **Synthesis:** at 1–5 days the index tends to mean-revert after sell-offs (B, gross, mostly long-short); at 1–12
  months it trends (time-series momentum). Buying the dip "and holding a while" sits in between, and that is where
  AQR finds nothing. Who tested it out of sample: Baltussen et al. split at 1999 (out of sample of the older
  autocorrelation literature) and AQR covers 2000–2025; no one has published a net-of-cost, long-only, daily ETF
  version after 2019.

### 2.5 Catalog: famous market shocks 1987–2022 (descriptive, our calculation)

US market = CRSP value-weighted total return (French daily Mkt-RF + RF). **d0** = the first session that could react
(9/11: the 09-17 reopen vs the 09-10 close). +k = cumulative return over the k sessions *after* d0's close (what a
buyer at d0's close got). **Recov** = sessions from d0 until the index closed at or above the pre-event close (down
days only). **MaxDD60** = the worst point within 60 sessions after d0's close. Events are chosen by fame, with hindsight:
this is a **story table, not a sample** (selection bias).

| d0 | Event | d0 % | +5 | +20 | +60 | +250 | Recov (sessions) | MaxDD60 |
|---|---|---|---|---|---|---|---|---|
| 1987-10-19 | Black Monday crash | −17.4 | −4.1 | +4.0 | +5.0 | +22.1 | 179 | −5.3 |
| 1989-10-13 | Friday-13th mini-crash (UAL LBO fails) | −5.5 | +3.1 | +0.9 | +2.9 | −11.7 | 54 | −0.9 |
| 1990-08-02 | Iraq invades Kuwait (surprise) | −1.2 | −3.1 | −9.1 | −14.0 | +14.4 | 129 | −16.5 |
| 1991-01-17 | Gulf War air campaign begins | +3.4 | +2.3 | +12.5 | +19.7 | +37.8 | – | 0.0 |
| 1994-02-04 | Surprise Fed hike starts 1994 cycle | −2.3 | +0.2 | +0.1 | −3.4 | +1.7 | 251 | −6.1 |
| 1997-10-27 | Asian crisis mini-crash | −6.6 | +6.2 | +6.3 | +7.4 | +16.3 | 18 | 0.0 |
| 1998-08-31 | Russia default / LTCM | −6.7 | +6.7 | +9.4 | +23.5 | +42.8 | 10 | −1.5 |
| 1998-10-15 | Fed intermeeting cut | +4.1 | +3.7 | +8.7 | +21.9 | +27.4 | – | 0.0 |
| 2001-01-03 | Fed surprise intermeeting cut | +5.4 | −2.6 | +2.6 | −14.0 | −11.5 | – | −17.1 |
| 2001-09-17 | 9/11 reopening | −5.0 | −3.7 | +5.0 | +10.8 | −10.3 | 18 | −7.2 |
| 2003-03-17 | Iraq war ultimatum rally | +3.4 | +0.2 | +2.7 | +17.1 | +35.2 | – | −1.4 |
| 2008-09-15 | Lehman bankruptcy | −4.4 | +1.5 | −16.3 | −25.9 | −9.2 | 4 | −37.6 |
| 2008-09-29 | House rejects TARP | −8.2 | −5.4 | −24.2 | −22.2 | −2.3 | 363 | −32.9 |
| 2008-10-13 | G7 bank recapitalization rally | +11.4 | −1.8 | −8.6 | −8.3 | +11.6 | – | −25.5 |
| 2010-05-06 | Flash crash | −3.3 | +3.0 | −5.3 | +0.1 | +23.6 | 4 | −9.2 |
| 2011-03-14 | Japan earthquake / Fukushima | −0.6 | +0.3 | +2.6 | −1.0 | +7.4 | 8 | −2.8 |
| 2011-08-08 | US credit downgrade | −7.0 | +8.1 | +4.5 | +9.5 | +25.8 | 5 | −2.0 |
| 2012-07-26 | Draghi "whatever it takes" | +1.5 | +0.1 | +3.5 | +6.2 | +29.8 | – | 0.0 |
| 2013-06-20 | Taper tantrum | −2.4 | +1.6 | +7.0 | +8.4 | +26.3 | 10 | −1.1 |
| 2015-08-24 | China devaluation crash | −3.9 | +4.4 | +2.9 | +7.8 | +16.5 | 3 | −1.2 |
| 2016-06-24 | Brexit vote | −3.7 | +3.1 | +6.6 | +6.2 | +23.0 | 9 | −2.1 |
| 2016-11-09 | Trump election | +1.4 | +1.4 | +5.2 | +7.1 | +22.0 | – | 0.0 |
| 2018-02-05 | Volmageddon (XIV) | −4.0 | +0.3 | +3.7 | +0.6 | +5.3 | 14 | −2.4 |
| 2018-12-26 | Christmas rally off the Dec-24 low | +5.1 | −0.6 | +8.8 | +14.4 | +33.1 | – | −0.6 |
| 2019-05-13 | Trade war: China tariff escalation | −2.6 | +1.1 | +2.5 | +2.5 | +6.5 | 22 | −2.5 |
| 2020-01-03 | Soleimani strike | −0.7 | +1.0 | +0.8 | −20.2 | +23.5 | 3 | −30.7 |
| 2020-02-24 | COVID: Italy outbreak sell-off | −3.4 | −4.4 | −30.9 | −8.5 | +31.0 | 104 | −30.9 |
| 2020-03-16 | COVID: worst day | −12.0 | −5.3 | +20.0 | +37.2 | +80.0 | 17 | −5.3 |
| 2020-03-24 | CARES Act rally | +9.4 | +5.3 | +14.4 | +29.8 | +73.0 | – | 0.0 |
| 2020-11-09 | Pfizer vaccine efficacy | +0.8 | +2.3 | +6.4 | +13.9 | +35.1 | – | −0.2 |
| 2022-02-24 | Russia invades Ukraine | +1.9 | +1.6 | +5.4 | −10.1 | −5.7 | – | −10.1 |
| 2022-09-13 | Hot CPI | −4.3 | −2.0 | −8.5 | −0.5 | +14.6 | 97 | −8.8 |
| 2022-11-10 | Soft CPI rally | +5.7 | −0.3 | −0.8 | +4.8 | +10.7 | – | −4.7 |

**Summary (21 down-shocks vs every day 1987-10 → 2022):** median forward return +1.0% at 5 days (unconditional
+0.4%), +2.6% at 20 (+1.4%), +2.5% at 60 (+3.5%), +16.3% at 250 (+13.9%); positive 67/71/62/81% of the time vs
59/64/71/81% unconditionally. **Median time to regain the pre-shock close: 17 sessions**, but the distribution is
two-humped: 3–22 sessions in 14 of 21 (liquidity/panic shocks; but Lehman's 4-session "recovery" was followed by a −38% fall), 54–363 in 7 of 21 (fundamental ones).
The 12 up-shocks did better still (median +10.5% at 60 days): big up days cluster in volatile regimes
too. With n = 21, hand-picked, the differences are inside the noise **[C]**. This matches the literature: a small
short-horizon bounce on average, with fat left tails in the cases that matter.

---

## 3. Stock-level news vs no-news moves

| Claim | Source (what was read) | Grade | Post-2016, large-cap, long-only? |
|---|---|---|---|
| Stocks with public news (headlines) show **drift**, especially after bad news; big moves **without** news **reverse** next month; mainly in smaller, illiquid stocks | Chan, JFE 70(2) 2003 (abstract; sample ≈1980–2000 *unverified*) | B | Not tested; small-cap concentrated |
| Big price moves **with an analyst report drift; without one, reverse**; the no-info/info ratio tracks implied volatility and predicts momentum | Savor, JFE 106(3) 2012 (abstract) | B | Analyst reports aren't free data |
| With textual news identification, extreme moves on **identified-news days continue**, on **no-news days reverse**; R² 16% vs 33% (no-news vs news days) | Boudoukh-Feldman-Kogan-Richardson, NBER w18725 / RFS 32(3) 2019 (WP read) | B | S&P 500 constituents, but 2000s data; uses a news feed (paid) |
| Intraday decomposition: **news-driven returns drift for days without reversal; non-news returns reverse**; profitable after costs; stronger when investors are distracted | Jiang-Li-Wang, JFE 141(2) 2021 (abstract; RavenPack news) | B | Needs RavenPack (paid) and intraday data; sample end *unverified* |
| Stale (repeated) news: smaller reaction, but the stale-news-day return **reverses the next week**; retail overreacts | Tetlock, RFS 24(5) 2011 (abstract; Dow Jones 1996–2008) | B | Paid newswire |
| Large-cap **PEAD non-existent since 2006**, microcaps only recently | Martineau, CFR 11(3–4) 2022 (read) | **A for the negative claim** (our E-PEAD8K on 2016–2022 top-500: EAR drift −0.1%/60d, t −0.1) | Dead |
| Top-500 short-term reversal −2 bps/month (t −0.19); reversal +5.8%/yr before 2016, −0.5% after | Medhat-Schmeling 2022; [strategy-evidence](strategy-evidence.md) | A (negative) | Dead unconditionally |

- **What survives for us:** the *unconditional* large-cap reversal is gone, and large-cap earnings drift is gone.
  What the literature still supports is the **conditional split**: reversal is a no-news, liquidity effect (Nagel,
  Chan), drift is a news effect (Jiang-Li-Wang). The one free news proxy with exact timestamps is the **8-K
  acceptance time** (plus earnings 8-K Item 2.02). It's narrower than a newswire (no analyst reports, press stories
  or rumors), so "no 8-K" is only "no *filed* news". Our E-FRI8K and E-PEAD8K found nothing in the top 500 on DEV,
  which already caps the prior.
- LLM news reading is the modern version of the same split and decays fast after publication
  ([ai-ml-prediction](ai-ml-prediction.md)); the FWD-AI forward tests are our only clean look at it.

### Stock-level event catalog, 2016–2022 (descriptive, our calculation)

Adjusted Alpaca closes. d0 % = close-to-close on the first reacting session; xs+k = the stock's return minus SPY's
over the k sessions after d0's close. Recov = sessions to regain the pre-event close (down moves); Give-back =
sessions until the price fell back to the pre-event close (up moves).

| d0 | Stock: event | d0 % | SPY d0 | xs+5 | xs+20 | xs+60 | xs+250 | Recov / give-back |
|---|---|---|---|---|---|---|---|---|
| 2016-09-08 | WFC: CFPB fake-accounts fine | +0.3 | −0.2 | −6.0 | −8.7 | +7.2 | −12.4 | (scandal leaked over the following week) |
| 2017-09-08 | EFX: data breach disclosed | −13.7 | −0.1 | −26.1 | −13.4 | −15.3 | −6.9 | 469 |
| 2018-01-26 | WYNN: CEO misconduct report | −10.1 | +1.1 | −3.7 | −3.0 | +13.5 | −27.1 | 72 |
| 2018-06-21 | INTC: CEO resigns (relationship) | −2.4 | −0.6 | −4.4 | −2.5 | −18.0 | −16.8 | 168 |
| 2018-07-26 | META: user-growth miss | −19.0 | −0.3 | +0.4 | −2.8 | −10.5 | +5.9 | 366 |
| 2018-09-28 | TSLA: SEC sues CEO | −13.9 | −0.0 | −0.1 | +33.7 | +38.0 | −12.2 | 1 (settled next day) |
| 2018-10-01 | GE: CEO ousted | +7.1 | +0.4 | +13.9 | +1.9 | −25.4 | −26.5 | give-back 20 |
| 2019-01-03 | AAPL: guidance cut | −10.0 | −2.4 | +2.1 | +6.5 | +17.5 | +75.3 | 18 |
| 2019-03-11 | BA: 737 MAX second crash | −5.3 | +1.5 | −8.8 | −10.5 | −14.3 | −41.7 | not by 2026-10-30 |
| 2019-11-04 | MCD: CEO fired (relationship) | −2.7 | +0.4 | +1.8 | +2.3 | +9.0 | +7.4 | 2 |
| 2019-12-23 | BA: CEO fired | +2.9 | +0.1 | −3.7 | −9.1 | −43.5 | −51.6 | give-back 4 |
| 2020-11-09 | PFE: own vaccine result | +7.7 | +1.3 | −7.0 | +4.2 | −19.7 | −5.1 | give-back 6 |
| 2020-11-09 | CCL: vaccine (COVID loser) | +39.3 | +1.3 | −11.0 | +18.0 | +0.9 | −5.2 | give-back 378 |
| 2020-11-09 | ZM: vaccine (COVID winner) | −17.4 | +1.3 | −5.7 | −4.7 | −8.2 | −69.9 | not by 2026-10-30 |
| 2021-01-13 | GME: squeeze starts | +57.4 | +0.3 | +35.9 | +59.9 | +340.5 | +293.5 | never gave back |
| 2021-01-27 | GME: squeeze peak close | +134.9 | −2.4 | −75.3 | −70.8 | −68.1 | −90.1 | give-back 4 |
| 2021-01-28 | GME: brokers restrict buying | −44.3 | +0.8 | −74.6 | −48.1 | −23.7 | −65.1 | not by 2026-10-30 |
| 2021-06-02 | AMC: meme squeeze #2 | +95.2 | +0.2 | −21.4 | −11.5 | −42.1 | −77.0 | give-back 44 |
| 2022-02-03 | META: first user decline | −26.4 | −2.4 | −4.7 | −12.6 | −4.3 | −15.4 | 371 |
| 2022-04-20 | NFLX: subscriber loss | −35.1 | −0.1 | −10.5 | −9.8 | −1.9 | +48.1 | 190 |

**Pattern [C, anecdotal]:** in 8 of the 11 large-cap *bad-news* down moves (GME excluded), the stock **kept lagging SPY over the
next 20 sessions**; buying the dip on day 0 was usually early. Exceptions were
"overreaction to a resolvable item" (TSLA's next-day settlement, AAPL's guidance cut in a falling market, MCD's orderly CEO swap). This is
what the news→drift literature predicts, but eleven events prove nothing.

---

## 4. Meme squeezes and retail-attention spikes

- **Robinhood herding** episodes are followed by **−4.7% over 20 days** (Barber-Huang-Odean-Schwarz, JF 2022) [B,
  from [alt-data-behavioral](alt-data-behavioral.md)]; the data feed ended in 2020. WallStreetBets lost predictive
  power after January 2021 [C]. Our Wikipedia-attention trials (X-WIKI) FAILED.
- **Da-Hua-Hung-Peng (Mgmt Sci 2025)** [B, in strategy-evidence]: retail attention predicts *lower* next-week market
  returns, institutional attention before announcements predicts higher.
- Working papers on the 2021 squeezes: a gamma squeeze began in fall 2020 ("Seeking Gamma", AEA 2026 slides) [C];
  the squeezed, trading-restricted meme stocks showed worse market quality and relative mispricing (AEA 2024 paper)
  [C, abstract via search]. Nothing peer-reviewed and net of cost on the *aftermath* was found.
- **Our table:** GME and AMC gave back most of the spike within weeks (GME −75% vs SPY within 5 sessions of the
  peak close; AMC −42% in 60). But buying the *first* +57% day of GME was the best trade of the decade. Squeezes
  are fat-tailed both ways and can't be shorted by this bot. **For a long-only bot the only use is a veto**
  (don't buy, or don't let a quantitative screen pick up, a name in an attention spike), and as a risk note for
  FWD-AI-2's next-400 universe, where meme names live.

## 5. Scandals, CEO departures, downgrades (the Nvidia case)

- **Cline-Walkling-Yore, JFE 127(2) 2018** (2013 WP read) [B]: executives accused of personal indiscretions
  (dishonesty, substance abuse, sexual misconduct, violence). Mean 3-day CAR for CEO cases **−3.84% (median
  −1.82%)**; ≈ −1.6% for all executives (press materials). The **median sample firm then lags its size/book-to-market
  benchmark by ≈ 9% over the next year (CEO cases: over 14%)**, and "much of this loss does not simply occur
  immediately after the announcement": only ≈ 1.4% of it shows up by 20 sessions. Firms also see lower operating
  performance, more lawsuits and SEC/DOJ probes, and more earnings management. In-sample, small sample (325
  events), and not net of cost. But it's the cleanest evidence that **scandal news drifts rather than reverses**.
- **Sudden CEO deaths** (Jenter-Matveyev-Roth, "Heterogeneous CEO Death Effects", ECGI WP 935/2023, rev. 2026)
  [B, abstract]: many deaths move prices a lot, in both directions; reactions predict later operating performance
  ("many CEOs reduce shareholder value"). A related summary (449 deaths, 1980–2012: −1.72% on the day, wide
  dispersion) is *unverified*. **Lesson:** a CEO exit isn't uniformly bad. Founder or star CEOs are where the
  market fears the loss; GE 2018 and BA 2019 *rose* on the firing and then fell on the fundamentals.
- **Analyst downgrades:** two-day reactions ≈ −3.4% (Jegadeesh-Kim 2010, secondhand) and smaller drift in later
  samples [C, *unverified*]. Recommendation data isn't free, so this doesn't matter for us.
- **The 2026-11 Nvidia case: holdout period, illustration only, never used for strategy design** (CLAUDE.md §6).
  News reports, not verified against price data [C]: Jensen Huang admitted over the weekend of 2026-11-07/08 to an
  affair with a purported Chinese spy, and the board opened an investigation. NVDA fell as much as ≈ 9% after the
  open on Monday 11-09 and was −4.2% mid-morning (Motley Fool). On Wednesday 11-11 it rose 2.9% in the session, then
  fell 8.2% after hours on a WSJ report that the board was preparing to oust him (StockAnalysis/WSJ). On 11-13 it
  closed $162.85 (−2.0% that day). Polymarket priced ≈ 30% odds of a resignation or removal by year-end (as of
  11-11). Earnings are due 11-17. **What the literature would say** (not a forecast): Cline-Walkling-Yore-type CEO
  scandals drift down over months on average. But a founder whose departure is the feared outcome is the death-study
  case, where the reaction depends on whether he stays. That is a binary, news-driven event, the type where buying
  the dip is a bet on the outcome, not an edge.

---

## 6. Holdout-period events (2023-01-01 →): illustration only, never used for strategy design

Same method as the tables above (French market through 2026-09-30; Alpaca closes through 2026-10-30).

| d0 | Event | d0 % | +5 | +20 | +60 | +250 | Recov |
|---|---|---|---|---|---|---|---|
| 2023-03-13 | Market: SVB failure week | −0.3 | +2.4 | +6.6 | +11.4 | +34.4 | 1 |
| 2025-01-27 | Market: DeepSeek AI scare | −1.5 | −0.2 | −1.4 | −10.9 | +17.8 | 13 |
| 2025-04-04 | Market: "Liberation Day" tariff crash, day 2 | −5.9 | +5.7 | +11.9 | +24.1 | +33.4 | 3 |
| 2025-04-09 | Market: tariff-pause rally | +9.7 | −3.3 | +4.3 | +15.3 | +27.8 | – |

| d0 | Stock: event | d0 % | SPY d0 | xs+5 | xs+20 | xs+60 | xs+250 |
|---|---|---|---|---|---|---|---|
| 2023-05-25 | NVDA: AI guidance blowout | +24.4 | +0.9 | +0.3 | +2.6 | +14.2 | +144.7 (never gave back) |
| 2025-01-27 | NVDA: DeepSeek scare | −17.0 | −1.4 | −1.2 | +7.8 | −2.9 | +40.6 (recovered in 92) |
| 2026-11-09 → | NVDA: CEO scandal | ≈ −4 to −9 intraday (news) | – | – | – | – | in progress (section 5) |

NVDA 2023 is the textbook **news-driven continuation**: a fundamental surprise (guidance) kept drifting up for a
year. That's the Jiang-Li-Wang side, and it's why "sell the spike" is as dangerous as "buy the dip".

---

## 7. What a long-only, daily-rebalanced bot can actually do with free data

| Pattern | Evidence | Free implementation | Expected net edge (our estimate) |
|---|---|---|---|
| Index short-horizon reversal after sell-offs (1–5 days) | Baltussen [B], Nagel [B], BLW overnight (decayed), R2I-2 near miss | SPY/QQQ daily bars (Alpaca), VIX (FRED VIXCLS); tilt SPY weight up after a weighted 5-day loss | Small: the long-short Sharpe of 0.67 shrinks to a timing tilt for long-only; turnover cost matters; maybe +0.05–0.15 Sharpe gross, ≈ 0 net if it trades daily. Most plausible item here |
| Buy-the-dip, held weeks to years | AQR: no alpha [B] | – | ≈ 0 or negative vs SPY. **Don't** |
| De-risk after shocks | Our catalog: 14 of 21 regained the pre-shock close within 22 sessions; vol-timing fails OOS (Cederburg) | B1's lagged vol target already does this | Negative (B1 holdout look #1 failed narrowly on late de-risking) |
| News-day drift (8-K-dated) | Chan, JLW, Cline [B]; E-PEAD8K/E-FRI8K nothing in the top 500 | EDGAR 8-K acceptance timestamps + items; Alpaca bars | Positive only as a **veto** (avoid losers); a long leg on good news had no large-cap support |
| No-news reversal (stock) | Chan, BFKR [B], small-cap; top-500 unconditional reversal dead [A] | "No 8-K in ±1 day" + big idiosyncratic drop | Low prior; costs eat it in the top 500 |
| Scandal / CEO-exit drift | Cline-Walkling-Yore [B] | 8-K Item 5.02 + abnormal-return filter | Veto: ≈ 9–14%/yr median underperformance on few names, so a small portfolio effect |
| Meme / attention spike | Barber et al. [B], our table [C] | Alpaca volume, Wikipedia pageviews (free API) | Veto only; matters for next-400 / small-mid sleeves |
| War / GPR | Caldara-Iacoviello, Brune et al. [B] | GPR index (free, Iacoviello site) | No trading signal; at most a risk descriptor |

---

## Every big market drop, not just famous ones (main session, 2026-11-14) [C, own descriptive numbers]

Ken French daily CRSP value-weighted market, excess of T-bills, through 2022-12-31 (holdout locked). Mean next-h-session
excess return after the event vs the unconditional mean for the same h and period (script: session scratch, not a trial).

| Event | Period | n | +5 d | +20 d | +60 d | +250 d |
|---|---|---:|---|---|---|---|
| day ≤ −3% | 1926–1989 | 174 | −0.25 vs +0.11 | +0.13 vs +0.44 | +1.42 vs +1.31 | +6.2 vs +5.5 |
| day ≤ −3% | 1990–2015 | 68 | +1.45 vs +0.12 | +0.43 vs +0.48 | +2.27 vs +1.47 | +17.9 vs +6.8 |
| day ≤ −3% | 2016–2022 | 33 | −0.94 vs +0.20 | +0.89 vs +0.89 | +8.8 vs +2.7 | +39.1 vs +12.7 |
| day ≤ −3%, first in 20 d | 1990–2015 | 29 | +0.87 vs +0.12 | +1.02 vs +0.48 | +4.9 vs +1.5 | +12.0 vs +6.8 |
| day ≥ **+**3% | 1990–2015 | 81 | −0.31 vs +0.12 | −0.19 vs +0.48 | +0.39 vs +1.47 | +12.1 vs +6.8 |
| day ≥ **+**3% | 2016–2022 | 19 | −3.57 vs +0.20 | +1.35 vs +0.89 | +12.0 vs +2.7 | +50.1 vs +12.7 |

Reading: (1) 1926–1989 shows no dip premium. (2) Since 1990 the 60–250-day numbers after a drop look rich, but **big
*up* days are followed by the same rich returns**, so the signal is "volatility is high", not "prices fell": the
equity premium is paid for bearing crash risk (Nagel; AQR "Hold the Dip"). (3) The episodes cluster (2008, 2020):
2016–2022 has ~4 independent ones, too few to tell. (4) The tails are real: 2008-09-29 (−8.2%) was followed by −24%
over 20 days. Net: no free dip-buying edge at the index level; the testable piece is the short horizon (NS-1) and
not selling *into* a liquidity crash (NS-3).

## Testable hypotheses (ranked)

All are designed on DEV 2016-01-01 → 2022-12-31 only, pre-registered from `research/prereg/TEMPLATE.md`, costs at
≥ 5 bps per side (10 bps sensitivity), SPA vs SPY across the family and Carver's speed limit at 10 bps
(`backtest/validation.py`), and reported next to SPY total return. Every variant listed counts as a trial.

1. **NS-1 Index 5-day reversal tilt (long-only SPY/BIL overlay).**
   - *Signal:* Baltussen's MAC(5) contrarian score s_t = −(4r₋₁ + 3r₋₂ + 2r₋₃ + r₋₄)/10 on SPY total-return daily
     closes. Weight w_t = clip(0.9 + k·s_t/σ₆₀, 0.7, 1.0) in SPY, the rest in BIL; k fixed in the prereg (one
     value, plus a second VIX-conditioned variant that applies the tilt only when VIXCLS > its trailing 252-day
     median, per Nagel). 2 trials.
   - *Universe / holding / data:* SPY, BIL; daily decision at the close, executed at the next open (no
     look-ahead); Alpaca daily bars, FRED VIXCLS. Pre-DEV robustness on 1993–2015 SPY (yahoo cache), reported as a
     second regime.
   - *Why it might survive costs:* the effect is index-level (no single-name spreads), published after 1999 out of
     sample, mechanistic (index-arbitrage and liquidity-provision flows), and consistent with our R2I-2 and r_spy
     priors. The 0.7–1.0 band keeps turnover low (|Δw| < 0.1 on most days) and keeps ≥ 70% of the equity premium.
     *Main risk:* the BLW overnight analogue decayed after 2021; the tilt may just be a beta bet that loses in
     2008-type tails.
2. **NS-2 Bad-news veto from 8-K-dated shocks (overlay on the existing stock sleeve, e.g. A1 quality, top 500).**
   - *Signal:* exclude a name for 60 sessions after any session where its SPY-adjusted open-to-close (or
     close-to-close if the filing came after the close) return ≤ −5% **and** an 8-K was accepted between the prior
     close and that session's close (any item; a second trial restricts to Items 5.02, 4.02, 8.01, 1.05). Excluded
     weight is redistributed pro rata.
   - *Universe / holding / data:* top-500 point-in-time universe; EDGAR submissions JSON `acceptanceDateTime` and
     `items`; Alpaca bars. 2 trials. Metric: sleeve-with-veto minus sleeve-without, plus a 60-session CAR of the
     vetoed names.
   - *Why it might survive costs:* it's a veto, so it *reduces* trading; the literature (Chan, Jiang-Li-Wang,
     Cline-Walkling-Yore, short-seller reports) consistently says *news* shocks drift; our stock table shows 8 of 11
     large-cap bad-news moves kept lagging over 20 sessions. *Risk:* E-FRI8K found no extra drift for Friday dumps;
     the top-500 effect may be too small to matter at sleeve level.
3. **NS-3 Shock-freeze for B1 (don't de-risk into a liquidity crash).**
   - *Signal:* B1 `spy_voltarget` as registered, except that after any session with an SPY close-to-close return
     ≤ −3% (or a VIX one-day rise ≥ 30%) the target weight may not fall below its pre-shock value for the next 5
     sessions; normal targeting resumes after. 1 trial (+1 at −2.5%).
   - *Universe / holding / data:* SPY, BIL; Alpaca, FRED. DEV, plus the 1993–2015 and 1980–2022 stress rehearsals
     already used for B1 (reported as such; B1's holdout is spent, so any later look is the 2nd look for a *new*
     hypothesis).
   - *Why it might survive costs:* it trades *less* than B1, and our catalog's median 17-session recovery says
     B1's lagged de-risking sells near 5-day lows. *Risk:* 2008 and February 2020 are the exact cases where
     freezing hurts; the result may hinge on 2 or 3 events (report per-event attribution).
4. **NS-4 No-filed-news reversal in the top 500 (long-only, 5-day hold).**
   - *Signal:* each day, buy names whose SPY-adjusted close-to-close return is in the bottom 1% of the top-500
     universe **with no 8-K accepted in [d−1 16:00, d 16:00] and no Item 2.02 in the prior 5 sessions**; hold 5
     sessions, equal weight, capped at 10% of a sleeve; cash otherwise. A VIX-conditioned variant (Nagel). 2 trials.
   - *Data:* EDGAR acceptance timestamps; Alpaca bars; FRED VIXCLS.
   - *Why it might survive:* it's the conditional half that the literature says still carries the reversal
     (Chan, BFKR, Nagel's liquidity premium), whereas the unconditional top-500 reversal is dead. *Why it probably
     won't:* "no 8-K" misses most news (analyst notes, press), the top-500 reversal edge is ≈ 0, and the 5-day
     round trip at 5–10 bps per side needs ≥ 20 bps per trade gross. Lowest prior of the four; run only if NS-2's
     event set is built anyway (shared plumbing).
5. **NS-5 Attention-spike veto for FWD-AI-2 / small-mid sleeves (diagnostic first).**
   - *Signal:* flag a name when 5-day volume ≥ 5× its 60-day median **and** 5-day return ≥ +30% (optionally,
     Wikipedia pageviews ≥ 5× the 60-day median); veto new buys for 60 sessions.
   - *Data:* Alpaca bars; Wikimedia pageviews API (free since 2015-10).
   - *Use:* first as a zero-cost diagnostic on FWD-AI-2's virtual ledgers (do flagged names underperform?), then
     as a DEV test on ranks 101–500. *Why:* Barber et al.'s herding result and the GME/AMC give-backs; vetoes
     avoid fat-left-tail names without any shorting. *Risk:* very few events in the top 500; GME-type winners get
     vetoed too.

Not proposed: weekly-to-yearly buy-the-dip (AQR: no alpha), war/GPR timing (no return evidence), large-cap PEAD
or analyst-revision drift (dead, or not free).

- 2026-11-24 (no web): the single-stock version is now a forward-only log, never backtested: top-100 closes ≤ −8%,
  buy next open, CAR60 vs SPY, news/no-news split by same-day 8-K ([FWD-EVENTS prereg](../prereg/fwd_events_2026-11.md), D).

---

## Results of NS-1..3 (2026-11-14, DEV, pre-registered; all ❌ FAIL)

- **NS-1 MAC(5) tilt** ([results](../results/ns1-mac5-tilt.md), [VIX variant](../results/ns1-mac5-tilt-vix.md)): DEV Sharpe(T-bill) 0.53 / 0.55 vs SPY 0.61, no edge even gross; 1993–2015 0.37 vs 0.41 (VIX variant ties).
- **NS-2 8-K bad-news veto** ([results](../results/ns2-news-veto.md)): −0.9%/yr vs A1; vetoed names *rebounded* (+1.0% 60-day CAR), the same as E-VETO/E-FRI8K/E-PEAD8K.
- **NS-3 B1 shock freeze** ([results](../results/ns3-shock-freeze.md)): beats B1 on 1993–2015 (0.445 vs 0.424, 56% from 3 events) but not 1927–92 (0.414 vs 0.418); family SPA p 0.27; DEV drawdown worse (−33.7% vs −19.6%, stayed invested into March 2020).

## Sources

- Baker, Bloom, Davis, Sammon, "What Triggers Stock Market Jumps?", NBER w28687 (rev. 2025): https://www.nber.org/papers/w28687
- AQR Portfolio Solutions Group, "Hold the Dip", Alternative Thinking 2025 Issue 4: https://www.aqr.com/-/media/AQR/Documents/Alternative-Thinking/AQR-Alternative-Thinking---Hold-the-Dip.pdf
- Baltussen, van Bekkum, Da, "Indexing and stock market serial dependence around the world", JFE 132(1) 2019, accepted manuscript: https://personal.eur.nl/vanbekkum/2018%20JFE%20BaltussenVanBekkumDa.pdf
- Nagel, "Evaporating Liquidity", RFS 25(7) 2012 (NBER w17653): https://www.nber.org/papers/w17653
- Caldara, Iacoviello, "Measuring Geopolitical Risk", AER 112(4) 2022: https://www.matteoiacoviello.com/gpr.htm (paper: https://www.matteoiacoviello.com/gpr_files/GPR_PAPER.pdf)
- Brune, Hens, Rieger, Wang, "The war puzzle: contradictory effects of international conflicts on stock markets" (2012 WP): https://www.cfr-cologne.de/download/kolloquium/2012/Brune_etal.pdf
- Baker, Bloom, Davis, Kost, Sammon, Viratyosin, "The Unprecedented Stock Market Reaction to COVID-19", RAPS 10(4) 2020: https://www.nber.org/papers/w26945
- Chan, "Stock price reaction to news and no-news: drift and reversal after headlines", JFE 70(2) 2003: https://econpapers.repec.org/RePEc:eee:jfinec:v:70:y:2003:i:2:p:223-260
- Savor, "Stock returns after major price shocks: The impact of information", JFE 106(3) 2012: https://repository.upenn.edu/handle/20.500.14332/34495
- Boudoukh, Feldman, Kogan, Richardson, "Which News Moves Stock Prices? A Textual Analysis", NBER w18725 (RFS 2019 as "Information, Trading, and Volatility"): https://www.nber.org/papers/w18725
- Jiang, Li, Wang, "Pervasive underreaction: Evidence from high-frequency data", JFE 141(2) 2021: https://papers.ssrn.com/abstract=2679614
- Tetlock, "All the News That's Fit to Reprint", RFS 24(5) 2011: https://ideas.repec.org/a/oup/rfinst/v24y2011i5p1481-1512.html
- Martineau, "Rest in Peace Post-Earnings Announcement Drift", CFR 11(3–4) 2022: https://cfr.ivo-welch.org/published/papers/martineau2021rest.pdf
- Cline, Walkling, Yore, "The consequences of managerial indiscretions: Sex, lies, and firm value", JFE 127(2) 2018 (2013 WP read): https://econpapers.repec.org/RePEc:eee:jfinec:v:127:y:2018:i:2:p:389-415 · WP: https://topcat.aeaweb.org/conference/2014/retrieve.php?pdfid=797
- Jenter, Matveyev, Roth, "Heterogeneous CEO Death Effects", ECGI WP 935/2023: https://www.ecgi.global/sites/default/files/2026-09/fin-935-2023_heterogeneous_ceo_death_effects_1_0.pdf
- Meme-stock working papers (C): https://www.aeaweb.org/conference/2026/program/paper/RGtaDafR · https://aeaweb.org/conference/2024/program/paper/YrEGEZsA
- Pfizer-day momentum crash, press (C): https://www.bloomberg.com/news/articles/2020-11-09/momentum-trade-plunges-the-most-on-record-in-rotation-frenzy · https://qontigo.com/pfizer-vaccine-announcement-puts-momentum-in-the-icu/
- Nvidia 2026-11 news (C, holdout illustration): https://www.fool.com/investing/2026/11/09/why-nvidia-stock-was-falling-today/ · https://stockanalysis.com/news/nvidia-board-prepares-to-oust-jensen-huang/ · https://fourweekmba.com/ai-nvidia-drops-158b-after-hours-as-ceo-exit-odds-hit-30/
- VIX-spike practitioner tallies (C, not relied on): https://www.etftrends.com/etf-strategist-channel/pulling-volatile-markets-can-lead-lost-gains/
- Data: Ken French Data Library (daily factors, 10 Prior-12-2 portfolios): https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html · Alpaca daily bars (repo cache).
