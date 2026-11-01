# Pre-registration: SRS-1 `sector_rs_rotation` (EXPLORATION track)

Registered: 2026-11-01, before any results (finalized from the scout's draft
`draft_202611_sector_rs_rotation.md` after the review in **Amendment A**, at the end of this file).
**Amendment A overrides the draft text wherever they differ.** Results seen so far for this idea:
**none** (no relative-strength rule has been run on the 9 sector ETFs; R5-1 `broad_trend_sleeve` held
them inside a 33-ETF absolute-trend sleeve, and its per-sector results were not looked at for this
registration).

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

---

## Amendment A (2026-11-01, review before any run; no result of this idea seen)

Critical review of the draft. Each item fixes an ambiguity or a flaw; none loosens a bar.

1. **Data.** Yahoo chart total-return bars (`data.longhist.long_panels`, `extend=False`, no proxies)
   for the 9 ETFs and SPY; first bars 1998-12-22. **Cash = `CASH`, the FRED DTB3 T-bill index, in every
   window** (as R3/R5), not BIL: one consistent series; BIL earns ≈ 0.2 pp/yr less (limitation).
2. **Signal, exactly.** R(d) = adjusted close(d) / adjusted close 126 sessions earlier − 1. Rank the 9
   (8 for ex-XLK) by R(d); ties broken by the fixed ticker order XLB … XLY. A sector without a value
   is not eligible (only matters before mid-1999).
3. **Market filter, exactly.** At decision d: if SPY's adjusted close(d) < mean of SPY's last 210
   adjusted closes (including d), hold 100% CASH; otherwise top K equal weight (1/K each), 0 cash.
   Strict "<". SPY total-return closes (not price-only, as Faber used) — our only SPY series.
4. **Decisions:** last session of each month (calendar from the panel), fill at the next open;
   0.2% no-trade band (harness default). Weights are computed causally from all history ≤ the window
   end; evaluation starts at the window's first session with a forced initial decision (the
   `round3_trials.evaluate` convention), SPY buy-and-hold on exactly the same dates.
5. **DEV window:** 2016-01-04 → 2022-12-30 (no warm-up loss: history from 1998 feeds the signal).
6. **PRE_DEV window, amended (flaw: the draft's 1999-01 start has no signal).** With inceptions on
   1998-12-22, the 158-day neighbours have no signal before 1999-08. PRE_DEV = **2000-01-03 →
   2015-12-31**, base config only, 5 bps, run once after DEV with DEV-frozen parameters
   (`kind="robustness_predev"`). The sub-periods become **2000–2005, 2006–2010, 2011–2015**. Pass rule
   (unchanged in substance, made exact): annualized Sharpe of daily (strategy − SPY) returns > 0 in at
   least 2 of the 3 sub-periods. Added (stricter): PRE_DEV is reported in full and the idea is not
   promoted unless DEV passes too.
7. **Plateau neighbours, exactly (one at a time):** lookback {95, 158}; K {2, 4}; filter {158, 262}.
   PBO over these 7 (base + 6). Every neighbour must have PSR(excess) ≥ 0.70.
8. **Ex-XLK "survival", defined:** the base rule on the 8 ETFs without XLK (K = 3, same filter) must
   have PSR(excess vs SPY) ≥ 0.70 on DEV (the plateau tolerance). Logged as a trial.
9. **SPA family** = base + 6 neighbours + ex-XLK (8 configurations) at 5 bps on DEV, excess mode,
   5,000 stationary-bootstrap draws, seed 0; bar p(SPA_c, consistent) ≤ 0.10. rf-financed
   vol-matched SPA reported (not a bar).
10. **Which Sharpe for "Sharpe > SPY's at 20 bps":** the excess-of-T-bill Sharpe (DTB3), same dates.
11. **Speed limit** at 10 bps, `basis="excess"` (the claim is excess return); absolute basis reported.
12. **DSR** with N = `trial_stats()` read after all rows are logged.
13. **Correlations** with B1 and R3-2 (`b1_trend_blend`): daily, vs their saved DEV series in the
    registry (report only).
14. **Registry kinds:** DEV base / neighbours / ex-XLK `kind="exploration"`, cost stress
    `kind="stress"`, PRE_DEV `kind="robustness_predev"`. Rows: 1 + 6 + 1 + 2 + 1 = **11**.
15. **Code:** `strategies/explore_sector_rs.py::SectorRSRotation` (`sector_rs_rotation`); runner
    `scripts/explore_sector_rs.py` (computes everything, logs only at the end). Run exactly once.
