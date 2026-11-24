# Human psychology and stock prices: is there a lever for a long-only large-cap bot?

> **Last reviewed:** 2026-11-14 (research agent, Mac; fresh web search after reading RESEARCH.md, the topic files below and `research/trials.csv`)
> **Re-verify by:** 2027-11-14
> **Grade summary:** one cross-cutting [A]/[B] finding: psychology-driven mispricing sits in small, retail-heavy stocks and in the *overpriced* (short) leg, so for us it survives only as benchmark-relative avoidance; every single-effect lever is B or C; 0 effects graded A for our use; 4 hypotheses pre-registrable (all with weak priors)
> **Related slots:** slot2 STMOM, slot3 quality_core, slot6 smallmid
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).

## Plain-English summary (6 lines)

1. Psychology does move prices: people hold losers too long, chase lottery-like stocks, anchor on old prices, extrapolate, ignore dull news, and trade on mood. The academic record for each of these is real.
2. Almost all of it lives in small, cheap, hard-to-short stocks, and almost all of it is *overpricing* (things that later fall). Large stocks and the "buy" side show little.
3. Replications that weight by market cap mostly fail: the lottery (MAX) effect, short-term reversal and salience effect are not significant in large stocks (HXZ 2020; Cakici-Zaremba 2022).
4. Mood and calendar effects (weather, daylight saving, sports, seasonal depression, holidays) are small, contested, and too infrequent or too costly to trade; pre-holiday and pre-FOMC drifts are gone in large caps.
5. Our own tests already cover several of these (52-week high, Wikipedia attention, STMOM, Friday 8-Ks, Halloween, turn of month, hype veto); all failed.
6. The one honest lever left: hold SPY-like weights but *leave out* the most lottery-like names. Expected gain is small (≈ 0.1–0.5 pp/yr) and probably undetectable in our 7-year development window. Cheap to try, low regret.

## Method and what was already known (CLAUDE.md §5)

Read first and not re-searched (all inside their *Re-verify by* dates):
[alt-data-behavioral → Behavioral and pattern-recognition edges](alt-data-behavioral.md#behavioral-and-pattern-recognition-edges-round-2-scouting)
(STMOM, VIX-managed exposure, CNN charts, chart patterns, Robinhood herding, Google Trends, MAX [C], Baker-Wurgler, AAII,
put-call, S&P additions, buybacks), [strategy-evidence](strategy-evidence.md) (McLean-Pontiff, Chen-Velikov, HXZ, JKP,
Israel-Moskowitz, Halloween), [fed-communication](fed-communication.md) and [intraday-literature](intraday-literature.md)
(pre-FOMC drift gone, overnight drift gone), [freakonomics-edges](freakonomics-edges.md) (DellaVigna-Pollet Friday
effect), [sweep_2026-11](sweep_2026-11.md) (Muravyev-Pearson-Pollet borrow fees, dividend-month premium, smart-beta
decay), [results-round1](results-round1.md) (OSAP post-publication check). `research/trials.csv` (177 strategy names)
and `research/QUEUE.md` were read for exhausted families. A parallel researcher covers news shocks and dip-buying; that
is skipped here.

**Read depth this pass.** Full text (PDF parsed locally) for: Cosemans-Frehen (2017 WP version of the JFE 2021 paper),
Hirshleifer-Jiang-Meng (NBER w24676 rev. 2019, the JFE 2020 paper), Stambaugh-Yu-Yuan (NBER w16898, the JFE 2012 paper),
Frazzini (JF 2006, journal PDF), Hou-Xue-Zhang (RFS 2020, journal PDF), Ritter's long-run IPO statistics (2026-10-05
update). Abstract or journal record only for the rest, marked inline. Nothing marked "unverified" was used to justify
a hypothesis. **No OSAP or other return series was opened in this pass** (only OSAP's signal list and `SignalDoc`
metadata), so H1 below is still a clean pre-registration.

## The cross-cutting finding (read this before any single effect)

**Behavioral mispricing is mostly overpricing, mostly in small and retail-held stocks, and mostly in the short leg.**

- **Sentiment and the long leg** (Stambaugh-Yu-Yuan, JFE 2012; WP text read) [B]: across 11 anomalies, long-short
  spreads are larger after high Baker-Wurgler sentiment (combined strategy 87 bp/month on average; 93 bp/month more after
  high sentiment), the short leg drives it, and "none of the 11 long legs exhibit a significant difference" between
  high- and low-sentiment periods (combined long leg: a 4 bp/month difference). *For us:* conditioning a long-only
  portfolio's *buys* on sentiment has no support. Conditioning *avoidance* on sentiment does, in their sample.
