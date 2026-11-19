# Results: stock-level exploration (SM-1, Freakonomics, CEF/merger/macro, 13F/Wikipedia, FR-X4)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** SM-1 C+ vs IWM, C vs SPY; the rest FAIL
> **Related slots:** slot6 SM-1
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → SM-1, Freakonomics round 1, X-CEF/X-MA/X-MM, X13F/XWIKI, FR-X4.

### SM-1 small/mid-cap composite (ranks 501–2000, spread costs), EXPLORATION, run once 2026-10-31: ❌ FAIL (IC t 1.99 vs bar 2.0; beats IWM, not SPY)

*✎ 2026-11-01 P9 data-fix rerun (`kind="rerun"`, identical spec on the `dq1` panels): Sharpe 0.6333 → 0.6331, IC
t_NW 1.991 → **1.978** (further from the 2.0 bar), bars 1, 2 and 4 still pass. **Verdict unchanged: FAIL.** SM-1
never held BHVN or UHAL on their fake days. Grade unchanged (C vs SPY) → [data_fixes_2026-11](../results/data_fixes_2026-11.md).*

Question: do the anomalies that failed in large caps (A1–A3, X3, the E-13D universe set) work in
small/mid caps once realistic costs are charged? Pre-registration: `research/prereg/explore_smallmid.md`
(commit 894f81b, before any result). Code: `backtest/costs.py`, `strategies/smallmid.py`,
`scripts/explore_smallmid.py` (universe → inputs → run). Results: `~/alpha-bot/data/cache/explore/smallmid/`
(`results.pkl`, `runs.pkl`, `ew_benchmark.pkl`). **Registry: 2 rows** (`exploration` 1× costs, `stress` 2× costs),
plus 1 post-hoc `exploration_informal` benchmark row (below). N is now 227.

**Universe (survivorship-improved v2, top-2000 build `universe_top2000v2_2000_2026-10-30.pkl`):** 14,196
candidates (1,197 EDGAR dead tickers), 12,221 instruments with bars, **4,369 names ever in the top 2000**
(4,386 instruments after adjustment splits), of which 1,472 no longer trade. Eligible = dollar-volume rank
501–2000 at the latest month-end, about 1,498 names a month from 2016-03-31. Share of each year's eligible set
that stopped trading **inside DEV**: 2016 27%, 2017 23%, 2018 19%, 2019 14%, 2020 10%, 2021 6%, 2022 2% (by
2026: 36% → 17%). Build ~10 min (3,118 adjusted downloads); the inputs ~35 min (2,850 new companyfacts CIKs).
Signal coverage of eligible names: GP 50%, accruals 65%, issuance 68% (0% in 2016: the split check needs 12 months
of bars, which start 2016-01), insider and 13D 97% (CIK mapped; ~228 names a month with ≥ 1 opportunistic buyer,
~8.5 with an activist 13D in the last 60 days), momentum from 2017.

**Portfolio results, 2016-04-01 → 2022-12-30 (same dates for all rows; Sharpe in excess of DTB3 T-bills):**

| | Excess Sharpe | Sharpe rf=0 | CAGR | Vol | Max DD | Turnover/yr | Avg cost/side | Cost drag/yr |
|---|---|---|---|---|---|---|---|---|
| **SM-1, modeled costs** | **0.588** | 0.633 | 13.6% | 25.2% | −46.7% | 4.06 | 37.1 bps | 1.50% |
| SM-1, 2× costs | 0.529 | 0.574 | 11.9% | 25.2% | −46.8% | 4.06 | 73.9 bps | 3.00% |
| IWM (Yahoo TR, 5 bps) | 0.416 | 0.464 | 8.5% | 23.8% | −41.1% | | | |
| SPY (TR-patched, 5 bps) | **0.625** | 0.686 | 11.7% | 18.7% | −33.8% | | | |
| *Post-hoc: EW all eligible 501–2000, same costs* | 0.387 | 0.435 | 7.7% | | −43.2% | 1.69 | 40.7 bps | |

Per year (SM-1 1× / IWM / SPY): 2016 (from Apr) +16.0 / +24.5 / +11.1; 2017 +19.9 / +14.6 / +21.7; 2018 +4.4 /
−11.1 / −4.5; 2019 +21.6 / +25.4 / +31.1; 2020 +19.6 / +20.0 / +18.5; 2021 +29.8 / +14.5 / +28.6; 2022 −13.8 /
−20.5 / −18.2. Excess over IWM +4.9%/yr, tracking error 7.7%, daily correlation 0.95.

**Composite IC (lag 1, next-open entry, eligible names): mean +0.0177, t 2.03, t_NW(3) 1.99**, hit 54%, 80
months; by year 2016 −0.008, 2017 +0.018, 2018 +0.012, 2019 −0.001, 2020 −0.003, 2021 +0.053, 2022 +0.053.
Individual signals (descriptive): **net issuance +0.036 (t_NW 2.07, 70 months)**, GP +0.010 (0.89), momentum
12-1 +0.010 (0.60), insider opportunistic +0.001 (0.17), activist 13D flag +0.001 (0.25), accruals −0.001 (−0.14).

