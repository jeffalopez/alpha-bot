# Pre-registration: EFR-1 ETF creation/redemption flow reversal on the Select Sector SPDRs (EXPLORATION)

Registered: 2026-11-19 (UTC), **before any return of this rule was computed or read** (only file coverage and
share-count integrity were inspected: first/last dates, row counts, split-like jumps, TNA consistency; §4 I1-I2).
Registry N = 729 by `trial_stats()` at registration. Family tag: `etf_flow_reversal`. Track: exploration (no holdout
look; the holdout 2023-01-01 → is not touched in any form: prices and share files are clipped at 2022-12-31 on load,
and the raw workbooks, which run to today, were deleted from the cache after clipping).
**Results seen so far for this idea:** none by us. Related and seen: SRS-1 sector relative-strength rotation (FAIL on
DEV, `explore_sector_rs_rotation.md`): same 9 funds, a different signal (price momentum, not share counts).

This file has **no runner front-matter on purpose** (as LH and P7): `research/runner.py` cannot inject share counts
into a strategy. `scripts/etf_flow_reversal.py` applies the runner's rules itself: it refuses unless this file and
the script are committed and clean and src/ has no uncommitted tracked changes; it locks this file's sha256 in
`research/prereg_runs.csv` on the first run (any later edit → refused; a re-run logs `kind="rerun"`); it sets
`ALPHA_BOT_RESEARCH_ONLY=1`; it refuses any row ≥ 2023-01-01. It computes everything first, then logs, then prints.

## 1. Hypothesis
Each month-end, holding 50% SPY + 50% equally in the 3 of the 9 original Select Sector SPDRs (XLB XLE XLF XLI XLK
XLP XLU XLV XLY) with the largest 1-month relative share-count decline (net redemptions) beats SPY buy-and-hold after
10 bps costs over 2006-08 → 2022-12. Expected size, honestly: ≈ 0 to +1 pp/yr on the 50% sleeve. **Prior: probably
fails** (below).

## 2. Causal mechanism: who pays us, and why
- Brown-Davies-Ringgenberg (RF 2021; 2017 draft read 2026-11-18, [B]): an ETF's month-t share growth = net
  creations by authorized participants = a measure of *non-fundamental demand*. Prices overshoot with it and reverse
  over the next 1-3 months; decile sorts of 1,707 US ETFs (2007-16) on monthly % share change: lowest-flow minus
  highest-flow ≈ 1.1-2.0%/month.
