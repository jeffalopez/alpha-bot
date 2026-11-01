# Pre-registration: C1 `factor_etf_voltarget` (EXPLORATION track)

Registered: 2026-11-01, before any results. Results seen so far for this idea: **none.** No factor ETF
(QUAL, USMV, MTUM, SPLV, VLUE, IJR, IJH, RSP) appears in `research/trials.csv`. The only thing looked at
before this file was data availability (first Yahoo bar of each ETF and early volume; no returns):
QUAL 2013-07-18, MTUM 2013-04-18, VLUE 2013-04-18, USMV 2011-10-20, SPLV 2011-05-05, IJR/IJH 2000-05-26,
RSP 2003-05-01. Early volume is thin (median first-60-day volume: MTUM ~2,000 shares/day, VLUE ~350).

Prior knowledge that shaped the idea (disclosed, not evidence): B1 `spy_voltarget` (the champion) is on
DEV and PRE_DEV, so its 16%/20-day/0.10-band settings were seen on DEV. Reusing them here is a frozen
inheritance, not a choice made on this idea's results. The literature view in RESEARCH.md: smart-beta
indexes earn ≈ 3%/yr before ETF listing and −0.5% to −1% after (Huang-Song-Xiang, JFQA 2024) [B];
"USMV trailed SPY over 10 years" [C]. So the honest prior is **no excess return; maybe lower drawdown.**

## 1. Hypothesis
An equal-risk (inverse-volatility) blend of three live MSCI factor ETFs (QUAL quality, USMV minimum
volatility, MTUM momentum), scaled by B1's volatility-targeting rule with the rest in T-bills, earns an
**excess-of-T-bill Sharpe ≥ SPY's** with a **max drawdown ≤ SPY's** over DEV 2016–2022 after 5 bps costs.
Expected effect: Sharpe within ±0.15 of SPY, drawdown 60–85% of SPY's. Horizon: monthly blend, daily
exposure check.

## 2. Causal mechanism: who pays us, and why
- **Low volatility (USMV):** leverage- and benchmark-constrained investors overpay for high-beta stocks
  (Frazzini-Pedersen 2014; Baker-Bradley-Wurgler 2011). Other side: constrained managers, lottery-seeking
  retail.
- **Quality (QUAL):** investors underprice persistent profitability (Novy-Marx 2013; Asness-Frazzini-
  Pedersen "Quality minus junk" 2019). Other side: investors anchored on cheap, low-quality firms.
- **Momentum (MTUM):** underreaction to news and slow information diffusion (Jegadeesh-Titman 1993).
  Other side: investors who anchor and sell winners early (disposition effect).
- **Blend:** the three are imperfectly correlated in their *active* returns (momentum and low-vol rotate),
  so the blend's tracking error is lower than each one's.
- **Vol overlay (B1):** volatility clusters and is weakly related to near-term returns at the index level
  (Moreira-Muir 2017; literature grade for capped-at-1 vol targeting: drawdown control [A], Sharpe gain [C]).
- **What would make it disappear:** crowding after ETF launch (the Smart Beta Mirage); long-only funds keep
  only the long leg; cap-weighted factor ETFs are mostly market beta. All three tilt to large caps, where
  value and size premia are weakest (Israel-Moskowitz 2013).
- No conditioning on post-outcome variables: the ETF list is the set of the three largest single-factor
  iShares MSCI US funds that existed by 2013, fixed now.

## 3. Berkin-Swedroe criteria (each: evidence + source)
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Momentum 1927–, low-vol 1926–2012 (Frazzini-Pedersen), profitability 1963– (Novy-Marx). The ETFs' own live records start 2011–2013 |
| Pervasive | All three documented internationally (Asness-Moskowitz-Pedersen 2013; FP 2014; AFP 2019) |
| Robust | Different index definitions (MSCI vs others) give similar exposures; plateau test below |
| Investable | Three liquid ETFs (all > $10 bn AUM by 2022), monthly rebalance; speed limit below. Early-life liquidity was thin (stress at 20 bps) |
| Intuitive | §2 |

**Index-design overlap (disclosed):** the MSCI indexes behind these funds were designed and back-tested on
data that includes the early ETF years only partly. To my knowledge (from memory, **unverified**, grade C):
MSCI USA Minimum Volatility launched 2008 (USMV live from 2011, so 2011+ is out of design sample);
MSCI USA Sector Neutral Quality launched ~Dec 2012 and MSCI USA Momentum ~Feb 2013 (QUAL/MTUM live 2013).
So 2013–2015 is out of the index-design sample for all three, but only just; DEV 2016–2022 is cleanly
post-design. The rule's own design (equal risk + B1 overlay) never saw any factor ETF returns.

## 4. Exact spec (frozen)
- **Universe:** QUAL, USMV, MTUM (Yahoo total-return bars via `data/longhist.py`), cash = `CASH`
  (FRED DTB3 T-bill index). Benchmark SPY buy-and-hold, same window, same costs.
- **Blend weights (decided at each month-end close t, filled at open t+1):**
  w_i = (1/σ̂_i) / Σ_j (1/σ̂_j), σ̂_i = std of the last `risk_window` daily close-to-close total returns
  (all three must have a full window; otherwise hold nothing). Correlations ignored (equal standalone risk).