**Pre-registered bars:**
1. Excess Sharpe > IWM's at modeled costs: 0.588 > 0.416 ✅
2. Same at 2× costs: 0.529 > 0.416 ✅
3. Composite IC t_NW(3) ≥ 2.0: **1.99 ❌** (by 0.01; the naive t is 2.03)
4. Speed limit, excess vs IWM, at the realized 37.1 bps: cost 0.194 vs limit 0.207 (pre-cost excess SR 0.83) ✅;
   at the house 10 bps: 0.052 ✅

**Verdict: FAIL** under the frozen rule (one bar missed, narrowly). No variants on DEV.

Report-only: PSR of daily excess vs IWM 0.948, vs SPY 0.73; SPA_c p = 0.050 vs IWM, 0.27 vs SPY (single
config); DSR with N = 226 ≈ 0.001. **Capacity:** positions are $1k / $10k; at $100k the median trade is 0.003% of
the name's 60-day median dollar volume (95th pct 0.018%), at $1M 0.032% (95th pct 0.18%, 0.06% of trades > 1%).
Capacity is not the constraint at our size. **Costs:** modeled cost on held names at decisions has a median of
28.9 bps per side vs a Corwin-Schultz half-spread median of 18.4 bps (90th pct 55.8 bps), so the model is about
1.6× CS at the median: conservative for typical names, not for the tail. **Survivorship in holdings:** 26% of
held (month, name) pairs are names that no longer trade today; 27 holdings delisted inside DEV, 23 of them EDGAR
mergers (takeover exits at the last close), 2 renames, 2 unclassified; **only 1 haircut hit** (WLL 2022, wrongly:
the post-reorganization Whiting merged into Chord, but the `KNOWN_BANKRUPTCIES` rule fires; ~−0.3% one-off,
conservative). Across all DEV delistings in the build: 879, 81 haircut, 46 EDGAR bankruptcies, and the EDGAR merger
evidence lifted the < $5 price rule 17 times.

**Post-hoc benchmark (added after seeing the result; not in the prereg, not a bar; logged as
`exploration_informal`):** equal weight in all ~1,500 eligible names with the same costs and haircut earns excess
Sharpe 0.387, *below* IWM. So SM-1's beat of IWM isn't the equal-weight/size tilt: versus EW it adds +5.7%/yr (PSR
of the daily difference 0.97). Part of that is the ≥ 3-signal requirement, which drops names without filings
history (recent IPOs/SPACs, which did badly in 2021–22). It is a point-in-time filter, not look-ahead, but it is not
the "signal" the IC measures.

**What it means:**
- Small/mid caps are where these signals look *better* than in large caps (A1 excess Sharpe vs SPY was negative;
  here SM-1 beats its own-size benchmark by 0.17 excess Sharpe after conservative costs, and 2× costs barely dent
  it). But **the bot's goal is SPY**, and SM-1's excess Sharpe (0.588) is still below SPY's (0.625), with a −47%
  drawdown. Over 2016–2022 small caps as a class lagged large caps, so even a good small-cap selector trails SPY.
- The cross-sectional evidence is thin: only **net issuance** has a t ≈ 2 IC on its own. Insider buying and the
  13D flag, the two "small-cap-only" stories from E-13D and X3, carry no monthly cross-sectional IC here (≈ 0.001).
  The 13D drift (t 2.6, ~400 events/yr across all sizes) is too sparse for a 1,500-name monthly rank: ~8 flagged
  names a month.
- Costs were not the killer: realized 37 bps per side × 4× turnover = 1.5%/yr drag; doubling it costs 0.06 Sharpe.
  The Chen-Velikov warning bites less here because ranks 501–2000 by dollar volume aren't microcaps.
