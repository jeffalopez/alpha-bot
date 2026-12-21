---
schema: 1
id: b1-downside-vol
kind: exploration
family: b1_downside_vol
strategy: alpha_bot.strategies.rq_b1_downside_vol:SpyDownsideVolTarget
params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH, semi_scale: 2.0, min_neg: 3, extra_lag: 0}
free_params: [vol_window]
plateau: true
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 5, stress_bps: [10], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - DEV
  - PRE_DEV
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH}}
bars:
  # "Better than B1" (decided 2026-12-20, before any run). Every bar at the 5 bps base cost; PASS needs all nine.
  - {window: DEV, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: DEV, metric: cagr, op: ">", ref: b1.cagr}
  - {window: DEV, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown}
  - {window: DEV, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: PRE_DEV, metric: cagr, op: ">", ref: b1.cagr}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  Registered 2026-12-20 by a main-session research round (not from research/QUEUE.md). One change to B1
  (slot1 spy_voltarget): the volatility estimator in the denominator, total -> downside (Wang & Yan, JBF 2021,
  full text read 2026-12-20). Target, cap, band, daily evaluation, cash leg, engine and costs are B1's. Improvement
  test against the b1 comparator, not a claim to beat SPY: no SPA bar (the family SPA vs SPY is reported and is
  required before any claim vs SPY). The companion prereg b1-downside-vol-lag1.md is a look-ahead diagnostic.
---
# Pre-registration: B1-DOWNSIDE-VOL `spy_downvol_target` (EXPLORATION track)

Registered: 2026-12-20, before any result. **Results seen so far for this idea:** none. No downside-volatility
estimator has been run on any window (`research/trials.csv` has no such row; checked 2026-12-20). B1 itself
(`spy_voltarget`, total 20-day vol) has been seen on DEV and PRE_DEV many times (94 registry rows; e.g. DEV @10 bps
excess-of-T-bill Sharpe 0.662, CAGR 9.47%, max DD −19.6% vs SPY 11.59%, −33.7%; PRE_DEV @10 bps 0.424, 7.83%,
−45.3%), so both windows are *seen for B1* and only the **difference** between the two estimators is untested. The
candidate's code is unit-tested on synthetic panels only; it has never been run on market data.

## 1. Hypothesis
Replacing B1's trailing 20-day **total** volatility by the trailing 20-day **downside** volatility (Wang & Yan
2021, eq. 3: only negative daily returns), with the same 16% target, cap 1, 0.10 band and T-bill cash leg, gives a
higher excess-of-T-bill Sharpe and CAGR than B1 with a max drawdown no deeper than B1's (and no deeper than SPY's),
on DEV 2016–2022 **and** on PRE_DEV 1993–2015, at 5 bps. Expected size if real: ΔSharpe ≤ +0.05 (the paper's
market-factor gain with unlimited leverage is +0.05 in sample, +0.02 in real time), so probably undetectable.

**What I expect (written before the run):** no reliable difference; the most likely verdict is FAIL. Under "the two
books are the same plus noise" the nine bars pass together about 10–15% of the time (Sharpe, CAGR and drawdown each
near a coin flip, correlated, on two windows). DEV holds only two sharp drawdowns (2020-Q1, 2022) and the two
books' daily returns should correlate ≈ 0.95–0.98, so the standard error of the Sharpe difference is about
√(2(1−ρ)/T) ≈ 0.08–0.12 on DEV (7 years) and 0.04–0.07 on PRE_DEV (23 years): a true +0.03–0.05 has roughly
15–25% power on DEV. A PASS would therefore be at most grade B (exploration) and C if the margins sit inside those
standard errors. The project's gate-power study (RESEARCH.md conclusion 25: ≈ 27% power for a +1 pp/yr edge on
DEV) was not re-run; it models a candidate vs SPY, not a paired comparison of two near-identical books.

## 2. Causal mechanism: who pays us, and why
- Volatility clusters, so scaling down after high volatility lowers risk (volatility timing). Wang & Yan's
  decomposition says the *extra* gain of downside over total volatility is **return timing**: high downside
  volatility is followed by lower returns, while volatility coming from up days is not, so a total-vol rule
  de-risks needlessly after strong rallies (their Table 5, MKT: return timing −0.09%/yr total vs +0.79%/yr downside).
- Who is on the other side: investors who de-risk on any volatility (risk-parity and vol-control funds use total
  volatility) sell after sharp rallies as well as after sell-offs; we would hold through upside volatility.
- Why it may not survive here: B1 is long-only and capped at 1, so the leverage side of the published effect is
  gone; the estimator uses about half the observations, so it is noisier and (in the paper) trades about twice as
  much for the market (|Δw| 0.69 vs 0.36 per month), and its after-cost edge over total vol vanishes at 25–50 bps.
