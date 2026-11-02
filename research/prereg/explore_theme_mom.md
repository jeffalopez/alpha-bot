# Pre-registration: TM-1 theme momentum (`industry_mom_top500` + `mom12_1_volscaled_top500`), EXPLORATION track

Registered: 2026-11-02 (UTC), before any result of these specs. Runner: `scripts/explore_theme_mom.py` (one run,
DEV only; the PRE_DEV checks use Ken French's public files clipped at 2015-12-31). Never touches 2023+.

**Why this exists.** Jeff (2026-11-01): a friend wins by "betting on companies in winning themes, e.g. chips while
AI grows; are we watching trends like that?" Picking "AI" or "chips" today is hindsight. The testable, mechanical
version is: **each month, buy what has been winning by industry (theme) or by stock, with no human choosing the
theme.** Two such rules from the primary literature are tested here.

**Results already seen for this idea (disclosed):**
- `momentum_12_1` top-50 of the top-500, unscaled, 5 bps, 2017-01-31 → 2022-12-30 was run on 2026-10-31 as a
  *pipeline smoke test* (Sharpe 0.68 rf=0 vs SPY 0.63, vol 33%, max DD −43%; registry rows of 2026-10-31 23:24–23:28
  and the 2026-11-02 `dq1` rerun). It was never pre-registered or gated. Its unscaled spec is therefore *seen*: it
  is re-run here only as a reference configuration (`TB-unscaled`), counted in the SPA family, and **cannot count as
  evidence**. The vol-scaled spec (TM-B) and its neighbours have not been run.
- The OSAP check (round 1) saw `Mom12m` and residual momentum gross on CRSP 1994–2015 (FAIL vs market, t 0.52) and a
  gross DEV top-quintile vol-scaled-momentum leg (`devleg_momentum_volscaled`). `quality_plus_mom` (A3) mixed 12-1
  momentum into a quality composite. None of these is TM-B (raw 12-1 return, top decile, *portfolio-level* vol scaling).
- SRS-1 (`sector_rs_rotation`, 2026-11-01): 9 SPDR sector ETFs, top 3 by 126-day return, SPY 10-month filter → FAIL.
  **TM-A differs:** (1) stock-level groups from SIC codes, 49 Fama-French industries instead of 9 broad sectors (e.g.
  "Chips" is its own industry; XLK lumps chips, software, hardware and payments); (2) one-month skip (Moskowitz &
  Grinblatt / Jegadeesh-Titman convention; SRS-1 had none); (3) no market-trend filter (SRS-1's filter, not sector RS,
  drove its PRE_DEV edge); (4) it holds the member stocks of the top industries. C1 (factor ETFs, MTUM etc.) tested
  vendor ETF wrappers, not these rules. `mom-qqq` (queued) is time-series trend on QQQ, a different object.
- "Roni's method" (quality + insider + trend) is a separate agent's study; nothing here uses quality or insider data.

Rejected candidate (c): lead-lag / theme spillover. The clean versions need customer-supplier links (Cohen-Frazzini
2008, Compustat segment files: paid) or analyst co-coverage (I/B/E/S: paid). Skipped; no trial.

## 1. Hypothesis
- **TM-A:** holding the member stocks of the 6 FF-49 industries with the best 6-1 month return (point-in-time top-500,
  monthly) earns an excess-over-SPY return with PSR ≥ 0.80 on DEV after costs. Honest prior: **probably fails** (SRS-1
  failed; industry momentum is weaker in large caps and post-2000).
- **TM-B:** the top-decile (50 of 500) 12-1 month momentum stocks, equal weight, with exposure scaled to a 20% vol
  target (rest in T-bills), beats SPY on DEV after costs (PSR ≥ 0.80). Honest prior: **coin flip at best** for raw
  return (scaling lowers average exposure); the crash protection should mostly show up as a smaller drawdown.

## 2. Causal mechanism: who pays us, and why
- Under-reaction to slowly diffusing news (Hong-Stein 1999) and industry-wide information spreading across firms
  (Moskowitz-Grinblatt 1999; Hou 2007): investors update late on a theme's winners, so winners keep winning for months.
- **Other side:** investors anchored on old prices, value/contrarian rebalancers, and those who sell winners too early
  (disposition effect, Grinblatt-Han 2005).
- Why it might fail: momentum is crowded and crash-prone (2009 and 2020-style rebounds: Daniel-Moskowitz 2016);
  long-only keeps only the winner leg (Israel-Moskowitz 2013: momentum's long side in large caps is weaker); our 7-year
  window is short.
- No conditioning on outcomes; themes are never chosen by hand.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Jegadeesh-Titman 1993 (1965–89); Moskowitz-Grinblatt 1999 (1963–95); PRE_DEV 1990–2015 check below |
| Pervasive | Asness-Moskowitz-Pedersen 2013 (8 asset classes) [B] |
| Robust | plateau below (±25% on every free parameter) |
| Investable | top-500 only, monthly; speed limit at 10 bps; stress at 10/20 bps and a per-name spread model |
| Intuitive | under-reaction (§2) |

## 4. Exact spec (frozen)
Common to both:
- **Universe:** point-in-time top-500 v2 (`load_universe(500, tag="v2")`, Alpaca, EDGAR dead tickers, `dq1` data
  fixes), −30% delisting haircut (`apply_delisting_haircut`), as LV-1. Eligible on d = member on d with a close.
- **Decisions** at each month-end close (`library.month_end_decisions`), fills at the next open, held to the next
  decision. Common evaluation window: first decision at the close of **2016-12-30** → 2022-12-30; SPY total-return
  buy-and-hold on the same dates.
- **Cash asset** `CASH` = FRED DTB3 T-bill index (`longhist.cash_index`) added as a column (never in the universe).
- **Costs:** 5 bps per side base; stress 10 and 20 bps (base configs); plus a per-name spread model row per spec:
  `costs.range_cost_bps(k=0.10, window=21, floor_bps=5)` (the SM-1 model with a 5-bps floor for large caps).

**TM-A `industry_mom_top500`** (`strategies/explore_theme_mom.py::IndustryMomentumTop500`):
- Industry: Fama-French 49 (`data/ff49.py`, French's `Siccodes49`), from the **point-in-time SIC** in the latest 10-K
  header available on d (acceptance + 1 day, ≤ 456 days old; `data/geo.load_hq`, `filing_text.lazy_prices_panel`);
  where no header is available, the current EDGAR SIC (disclosed share). Unknown SIC → not eligible. "Other"
  ("Almost Nothing") excluded.
- Member formation return close[d−21] / close[d−L] − 1 (session rows); industry score = equal-weight mean over its
  eligible members with a formation return; industries with < 3 such members skipped (fixed, not free).
- Hold the top K industries, 1/K each, split equally among the counted members. No buffer, no caps.

| Free parameter | Value | Source |
|---|---|---|
| L (formation, sessions) | 126 (6 months, skip 1 month fixed) | Moskowitz-Grinblatt 1999 headline 6-month formation |
| K (industries held) | 6 (≈ 15% of ~40 usable industries) | MG hold the top 3 of 20 (15%) |

**TM-B `mom12_1_volscaled_top500`** (`...::VolScaledMomentumTop500`):
- Score close[d−21] / close[d−252] − 1; hold the top N, equal weight.
- Exposure e = min(1, σ* / σ̂): σ̂ = annualized std of the equal-weight basket of *today's* N names over the last W
  daily returns ending at d (≥ 80% of W present, else no position that month). 1 − e in `CASH`. No leverage.

| Free parameter | Value | Source |
|---|---|---|
| N | 50 (top decile of 500) | Jegadeesh-Titman decile convention |
| σ* (target vol) | 0.20 | ≈ long-run vol of a long-only large-cap winner decile (market ≈ 15–16%, winner beta ≈ 1.2); BSC use 12% for long-short WML |
| W (vol window, sessions) | 126 | Barroso & Santa-Clara 2015: 6-month realized variance |

Lookback 252 and skip 21 are fixed (Jegadeesh-Titman / Asness 12-1 convention).

## 5. Plateau (±25%, one at a time)
- TM-A: L ∈ {95, 158}; K ∈ {5, 8} (6 × 0.75 = 4.5 → 5, 6 × 1.25 = 7.5 → 8). 4 neighbours.
- TM-B: N ∈ {38, 63}; σ* ∈ {0.15, 0.25}; W ∈ {95, 158}. 6 neighbours.
- Reference (seen, counted, not evidence): `TB-unscaled` = TM-B base with σ* = none (exposure 1).
Family for SPA: all **13** configurations at 5 bps (5 TM-A + 7 TM-B + 1 reference).

## 6. Primary metric
PSR of daily (strategy − SPY) returns on DEV, same window. Secondary: Sharpe in excess of T-bills, CAGR, max drawdown,
turnover, per-year table, correlation with B1.

## 7. Pass bars (per spec, all must hold, base config at 5 bps unless stated)
1. Monthly cross-sectional IC of the score (lag 1, next-open entry): mean > 0, t ≥ 2 and Newey-West(3) t ≥ 2.
2. PSR(excess vs SPY) ≥ 0.80.
3. DSR > 0.95 with N = the whole registry (486 trials before this run).
4. Hansen SPA_c over the 13-config family, excess mode: p ≤ 0.10.
5. Carver speed limit at 10 bps, excess basis.
6. Harvey-Liu BHY-haircut excess Sharpe > 0.
7. Sharpe in excess of T-bills > SPY's at 20 bps.
8. CSCV PBO < 0.5 over the spec's own grid (5 or 7 configs).
9. Every plateau neighbour PSR(excess) ≥ 0.70.
10. Sharpe in excess of T-bills ≥ SPY's (base, 5 bps).

## 8. Data windows
- **DEV** 2016-01-01 → 2022-12-31: everything above.
- **PRE_DEV (report-only robustness, Ken French public data, 1990-01 → 2015-12, clipped in code):**
  - TM-A analogue: 49 value-weighted industry portfolios (monthly); score at end of month t = cumulative return of
    months t−5..t−1 (skip month t); hold the top 6 equal weight next month; 10 bps × turnover; vs the French market
    (Mkt-RF + RF).
  - TM-B analogue: top momentum decile (`10_Portfolios_Prior_12_2_Daily`, value-weighted, "Hi PRIOR"), exposure
    min(1, 0.20 / σ̂₁₂₆) on that portfolio's own trailing 126 daily returns, set at each month end, rest at RF;
    10 bps × |Δexposure|; vs the market. Also the unscaled decile.
  - Rule (report-only, cannot rescue a DEV fail): excess vs market > 0 with t ≥ 2 over 1990–2015 and > 0 in ≥ 2 of
    3 sub-periods (1990–98, 1999–2007, 2008–15).
- **Holdout:** not touched. A DEV pass only earns a candidate entry in `research/QUEUE.md` for the forward-exam
  process (no slot wiring).

## 9. Theme diagnostics (report-only, DEV, base configs)
- Share of the gross DEV return from tech (FF-49 Chips + Hardw + Softw) and from Chips alone: Σ_t Σ_i∈group
  w_{i,t−1} r_{i,t} / Σ_t Σ_i w_{i,t−1} r_{i,t} (arithmetic attribution, close-to-close, pre-cost).
- Average weight in Chips and in tech, per calendar year, and during the DEV months when the Chips industry
  (equal-weight top-500 members) was in the top 3 of FF-49 industries by trailing 6-1 month return.

## 10. Trial accounting
Rows: 2 IC rows + 13 family rows at 5 bps (`exploration`) + 2 × 3 stress rows (10, 20 bps, spread model; `stress`)
+ PRE_DEV 3 rows (`robustness_predev`) = **24 rows**. Logged only at the end of the single run.

## Amendment A (2026-11-02, after the `--dry` coverage check, before any return statistic)
- The `--dry` check printed only coverage counts: TM-B has **no score at 2016-12-30** (the Alpaca panels start
  2016-01-04, so a 252-session lookback first exists at the 2017-01-31 decision). The common evaluation window for
  all 13 configurations therefore starts at the close of **2017-01-31** (→ 2022-12-30), the same first decision as
  the 2026-10-31 smoke test.
- Industry coverage (from `--dry`, disclosed): 99.0% of member-month cells have a known FF-49 industry; 68.6% of the
  known cells use a point-in-time 10-K-header SIC, the rest today's EDGAR SIC (mostly 2016 dates before a cached
  header, and 20-F/40-F filers with no 10-K); where both exist, the point-in-time industry differs from today's in
  2.4% of cells.
- Nothing else changes.
