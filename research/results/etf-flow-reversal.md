# EFR-1: ETF flow reversal on the Select Sector SPDRs: ❌ FAIL (no edge seen)

Run 2026-11-19 by `scripts/etf_flow_reversal.py --log` (prereg `research/prereg/etf-flow-reversal.md`, commit
`a3c77644`, sha256 locked in `research/prereg_runs.csv`). Family `etf_flow_reversal`, 12 registry rows (N 729 → 741).
Numbers: `research/results/etf-flow-reversal.json`. Holdout not touched (prices and shares clipped at 2022-12-31; the
raw workbooks were deleted after clipping).

**Rule (frozen):** each month-end, 50% SPY + 50% equally in the 3 of the 9 original sector SPDRs with the largest
1-month relative share-count decline (State Street shares, lagged 1 session; Brown-Davies-Ringgenberg RF 2021).

## Results vs buy-and-hold SPY (10 bps per side unless noted)

Excess/yr = mean daily excess over SPY × 252 (arithmetic; the CAGR gap of base POOLED is −0.89 pp).

| Run | Window | CAGR | SPY CAGR | Excess/yr | TE | t | PSR | Sharpe xT-bill (SPY) | Max DD (SPY) | Turnover |
|---|---|---|---|---|---|---|---|---|---|---|
| **base** | POOLED 2006-08 → 2022-12 (primary) | 8.15% | 9.04% | −0.78 pp | 3.7% | −0.85 | 0.20 | 0.44 (0.48) | −55.1% (−55.2%) | 8.4× |
| L16 | POOLED | 9.07% | 9.04% | +0.05 pp | 3.6% | +0.06 | 0.52 | 0.48 (0.48) | −51.1% | 8.3× |
| L26 | POOLED | 7.90% | 9.04% | −0.96 pp | 3.9% | −1.00 | 0.16 | 0.42 | −58.9% | 7.7× |
| K2 | POOLED | 7.59% | 9.04% | −1.36 pp | 4.5% | −1.23 | 0.11 | 0.41 | −54.6% | 9.4× |
| K4 | POOLED | 8.56% | 9.04% | −0.45 pp | 3.2% | −0.57 | 0.29 | 0.46 | −53.2% | 7.0× |
| base @5 bps | POOLED | 8.61% | 9.04% | −0.37 pp | 3.7% | −0.40 | 0.34 | 0.46 | −54.8% | 8.4× |
| base @20 bps | POOLED | 7.25% | 9.03% | −1.61 pp | 3.7% | −1.75 | 0.04 | 0.40 (0.48) | −55.7% | 8.4× |
| base | PRE_DEV 2006-08 → 2015-12 | 7.73% | 7.32% | +0.43 pp | 3.7% | +0.36 | 0.64 | 0.41 (0.40) | −55.1% | 8.9× |
| base | DEV 2016 → 2022 | 8.87% | 11.59% | −2.45 pp | 3.7% | −1.73 | 0.04 | 0.48 (0.61) | −36.3% (−33.7%) | 7.9× |
| lag 2 (timing check) | POOLED | 7.93% | 9.04% | −0.97 pp | 3.9% | −1.01 | 0.16 | 0.43 | −59.0% | 8.3× |
| lag 0 placebo (look-ahead) | POOLED | 8.52% | 9.04% | −0.45 pp | 3.8% | −0.48 | 0.31 | 0.45 | −53.8% | 8.4× |
| EW-sector control | POOLED | 9.31% | 9.04% | +0.16 pp | 2.0% | +0.33 | 0.63 | 0.50 | −54.3% | 0.2× |

Per-year excess of base (POOLED): positive in 2007 (+5.5 pp), 2009 (+5.7), 2011, 2019, 2022 (+5.1); negative in the
rest, worst 2020 (−12.9 pp) and 2021 (−6.3).

## Gates (prereg §7)

| Bar | Result |
|---|---|
| B1 SPA_c over {base, L16, L26, K2, K4} ≤ 0.10 | ❌ p = 0.73 (best member L16, +0.05 pp) |
| B2 speed limit @10 bps (excess basis) | ❌ turnover 8.4× needs ≈ +2.9 pp/yr; pre-cost edge is ≈ 0 |
| B3 PSR(excess) ≥ 0.80 | ❌ 0.20 |
| B4 Sharpe xT-bill > SPY's @20 bps | ❌ 0.40 vs 0.48 |
| B5 excess > 0 in both regimes | ❌ PRE_DEV +0.43 pp, DEV −2.45 pp |
| B6 plateau neighbours > 0 and PSR ≥ 0.70 | ❌ only L16 > 0 (PSR 0.52) |
| B7 lag-2 excess > 0 | ❌ −0.97 pp |
| B8 beats the EW-sector control | ❌ −0.78 vs +0.16 pp |
| B9 max DD within 2 pp of SPY's | ✅ −55.1% vs −55.2% |

DSR (report only, N = 741): ≈ 0. Too-good trigger: not hit.

## Diagnostics

- **Cross-sectional rank IC** of −flow vs next-month sector return: mean +0.009 (t 0.35, 196 months; PRE_DEV +0.017,
  DEV −0.002). The signal carries no information on these 9 funds: the portfolio's small loss is costs plus noise.
- **Timing:** the look-ahead placebo (lag 0) is no better than lag 1 by a meaningful margin (−0.45 vs −0.78 pp), and
  lag 2 is similar (−0.97 pp): no sign of a timing artefact in either direction.
- **Carve-outs:** the XLRE (2016-09/10) and XLC (2018-09/10) months contributed +0.7 pp of cumulative excess, i.e.
  they did not create the loss.
- **Data integrity:** no split or re-basing 2006-22 in any fund; one broken row in every fund on 2014-10-07 (TNA ≠
  NAV × shares) and one-day share spikes in XLB/XLF/XLY in 2006-07, removed by the pre-registered point-in-time rule
  (TNA consistency + median of the last 3 rows).

## Verdict (Claude, 2026-11-19)

**FAIL, and not "underpowered":** the point estimate is negative on the primary 16.4-year window, the IC is ≈ 0, and
the effect has the wrong sign on DEV. This matches the source paper's own sub-result (BDR Table 7: the flow
reversal is driven by levered/inverse ETFs and roughly cancels for sector-equity ETFs). The 9 sector SPDRs are too
liquid and too closely arbitraged for monthly flows to mark non-fundamental demand. Close this idea for sector SPDRs;
no slot, config or gate change. A broader test (levered/inverse or small thematic ETFs) would need an issuer file per
fund family (iShares has no machine-readable endpoint, `forward-data-archive.md` #2b) and is not queued.
