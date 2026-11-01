# P7 return stacking: generated tables (`scripts/p7_return_stacking.py`, code dbf4081b3092)

Write-up: `p7_return_stacking.md`. All windows ≤ 2022-12-31; holdout not touched.

## Verdicts (PRE_DEV 1993-01-29 → 2015-12-31, 10 bps)

| Member | Bar | Value | Threshold | OK |
|---|---|---|---|---|
| STK-T | B1 CAGR ≥ SPY + 1.0 pp | 0.0933 | 0.0994 | ❌ |
| STK-T | B2 max DD no deeper than SPY | -0.5513 | -0.5519 | ✅ |
| STK-T | B3 Sharpe(T-bill) > SPY | 0.4286 | 0.4073 | ✅ |
| STK-T | B4 Sharpe(T-bill) > best LEV-0 | 0.4286 | 0.3857 | ✅ |
| STK-T | B5 PSR(excess vs SPY) ≥ 0.80 | 0.6492 | 0.8000 | ❌ |
| STK-T | B6 speed limit @10 bps (excess) | 0.0545 | 0.0338 | ❌ |
| STK-T | B7 Sharpe(T-bill) > SPY @20 bps | 0.4171 | 0.4071 | ✅ |
| STK-T | B8 family SPA vol_matched_rf p ≤ 0.10 | 0.3005 | 0.1000 | ❌ |
| **STK-T** | **verdict** | | | **FAIL** |
| STK-G | B1 CAGR ≥ SPY + 1.0 pp | 0.0908 | 0.0994 | ❌ |
| STK-G | B2 max DD no deeper than SPY | -0.5391 | -0.5519 | ✅ |
| STK-G | B3 Sharpe(T-bill) > SPY | 0.4053 | 0.4073 | ❌ |
| STK-G | B4 Sharpe(T-bill) > best LEV-0 | 0.4053 | 0.3857 | ✅ |
| STK-G | B5 PSR(excess vs SPY) ≥ 0.80 | 0.5702 | 0.8000 | ❌ |
| STK-G | B6 speed limit @10 bps (excess) | 0.0069 | 0.0110 | ✅ |
| STK-G | B7 Sharpe(T-bill) > SPY @20 bps | 0.4027 | 0.4071 | ❌ |
| STK-G | B8 family SPA vol_matched_rf p ≤ 0.10 | 0.3005 | 0.1000 | ❌ |
| **STK-G** | **verdict** | | | **FAIL** |
| STK-B | B1 CAGR ≥ SPY + 1.0 pp | 0.0919 | 0.0994 | ❌ |
| STK-B | B2 max DD no deeper than SPY | -0.5411 | -0.5519 | ✅ |
| STK-B | B3 Sharpe(T-bill) > SPY | 0.4385 | 0.4073 | ✅ |
| STK-B | B4 Sharpe(T-bill) > best LEV-0 | 0.4385 | 0.3857 | ✅ |
| STK-B | B5 PSR(excess vs SPY) ≥ 0.80 | 0.4891 | 0.8000 | ❌ |
| STK-B | B6 speed limit @10 bps (excess) | 0.0106 | 0.0012 | ❌ |
| STK-B | B7 Sharpe(T-bill) > SPY @20 bps | 0.4359 | 0.4071 | ✅ |
| STK-B | B8 family SPA vol_matched_rf p ≤ 0.10 | 0.3005 | 0.1000 | ❌ |
| **STK-B** | **verdict** | | | **FAIL** |
| STK-MIX | B1 CAGR ≥ SPY + 1.0 pp | 0.0946 | 0.0994 | ❌ |
| STK-MIX | B2 max DD no deeper than SPY | -0.5434 | -0.5519 | ✅ |
| STK-MIX | B3 Sharpe(T-bill) > SPY | 0.4422 | 0.4073 | ✅ |
| STK-MIX | B4 Sharpe(T-bill) > best LEV-0 | 0.4422 | 0.3857 | ✅ |
| STK-MIX | B5 PSR(excess vs SPY) ≥ 0.80 | 0.6570 | 0.8000 | ❌ |
| STK-MIX | B6 speed limit @10 bps (excess) | 0.0347 | 0.0300 | ❌ |
| STK-MIX | B7 Sharpe(T-bill) > SPY @20 bps | 0.4345 | 0.4071 | ✅ |
| STK-MIX | B8 family SPA vol_matched_rf p ≤ 0.10 | 0.3005 | 0.1000 | ❌ |
| STK-MIX | B9 vol-window neighbours clear B3 | 0.4403 | 0.4073 | ✅ |
| **STK-MIX** | **verdict** | | | **FAIL** |

