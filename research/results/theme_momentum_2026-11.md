# TM-1 theme momentum: results (EXPLORATION, DEV + PRE_DEV, run once 2026-11-02)

Pre-registration: `research/prereg/explore_theme_mom.md` (committed in d72f66f before any run; Amendment A moved the
common start to 2017-01-31 after a coverage-only `--dry` check). Runner: `scripts/explore_theme_mom.py` (single run;
output `~/alpha-bot/data/cache/explore/theme_mom_results.pkl`). Code: `strategies/explore_theme_mom.py`,
`data/ff49.py`. Registry: **24 rows** (2 IC, 13 `exploration` family rows at 5 bps, 6 `stress`, 3
`robustness_predev`); registry N 486 → 510. No 2023+ data touched; no slot changed.

## Plain-English verdict (for Jeff)

**Question:** "My friend wins by betting on companies in winning themes, like chips while AI grows. Are we watching
trends like that?"

**Answer: we tested the honest, automatic version of that idea, and it did not beat simply holding SPY.** Picking
"AI" or "chips" today is easy because we already know they won. A robot can't know that in advance. What a robot *can*
do is, every month, buy whatever has been winning lately, either the hottest industries (rule A) or the hottest
individual stocks (rule B), with nobody choosing the theme. We ran both rules on 2017–2022 large US stocks, with
trading costs, against buying SPY and holding it.

- **Rule A (buy the 6 hottest industries):** about the same return as SPY (+0.2 %/yr ahead before the
  statistics, 10.4% vs 11.1% a year compounded) with a **deeper** worst drop (−41% vs −34%). Small changes to the rule
  turned it into a loser. Not a real edge.
- **Rule B (buy the 50 hottest stocks, with a "slow down when it gets bumpy" safety brake):** 9.4% a year vs SPY's
  11.1%. The brake cut exposure after the 2020 crash and so missed most of the rebound; it did not save us from a
  smaller loss either (−38% vs −34%).
- **The same rule without the brake** did well (19.1% a year), almost entirely because of 2020 (Tesla-type winners,
  +54 points ahead of SPY that year). We had already seen that version once in a 2026-10-31 smoke test, so it can't
  count as proof, and even counting it, the statistical test across all 13 versions says this is consistent with luck
  (p = 0.35; we need ≤ 0.10).
- **Did these rules "ride the chips theme"?** Yes, somewhat, automatically: rule A held ≈ 17% in chip stocks in the
  months when chips were leading versus ≈ 5% otherwise, and **45% of rule A's gains came from tech (chips, hardware,
  software), 19% from chips alone**. But riding the theme also meant riding it down (2018, 2021–22), and overall it
  did not add up to beating SPY. SPY itself already holds the big tech and chip winners.

**Bottom line:** we are watching trends in the sense that it's now tested, and the systematic version is not worth a
slot. The bot's existing SPY-based core already owns the winning themes through the index. **Grade: C** (inside the
noise on DEV; no out-of-sample support for our large-cap long-only version). Nothing is queued for the forward exam.

## Setup (both specs)

Point-in-time top-500 v2 (Alpaca, EDGAR dead tickers, `dq1` fixes, −30% delisting haircut), month-end decisions,
next-open fills, 5 bps base; cash = DTB3 T-bill index. Window: first decision at the close of 2017-01-31 →
2022-12-30 (1,490 sessions), SPY total return on the same dates.

- **TM-A `industry_mom_top500`** (Moskowitz-Grinblatt 1999): Fama-French 49 industries from the **point-in-time SIC**
  of the latest 10-K header (68.6% of known cells; else today's EDGAR SIC; the two differ in 2.4% of overlapping
  cells; 99.0% of member-months mapped). Industry score = equal-weight mean of members' close[d−21]/close[d−126] − 1
  (≥ 3 members; "Other" excluded); hold the top 6 industries, 1/6 each, equal weight inside.
