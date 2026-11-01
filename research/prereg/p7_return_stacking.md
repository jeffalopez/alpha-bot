# Pre-registration: P7 `return_stack` family (STK-T, STK-G, STK-B, STK-MIX) + LEV-0 control (CONFIRMATION track)

Registered: 2026-11-01, **before any run of any member of this family** (no `return_stack` or `lev0_constant_spy`
row exists in `research/trials.csv`; registry N = 426 trials at registration). This file has **no runner
front-matter on purpose**: `research/runner.py` only knows the `longhist` / `alpaca_universe` sources and cannot
build the synthetic-before-inception SSO with the measured-cost model, nor run five members as one trial family.
The family is run by `scripts/p7_return_stacking.py`, which applies the runner's rules itself: it refuses unless
this file, the script and `strategies/stacking.py` are committed and clean; it records this file's sha256 in
`research/prereg_runs.csv` on the first run (any later edit → refused; re-runs are logged `kind="rerun"`); it sets
`ALPHA_BOT_RESEARCH_ONLY=1`; every data loader refuses ≥ 2023-01-01. It reuses the runner's own
`evaluate_window` / `daily_metrics` (same metrics, same speed limit) and `validation.spa_test`.

**Results already seen for this idea (so they cannot count as evidence):**
- `research/results/evidence_map_2026-11.md` §3 (lead R1/R4/R5): live stacking funds 2018–2026 (NTSX, GDE, RSSB,
  RSST, PSLDX, PSTKX) and frictionless replicas SPY + 0.5×(IEF − rf) 2002–22 (+1.65 pp/yr), SPY + 0.5×(GLD − rf)
  2004–22 (+3.77), SPY + 0.5×(AQMIX − rf) 2010–26 (+1.74). **So 2002–2015 of PRE_DEV, all of DEV and 2023+ have
  been seen for the bond and gold overlays.**
- R3-2 `etf_trend_sleeve` standalone results (PRE_DEV 2003–15 and 2007–15, DEV; `research/topics/results-rounds2-3.md`):
  the trend overlay's 2003+ behaviour is seen. Its 1993–2002 behaviour was never run.
- SSO's measured tracking (`research/results/levered_etf_tracking_2026-11.md`; a cost measurement, no strategy).
- The **unseen** span is 1993-01-29 → 2001-12-31 (and the 1970–1992 deep history); it is reported separately.

## 1. Hypothesis
Holding 100% S&P 500 exposure plus a 50% overlay of a crash-diversifying return stream — built long-only, with no
borrowing, as 50% SSO (2× SPY) + 50% overlay asset (gross 1.5, weights sum ≤ 1), rebalanced monthly — beats SPY
buy-and-hold over 1993–2015 by ≥ 1 pp/yr CAGR after measured leverage costs and 10 bps trading costs, with a higher
Sharpe in excess of T-bills and no deeper max drawdown; and it beats the dumb constant-leverage control (LEV-0) at
equal risk. Expected effect (prior, from the replicas): +0.5 to +2 pp/yr, excess-vs-SPY IR ≈ 0.2–0.35, i.e. t ≈ 1–1.7
over 23 years: **a weak prior; a FAIL is the likely outcome for single overlays**.

## 2. Causal mechanism: who pays us, and why
- The overlay earns its own premium (term premium for Treasuries; trend/time-series momentum premium; gold: no
  agreed premium, a crisis hedge) *on top of* the equity premium, because the 2× fund lets us hold both with the
  same capital. We pay the financing (T-bill + spread, measured) for 0.5 units.
- Other side: leverage-constrained investors (Frazzini-Pedersen 2014, "Betting against beta"; Asness-Frazzini-Pedersen
  2012 risk parity) cannot lever and so overpay for high-beta assets/underweight low-vol diversifiers; trend: hedgers
  and slow-moving capital (Moskowitz-Ooi-Pedersen 2012; Hurst-Ooi-Pedersen 2017).
- Why it could fail: financing cost ≥ overlay premium (bonds after the 40-year bull; gold has no cash flows); the
  daily-reset 2× fund's crash/financing drag (measured 1.3–1.4%/yr per borrowed unit); overlays that fall *with*
  equities (2022 bonds; 2008-Q4 gold briefly).
- No conditioning on post-outcome variables: weights use only data ≤ the decision date.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Term premium positive in most decades since 1926 (Ilmanen, *Expected Returns* 2011 [B]); TSMOM since 1880 (Hurst-Ooi-Pedersen 2017 [B]); gold: no persistent premium (Erb-Harvey 2013 "The golden dilemma" [B]) |
| Pervasive | Stacking replicas positive for 3 different overlays (evidence map §3, informal, [C]) |
| Robust | One structural constant (overlay 50%, the maximum that is feasible with a 2× fund and no borrowing); a 37.5% overlay is reported and logged |
| Investable | SSO $5B AUM, measured spread 0.6% over T-bills (2010–22); speed limit below |
| Intuitive | §2 |