- **Blend return used for the overlay:** r_b,t = Σ_i w_i(latest month-end ≤ t−1) · r_i,t (constant-mix
  approximation, data ≤ t only).
- **Vol overlay (B1 rule):** e_t = min(1, σ_target / σ̂_b,t), σ̂_b,t = annualized std of r_b over the last
  `vol_window` days. Held exposure changes only when |e_t − held| > 0.10 (B1 band) on any day.
  Before the first σ̂_b exists, exposure = 1. Weights = held exposure × blend weights; the rest in `CASH`.
- **Decision dates** = month-ends ∪ exposure-change days. Engine band 0.002 (harness default).
- **Free parameters (3):**

| Parameter | Value | Source |
|---|---|---|
| `risk_window` (blend inverse-vol lookback) | 63 days | ~3-month vol, Carver *Systematic Trading*; same as R3-2 `etf_trend_sleeve` (set before any factor ETF run) |
| `sigma_target` | 0.16 | B1 (SPY's long-run vol; fixed before 2016 data) |
| `vol_window` | 20 days | B1 / Moreira-Muir 2017 (one-month realized vol) |

- **Fixed constants (inherited, not free, not swept):** exposure cap 1.0 (no leverage), exposure band 0.10
  (B1), cash = T-bills.
- Costs: 5 bps per side base; stress at 10 and 20 bps.
- Code path: `strategies/factor_etf.py::FactorEtfVolTarget` (`factor_etf_voltarget`); diagnostic
  `FactorEtfBlend` (`factor_etf_blend`, the same blend with no overlay). Runner
  `scripts/c1_factor_etf.py`.

## 5. Plateau test (±25%)
`risk_window` 47 / 79; `sigma_target` 0.12 / 0.20; `vol_window` 15 / 25 (one at a time, others at default,
DEV, 5 bps). All 6 logged. Pass requires every neighbor to also have excess-of-T-bill Sharpe ≥ SPY's − 0.10
**and** max drawdown ≤ SPY's.

## 6. Primary metric
Excess-of-T-bill Sharpe vs SPY's (same dates), and max drawdown vs SPY's. Also reported (template): PSR of
daily excess-over-SPY returns, CAGR, per-year table, beta, correlation with B1.

## 7. Pass bars (decided now)
**Exploration verdict "promising"** needs ALL of:
1. DEV, 5 bps: excess-of-T-bill Sharpe ≥ SPY's.
2. DEV, 5 bps: max drawdown ≤ SPY's (no deeper).
3. Carver speed limit at 10 bps, `basis="absolute"` (risk-reduction sleeve): pass. (`basis="excess"` reported.)
4. Plateau (§5): all 6 neighbors pass their bar.
5. Extra window (§8), 5 bps: bars 1 and 2 also hold.
6. DEV, 20 bps: excess-of-T-bill Sharpe ≥ SPY's (template "Sharpe > SPY's at 20 bps").

**Candidate-grade** (needed before any confirmation prereg could cite this) additionally needs the template
bars: PSR(excess vs SPY) ≥ 0.80; DSR > 0.95 with N = `trial_stats()`; Hansen SPA (excess mode, family = base
+ 6 neighbors + blend diagnostic) p ≤ 0.10, vol-matched-rf SPA reported; Harvey-Liu BHY haircut Sharpe > 0;
CSCV PBO < 0.5 over the 7-config plateau grid. I expect these to fail (Sharpe SE ≈ 0.39 over 7 years); that
alone makes the result exploration-only, which is the track anyway.

**Usefulness vs B1** (reported, not a bar): excess-of-T-bill Sharpe and max DD vs B1 on the same window, and
daily correlation with B1. A sleeve that doesn't beat B1 adds nothing to slot1.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 (`research.run_dev`, longhist Yahoo panel; history from 2013 is used only
  for signal warm-up).
- **Extra window (PRE_DEV-like):** first held decision (QUAL inception 2013-07-18 + 63-day warm-up, ≈ 2013-10)
  → 2015-12-31, once, DEV-frozen params, 5 bps and 20 bps. Pre-committed pass rule: bars 1 and 2.
  Only ~2.2 years: read as a sanity check, not evidence. It is out of index-design sample only barely (§3).
- **Fund's own index history:** MSCI index levels are only on MSCI's JS end-of-day tool (no free API in this
  repo); if not obtainable without paid data, reported as "not obtained". No paid data.
- **Holdout:** not touched. No look is requested by this exploration; promotion needs a new confirmation
  pre-registration (and a fresh audit before any look).

## 9. Track
Exploration: cheap, labeled exploratory, never deployable directly.

## 10. Trial accounting
All rows `kind="exploration"` (returns saved), notes tag the role:
- base DEV 5 bps (1); plateau (6); stress DEV 10 / 20 bps (2); extra window 5 / 20 bps (2) = 11 for the rule;
- diagnostics: `factor_etf_blend` DEV + extra window (2); B1 `spy_voltarget` on the extra window (1); B1 on DEV
  on this Yahoo panel (`cash_symbol="CASH"`) is an identical spec to an existing row → `kind="rerun"` (not a
  trial) if its Sharpe matches that row to 4 decimals, otherwise logged as `exploration` (counted);
- descriptive buy-and-hold on DEV, each single ETF: QUAL, USMV, MTUM, SPLV, VLUE, IJR, IJH, RSP (8).
Expected: **22 exploration rows + 1 rerun.**
