# FWD-MF DEV sanity run (implementation check, NOT evidence), 2026-12-22

Prereg: [`research/prereg/fwd_mf_2026-12.md`](../prereg/fwd_mf_2026-12.md) §8 (sha256 `31e764fd9d95`, committed in
66a4642b before the code). Code `strategies/fwd_mf.py` (43ca3346). Runner `scripts/fwd_mf_sanity.py --log`, run once.
Data: the SB-3 research panel (`superbot_2026_11.sb_data`, end 2022-12-31, holdout lock asserted) + DBMF Yahoo total
return (first bar 2019-05-08). **No 2023+ data loaded.** Registry: 2 rows (twin `exploration`, SB-3 `rerun`), N = 811.

## Checks (pre-committed): all ✅

| Check | Result |
|---|---|
| SB-3 reproduces its registry DEV @10 bps row (0.7512 / 11.91% / −27.88%) | 0.7512 / 11.91% / −27.88% ✅ |
| Twin weights finite, ≥ 0, Σ ≤ 1 | ✅ |
| Twin = SB-3 exactly before DBMF's first bar (no DBMF held) | ✅ |

## Numbers (DEV 2016-01-04 → 2022-12-30, 10 bps; reported, no bar)

| | CAGR | Sharpe (rf 0) | Sharpe xT-bill | Max DD | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|---|
| FWD-MF twin | 13.4% | 0.930 | 0.854 | −24.2% | +27.9% | +13.4% | +25.7% | **−3.4%** |
| SB-3 | 11.9% | 0.751 | 0.685 | −27.9% | +33.1% | +16.0% | +30.9% | −20.6% |
| SPY | 11.6% | 0.672 | 0.613 | −33.7% | +31.2% | +18.3% | +28.7% | −18.2% |

DBMF era only (2019-05-08 → 2022-12-30): twin 13.9% CAGR / −20.3% max DD; SB-3 11.0% / −27.9%; SPY 10.0% / −33.7%.
Mean DBMF capital weight there 0.40 (the 20% base share × the engine's leverage, L ≈ 3.3 on average).

## Reading

- The implementation works and is causal; the forward entry can be added as registered.
- **Do not read the numbers as evidence.** The whole gain is one year: 2022, when stocks and bonds fell together and
  trend funds were short bonds (twin −3.4% vs SB-3 −20.6%). In 2019–21 the twin trailed SB-3 by ≈ 3–5 pp a year (the
  fund's fee and its calm-year drag, levered ≈ 2×). That is exactly the profile the literature predicts (pays in slow
  bears, costs in bulls) and exactly why a two-year forward window may show only the cost. DEV is seen data, DBMF
  covers 3.6 of 7 years, and the 2022 episode is a single draw.
- Per the prereg nothing here changes the hypothesis, bars or clock.