- Honest follow-up (new hypothesis, new pre-registration, can't use DEV as evidence): a net-issuance-led
  small/mid sleeve, tested on pre-2016 data (CRSP-like small-cap data we don't have; OSAP/French small-cap issuance
  portfolios are the cheap check) or forward on paper. Not as a SPY replacement: as a diversifier, it would need to
  beat SPY on a blended basis.

**Limitations:** the IC drops names that stop trading before the next open (mild optimism). GP coverage is 50%
(financials and missing revenue/COGS tags). SIC is today's. Issuance is absent in 2016 and momentum until 2017, so
2016 ranks rest on 3–4 signals. 310 instruments have no CIK (no fundamental/insider/13D signals; they can't reach
3 signals before momentum exists). The cost model ignores market impact beyond what k = 0.10 absorbs; at $1M the
trades are tiny, so that's fine. IWM is Yahoo total-return bars aligned to the Alpaca calendar. Sharpe SE over 6.75
years ≈ 0.38, so 0.588 vs 0.625 vs 0.416 are all within noise of each other; PSR vs IWM 0.95 is the strongest
number here.

### Freakonomics round 1 (X1 text peers, X2 hype veto, X3 opportunistic insiders), EXPLORATION, run once 2026-10-31: ❌ all three FAIL

Pre-registration: `research/prereg/explore_freakonomics_r1.md` (commit 62e64cd, before any return
was computed; it includes the frozen 44-phrase lexicon and its SHA-256). Code:
`data/text_peers.py`, `data/hype_text.py`, `strategies/freakonomics.py`, and Item 1 extraction in
`data/filing_text.py` (TEXT_VERSION 6). Runner: `scripts/explore_freakonomics_r1.py`. Results
pickles: `~/alpha-bot/data/cache/explore/freak_r1/x{1,2,3}_results.pkl`. Universe: v2 point-in-time
top 500, DEV 2016–2022, delisting haircut as A1, next-open entry, 5 bps base cost. **Registry: 14
trials + 3 reruns, as pre-registered (N = 170 now).** IC t-stats are Newey-West with 3 lags.

**Data built (no returns):** Item 1 is natively extracted in **95.6%** of 7,596 10-Ks (7,227 by item
header, 33 by heading, 336 fallbacks). The 1A/7 spans are unchanged by the re-extraction, which
ran locally from the cached text with no downloads. **X1 peers:** 7,254 focal 10-Ks have
cross-SIC-2 peers (72,491 rows, mean cosine 0.23). Spot checks look sensible: TSLA → RUN, FSLR,
ENPH; UNH → CVS, HCA; NFLX → VIAB, TWX, CMCSA. **X2:** buzzword Δ for 6,661 filings, R&D + capex
growth for 6,469, both for 5,727. The median buzz density rose every year, from 1.6 (2013) to
4.1 (2022) matches per 10k words. About 19 names are flagged each month, 2.7 of them among A1's
holdings. **X3:** 311,961 non-plan open-market buys from 2012–2022 Form 4s. Only **5.1% are
routine**, so the opportunistic set is almost the whole set.

**Monthly cross-sectional Spearman IC (1-month, next open):**

| Signal | Mean IC | t (naive) | t (NW 3) | Hit | Months | Bar |
|---|---|---|---|---|---|---|
| **X1** peer − own past-month return | **+0.0251** | +1.61 | **+1.96** | 55.0% | 80 | t_NW ≥ 2 → ❌ (just short) |
| X1 component: peer return alone | +0.0043 | +0.34 | +0.31 | 47.5% | 80 | descriptive |
| X1 component: −own return (reversal) | +0.0227 | +1.19 | +1.32 | 52.5% | 80 | descriptive |
| **X3** opportunistic buyers (90 d) | **−0.0000** | −0.00 | **−0.00** | 56.2% | 80 | t_NW ≥ 2 and > all-trades → ❌ |
| X3 comparator: all non-plan buyers (90 d) | −0.0009 | −0.11 | −0.14 | 56.2% | 80 | — |

X1 by year: 2016 +0.076, 2017 +0.006, 2018 +0.047, 2019 +0.067, 2020 +0.000, 2021 −0.020,
2022 +0.007. X3's difference from the all-trades score is +0.0009 (t_NW 1.63). Removing 5%
routine trades barely changes a signal that is itself ≈ 0.

**X2 (a): calendar-time flagged − unflagged monthly return** (bar: < 0 with t_NW ≤ −2). **+1.05%/month,
t_NW +0.96**, the **wrong sign** (12-month CAR +12.6%). Flagged +2.18%/month vs others +1.14%. Almost
all of it is 2020 (+6.5%/month, the work-from-home and tech rally). The other years are −0.8% to
+1.0%. The descriptive event-level 12-month market-adjusted CAR is flagged −2.6% (n = 111) vs
others −1.5% (n = 2,214). The calendar-time spread is dominated by a few hype names that ran in
2020. **❌ FAIL.**

**Portfolios vs SPY (same window):**

| Strategy | Costs | Sharpe | CAGR | Max DD | Turnover/yr | SPY Sharpe / CAGR | PSR(excess) | Speed limit (excess, 10 bps) |
|---|---|---|---|---|---|---|---|---|
| X1 top quintile, quintile buffer | 5 bps | 0.505 | 10.1% | −42.3% | 15.0 | 0.686 / 11.7% | **0.503** | ❌ cost 0.119 vs limit 0.015 |
| | 10 / 20 bps | 0.475 / 0.416 | 9.3% / 7.6% | −42.5% / −43.1% | | | | |
| X3 opp. cluster buys, 3 m, rest SPY | 5 bps | 0.557 | 11.8% | −50.0% | 8.7 | 0.724 / 12.5% | **0.576** | ❌ cost 0.057 vs limit 0.025 |
| | 10 / 20 bps | 0.540 / 0.507 | 11.3% / 10.3% | −50.0% / −50.1% | | | | |
| X2 A1 + hype veto | 5 bps | 0.603 | 11.5% | −39.7% | 2.1 | 0.686 / 11.7% | 0.566 | ❌ cost 0.024 vs limit 0.019 |
| A1 on v2 (rerun, identical to R4-1) | 5 bps | 0.597 | 11.4% | −38.8% | 2.0 | 0.686 / 11.7% | — | — |

**X2 (b): veto vs A1** (bar: ΔSharpe ≥ 0.05 at 10 bps and PSR(diff) ≥ 0.80). **ΔSharpe +0.005, PSR(diff)
0.56** at 10 bps (+0.007 / 0.58 at 5 bps; +0.003 / 0.54 at 20 bps). Daily correlation with A1 is
0.996. **❌ FAIL.** The A1 comparator reproduced R4-1's numbers exactly (0.597 / 0.593 / 0.585), which
confirms identical data.

Per year at 5 bps, strategy − SPY excess: **X1** +9.3 / −5.5 / −1.0 / +10.5 / +10.3 / −11.1 /
−14.4 pts (2016…2022). **X3** +4.5 / +1.9 / −3.8 / +2.9 / −0.3 / −2.7 / −4.3. **X2** −4.3 / +4.5 /
+9.3 / +2.0 / +3.9 / −7.1 / −7.2. Reported, not bars: DSR (N = 170) ≈ 0 for all three; Harvey-Liu
BHY excess Sharpe 0; SPA vs SPY p = 0.52 (X1), 0.44 (X2), 0.43 (X3). Absolute-basis speed limits
pass for all three.

**Verdicts and lessons:**
- **X1 ❌.** The 1-month IC looks close to the bar (t_NW 1.96), but **the peer term contributes
  nothing** (IC +0.004). The IC is the firm's own 1-month reversal, a known and already-tested
  effect (R2-1 STMOM). The hidden-peer lead-lag, which is the actual hypothesis, isn't there in
  large caps after 2016. At 15× turnover the portfolio's excess Sharpe is 0.003, and the excess
  speed limit fails by 8×.
- **X2 ❌, wrong sign.** In 2016–2022, firms that ramped up AI/cloud/"innovation" language without
  spending more *outperformed*, mostly in 2020. In this window, hype talk was momentum, not a tell.
  As a veto it changes about 3 of A1's 50 names and is a coin flip (PSR 0.56).
- **X3 ❌.** In the top 500, insider buying has no 1-month cross-sectional IC at all (all-trades
  −0.001, opportunistic −0.000). Routine buys are only 5% of the set, so the CMP filter can't
  matter here. The cluster-buy book roughly tracks SPY with
  a −50% COVID drawdown (likely because insiders buy after large price falls, so the book loads on falling names).
- None of the three is a candidate. **Not to be re-run as variants on DEV** (other peer counts,
  lexicons, cuts, or the peer term alone): DEV has now seen these returns. Honest follow-ups would
  be a fresh pre-registration on a different universe (small caps, where all three papers find
  their effects) with PRE_DEV data. We don't have that text or price data yet.
- Limitations: SIC codes are today's, not point-in-time. The IDF corpus is our universe's filings so
  far (public text, so no leak). Peer candidates are limited to firms that were ever in our top
  500, not the full TNIC universe. The ICs drop names that stop trading before the next open. Capex
  must be tagged in the 10-K's own XBRL, which leaves out some financials. The routine flag uses
  `trans_date`; trades are keyed by filing date. Sharpe uses rf = 0.

### Exploration X-CEF / X-MA / X-MM: CEF discounts, cash merger arb, B1 macro modifier (2026-10-31)

**EXPLORATION track, nothing deployable.** Pre-registration `research/prereg/explore_cef_merger_macro.md`
(committed before any run; one dated data-cleaning amendment for X-MA, made before its backtest).
Runner `scripts/explore_cef_merger_macro.py`; code `data/{cef,merger_deals,macro_predictors,edgar_search,xlsx}.py`,
`strategies/explore_special.py`. **19 registry trials** (X-MM 10, X-MA 9, X-CEF 0) + 1 `rerun` row
(X-MM base DEV, after a crash in the summary code had already logged it); registry N = 148 after.
5 bps base cost. DEV only for X-CEF and X-MA (Alpaca bars start 2016); X-MM also on PRE_DEV.
Data sources and terms: [Unconventional edges → data sources](alt-data-behavioral.md#unconventional-and-alternative-data-edges-exploration-scouting).

**X-CEF (CEF discount-z rotation): ⛔ STOPPED at the pre-registered data gate, no backtest run.**
- CEF list from SEC data (N-CSR filers ∩ Form 3/4/5 ticker history, Alpaca bars): 625 listings,
  435 non-muni; ≈ 150 eligible funds per month (ADV > $1M).
- Daily NAV: Yahoo `X{T}X` found for 276 of 632 tickers. **Coverage of eligible DEV fund-months:
  68.5% (gate: ≥ 90%)**, and **0% for the 31 eligible funds that died during DEV** (Yahoo deletes
  dead funds; the `X{T}X` convention also misses live ones, e.g. ADX = `XADEX`).
- Finding: **there is no free, point-in-time-complete daily CEF NAV history.** SEC N-PORT lacks NAV
  per share and is quarterly-public with a 60-day lag from late 2019; CEFConnect blocks automation.
  A survivor-only NAV panel would bias exactly this signal (funds that die often had persistent wide
  discounts or got open-ended at NAV). Revisit only with a paid point-in-time CEF dataset (needs Jeff:
  spending money) or by archiving daily NAVs ourselves from now on.

**X-MA (cash merger arbitrage vs BIL, DEV 2016-01-04 → 2022-12-30): ❌ FAIL (PSR 0.73 < 0.80).**
- Deals: EDGAR FTS 2015-06 → 2022-12, 4,315 filings → 2,865 parsed all-cash prices → **353 deals**
  (> $500M, median $2.0B; 34 targets still trading at the end, i.e. broken/pending deals are in).
  Parse accuracy (hand check vs filing text and known terms): 1st random sample 20/22 correct
  prices before fixes, 2nd random sample 22/22 after; acquirer/mixed-deal leaks fixed by rules or
  `HAND_EXCLUDE` (amendment in the prereg).

| Run | CAGR | Sharpe | Vol | Max DD | Excess vs BIL /yr | PSR(excess vs BIL) | Turnover/yr | Avg in deals |
|---|---|---|---|---|---|---|---|---|
| **base** (T-bill + 2%, cap 15%, 120 d) | 1.30% | 0.74 | 1.8% | −3.0% | +0.41% | **0.73** | 16.3× | 43% (4.4 deals) |
| premium 1.5% / 2.5% | 1.47% / 1.31% | 0.82 / 0.76 | | −2.8% / −2.8% | +0.57% / +0.42% | 0.80 / 0.74 | 16.9× / 15.4× | |
| cap 11.25% / 18.75% | 1.15% / 1.32% | 0.73 / 0.67 | | −2.8% / −3.8% | +0.25% / +0.42% | 0.67 / 0.72 | | |
| horizon 90 d / 150 d | 1.25% / 0.89% | 0.75 / 0.45 | | −2.6% / −4.0% | +0.36% / 0.00% | 0.72 / 0.51 | | |
| base @10 bps / @20 bps | 0.48% / −1.14% | 0.28 / −0.62 | | −5.0% / −9.8% | −0.40% / −2.01% | 0.28 / 0.00 | | |
| BIL / SPY | 0.89% / 11.6% | — / 0.68 | 0.25% / 18.7% | −0.2% / −33.8% | | | | |

- Per year (strategy vs BIL): 2016 +3.5% vs 0.1%, 2017 +2.3/0.7, 2018 +3.2/1.8, 2019 +2.3/2.0,
  **2020 −1.8/0.4**, 2021 +0.8/−0.1, **2022 −1.0/1.4**. Beta to SPY 0.03.
- **Crashes:** 2018-Q4 **+1.5%** (BIL +0.5%, SPY −13.4%); 2020-02-19 → 03-31 **−1.7%** (BIL +0.2%,
  SPY −23.1%): the short-put payoff shows up, but small at ~43% average deal exposure. Both pass the
  −5% crash bar and max DD passes −10%; the PSR bar fails, 1 of 6 neighbors reaches 0.80.
- Why it fails: **turnover 16×/yr** (weekly in/out of the band, with re-entries) eats most of the
  spread: +0.4%/yr excess at 5 bps, negative at 10 bps. Carver's speed limit fails badly
  (≈ 1.6%/yr cost at 10 bps against 1.8% vol). A buy-and-hold-to-close variant (enter once, exit only
  on close/break) would trade far less: that is a **new hypothesis** for a future pre-registration,
  not a re-tune of this one. As a cash substitute today it is not better than BIL after realistic costs.
- ✎ 2026-11-18 follow-up **X-MA-H** (hold each deal to close / 8-K 1.02 break / 365-day stop, own prereg): ❌ FAIL,
  0.37%/yr vs BIL, max DD −13% (ROG, AKRX, PACB breaks), turnover 9.9×: holding removes the band's implicit stop-loss
  → [merger_arb_hold](../results/merger_arb_hold.md). Merger arb closed as a T-bill substitute on this deal list.

**X-MM (B1 × 0.5 when ≥ 3 of 5 point-in-time GWZ/VRP signals are bearish): ✅ PASS (exploration bar),
but weak and not deployable.**
- Signals: recomputed `tchi` (8 MA/MOM rules), Cochrane `i/k` (+3-month lag), `gpce` (end-Mar
  next year), `accrul` (end-Jun next year), VRP = VIX² − 22d RV; bearish vs the median of values
  released so far. Short interest dropped (only a full-sample-detrended series exists). Bearish
  share 1993–2022: tchi 22%, i/k 51%, gpce 36%, accrul 61%, VRP 50%; **≥ 3 bearish (halved) 40% of
  PRE_DEV months, 36% of DEV months.**

| Window | B1 Sharpe / CAGR / Max DD | **Modified (base)** | thr 2 | thr 4 | scale 0.375 | scale 0.625 |
|---|---|---|---|---|---|---|
| PRE_DEV 1993-03 → 2015 | 0.63 / 8.0% / −44.9% | **0.79 / 8.8% / −30.3%** | 0.82 / 7.5% / −20.1% | 0.74 / 9.1% / −35.1% | 0.85 / 9.2% / −26.2% | 0.76 / 8.7% / −30.6% |
| DEV 2016 → 2022 | 0.80 / 10.2% / −19.9% | **0.82 / 9.2% / −19.9%** | 0.93 / 7.9% / −10.6% | 0.79 / 9.7% / −19.9% | 0.81 / 8.8% / −19.9% | 0.82 / 9.5% / −19.9% |

- SPY: PRE_DEV 0.55 / 8.9% / −55.2%; DEV 0.73 / 12.6% / −33.8%. Turnover 3.1×/yr (PRE_DEV) and
  4.1× (DEV) vs B1 2.5× / 2.7×.
- Bar: base Sharpe > B1 in both windows ✓, max DD no worse in both ✓ (DEV: same 2020 trough, equal to
  1e-16; the verdict code needed a 1e-9 float tolerance, documented in the runner), 3 of 4 neighbors
  ≥ B1 in both ✓ (thr 4 misses on DEV, 0.79 vs 0.80).
- **Read it skeptically:** (1) almost all of the gain is PRE_DEV (2000–02 and 2008); on DEV the
  modifier *costs* 1.0%/yr CAGR and PSR(modified − B1) is only 0.23. (2) **The signals were chosen
  because GWZ found them to survive through 2021**, so PRE_DEV and DEV are not out-of-sample for the
  *choice* of signals (look-ahead in selection), and macro values are final vintage. (3) Accruals'
  OOS gain is known to be concentrated in 2000–02. The only clean test is the holdout or live data;
  promoting it needs a separate CONFIRMATION pre-registration and should compete with B1 + gold /
  R3-2 for B1's holdout slot, not jump ahead.

### Alternative data: 13F best ideas (X13F) and Wikipedia attention (XWIKI) — EXPLORATION, DEV only, run 2026-11-01

Pre-registration `research/prereg/explore_13f_wiki.md` (committed before any data was looked at,
plus two data-cleaning amendments before results and one disclosed engine-plumbing amendment for
X13F-2). Code: `data/thirteenf.py`, `data/wikiviews.py`, `backtest/xsection.py`,
`scripts/explore_13f.py`, `scripts/explore_wiki.py`. **10 registry rows** (4 `exploration`,
4 `stress`, 2 IC rows with blank Sharpe); the registry in this branch has 134 rows. Costs 5 bps
(base) / 10 bps (stress). SPY buy-and-hold over the same window.

#### X13F — best ideas of concentrated small 13F managers

- **Coverage:** SEC 13F data sets 2013q2–2022q4 (filings ≤ 2022-12-31): 186k original holdings
  reports from 9.4k managers. Filter (13F total $20M–$2B, ≥ 8 consecutive quarters, no umbrella
  filers, ≥ 5 positions, top-10 ≥ 50%, mean 4-quarter weight turnover ≤ 0.25, unit check):
  **24,618 eligible filings from 2,532 managers.** Their best idea was most often an **ETF**
  (10.9k filings) — those filings are skipped, as registered. **9,036 filings (37%) from 1,144
  managers had an investable best idea** (price-verified US common stock/REIT, raw close ≥ $5).
  CUSIPs held by eligible managers: 17,758; **6,810 mapped and price-verified** (OpenFIGI +
  13F-implied price vs Alpaca raw close within 5%), covering 81% of holding rows. The portfolio
  held ~207 names on average (93% gross).
- **Results (2016-01-04 → 2022-12-30; SPY Sharpe 0.67, CAGR 11.4%, max DD −33.8%; GURU ETF
  Sharpe 0.41, CAGR 6.7%, max DD −38.5%):**

| Trial | Cost | Sharpe | CAGR | Max DD | Beta | Turnover/yr | PSR(excess) | Excess Sharpe | Years excess > 0 |
|---|---|---|---|---|---|---|---|---|---|
| X13F-1 best ideas (EW per manager) | 5 bps | 0.55 | 9.3% | −35.3% | 1.00 | 3.5× | 0.20 | −0.32 | 2/7 |
| X13F-1 | 10 bps | 0.55 | 9.1% | −35.4% | 1.00 | 3.5× | 0.18 | −0.35 | 2/7 |
| X13F-2 same managers' non-best holdings | 5 bps | 0.66 | 11.8% | −37.7% | 1.02 | 4.6× | 0.60 | +0.09 | 3/7 |
| X13F-2 | 10 bps | 0.65 | 11.5% | −37.7% | 1.02 | 4.6× | 0.56 | +0.05 | 3/7 |

  X13F-1 excess by year (5 bps): 2016 −3.1, 2017 −0.0, 2018 +1.4, 2019 −5.2, 2020 +1.5,
  2021 −8.7, 2022 −2.1 pp. X13F-2: +3.4, −0.3, −0.8, −1.8, +2.1, −3.1, +1.9 pp.
- **IC (best-idea count, monthly Spearman, top-500, 80 months):** mean **−0.001**, t = −0.16,
  46% of months positive; ~94 of 500 names had a count > 0 in a typical month. Per year:
  −0.003, +0.002, −0.003, +0.022, −0.021, +0.012, −0.020.
- **Verdict: ❌ does not graduate.** Best ideas *underperformed* both SPY (−2.1 pp/yr CAGR) and
  the same managers' other holdings (−2.5 pp/yr), the opposite of Cohen-Polk-Silli. After a
  45-day disclosure lag, conviction carries no information in 2016–2022, consistent with the
  "edge decayed" finding in our scouting notes. The best-idea basket also beat GURU, which itself
  lagged SPY badly, so 13F cloning is not a source of excess return here.
- **Limitations:** CUSIP mapping covers 38% of CUSIPs (81% of rows; the gaps are mostly
  delisted small caps, which could bias X13F against small best ideas); OpenFIGI security types
  are today's; amendments are ignored; holdings rows exist only for filers < $2.5B; instruments
  outside the top-500 use Alpaca adjusted bars without the universe's reconciliation; the ~7%
  average cash in X13F-1 comes from names whose bars ended before the next filing.

#### XWIKI — Wikipedia attention shock

- **Coverage:** 901 of the 1,000 instruments ever in the DEV top-500 mapped to an enwiki
  article (758 via Wikidata CIK P5531, 143 via the NYSE/Nasdaq ticker fallback); 886 distinct
  articles, ~12.7k titles incl. redirects (9.7k API requests in the final pass). A valid signal
  existed for 94% of monthly members on average (92% in 2016 → 97% in 2022).
- **Results (2016-04-01 → 2022-12-30, SPY B&H Sharpe 0.67, CAGR 11.4%, max DD −33.8%):**

| Trial | Cost | Sharpe | CAGR | Max DD | Beta | Turnover/yr | PSR(excess) | Excess Sharpe | Years excess > 0 |
|---|---|---|---|---|---|---|---|---|---|
| XWIKI-1 top quintile, 1 week | 5 bps | 0.52 | 9.1% | −37.6% | 1.06 | 45.7× | 0.31 | −0.19 | 2/7 |
| XWIKI-1 | 10 bps | 0.41 | 6.7% | −37.7% | 1.06 | 45.7× | 0.11 | −0.47 | 1/7 |
| XWIKI-2 bottom quintile, 4-week tranches | 5 bps | 0.35 | 5.6% | −40.7% | 1.17 | 12.4× | 0.14 | −0.42 | 1/7 |
| XWIKI-2 | 10 bps | 0.32 | 4.9% | −40.7% | 1.17 | 12.4× | 0.11 | −0.48 | 1/7 |

  XWIKI-1 excess by year (5 bps): 2016 +0.2, 2017 −3.5, 2018 −7.0, 2019 −5.5, 2020 +8.3,
  2021 −5.5, 2022 −1.5 pp. XWIKI-2: −1.4, −6.2, −3.6, −9.7, +2.1, −10.8, −8.9 pp.
  Context (plumbing check, not a trial): the equal-weight top-500 itself had Sharpe 0.62 and
  CAGR 10.9%, so part of the gap is equal- vs cap-weighting.
- **IC (monthly Spearman, 81 months):** mean **+0.015**, t = 1.53, 63% of months positive.
  Per year: 2016 −0.000, 2017 +0.024, 2018 −0.004, 2019 +0.002, 2020 +0.055, 2021 +0.006,
  2022 +0.021. Descriptive weekly Q5 − Q1 (close-to-close from the decision close):
  1 week **+14.2 bp** (t 1.86), 4 weeks +34.3 bp (t 1.29, non-overlapping).
- **Verdict: ❌ does not graduate.** The sign is continuation (high attention → slightly higher
  next-week/next-month return), not reversal, but the IC t of 1.5 is below 2, and the long-only
  leg only captures the top-vs-average part of the 14 bp/week spread (~half), which ~46×
  annual turnover (≈ 2.3–4.6%/yr, 4–9 bp/week at 5–10 bps) consumes, and the basket is
  equal-weighted and high-beta (1.06), which lagged cap-weighted SPY over 2016–2022. The 2020 IC
  (+0.055) carries most of the mean.
- **Limitations:** mapping is today's Wikidata (10% of instruments unmapped, typically
  mid-caps without a CIK statement); redirect lists are today's (old titles that were separate
  articles before a merge add some unrelated views); English Wikipedia only, `user` agent only.

