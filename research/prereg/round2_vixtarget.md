# Pre-registration: R2-2 `spy_vixtarget` (CONFIRMATION track)

Registered 2026-10-31, before any results. Source: Božović (2024), VIX-managed portfolios.

- **Hypothesis:** scaling SPY exposure by implied volatility (VIX) beats B1's realized-volatility scaling, with less trading.
- **Volatility estimate:** σ̂ = κ · mean(VIX close over the prior 21 sessions) / 100.
  - κ = median over 1990–2015 of (realized 21-day forward volatility ÷ VIX), estimated **once on pre-DEV data and then frozen**.
- **Weight:** w = min(1, 0.16 / σ̂). The remainder goes in BIL, or a T-bill proxy before BIL existed.
- **Trading:** trade only when |Δw| > 0.10; decide at close t, fill at the next open; costs 5 bps.
- **Periods:** 1993–2015 (pre-DEV, long-history data) **and** DEV 2016–2022.
- **Pass if:**
  - Sharpe ≥ B1's in **both** periods (B1 is re-run on the same pre-DEV data as a comparison); and
  - turnover ≤ B1's.
- **Conditional follow-up R2-3 (term-structure halving):** registered only if R2-2 passes.