- **Size** [A]: Hou-Xue-Zhang (RFS 2020, full text): with NYSE breakpoints and value weights, the MAX effect earns
  −0.36%/month (t 1.27; Bali-Cakici-Whitelaw reported −1.03%, t 2.83), short-term reversal −0.27% (t 1.4; Jegadeesh
  −1.99%), "mostly driven by microcaps". The NYSE-VW top-MAX decile still returns 0.60%/month vs ≈ 1.0% for deciles 1–9:
  the damage is concentrated in the single most lottery-like decile.
- **Short-sale costs** [A, from sweep_2026-11, not re-read]: Muravyev-Pearson-Pollet (JF 2025): anomaly profits come
  from the short leg and vanish after borrow fees. A long-only investor pays no borrow fee to *underweight*, so the
  short-leg mispricing is reachable only as benchmark-relative avoidance, capped at each name's benchmark weight.
- **Post-publication decay** [A, existing]: −58% after publication (McLean-Pontiff 2016); a few bp/month net of costs
  for the average anomaly (Chen-Velikov 2023).
- **Pseudo-predictability** [B, abstract read]: Novy-Marx (JFE 2014) shows the president's party, Manhattan weather,
  global warming, El Niño, sunspots and planetary conjunctions all "predict" popular anomalies in standard tests, and
  the NBER version says the problem is most acute for sentiment-literature anomalies. Mood/sentiment-conditioning
  results need an unusually high bar.

**Implication.** A long-only top-500 bot can't buy psychology; it can only decline to own the overpriced tail. In a
cap-weighted top-500 portfolio that tail is a few percent of weight, so the ceiling is small.

## Effect-by-effect table

Grades: literature letters per RESEARCH.md → Research quality standard. "LC LO" = works in large caps, long-only, net of
≥ 5 bps. "Ours" = already in our registry. Verdict: **test** (worth a pre-registered test), **tested**, **dead**.

