# LV-1 `lowvol_top500`: results (EXPLORATION, DEV only, run once 2026-11-01)

Pre-registration: `research/prereg/explore_lowvol_top500.md` (Amendment A = frozen spec, committed in ce5ba96
before any run). Runner: `scripts/explore_lowvol_top500.py` (single run; full output saved in
`~/alpha-bot/data/cache/explore/lowvol_top500_results.pkl`). Registry: 10 rows (`lowvol_top500_ic` +
7 × `lowvol_top500` at 5 bps `exploration` + 2 `stress`). No 2023+ data touched; no PRE_DEV (no
point-in-time pre-2016 stock universe, Amendment A.9).

**Verdict: FAIL** (9 of 13 bars fail). Not promising. No slot change.

## Setup

Point-in-time top-500 v2 (Alpaca, 1,223 instruments incl. EDGAR dead tickers, −30% haircut on 11 failed
delistings). Lowest-vol 100 by 252-day daily-return std, keep while rank ≤ 150, equal weight, monthly,
next-open fills, 5 bps. Common window: decision 2016-12-30 → 2022-12-30 (6 years; the data start in
2016 leaves no 252-day vol before late 2016). SPY buy-and-hold on the same dates.

## Headline (base, 5 bps) vs SPY

| | LV-1 | SPY |
|---|---|---|
| Sharpe in excess of T-bills (DTB3) | **0.609** | 0.578 |
| Sharpe, rf = 0 | 0.683 | |
| CAGR | 10.53% | 11.17% |
| Max drawdown | **−35.7%** | −33.8% |
| Volatility | 16.7% | |
| Beta to SPY | 0.77 | 1 |
| Ulcer index | 0.064 | 0.080 |
| Downside capture | 0.65 | 1 |
| Turnover (×/yr, two-sided) | 1.40 | |
| PSR of daily excess over SPY | 0.38 | |
| Ann. Sharpe of (LV-1 − SPY) | −0.12 | |
| Daily corr. with B1 (saved DEV series) | 0.77 | |

Per year (return, base 5 bps):

| Year | LV-1 | SPY | Excess |
|---|---|---|---|
| 2017 | +18.3% | +20.9% | −2.6 pp |
| 2018 | −0.9% | −4.5% | +3.7 pp |
| 2019 | +27.6% | +31.1% | −3.6 pp |
| 2020 | +2.2% | +18.5% | **−16.2 pp** |
| 2021 | +24.4% | +28.6% | −4.2 pp |
| 2022 | −4.2% | −18.2% | **+13.9 pp** |

IC (−vol vs next-month open-to-open return, 71 months): mean +0.022, t 0.73, NW(3) t 0.73, hit rate 49%.
By year: 2020 −0.16 (t −2.5), 2021 +0.14, 2022 +0.11, others ≈ 0.

## Plateau and stress (5 bps unless noted)

| Config | xT-bill Sharpe | CAGR | Max DD | Turnover | PSR(excess) |
|---|---|---|---|---|---|
| base (L252, N100, X150) | 0.609 | 10.5% | −35.7% | 1.40 | 0.38 |
| L189 | 0.613 | 10.5% | −35.1% | 1.53 | 0.38 |
| L315 | 0.611 | 10.6% | −35.3% | 1.24 | 0.38 |
| N75 (X112) | 0.570 | 9.7% | −35.5% | 1.56 | 0.32 |
| N125 (X188) | 0.642 | 11.2% | −35.6% | 1.22 | 0.45 |
| X113 | 0.639 | 11.0% | −35.2% | 1.89 | 0.42 |
| X188 | 0.613 | 10.6% | −35.7% | 1.05 | 0.39 |
| base @10 bps | 0.603 | 10.4% | −35.7% | | 0.37 |
| base @20 bps | 0.595 (SPY 0.577) | 10.3% | −35.7% | | 0.36 |

A flat plateau (no spike), but flat at "≈ SPY's Sharpe, lower return, no smaller drawdown".

## Bars (prereg §7 + Amendment A)

| Bar | Result | Pass |
|---|---|---|
| PSR(excess vs SPY) ≥ 0.80 | 0.38 | ❌ |
| DSR > 0.95 (N = 318 registry trials) | 0.02 | ❌ |
| Hansen SPA_c vs SPY, 7-config family, excess | p = 1.00 (rf-financed vol-matched, report only: 0.39) | ❌ |
| Speed limit 10 bps, absolute | cost 0.008 ≤ 0.172 | ✅ |
| Speed limit 10 bps, excess | pre-cost excess SR < 0 | ❌ |
| BHY-haircut excess Sharpe > 0 | −0.12 | ❌ |
| xT-bill Sharpe > SPY's at 20 bps | 0.595 vs 0.577 | ✅ |
| CSCV PBO < 0.5 | 0.49 | ✅ (barely) |
| IC lag-1 mean > 0, t ≥ 2, NW t ≥ 2 | +0.022, t 0.73 | ❌ |
| xT-bill Sharpe ≥ SPY's | 0.609 vs 0.578 | ✅ |
| Max DD ≤ 0.85 × SPY's | 35.7% vs 28.7% allowed | ❌ |
| Every neighbour PSR ≥ 0.70 | max 0.45 | ❌ |

## Reading

- The book is a lower-beta (0.77) version of SPY with about the same risk-adjusted return. The +0.03
  Sharpe edge is far inside the noise (Sharpe SE ≈ 0.41 over 6 years).
- The thesis "smaller drawdowns" failed where it mattered: in the 2020 crash the low-vol names (utilities,
  REITs, staples, insurers) fell as much as SPY (−35.7% vs −33.8%) and then lagged the tech-led recovery
  (−16 pp in 2020). It helped in the slow 2022 rate bear (+14 pp). That is a rates/sector tilt, not a
  reliable crash hedge, consistent with the prior ("lower-beta effect, not alpha").
- No cross-sectional signal: IC ≈ 0, t 0.7.
- Correlation 0.77 with B1, so it is not a diversifying second sleeve either.

## Limitations

- 6-year window, one regime mix; no PRE_DEV (no point-in-time stock universe before 2016), so even a pass
  could not have been promoted.
- Flat 5 bps costs (large caps; turnover is low, so costs barely matter: 20 bps costs 0.014 Sharpe).
- Delistings: standard −30% haircut rule, no EDGAR merger override (conservative).
- Sector-cap variant not run (pre-declared), so sector concentration is part of the result.
- The IC drops names delisted before the next open (mild optimism; irrelevant at IC ≈ 0).
