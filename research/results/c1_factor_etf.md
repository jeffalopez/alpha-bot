# C1 factor-ETF sleeve: results (EXPLORATION, run 2026-11-01)

Pre-registration: `research/prereg/c1_factor_etf.md` (commit 50c5b71, before any run). Runner:
`scripts/c1_factor_etf.py --log`. Code: `strategies/factor_etf.py`. Data: Yahoo total-return bars
(`data/longhist.py`), CASH = FRED DTB3. No 2023+ data loaded. Registry: 22 `exploration` rows + 1 `rerun`
(B1 DEV reproduced the registry exactly: Sharpe 0.7553, xT-bill 0.6717). Registry N after the run: 319.

**Rule:** equal-risk (1/σ̂ over 63 days, month-end) blend of QUAL + USMV + MTUM, scaled by B1's rule
(min(1, 16% / 20-day σ̂ of the blend), 0.10 band, daily check), rest in T-bills. 5 bps per side.

## Headline (DEV 2016-01-04 → 2022-12-30, 5 bps)

| | Sharpe xT-bill | CAGR | Max DD | Vol | Beta |
|---|---|---|---|---|---|
| **C1 `factor_etf_voltarget`** | **0.696** | 9.73% | **−19.7%** | 13.0% | 0.62 |
| SPY buy-and-hold | 0.614 | 11.60% | −33.7% | 19.0% | 1 |
| B1 `spy_voltarget` (same panel) | 0.672 | 9.62% | −19.5% | 13.3% | 0.65 |
| Blend alone (no overlay) | 0.630 | 11.33% | −33.7% | 17.8% | 0.91 |

Paired stationary bootstrap (block 63, 2,000 draws) of the xT-bill Sharpe difference: C1 − SPY **+0.08
[−0.17, +0.31]**; C1 − B1 **+0.02 [−0.18, +0.21]**. Daily correlation C1 vs B1 **0.97**, vs SPY 0.91.

## Per year (DEV)

| Year | C1 return | SPY return | C1 Sharpe xT | SPY Sharpe xT | C1 max DD |
|---|---|---|---|---|---|
| 2016 | 9.0% | 13.3% | 0.82 | 1.01 | −6.0% |
| 2017 | 24.6% | 21.7% | 3.62 | 2.82 | −2.0% |
| 2018 | −2.3% | −4.6% | −0.24 | −0.31 | −15.1% |
| 2019 | 26.1% | 31.2% | 2.14 | 2.07 | −5.1% |
| 2020 | 9.6% | 18.3% | 0.60 | 0.66 | −19.2% |
| 2021 | 20.2% | 28.7% | 1.53 | 2.01 | −6.4% |
| 2022 | −13.1% | −18.2% | −0.90 | −0.79 | −19.4% |

Lags in strong up years (2016, 2019–2021), wins in 2017 and the down years. Same shape as B1.

## Extra window (2013-10-31 → 2015-12-31, ~2.2 years, out of index-design sample only barely)

| | Sharpe xT-bill | CAGR | Max DD |
|---|---|---|---|
| C1, 5 bps | 0.942 | 11.2% | −9.6% |
| C1, 20 bps | 0.919 | 10.9% | −9.6% |
| SPY | 0.733 | 9.3% | −11.9% |
| B1 | 0.757 | 8.9% | −10.7% |
| Blend alone | 0.938 | 11.7% | −10.1% |

C1 − SPY +0.21 [−0.06, +0.42]; C1 − B1 +0.19 [−0.08, +0.42]. Here the gain came from the factor blend
itself (blend ≈ C1), not the overlay; it is 2.2 years and inside the noise.

## Bars (pre-registered §7)