- **TM-B `mom12_1_volscaled_top500`** (Jegadeesh-Titman 1993 + Barroso-Santa-Clara 2015 risk management): top 50 by
  close[d−21]/close[d−252] − 1, equal weight, exposure min(1, 20% / σ̂₁₂₆ of today's basket), rest in T-bills.

**How this differs from earlier tests:** SRS-1 (9 SPDR sector ETFs, 126-day, no skip, SPY trend filter) used broad
sectors and a market-timing filter; TM-A uses 49 fine industries (chips are their own industry), member stocks, a
1-month skip and no filter. The 2026-10-31 `momentum_12_1` row was an ungated smoke test of TM-B's *unscaled* rule
(re-run here as the `TB-unscaled` reference). C1 tested factor ETFs (vendor wrappers), `mom-qqq` (queued) is time-series
trend on QQQ. Lead-lag / customer-supplier spillover (candidate c) was skipped: the link data are paid.

## Headline (DEV, 5 bps) vs SPY

| Config | Sharpe xT-bill | SPY | CAGR | SPY | Max DD | SPY | Vol | Beta | Turnover ×/yr | Avg cash | PSR(r−SPY) | Excess %/yr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **TA-base** (L126, K6) | **0.488** | 0.565 | 10.4% | 11.1% | −41.2% | −33.8% | 23.3% | 1.00 | 10.0 | 0 | **0.51** | +0.2 |
| TA-L95 | 0.369 | | 7.4% | | −39.0% | | 23.3% | 1.01 | 11.6 | 0 | 0.29 | −2.6 |
| TA-L158 | 0.358 | | 7.2% | | −41.5% | | 23.8% | 1.02 | 8.9 | 0 | 0.30 | −2.7 |
| TA-K5 | 0.411 | | 8.5% | | −41.4% | | 23.8% | 1.00 | 10.7 | 0 | 0.40 | −1.4 |
| TA-K8 | 0.569 | | 12.3% | | −39.5% | | 22.7% | 1.02 | 8.4 | 0 | 0.65 | +1.7 |
| **TB-base** (N50, σ*20%, W126) | **0.444** | 0.565 | 9.4% | 11.1% | −37.7% | −33.8% | 23.9% | 0.90 | 6.5 | 24% | **0.46** | −0.6 |
| TB-N38 | 0.341 | | 6.7% | | −37.2% | | 23.3% | 0.88 | 6.4 | 29% | 0.30 | −3.3 |
| TB-N63 | 0.406 | | 8.3% | | −36.6% | | 23.3% | 0.91 | 6.4 | 21% | 0.39 | −1.8 |
| TB-T15 | 0.450 | | 8.1% | | −29.0% | | 18.2% | 0.68 | 5.3 | 40% | 0.30 | −3.0 |
| TB-T25 | 0.497 | | 11.6% | | −38.1% | | 26.9% | 1.01 | 6.9 | 14% | 0.61 | +2.2 |
| TB-W95 | 0.437 | | 9.2% | | −37.6% | | 23.7% | 0.89 | 6.5 | 24% | 0.45 | −0.9 |
| TB-W158 | 0.469 | | 10.0% | | −36.5% | | 23.7% | 0.90 | 6.4 | 24% | 0.50 | −0.1 |
| TB-unscaled (seen; reference) | 0.654 | | 19.1% | | −43.1% | | 33.4% | 1.15 | 7.3 | 0 | 0.86 | +10.6 |

Stress (base): TA 10 bps 0.466, 20 bps 0.424 (SPY 0.564), per-name spread model (avg cost logged) 0.396; TB 10 bps
0.431, 20 bps 0.403, spread model 0.376. Daily correlation with B1's saved DEV series: TA 0.78, TB 0.69.

Per year (excess vs SPY, pp): TA 2017 −6.5, 2018 −0.4, 2019 −8.8, 2020 +6.3, 2021 −6.3, 2022 +8.0 · TB 2017 −11.8,
2018 +1.8, 2019 −9.3, 2020 +1.2, 2021 −13.0, 2022 +14.7 · TB-unscaled 2017 −12.5, 2018 +0.6, 2019 −0.1, **2020 +53.6**,
2021 +3.1, 2022 +10.6.

## Bars (prereg §7)

| Bar | TM-A | TM-B |
|---|---|---|
| IC lag 1 mean > 0, t ≥ 2, NW t ≥ 2 | +0.017, t 0.88, NW 0.94 ❌ | +0.006, t 0.26, NW 0.30 ❌ |
| PSR(excess vs SPY) ≥ 0.80 | 0.51 ❌ | 0.46 ❌ |
| DSR > 0.95 (N = 510) | 0.031 ❌ | 0.023 ❌ |
| Hansen SPA_c, 13-config family, excess | p = 0.354 ❌ (vol-matched, report only: 0.662) | same ❌ |
| Speed limit 10 bps, excess | pre-cost excess SR 0.055 → limit 0.014 < cost 0.082 ❌ | pre-cost excess SR −0.018 ❌ |
| BHY-haircut excess Sharpe > 0 | 0.00 ❌ | −0.04 ❌ |
| Sharpe xT-bill > SPY at 20 bps | 0.424 vs 0.564 ❌ | 0.403 vs 0.564 ❌ |
| CSCV PBO < 0.5 (own grid) | 0.10 ✅ | 0.60 ❌ |
| Every neighbour PSR ≥ 0.70 | max 0.65 ❌ | max 0.61 ❌ |
| Sharpe xT-bill ≥ SPY's | 0.488 vs 0.565 ❌ | 0.444 vs 0.565 ❌ |
| **Verdict** | **FAIL** (9 of 10 bars) | **FAIL** (10 of 10) |

## Theme diagnostics (DEV, report-only; prereg §9)

Arithmetic, pre-cost attribution of the gross return; "tech" = FF-49 Chips + Hardw + Softw (15.9% of top-500 member
names; Chips alone 5.1%).

| | TA-base | TB-base | TB-unscaled |
|---|---|---|---|
| Share of gross return from tech | **45%** | 40% | 34% |
| … from Chips alone | **19%** | 13% | 12% |
| Average weight in tech / in Chips | 17% / 6.9% | 22% / 6.9% | 28% / 8.6% |
| Chips weight in the 11 "chip-leadership" months (Chips top 3 of FF-49 by 6-1 score) | **17.0%** | 11.6% | 13.4% |
| Chips weight in other months | 5.0% | 6.0% | 7.7% |
| Chips weight by year 2017 / 18 / 19 / 20 / 21 / 22 | 13.9 / 1.4 / 8.3 / 10.1 / 5.7 / 2.6% | 14.6 / 7.0 / 6.7 / 8.9 / 2.0 / 3.0% | 14.8 / 7.3 / 8.2 / 13.4 / 4.1 / 4.3% |

Chip-leadership months (decision dates): 2017-04, 2017-10, 2017-12, 2019-05, 2019-09, 2019-12, 2020-01, 2020-03,
2021-05, 2021-12, 2022-01. So the rules did lean into chips when chips led (≈ 3× their usual weight for TM-A), but
never "heavily" (no year averaged above 15%), and each rally was short: by the time a 6-month or 12-month winner
list shows chips on top, a good part of the move is over, and the late-2021/2022 tilt caught the fall.

## PRE_DEV analogues (Ken French, 1990–2015, report-only; cannot rescue a DEV fail)

| | Excess vs market %/yr | t | 1990–98 / 1999–2007 / 2008–15 | Sharpe xT-bill (mkt 0.49) | Max DD (mkt −50%) | Rule |
|---|---|---|---|---|---|---|
| TM-A: top 6 of 49 VW industries, 5-month formation, skip 1 | +2.3 | 0.96 | −3.4 / +13.0 / −3.3 | 0.52 | −53% | ❌ |
| TM-B: top momentum decile (VW, all CRSP), 20% vol-scaled | +5.4 | 2.55 | +5.5 / +9.1 / +1.2 | 0.73 | −35% | ✅ |
| Unscaled top decile | +5.8 | 2.31 | +7.2 / +9.1 / +0.5 | 0.62 | −53% | ✅ |

Industry momentum's edge before 2016 lived almost entirely in 1999–2007 (the dot-com run-up and crash). Stock
momentum's winner decile did beat the market 1990–2015 (gross of shorting, VW over all CRSP stocks incl. small caps,
10 bps), with the edge shrinking to ≈ 1 %/yr in 2008–15, and vol scaling there cut the drawdown from −53% to −35% at a
similar return. On our 2017–2022 large-cap universe that did not carry over: momentum's IC was ≈ 0 and the brake
mostly cost the 2020 rebound.

## What this means for the bot

- No slot change, nothing queued. Both rules are logged FAILs; registry N is now 510.
- The "theme" exposure Jeff is asking about is already in the core: SPY's own weights grow with the winning
  industries (cap weighting is itself a slow momentum tilt), at near-zero turnover.
- If revisited, a different hypothesis is needed (e.g. a momentum tilt *inside* a diversified sleeve with a crash
  rule keyed to market rebounds, Daniel-Moskowitz style), registered as a new trial; this DEV window is now seen for
  both rules.

Literature and grades: [strategy-evidence → Theme riding](../topics/strategy-evidence.md#theme-riding-industry-momentum-and-crash-managed-stock-momentum-2026-11-02).
