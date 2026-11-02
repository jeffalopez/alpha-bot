---
schema: 1
id: r31-oos
kind: exploration
family: r3_spy_carver
strategy: alpha_bot.strategies.round3:SpyCarver
params: {sigma_target: 0.16, vol_window: 20, trend_weight: 0.5, band: 0.1, cash_symbol: CASH, fdm: 1.131574531594665, fdm_end: "1993-01-29"}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: INTL, start: 2000-01-01, end: 2022-12-31, bps: [10, 20]}
  - {name: DEEPHIST, start: 1928-01-31, end: 1960-12-31, bps: [10]}
comparators: []
bars:
  # (a) seven iShares country ETFs, USD, US T-bills as cash, 2000-2022 at 10 bps (SymbolSwap of the frozen rule)
  - {window: INTL, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill, min_count: 5}
  - {window: INTL, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown, times: 0.7, min_count: 5}
  - {window: INTL, metric: speed_limit_pass, op: "==", value: 1, min_count: 7}
  # (b) Ken French daily US market 1928-1960 (Depression, 1937-38, WWII), monthly evaluation, at 10 bps
  - {window: DEEPHIST, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEEPHIST, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown, times: 0.7}
notes: >
  Registered 2026-11-02 from the 2026-11-01 draft (queue refill, main session). Robustness gate of the frozen R3-1 rule (20% of the R4-1 core) on
  two windows never evaluated for R3-1 on its own: seven country ETFs 2000-2022 and the US 1928-1960. No new code,
  no free parameter. The runner computes no SPA for INTL/DEEPHIST (one series per country / monthly data); R3-1's
  family SPA is already in the registry from rounds 3-4. kind exploration, so every row is robustness_intl /
  robustness_deephist / stress.
---
# Pre-registration: R31-OOS, R3-1 `spy_carver` on unseen markets and years (EXPLORATION / robustness gate)