Family SPA over 12 series (PRE_DEV, 10 bps): p(vol_matched_rf) = 0.300 (best STK-MIX@vw79); p(excess) = 0.172 (best LEV0-1.5x).

## All daily runs vs SPY (same dates, same costs)

| Run | Window | bps | CAGR | SPY | Sharpe(T-bill) | SPY | Vol | Max DD | SPY DD | PSR(ex) | DSR | Turnover | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| STK-T | PRE_DEV | 10 | 9.33% | 8.94% | 0.429 | 0.407 | 18.70% | -55.1% | -55.2% | 0.649 | 0.000 | 2.15 | FAIL | robustness_predev |
| STK-G | PRE_DEV | 10 | 9.08% | 8.94% | 0.405 | 0.407 | 19.68% | -53.9% | -55.2% | 0.570 | 0.000 | 0.52 | pass | robustness_predev |
| STK-B | PRE_DEV | 10 | 9.19% | 8.94% | 0.438 | 0.407 | 17.50% | -54.1% | -55.2% | 0.489 | 0.000 | 0.47 | FAIL | robustness_predev |
| STK-MIX | PRE_DEV | 10 | 9.46% | 8.94% | 0.442 | 0.407 | 18.18% | -54.3% | -55.2% | 0.657 | 0.000 | 1.40 | FAIL | robustness_predev |
| LEV0-1.25x | PRE_DEV | 10 | 9.34% | 8.94% | 0.386 | 0.407 | 23.35% | -65.3% | -55.2% | 0.917 | 0.000 | 0.19 | pass | robustness_predev |
| LEV0-1.5x | PRE_DEV | 10 | 9.58% | 8.94% | 0.373 | 0.407 | 27.89% | -75.3% | -55.2% | 0.921 | 0.000 | 0.25 | pass | robustness_predev |
| STK-T | PRE_DEV | 5 | 9.44% | 8.95% | 0.434 | 0.407 | 18.70% | -55.1% | -55.2% | 0.694 | 0.000 | 2.15 | FAIL | stress |
| STK-G | PRE_DEV | 5 | 9.11% | 8.95% | 0.407 | 0.407 | 19.68% | -53.9% | -55.2% | 0.576 | 0.000 | 0.52 | pass | stress |
| STK-B | PRE_DEV | 5 | 9.22% | 8.95% | 0.440 | 0.407 | 17.50% | -54.1% | -55.2% | 0.498 | 0.000 | 0.47 | FAIL | stress |
| STK-MIX | PRE_DEV | 5 | 9.54% | 8.95% | 0.446 | 0.407 | 18.19% | -54.3% | -55.2% | 0.686 | 0.000 | 1.40 | FAIL | stress |
| LEV0-1.25x | PRE_DEV | 5 | 9.35% | 8.95% | 0.386 | 0.407 | 23.35% | -65.3% | -55.2% | 0.918 | 0.000 | 0.19 | pass | stress |
| LEV0-1.5x | PRE_DEV | 5 | 9.59% | 8.95% | 0.373 | 0.407 | 27.89% | -75.3% | -55.2% | 0.922 | 0.000 | 0.25 | pass | stress |
| STK-T | PRE_DEV | 20 | 9.09% | 8.94% | 0.417 | 0.407 | 18.70% | -55.2% | -55.2% | 0.552 | 0.000 | 2.15 | FAIL | stress |
| STK-G | PRE_DEV | 20 | 9.02% | 8.94% | 0.403 | 0.407 | 19.68% | -54.0% | -55.2% | 0.558 | 0.000 | 0.52 | pass | stress |
| STK-B | PRE_DEV | 20 | 9.14% | 8.94% | 0.436 | 0.407 | 17.49% | -54.2% | -55.2% | 0.471 | 0.000 | 0.46 | FAIL | stress |
| STK-MIX | PRE_DEV | 20 | 9.31% | 8.94% | 0.435 | 0.407 | 18.18% | -54.4% | -55.2% | 0.597 | 0.000 | 1.40 | FAIL | stress |
| LEV0-1.25x | PRE_DEV | 20 | 9.32% | 8.94% | 0.385 | 0.407 | 23.35% | -65.3% | -55.2% | 0.914 | 0.000 | 0.19 | pass | stress |
| LEV0-1.5x | PRE_DEV | 20 | 9.55% | 8.94% | 0.372 | 0.407 | 27.89% | -75.4% | -55.2% | 0.920 | 0.000 | 0.25 | pass | stress |
| STK-T@o0.375 | PRE_DEV | 10 | 9.24% | 8.94% | 0.425 | 0.407 | 18.67% | -55.0% | -55.2% | 0.644 | 0.000 | 1.63 | FAIL | robustness_predev |
| STK-G@o0.375 | PRE_DEV | 10 | 9.09% | 8.94% | 0.411 | 0.407 | 19.21% | -53.9% | -55.2% | 0.566 | 0.000 | 0.42 | pass | robustness_predev |
| STK-B@o0.375 | PRE_DEV | 10 | 9.14% | 8.94% | 0.432 | 0.407 | 17.74% | -54.3% | -55.2% | 0.484 | 0.000 | 0.37 | FAIL | robustness_predev |
| STK-MIX@o0.375 | PRE_DEV | 10 | 9.34% | 8.94% | 0.435 | 0.407 | 18.28% | -54.4% | -55.2% | 0.652 | 0.000 | 1.06 | FAIL | robustness_predev |
| STK-MIX@vw47 | PRE_DEV | 10 | 9.42% | 8.94% | 0.440 | 0.407 | 18.19% | -54.4% | -55.2% | 0.643 | 0.000 | 1.46 | FAIL | robustness_predev |
| STK-MIX@vw79 | PRE_DEV | 10 | 9.50% | 8.94% | 0.444 | 0.407 | 18.18% | -54.4% | -55.2% | 0.670 | 0.000 | 1.34 | FAIL | robustness_predev |
| STK-T@k0.26 | PRE_DEV | 10 | 9.15% | 8.94% | 0.420 | 0.407 | 18.70% | -55.1% | -55.2% | 0.574 | 0.000 | 2.15 | FAIL | stress |
| STK-G@k0.26 | PRE_DEV | 10 | 8.90% | 8.94% | 0.397 | 0.407 | 19.68% | -53.9% | -55.2% | 0.529 | 0.000 | 0.52 | FAIL | stress |
| STK-B@k0.26 | PRE_DEV | 10 | 9.01% | 8.94% | 0.429 | 0.407 | 17.49% | -54.1% | -55.2% | 0.418 | 0.000 | 0.47 | FAIL | stress |
| STK-MIX@k0.26 | PRE_DEV | 10 | 9.28% | 8.94% | 0.433 | 0.407 | 18.18% | -54.3% | -55.2% | 0.584 | 0.000 | 1.40 | FAIL | stress |
| STK-T | DEV | 10 | 11.65% | 11.59% | 0.619 | 0.613 | 18.91% | -32.9% | -33.7% | 0.511 | 0.031 | 2.52 | FAIL | dev |
| STK-G | DEV | 10 | 13.99% | 11.59% | 0.702 | 0.613 | 19.91% | -34.6% | -33.7% | 0.799 | 0.048 | 0.62 | pass | dev |
| STK-B | DEV | 10 | 10.16% | 11.59% | 0.568 | 0.613 | 17.92% | -32.3% | -33.7% | 0.152 | 0.023 | 0.61 | FAIL | dev |
| STK-MIX | DEV | 10 | 11.49% | 11.59% | 0.622 | 0.613 | 18.44% | -32.2% | -33.7% | 0.435 | 0.032 | 1.54 | FAIL | dev |
| LEV0-1.25x | DEV | 10 | 13.26% | 11.59% | 0.598 | 0.613 | 23.67% | -40.6% | -33.7% | 0.918 | 0.025 | 0.31 | pass | dev |
| LEV0-1.5x | DEV | 10 | 14.71% | 11.59% | 0.587 | 0.613 | 28.42% | -47.2% | -33.7% | 0.918 | 0.022 | 0.37 | pass | dev |

