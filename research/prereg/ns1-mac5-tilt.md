---
schema: 1
id: ns1-mac5-tilt
kind: exploration
family: index_reversal_tilt
strategy: alpha_bot.strategies.rq_ns1_mac5_tilt:Mac5ReversalTilt
params: {k: 0.18, base: 0.9, w_min: 0.7, w_max: 1.0, vol_window: 60, cash_symbol: CASH}
free_params: [k]
plateau: false
data: {source: longhist, symbols: [SPY, CASH, VIX], extend: true}
benchmark: SPY
costs: {base_bps: 5, stress_bps: [10, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - DEV
  - {name: PRE_DEV, start: 1993-02-01, end: 2015-12-31, bps: [5, 10]}
comparators:
  # trial 2 of the family (its own prereg ns1-mac5-tilt-vix.md logs it as a trial); here only so this run's
  # family SPA already counts both variants. Logged as kind=rerun by the runner.
  - {label: vix, strategy: alpha_bot.strategies.rq_ns1_mac5_tilt:Mac5ReversalTiltVix, params: {k: 0.18, base: 0.9, w_min: 0.7, w_max: 1.0, vol_window: 60, cash_symbol: CASH, vix_window: 252, vix_symbol: VIX}}
bars:
  # DEV 2016-01-04 -> 2022-12-30 (gate)
  - {window: DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEV, bps: 10, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEV, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown}
  - {window: DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
  # PRE_DEV 1993-02-01 -> 2015-12-31 (second regime, also a gate)
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
notes: >
  Registered 2026-11-14 from the research/QUEUE.md entry ns1-mac5-tilt (research/topics/news-shocks.md ->
  Testable hypotheses NS-1). Trial 1 of 2 in family index_reversal_tilt (plain tilt); trial 2 is
  ns1-mac5-tilt-vix.md (VIX-conditioned), registered in the same commit. Average SPY weight ~0.9, so the SPA bar
  is vol-matched and the speed limit uses the absolute basis (raw excess-vs-SPY tests fail by construction from
  the 10% cash drag in a bull market).
---
# Pre-registration: NS1-MAC5-TILT, index 5-day reversal tilt, plain (EXPLORATION)

Registered: 2026-11-14, before any result. Written from the `ns1-mac5-tilt` entry of `research/QUEUE.md`
(source: `research/topics/news-shocks.md` → *Testable hypotheses (ranked)* → NS-1: Baltussen-van Bekkum-Da, JFE
2019 [B]; Nagel, RFS 2012 [B]). Run on the Mac (venue `mac_sandbox`) by the main session's research agent.
Trial 1 of 2; trial 2 (`research/prereg/ns1-mac5-tilt-vix.md`, VIX-conditioned) is registered in the same
commit and run right after this one.

**Results seen so far for this idea:** none of this rule, on any window. Related looks that make DEV less than
clean: R2I-2 (SPY/QQQ overnight after a late-day sell-off) was a DEV near miss whose edge leaned on 2020
(`research/topics/results-intraday.md`); slot7's `r_spy` lab ("buy SPY after a down day", overnight) has paper
data only and was never backtested. So 2016-2022 index behaviour after sell-offs is partly known to us in outline,
and the PRE_DEV regime 1993-2015 is a gate, not a report.

## 1. Hypothesis
A long-only SPY/T-bill overlay that holds w_t = clip(0.9 + k·z_t, 0.7, 1.0) in SPY, where z_t is Baltussen's
contrarian MAC(5) score scaled by 60-day volatility, beats buy-and-hold SPY on excess-of-T-bill Sharpe over DEV
2016-2022 after 5 bps and 10 bps costs, with no deeper max drawdown, and also over 1993-2015. Expected: +0.02 to
+0.10 Sharpe (the topic file's prior: "+0.05–0.15 gross, ≈ 0 net if it trades daily").

## 2. Causal mechanism: who pays us, and why
- Baltussen-van Bekkum-Da (JFE 2019): since ≈ 2000 index returns show negative short-horizon serial dependence,
  which they tie to the growth of index products (ETF/futures arbitrage and hedging flows push the index past fair
  value, then it reverts). Nagel (RFS 2012): short-term reversal is the return to liquidity provision, and it is
  larger when VIX is high.
- Who pays: liquidity demanders who sell the index after losses (de-risking, hedging, margin, vol-target funds)
  and the dealers/arbitrageurs who pass the imbalance through.
- Why it might survive: the flows are mechanical, index-level (no single-name spreads), and the overlay keeps
  ≥ 70% of the equity premium. What would kill it: the reversal not covering the 10% average cash drag and the
  daily turnover; the BLW overnight analogue decayed after 2021; 2008-style tails where losses keep coming.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Baltussen et al. find the sign flip from momentum to reversal around 2000 and persistence after; PRE_DEV 1993-2015 here |
| Pervasive | Across 20 developed equity index futures markets (Baltussen et al.) [B] |
| Robust | One scale parameter k fixed by a convention (§4), not estimated; no plateau sweep (2 trials only, per the queue) |
| Investable | One ETF and T-bills; daily |Δw| mostly < 0.1; speed-limit bar at 10 bps |
| Intuitive | Liquidity provision to index-level flow (§2) |

## 4. Exact spec (frozen)
- Module `src/alpha_bot/strategies/rq_ns1_mac5_tilt.py`, class `Mac5ReversalTilt` (`ns1_mac5_tilt`), SPY + CASH
  (FRED DTB3 T-bill index; stands in for BIL), daily decision at the close t, filled at the next open.
- r_t = SPY total-return close-to-close; s_t = −(4r_t + 3r_{t−1} + 2r_{t−2} + r_{t−3})/10 (the spec's r₋₁ is the
  latest return r_t); σ_t = std of the 60 daily returns ending at t; z_t = s_t/σ_t; w_t = clip(0.9 + k·z_t, 0.7,
  1.0) in SPY, 1 − w_t in CASH. Rows before the 60-session warm-up hold nothing (outside every window here).
- VIX column on the panel is unused by this variant (weight 0); it is loaded so both trials see the same data.

| Parameter | Value | Source |
|---|---|---|
| k | 0.18 | No published value exists for a long-only tilt. Fixed by convention from the spec's band, not from data: under iid returns sd(z) = √30/10 = 0.548, so k = 0.1/0.548 ≈ 0.18 moves w by +0.1 (base → cap) at +1 sd and reaches the 0.7 floor at −2 sd |
| band | base 0.9, [0.7, 1.0] | NS-1 spec (news-shocks.md) |
| vol window | 60 sessions | NS-1 spec (σ₆₀) |

- Costs: 5 bps base, 10 and 20 bps stress (DEV), 5 and 10 bps on PRE_DEV; harness rebalance band 0.002 (default).
- Runner: `PYTHONPATH=src python -m alpha_bot.research.runner run research/prereg/ns1-mac5-tilt.md`.

## 5. Plateau test
None. The queue fixes exactly 2 trials (plain, VIX-conditioned); k is a convention, not a tuned value.

## 6. Primary metric
Excess-of-T-bill Sharpe vs SPY buy-and-hold (total return) over the same dates.

## 7. Pass bars (all must hold; decided now)
- DEV @5 bps and @10 bps: `sharpe_tbill` > SPY's.
- DEV @5 bps: `abs_max_drawdown` ≤ SPY's.
- DEV: family SPA vs SPY, **vol-matched**, p ≤ 0.10 (family `index_reversal_tilt`: this rule + the VIX variant
  as a comparator).
- DEV: Carver speed limit at 10 bps, absolute basis, passes.
- PRE_DEV 1993-02-01 → 2015-12-31 @5 bps: `sharpe_tbill` > SPY's.
- **Idea verdict:** the idea PASSes if at least one of the two preregs (this one, `ns1-mac5-tilt-vix`) passes all
  its bars; both SPA gates count both variants, so picking the better one is already paid for. A PASS is
  exploration-grade only: it justifies a confirmation prereg (e.g. as a modifier of the core's SPY sleeve), not a
  deployment.

## 8. Data windows
- DEV 2016-01-01 → 2022-12-31 (gate; `research.run_dev`, evaluation from the first decision), PRE_DEV
  1993-02-01 → 2015-12-31 (gate; VFINX-spliced history before 1993-01-29 is used only for warm-up). Nothing on or
  after 2023-01-01. No holdout look.

## 9. Track
Exploration. Never deployable on its own.

## 10. Trial accounting
Rows: DEV 3 costs × (main + `vix` comparator) + PRE_DEV 2 × 2 = 10 rows; 5 count as trials (main: 1 exploration,
2 DEV stress, 1 robustness_predev, 1 PRE_DEV stress); the 5 comparator rows are `rerun`. With
`ns1-mac5-tilt-vix` (5 trial rows) the family has 2 trials × 5 window/cost cells = 10 trial rows.

## Relation to other families
- `spy_vol_timing` (exhausted, ~140 rows): different conditioning variable. σ₆₀ only normalizes the signal; the
  exposure is set by the sign of the weighted 5-day return, not by a vol target. After a sell-off B1 cuts
  exposure and this rule raises it, so on short horizons they lean in opposite directions. It is not a vol-timing
  variant, but the two series will be negatively related in shock weeks, so a later combination test would be a
  new prereg.
- R2I-2 / slot7 `r_spy` (overnight "buy after a down day"): the same economic prior at a one-night horizon. This
  rule moves within a 0.7–1.0 band daily (decide at the close, fill at the next open) instead of an all-in
  overnight bet; a FAIL
  here weighs against `r_spy` too.