**Status: registered 2026-11-02** (copied unchanged from `draft_20261101_r31-oos.md`; only these status lines changed; strategy, params, windows, data and bars are the draft's). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main session's research agent ahead of the daily cloud engineer.

Registered: 2026-11-02, before any result. **Results seen so far for this idea:**
- R3-1 alone: US PRE_DEV 1993–2015 and DEV (rounds 3–4, reruns), US deep history 1970–1992 (R4-1 gates report:
  excess Sharpe 0.24 vs market 0.28, 1973–74 −15.3% vs −46.5%), US 1980–2022 stress rehearsal.
- R3-1 *inside* the core: the R4-1 G-international gate ran the core with each country ETF swapped into the B1 and
  R3-1 sleeves (core 7/7), and R8-BEAR measured the core's drawdowns in 9 countries 2000–2015 and the US from 1961.
  So the countries and years below are not fully independent of what we saw, but **R3-1's own Sharpe and drawdown
  in the 7 countries 2000–2022 and in the US 1928–1960 have never been computed or looked at.**
- B1 alone on the same 7 countries: 3/7 beat buy-and-hold (median DD −41%), which is why the bar below is ≥ 5/7.

## 1. Hypothesis
The frozen R3-1 rule (SPY exposure = min(1, 16%/σ̂₂₀ × max(F,0)/10), Carver EWMAC trend + carry-free forecast, FDM
1.1316, band 0.10, rest in T-bills) applied unchanged to each of 7 developed country ETFs (USD, 2000–2022) beats that
country's buy-and-hold on excess-of-T-bill Sharpe in ≥ 5/7 countries with ≤ 0.7× its max drawdown, and does the same
on the US market 1928–1960. Expected effect: excess Sharpe +0.1 to +0.3 over buy-and-hold, max DD about half.

## 2. Causal mechanism: who pays us, and why
- Time-series momentum in equity indices: slow diffusion of information and under-reaction, then over-reaction
  (Moskowitz-Ooi-Pedersen 2012), plus de-risking flows that make bear markets persistent. The vol scaling lowers
  exposure when risk is high (risk managed, not return predicted).
- Who pays: investors who keep full equity exposure through slow bears (balanced funds rebalancing into falling
  markets, forced sellers late in the bear). Trend followers lose in V-shaped reversals (whipsaw), and that is the
  premium for the crash protection.
- Why it should survive: 1928–1960 predates the publication of every trend paper; 2000–2022 is mostly after the
  original Faber/MOP evidence but in other markets. What would kill it: V-shaped bears (1987, 2020) dominating, or
  persistent choppy markets (Japan 2000s) where the forecast flips often.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | TSMOM positive in every decade since 1880 (Hurst-Ooi-Pedersen, JPM 2017) [B, in repo]; R3-1 US PRE_DEV pass (round 3) |
| Pervasive | TSMOM across 58 futures incl. equity indices (Moskowitz-Ooi-Pedersen, JFE 2012) [B]; equity and commodity indices 1969–2015 incl. developed and emerging markets (Georgopoulou-Wang, Review of Finance 21(4) 2017, abstract read) [B] |
| Robust | No parameter estimated here; R3-1's ±25% neighbors passed inside the core's G-plateau |
| Investable | Daily evaluation, 10% band; R3-1 turnover ≈ 3.5×/yr; speed limit bar below |
| Intuitive | §2 |

Against: Huang et al. (JFE 2020) find single-asset time-series predictability weak [B]; our own deep-history check
1970–92 had R3-1 *below* the market on excess Sharpe (0.24 vs 0.28). Prior: probably passes the drawdown bars,
coin-flip on the Sharpe bars.

## 4. Exact spec (frozen)
- Strategy: `alpha_bot.strategies.round3:SpyCarver` with R3-1's frozen params (front-matter), **no new code**. The
  runner wraps it in `SymbolSwap` for each INTL country (country ETF in place of SPY; cash = US T-bills, DTB3) and
  runs it on the Ken French daily market for DEEPHIST (monthly evaluation, as `rerun-r6-1-crash-only` did).
- Decision at close t, fill at open t+1 (INTL); DEEPHIST uses `backtest.stress.run_strategy` on French daily data.
- Free parameters: none (R3-1's frozen values: σ* 16%, 20-day vol, trend weight 0.5, FDM 1.1316 estimated on VFINX
  before 1993-01-29, band 0.10).
- Costs: 10 bps base (gate), 20 bps stress on INTL.

## 5. Plateau test
None (no free parameter). R3-1's neighbours were already run inside the core's G-plateau.

## 6. Primary metric
Excess-of-T-bill Sharpe vs each market's buy-and-hold over the same dates (`sharpe_tbill` vs `bench.sharpe_tbill`).
Secondary: max drawdown, CAGR, the 1929–32 and 1937–38 drawdowns, per-country table.

## 7. Pass bars (all must hold; decided now)
- INTL @10 bps: excess Sharpe > buy-and-hold in ≥ 5/7; max DD ≤ 0.7× buy-and-hold in ≥ 5/7; speed limit (absolute
  basis) passes in 7/7.
- DEEPHIST 1928–1960 @10 bps: excess Sharpe > market's; max DD ≤ 0.7× market's.
- **SPA:** not computable by the runner on INTL/DEEPHIST (`runner.gates`: one series per country / monthly data).
  This is a robustness gate of an already-registered rule, not a new candidate, so no SPA bar; R3-1's family SPA
  (rounds 3–4: p = 1.00 raw, vol-matched family p ≈ 0.04) stands. DSR is reported, not a bar.

A PASS upgrades nothing by itself: it says R3-1's crash protection travels (supporting the core's 20% R3-1 budget).
A FAIL on the Sharpe bars with a PASS on drawdowns is the "risk reducer only" reading, the same as B1's.

## 8. Data windows
- INTL 2000-01-01 → 2022-12-31 (`longhist.COUNTRY_ETFS`: EWJ, EWG, EWU, EWC, EWA, EWL, EWQ; Yahoo, USD).
- DEEPHIST 1928-01-31 → 1960-12-31 (Ken French daily market + DTB3/French RF; 1926-07 → 1927 is warm-up for the
  256-day EWMAC). Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration (robustness). Never deployable on its own.

## 10. Trial accounting
Expected rows: INTL 7 countries × 2 costs = 14 (7 robustness_intl + 7 stress) + DEEPHIST 1 = 15 rows.
Estimated Actions cost: setup 3 + runner ≈ 4 (7 Yahoo downloads + French daily) + publish 1 ≈ 8 minutes.