## Sub-periods (report only, 10 bps)

| Member | Sub-period | CAGR | SPY | Sharpe(T-bill) | SPY | Excess IR |
|---|---|---|---|---|---|---|
| STK-T | unseen 1993-2001 | 13.30% | 13.25% | 0.514 | 0.530 | 0.080 |
| STK-T | GLD era 2004-12-2015 | 7.59% | 7.25% | 0.411 | 0.385 | 0.030 |
| STK-G | unseen 1993-2001 | 11.53% | 13.25% | 0.444 | 0.530 | -2.159 |
| STK-G | GLD era 2004-12-2015 | 9.30% | 7.25% | 0.459 | 0.385 | 0.209 |
| STK-B | unseen 1993-2001 | 12.39% | 13.25% | 0.480 | 0.530 | -0.243 |
| STK-B | GLD era 2004-12-2015 | 7.91% | 7.25% | 0.452 | 0.385 | 0.023 |
| STK-MIX | unseen 1993-2001 | 12.86% | 13.25% | 0.499 | 0.530 | -0.093 |
| STK-MIX | GLD era 2004-12-2015 | 8.15% | 7.25% | 0.447 | 0.385 | 0.106 |
| LEV0-1.25x | unseen 1993-2001 | 14.19% | 13.25% | 0.501 | 0.530 | 0.386 |
| LEV0-1.25x | GLD era 2004-12-2015 | 7.57% | 7.25% | 0.367 | 0.385 | 0.281 |
| LEV0-1.5x | unseen 1993-2001 | 14.98% | 13.25% | 0.484 | 0.530 | 0.393 |
| LEV0-1.5x | GLD era 2004-12-2015 | 7.71% | 7.25% | 0.356 | 0.385 | 0.286 |

