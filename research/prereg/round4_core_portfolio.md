# Pre-registration: R4-1 `core_portfolio` (CONFIRMATION track)

Registered: 2026-10-31, before any run of this portfolio. **Results seen so far for this idea:**
no run of the combined three-sleeve portfolio, on any window. What *has* been seen (RESEARCH.md →
Round 3, B1 gate): every sleeve on its own on PRE_DEV (1993–2015 and 2007-02 → 2015) and DEV,
and the pairwise daily correlations (B1–R3-1 0.90 PRE_DEV / 0.94 DEV; B1–trend sleeve 0.17
primary / 0.30 DEV), and the 70/30-risk B1+sleeve blend. So the outcome is partly predictable
from known sleeve statistics: the budgets below were chosen knowing them. That's disclosed, and
it's why the bars are set against the *best* sleeve, not just against B1. DEV cannot count as
evidence (all three sleeves were seen on DEV); it's a non-inferiority check only.

## 1. Hypothesis
For US-listed ETFs, long-only, no leverage: combining B1 (`spy_voltarget`), R3-1 (`spy_carver`)
and the R3-2 ETF trend sleeve (`etf_trend_sleeve`) with fixed handcrafted budgets through the
existing allocator gives a higher Sharpe than **each sleeve alone** on the 2007-02 → 2015-12
window at 5 and 10 bps (expected effect: Sharpe ≈ +0.05–0.15 over the best sleeve, i.e.
≈ 0.85–0.95 vs the sleeve's 0.82), with a max drawdown no worse than B1's.

## 2. Causal mechanism: who pays us, and why
- Nothing new is harvested: the premia are those of the sleeves (equity risk premium sized by
  vol; equity trend / "get out of slow bears"; multi-asset time-series trend: term premium,
  gold/commodity hedging demand, crisis flight-to-quality flows). The claim is purely
  **diversification**: the trend sleeve is nearly uncorrelated with the equity-timing bucket, so
  a fixed mix should beat its parts on Sharpe (the only free lunch).
- Who is on the other side: as in the R3-1/R3-2 registrations (under-reacting investors,
  slow-moving institutional capital, forced de-riskers in crises).
- What would make it disappear: the stock–bond correlation turning persistently positive
  (2022-style), which makes the trend sleeve less diversifying; trend-premium decay.
- No conditioning on outcomes: budgets are fixed before the run; the allocator only uses
  trailing sleeve volatilities.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Each sleeve passed its own pre-2016 bar (RESEARCH.md → B1 gate, Round 3); TSMOM positive across a century (Hurst-Ooi-Pedersen 2017) |
| Pervasive | Trend sleeve spans equities, Treasuries, gold, commodities (Moskowitz-Ooi-Pedersen 2012) |
| Robust | No parameter is estimated; budgets are round numbers; half the weight comes from inverse-vol, which doesn't depend on the budgets |
| Investable | Six liquid ETFs + T-bills; quarterly sleeve rebalance; speed limit below |
| Intuitive | Mixing a low-correlation sleeve into an equity-timing sleeve |

## 4. Exact spec (frozen)
- **Sleeves (each unchanged, frozen params):**
  - `b1`: `SpyVolTarget(cash_symbol="CASH")`: σ* 16%, 20-day vol, cap 1, band 0.10.
  - `carver`: `SpyCarver(fdm=<R3-1 FDM>, cash_symbol="CASH")`: FDM estimated once on VFINX before
    1993-01-29 exactly as in R3-1 (≈ 1.13), trend weight 0.5, band 0.10.
  - `trend`: `EtfTrendSleeve(cash_symbol="CASH")`: SPY, EFA, IEF, TLT, GLD, DBC; 1/3/6/12-month
    trend vs cash; inverse 63-day vol base weights; monthly.
- **Allocator** (`portfolio/allocator.py`, no code change): `method="blend"` with `blend=0.5`
  (½ fixed budgets + ½ inverse-vol from the Ledoit-Wolf-shrunk covariance of the sleeves' trailing
  252 daily simulated returns, ≥ 63 rows, else fixed); target evaluated at the last session of
  each calendar quarter; adopted only if some sleeve's drifted fraction is > 5% from the new
  target; fractions drift in between. **No portfolio vol overlay** (`vol_target=None`). Caps:
  long-only, per-symbol ≤ 1, gross ≤ 1. Sleeve returns for the allocator are each sleeve's own
  causal vector-engine simulation at 5 bps (in every cost run, so the spec is identical).
- **Fixed budgets: B1 40% / R3-1 20% / trend sleeve 40%.** Reasoning, decided now:
  - B1 and R3-1 are ρ ≈ 0.9 versions of the same trade (equity timing), so they share one
    **equity-timing bucket of 60%**; splitting it would otherwise double-count one bet.
  - Inside the bucket B1 gets 2:1 over R3-1: B1 is the incumbent with the pre-committed holdout
    look and the paper slot; R3-1 adds the slow-bear exit (its PRE_DEV edge is 2000–02/2008) but
    tied B1 on DEV and lagged in the 2020 V-recovery. 2:1 keeps a meaningful trend-exit share
    without letting the less-proven variant dominate.
  - **Trend sleeve 40%**: it's the only diversifier (ρ ≈ 0.2). Carver's handcrafting for two
    weakly correlated groups points to ≈ 50/50; 40% shades toward the equity bucket because the
    sleeve's PRE_DEV window was a secular bond bull market (IEF/TLT carried it) and its 2022
    behavior rests on one episode.
  - The fixed budgets are capital fractions in the allocator's sense. The inverse-vol half pushes
    capital toward the low-vol trend sleeve (≈ 5–6% vol vs 11–14% for the equity sleeves), so the
    expected average capital split is roughly 30/22/48 and the risk split closer to 45/25/30.
    This is a consequence of the frozen config, not a separate choice.
- **Free parameters: 2** (the budget vector, the blend weight 0.5). The allocator's 252-day
  window, quarterly schedule and 5% band are its existing defaults (RESEARCH.md → professional
  quant funds), not tuned here. No plateau test: the budgets are a structural choice and the idea
  is registered as a single spec (§5).
- Decision at close t, fill at open t+1 (vector engine), band 0.002 for the combined weights.
- Costs: 5 bps base; 10 and 20 bps stress.
- Code: `strategies/round4.py::core_portfolio()` (a `PortfolioStrategy`, not a registered
  class); runner `scripts/round4_trials.py --log` (one run).

## 5. Plateau test
Not run. The spec has no tunable signal parameter; the budget vector is a judgment call made
above, and a grid of budgets would be exactly the selection this registration avoids. **No
variants** (no 50/50/0, 33/33/33, other blend weights, or an overlay version).

## 6. Primary metric
Sharpe (rf = 0, house convention) of the portfolio vs each sleeve alone, same window, data,
costs. Secondary: max drawdown, CAGR, vol, turnover, 2008 return, PSR of excess vs SPY.
SPY buy-and-hold over the same dates is reported next to everything.

## 7. Pass bars (all must hold; decided now)
On the **PRE_DEV primary window**, at **5 bps and at 10 bps**:
1. Sharpe(core) > Sharpe(B1), Sharpe(core) > Sharpe(R3-1), and Sharpe(core) > Sharpe(trend sleeve),
   each sleeve run alone on identical data, window and costs.
2. Max drawdown(core) ≤ max drawdown(B1) in magnitude.

Plus:
3. **Carver speed limit** at 10 bps (`validation.speed_limit_from_returns`, `basis="absolute"`: this is
   a risk-reduction portfolio, not an excess-return claim), on the 5-bps primary run.
4. **DEV non-inferiority** (5 bps): Sharpe(core) ≥ Sharpe(B1) − 0.10.

Reported, **not** bars (the 9-year window is too short for them to have power, and the idea is a
Sharpe/drawdown claim, not excess return over SPY): Hansen SPA vs SPY on excess returns (family =
this portfolio; and the round-3/4 ETF family: core, B1, R3-1, trend sleeve, R3-2 blend, C2), DSR
with N = full registry, Harvey-Liu haircut, PSR of excess.

## 8. Data windows
- **PRE_DEV primary:** 2007-02-28 (the first month-end on which all six trend assets have a
  signal and vol; same start as R3-2) → 2015-12-31. All three sleeves live.
- **PRE_DEV secondary:** 2003-01-31 → 2015-12-31, 5 bps, reported only (trend assets enter as
  their history allows: GLD ≈ 2005-11, DBC ≈ 2007-02).
- Data: `longhist` (Yahoo + FRED DTB3) with `extend=True` proxies, cash = `CASH`. Weights are
  computed causally on all history ≤ the window end (proxy history is warm-up); evaluation
  starts at the window's first session with a forced initial decision.
- **DEV:** 2016-01-04 → 2022-12-30, same longhist data, non-inferiority only (bar 4).
- **Holdout:** 2023-01-01 → today, once, via `backtest/holdout.py` only, after B1's own look and only
  if every bar above holds. Pre-committed rule: holdout Sharpe(core) ≥ holdout Sharpe(B1) − 0.10 and
  max DD ≤ B1's. Look number: whatever the holdout log says at the time (≥ 2, after B1).

## 9. Track
Confirmation. Passing PRE_DEV → holdout look → ≥ 3 months of paper incubation before capital.

## 10. Trial accounting
Registry rows for this registration: core at primary 5 (`robustness_predev`), 10 and 20
(`stress`), secondary 5 (`robustness_predev`), DEV 5 (`dev`) and DEV 10 (`stress`) = 6 trials.
Comparators on identical data: R3-1 on the primary window at 5 (`robustness_predev`) and 10
(`stress`) are new rows (2 trials); B1 and the trend sleeve on the primary window at 5/10, the R3-2
blend at primary 5, and B1/R3-1/sleeve on DEV at 5 repeat round-3 specs and are logged as
`rerun` (not trials) so their return series are saved for SPA. Crash rehearsals
(`backtest/stress.py`) are not trials and are not logged.
