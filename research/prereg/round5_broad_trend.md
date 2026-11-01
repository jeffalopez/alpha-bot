# Pre-registration: R5-1 `broad_trend_sleeve` (+ secondary `b1_broad_blend`) (CONFIRMATION track)

Registered: 2026-10-31, **before any run** of a broad trend sleeve on any window. Results seen so far
for this idea: none for the broad universe. Prior exposure to disclose:
- The R3-2 `etf_trend_sleeve` (SPY, EFA, IEF, TLT, GLD, DBC; the comparator here) was run on PRE_DEV
  2007-02-28 → 2015 (Sharpe 0.82, max DD −9.2%), PRE_DEV 2003+ (0.96) and DEV (0.75, −6.3%), and the
  R3-2 blend with B1 at 70/30 risk (PRE_DEV 0.79, DEV 0.90). Its 2008-01 → 2015 numbers have **not**
  been computed.
- Informal DEV correlations of GLD/IEF/DBC/EFA with B1 (RESEARCH.md → Macro, cross-asset). No trend
  rule was ever run on the 27 ETFs added here (country, sector, credit, TIPS, silver, USD, small/mid
  cap, Nasdaq-100, short Treasuries).
- Before this file was written, only **inception dates and data-quality counts** (first bar,
  calendar gaps, zero-volume bars, |daily move| > 12% prints) were looked at for the added ETFs,
  to fix the universe. No return, Sharpe or trend statistic was computed.
- DEV has been used heavily for R3-2, so DEV is a non-inferiority check only, not evidence.

Sources: Grinold & Kahn fundamental law (IR ∝ IC·√breadth); Moskowitz-Ooi-Pedersen (2012) TSMOM;
Hurst-Ooi-Pedersen (2017) "A Century of Evidence on Trend-Following" (trend Sharpe rises with the
number of markets); Carver, *Systematic Trading* and the qoppac handcrafting posts (risk weights);
Faber GTAA (13-ETF version). See RESEARCH.md → Books, Timing/allocation, Round 3.

## 1. Hypothesis
Holding the R3-2 trend rule and parameters fixed, widening the universe from 6 to **33 US-listed
ETFs in 9 asset groups**, risk-budgeted equally across groups (Carver handcrafting), raises the
trend sleeve's Sharpe on **PRE_DEV 2008-01 → 2015-12** by **≥ +0.05** (expected +0.05 to +0.15;
the fundamental law with ~4 → ~6 effective independent bets gives ≈ +15–20% before the correlation
of the equity groups, which eats part of it) at 5 and 10 bps, without a materially deeper drawdown
and while staying a diversifier for B1 (daily ρ < 0.5). Monthly, long-only, unlevered.

## 2. Causal mechanism: who pays us, and why
- Same premia as R3-2, collected only while each trends: equity risk premium, term premium,
  gold/commodity hedging demand, plus **credit spread premium** (LQD/HYG), **inflation-protection
  demand** (TIP), and **USD safe-haven flows** (UUP) in risk-off episodes.
- Trend premium: under-reaction and slow-moving capital (central-bank smoothing, slow institutional
  rebalancing, commodity hedgers, country/sector flows that move over months). More markets = more
  independent trends to catch (Hurst-Ooi-Pedersen; Grinold-Kahn breadth).
- **Who is on the other side:** the same as R3-2 (investors who rebalance against trends, forced
  de-risking in crises, hedgers paying for insurance), now across countries, sectors and credit.
- What would make it disappear: if the added markets are mostly the same bet (equity beta, whose
  trends are highly correlated across countries/sectors), breadth adds little; trend-premium decay
  in the 2010s; stock–bond correlation turning persistently positive.
- **Honest prior:** 5 of the 9 groups are equity-like (US equity, international developed,
  emerging, US sectors, real estate), with pairwise correlations ≈ 0.7–0.9, so the effective number
  of independent bets rises far less than 6 → 33. Clearing +0.05 is roughly a coin flip.
- No conditioning on outcomes: universe, groups and weights are fixed below from inception dates and
  a structural asset-class taxonomy, not from returns.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | TSMOM positive in every decade since 1880 (Hurst-Ooi-Pedersen 2017); R3-2 passed PRE_DEV |
| Pervasive | Equities, bonds, commodities, currencies, across 58 markets (Moskowitz-Ooi-Pedersen 2012) |
| Robust | Four lookbacks averaged; equal risk by construction; nothing estimated from returns except trailing vols |
| Investable | 33 liquid US ETFs, monthly; expected turnover 3–6×/yr (speed limit below); fractional shares needed for small accounts |
| Intuitive | Hold what's going up, across more markets, each group given the same risk; T-bills otherwise |