- No conditioning on post-outcome variables: row t uses returns ≤ t only.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Wang & Yan 2021, MKT 1926-08 → 2018-12: spanning alpha 4.83%/yr (t 4.10) downside vs 3.34% (t 3.39) total; direct Sharpe 0.59 vs 0.54 (difference p 0.09). In sample, full-sample scaling constant, unlimited leverage [B] |
| Pervasive | 8 of 9 equity factors and 80 of 94 anomalies have a higher Sharpe with downside than with total vol (same paper) [B]; no independent replication for the market found |
| Robust | Real-time (Cederburg et al. design, leverage ≤ 5): MKT 0.51 vs 0.48 total vs 0.46 unmanaged; downside − total = +0.02, p 0.65 (not significant) [B−]. Plateau §5 |
| Investable | SPY + T-bills, same band as B1; turnover expected higher than B1's; speed-limit bar at 10 bps |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- Universe: SPY and T-bills (`CASH`, DTB3), `longhist` panel (VFINX total return before SPY's 1993 inception).
- Downside volatility at the close of day t, from simple daily close-to-close returns r ≤ t:
  `σ̂⁻_t = sqrt(252 × semi_scale × (1/W) × Σ_{j=t−W+1..t} r_j² · 1[r_j < 0])`, W = `vol_window` = 20. Not demeaned
  (the paper's eq. 3). If fewer than `min_neg` = 3 of the W returns are negative, the window is 2W days (the
  paper's rule: fewer than three negative days → use two months), still divided by its own length. NaN until the
  window in use is full. If that window holds no negative return at all, σ̂⁻ = 0 and the exposure is the cap.
- `semi_scale` = 2: for a symmetric zero-mean return distribution E[r²·1(r<0)] = σ²/2, so the factor 2 puts σ̂⁻ on
  the same scale as total volatility and the 16% target means what it means in B1. It is the cap-and-no-leverage
  analogue of the paper's constant c̃* (which equalises the unconditional volatility of the two managed series) and
  it is fixed a priori, not estimated. Without it the rule would simply run a ≈ 41% higher target (22.6%), which
  is a different question (B1's target plateau is already in the registry). **Not run and not a variant.**
- Exposure: `w_t = min(1, 0.16 / σ̂⁻_t)`, evaluated daily, traded only when |w − held| > 0.10
  (`library.banded_exposure`, B1's function), 1 − w in `CASH`. Decision at close t, fill at open t+1 (runner
  engine). `extra_lag` = 0 (a diagnostic knob: the raw exposure delayed by that many sessions; 1 only in the
  companion look-ahead diagnostic).
- Comparator `b1`: `library:SpyVolTarget`, frozen B1 params with `cash_symbol: CASH` (logged as rerun rows).

| Parameter | Value | Source |
|---|---|---|
| vol_window (free) | 20 | B1 frozen; ≈ the paper's one month of daily returns |
| sigma_target | 0.16 | B1 frozen (not free) |
| band | 0.10 | B1 frozen (not free) |
| semi_scale | 2.0 | symmetry identity above (not free) |
| min_neg | 3 | Wang & Yan 2021 §2.2 (not free) |

- Costs: 5 bps base; stress 10 bps (also the speed-limit gate cost). Both windows.
- Code: `src/alpha_bot/strategies/rq_b1_downside_vol.py::SpyDownsideVolTarget`;
  `python -m alpha_bot.research.runner run research/prereg/b1-downside-vol.md`.

## 5. Plateau test (the two pre-declared robustness variants)
`vol_window` at ×0.75 and ×1.25 = **15 and 25 days**, DEV only, logged as trials by the runner. Rule (read by hand
from the results table; the runner's automatic plateau check needs a PSR bar and there is none): **both
neighbours must also have `sharpe_tbill` > B1's (B1 at its own 20 days) and a max drawdown no deeper than SPY's on
DEV at 5 bps.** If either fails, the verdict is FAIL (a spike), whatever the nine bars say. No other variant is run.

## 6. Primary metric
Excess-of-T-bill Sharpe (`sharpe_tbill`) of the candidate minus B1's, DEV at 5 bps. Secondary: CAGR, max drawdown
(vs B1 and vs SPY), turnover, the speed limit, PRE_DEV, the 10 bps rows, the family SPA vs SPY (raw and
vol-matched), per-window numbers next to buy-and-hold SPY. Every Sharpe is reported at rf = 0 and net of T-bills.

## 7. Pass bars (all must hold; decided now)
"Better than B1" means, at 5 bps, on **both** DEV and PRE_DEV: `sharpe_tbill` > B1's, `cagr` > B1's,
`abs_max_drawdown` ≤ B1's, the speed limit passes at 10 bps (absolute basis, as for B1's other variants,
`b1-shy-riskoff`); and on DEV the max drawdown is no deeper than SPY's (the owner's goal). Plus the §5 plateau rule.
- **Kill rule:** any bar or the plateau rule fails → FAIL, B1 stays, no second try with other parameters.
- **SPA:** no bar. This is an improvement test against a comparator. The Hansen SPA vs SPY over the family (main,
  two neighbours, b1, and the lag-1 diagnostic once it has run) is reported. A PASS here is **not** a claim to beat
  SPY: that needs `spa_p` ≤ 0.10, which B1's family has never met.
- **SUSPECT instead of PASS** (probable look-ahead or bug, never a win): DEV Sharpe > 1.5, or excess Sharpe vs SPY
  > 0.7, or max DD under a third of SPY's (hard rule 10), or `sharpe_tbill` more than 0.15 above B1's on either
  window (three times the published effect), or the companion lag-1 diagnostic FAILS.
- A PASS earns only a proposal for a forward-only virtual ledger beside B1. Slot1 and B1's parameters do not change.

## 8. Data windows
- **DEV** 2016-01-01 → 2022-12-31 (`research.run_dev`): bars, plateau.
- **PRE_DEV** 1993-01-29 → 2015-12-31: bars, frozen params, main + comparator only (holds 2000–02 and 2008).
- Start-date robustness: not applicable (SPY and T-bills exist over the whole of both windows).
- **Holdout** 2023-01-01 → today: locked, not touched, no look planned from this prereg.

## 9. Track
Exploration. At most grade B; never deployable directly.

## 10. Trial accounting
DEV × 2 costs × (main + 2 neighbours) = 6 rows (3 exploration + 3 stress); PRE_DEV × 2 costs × main = 2 rows
(1 robustness_predev + 1 stress); comparator b1 = 4 rerun rows. **12 registry rows, 8 of them trials.** The
companion diagnostic adds 1 trial row + 2 rerun rows. One run of each prereg; identical re-runs are `rerun`.