| Bar | Result | |
|---|---|---|
| 1. DEV xT-bill Sharpe ≥ SPY's | 0.696 vs 0.614 | ✅ |
| 2. DEV max DD ≤ SPY's | −19.7% vs −33.7% | ✅ |
| 3. Speed limit 10 bps, absolute | cost 0.024 vs limit 0.198 | ✅ (excess basis: ❌, pre-cost excess Sharpe < 0) |
| 4. Plateau, 6 neighbors (Sharpe ≥ SPY − 0.10 and DD ≤ SPY's) | xT 0.654–0.769, DD −15.9% to −22.6% | ✅ |
| 5. Extra window, bars 1–2 | 0.942 vs 0.733; −9.6% vs −11.9% | ✅ |
| 6. DEV 20 bps xT-bill Sharpe ≥ SPY's | 0.659 vs 0.612 | ✅ |
| **Exploration verdict** | | **"promising" (all 6 hold)** |
| PSR(excess vs SPY) ≥ 0.80 | 0.22 | ❌ |
| DSR > 0.95 (registry N) | 0.03 | ❌ |
| SPA family (8 configs), excess mode | p = 1.00 (vol-matched-rf p = 0.30) | ❌ |
| Harvey-Liu BHY excess Sharpe > 0 | −0.29 | ❌ |
| CSCV PBO < 0.5 (7-config grid) | 0.115 | ✅ |
| **Candidate-grade** | | **No** |

## Descriptive: each factor ETF bought and held on DEV (5 bps)

| ETF | xT Sharpe | CAGR | Max DD |
|---|---|---|---|
| SPY | 0.614 | 11.6% | −33.7% |
| USMV | 0.625 | 10.3% | −33.1% |
| MTUM | 0.586 | 12.0% | −34.1% |
| SPLV | 0.582 | 10.0% | −36.3% |
| RSP | 0.574 | 11.2% | −39.0% |
| QUAL | 0.554 | 10.5% | −34.1% |
| IJH | 0.492 | 10.1% | −42.2% |
| IJR | 0.471 | 9.9% | −44.4% |
| VLUE | 0.444 | 8.6% | −39.5% |

No single factor ETF beat SPY on DEV by a margin that means anything; small/mid size and value lost clearly.
USMV did not cut the 2020 drawdown (−33% vs −34%).

## Fund's own index history
Not obtained: MSCI index levels are only on MSCI's JavaScript end-of-day tool, and we buy no paid data.
Index-design dates in the prereg (§3) are from memory and unverified [C].

## Literature grade
- Smart-beta indexes: ≈ +3%/yr before ETF listing vs −0.5% to −1% after (Huang-Song-Xiang, JFQA 2024) **[B]**.
  Our live-ETF numbers agree: no factor ETF beat SPY on return over DEV.
- Low-vol/quality/momentum premia: long-run academic evidence [A/B], but long-only, cap-weighted ETF
  versions keep a small part of it; "USMV trailed SPY over 10 years" [C].
- Vol targeting with a 1× cap: drawdown control **[A]**, Sharpe gain **[C]** (literature audit 2026-11).
- **Overall grade for this sleeve: C** for "beats SPY risk-adjusted", **A** for "smaller drawdowns than SPY"
  (inherited from the overlay, not from the factors).

## Verdict
Exploration "promising" on the pre-registered risk bars, but **it is B1 with a different stock basket.**
On DEV it matches B1 (Sharpe +0.02, same drawdown, 0.97 correlation), so it adds nothing to slot1. The
higher Sharpe vs SPY comes from the vol overlay; it gives up 1.9 pp/yr of return (9.7% vs 11.6%), and
every multiple-testing bar fails. **No paper slot, no holdout look.** A confirmation version would need a
new hypothesis that is about the factors themselves (e.g. "factor blend beats SPY at SPY-like risk"). Its
only support is the 2013–15 window (2.2 years, inside the noise) plus the blend's +0.02 Sharpe on DEV,
which is too weak to be worth a holdout look.

## Limitations
- Short live record: 2013-10 → 2022 is about 9 years in all; Sharpe SE ≈ 0.39 over DEV.
- Early-life liquidity was thin (MTUM ~2,000 shares/day in 2013). The 20 bps stress covers it at our size.
- Yahoo data is unofficial; CASH = DTB3 is not a retail rate (BIL ≈ 0.2 pp/yr lower).
- Constant-mix blend return for the overlay's vol estimate (drift ignored between month-ends): a small
  approximation.
- B1's parameters were seen on DEV earlier; reusing them is disclosed, not independent.