## 4. Exact spec (frozen)
**Universe (33 ETFs, 9 groups; inceptions verified from Yahoo first bars on 2026-10-31):**

| Group | ETFs (first Yahoo bar) |
|---|---|
| `us_equity` | SPY (1993-01-29), QQQ (1999-03-10), IWM (2000-05-26), MDY (1995-05-04) |
| `intl_developed` | EFA (2001-08-27), EWJ, EWG, EWU, EWC, EWA (all 1996-03-18) |
| `emerging` | EEM (2003-04-14), EWZ (2000-07-14), FXI (2004-10-08) |
| `us_sectors` | XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY (all 1998-12-22) |
| `real_estate` | VNQ (2004-09-29) |
| `treasuries` | SHY, IEF, TLT (2002-07-30), TIP (2003-12-05) |
| `credit` | LQD (2002-07-30), HYG (2007-04-11) |
| `commodities` | GLD (2004-11-18), SLV (2006-04-28), DBC (2006-02-06) |
| `usd` | UUP (2007-03-01) |

- Every requested ETF starts before the 2007-06 cutoff; **none dropped or replaced**. HYG and UUP
  start in 2007, so they become eligible only after 252 sessions (UUP at the 2008-02-29 month-end,
  HYG at 2008-04-30); until then `credit` = LQD alone and `usd` has no eligible asset (8 groups).
- Real estate: **VNQ** (not IYR; both qualify). Chosen before any run for its lower fee (0.12% vs
  0.39%) and because it is already cross-checked against Alpaca (RESEARCH.md → Long price history).
- Excluded by inception: XLRE (2015), XLC (2018). The original nine Select Sector SPDRs only.
- Data: `data/longhist.py` (Yahoo total return, own dividend adjustment, holdout refusal),
  **`extend=False`** (no proxies: every ETF has real history before the window's warm-up starts),
  cash = `CASH` (FRED DTB3 T-bill index) in backtests; **BIL** for live.

**Signal (identical to R3-2, `round3.trend_on`):** at each month-end close, for each ETF,
on = 1 if mean over h ∈ {21, 63, 126, 252} sessions of (ETF total return over h − CASH return over
h) > 0, else 0. Undefined (ETF not eligible) until all four horizons exist.

**Inception handling:** an ETF is eligible on a decision date iff its signal is defined (≥ 252
sessions of its own history), its 63-session vol is defined and > 0, and it has a close that day.
Before that its weight is 0 and it does not count in its group. A group with no eligible ETF gets
no budget (G counts groups with ≥ 1 eligible ETF).

**Weights (Carver handcrafting on vol-normalized assets, no correlation adjustment):**
- σᵢ = 63-session realized vol of daily total returns (annualized), as R3-2.
- Risk weight of eligible ETF i in group g: rᵢ = 1/G × 1/n_g (equal risk across groups, equal risk
  within a group). Capital base bᵢ = (rᵢ/σᵢ) / Σⱼ(rⱼ/σⱼ) over eligible ETFs. Equivalently:
  inverse-vol (63d) within each group, and group capital ∝ 1 / (harmonic-mean vol of its eligible
  ETFs), so every group has the same standalone risk Σ_{i∈g} bᵢσᵢ.
- Sleeve weight = bᵢ × on_i; the weight of every "off" ETF goes to CASH (not redistributed). Gross ≤
  1, long-only. If each ETF were its own group this is exactly R3-2's inverse-vol rule.
- Rebalance monthly: decide at the last session's close, fill at the next open (vector engine,
  engine band 0.002, as round 3).

**Secondary (counted): `b1_broad_blend`** = B1 (`spy_voltarget`, unchanged) + the broad sleeve at
handcrafted **70/30 risk weights**, implemented exactly as R3-2's `b1_trend_blend` with only the
sleeve swapped: B1 capital share a = (0.7/σ_B1)/(0.7/σ_B1 + 0.3/σ_S), σ = trailing 252-session
realized vol (≥ 126 obs) of each sleeve's own causal simulated (5 bps) daily returns, set at
month-ends; trade days = month-ends ∪ B1's exposure-change days.

**Free parameters: 3, all inherited from R3-2 (none chosen here):**

| Parameter | Value | Source |
|---|---|---|
| Sleeve vol window | 63 sessions | R3-2 (`etf_trend_sleeve`) |
| Blend risk split | 70% B1 / 30% sleeve | R3-2 (`b1_trend_blend`) |
| Blend vol window | 252 sessions (≥ 126) | R3-2 |

Lookbacks 1/3/6/12 months and monthly rebalancing are literature defaults (MOP, HOP). The group
taxonomy is structural (asset class), fixed by the brief before any data were seen; it is a design
choice, disclosed here, not a tuned parameter.

