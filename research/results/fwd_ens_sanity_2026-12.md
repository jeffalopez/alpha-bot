# FWD-ENS DEV sanity run (implementation check, NOT evidence), 2026-12-29

Prereg: [`research/prereg/fwd_ens_2026-12.md`](../prereg/fwd_ens_2026-12.md) §8 (sha256 `e672e98bec83`, committed in
d1848853 before the code). Code `strategies/fwd_ens.py` (3d388a84). Runner `scripts/fwd_ens_sanity.py --log`, run once
(a dry run of the script on synthetic 2000–2022 data, no real data, checked the code path first). Data: the forward-exam
calibration panel (`round7_growth.growth_data`, longhist + DTB3 cash + R7-1 funds, end 2022-12-31, holdout lock
asserted). **No 2023+ data loaded.** Registry: 4 rows (ensemble `exploration`, B1 / core / growth `rerun`), N = 812.

## Checks (pre-committed): all ✅

| Check | Result |
|---|---|
| (i) B1 / core / growth reproduce their registry DEV @10 bps Sharpe (0.7452 / 0.8745 / 0.7183) | 0.7452 / 0.8745 / 0.7183 ✅ |
| (ii) ensemble weights finite, ≥ 0, Σ ≤ 1, gross ≤ 2.5; fractions exactly 1/3 at every month-end reset | ✅ |
| (iii) shares (1,0,0) / (0,1,0) / (0,0,1): rows = that component's on its decision dates | ✅ ✅ ✅ |
| (iv) tracking vs the month-end-rebalanced 1/3 mix of the three components' own DEV returns ≤ 2.0 pp/yr | 0.08 pp/yr (mean gap +0.04 pp/yr) ✅ |
| (v) the run completes | ✅ |

## Numbers (DEV 2016-01-04 → 2022-12-30, 10 bps; reported, no bar, not evidence)

| | CAGR | Sharpe (registry) | Sharpe xT-bill | Vol | Max DD | 2018 | 2022 |
|---|---|---|---|---|---|---|---|
| **FWD-ENS** | 9.75% | 0.775 | 0.690 | 13.1% | −18.7% | −7.8% | −16.0% |
| B1 | 9.47% | 0.745 | 0.662 | 13.3% | −19.6% | −4.7% | −15.7% |
| R4-1 core | 6.49% | **0.875** | **0.726** | 7.5% | **−11.4%** | −2.7% | −8.3% |
| R7-1 growth | 12.71% | 0.718 | 0.660 | 19.3% | −29.1% | −16.7% | −23.9% |
| SPY | 11.59% | | 0.613 | 19.0% | −33.7% | −4.6% | −18.2% |

Ensemble: mean gross exposure 1.18×, mean leveraged-ETF capital weight 17%, turnover 4.3×/yr, sleeve fractions stayed
within 0.31–0.35. Daily correlations: ensemble vs core 0.989, vs growth 0.989, vs B1 0.968. Core vs growth 0.985.

## Reading

- The implementation works: it is causal, it matches the components exactly when given one share, and it tracks the
  literal 1/3 mix of the three books within 0.1 pp/yr. The forward entry can be added as registered.
- **Do not read the numbers as evidence.** DEV is seen data, and the components' DEV rows were known before the prereg.
  They come out as the prereg's §1 arithmetic predicted. The mix lands between its parts: above B1 and growth on Sharpe,
  **below the core** (0.690 vs 0.726 excess of T-bill), with a drawdown deeper than the core's and shallower than SPY's.
- **Power disclosure (no bar changes):** the DEV correlation of the ensemble with its best-Sharpe part is ≈ 0.99, above
  the 0.90–0.95 the prereg's §6 table assumed. SE(ΔSR) over 2 years is then ≈ 0.10, not 0.22–0.32. The test is
  sharper than the table says, and the expected ΔSR vs the core is about −0.04 here, so a FAIL on S1 is the most likely
  outcome. Per the prereg nothing here changes the hypothesis, bars or clock.