- Who pays: flow-chasing ETF investors (in aggregate they underperform the funds' own buy-and-hold, per BDR), and
  the price pressure of AP hedging/creation baskets on the underlying stocks.
- **Why the prior is low** (from the same paper, Table 7): the effect is driven by levered/inverse ETFs; unlevered
  funds' D1 − D10 is ≈ 0.19%/month; the *sector-equity* interaction terms (D1 × Sector −0.68, D10 × Sector +1.02)
  roughly cancel the base effect for sector ETFs. Nine mega-liquid SPDRs with tight arbitrage are the least likely
  place for it. Also published (2021) and arbitrage-able by anyone reading the issuer's daily file.
- What would kill it: flows that are fundamental (sector news) rather than noise; arbitrage by sector-rotation
  desks; the overlay's sector bets swamping a tiny reversal.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | BDR 2007-16 sub-samples 2007-11 and 2012-16 both significant for the broad panel [B]; nothing pre-2007 |
| Pervasive | Stocks (via ETF ownership) and ETFs; weaker in sector ETFs (BDR Table 7) [B] |
| Robust | Plateau on lookback (16/26) and top_k (2/4); lag-2 timing check |
| Investable | 10 liquid ETFs, monthly; speed-limit bar at 10 bps |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Universe:** the 9 original Select Sector SPDRs, fixed ex ante (all trading since 1998-12, none closed: no
  survivorship choice). XLRE (2015-10) and XLC (2018-06) are excluded: launched mid-sample, and their seed/carve-out
  share growth is mechanical, not demand.
- **Data:** prices = longhist Yahoo total-return bars (`extend=False`) + CASH (FRED DTB3); shares = State Street
  NAV-history workbooks (`data/ssga_shares.py`), history from 2006-05-31, **current (revised) issuer history, not an
  as-of archive** (forward archive G5 starts 2026-11 and will show restatements).
- **Timing (point-in-time, established from the source):** the workbook's HTTP Last-Modified on 2026-11-18 was 06:01
  UTC (01:01 ET) with newest row 2026-11-17; a fetch at 23:04 ET on 11-18 still showed 11-17. So a row dated t is
  public before the open of t+1, never during t. Rule: the decision at the close of d uses rows dated ≤ the previous
  trading session (`lag` = 1); fill at the next open (d+1). The row dated t may itself reflect T+1 accounting of
  orders placed t−1 (BDR §2): that makes the signal staler, never earlier. A lag-2 run checks timing sensitivity.
- **Integrity rules (decided from the inspection, before any return):** I1: no split/re-basing in 2006-22 (no day
  with |Δln shares| > 0.20 and |Δln NAV| > 0.15 in any fund; shares and NAV continuous). I2: 2014-10-07 is a broken
  row in every fund (TNA ≠ NAV × shares by up to 90%, share spikes that reverse the next day), and XLB/XLF/XLY have
  further one-day share spikes in 2006-09 (small funds then). Point-in-time cleaning: drop any row whose own
  |TNA / (NAV × shares) − 1| > 1%, then use the median of each fund's last 3 valid rows (a one-day spike never moves
  it; uses rows dated ≤ the row's own date only). Rows older than 7 calendar days are not carried forward.
- **Signal:** flow_i(d) = ln S_i(d−1) − ln S_i(d−1−L) with L = 21 sessions (1 month).
- **Portfolio:** at each month-end close: 50% SPY + 50%/k in each of the k = 3 sectors with the lowest flow (ties:
  fixed ticker order); fewer than k valid flows → 100% SPY. Held to the next month-end, fill at the next open. Long-
  only, no leverage, weights sum to 1. Sleeve 50% is a fixed design constant, **not** a free parameter: every gate
  below (excess PSR, SPA t-stat, excess speed limit) is invariant to scaling the sleeve, so it only sets the dollar
  size of the bet (half SPY keeps the drawdown near SPY's, Jeff's goal).

| Parameter | Value | Source |
|---|---|---|
| lookback L | 21 sessions | BDR sort on monthly share change (1 month), not tuned |
| top_k | 3 | tercile of 9 (as SRS-1), not tuned |

- Costs: 10 bps per side (gate and headline; ≥ the 5 bps floor for very liquid ETFs); stress 5 and 20 bps.
- Code: `strategies/etf_flow_reversal.py::FlowReversalTilt`, `data/ssga_shares.py`, `scripts/etf_flow_reversal.py`.

## 5. Plateau test (±25%)
L 16 / 26 and k 2 / 4 on the primary window at 10 bps, logged, and in the SPA family. Bar B6 below.

## 6. Primary window and metric (decided now, with the reason)
**Primary = POOLED 2006-08-01 → 2022-12-30 (16.4 years)**, the whole pre-holdout span with share data. Why not DEV
alone: the G3 gate-power study (`research/results/gate_power_2026-11.md`) shows 7 years of DEV detect a +1 pp/yr
edge only ≈ 27% of the time; small-edge return claims are judged on the longest history (ISSUES.md 2026-11-18). No
parameter is fitted on either sub-window (both values are literature/ex-ante defaults, frozen here before any return),
so DEV's design role is unused and pooling loses nothing. The two regimes are still required to agree in sign (B5):
**PRE_DEV 2006-08-01 → 2015-12-31** and **DEV 2016-01-01 → 2022-12-30**. Benchmark: SPY buy-and-hold total return on
exactly the same dates, same cost model. Metric: daily excess-over-SPY returns (PSR, SPA), plus CAGR, Sharpe vs
T-bills, max DD, turnover, per-year table.

## 7. Pass bars (all must hold; decided now)
- B1 Hansen SPA (SPA_c, stationary bootstrap, 5,000 draws, seed 0) vs SPY on excess returns over the family {base,
  L16, L26, K2, K4}, POOLED @10 bps: p ≤ 0.10.
- B2 Carver speed limit at 10 bps, excess basis, POOLED: passes.
- B3 PSR of daily excess over SPY ≥ 0.80, POOLED @10.
- B4 Sharpe in excess of T-bills > SPY's at 20 bps, POOLED.
- B5 Annualized excess > 0 in both PRE_DEV and DEV @10.
- B6 Every plateau neighbour: annualized excess > 0 and PSR ≥ 0.70, POOLED @10.
- B7 Lag-2 version: annualized excess > 0, POOLED @10.
- B8 Base beats the equal-weight-sector control (50% SPY + 50%/9 in every sector, monthly) on annualized excess,
  POOLED @10 (the flow signal, not a plain sector tilt, must carry the result).
- B9 Max drawdown no deeper than SPY's + 2 pp, POOLED @10.
- DSR with N = the full registry is **reported, not a bar**: the DSR variance is dominated by intraday rows and the
  rule fix is open (ISSUES.md → Ops "DSR variance"); SPA over the family plus B5-B8 carry the multiple-testing load.
- **Too-good trigger:** annualized excess > 3 pp/yr on the 50% sleeve (≈ 6 pp on a full rotation, well above BDR's
  sector-ETF estimate) or SPA p < 0.01 → verdict `AUDIT`: no claim until the share timing (lag-0 placebo vs lag-1 vs
  lag-2), carve-out months (2016-09/10 XLRE spin-off from XLF; 2018-09/10 XLC carve-out from XLK/XLY) and price/
  share alignment are audited by hand.
- Verdict wording (G3 rule): FAIL with 0 < annualized excess < 2 pp/yr = "underpowered", not "no edge".
- Diagnostics (report only, not bars): monthly cross-sectional rank IC of −flow vs next-month sector return (mean,
  t); share of the base excess earned in the carve-out months; the lag-0 placebo (uses the row dated d, which is not
  public at d: a look-ahead benchmark for timing sensitivity, never a candidate).

## 8. Data windows
POOLED 2006-08-01 → 2022-12-30 (primary), PRE_DEV 2006-08-01 → 2015-12-31, DEV 2016-01-01 → 2022-12-30. The first
decision (2006-07-31) has valid flows for every config (shares from 2006-05-31; L ≤ 26 + lag ≤ 2 + 3-row median).
Nothing on or after 2023-01-01. No holdout look (a pass leads to a separate reviewed "advance to paper" step).

## 9. Track
Exploration. A pass would be a candidate for a new confirmation prereg + paper incubation, never a direct slot change.

## 10. Trial accounting
12 registry rows: POOLED @10 base + 4 plateau (5, `exploration`); POOLED base @5 and @20 (2, `stress`); PRE_DEV base
@10 (`robustness_predev`); DEV base @10 (`exploration`); POOLED @10 lag-2, lag-0 placebo, EW-sector control (3,
`robustness`). All 12 count as trials (N 729 → 741).
