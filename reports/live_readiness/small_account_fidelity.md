# Small-account fidelity: core_portfolio (slot8)

Generated 2026-12-27 by `scripts/small_account_fidelity.py` from the slot's paper record 2026-11-02 .. 2026-12-24. Method and the pre-set PASS bar: `src/alpha_bot/backtest/small_account_fidelity.py`.

| capital | variant | max \|weight error\| (pp) | cash left | legs < min trade (0.5% of capital, $1-$25) | fractional legs < $1 | unheld targets | vs $1M account: mean / max (pp) | trades skipped (< min trade) | vs target incl. drift: mean / max (pp) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| $500 | fractional | 0.08 | $5.38 (1.1%) | - | - | - | 0.26 / 0.66 | 7 | 0.61 / 1.24 | PASS |
| $500 | whole | 33.43 | $226.16 (45.2%) | DBC, SPY | - | DBC, SPY | 55.87 / 80.54 | 0 | 56.00 / 80.72 | FAIL |
| $750 | fractional | 0.08 | $8.07 (1.1%) | - | - | - | 0.24 / 0.59 | 6 | 0.57 / 1.24 | PASS |
| $750 | whole | 33.43 | $356.44 (47.5%) | SPY | - | SPY | 46.84 / 70.18 | 0 | 46.97 / 70.36 | FAIL |
| $1,000 | fractional | 0.08 | $10.76 (1.1%) | - | - | - | 0.26 / 0.66 | 7 | 0.61 / 1.24 | PASS |
| $1,000 | whole | 33.43 | $423.88 (42.4%) | SPY | - | SPY | 47.37 / 77.36 | 0 | 47.50 / 77.54 | FAIL |