- Costs: 5 bps base; 10 and 20 bps stress.
- Code: `strategies/round5.py::BroadTrendSleeve` (`broad_trend_sleeve`), `::B1BroadBlend`
  (`b1_broad_blend`); runner `scripts/round5_trials.py --log` (one run).

## 5. Plateau test
Not run: every parameter is inherited from R3-2 and the hypothesis is about breadth, not
parameters. **No variants**: no other groupings, nested groups, universes, vol windows, risk splits
or IYR-for-VNQ swap. One run each.

## 6. Primary metric
Sharpe (rf = 0, house convention) of `broad_trend_sleeve` minus Sharpe of the R3-2
`etf_trend_sleeve`, same window, costs and engine (the R3-2 sleeve re-run on its own registered
data: SPY/EFA/IEF/TLT/GLD/DBC + CASH, longhist `extend=True`). Secondary: max DD, CAGR, vol,
turnover, correlation with B1 and SPY, group contributions, crisis returns. SPY buy-and-hold over
the same dates is reported next to everything.

## 7. Pass bars (all must hold; decided now)
On **PRE_DEV 2008-01-02 → 2015-12-31** (first session ≥ 2008-01-01; weights causal on all history
≤ the window end, forced initial decision on the first session):
1. Sharpe(broad) ≥ Sharpe(R3-2 sleeve) + 0.05 **at 5 bps and at 10 bps**.
2. Max DD(broad) no more than 3 pp deeper than the R3-2 sleeve's (signed: DD_broad ≥ DD_R3-2 − 0.03)
   at 5 and at 10 bps.
3. Daily-return correlation, broad sleeve vs B1 (5 bps, same window), < 0.5.
4. **Carver speed limit** (`validation.speed_limit_from_returns`, `basis="absolute"`: a diversifying
   sleeve, not an excess-return claim) at 10 bps, on the 5-bps PRE_DEV run.

Plus:
5. **DEV non-inferiority** (2016-01-04 → 2022-12-30, 5 bps): Sharpe(broad) ≥ Sharpe(R3-2 sleeve) − 0.10.

**Reported, not bars** (CLAUDE.md §6 gates; the sleeve is not an excess-return claim): Hansen SPA
vs SPY on daily excess returns over the family {broad sleeve, broad blend, R3-2 sleeve, R3-2 blend,
B1} on the PRE_DEV window (excess and vol-matched modes), PSR of excess vs SPY, DSR with
N = `trial_stats()`.

**Secondary comparison (counted, not part of PASS):** `b1_broad_blend` vs the R3-2 `b1_trend_blend`
on the same windows. Secondary bar, decided now: Sharpe(broad blend) > Sharpe(R3-2 blend) at 5 and
10 bps on PRE_DEV, and DEV Sharpe(broad blend) ≥ DEV Sharpe(R3-2 blend) − 0.10. B1 alone is
reported alongside.

**Reported regardless:** per-group contributions (average capital, approximate risk share, return
contribution, time "on"), turnover, crisis returns: calendar 2008, 2011, 2015, 2020, 2022, 2018-Q4
(2018-10-01 → 12-31), and the `backtest/stress.py` episode windows (2011-08, 2015-08, 2018-Q4,
COVID 2020-02-19 → 03-23, 2022 bear).

## 8. Data windows
- **PRE_DEV primary:** 2008-01-02 → 2015-12-31 at 5 / 10 / 20 bps. (HYG and UUP enter in 2008.)
- **DEV:** 2016-01-04 → 2022-12-30 at 5 / 10 / 20 bps; non-inferiority only.
- **Comparators** on identical windows and costs, logged as `rerun` (identical registered specs):
  R3-2 sleeve, R3-2 blend, B1.
- **Crash rehearsal** (`backtest/stress.py`, report only, not trials, nothing logged): 1980 → 2022
  on longhist `extend=True` (existing `PROXIES` only, so SPY/IWM reach 1980 and the rest enter as
  their own or proxy history allows), synthetic shocks on the equity ETFs.
- **Holdout:** not part of this registration. A holdout look needs its own registration after
  this one passes, and would be counted after the earlier looks.

## 9. Track
Confirmation. If it passes: a holdout look (own registration) → ≥ 3 months of paper incubation
before any capital, and it would replace (not add to) the R3-2 sleeve inside the core portfolio only
through a new registration.

## 10. Trial accounting
Trials (counted): broad sleeve × {PRE_DEV, DEV} × {5, 10, 20 bps} = 6, broad blend × same = 6 →
**12 trials**. Comparators: R3-2 sleeve, R3-2 blend, B1 × {PRE_DEV, DEV} × {5, 10, 20} = **18
`rerun` rows**. 30 registry rows, every one with daily returns saved.