## 4. Exact spec (frozen)
Code: `src/alpha_bot/strategies/stacking.py` → `ReturnStack`, `ConstantLeverageSpy`; runner
`scripts/p7_return_stacking.py` (`PYTHONPATH=src:scripts .venv/bin/python scripts/p7_return_stacking.py --log`).

**Instruments.** SPY; SSO (ProShares Ultra S&P500, 2× daily reset, ER 0.89%) = actual Yahoo total-return bars from
2006-06-21, synthetic daily-reset before (chain-linked, `data/levered.py::with_funds`, actual used only if its daily
correlation with the synthetic twin is ≥ 0.95); overlay assets IEF, GLD and the R3-2 sleeve's SPY, EFA, IEF, TLT,
GLD, DBC; `CASH` = T-bill index (FRED DTB3). Pre-inception proxies: `longhist` `extend=True` (VFINX, VGTSX, VFITX,
VUSTX). **GLD has no daily proxy before 2004-11-18 and DBC none before 2006-02-06** (`longhist.PROXIES`): an overlay
asset with no tradable price on a decision date is replaced by `CASH` (the overlay is idle: STK-G ≈ 1.0× SPY minus
SSO financing from 1993 to 2004-11). This is disclosed, not fixed.

**SSO cost model = the measured-cost `worst` variant** (`scripts/levered_tracking_study.py::variant_kw("worst")`
applied to SSO; its P4 proposal): daily synthetic return
r = 2·r_SPY − r_cash − (TED_t−1 + 0.10·Tbill_t−1)·days/365 − c·days/365 − k·r_SPY²,
with TED = FRED TEDRATE (forward-filled after 2022-01-21), k = 0.07 (SSO's own 2010–22 crash fit, levered study §3),
and the constant c set so the model's 2010–22 average drag = max(measured SSO drag, ER + 0.50% prereg-style
spread) = max(1.30%, 1.39%), floored at the 0.89% ER. **Stress (logged, `kind="stress"`):** k = 0.26 (the 2006–22
fit that includes 2008), c re-solved the same way, main members only, 10 bps.

**Members** (monthly: decide at each month-end close, fill at the next open; targets are held as weights between
month-ends and drift; overlay o = 0.5, SSO weight o/(m − 1) = 0.5, SPY weight 1 − o − 0.5 = 0):
| Member | Overlay (50% of capital) |
|---|---|
| STK-T | 0.5 × the frozen R3-2 `EtfTrendSleeve()` month-end weights (default params; its cash share stays in CASH) |
| STK-G | 0.5 GLD (CASH where GLD has no price) |
| STK-B | 0.5 IEF |
| STK-MIX | 0.5 split across T, G, B by inverse trailing 63-session vol (G only once it has 63 returns; T's vol = vol of the sleeve's own causal simulated returns at 5 bps, as `B1TrendBlend` does); before any vol exists the overlay is CASH |
| LEV-0 1.25× | 0.25 SSO + 0.75 SPY (control) |
| LEV-0 1.5× | 0.5 SSO + 0.5 SPY (control) |

| Free parameter | Value | Source |
|---|---|---|
| `mix_vol_window` (STK-MIX only) | 63 sessions | R3-2 sleeve's own vol window (frozen round-3 default) |

Structural constants (not tuned, not free): overlay 0.5 (the maximum feasible with a 2× fund at 100% equity and no
borrowing; x1.25 = 0.625 is infeasible), monthly schedule, the sleeve (frozen R3-2). Total free params: **1** (≤ 3).
Costs: engine slippage 10 bps per trade (gate), also 5 and 20 bps.

## 5. Plateau test
- `mix_vol_window` at 47 and 79 (×0.75 / ×1.25), STK-MIX, PRE_DEV 10 bps: each must clear bar B3 (one-sided
  sensitivity, logged as trials).
