# Small-account fidelity: core_portfolio (slot8)

Generated 2026-12-27 by `scripts/small_account_fidelity.py` from the slot's paper record 2026-11-02 .. 2026-12-24. Method and the pre-set PASS bar: `src/alpha_bot/backtest/small_account_fidelity.py`.

| capital | variant | max \|weight error\| (pp) | cash left | legs < min trade ($25) | fractional legs < $1 | unheld targets | vs $1M account: mean / max (pp) | trades skipped (< min trade) | vs target incl. drift: mean / max (pp) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| $500 | fractional | 0.00 | $5.00 (1.0%) | - | - | - | 3.72 / 7.50 | 20 | 3.80 / 7.64 | FAIL |
| $500 | whole | 33.43 | $226.16 (45.2%) | DBC, SPY | - | DBC, SPY | 53.97 / 80.72 | 0 | 54.01 / 80.72 | FAIL |
| $750 | fractional | 0.00 | $7.50 (1.0%) | - | - | - | 1.05 / 3.25 | 19 | 1.39 / 4.00 | FAIL |
| $750 | whole | 33.43 | $356.44 (47.5%) | SPY | - | SPY | 46.61 / 70.37 | 0 | 46.64 / 70.36 | FAIL |
| $1,000 | fractional | 0.00 | $10.00 (1.0%) | - | - | - | 0.98 / 3.25 | 17 | 1.31 / 4.00 | FAIL |
| $1,000 | whole | 33.43 | $423.88 (42.4%) | SPY | - | SPY | 47.46 / 77.55 | 0 | 47.50 / 77.54 | FAIL |
