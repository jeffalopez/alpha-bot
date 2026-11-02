---
schema: 1
id: mom-qqq
kind: exploration
family: mom_qqq
strategy: alpha_bot.strategies.rq_mom_qqq:QqqVolTarget
params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH, symbol: QQQ}
free_params: [sigma_target, vol_window]
plateau: true
data: {source: longhist, symbols: [QQQ, SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: excess
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH}}
bars:
  # PRE_DEV 1993-01-29 -> 2015-12-31 at 10 bps (the gate: contains the 2000-02 Nasdaq crash). DEV is a report.
  - {window: PRE_DEV, metric: cagr, op: ">", ref: bench.cagr}
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (evidence map 2026-11 §4 item 10). The frozen B1 vol-target
  rule applied to QQQ (^NDX price index before 1999-03, dividends understated: conservative) instead of SPY. 0 new
  parameters; B1's sigma_target and vol_window are listed as free only so the runner logs their ±25% plateau as a
  report and counts them in the family SPA. Return claim vs SPY, so raw SPA and the excess-basis speed limit.
---
# Pre-registration: MOM-QQQ, the frozen B1 vol-target rule on QQQ (EXPLORATION)

Registered: 2026-11-02, before any result. Written from the `mom-qqq` entry of `research/QUEUE.md` (source:
`research/results/evidence_map_2026-11.md` §4 item 10, R8: QQQ +2.1 pp/yr vs SPY over 27.6 years live, DD −83%,
grade C+). Run on the Mac (venue `mac_sandbox`, scrubbed env, empty HOME) by the main session's research agent.
**Results seen so far for this idea:** QQQ's own DEV and live 2016+ returns were seen in the evidence map, so DEV
is a report only and PRE_DEV 1993–2015 is the gate. B1 on QQQ has never been run by us on any window.
Prior (from the queue): probably FAILS, because the 2000–02 drawdown dominates 1993–2015.

## 1. Hypothesis
QQQ exposure w = min(1, 16% / σ̂₂₀(QQQ)), banded at 0.10, the rest in T-bills, beats SPY buy-and-hold on CAGR
and on excess-of-T-bill Sharpe over PRE_DEV 1993-01-29 → 2015-12-31 at 10 bps. Expected: CAGR +0–2 pp/yr, excess
Sharpe ±0.1 vs SPY; the vol dial must cut QQQ's 2000–02 and 2008 drawdowns enough to keep the growth premium.

## 2. Causal mechanism: who pays us, and why
- Growth/tech beta plus a vol-managed exposure: realized volatility predicts near-term volatility but not returns,
  so scaling down in high-vol regimes raises Sharpe (Moreira-Muir, JF 2017) [B]. QQQ's high vol means the dial
  holds it at ≈ 60–70% on average.
- Who pays: investors who hold full exposure through high-vol regimes. The QQQ tilt itself is not a premium (no
  evidence that large-cap growth beats the market ex-ante; 2000–02 says the opposite).
- What would kill it: the 2000–02 crash (−83% for QQQ) unfolding at moderate vol, so the dial stays invested.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Vol-managed portfolios across 1926–2015 (Moreira-Muir 2017) [B]; QQQ premium: none (C+, one 27-year sample) |
| Pervasive | Vol management works across factors and markets (Moreira-Muir) [B] |
| Robust | Plateau on sigma_target and vol_window (±25%) reported |
| Investable | QQQ: 0.20% fee, very liquid; daily band 0.10; speed limit bar |
| Intuitive | §2 (the vol dial yes; the QQQ tilt is a bet, not a premium) |

## 4. Exact spec (frozen)
- New module `src/alpha_bot/strategies/rq_mom_qqq.py`, class `QqqVolTarget` (a `library._SpyTiming` subclass):
  B1 with the volatility estimate and the exposure both on `symbol` = QQQ; weight 1 − w in CASH (DTB3).
  Evaluated daily, traded only when |Δw| > 0.10. Decision at close t, fill at open t+1.
- Comparator `b1`: B1 on SPY (`library:SpyVolTarget`, CASH), rerun rows.

| Parameter | Value | Source |
|---|---|---|
| sigma_target | 0.16 | B1 frozen (round 1) |
| vol_window | 20 | B1 frozen (round 1) |
| band | 0.10 | B1 frozen |

- Costs: 10 bps gate; 5 and 20 bps stress on PRE_DEV.

## 5. Plateau test (±25%)
sigma_target 0.12 / 0.20 and vol_window 15 / 25 on PRE_DEV, logged as plateau trials. A report (the
runner's plateau bar applies to PSR bars only, which this test does not use); the write-up says "not robust" if a
neighbour fails the CAGR or Sharpe bar.

## 6. Primary metric
CAGR and excess-of-T-bill Sharpe vs SPY buy-and-hold, PRE_DEV at 10 bps. Secondary: max DD (2000–02, 2008), DEV.

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: `cagr` > SPY's; `sharpe_tbill` > SPY's; family SPA vs SPY (raw, family `mom_qqq` incl. the
  plateau neighbours) p ≤ 0.10; Carver speed limit (excess basis) passes.
- Kill rule: any bar fails.

## 8. Data windows
- PRE_DEV 1993-01-29 → 2015-12-31 (gate), DEV 2016-01-01 → 2022-12-31 at 10 bps (report). longhist, `extend=true`
  (QQQ = ^NDX before 1999-03). Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration. A PASS is a candidate for a confirmation prereg / forward test only.

## 10. Trial accounting
Main: PRE_DEV 3 costs (1 robustness_predev + 2 stress) + DEV 1 = 4 rows; plateau 4 neighbours × 3 PRE_DEV costs =
12 rows (the runner runs them at every cost of the primary window; the bars read the 10 bps rows); comparator
`b1`: 4 rerun rows. 16 trial rows + 4 reruns = 20 registry rows.
