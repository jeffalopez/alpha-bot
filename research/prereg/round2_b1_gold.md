# Pre-registration: C2 `b1_gold` (CONFIRMATION track)

Registered 2026-10-31. **The DEV result has already been seen** (informal exploration by
the macro research agent: Sharpe 0.81 → 0.89). DEV therefore **cannot** serve as evidence.
Confirmation comes only from data that hasn't been examined.

- **Spec:** 80% B1 sleeve (unchanged: 16% target, 20-day volatility, cap 1.0, 0.10 band,
  remainder in cash/BIL) + 20% GLD. Sleeves rebalance monthly, or when drift exceeds
  5 pp. Costs 5 bps.
- **Evidence windows:**
  1. **PRE-2016:** 2005-01 → 2015-12 (GLD inception 2004-11; `longhist` data, cash = CASH).
  2. **Holdout:** 2023+, only through the one-shot holdout runner, after B1's own holdout
     look. A combined holdout look gets logged as a separate look.
- **Pass if:** in the PRE-2016 window, Sharpe > B1's (same window and costs) **and** max
  drawdown ≤ B1's, at 5 and 10 bps.
- **No variants:** the 10% GLD version is *not* registered.
