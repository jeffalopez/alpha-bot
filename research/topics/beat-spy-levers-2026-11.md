# Beat-SPY levers for the leading books (SB-3 / R7-1 growth, R4-1 core, B1), 2023–2026 evidence

*Last reviewed:* 2026-12-22 (§6: forward-bench screen, FWD-MF registered) · 2026-12-20 (§5 item 1: Wang-Yan read, B; tested, ❌) · 2026-12-13 (scout #2, §5: downside vol, stop-loss, SMA leverage; all C) · 2026-11-30 (GHM formula check added the same day) · *Re-verify by:* 2027-05-30 (LETF financing, trend-index record, gold); 2027-11-30 rest ·
*Grade summary:* nothing new is grade A on return. **B:** institutional rebalancing price pressure (Harvey-Mazzoleni-
Melone 2026 WP), dynamic-speed trend (Goulding-Harvey-Mazzoleni JFE 2023 / FAJ 2023, long-short futures), all-equity
international (Anarkulova-Cederburg-O'Doherty 2024), conditional vol-managed multifactor (DeMiguel et al. JF 2024,
long-short); **A** (own measurement) / **B** (effect): costly leveraged-ETF legs (EFO, UGL) and thin funds (EFO, TYD);
**C:** gold valuation (Erb-Harvey 2024, paper not read), 2024–26 trend-index record and horizon mix (trade press,
CFA blog), Vanguard threshold rebalancing (vendor model). · *Related slots:* slot2 / virtual `sb3_superbot` (SB-3),
slot5 R7-1 `core_growth`, slot8 R4-1 `core_portfolio`, slot1 B1.

Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
**Read only.** No backtest, no trial row, no config, slot or gate change. Research source: RESEARCH.md and the topic /
results files below were read first (CLAUDE.md §5); **fresh web search 2026-11-30** only for items they did not cover.

## The question and the answer in one paragraph

*What could most plausibly make the leading books beat SPY by more, at no deeper drawdown, long-only, in an IRA?*
After reading the 2023–2026 literature and practitioner record not already in the knowledge base, **no new lever is
grade A on return**, and none is large. What the evidence supports: (1) **stop paying avoidable implementation costs**
in the growth books, chiefly the expensive and thin leveraged legs (EFO, and TYD for size; UGL is costly but liquid),
worth roughly 0.1–0.3 pp/yr plus removing a live-scaling blocker; (2) **the trend sleeve's speed** is the one signal
idea with fresh peer-reviewed support (B), but its published gain is for long-short futures and its long-only size is
unknown; (3) **don't move any decision into the last week of the month** (institutional rebalancing pressure, B); our
first-of-month fills already sit on the cheap side of it. The biggest driver of "beat SPY" stays the regime: every
book trails SPY in calm US bull markets (regret profile, both holdout looks). Two forward-only twins are registered
(§4). Everything else is "already covered" or "no change".

## 1. What was already covered (not redone)

| Lever in the brief | Where it is already | Verdict there |
|---|---|---|
| Return stacking / capital-efficient ETFs | [results-stacking](results-stacking.md) (P7, 4 stacks via SSO), [evidence_map_2026-11](../results/evidence_map_2026-11.md) §3 (NTSX, GDE, RSSB, RSST live records) | ❌ vs SPY after costs (B); live wrappers track replicas within 0.3–0.5 pp; **FWD-0** virtual ledgers `fwd0_ntsx/gde/rssb/rsst/sso_ief` run forward |
| Managed futures as a diversifier (DBMF, KMLM, CTA) | evidence map R9 (−5 to −10 pp/yr vs SPY as a substitute), [explore_d8](../results/explore_d8_diversifier_trend.md), [macro-cross-asset-options](macro-cross-asset-options.md) | standalone C; our own trend sleeve is inside the core; `fwd0_dbmf`, `fwd0_kmlm` run forward |
| LETF volatility drag and fund costs | [leverage-costs-taxes](leverage-costs-taxes.md) (Avellaneda-Zhang; synthetic fund exact), [levered_etf_tracking_2026-11](../results/levered_etf_tracking_2026-11.md) | facts A; sim drag matches UPRO; **EFO/UGL cost ≈ 0.5 pp/yr more than simulated** |
| Multi-speed trend | `etf_trend_sleeve` = mean of 1/3/6/12-month excess returns (round3.py); trend-def-12m ❌ narrow; core-tranche (B) | static blend kept; dynamic speed **not** tested → §2.2 |
| Volatility-managed portfolios OOS | conclusion 8 (Cederburg et al. JFE 2020, A); ~320 SPY-timing rows (exhausted) | no reliable Sharpe gain OOS for the market |
| Gold sizing | C2 `b1_gold`, SB-2/SB-3 (gold_share 0.2, registered) | diversification, no premium (Erb-Harvey 2013, B) |
| T-bills vs ultra-short cash | b1-shy (B−), [execution_vehicles](../results/execution_vehicles_2026-11.md) (SGOV, A) | +bp only |
| Rebalancing frequency / tranching / one-day lag | core-lag1, core-tranche (B), practitioner-lessons | core execution robust |
| Factor-ETF timing / smart-beta decay | sweep_2026-11 row 18 (Huang-Song-Xiang, −0.44%/yr after launch), evidence map R11 | ❌ |
| IRA taxes | tax-aware, c6_after_tax; gap analysis G2 | in an IRA rebalancing is tax-free; only spreads and fund costs remain |

## 2. New evidence read this session (graded)

Format per item: source type · sample · net of costs? · out of sample / replicated? · grade · implication.

### 2.1 Institutional rebalancing creates predictable price pressure (B)

- **Source:** Harvey, Mazzoleni, Melone, "The Unintended Consequences of Rebalancing", Dice Center WP 2025-01 /
  NBER w33554, version of 2026-01-14 (full text read; AFA 2026). Working paper, widely presented, not yet published.
- **Sample:** simulated 60/40 S&P 500 / 10-y Treasury futures portfolio, daily, 1997–2023; two signals: *Threshold*
  (distance from target, rebalanced on breach) and *Calendar* (distance accumulated since the last month-end).
- **Findings:** a 1-SD Threshold (Calendar) signal predicts −16 (−17) bps equity and +4 (+2) bps bond returns the
  **next day**; pressure **reverts almost fully within two weeks**; Calendar predictability is **strong at month-end and
  absent at other times**, stronger toward quarter-end; significant only **since the early 2000s** (pension/TDF growth,
  2006 PPA); holds for large and small caps, not value vs growth; extends to international equity. Implied cost to
  rebalancers ≈ 5 bps/yr (Calendar, last-week trades, |−0.39| × 1% × 12) to 15 bps/yr (Threshold), ≈ 8 bps average;
  pension funds selling at T−4 days pay ≈ 9 bps. A front-running futures strategy has Sharpe > 1 (≈ 1 net of
  costs, 0.90 in a robustness cut). **Random rebalancing dates remove most of the cost** at ≈ 35 bps tracking error.
- **Net / OOS:** front-running Sharpe reported net of transaction costs; in-sample regressions with controls
  (momentum, reversal, macro, sentiment); no independent replication yet. **Grade B.**
- **For us:** our books decide at the month-end close and fill at the next open (trend sleeve, gold resets, core
  month-end steps); SB-3's leverage changes are vol-driven, not calendar. So we trade **after** the month-end
  pressure, and the trend sleeve buys recent winners just after rebalancers sold them: the timing is neutral to
  slightly favourable (order of a few bps/yr, either sign). **Implication: no change; never move a scheduled
  decision into the last week of the month**; a random-offset schedule is the fix if a future book must rebalance on
  a calendar. Not drafted: the effect on our books is below what any forward ledger could resolve.

### 2.2 Trend speed: dynamic blending of slow and fast momentum (B for futures; C+ for our long-only sleeve)

- **Sources:** Goulding, Harvey, Mazzoleni, "Momentum turning points", JFE 149(3) 2023, 378–406 (abstract read, via
  EconPapers); and "Breaking Bad Trends", FAJ 2023 (DOI 10.1080/0015198X.2023.2270084, full text read).
- **Sample:** 43 futures markets (equity indices, 8 bond markets, 24 commodities, currencies), monthly 1990–2022;
  long-short, equal weight within and across asset classes, scaled to 10% vol. Gross of costs.
- **Findings:** a "turning point" is a month where the 12-month and 1-/2-month momentum signs disagree (correction:
  slow +, fast −; rebound: slow −, fast +). Turning points became more frequent after the GFC, and static 12-month
  trend earned **6.4%/yr over 1990–2022 but only 0.3%/yr in 2009–19**. A *dynamic* strategy follows the common sign
  in bull/bear states and, after a correction or rebound, blends slow and fast with mixing weights estimated ex ante
  from each asset's own history (eqs. 8–10, re-estimated every 30 months, clipped to [0, 1]): **3.4%/yr in 2009–19**,
  about half of it from months after turning points. **Static blends of 1-, 3- and 12-month trend (Babu et al.
  2020a, i.e. what our sleeve is) "struggle to generate returns after turning points, particularly following the
  GFC".** The JFE paper derives the mixing rule and shows intermediate-speed portfolios earn positive unconditional
  alpha (the "20 markets" replication claim is secondary-source only, unverified).
- **Net / OOS:** gross; the mixing weights are causal (no look-ahead), but the evaluation window is the authors' own
  and there is no independent out-of-sample replication. **Grade B** for long-short futures. For a long-only, 6-ETF
  sleeve held as ⅓ of the core's risk the gain is unknown and smaller (the short side is gone): **C+**.
- **For us:** the only new signal-level idea with peer-reviewed support that fits the core/SB-3 design. It changes one
  function (`trend_on`) and nothing else. → **FWD-TURN (§4.2, registered 2026-11-30)**, forward only, against the running core.
- **Formula check (2026-11-30, fresh, for FWD-TURN):** the mixing weights were verified on the *rendered* equations
  (the earlier text extraction had lost the ± signs). Authors' working paper (Garg, Goulding, Harvey, Mazzoleni,
  version 2020-12-11, [AEA 2021 preliminary](https://benny.aeaweb.org/conference/2021/preliminary/paper/492Ds6fk)),
  §4 Proposition 5, p. 29: **eq. (22) a_Co = ½(1 − K·E[r|Co]/E[r²|Co]); eq. (23) a_Re = ½(1 + K·E[r|Re]/E[r²|Re])**,
  K = E[r²|BuBe]P[BuBe] / (E[r|Bu]P[Bu] − E[r|Be]P[Be]) = 1/C, valid (a maximum) when E[r|Bu]P[Bu] > E[r|Be]P[Be];
  r = the underlying's excess return in the month after the state; a = weight on FAST in w = (1 − a)w_SLOW + a·w_FAST,
  w ∈ {−1, +1} (eq. 3, 20); a_Bu = a_Be = ½ (irrelevant: SLOW = FAST); estimates out of range are set to 0 or 1
  (fn. 27); DYN uses only data before implementation (expanding window). States (Fig. 2): Bull r_{12} ≥ 0 and
  r_1 ≥ 0, Correction r_{12} ≥ 0 > r_1, Bear both < 0, Rebound r_{12} < 0 ≤ r_1 (WP: 12- and 1-month; FAJ eq. 4: same
  with x_SLOW, x_FAST = average monthly excess return over k_SLOW = 12, k_FAST = 2 months, eqs. 1–2). FAJ Appendix C
  (p. 12) eq. (10) for C matches the WP (P[Bu]/P[BuBe]·E[r|Bu]/E[r²|BuBe] − P[Be]/P[BuBe]·E[r|Be]/E[r²|BuBe]); FAJ
  re-estimates every 30 months from inception to the prior month and needs ≥ 12 months in each phase (else the asset
  is excluded). **FAJ eq. (9) is printed with "1 −" — a misprint:** it contradicts the FAJ's own sentence ("after
  rebounds … if returns tend to be positive, then a_Re > 0.5") and the WP. Independent re-derivation (maximize
  mean/√second moment over the turning-point positions x_Co = 1 − 2a_Co, x_Re = 2a_Re − 1; FOC x_s = K·E[r|s]/E[r²|s])
  confirms the WP signs, so the draft's reconstruction was right. Not read: the published JFE text (paywalled; assumed
  equal to the WP, which the 2023 FAJ cites with the same intuition) and the WP's Appendix J proof. Grade of the
  formula: **A** (two author documents + own derivation agree, one misprint identified).