## Vs LEV-0 1.5× levered to the member's vol (PRE_DEV, 10 bps)

| Member | k | Member CAGR | LEV-0 matched CAGR | Diff (pp) |
|---|---|---|---|---|
| STK-T | 0.67 | 9.33% | 8.19% | +1.14 |
| STK-G | 0.71 | 9.08% | 8.38% | +0.70 |
| STK-B | 0.63 | 9.19% | 7.94% | +1.25 |
| STK-MIX | 0.65 | 9.46% | 8.08% | +1.38 |

## Deep history 1970-01 → 1992-12 (monthly proxies, 10 bps, report only)

| Run | CAGR | Sharpe(T-bill) | Vol | Max DD | Turnover |
|---|---|---|---|---|---|
| market (French) | 11.32% | 0.274 | 16.63% | -46.4% | 0 |
| STK-T | 11.08% | 0.253 | 18.42% | -48.4% | 0.40 |
| STK-G | 8.56% | 0.129 | 19.19% | -47.3% | 0.53 |
| STK-B | 10.62% | 0.229 | 18.58% | -50.5% | 0.41 |
| STK-MIX | 10.34% | 0.217 | 18.14% | -48.9% | 0.64 |
| LEV0-1.25x | 11.05% | 0.246 | 20.81% | -56.5% | 0.17 |
| LEV0-1.5x | 10.59% | 0.227 | 24.99% | -64.9% | 0.22 |

