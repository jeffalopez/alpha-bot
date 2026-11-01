# Pre-registration: DRAFT `sector_rs_rotation` (EXPLORATION track) — DRAFT, NOT REGISTERED, DO NOT RUN

**Status: DRAFT written by the monthly research scout on 2026-11-01.** Not committed as a
registration, no trial logged, nothing run. Before it can run, a working session must re-read it,
fix any ambiguity, add the exact start-date check, and commit it as the final pre-registration
(date it then). Results seen so far for this idea: **none** (no relative-strength rule has been run
on the 9 sector ETFs; R5-1 `broad_trend_sleeve` used them with an *absolute* trend rule only, and
that run's per-sector results were not examined for this draft).

## 1. Hypothesis
Each month, holding the 3 of the 9 original SPDR sector ETFs with the highest 6-month return
(equal weight, long-only, T-bill/BIL when SPY itself is below its 10-month average) earns excess
Sharpe ≈ +0.0 to +0.1 vs SPY after 5–10 bps on DEV. Honest prior: **most likely fails** (sector
rotation is concentrated equity beta; published industry momentum decays and is partly time-varying
factor exposure). It is queued because it is cheap and the family is untested here.

## 2. Causal mechanism: who pays us, and why
- Industry momentum (Moskowitz-Grinblatt 1999): slow diffusion of industry-level news and
  under-reaction by investors who rebalance by asset class, not by sector; intermediate-horizon
  (6–12 month) persistence.
- **Other side:** slow, benchmark-bound institutions and contrarian rebalancers.
- Why it might not survive: ETFs make the trade crowded and cheap, so decay; replications outside
  the US are mixed (Nijman et al. 2004 Europe; Canada); recent work says profits vanish after
  adjusting for time-varying factor exposures; 2016–2022 was a mega-cap-tech regime where XLK
  dominance can flatter or hide the rule.
- No post-outcome conditioning: universe and rule fixed below.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Moskowitz-Grinblatt (JF 1999), 1963–1995; PRE_DEV 1999+ via the sector ETFs' own history (inceptions 1998-12) |
| Pervasive | Weak: mixed outside the US (Nijman et al. 2004); US industries only here |
| Robust | Single 6-month lookback at the literature default; plateau ±25% below |
| Investable | 9 liquid ETFs, monthly, turnover ≈ 3–5×/yr; speed limit below |
| Intuitive | Industry news diffuses slowly (§2) |

## 4. Exact spec (frozen once registered)
- **Universe:** XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY (all exist since 1998-12; XLRE/XLC are
  excluded because they start 2015/2018). Cash asset BIL (SGOV pre-BIL not needed: BIL from 2007;
  pre-2007 PRE_DEV uses a T-bill series as in earlier ETF preregs).
- **Signal:** total return over the trailing 126 trading days, skipping nothing (industry momentum
  shows no short-term reversal; the skip is a stock-level fix). Decision at last close of the month,
  fill at next open.
- **Portfolio:** top 3 equal-weight, long-only, no leverage. If SPY close < its 210-day mean
  (the 10-month filter, Faber 2007), hold BIL instead. Monthly.

| Parameter | Value | Source |
|---|---|---|
| Lookback | 126 trading days | Moskowitz-Grinblatt (6-month formation) |
| Number held | 3 of 9 | top tercile of the universe, convention |
| Market filter | 210-day mean (10 months) | Faber (2007) |

- Costs: 5 bps base; stress at 10 and 20 bps.
- Code path (to be written after registration): `strategies/<module>.py::SectorRSRotation`.

## 5. Plateau test (±25%)
Lookback 95 and 158 days; held 2 and 4 (nearest integers to ×0.75/×1.25 of 3 → 2 and 4); filter 158
and 262 days. Every neighbor must clear the primary bar minus 0.10. All 6 neighbors are logged as trials.

## 6. Primary metric
PSR of daily excess-over-SPY returns, same window. Secondary: Sharpe in excess of T-bills (report
next to rf=0), max drawdown, CAGR, per-year table, correlation with B1 and R3-2.

## 7. Pass bars (all must hold; decided now)
Template §7 bars verbatim: PSR(excess) ≥ 0.80 on DEV; DSR > 0.95 with N = the full registry;
Hansen SPA vs SPY over this family including neighbors p ≤ 0.10; Carver speed limit at 10 bps
(`basis="excess"`); BHY-haircut excess Sharpe > 0; Sharpe > SPY's at 20 bps; CSCV PBO < 0.5 over the
7-config grid. **Extra:** the result must survive dropping XLK (a run with 8 sectors, logged as a
trial) so it isn't a tech-regime artifact.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31, all design and comparison.
- **PRE_DEV:** 1999-01 → 2015-12, once, DEV-frozen params. Pass rule to pre-commit at registration:
  excess Sharpe vs SPY > 0 in at least 2 of the 3 sub-periods 1999–2005, 2006–2010, 2011–2015.
- **Holdout:** 2023-01-01 → today, once, `backtest/holdout.py` only, after every bar. Look number: to
  be assigned from `research/holdout_log.csv` at that time.

## 9. Track
Exploration; never deployable directly. Promotion needs a new confirmation pre-registration.

## 10. Trial accounting
Base 1 + plateau 6 + stress 2 + ex-XLK 1 = 10 registry rows expected, plus the PRE_DEV rerun rows.
