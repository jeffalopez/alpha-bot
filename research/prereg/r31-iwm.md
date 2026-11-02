---
schema: 1
id: r31-iwm
kind: exploration
family: r3_spy_carver
strategy: alpha_bot.strategies.rq_r31_iwm:R31Iwm
params: {sigma_target: 0.16, vol_window: 20, trend_weight: 0.5, band: 0.1, cash_symbol: CASH, fdm: 1.131574531594665, fdm_end: "1993-01-29", symbol: IWM}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, IWM, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: iwm, strategy: alpha_bot.strategies.rq_r31_iwm:SymbolBuyHold, params: {symbol: IWM}}
bars:
  # PRE_DEV 1993-01-29 -> 2015-12-31 at 10 bps (the gate). DEV is a report.
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: iwm.sharpe_tbill}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: iwm.abs_max_drawdown, times: 0.7}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (queue refill 2026-11-01). Pervasiveness check of the core's
  R3-1 trend-exit sleeve: the frozen R3-1 rule run on IWM (NAESX before 2000-05) instead of SPY, vs IWM
  buy-and-hold (comparator `iwm`; the runner's benchmark is SPY only and is reported). 0 free parameters.
  Robustness gate of an already-registered rule vs a non-SPY comparator, so no SPA bar.
---
# Pre-registration: R31-IWM, the frozen R3-1 rule on small caps (EXPLORATION / robustness)

Registered: 2026-11-02, before any result. Written from the `r31-iwm` entry of `research/QUEUE.md` (source:
`research/topics/strategy-evidence.md` → *Queue refill 2026-11-01*: TSMOM pervasive across indices,
Moskowitz-Ooi-Pedersen 2012 / Georgopoulou-Wang 2017 [B]). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty
HOME) by the main session's research agent.
**Results seen so far for this idea:** R3-1 on SPY (PRE_DEV, DEV, deep history, reruns) and, from today's
`r31-oos` run, R3-1 on 7 country ETFs and US 1928–1960. R3-1 on IWM has never been run on any window. IWM
buy-and-hold over these windows is public knowledge but was not computed for this test.

## 1. Hypothesis
The frozen R3-1 rule (exposure = min(1, 16%/σ̂₂₀ × max(F,0)/10), Carver EWMAC + carry-free forecast, FDM 1.1316,
band 0.10, rest in T-bills) applied to IWM beats IWM buy-and-hold on excess-of-T-bill Sharpe with ≤ 0.7× its max
drawdown over PRE_DEV 1993-01-29 → 2015-12-31 at 10 bps. Expected: excess Sharpe +0.1 to +0.2, max DD about half.

## 2. Causal mechanism: who pays us, and why
- Time-series momentum and volatility clustering in equity indices (MOP 2012; Moreira-Muir 2017) [B]; small caps
  have higher vol and deeper bears (2000–02 was milder for them, 2008 deeper), so the risk-managed version should
  help at least as much as on SPY.
- Who pays: holders who ride slow bear markets fully invested; the cost is whipsaw in V-shaped recoveries.
- What would kill it: choppy small-cap markets (1998, 2011, 2015) where the forecast flips often.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | TSMOM in every decade since 1880 (Hurst-Ooi-Pedersen 2017) [B] |
| Pervasive | Equity indices across markets (Georgopoulou-Wang RoF 2017) [B]; this test (US small caps) |
| Robust | No parameter estimated; R3-1's own plateau passed in round 3 |
| Investable | IWM: very liquid; daily band 0.10; speed limit bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_r31_iwm.py`: `R31Iwm` = `robustness.SymbolSwap(round3.SpyCarver(R3-1
  frozen params), "IWM")`; comparator `SymbolBuyHold(symbol=IWM)`: 100% IWM from its first priced session, never
  rebalanced (rerun rows). Decision at close t, fill at open t+1.
- Free parameters: none (R3-1's frozen values, FDM estimated on VFINX before 1993-01-29 and kept unchanged).
- Costs: 10 bps gate; 5 and 20 bps stress on PRE_DEV.

## 5. Plateau test
None (no free parameter).

## 6. Primary metric
Excess-of-T-bill Sharpe vs IWM buy-and-hold, PRE_DEV @10 bps. Secondary: max DD, CAGR, vs SPY (reported).

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: `sharpe_tbill` > IWM buy-and-hold's; `abs_max_drawdown` ≤ 0.7× IWM buy-and-hold's; Carver speed
  limit (absolute basis) passes.
- **SPA:** no bar. A robustness gate of an already-registered rule against a non-SPY comparator (the runner's SPA
  is vs SPY); R3-1's family SPA (`r3_spy_carver`) stands and is reported.
- Kill rule: the Sharpe or the drawdown bar fails.

## 8. Data windows
- PRE_DEV 1993-01-29 → 2015-12-31 (gate), DEV 2016-01-01 → 2022-12-31 @10 bps (report). longhist, `extend=true`.
  Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration (robustness). Never deployable on its own.

## 10. Trial accounting
Main: PRE_DEV 3 (1 robustness_predev + 2 stress) + DEV 1 = 4 trial rows; comparator `iwm`: 4 rerun rows = 8
registry rows.
