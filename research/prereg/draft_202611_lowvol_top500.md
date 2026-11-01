# Pre-registration: DRAFT `lowvol_top500` (EXPLORATION track) — DRAFT, NOT REGISTERED, DO NOT RUN

**Status: DRAFT written by the monthly research scout on 2026-11-01.** Not committed as a
registration, no trial logged, nothing run. A working session must re-read it, resolve open points
(marked **OPEN**) and commit it as the final pre-registration before any run.
Results seen so far for this idea: **none**. (No low-volatility or low-beta stock sleeve appears in
`research/trials.csv`. B1/`spy_voltarget` is index-level vol targeting, a different object.)

## 1. Hypothesis
Holding the 100 lowest-trailing-volatility stocks of the point-in-time top-500 universe (equal
weight, long-only, monthly, with a rank buffer) has an **excess-of-T-bill Sharpe ≥ SPY's** on DEV
at 5 bps with a materially smaller max drawdown (expected: Sharpe ≈ SPY ± 0.1, drawdown ≈ 70–80% of
SPY's), and a daily correlation with B1 low enough to be a useful second sleeve. Honest prior:
**coin flip at best**; the 2016–2022 window (growth/tech-led) is hostile to low-vol, and the
anomaly is concentrated in small, illiquid stocks (Li-Sullivan-Garcia-Feijóo 2014).

## 2. Causal mechanism: who pays us, and why
- Benchmark-constrained managers and lottery-seeking retail overpay for high-vol/high-beta stocks
  (Baker-Bradley-Wurgler 2011; Frazzini-Pedersen 2014 leverage constraints), so low-risk stocks have
  higher risk-adjusted returns.
- **Other side:** leverage-constrained investors and retail lottery buyers.
- Why it might disappear: low-vol ETFs (USMV/SPLV) made it crowded; after-cost large-cap evidence
  is thin; low-vol is a bet on rates and defensive sectors (utilities/staples), so it trades like
  a duration/sector tilt; long-only forfeits the short leg where much of the premium sits.
- No conditioning on outcomes.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | BBW 2011 (1968–2008); Frazzini-Pedersen 2014 (1926–2012). PRE_DEV 1993–2015 check via our own data |
| Pervasive | BAB documented across 20 countries and several asset classes (Frazzini-Pedersen 2014; unverified here) |
| Robust | Vol vs beta definitions give similar sorts; one definition frozen |
| Investable | Large caps only, monthly, buffered; speed limit below |
| Intuitive | Leverage/benchmark constraints (§2) |

## 4. Exact spec (frozen once registered)
- **Universe:** the existing point-in-time top-500 by dollar volume (as in `ew_universe_v2` and
  `stmom_top500_long`); excludes the same instruments those strategies exclude. Cash asset BIL.
- **Signal:** standard deviation of daily total returns over the trailing 252 trading days
  (minimum 200 valid days); lower is better. **No** beta estimation, no sector neutralization.
  **OPEN:** whether to run a second, *pre-declared* variant with a sector cap (≤ 25% per SIC-2
  group) as a separate counted trial; point-in-time SIC is not available, so if added it must use
  the filing-date SIC from `data/geo.py` headers.
- **Portfolio:** hold the lowest-vol 100 (quintile of the universe), equal weight, long-only, no
  leverage. Rank buffer: keep a current holding until its rank exceeds 150. Rebalance monthly,
  decision at last close, fill at next open.

| Parameter | Value | Source |
|---|---|---|
| Vol lookback | 252 trading days | Frazzini-Pedersen (1-year vol); Ang et al. use 1-month, but 1-year is the BAB convention |
| Held fraction | lowest 20% (100 of 500) | quintile convention (BBW) |
| Rank buffer | exit at rank > 150 | 1.5× entry rule, standard turnover control (no estimation) |

- Costs: 5 bps base; stress at 10 and 20 bps (the harness also applies its stock spread model).
- Code path (after registration): `strategies/<module>.py::LowVolTop500`.

## 5. Plateau test (±25%)
Lookback 189 and 315 days; held fraction 15% and 25% (75/125 names); buffer exit at rank 1.125× and
1.875× of the held count (≈ 113 and 188 at the default). All 6 neighbors logged as trials.

## 6. Primary metric
PSR of daily excess-over-SPY returns (template). Because this is a risk-reduction sleeve, **also
report** Sharpe in excess of T-bills, max drawdown, ulcer index and downside capture vs SPY, but the
pass decision uses §7.

## 7. Pass bars (all must hold; decided now)
Template §7 bars, with the speed limit run at `basis="absolute"` **and** `basis="excess"` (both must
pass). Additional: Sharpe-excess-of-T-bills ≥ SPY's on DEV; max drawdown ≤ 0.85 × SPY's on DEV;
monthly cross-sectional IC of *negative* trailing vol on next-month return, lag-1 mean > 0 with
t ≥ 2 (template stock-signal bar, sign pre-declared).

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 for all design and comparison.
- **PRE_DEV:** 1993 → 2015, once, DEV-frozen parameters, `robustness_predev`. Pass rule to pre-commit
  at registration: excess-of-T-bill Sharpe ≥ SPY's in PRE_DEV *and* max drawdown ≤ SPY's. **OPEN:**
  PRE_DEV top-500 universe availability for 1993–2000 (see RESEARCH.md → Alpaca historical universe
  data, survivorship); if unavailable, restrict to 2007+.
- **Holdout:** 2023-01-01 → today, once via `backtest/holdout.py`, after every bar. Look number: to
  be assigned from `research/holdout_log.csv` at that time.

## 9. Track
Exploration; never deployable directly; promotion needs a new confirmation pre-registration.

## 10. Trial accounting
Base 1 + plateau 6 + stress 2 + IC rows (counted as 1) = 10 rows expected, plus optional sector-cap
variant (+1 base, +2 stress) if adopted at registration.