**Overall:** neither free alternative-data source adds a detectable, investable edge on DEV.
Wikipedia attention has the only hint (IC +0.015, t 1.5, continuation sign), too weak and too
turnover-hungry for a long-only book. Not worth a confirmation pre-registration unless combined
with a slower attention measure (e.g. monthly abnormal views as one feature in a composite), and
that would be a new hypothesis.

### FR-X4 geographic lead-lag (exploration, DEV, run 2026-10-31): FAIL

**❌ FAIL on the pre-registered IC bar.** Pre-registration `research/prereg/explore_geo_leadlag.md`
(committed before any data was fetched; one dated pre-result amendment defining "US address" by EDGAR
state code). Code: `data/geo.py`, `strategies/explore_geo.py` (`geo_leadlag`, comparator
`ew_universe_v2`), runner `scripts/explore_geo_leadlag.py`; results pickle
`~/alpha-bot/data/cache/explore/geo_leadlag_results.pkl`. Run once; 6 registry rows; registry N = 162
by the DSR rule (182 rows).

- **Setup.** v2 top-500 for both focal stocks and the peer pool (no top-1000 build is cached, so
  fewer peers per metro: reduced power). HQ = business address in each 10-K's SEC header: 7,771
  10-Ks for 923 CIKs, 0 fetch errors; usable from acceptance + 1 day to the next 10-K (≤ 456 days).
  ZIP → CBSA: ZCTA 6,747, place 576, ZIP3 18, unmapped 430 (mostly foreign HQs: Ireland, Bermuda,
  Switzerland, UK, Canada, Israel; plus a few US addresses outside any CBSA or with a country code).
  SIC-2 from the same header (none missing). Signal at each month-end = equal-weight past-month
  return of ≥ 5 *firms* in the same CBSA with a different SIC-2 (share classes = one firm). 40 v2
  names were added to the CIK map from `data/delisted`; 23 of 1,030 DEV members have no CIK chain
  (foreign private issuers, FRC/SBNY).