STK-G 1975-02 → 1992 vs market: -3.37 pp/yr (flag if < −2: True).

## Per-crash cumulative return (peak → trough of the S&P)

| Episode | SPY | STK-T | STK-G | STK-B | STK-MIX | LEV0-1.25x | LEV0-1.5x |
|---|---|---|---|---|---|---|---|
| 1998 LTCM | -18.2% | -18.0% | -18.5% | -16.3% | -17.2% | -22.9% | -27.4% |
| 2000-02 dot-com | -47.5% | -47.5% | -50.4% | -43.8% | -45.8% | -58.1% | -66.7% |
| 2007-09 GFC | -55.2% | -54.9% | -52.8% | -54.1% | -54.2% | -65.3% | -73.3% |
| 2011 euro | -18.6% | -18.4% | -17.0% | -14.0% | -16.4% | -23.3% | -27.8% |
| 2015 China | -11.9% | -13.9% | -13.9% | -11.1% | -13.0% | -14.7% | -17.5% |
| 2018-Q4 | -19.3% | -20.3% | -16.5% | -17.3% | -18.5% | -23.8% | -28.1% |
| 2020 COVID | -33.7% | -32.9% | -34.2% | -30.3% | -32.2% | -40.6% | -47.2% |
| 2022 rates | -24.5% | -25.8% | -28.5% | -31.7% | -27.8% | -30.5% | -36.2% |
| 1973-74 (monthly) | -46.4% | -48.4% | -47.3% | -50.5% | -48.9% | -56.5% | -64.9% |
| 1980-82 (monthly) | -16.6% | -22.2% | -46.7% | -22.1% | -25.8% | -26.4% | -35.2% |
| 1987 crash (monthly) | -29.8% | -32.4% | -29.7% | -29.0% | -30.5% | -36.8% | -43.5% |
| 1990 Gulf (monthly) | -15.5% | -17.9% | -14.0% | -16.5% | -16.8% | -19.7% | -23.7% |

## Tax note (FIFO ledger, PRE_DEV 10 bps fills; SPY buy-and-hold realizes no gains)

| Run | ST share of gross realized gains | Net realized gains/yr (% of avg equity) | of which ST |
|---|---|---|---|
| STK-T | 15.8% | 5.85 | 0.53 |
| STK-G | 0.1% | 7.09 | 0.01 |
| STK-B | 0.1% | 5.80 | 0.01 |
| STK-MIX | 9.1% | 6.22 | 0.41 |
| LEV0-1.25x | 0.1% | 3.57 | 0.00 |
| LEV0-1.5x | 0.1% | 3.70 | 0.00 |

## SSO cost model (measured 'worst' variant)

```
{
 "base": {
  "k": 0.07,
  "measured_drag": 0.0129673736716824,
  "prereg_style_drag": 0.0139,
  "ted_cost": 0.002634590267537392,
  "rate_cost": 0.0006308694735324623,
  "crash_cost": 0.002168898582660835,
  "c": 0.0089,
  "model_avg_drag_2010_22": 0.01433435832373069
 },
 "stress_k0.26": {
  "k": 0.26,
  "measured_drag": 0.0129673736716824,
  "prereg_style_drag": 0.0139,
  "ted_cost": 0.002634590267537392,
  "rate_cost": 0.0006308694735324623,
  "crash_cost": 0.008055909021311673,
  "c": 0.0089,
  "model_avg_drag_2010_22": 0.02022136876238153
 }
}
```
