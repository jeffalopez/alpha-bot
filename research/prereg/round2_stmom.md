# Pre-registration: R2-1 `stmom_top500_long` (CONFIRMATION track)

Registered 2026-10-31, before any results. Source: Medhat & Schmeling (2022, RFS) "Short-term Momentum".

- **Hypothesis:** among the largest US stocks, last month's winners with high share turnover keep outperforming the following month (long leg).
- **Universe:** point-in-time monthly top-500 (`load_universe(n=500)`), excluding SIC 6000–6999.
- **Signal (formation month t−1):** trading days 1…(d−3), skipping the last 3 sessions as the implementation lag. At least 15 valid sessions required.
  - `r`: adjusted-close return over the window.
  - `TO`: sum of raw volume over the window ÷ split-adjusted shares outstanding (EDGAR, filing date + 1 day).
- **Portfolio:** long the names in the top half by `r` **and** the top half by `TO` (independent median splits). Value-weighted by prior month-end market cap, 5% name cap, rebalanced monthly (decide at month-end close, fill at next open).
- **Costs:** 5 bps base; stress tests at 10 and 20 bps.
- **Fixed:** no other parameters, no quantile or buffer variants.
- **Period:** DEV (2016–2022), with 2019–2022 reported separately (after the paper's sample).
- **Primary metric:** PSR of excess-over-SPY returns.
- **Pass if all hold:**
  - PSR(excess) ≥ 0.80;
  - DSR > 0.95 with N = the full registry;
  - Sharpe > SPY's at 20 bps.

## Amendment 2026-10-31 (added before any R2-1 result was seen; stricter only)
- **Carver "speed limit" gate:** annual cost in Sharpe units (turnover × cost ÷ volatility) at 10 bps
  must be ≤ ⅓ × the haircut pre-cost excess Sharpe (0.75 × DEV pre-cost excess Sharpe vs SPY).
  Fail → R2-1 fails regardless of the other bars.