- Overlay 0.375 (×0.75, SSO 0.375 + SPY 0.25 + overlay 0.375) for every member, PRE_DEV 10 bps: logged, enters the
  SPA family, **reported only** (the ×1.25 side is infeasible, so it can't be a two-sided plateau).

## 6. Primary metric
Sharpe in excess of T-bills (`sharpe_tbill`) on PRE_DEV 1993-01-29 → 2015-12-31 at 10 bps, vs SPY buy-and-hold on
exactly the same dates with the same cost model; PSR of daily excess-over-SPY returns as the significance check.

## 7. Pass bars — per member M ∈ {T, G, B, MIX}, PRE_DEV, 10 bps unless stated (all must hold)
- **B1** CAGR(M) ≥ CAGR(SPY) + 1.0 pp.
- **B2** max drawdown(M) no deeper than SPY's.
- **B3** sharpe_tbill(M) > sharpe_tbill(SPY).
- **B4 (LEV-0 rule)** sharpe_tbill(M) > max(sharpe_tbill(LEV-0 1.25×), sharpe_tbill(LEV-0 1.5×)) (equal-vol
  comparison with financing at T-bills: higher excess Sharpe ⇔ higher return at the same vol).
- **B5** PSR(daily M − SPY) ≥ 0.80.
- **B6** Carver speed limit at 10 bps, `basis="excess"` (`validation.speed_limit_from_returns`).
- **B7** sharpe_tbill(M) > sharpe_tbill(SPY) at 20 bps.
- **B8** Hansen SPA (stationary bootstrap, 2000 draws, seed 0), `vol_matched_rf` mode, over the **whole family**
  at 10 bps on PRE_DEV: 4 mains + 4 overlay-0.375 + 2 MIX vol-window neighbours + 2 LEV-0 = 12 series:
  p(SPA_c) ≤ 0.10. The plain `excess` SPA is reported.
- **B9** (STK-MIX only) both `mix_vol_window` neighbours clear B3.
- DSR (N = the whole registry after logging) is **reported, not a bar**: it deflates the absolute Sharpe, which a
  1.0-beta stack can raise only by its small overlay increment; the multiple-testing control here is B8. This is
  a deliberate, pre-results departure from TEMPLATE §7, stated now.
- Verdict per member: PASS only if every bar holds. A PASS means "eligible for a holdout look after an
  independent audit (CLAUDE.md §6)", nothing more.

## 8. Data windows and reports
- **PRE_DEV 1993-01-29 → 2015-12-31**: the gate (causal weights on all history ≤ the window end, forced first decision
  at the window start, runner `evaluate_window`). Report the unseen sub-period **1993-01-29 → 2001-12-31** and the
  GLD-available sub-period 2004-12-01 → 2015-12-31 (report only).
- **DEV 2016-01-01 → 2022-12-31**: report only, 10 bps (seen via the replicas).
- **DEEPHIST 1970-01-31 → 1992-12-31** (monthly proxies, `data/deephist.py`, report only, 10 bps): equity = French
  daily market (SPY), SSO = the same `worst` daily synthetic on it (TED before 1986-01: flat 1.5%, the 1986–87
  level; FRED has no TED earlier), bonds = DGS10 par-bond (≈ 7.8y duration vs IEF ≈ 7.5y), gold = datahub monthly
  **average** prices (smoothed), **ownable only from 1975-01-01 (before: CASH; disclosed)**, trend = the monthly
  R3-2 approximation `monthly_proxy.monthly_trend_weights` on equity/bonds/gold (gold signal lagged one extra
  month; no EFA/TLT/DBC proxies), MIX = inverse 12-month vol. Monthly targets via `monthly_proxy.simulate` at
  10 bps. Pre-stated *flag* (not a gate): STK-G loses to the market by > 2 pp/yr over 1975–1992.
- **Per-crash table** (cumulative return, peak → trough of the S&P): 1973-01→1974-09, 1980-11→1982-07,
  1987-08→1987-11 (monthly), 1990-07-16→1990-10-11, 1998-07-17→1998-10-08, 2000-03-24→2002-10-09,
  2007-10-09→2009-03-09, 2011-04-29→2011-10-03, 2015-05-21→2015-08-25, 2018-09-20→2018-12-24, 2020-02-19→2020-03-23,
  2022-01-03→2022-10-12 (the last three from DEV, report only).
- **Tax note** (report only): FIFO lot ledger (`backtest/tax.py`) on the PRE_DEV 10 bps fills: short-term share of
  realized gains and realized gains per year as % of equity (SPY buy-and-hold realizes none).
- **Holdout 2023-01-01 → today: not touched.** Only `backtest/holdout.py` can read it, after an audit.

## 9. Track
Confirmation. A PASS member still needs an independent audit, a holdout look and ≥ 3 months of paper before any
capital; no paper slot or execution change comes from this file.

## 10. Trial accounting (expected registry rows)
PRE_DEV: 6 members × 3 costs = 18 (10 bps `robustness_predev`, 5/20 `stress`) + 4 overlay-0.375 + 2 MIX
neighbours (`robustness_predev`) + 4 k = 0.26 (`stress`) = 28; DEV: 6 (`dev`); DEEPHIST: 6
(`robustness_deephist`). **≈ 40 rows**, notes tagged `[prereg:p7_return_stacking@<sha12>] [family:return_stacking]`.
