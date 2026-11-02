---
schema: 1
id: b1-shy-riskoff
kind: exploration
family: riskoff_asset
strategy: alpha_bot.strategies.library:SpyVolTarget
params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: SHY}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, SHY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH}}
bars:
  # PRE_DEV 1993-01-29 -> 2015-12-31 at 10 bps (the gate). DEV is a report (B1 on DEV already seen).
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: PRE_DEV, metric: cagr, op: ">", ref: b1.cagr}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Registered 2026-11-02 from the research/QUEUE.md entry (queue refill 2026-11-01). Implementation-level test of
  B1's risk-off leg: the frozen B1 exposure path, with the de-risked capital in short Treasuries (SHY; VFISX
  before SHY's 2002 inception) instead of T-bills. No new code, 0 free parameters. Non-inferiority/improvement vs
  the b1 comparator (B1 with CASH), not a claim vs SPY, so no SPA bar (the runner still reports the family SPA).
---
# Pre-registration: B1-SHY-RISKOFF, B1 with short Treasuries as the risk-off asset (EXPLORATION)

Registered: 2026-11-02, before any result. Written from the `b1-shy-riskoff` entry of `research/QUEUE.md` (source:
`research/topics/strategy-evidence.md` → *Queue refill 2026-11-01*). Run on the Mac (venue `mac_sandbox`, scrubbed
env, empty HOME) by the main session's research agent ahead of the daily cloud engineer.
**Results seen so far for this idea:** none for B1-with-SHY on any window. B1-with-cash itself has been seen on
PRE_DEV and DEV (rounds 1–4, reruns), so only the *difference* (the cash leg) is untested. DEV is a report, not
evidence; the PRE_DEV gate is the test. A 2026-11-02 plumbing check ran `validate` and confirmed the data loads
(cold caches) without computing any strategy metric.

## 1. Hypothesis
Holding B1's de-risked capital (1 − w, where w = min(1, 16%/σ̂₂₀) banded at 0.10) in short Treasuries (SHY,
≈ 2-year duration) instead of 3-month T-bills raises B1's excess-of-T-bill Sharpe and CAGR over PRE_DEV
1993-01-29 → 2015-12-31 at 10 bps, with no deeper max drawdown. Expected effect: +0.1 to +0.3 pp/yr CAGR (B1
holds on average ≈ 25–35% in the risk-off leg; SHY earned ≈ 0.5–1 pp/yr over bills in 1993–2015).

## 2. Causal mechanism: who pays us, and why
- Term premium: the front of the Treasury curve earns the highest Sharpe per unit of duration (Frazzini-Pedersen,
  JFE 2014, "Betting against beta": Treasury Sharpe falls with maturity) [B]. Short notes also tend to rally when
  equities sell off (flight to quality, Fed cuts), which is exactly when B1 is de-risked.
- Who pays: leverage-constrained investors who prefer long-duration bonds over levered short ones, and borrowers
  paying a term premium. It is a risk premium, not an anomaly, so publication does not remove it.
- What would kill it: rate-hike regimes while B1 is de-risked (1994, 2022: SHY lost ≈ 0.5% and 3.8%). 1994 is
  inside the gate; 2022 is in the DEV report.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Positive short-maturity term premium in most decades (Frazzini-Pedersen 2014) [B] |
| Pervasive | Holds across G7 bond markets in the same paper [B] |
| Robust | No parameter; only the cash vehicle changes |
| Investable | SHY: 0.15% fee, very liquid; trades only when B1 trades (same band); speed limit bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- Strategy: `alpha_bot.strategies.library:SpyVolTarget` (B1, frozen) with `cash_symbol: SHY`. **No new code.**
- Exposure: w = min(1, 0.16 / σ̂₂₀(SPY daily returns, annualised)), evaluated daily, traded only when |Δw| > 0.10;
  weight 1 − w in SHY (VFISX total-return proxy before SHY's 2002-07 inception, `data/longhist.PROXIES`). Decision
  at close t, fill at open t+1 (runner engine).
- Comparator `b1`: the same class with `cash_symbol: CASH` (DTB3 T-bills), logged as rerun rows.

| Parameter | Value | Source |
|---|---|---|
| sigma_target | 0.16 | B1 frozen (round 1; Moreira-Muir 2017 style target) |
| vol_window | 20 | B1 frozen |
| band | 0.10 | B1 frozen |
| cash_symbol | SHY | the hypothesis (not a free parameter) |

- Costs: 10 bps gate; stress 5 and 20 bps on PRE_DEV.

## 5. Plateau test
None: no free parameter (B1's own plateau was run in round 1).

## 6. Primary metric
Excess-of-T-bill Sharpe (`sharpe_tbill`) vs the b1 comparator on PRE_DEV at 10 bps. Secondary: CAGR, max drawdown,
the 1994 and 2008 sub-periods, DEV report (contains the 2022 rate shock).

## 7. Pass bars (all must hold; decided now)
- PRE_DEV @10 bps: `sharpe_tbill` > b1's; `cagr` > b1's; `abs_max_drawdown` ≤ b1's; speed limit (absolute basis)
  passes.
- **SPA:** no bar. This is an improvement/non-inferiority test against the b1 comparator, not a claim to beat SPY;
  B1's family SPA is already in the registry. The runner reports the family SPA anyway.
- Kill rule: any bar fails (CAGR or Sharpe below B1-with-cash, or a deeper drawdown).

## 8. Data windows
- PRE_DEV 1993-01-29 → 2015-12-31 (gate). DEV 2016-01-01 → 2022-12-31 at 10 bps (report).
- Nothing on or after 2023-01-01. No holdout look.

## 9. Track
Exploration. A PASS is a candidate for a forward test of B1-with-SHY (virtual runner) and a confirmation prereg;
it never changes a live slot by itself.

## 10. Trial accounting
Expected rows: main PRE_DEV × 3 costs (1 robustness_predev + 2 stress) + DEV × 1 (exploration) = 4 trial rows, plus
4 comparator rows (kind=rerun) = 8 registry rows.
