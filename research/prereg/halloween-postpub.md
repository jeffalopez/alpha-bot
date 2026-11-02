---
schema: 1
id: halloween-postpub
kind: exploration
family: halloween
strategy: alpha_bot.strategies.rq_halloween_postpub:HalloweenPostPub
params: {cash_symbol: CASH}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 2003-01-02, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: INTL, start: 2003-01-01, end: 2022-12-31, bps: [10]}
  - {name: DEV, bps: [10]}
  - {name: DEEPHIST, start: 1928-01-31, end: 1969-12-31, bps: [10]}
comparators: []
bars:
  # (a) US after publication, PRE_DEV 2003-01-02 -> 2015-12-31 at 10 bps
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown}
  - {window: PRE_DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  # (b) seven country ETFs after publication, 2003-2022 at 10 bps, >= 5/7 (bench = each country's buy-and-hold)
  - {window: INTL, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill, min_count: 5}
  - {window: INTL, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown, min_count: 5}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (queue refill 2026-11-01). Bouman-Jacobsen (AER 2002)
  "Sell in May": SPY (or the country ETF) November-April, T-bills May-October; 0 free parameters. Out-of-sample after
  its 2002 publication only. Half the time in cash, so the SPA bar is vol-matched (raw SPA vs SPY fails by
  construction). DEV 2016-2022 and DEEPHIST 1928-1969 are reports.
---
# Pre-registration: HALLOWEEN-POSTPUB, the Halloween indicator after its publication (EXPLORATION)

Registered: 2026-11-02, before any result. Written from the `halloween-postpub` entry of `research/QUEUE.md`
(source: `research/topics/strategy-evidence.md` → *Queue refill 2026-11-01*: Bouman-Jacobsen AER 2002 [B];
Andrade-Chhaochharia-Fuerst FAJ 2013, out of sample in 37 markets [B]; Jacobsen-Zhang JIMF 2021 [B]). Run on the
Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main session's research agent.
**Results seen so far for this idea:** none by us, on any window (the queue entry: "never seen on any window by
us"). The published evidence covers years up to ≈ 2017 in other samples; our test windows start after the 2002
publication.

## 1. Hypothesis
Holding the market November–April and T-bills May–October beats buy-and-hold on excess-of-T-bill Sharpe after the
rule's 2002 publication: in the US 2003-01-02 → 2015-12-31 and in ≥ 5 of 7 developed country ETFs 2003–2022 (USD),
at 10 bps, with a max drawdown no deeper than buy-and-hold's. Expected: excess Sharpe +0.1 to +0.3 (summer
excess returns ≈ 0 in the literature, winter carries the premium), half the equity exposure.

## 2. Causal mechanism: who pays us, and why
- Proposed causes: summer vacations lowering liquidity and risk appetite (Bouman-Jacobsen), seasonal affective
  risk aversion, and fund-flow/tax seasonality. None is a compensated risk factor, so this is an anomaly.
- Who pays: investors who keep equity exposure through May–October and receive a near-zero summer premium.
- Why it might survive publication: it requires holding cash half of every year (tracking error vs the market,
  career risk). What would kill it: arbitrage after 2002 (then excess Sharpe ≤ buy-and-hold here).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | UK since 1694 (Jacobsen-Zhang JIMF 2021) [B]; US 1928–1969 here as a report |
| Pervasive | 36 of 37 markets out of sample (Andrade-Chhaochharia-Fuerst FAJ 2013) [B]; 7 countries here |
| Robust | No parameter; the switch dates are the published ones |
| Investable | Two trades a year; speed limit bar |
| Intuitive | Weak: no risk-based story (§2) |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_halloween_postpub.py`, class `HalloweenPostPub` (SPY + CASH
  `SignalStrategy`): decide at the close of the last session of October → 100% SPY, and of April → 100% CASH
  (DTB3 T-bills); fill at the next open. Every row carries the held state, so a window that opens mid-season holds
  the right side from its first session. Month-ends from the exchange calendar (`library.month_end_decisions`).
- INTL: the runner swaps each country ETF in for SPY (`robustness.SymbolSwap`), cash = US T-bills.
- Free parameters: none.
- Costs: 10 bps gate; 5 and 20 bps stress on PRE_DEV.

## 5. Plateau test
None (no free parameter).

## 6. Primary metric
Excess-of-T-bill Sharpe vs buy-and-hold over the same dates (US PRE_DEV and each INTL country).

## 7. Pass bars (all must hold; decided now)
- PRE_DEV 2003-01-02 → 2015-12-31 @10 bps: `sharpe_tbill` > SPY's; `abs_max_drawdown` ≤ SPY's; family SPA vs SPY
  **vol-matched** p ≤ 0.10 (family `halloween`); Carver speed limit (absolute basis) passes.
- INTL 2003–2022 @10 bps: `sharpe_tbill` > the country's buy-and-hold in ≥ 5/7; `abs_max_drawdown` ≤ buy-and-hold's
  in ≥ 5/7.
- Kill rule: the Sharpe bar fails in ≥ 3/7 countries or in the US window. Not a core change by itself: a PASS would
  justify a later prereg of a summer de-risking modifier for B1/core.

## 8. Data windows
- PRE_DEV 2003-01-02 → 2015-12-31 (gate), INTL 2003-01-01 → 2022-12-31 (gate, `longhist.COUNTRY_ETFS`).
- DEV 2016-01-01 → 2022-12-31 @10 bps (report); DEEPHIST 1928-01-31 → 1969-12-31 @10 bps (report, Ken French daily
  market + T-bills, monthly evaluation). Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration. Never deployable on its own.

## 10. Trial accounting
Expected rows: PRE_DEV 3 (1 robustness_predev + 2 stress) + INTL 7 (robustness_intl) + DEV 1 (exploration) +
DEEPHIST 1 (robustness_deephist) = 12 registry rows, no comparators.