- **Practitioner context (C):** a CFA Institute blog (2026-01-28, "Decoding CTA allocations by trend horizon")
  regresses the SG Trend Index on 20/60/125/250/500-day sleeves over 5 years: ≈ ⅓ fast, ⅓ mid, ⅓ slow; managers
  with a slow (500-day) backbone had the better 5-y Sharpe (0.75 vs index 0.38). Short window, few managers: no
  weight. Trend's record: SG Trend Index −20.4% from 2024-05 to 2025-05, its second-largest drawdown since 2000
  (Cambridge Associates, via search), then ≈ +15.8% YTD by 2026-09 ([leverage-costs-taxes](leverage-costs-taxes.md)
  scout 2026-11-15). One- to two-year records are noise; no change.

### 2.3 Leveraged-ETF financing in 2026 and our costliest legs (A facts / B effect)

- **CME (issuer research, via search; the 2026 pages timed out on fetch):** the June 2026 S&P 500 futures roll priced
  at **+81 bps over 3-month SOFR** (vs +38 a year earlier), the richest June roll since at least 2007; AIR total-return
  futures open interest > $400 bn. Already cited in the evidence map; re-confirmed, **B** (issuer, page not read).
- **Our own measurement** ([levered_etf_tracking_2026-11](../results/levered_etf_tracking_2026-11.md), 2010–22, A):
  implied financing spread over T-bills **UPRO 0.64, TMF 0.42, TYD ≈ 0, EFO 1.98 (ex 2014–15), UGL 2.06**; the spread
  rises with rates (≈ 1.0 at 4–5% T-bills). EFO and TYD are ≈ $25 M funds (ProShares closed ≈ 47 funds in 2014–22);
  EFO traded on only 10% of days before 2016 and has wide quotes on slot5 today (11-27 review). Conclusion 26: EFO/TYD
  block R7-1 live at ≥ $100k. The study's own recommendation: drop EFO (hold the international leg unlevered), keep
  UPRO (SSO costs more per borrowed unit), charge UGL its real ≈ 2.2%.