- **Coverage.** 88.7% of month-end members have a CBSA and SIC-2; **60.6% have a signal** (by year
  58–65%); ~300 names per month in the IC (min 279). Top metros (covered stocks per month, mean
  peers): New York 57 (52), San Francisco 36 (26), San Jose 34 (25), Chicago 23 (21), Houston 21
  (16), Boston 19 (16), Dallas 14 (13), Seattle 13 (12), Washington DC 13 (11), Minneapolis 12 (10),
  Atlanta 10, Los Angeles 9, Philadelphia 8, Miami 6, Denver 6.
- **(a) IC (primary).** Lag-1 Spearman IC vs next-month return (open → open), 80 months
  2016-03 → 2022-11:

  | | mean IC | t | t NW(3) | hit rate |
  |---|---|---|---|---|
  | all | **+0.0172** | +1.62 | **+1.69** (bar 2.0) | 56% |
  | 2016 (10 mo) | −0.0316 | −1.09 | −1.46 | |
  | 2017 | −0.0052 | −0.17 | −0.18 | |
  | 2018 | +0.0386 | +1.22 | +1.36 | |
  | 2019 | +0.0008 | +0.04 | +0.05 | |
  | 2020 | +0.0392 | +1.45 | +2.01 | |
  | 2021 | +0.0394 | +1.49 | +1.71 | |
  | 2022 (10 mo) | +0.0341 | +1.05 | +1.03 | |

