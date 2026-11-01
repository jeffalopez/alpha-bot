# SRS-1 `sector_rs_rotation`: results (EXPLORATION, DEV + PRE_DEV, run once 2026-11-01)

Pre-registration: `research/prereg/explore_sector_rs_rotation.md` (Amendment A = frozen spec, committed in
ce5ba96 before any run). Runner: `scripts/explore_sector_rs.py` (single run; output in
`~/alpha-bot/data/cache/explore/sector_rs_results.pkl`). Registry: 11 rows (8 `exploration` at 5 bps on DEV,
2 `stress`, 1 `robustness_predev`). No 2023+ data touched.

**Verdict: FAIL on DEV** (8 of 9 DEV bars fail). The PRE_DEV sub-period rule passes (2 of 3), but the
prereg requires DEV to pass too, and the PRE_DEV edge comes from the SPY 10-month filter sitting in cash
in 2001–02 and 2008, not from sector relative strength (below). Not promising. No slot change.

## Setup

Yahoo total-return bars (longhist, no proxies), 9 SPDR sectors (XLB XLE XLF XLI XLK XLP XLU XLV XLY),
cash = DTB3 T-bill index. Top 3 by 126-day return, equal weight; 100% cash when SPY < its 210-day mean.
Month-end decisions, next-open fills, 5 bps, 0.2% band. SPY buy-and-hold on the same dates.

## Headline (base, 5 bps) vs SPY

| | DEV 2016-01-04 → 2022-12-30 | SPY | PRE_DEV 2000-01-03 → 2015-12-31 | SPY |
|---|---|---|---|---|
| Sharpe in excess of T-bills | **0.523** | 0.614 | 0.635 | 0.215 |
| Sharpe, rf = 0 | 0.606 | | 0.767 | |
| CAGR | 7.50% | 11.60% | 9.77% | 4.14% |
| Max drawdown | −21.0% | −33.7% | −17.4% | −55.2% |
| Volatility | 13.4% | | 13.3% | |
| Beta | 0.40 | 1 | 0.35 | 1 |
| Turnover (×/yr) | 8.9 | | 6.3 | |
| Share of days in cash | 21% | | 30% | |
| PSR of daily excess over SPY | 0.22 | | 0.83 | |
| Ann. Sharpe of (SRS-1 − SPY) | −0.29 | | +0.24 | |

Daily correlation (DEV) with B1 0.71–0.72 and with R3-2 `b1_trend_blend` 0.76 (saved registry series).

Per year, DEV (return, base 5 bps):

| Year | SRS-1 | SPY | Excess |
|---|---|---|---|
| 2016 | +13.6% | +13.3% | +0.3 pp |
| 2017 | +14.2% | +21.7% | −7.5 pp |
| 2018 | −5.7% | −4.6% | −1.2 pp |
| 2019 | +6.0% | +31.2% | **−25.3 pp** |
| 2020 | +20.2% | +18.3% | +1.9 pp |
| 2021 | +18.3% | +28.7% | −10.5 pp |
| 2022 | −10.0% | −18.2% | +8.2 pp |

PRE_DEV per year (excess vs SPY): 2000 +18.6, 2001 +15.3 (all cash), 2002 +21.9, 2003 −4.2, 2004 −2.3,
2005 +13.0, 2006 −0.7, 2007 +7.2, 2008 +37.9 (≈ all cash), 2009 −3.8, 2010 −8.4, 2011 −1.1, 2012 −13.3,
2013 +7.1, 2014 −8.9, 2015 −7.4 pp. Sub-period Sharpe of (SRS-1 − SPY): 2000–05 +0.56, 2006–10 +0.28,
2011–15 −0.56 → rule (≥ 2 of 3 > 0) passes.

## Plateau, ex-XLK and stress (DEV, 5 bps unless noted)

| Config | xT-bill Sharpe | CAGR | Max DD | Turnover | PSR(excess) |
|---|---|---|---|---|---|
| base (LB126, K3, F210) | 0.523 | 7.5% | −21.0% | 8.9 | 0.22 |
| LB95 | 0.692 | 10.0% | −18.1% | 9.7 | 0.35 |
| LB158 | 0.476 | 6.8% | −22.7% | 8.2 | 0.19 |
| K2 | 0.456 | 6.9% | −25.0% | 10.1 | 0.22 |
| K4 | 0.544 | 7.5% | −23.0% | 7.9 | 0.21 |
| F158 | 0.710 | 10.2% | −13.0% | 8.2 | 0.36 |
| F262 | 0.711 | 10.4% | −19.1% | 8.1 | 0.37 |
| ex-XLK | 0.439 | 6.1% | −22.8% | 9.0 | 0.16 |
| base @10 bps | 0.490 | 7.0% | −21.6% | | 0.20 |
| base @20 bps | 0.424 (SPY 0.612) | 6.1% | −22.8% | | 0.16 |

## Bars (prereg §7 + Amendment A)

| Bar | Result | Pass |
|---|---|---|
| PSR(excess vs SPY) ≥ 0.80 (DEV) | 0.22 | ❌ |
| DSR > 0.95 (N = 308 at that point) | 0.006 | ❌ |
| Hansen SPA_c, 8-config family, excess | p = 1.00 (rf-financed vol-matched, report only: 0.55) | ❌ |
| Speed limit 10 bps, excess | pre-cost excess SR −0.26 | ❌ (absolute basis passes) |
| BHY-haircut excess Sharpe > 0 | −0.29 | ❌ |
| xT-bill Sharpe > SPY's at 20 bps | 0.424 vs 0.612 | ❌ |
| CSCV PBO < 0.5 (7 configs) | 0.46 | ✅ |
| Every neighbour PSR ≥ 0.70 | max 0.37 | ❌ |
| Ex-XLK PSR ≥ 0.70 | 0.16 | ❌ |
| PRE_DEV: excess SR > 0 in ≥ 2 of 3 sub-periods | 2 of 3 | ✅ (not sufficient alone) |

## Reading

- On DEV the rule lagged SPY by 4.1 pp/yr with a lower Sharpe; 2019 alone cost 25 pp (filter whipsaw at the
  end of 2018 plus the wrong sectors in the recovery).
- Where it "worked" (2000–02, 2008) the book was mostly in T-bills: the SPY 10-month filter did the work.
  That filter effect is already in our ETF family (B1, R3-2, R4-1), which the 2026-11 audit showed earns its
  edge only in those two slow bears. The relative-strength part added nothing clear: 2011–15 Sharpe of excess
  −0.56, and on DEV the 8-sector ex-XLK version was worse.
- Turnover is higher than the draft guessed (6–9×/yr vs 3–5×), from the all-in/all-out filter flips.
- Correlation 0.71–0.76 with B1 / R3-2: not a diversifier for the books we already run.

## Limitations

- Sector ETFs only since 1998-12, so PRE_DEV starts 2000; 7 years of DEV; Sharpe SE ≈ 0.39.
- Cash = DTB3 index (BIL earns ≈ 0.2 pp/yr less; would make it slightly worse).
- Yahoo chart data (unofficial API), total-return adjusted by our own dividend factors.
- SPY filter uses the total-return series (Faber used price), a minor definitional difference.
