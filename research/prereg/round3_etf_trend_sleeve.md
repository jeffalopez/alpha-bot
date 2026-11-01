# Pre-registration: R3-2 `etf_trend_sleeve` + blend with B1 (CONFIRMATION track)

Registered 2026-10-31, **before any R3-2 run**. Prior exposure to disclose: informal DEV
correlations of GLD/IEF/DBC/EFA with B1 and a few DEV static blends were seen
(`exploration_informal`, RESEARCH.md → Macro, cross-asset); **no trend sleeve was ever run**,
and nothing was seen pre-2016. Sources: Moskowitz-Ooi-Pedersen (2012) TSMOM; Hurst-Ooi-Pedersen
(2017) century of trend; Faber GTAA; Carver handcrafting (risk weights).
Code: `strategies/round3.py → EtfTrendSleeve, B1TrendBlend`; runner `scripts/round3_trials.py`.

## Hypothesis and causal story
A long-only, monthly, multi-asset trend sleeve across equities (SPY, EFA), Treasuries (IEF,
TLT), gold (GLD) and commodities (DBC) has low correlation with B1 and tends to make money in
equity crises (bonds/gold trending up while equities trend down). Added at a fixed 30% risk
share to B1, it should raise portfolio Sharpe and cut crisis losses.

**Who pays us:** (1) term premium, equity premium, and gold/commodity hedging demand, collected
only while each asset trends up; (2) the trend premium from under-reaction and slow-moving
capital (central-bank smoothing in rates, slow institutional rebalancing, commodity hedgers);
(3) "crisis alpha": flight-to-quality flows push Treasuries/gold up during equity sell-offs,
paid by investors forced to de-risk.

## Rule (all numbers fixed now)
- **Assets:** SPY, EFA, IEF, TLT, GLD, DBC; cash = `CASH` (DTB3 T-bills). longhist with
  `extend=True`: proxies VFINX (SPY < 1993-01-29), VGTSX (EFA < 2001-08-27, from 1996-04),
  VFITX (IEF < 2002-07-30, from 1991-10), VUSTX (TLT < 2002-07-30, from 1986-05). **No proxy for
  GLD (starts 2004-11-18) or DBC (2006-02-06).**
- **Trend signal (each asset, month-end):** mean over h ∈ {21, 63, 126, 252} sessions of
  (asset total return over h − CASH return over h) > 0 → on, else off. Needs all four horizons.
- **Equal-risk base weights:** bᵢ = (1/σᵢ) / Σⱼ(1/σⱼ) over the *eligible* assets (signal and vol
  defined), σ = 63-session realized vol of daily returns. Sleeve weight = bᵢ × 1[on]; off
  weight goes to CASH (not redistributed). Gross ≤ 1, long-only.
- **Rebalance:** monthly, decide at the last session's close, fill next open.
- **Blend with B1 (the trial):** handcrafted **risk weights 70% B1 / 30% sleeve**. Capital
  share of B1 aₜ = (0.7/σ_B1) / (0.7/σ_B1 + 0.3/σ_S), where σ are trailing 252-session
  realized vols (≥126 obs) of each sleeve's own simulated (causal, 5 bps) daily returns,
  updated at month-ends. Combined weights SPY/…/CASH are traded on month-ends and on B1's
  own exposure-change days (B1 unchanged: 16%, 20d, cap 1, band 0.10).

**Free parameters (3):** sleeve vol window 63d, risk split 70/30, blend vol window 252d.
Lookbacks 1/3/6/12 months and monthly rebalancing are the literature defaults.

## Berkin–Swedroe checklist
- Persistent: TSMOM positive in every decade since 1880 (HOP).
- Pervasive: equities, bonds, commodities, currencies (MOP).
- Robust: four lookbacks averaged; equal risk, no optimisation.
- Investable: six liquid ETFs, monthly; expected turnover ~2–4×/yr.
- Intuitive: hold what's going up, sit in T-bills otherwise.
- Caveats: long-only drops the short leg that earns much of managed-futures crisis alpha;
  2010s trend returns were weak; the stock–bond correlation flipped positive in 2022.

## Evidence windows and costs
- **PRE_DEV primary:** first month-end on which all six assets have a signal and vol
  (≈ 2007-02-28, set by DBC's history) → 2015-12-31. Covers 2008.
- **PRE_DEV secondary:** 2003-01-31 → 2015-12-31, assets entering as their history allows
  (GLD ≈ 2005-11, DBC ≈ 2007-02). 5 bps only; reported, not a bar.
- **DEV (heavily used, weak evidence):** 2016-01-04 → 2022-12-30, same longhist data.
- Weights computed causally on all history ≤ window end; B1 re-run on identical data/windows.
- Costs: 5 bps (`robustness_predev` / `dev`), 10 and 20 bps (`stress`) for primary PRE_DEV
  and DEV. Both the blend and the standalone sleeve are logged.

## Pass bars (all must hold)
On the **PRE_DEV primary window**, at **5 and 10 bps**:
1. Sharpe(blend) > Sharpe(B1);
2. correlation of daily returns, sleeve vs B1, < 0.5;
3. calendar-2008 return of the blend > B1's 2008 return.
Plus:
4. **Speed limit** (sleeve standalone): (annual turnover × 0.0010)/vol ≤ ⅓ × 0.75 × pre-cost
   Sharpe, pre-cost ≈ net Sharpe at 5 bps + (turnover × 0.0005)/vol.
5. **DEV non-inferiority:** DEV Sharpe(blend) ≥ DEV Sharpe(B1) − 0.10, and DEV
   correlation(sleeve, B1) < 0.5, at 5 bps.

Sharpe uses rf = 0. Reported regardless: max DDs, 2008/2020/2022 and 2020-02-19→03-23 returns.

## No variants
No other risk splits (no 80/20, 60/40), lookbacks, asset lists or vol windows. One run each.