- **Descriptive Q5 − Q1** (equal weight, monthly, gross): +0.67%/month, t 2.22 (NW 2.12), ≈ +7.9%/yr,
  Sharpe 0.86; top quintile +1.47%/month, bottom +0.80%, all covered names +1.17%. Per year
  (%/month): 2016 −1.02, 2017 −0.01, 2018 +1.26, 2019 −0.31, 2020 +2.24, 2021 +1.14, 2022 +1.21.
  The rank IC is weaker than the quintile spread because the signal is nearly constant inside a
  metro (82% of its cross-sectional variance is between metros), so ~300 names are really ~19
  clusters, and the quintile sort only trades the extreme metros.
- **(b) Top-quintile portfolio** (enter top 20%, keep while top 40%, EW, monthly, 2016-03-31 →
  2022-12-30, same dates for all):

  | | Sharpe | CAGR | Max DD | turnover |
  |---|---|---|---|---|
  | `geo_leadlag` @5 bps | **0.770** | 15.1% | −34.3% | 14.2×/yr |
  | `geo_leadlag` @10 bps | 0.737 | 14.3% | −34.3% | 14.2×/yr |
  | EW universe @5 bps | 0.621 | 11.1% | −37.0% | 1.0×/yr |
  | EW universe @10 bps | 0.619 | 11.0% | −37.0% | 1.0×/yr |
  | SPY buy-and-hold | 0.686 | 11.7% | −33.8% | |

  PSR(daily excess vs SPY) 0.889 at 5 bps (0.837 at 10), excess Sharpe 0.47; vs the EW universe
  PSR of the daily difference 0.949 (0.911 at 10 bps), correlation 0.96; beta 1.07, alpha +2.7%/yr.
  Carver speed limit: absolute PASS (0.067 vs 0.201 SR/yr), **excess FAIL** (0.188 vs 0.142).
  Hansen SPA vs SPY p 0.109. DSR (N = 162) 0.002; Harvey-Liu BHY-haircut excess Sharpe 0.00.
  Per year @10 bps (geo / EW / SPY): 2016 +12.6 / +12.4 / +11.0%; 2017 +19.3 / +19.5 / +21.7%;
  2018 −4.8 / −7.8 / −4.5%; 2019 +32.5 / +29.4 / +31.1%; **2020 +35.6 / +26.1 / +18.5%**;
  2021 +23.3 / +21.7 / +28.6%; 2022 −12.8 / −17.7 / −18.2%.