| # | Effect (mechanism) | Pre-publication size | Post-publication / OOS / large-cap evidence | LC LO net? | Free point-in-time data | Ours | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | Disposition effect / capital-gains overhang (CGO; sell winners, hold losers → underreaction) | Grinblatt-Han 2005: CGO subsumes momentum [B, abstract] | No post-2005 replication found; Birru (RFS 2015): momentum persists in stocks with no disposition effect [B, abstract]; not in OSAP | Unknown; CGO ≈ momentum + 52w-high, both failed for us | Yes: Alpaca daily bars + volume, XBRL `dei` shares outstanding (turnover code exists in `strategies/round2.py`) | Indirectly (momentum, 52w high, STMOM ❌) | **test** (H3), weak prior |
| 2 | V-shaped disposition (sell big winners *and* big losers) | An (RFS 2016): stocks with both large gains and large losses outperform next month [B, abstract]; magnitude ≈ 0.5%/month alpha [C, secondary, garbled in record] | None found | Unknown | Same as #1 | No | **test** (H3 variant, same family) |
| 3 | Disposition × news (Frazzini 2006) | Good news + big gains, bad news + big losses: 2.43%/month (t 6.6), 1980–2002, survives his cost estimates across size quintiles, larger in small stocks [B, full text] | None found; base PEAD is gone in our top-500 (EPEAD8K ❌; SUE OSAP post-2005 +0.7%/yr) | Doubtful | CGO as #1 + our 8-K/XBRL SUE | PEAD ❌ | **test only as H4** (low) |
| 4 | Anchoring: 52-week high | George-Hwang 2004 | OSAP High52 post-pub 2005–15: −1.1%/yr vs market (t −0.64) FAIL; HXZ NYSE-VW 6-month holding 0.56%/month (t 2.01) in-sample [A] | No (ours) | Alpaca bars | **devleg_high_52w**: gross EW top quintile +0.6%/yr vs SPY, IC +0.030 (t 1.03), not significant | **tested ❌** |
| 5 | Anchoring at market level: Dow near 52-week high (+), near all-time high (−) (Li-Yu, JFE 2012) | In-sample predictability, G7 [B, abstract] | Goyal-Welch-Zafirov (RFS 2024) table: dtoy OOS R² −0.57, dtoat −0.07, neither significant in sample [A] | No | SPY/DIA prices | Market-timing family exhausted | **dead** |
| 6 | Round numbers / left-digit (Bhattacharya-Holden-Jacobsen, MS 2012) | Buy (sell) imbalances one cent below (above) integers; 24-hour returns differ [B, abstract] | Intraday microstructure; no daily-bar lever | No | Needs tick data | No | **dead** |
| 7 | Dow 1000s / index round-number barriers (Donaldson-Kim 1993) | Unverified [C] | None read | No | — | No | **dead** |
| 8 | Overreaction: long-run reversal (DeBondt-Thaler 1985) | 3–5-year losers beat winners | HXZ NYSE-VW −0.43%/month (t 1.92, fails 1.96) [A]; largely a value effect | No | Alpaca bars start 2016-01, so a 36–60-month signal exists only from 2019–21 inside DEV | Value tilts ❌ | **dead** |
| 9 | Extrapolative expectations (Greenwood-Shleifer, RFS 2014) | Survey expectations rise with past returns and *negatively* predict returns [B, abstract] | Market-timing with sentiment fails OOS: HJTZ aligned sentiment OOS R² −1.24, Baker-Wurgler equity share negative (GWZ table) [A]; AAII weak (existing) | No | AAII weekly (free) | AAII ❌ (scouting) | **dead** |
| 10 | IPO / issuance overoptimism (Ritter 1991; Loughran-Ritter) | 3-yr market-adjusted −20.5% (1980–2024, EW) [A, fact] | **IPOs with ≥ $1 bn sales: −2.1% market-adjusted, +0.6% style-adjusted** over 3 years (Ritter 2026 Table 16a) [A, fact]; 2020–23 cohorts −69% to −88% (small, EW) | No (large IPOs ≈ fair) | EDGAR S-1/424B, Alpaca first bar | Net issuance ❌ (OSAP post-pub FAIL) | **dead** for top-500 |
| 11 | Salience (Bordalo-Gennaioli-Shleifer; Cosemans-Frehen, JFE 2021) | ST decile spread EW −1.91%/month (t 13.1), **VW −0.80% (t 5.2)**, 1931–2015; stronger after high sentiment (VW +0.83%/month, t 2.4) [B, full WP text] | Cakici-Zaremba (JFE 2022, 49 countries): much of it is short-term reversal; "outside of microcaps and extreme market conditions, the salience effect does not exist" [A−, abstract read]; DEV 2016–22 is post-sample for the US | No | Alpaca daily bars (one month of daily returns vs the cross-section) | No | **dead** as a buy signal; folded into H2 as a robustness variant only |
| 12 | Lottery preference: MAX (Bali-Cakici-Whitelaw, JFE 2011), expected idiosyncratic skewness (Boyer-Mitton-Vorkink, RFS 2010: 1.00%/month FF alpha, low minus high quintile [B, abstract]) | BCW −1.03%/month (t 2.83) | HXZ NYSE-VW −0.36% (t 1.27) FAIL [A]; top decile alone 0.60 vs ≈ 1.0%/month; MAX absent when the max return is an earnings day (EFMA 2017 PhD paper, [C]) | Only as avoidance | Alpaca daily bars | lowvol_top500 (related, IC t 0.73 ❌); hype veto ❌ | **test** (H2) |
| 13 | Attention: busy earnings days (Hirshleifer-Lim-Teoh, JF 2009) | Weaker reaction, stronger PEAD on crowded days; PEAD unprofitable on quiet days [B, abstract] | Base PEAD gone in our top-500 | No | 8-K dates (have) | PEAD ❌, Friday 8-K ❌ (EFRI8K diff CAR −1.4%, t −0.95) | **dead** |
| 14 | Attention: Google search (Da-Engelberg-Gao 2011), Wikipedia, "stocks in the news" | Existing file | Google Trends not reproducible; Wikipedia IC t 1.53 | No | Wikipedia (have) | XWIKI ❌ | **tested ❌** |
| 15 | Attention-driven retail flow (Boehmer-Jones-Zhang-Zhang, JF 2021) | Net retail buying beats net selling ≈ 10 bp over the next week (2010–15) [B, record + search summary] | Weekly horizon: 10 bp gross vs ≥ 10 bp round-trip cost | No | Needs sub-penny off-exchange (TRF) prints; Alpaca historical SIP trades might carry them (unverified [C]), at billions of rows | No | **dead** on costs |
| 16 | Herding / FOMO / meme stocks (Barber et al. JF 2022 Robinhood) | −4.7% over 20 days after herding (existing) [B] | Feed ended 2020 | Veto only | No free feed | Hype veto ❌ | **dead** (no data) |
| 17 | Mood: sunshine (Hirshleifer-Shumway, JF 2003) | 26 markets 1982–97 | Their own conclusion: frequent trades, "fairly modest costs eliminate the gains" [B, abstract via search]; Goetzmann et al. (RFS 2015): cloudy days raise institutions' perceived overpricing and selling [B, abstract] | No | NOAA (free) | No | **dead** |
| 18 | Mood: daylight saving (Kamstra-Kramer-Levi, AER 2000) | Monday after the change below normal Mondays | Pinegar (2002): autumn result from two outliers; a 22-market study finds none; authors' 2010/2013 rebuttals [C, contested] | No (2 days/yr) | Calendar | No | **dead** |
| 19 | Mood: seasonal affective disorder (Kamstra et al. AER 2003) | Autumn low, winter high | Kelly-Meschke (JBF 2010): pattern doesn't match depression data, driven by overlapping dummies and the turn of the year; Kamstra et al. reply 2012 [C, contested] | No | — | Halloween ❌ (DEV 0.41 vs 0.67) | **tested ❌** (closest proxy) |
| 20 | Mood: sports losses (Edmans-García-Norli, JF 2007) | Losing country's market drops after big losses; no win effect | Meta-analysis (37 studies) flags publication bias; replications mixed [C] | No (US has no national-team shock) | — | No | **dead** |
| 21 | Mood: holidays (Ariel 1990) | Pre-holiday returns many times normal | Ko-Yang (CFR 2024), 1983–2019: "now exists only among small firms"; large firms insignificant, especially after 1990 [B, abstract quoted via search; journal page blocked] | No | Calendar | No | **dead** |
| 22 | Mood: pre-FOMC drift (Lucca-Moench 2015) | — | Gone after 2015 (Kurov-Wolfe-Gilbert 2021) [B, existing] | No | — | `fomc-cycle` queued (different idea) | **dead** |
| 23 | Mood beta / mood seasonality (Hirshleifer-Jiang-Meng, JFE 2020) | High mood-beta stocks win in Jan/Mar/Fridays, lose in Sep/Oct/Mondays; FF5 alpha ≥ 1.5%/month, **equal-weighted, long-short**, 1963–2016 [B, full WP text] | No post-2016 test found; JKP: seasonality is the theme that fails global replication [A, existing]; but HXZ NYSE-VW Heston-Sadka same-month years 2–5: 0.69%/month (t 4.11) in-sample [A] | Unknown, likely no (EW, 4 months a year) | Needs ≥ 5 years of history: Alpaca from 2016 → full signal only from 2021 in DEV; OSAP `MomSeason` pre-2016 | No | **test only via H1** (OSAP screen) |
| 24 | Fear/greed extremes, capitulation, margin cascades | — | Covered by the parallel news/dip-buying researcher; market-timing family exhausted (GWZ) | — | FINRA margin statistics (free, monthly) | VIX target ❌, crash-only ❌ | **skip here** |
| 25 | Sentiment conditioning of anomalies (SYY 2012) | Spreads larger after high sentiment, short leg only | Long legs unaffected (4 bp/month) [B, full text]; Novy-Marx 2014 pseudo-predictability [B]; Baker-Wurgler index isn't point-in-time (full-sample PCA, published with a lag) | Only for avoidance | No PIT sentiment index; a price-based proxy would be a new, untested construct | No | **dead** for buys; possible H2 amendment (counted) |
| 26 | Fund flows / "dumb money" (Frazzini-Lamont 2008; Ben-Rephael-Kandel-Wohl 2012) | Retail flows predict low returns [C, not read this pass] | — | — | Fund-level flows: N-PORT only from 2019 | No | **dead** (data) |
| 27 | Dividend month / "free dividends fallacy" (Hartzmark-Solomon 2013) | Existing sweep: [B] | Existing sweep: frictions may erase it | Maybe | Needs an ex-date loader | — | **already queued** (`dividend-month`); not duplicated |