- **For us:** this is the one place where SB-3/R7-1 visibly leak money that SPY doesn't. Size: the EFO leg's extra
  spread (≈ 1.3–1.6 pp over UPRO/TMF per borrowed unit) × its borrowed units (≈ 0.05–0.1 of the book, a rough estimate) ≈ 0.1–0.2 pp/yr,
  plus spreads on a thin fund, plus closure risk. → **FWD-LEAN (§4.1, registered 2026-11-30)**: a zero-code virtual twin of SB-3 with
  only liquid funds. UGL is kept in the primary twin (liquid; its cost is a known, modelled leak).

### 2.4 Gold sizing after the 2024–26 rally (C)

- ✎ **2026-12-29, was stale when written:** the rally had already reversed. GLD closed at 495.90 on 2026-01-29 and **322.87 on
  2026-11-20 (−34.9%)** ([Yahoo closes](https://finance.yahoo.com/quote/GLD/history/)); it was −16.8% for the year on 12-22
  ([Admiral Markets](https://admiralmarkets.com/analytics/traders-blog/gold-return-2026-worst-year-in-a-decade)). So "after
  all-time highs" no longer describes today's price. The conclusion (**no change**, gold_share is registered) stands: changing
  it after this fall would be selection on outcomes too.
- **Source:** Duke Fuqua Insights (2024-05-28) on Erb & Harvey, "Is There Still a Golden Dilemma?" (2024; the paper
  itself was not found or read: **unverified**). Claims: over 10-year spans gold is about as volatile as the S&P 500
  and uncorrelated with inflation; historically, 10-year expected returns after all-time highs are "very low"; the
  post-2005 rise is linked to ETF access and Chinese official buying. Erb-Harvey FAJ 2013 (in the knowledge base, B):
  the real gold price mean-reverts over long horizons and is a poor short/medium-horizon inflation hedge.
- **For us:** SB-3 holds a static 20% gold sleeve plus the trend sleeve's gold, levered through UGL. Gold carries no
  cash-flow premium; at a high real price the valuation argument says its next decade is more likely below its last.
  **No change** (gold_share is a registered parameter; changing it after seeing 2024–26 gold would be selection on
  outcomes). Flag for the forward exam narrative: SB-3's live record since 2026-11 is partly a gold bet; read it
  against `fwd0_gde` and C2 `b1_gold`.

### 2.5 Volatility-managed portfolios: the 2024 rebuttal (B for long-short factors; not applicable)

- **Source:** DeMiguel, Martín-Utrera, Uppal, "A Multifactor Perspective on Volatility-Managed Portfolios", JF 79(6)
  2024, 3859–3891 (abstract read, LBS repository). A *conditional multifactor* portfolio (factor weights move with
  volatility) beats its unconditional counterpart **out of sample and net of costs**, answering Cederburg et al. 2020
  and Barroso-Detzel 2021. Factor risk prices fall as market volatility rises.
- **For us:** the gain lives in combining long-short factors; a long-only market book can't hold them, and the
  market-only result (Cederburg, A) is unchanged. B1/R7-1 vol scaling stays justified by drawdowns, not Sharpe. No test.

### 2.6 Rebalancing rules in a tax-free account (C, vendor model)

- **Source:** Vanguard, "The rebalancing edge" (Zhang, Ahluwalia, Daga, Zi, 2024-12; first pages read) and "Rational
  rebalancing" (2022, via search). For a 60/40 target-date fund, a **200 bps threshold with a 175 bps destination**
  (trade only back to the band's inner edge) beats monthly calendar rebalancing by 15–25 bps/yr and quarterly by
  5–10 bps/yr, from **transaction-cost savings at fund scale** in Vanguard's own model; annual rebalancing is optimal
  for investors who don't harvest losses or track tightly.
- **For us:** in an IRA, rebalancing frequency is only a spread/fund-cost question. SB-3 already uses thresholds
  (10% leverage band, 5 pp gold drift band). A "destination" rule (trade to the band edge, not to target) would cut
  turnover further, but our measured ETF costs are a few bps and the effect is far below forward resolution. Noted
  for any future engine work on the thin legs; no draft.

### 2.7 International all-equity for long horizons (B; a goal question, not a lever)

- **Source:** Anarkulova, Cederburg, O'Doherty, "Beyond the Status Quo: A Critical Assessment of Lifecycle Investment
  Advice" (2024-12-06 version read; ICPM award 2025). 39 developed countries, block bootstrap that keeps time-series
  and cross-asset dependence; no leverage, non-negative weights. The optimal fixed mix for a saving couple is **33%
  domestic stocks, 67% international stocks, 0% bonds, 0% bills**; target-date investors need 61% more savings to
  match it. Long-horizon investors diversify with international stocks, not bonds (bond-stock correlation rises to
  0.45 at 30 years).
- **For us:** it is about ruin across countries over decades, not about beating SPY over a paper period; consistent
  with Anarkulova-Cederburg-O'Doherty JFE 2022 already cited (evidence map R12). It argues against adding bonds as
  a "diversifier" for return and for keeping the books' international equity leg. Goal-level input for Jeff's
  benchmark question (gap analysis G12). No test.

## 3. Ranking: what could most plausibly add return vs SPY at ≤ SPY drawdown

| # | Lever | Book | Expected size (pp/yr) | Evidence grade | Action |
|---|---|---|---|---|---|
| 1 | Liquid-only leveraged legs (drop EFO, TYD) | SB-3, R7-1 | +0.1–0.2, plus live scaling ≥ $100k unblocked | A facts / B effect | **FWD-LEAN registered** |
| 2 | Dynamic-speed trend sleeve | core, SB-3, R7-1 (sleeve ≈ ⅓ of core risk) | +0.0–0.4 (unknown long-only) | B futures / C+ ours | **FWD-TURN registered** |
| 3 | Keep decisions out of the month's last week | all | 0–0.05 | B | no change (rule noted) |
| 4 | Destination (to-band) rebalancing | SB-3, R7-1 | < 0.05 | C | none now |
| 5 | Gold share down / up | SB-3 | sign unknown; risk ↓ | C | none (selection on outcomes) |
| 6 | More stacking, managed futures, factor ETFs, vol timing | — | ≤ 0 in live records | B/A against | already covered; FWD-0 runs |

**Bottom line for the books.** R4-1 core keeps its A-grade crash protection and will keep trailing SPY in calm bulls;
no new source changes that. B1: nothing new. SB-3/R7-1: the only fresh, credible gains are small implementation
gains; their "beat SPY" case still rests on leverage applied to a diversified, trend-timed core, whose live analogue
(risk parity) lost to SPY at equal risk (evidence map R10). Expect tenths of a point from anything here, not points.

## 4. Forward-only twins (ISSUES.md Decision 2026-11-24 allows them any time; both registered 2026-11-30)

Both are paired twins: same data, same engine, one documented difference from a running ledger, so the paired
difference has a small tracking error and the most power a two-year forward test can have.

### 4.1 FWD-LEAN → registered 2026-11-30: [fwd_lean_2026-11.md](../prereg/fwd_lean_2026-11.md)
Virtual `fwd_lean_sb3` (day 0 = 2026-12-31 close): the exact `sb3_superbot` spec with `funds` = {SPY: UPRO ×3, TLT: TMF ×3, GLD: UGL ×2} (EFA and IEF
held 1×). Zero new code (`funds` is a `CoreGrowth` param). Bars: non-inferiority vs `sb3_superbot` (paired NW t of
the daily difference > −1.28 against a −1.0 pp/yr margin), the capital-feasibility cap binding on ≤ 15% of sessions,
drawdown ≤ SB-3's + 2 pp. A PASS changes only the default vehicle set for SB-3 at a live size where EFO/TYD block it.

### 4.2 FWD-TURN → registered 2026-11-30: [fwd_turn_2026-11.md](../prereg/fwd_turn_2026-11.md)
Virtual `fwd_turn_core` (day 0 = 2026-12-31 close, registered strategy `core_turn`): R4-1 `core_portfolio` with its trend sleeve's on/off rule replaced by the long-only adaptation of
Goulding-Harvey-Mazzoleni dynamic trend (12-month / 2-month signs; mixing weights from their eqs. 8–10, estimated once
on ≤ 2022-12-31 monthly data and frozen). Bars: superiority vs the running `core_portfolio` ledger (one-sided NW t ≥
1.28) and DD no deeper. Power ≤ 30% at a plausible IR: an honest long shot, kept because it is the only B-grade
signal idea left that fits the design.

**Not drafted:** month-end avoidance (already on the right side), gold share (selection risk), destination
rebalancing (too small to resolve), stacking/MF/factor ETFs/vol timing (covered and negative).

## 5. Weekly research scout 2026-12-13 #2 (focus: risk / allocation / trend / vol targeting / leveraged ETFs)

**Researched:** 2026-12-13 by the scheduled weekly scout (second run of ISO week 50; the catch-up run earlier the same
day covered ProShares closures, stock/bond/gold vol control and Q4 trend → [leverage-costs-taxes](leverage-costs-taxes.md#weekly-research-scout-2026-12-13-focus-risk--allocation--trend--vol-targeting--leveraged-etfs),
so this run took sub-topics not yet in the knowledge base: grep of `research/` found no Wang-Yan, Kaminski-Lo or
Gayed-Bilello entry, and `research/trials.csv` has no downside-vol or stop-loss trial). **Limit of this run:** the
cloud session's network policy blocked WebFetch to the primary hosts (lehigh.edu, dspace.mit.edu), so every item
below is from search-result abstracts and citing papers only. Per the quality standard that makes every item
**grade C** (abstract-only) and none may drive a draft. **Re-verify by:** read the primary PDFs at the next scout
that can reach them (≤ 2027-01-31).

1. **Downside-volatility scaling beats total-volatility scaling (Wang & Yan, *J. Banking & Finance* 131, 2021,
   106198) [C here; B-candidate once read].** *Type:* peer-reviewed. *What the abstract says:* scaling a factor by its
   downside (negative-return) realized volatility instead of total volatility gives significantly better performance;
   positive alphas for 89 of 94 anomaly portfolios; the authors attribute it to return timing (downside vol
   negatively predicts returns). Same authors as Cederburg-O'Doherty-Wang-Yan (JFE 2020), whose real-time test is
   our conclusion 8, which adds credibility. A citing paper (Mao, EFMA 2025) reports downside-managed portfolios turn
   over much less than vol-managed ones and keep their Sharpe across 1–50 bps costs. *Not verified:* the sample
   period, the market-factor numbers, the real-time (OOS) spanning test, any leverage cap. *For us:* the only
   untested change to B1's (slot1) core estimator family (94 `spy_voltarget` rows, all total-vol 20-day). It is a
   direct B1 analogue: `w = min(1, σ*/σ̂⁻_20d)`. **Not drafted** (grade C). Backlog: read the paper, then draft
   if the market-factor and real-time results hold net of costs (ISSUES.md backlog line).
   **✎ 2026-12-20: read in full and tested → [results-downside-vol-2026-12](results-downside-vol-2026-12.md).**
   Grade now **B**. Sample 1926-08 → 2018-12; estimator `sqrt(Σ f_j²·1[f_j<0])` over the month's daily returns
   (two months if < 3 negative days). Market factor: in-sample Sharpe 0.59 vs 0.54 total-vol (p 0.09, full-sample
   scaling constant, unlimited leverage, gross); real time 0.51 vs 0.48 (**+0.02, p 0.65, not significant**);
   turnover about double (|Δw| 0.69 vs 0.36/month) and a lower break-even cost (58 vs 78 bps). No long-only capped
   test in the paper; no independent market replication found. ✎ The Mao (EFMA 2025) line above was wrong: that
   paper (Mao, Tang, Zhao) is a different method (a downside-state switch on total volatility), and Wang-Yan's own
   Table 4 shows *higher* turnover for downside scaling. **Our pre-registered test (`b1-downside-vol`, 9 trials):
   ❌ FAIL.** Excess Sharpe vs B1 +0.049 on DEV (SE 0.046) but −0.035 on 1993–2015 (SE 0.022); drawdown slightly
   deeper in both; turnover +37–47%. **B1 stays; do not retry with other parameters.**
2. **Stop-loss rules only help when returns have momentum after losses (Kaminski & Lo, *J. Financial Markets* 18,
   2014, 234–254) [C, abstract and summaries].** *Type:* peer-reviewed. *What it says:* under a random walk a
   stop-loss always lowers expected return (it only removes exposure); with momentum or regime switching it can
   add return; on US equities with long bonds as the stop-out asset (monthly 1950–2004, earlier WP) some rules added
   50–100 bps/month during stop-out periods; the later version (daily futures 1993–2011) finds value only at longer
   sampling frequencies, and short-horizon rules have negative stopping premiums over large parameter ranges. Costs
   and OOS checks not verified. *For us:* consistent with what we already have (R6-1 crash-only overlay FAILED; B1's
   drawdown ratio 0.85× = late de-risking; trend sleeves). No new test: a price stop-loss is a slower, noisier
   cousin of the trend/vol rules already in core/B1 and would add trials to a saturated family.
3. **Leverage Rotation Strategy: S&P 500 at 1.25–3× above its 200-day SMA, T-bills below (Gayed & Bilello, SSRN
   2016, Dow Award) [C, practitioner, summaries only].** *Sample:* 1928-10 → 2015-10 daily, 1%/yr leverage cost,
   about 5 switches/yr, no trading costs or financing above T-bills in the summaries read. Reported: 2× rotation
   gross Sharpe 0.51 vs buy-and-hold 0.30. CXO's own caveat: the 1928 start (just before the Depression) is very
   favourable to SMA rules; another CXO-summarised study (10-month SMA, 1960–2011) finds no significant
   risk-adjusted gain. *For us:* nothing new: this is C3 growth-trend / P7 stacking territory (SSO + trend), already
   tested ([results-round4](results-round4.md), [results-stacking](results-stacking.md): stacks lose to SPY after
   costs, B). Do not re-test; note it only so it isn't re-proposed.
4. **Rule 18f-4 stance holds at 2× for new single-stock funds [C, crypto trade press; consistent with our A entry].**
   One outlet reports the SEC's Investment Management director said in 2026-11 that 3×/5× single-stock funds won't
   be approved; Cboe-listed 3× crypto/commodity funds (2026-10-02) are a separate rule-change path. *For us:* no
   change; our 3× index LETFs (UPRO, TMF, TYD) stay grandfathered ([leverage-costs-taxes](leverage-costs-taxes.md)).
5. **Carver, *The Art and Science of Trading* (Harriman House) [A for the fact only]:** publisher pages list it as
   out 2026-12-01 (page count listed as 256 and 400 by different sellers). Not read; no review found on his blog.
   The practitioner-lessons re-check stays open (one-line pointer there).

**Drafts queued: none** (all items C). One backlog line: read Wang-Yan, then decide on a B1-downside-vol draft
(✎ done 2026-12-20: read, registered, run once, FAIL; see item 1).

Sources (search results, not opened): [Wang & Yan, JBF 2021 (RePEc)](https://ideas.repec.org/a/eee/jbfina/v131y2021ics0378426621001576.html) ·
[author PDF](https://www.lehigh.edu/~xuy219/research/Downside.pdf) (blocked here) ·
[Mao, EFMA 2025](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2025-Greece/papers/Downside_paper_r3.pdf) ·
[Kaminski & Lo (RePEc)](https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:234-254) ·
[MIT DSpace PDF](https://dspace.mit.edu/handle/1721.1/114876) (blocked here) ·
[CXO on Gayed-Bilello](https://www.cxoadvisory.com/volatility-effects/leveraging-the-u-s-stock-market-based-on-sma-rules/) ·
[QuantConnect replication](https://www.quantconnect.com/research/15351/leveraged-etfs-with-systematic-risk-management/) ·
[cryptobriefing on 18f-4](https://cryptobriefing.com/sec-caps-leveraged-etfs-2x-limit/) ·
[Harriman House book page](https://www.harriman-house.com/authors/robert-carver/the-art-and-science-of-trading/9781804094792)

## 6. Forward-bench widening 2026-12-22 (candidate screen; one accepted: FWD-MF)

**Researched:** 2026-12-22. RESEARCH.md, this file, `research/QUEUE.md`, `docs/BACKLOG_LATER.md`, the results files
named below and `research/trials.csv` were read first; **fresh reading** only for the trend-following primary sources
(HOP full text; CFM abstract). Bar applied: grade A/B, in scope, a causal story, ≤ 3 free params at literature
defaults, not tested or running, and a path to the goal. Nothing below used data dated 2023-01-01 or later.

**Accepted: FWD-MF** → [prereg](../prereg/fwd_mf_2026-12.md), virtual `fwd_mf_sb3` (`superbot_growth_mf`): SB-3 with
80% SB-3 base + 20% DBMF (drifting, C2 mechanics) inside the unchanged growth engine. Evidence: trend premium **A**
(Hurst-Ooi-Pedersen, *JPM* 2017, full text read: 67 markets 1880–2016, positive every decade, 1880–1984 out of sample
vs MOP 2012, net of simulated costs and 2/20 fees; Lempérière et al. 2014, CFM, since 1800, t ≈ 10, independent);
diversification of a 20% allocation **B** (HOP Exh. 6–7: positive in 8 of the 10 worst 60/40 drawdowns; 20% cut vol
and max DD and raised return; simulated, one source; fails in sudden crashes). New for SB-3 because its own trend
sleeve can't be short; inside the leverage engine a low-correlation sleeve buys more leverage at 20% vol (the path to
the goal). DEV sanity (not evidence, [results](../results/fwd_mf_sanity_2026-12.md)): implementation checks ✅; the
whole DEV gain is 2022, the twin trails SB-3 by 3–5 pp/yr in 2019–21. Power ≤ 30% at a plausible IR.

**Rejected (one line each):**
- *Managed futures alone or as a plain capital split* (vs `fwd0_kmlm`): already running (`fwd0_dbmf`, `fwd0_kmlm`,
  `fwd0_rsst`); an 80/20 split of SB-3 and a fund is a near-linear mix of existing ledgers, no new information.
- *Managed futures in the unlevered core (SB-2 style):* no path to the goal (an unlevered diversified book trails SPY in
  bulls; D8: diversifier sleeves = de-risking).
- *Defensive-sector / minimum-volatility tilt with trend overlay:* tested and failed: LV-1 ❌ (2020 DD as deep as
  SPY's), C1 (USMV in a factor blend + B1 overlay: ρ 0.97 with B1, SPA p = 1.00); sector RS rotation ❌; low-vol is a
  beta effect, long-only it trails in bulls.
- *Dual / absolute momentum variants:* GEM runs (`bench_gem_dual_mom`, SPA ❌); absolute momentum on SPY/multi-asset
  is B1/R3-1/R3-2/trend-def-12m/Faber/C3/GTAA-5 (duplicate); Keller VAA/DAA/PAA-type rules are SSRN in-sample (C).
- *FWD-SBG (Devanathan-Tzikas-Boyd 50/30/20 SPY/AGG/GLD with vol control, backlog 2026-12-13):* return claim C
  (in-sample, tuned on a window that overlaps our holdout); the 7%-vol spec has no path to SPY's return; the stock/
  bond/gold + vol profile already runs as R4-1 core, SB-2 and C2 `b1_gold`. Stays in the backlog as a benchmark idea.
- *B1 allowed to lever above 1× in calm markets:* the return path rests on a vol-timing Sharpe gain that is not
  reliable out of sample (Cederburg et al., conclusion 8, A); B1 de-risks late (bear DD 0.85×, C), worse when levered
  into a calm-period crash; R7-1/SB-3 already lever a better-diversified base.
- *Factor (style) momentum:* queued as a PRE_DEV backtest (`factor-mom-styles`, draft prereg ready); a forward ledger
  would skip its own pre-registered test.

Sources: [Hurst, Ooi, Pedersen 2017 (Yale-hosted PDF)](https://fairmodel.econ.yale.edu/ec439/hurst.pdf) (full text;
exhibit tables are images, numbers not extracted) · [AQR page](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing) ·
[Lempérière et al. 2014, arXiv 1404.3274](https://arxiv.org/abs/1404.3274) (abstract).

## Sources (read this session unless marked)

- Harvey, Mazzoleni, Melone (2026-01-14), *The Unintended Consequences of Rebalancing*, Dice Center WP 2025-01 /
  [NBER w33554](https://www.nber.org/papers/w33554); [full text (EDHEC host)](https://www.edhec.edu/sites/default/files/2026-03/Scientific%20paper.%20ssrn-5122748.pdf);
  summaries: [CFA Institute blog 2025](https://rpc.cfainstitute.org/blogs/enterprising-investor/2025/rebalancings-hidden-cost-how-predictable-trades-cost-pension-funds-billions),
  [Duke Fuqua](https://www.fuqua.duke.edu/duke-fuqua-insights/what-do-pensions-lose-from-rebalancing).
- Goulding, Harvey, Mazzoleni (2023), *Momentum turning points*, JFE 149(3) 378–406,
  [EconPapers abstract](https://econpapers.repec.org/RePEc:eee:jfinec:v:149:y:2023:i:3:p:378-406); *Breaking Bad
  Trends*, FAJ 2023, [full text](https://people.duke.edu/~charvey/Research/Published_Papers/P167_Breaking_bad_trends.pdf).
  Working paper *Momentum Turning Points* (Garg, Goulding, Harvey, Mazzoleni, 2020-12-11),
  [AEA 2021 preliminary PDF](https://benny.aeaweb.org/conference/2021/preliminary/paper/492Ds6fk) (§2, §4, Prop. 5 read 2026-11-30).
- DeMiguel, Martín-Utrera, Uppal (2024), *A Multifactor Perspective on Volatility-Managed Portfolios*, JF 79(6),
  [LBS repository](https://lbsresearch.london.edu/id/eprint/3716) (abstract).
- Anarkulova, Cederburg, O'Doherty (2024-12-06), *Beyond the Status Quo*,
  [AEA 2025 paper](https://www.aeaweb.org/conference/2025/program/paper/EFddaa8b) (introduction read).
- Vanguard (2024-12), [*The rebalancing edge*](https://corporate.vanguard.com/content/dam/corp/research/pdf/the_rebalancing_edge_optimizing_target_date_fund_rebalancing_through_threshold_based_strategies.pdf)
  (first pages); [*Rational rebalancing* (2022)](https://corporate.vanguard.com/content/dam/corp/research/pdf/rational_rebalancing_analytical_approach_to_multiasset_portfolio_rebalancing.pdf) (via search, not read).
- Erb & Harvey (2024), *Is There Still a Golden Dilemma?*: [Duke Fuqua summary](https://www.fuqua.duke.edu/duke-fuqua-insights/future-gold-prices)
  (paper not read, unverified); [*The Golden Dilemma*, FAJ 2013](https://people.duke.edu/~charvey/Research/Published_Papers/P113_The_golden_dilemma.pdf) (in the knowledge base).
- CME Group (2026), [*Funding the US equity market to new heights*](https://www.cmegroup.com/articles/2026/funding-the-us-equity-market-to-new-heights.html)
  (via search; fetch timed out).
- CFA Institute blog (2026-01-28), [*Decoding CTA allocations by trend horizon*](https://rpc.cfainstitute.org/blogs/enterprising-investor/2026/decoding-cta-allocations-by-trend-horizon);
  SG Trend 2024–25 drawdown: [Cambridge Associates](https://alumni.cambridgeassociates.com/news/1316922), [Hedgeweek](https://www.hedgeweek.com/aqr-outpaces-trend-following-peers-with-double-digit-h1-gains/) (via search, not read).
- Own files: [levered_etf_tracking_2026-11](../results/levered_etf_tracking_2026-11.md), [evidence_map_2026-11](../results/evidence_map_2026-11.md),
  [regret_profile_2026-11](../results/regret_profile_2026-11.md), [intl_robustness_2026-11](../results/intl_robustness_2026-11.md),
  [gap-analysis-2026-11](gap-analysis-2026-11.md), [superbot prereg](../prereg/superbot_2026-11.md).