- **Diagnostics (descriptive, not trials).** The book holds ~75 names in ~9 metros; the largest metro
  is ~35% of it (max 63%). San Jose or San Francisco is the largest metro in 49 of 82 months, and
  2020 (when the book leaned on the Bay Area, 42% average top-metro share) supplies +17 pp of the
  excess over SPY. San Jose members are 94% tech by SIC-2 (35/36/38/48/73), San Francisco 57%, Boston
  49%, so in those metros the "other-industry" peers are still largely tech: part of the signal is
  sector co-movement, not geography.
- **Verdict:** FAIL (bar (a)). Not "promising" either: that needed (a) plus the excess speed limit,
  which also failed (PSR ≥ 0.80 and beating the EW universe did hold). Directionally consistent with
  PST (positive IC in 5 of 7 years, spread of the paper's size), but not significant at our breadth,
  and the portfolio edge is concentrated in one year and one region. Not deployable; no confirmation
  pre-registration from this DEV window.
- **Limitations:** top-500 peer pool instead of the brief's top-1000 (fewer peers, ~40% of members
  without a signal); SIC-2 is a coarse and partly misleading sector split (tech spans 35/36/38/48/73);
  one fixed CBSA delineation (March 2020) for all of DEV; Census ZCTAs ≠ USPS ZIPs (unique and PO-box
  ZIPs go through the place or ZIP3 fallback); the header's business address is the filer's
  registered address, which for a few holding companies isn't the operating HQ; the IC drops names
  that stop trading before the next price point (as every IC here); Q5 − Q1 is gross and long-short.