## Notes behind the table

### Loss aversion and the disposition effect (rows 1–3)
- Mechanism (Grinblatt-Han): holders with paper gains sell early and holders with losses refuse to sell, so prices
  lag fundamentals; the gap closes later. CGO = (P − R)/P with R a turnover-weighted average past purchase price.
- Frazzini's sharper test [B, full text]: drift after earnings news is largest when news and holders' gains share a
  sign (overhang spread 2.43%/month, t 6.60, 1980–2002, mutual-fund reference prices; index-fund reference prices give
  no spread, ≈ 60 bp/month either way). Long-only reading: good-news stocks whose holders sit on gains drift up most.
  But in our top-500 the base effect (PEAD) has already failed, so conditioning on CGO slices a dead family.
- Counter-evidence [B, abstracts]: Birru (RFS 2015) — momentum survives in stocks where splits erase the disposition
  effect, so disposition is not momentum's engine. An (RFS 2016) — selling propensity is V-shaped in gains, and once
  that is controlled the linear CGO effect weakens (one working-paper summary says it disappears [C]).
- Not in OSAP or JKP, so no clean post-publication series exists; it's buildable from our own data (turnover from
  volume ÷ XBRL shares outstanding, already coded for STMOM).

### Anchoring (rows 4–7)
- **Our 52-week-high result:** OSAP High52 post-publication (2005–15) FAIL, −1.1%/yr vs market (t −0.64); our DEV sanity
  leg (`devleg_high_52w`, EW top quintile, gross, no costs) Sharpe 0.78 vs SPY 0.64, +0.6%/yr vs SPY, excess correlation
  with OSAP 0.62; lag-1 IC +0.030 (t 1.03, std 0.24). It's in the round-1 composites, which failed. See
  [results-round1](results-round1.md). No new 52-week-high variant is proposed: it would be a fork of a failed family.
- Market-level anchoring (Li-Yu) fails out of sample in GWZ's 2024 re-test. Round-number effects are intraday.

### Overconfidence, extrapolation and issuance (rows 8–10)
- Long-run reversal is weak in value-weighted replication (t 1.92) and overlaps value; our data can't even form the
  signal for most of DEV. Survey-extrapolation timing is a market-timing rule, and GWZ's 2024 table shows the
  sentiment predictors fail out of sample.
- IPOs: the "new issues puzzle" is real for small IPOs and the 2020–21 cohorts, but IPOs with ≥ $1 bn of sales
  (the closest match to IPOs big enough to enter a top-500; some high-valuation IPOs with smaller sales also enter, and they are untested here) earned −2.1% market-adjusted and +0.6% style-adjusted over three years
  (1980–2024, Ritter Table 16a) [A, fact]. Nothing to avoid at our size.

- **IPO event plays pros watch (fresh search 2026-11-24, Jeff's ask; snippets of primary sources, grade B/C):**
  (1) *Lockup expiry* (~180 days): negative abnormal return even without insider sales, volume +40% (Field-Hanka JF
  2001, 1,948 IPOs 1988–97; replicated in UK/Germany/Nordics) [B] — for us an avoid/sell-before rule only;
  (2) *Quiet-period end* (~25 days): +4.1% 5-day abnormal return when analysts initiate (Bradley-Jordan-Ritter JF 2003,
  1996–2000), 3.1% unconditional (Ritter 2004), significant only in bull markets (Highfield et al. 2008) [B, old];
  (3) *Index fast entry*: Nasdaq-100 fast entry for mega IPOs from 2026-05-01 (top-40 size, after 15 trading days);
  S&P kept its 12-month seasoning (2026-06-04, SpaceX not fast-tracked); CRSP 5 days, Russell fast entry [A facts].
  The S&P-addition effect fell from 7.6% to 0.8% (alt-data-behavioral, A), so predictable index flows are largely
  front-run. Meaning: real, dated, long-only-compatible events, but evidence is pre-2010 and decayed; worth at most a
  pre-registered forward log, not a strategy. Sources: [Field-Hanka](https://ideas.repec.org/a/bla/jfinan/v56y2001i2p471-500.html),
  [BJR 2003](https://ideas.repec.org/a/bla/jfinan/v58y2003i1p1-36.html), [Ritter 2004](https://site.warrington.ufl.edu/ritter/files/2016/01/The-IPO-Quiet-Period-Revisited-2004-02.pdf),
  [Nasdaq fast entry](https://nasdaq.com/articles/new-fast-tracks-account-older-company-ipos), [S&P decision](https://wtop.com/business-finance/2026/06/operator-of-sp-500-decides-against-fast-tracking-megacap-ipos-into-its-stock-indexes/).
  ✎ 2026-11-24: registered as a forward-only log from 2026-12-01 (US IPOs ≥ $1 bn first-day cap via EDGAR 424B4:
  quiet-period CAR5, lockup CAR(−5,+5) avoid signal, CRSP/Nasdaq-100 fast-entry windows descriptive; verdict
  2028-11-30) → [FWD-EVENTS prereg](../prereg/fwd_events_2026-11.md). Parser note: 424B4 lockups vary (75/90/365
  days in 3 Nov 2026 filings), so the 180-day default is a fallback only.

### Limited attention and salience (rows 11–16)
- Cosemans-Frehen's measure (ST) is the gap between a salience-weighted and an equal-weighted average of last month's
  daily returns, where a day is salient when the stock's return stands out from the cross-section's (θ = 0.1, δ = 0.7).
  VW decile spread −0.80%/month (t −5.24) 1931–2015; the effect is larger for high limits-to-arbitrage stocks and
  after high sentiment. Cakici-Zaremba's 49-country replication says it is mostly short-term reversal in microcaps.
  Because ST and MAX both flag "last month's flashy upside," ST enters only as a pre-registered robustness variant of H2.
- Attention-to-news signals we already tested (Friday 8-Ks, Wikipedia, PEAD) failed; retail order-flow signals need
  data we don't have or trade weekly at costs above their 10 bp edge.

### Mood (rows 17–23)
- Each mood effect is either too rare to matter for Sharpe (DST: 2 days/yr; holidays: ≈ 9 days/yr), contested
  (SAD, DST, sports), gone in large caps (pre-holiday, pre-FOMC), or explicitly killed by costs by its own authors
  (weather). Novy-Marx (2014) is the general warning.
- Hirshleifer-Jiang-Meng give the strongest mood paper: a stock's sensitivity to market-wide mood (estimated from
  its relative returns in past January/March vs September/October, or Friday vs Monday) predicts relative returns in
  future mood periods. But it is equal-weighted, long-short, in-sample to 2016, trades in 4 months a year, and JKP find
  seasonality the least replicable theme. HXZ's VW replication of same-calendar-month seasonality (t 4.11) is the one
  piece of large-cap support. We can screen it cheaply in OSAP (`MomSeason`, published 2008) before building anything.

### Fear, greed, herding, lottery (rows 12, 16, 24–26)
- Lottery demand is the psychology effect with the cleanest long-only translation: the overpriced tail (top MAX
  decile) is identifiable from daily bars, and avoiding it needs no shorting. HXZ shows the large-cap version is weak
  (t 1.27) and confined to the top decile. The honest prior for "SPY minus lottery names" is a small positive gross
  edge with low tracking error and turnover.
- Market panic, capitulation and margin-call cascades belong to the parallel dip-buying research.

## What this means for the bot

- **No psychology effect earns grade A for a long-only large-cap strategy.** Most are dead for us by size, costs, data
  or because we already tested them.
- **The usable form is avoidance inside a benchmark-like portfolio.** Gains are capped by the avoided names' weight;
  in a cap-weighted top-500 the most lottery-like decile is a small share of weight, so even a −4 to −5 pp/yr relative
  return on it adds only ≈ 0.1–0.5 pp/yr. With Sharpe SE ≈ 0.38 over 7 years, that can't reach t ≥ 2 in DEV; it would
  run as an exploration/learning test.
- **Slot links:** slot2 (STMOM, attention-via-turnover) is the closest existing psychology bet and failed DEV; slot3
  (quality_core) and slot6 (smallmid) could take an H2-style lottery exclusion as an overlay — slot6 is where the
  literature says the effect is larger (smaller stocks, more retail), so H2 pre-registers it there as a second universe.

## Result of H2 lottery-veto (2026-11-14, DEV, pre-registered; ❌ FAIL)

[results](../results/lottery-veto.md): top-500 MAX5 veto −0.03%/yr vs the unvetoed cap-weighted top 500 (t −0.04); salience variant −0.13%/yr; ranks 501–2000 +1.9%/yr vs its cap-weighted universe (t 1.0, IC t 2.2) but Sharpe 0.551 < SPY 0.615. Family SPA p 0.32. Consistent with "psychology mispricing lives in small names".

## Sources

Primary sources read this pass (full text unless marked abstract):
[Cosemans-Frehen 2017 WP](https://www.cfr-cologne.de/download/kolloquium/2017/CosemansFrehen.pdf) ·
[Cosemans-Frehen JFE 2021 record](https://econpapers.repec.org/RePEc:eee:jfinec:v:140:y:2021:i:2:p:460-483) ·
[Cakici-Zaremba JFE 2022 (abstract)](https://ideas.repec.org/a/eee/jfinec/v146y2022i2p689-725.html) ·
[Hirshleifer-Jiang-Meng NBER w24676](https://www.nber.org/papers/w24676) ·
[HJM JFE 2020 record](https://econpapers.repec.org/RePEc:eee:jfinec:v:137:y:2020:i:1:p:272-295) ·
[Stambaugh-Yu-Yuan NBER w16898](https://www.nber.org/papers/w16898) ·
[SYY JFE 2012 record](https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:288-302) ·
[Frazzini JF 2006](https://pages.stern.nyu.edu/~afrazzin/pdf/The%20Disposition%20Effect%20and%20Underreaction%20to%20news%20-%20Frazzini.pdf) ·
[Hou-Xue-Zhang RFS 2020](https://global-q.org/uploads/1/2/2/6/122679606/houxuezhang2020rfs.pdf) ·
[Ritter, IPO long-run statistics (2026-10-05)](https://site.warrington.ufl.edu/ritter/files/IPOs-long-run-returns-on-IPOs.pdf) ·
[Ritter IPO data page](https://site.warrington.ufl.edu/ritter/ipo-data/) ·
[Goyal-Welch-Zafirov variable table (Welch site)](https://www.ivo-welch.org/home/card-eqpredict.html) ·
[Grinblatt-Han NBER w8734 (abstract)](https://nber.org/papers/w8734)

Abstract or journal record only (via search results):
[Birru RFS 2015](https://ideas.repec.org/a/oup/rfinst/v28y2015i7p1849-1873..html) ·
[An RFS 2016](https://econpapers.repec.org/RePEc:oup:rfinst:v:29:y:2016:i:3:p:823-861.) ·
[Li-Yu JFE 2012](https://econpapers.repec.org/RePEc:eee:jfinec:v:104:y:2012:i:2:p:401-419) ·
[GWZ RFS 2024](https://ideas.repec.org/a/oup/rfinst/v37y2024i11p3490-3557..html) ·
[Greenwood-Shleifer (NBER w18686)](https://nber.org/system/files/working_papers/w18686/w18686.pdf) ·
[Bhattacharya-Holden-Jacobsen MS 2012](https://ideas.repec.org/a/inm/ormnsc/v58y2012i2p413-431.html) ·
[Boyer-Mitton-Vorkink RFS 2010](https://ideas.repec.org/a/oup/rfinst/v23y2010i1p169-202.html) ·
[Bali-Cakici-Whitelaw JFE 2011](https://econpapers.repec.org/RePEc:eee:jfinec:v:99:y:2011:i:2:p:427-446) ·
[MAX and earnings days (EFMA 2017 PhD paper)](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2017-Athens/phd/harvey.pdf) ·
[Boehmer-Jones-Zhang-Zhang JF 2021](https://ideas.repec.org/a/bla/jfinan/v76y2021i5p2249-2305.html) ·
[Hirshleifer-Lim-Teoh JF 2009](https://ideas.repec.org/a/bla/jfinan/v64y2009i5p2289-2325.html) ·
[Hirshleifer-Shumway JF 2003](https://econpapers.repec.org/RePEc:bla:jfinan:v:58:y:2003:i:3:p:1009-1032) ·
[Goetzmann-Kim-Kumar-Wang RFS 2015](https://ideas.repec.org/a/oup/rfinst/v28y2015i1p73-111..html) ·
[Kelly-Meschke JBF 2010](https://econpapers.repec.org/RePEc:eee:jbfina:v:34:y:2010:i:6:p:1308-1326) ·
[DST rebuttal 2013 (PubMed)](https://pubmed.ncbi.nlm.nih.gov/23654029/) ·
[Edmans-García-Norli JF 2007](https://leeds-faculty.colorado.edu/garcia/paper91v32.pdf) ·
[Ko-Yang CFR 2024 (pre-holiday)](https://nowpublishers.com/article/Details/CFR-0111) ·
[Novy-Marx JFE 2014](https://mysimon.rochester.edu/novy-marx/research/PPiCToAPA.pdf)

Reused from existing topic files (not re-read): McLean-Pontiff, Chen-Velikov, Jensen-Kelly-Pedersen, Muravyev-Pearson-Pollet,
Barber et al. (Robinhood), Da-Engelberg-Gao, Kurov-Wolfe-Gilbert, DellaVigna-Pollet, Hartzmark-Solomon (links in those files).

## Testable hypotheses (ranked)

Ranked by (evidence × fit to long-only large caps × cost to run × non-overlap). All four are new families except where
noted; each must be pre-registered from `research/prereg/TEMPLATE.md`, every variant counted, DEV 2016-01-01 →
2022-12-31 only, ≥ 5 bps per side (spread costs below the top 500), excess-of-T-bill Sharpe vs SPY TR, SPA across the
family, Carver speed limit at 10 bps. Priors are honest: all four probably fail.

**H1 — `psy-osap`: post-publication screen of the psychology family on OSAP (gross, pre-DEV; family `psy_osap`).**
- *Hypothesis:* for the pre-specified psychology predictors, the overpriced quintile underperforms the market after
  publication, in liquid stocks, and/or the favoured quintile beats it.
- *Signals (fixed list of 9; no additions after seeing data):* MaxRet, ReturnSkew, IdioVol3F (lottery/skewness),
  LRreversal, MRreversal (overreaction), CompEquIss, AgeIPO (issuance overoptimism), MomSeason (mood seasonality),
  STreversal (salience/attention proxy). High52 is the known-FAIL control (already logged; rerun as `kind="rerun"`).
- *Data:* OSAP release 2026.10 cached in `data/cache/osap/` — `PredictorAltPorts_LiqScreen_ME_gt_NYSE20pct` deciles
  (primary) and `QuintilesVW` (secondary); French Mkt-RF + RF. Window: post-publication months from the January after
  each paper's year through 2015-12; clipped at 2022-12 on load (holdout untouched); DEV months not used for the verdict.
- *Metrics:* (a) avoid-leg: market minus the most-overpriced decile, annualized, t; (b) long leg minus market, as in round 1.
- *Pass (per signal):* avoid-leg ≥ +2 %/yr with t ≥ 1.5 **and** ≥ 60 post-publication months. Only passing signals
  may enter H2's family; failing ones are marked dead.
- *Why worth it:* costs nothing to run, no DEV contamination, and tells us which (if any) psychology effects survived
  publication in liquid stocks before we spend a DEV trial. Gross by construction, so a PASS is B at best.

**H2 — `lottery-veto`: SPY-like portfolio minus lottery stocks (family `lottery_avoid`).**
- *Hypothesis:* a cap-weighted top-500 portfolio that excludes the most lottery-like names beats the same portfolio
  with them (and SPY) on excess Sharpe, net of costs.
- *Signal:* MAX5 = mean of the 5 highest daily close-to-close returns over the last 21 sessions (Bali-Cakici-Whitelaw's
  robust variant), from Alpaca split/dividend-adjusted daily bars, computed at the month's last close.
- *Rule:* at each month-end, rank the point-in-time top-500 (v2 survivorship-complete universe) by MAX5; drop the top
  decile; hold the remaining names cap-weighted (weights from price × XBRL shares outstanding, as in our universe code);
  trade at the next open; buffer: a dropped name returns only when it falls below the 80th percentile.
- *Benchmarks:* the same cap-weighted top-500 with no exclusion (isolates the veto), and SPY TR.
- *Pre-registered variants (counted in the family, 3 total):* (i) base; (ii) ST salience measure instead of MAX5;
  (iii) universe ranks 501–2000 (slot6 smallmid style, spread costs), where the literature says the effect is larger.
  An optional sentiment gate (veto only after a high-sentiment proxy, per SYY) would be a fourth counted variant;
  not recommended (no PIT sentiment index; Novy-Marx 2014).
- *Why it might survive costs:* turnover is only the exclusion list's churn (a small slice of weight per month), no
  shorting or borrow fees (the MPP 2025 objection doesn't apply), and it targets the one decile where HXZ's
  value-weighted replication still shows a gap (0.60 vs ≈ 1.0 %/month). *Prior:* small positive gross edge
  (≈ 0.1–0.5 pp/yr), not detectable at t ≥ 2 in 7 years; run as exploration. If H1 marks MaxRet and ReturnSkew dead,
  lower the prior further but still runnable (DEV is genuinely post-sample for this rule).

**H3 — `vcgo`: V-shaped capital-gains overhang, long-only (family `disposition`).**
- *Hypothesis:* within the top-500, stocks whose holders sit on large unrealized gains *or* large unrealized losses
  (An 2016) earn more over the next month than the rest, enough for an EW top-quintile portfolio to beat SPY net.
- *Signal:* reference price R_t = turnover-weighted average of past prices over 260 sessions (Grinblatt-Han:
  R_t = Σ_n V_{t−n} Π_{k<n}(1 − V_{t−n+k}) · P_{t−n}, normalized; V = daily volume ÷ shares outstanding, from Alpaca bars +
  XBRL `dei:EntityCommonStockSharesOutstanding` as in `strategies/round2.py`). Gain = (P − R)/P. Score =
  |Gain| split into GAIN⁺ and GAIN⁻ per An; base variant = rank of GAIN⁺ + rank of −GAIN⁻. Secondary variant: plain CGO
  (Grinblatt-Han). Signals start 2017 (needs 260 sessions); count both variants.
- *Rule:* monthly, EW top quintile, next-open entry, 5 bps per side, buffer band (keep while in top 40%).
- *Data:* Alpaca daily bars and volume (2016+), SEC XBRL shares outstanding (filing-date keyed).
- *Why it might survive:* the mechanism (forced selling pressure by disposition-prone holders) is in principle
  size-agnostic; monthly turnover with a buffer is moderate. *Against:* no post-publication or large-cap test found,
  CGO overlaps momentum and the 52-week high (both failed for us), and Birru shows disposition doesn't drive momentum.
  Prior: probably fails; IC lag-1 bar t ≥ 2 first, portfolio second.

**H4 — `overhang-pead`: Frazzini's disposition-amplified drift, long-only (family `eap_8k`/PEAD; counts against the
existing PEAD family, not a new one).**
- *Hypothesis:* after a positive earnings surprise, top-500 stocks whose holders sit on large gains (top CGO tercile)
  drift more over the next 60 sessions than other positive-surprise stocks, net of 10 bps.
- *Signal:* SUE from our existing 8-K/XBRL pipeline (top quintile) × CGO (from H3) top tercile; entry next open after the
  8-K acceptance, hold 60 sessions, EW.
- *Data:* the EPEAD8K event harness + H3's CGO.
- *Why it might survive:* Frazzini reports the overhang-conditioned spread survives his trading-cost estimates in every
  size quintile [B]. *Against:* base PEAD already failed in our top-500 (EPEAD8K SUE Q5 CAR +0.79 %, t ≈ 1, verdict not promising);
  slicing a failed family is a fork, so it must be logged in the PEAD family with the family's N. Rank last; run only if
  H3's CGO is built anyway.

*Already queued, not duplicated:* `dividend-month` (Hartzmark-Solomon's dividend-month premium, a "free dividends" /
attention effect). *Considered and not proposed:* mood-beta seasonality (only via H1's MomSeason), salience as a buy
signal, 52-week-high variants, sentiment-timed exposure, retail order-flow, weather/DST/SAD/sports/holiday rules.
