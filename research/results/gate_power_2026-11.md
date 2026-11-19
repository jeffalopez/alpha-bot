# Gate power study (gap G3), 2026-11-18: can our gates see a small real edge?

- **What:** a Monte Carlo of the frozen candidate gates on synthetic strategies that beat SPY by a *known* amount.
  Methodology only: synthetic data, **not a trial**, nothing logged in `research/trials.csv` (a `stress` row would
  raise the registry's N, `research.trial_stats`). Holdout untouched: market histories end 2022-12-31, local cache only.
- **Code / data:** `scripts/gate_power.py` (run at `730349971cd3`, seed 20261118, 8 workers, 6,116 s); full output
  [gate_power_2026-11.json](gate_power_2026-11.json), every cell in [gate_power_2026-11_tables.md](gate_power_2026-11_tables.md).
  Test: `tests/test_gate_power.py` (tiny offline configuration).
- **Grade:** A for the arithmetic (Monte Carlo matches the closed form Φ(IR·√years − 1.28) to ≈ 1–3 pp everywhere,
  and the zero-edge false-positive rate is 8–13% for a 10% test); B for how well the model resembles our real books
  (β = 1, no autocorrelated tracking error, see Limits).

## Setup

- **Market path:** each rep is a stationary bootstrap (mean block 63 sessions) of a real daily history of the same
  length: SPY 2016–2022 (**DEV**, 1,762 obs, 7y), SPY 1993–2022 (7,535 obs, 30y), Ken French market 1926-07–2022
  (25,399 obs, 96y), with T-bills alongside.
- **Strategy:** SPY + constant after-cost alpha (+0, 0.5, 1, 2, 3 pp/yr) + tracking noise at TE 2/4/6%/yr; the noise
  is Student-t(5) and scales with the market's trailing 21-day vol (bigger in crashes). Excess Sharpe (IR) = edge/TE.
- **Family:** N = 3/10/40 variants with tracking noise correlated ρ = 0.9 (0.5 as a check); "one" = only the
  pre-registered candidate has the edge, "all" = every variant shares it.
- **Gates (frozen functions, as `research/runner.py` uses them):** Hansen SPA_c `spa_test(excess_matrix(...))`
  p ≤ 0.10 (B = 500, seed 0), also the vol-matched variant; excess-of-T-bill Sharpe > SPY's; Carver speed limit at
  10 bps (5 bps already in the returns), excess basis (prereg default) at turnover 1/4/12×/yr (registry median 3.5);
  also CAGR > SPY and max DD ≤ SPY. **standard** = SPA ∧ Sharpe ∧ speed limit (excess basis, turnover 4).
- Reps: 1,000 per cell (500 for 96y); Monte Carlo s.e. ≤ 1.6 pp (≤ 2.2 pp at 96y).

## Headline: probability the SPA gate passes a real edge (one strategy, family size 1)

| True edge, pp/yr | TE 2%: DEV 7y / 30y / 96y | **TE 4%: DEV 7y / 30y / 96y** | TE 6%: DEV 7y / 30y / 96y |
|---|---|---|---|
| 0 (false positive) | 11% / 13% / 12% | **8% / 11% / 11%** | 11% / 10% / 10% |
| +0.5 | 28% / 54% / 90% | **16% / 29% / 52%** | 15% / 21% / 36% |
| +1 | 53% / 94% / 100% | **27% / 53% / 90%** | 21% / 34% / 66% |
| +2 | 91% / 100% / 100% | **53% / 93% / 100%** | 36% / 68% / 98% |
| +3 | 100% / 100% / 100% | **77% / 100% / 100%** | 54% / 91% / 100% |

**History needed for a +1 pp/yr edge** (closed form, which the Monte Carlo confirms), one strategy, SPA p ≤ 0.10:

| TE | IR | 50% power | 80% power |
|---|---|---|---|
| 2% | 0.50 | 7 years | 18 years |
| 4% | 0.25 | 26 years | 72 years |
| 6% | 0.17 | 59 years | 162 years |

## The family penalty (SPA over the family, TE 4%, ρ 0.9; candidate = variant 0)

| Family | Mode | +1 pp: DEV / 30y / 96y | +2 pp: DEV / 30y / 96y |
|---|---|---|---|
| 1 | – | 27% / 53% / 90% | 53% / 93% / 100% |
| 3 | one | 20% / 42% / 82% | 43% / 87% / 100% |
| 10 | one | 16% / 37% / 80% | 36% / 85% / 100% |
| 40 | one | 15% / 31% / 73% | 29% / 80% / 100% |
| 40 | all | 28% / 58% / 88% | 56% / 95% / 100% |

With less correlated variants (ρ 0.5, DEV, +2 pp) power falls further: 26% at N = 10, 17% at N = 40. When every
variant shares the edge there is no penalty. False positives stay at 7–12% in every family cell (SPA holds its size).

## The other gates

- **Speed limit (excess basis) is a minimum edge, not a test.** Since the costs are scaled by tracking error on both
  sides, it passes iff the realized net excess ≥ ≈ 0.35 pp × annual turnover (turnover 4 → 1.4 pp/yr, 12 → 4.2).
  With more history the realized edge converges to the true one, so a +1 pp edge at turnover 4 passes the speed limit
  *less* often on longer data (40% DEV → 18% at 96y), and the **standard** composite at +1 pp, TE 4% is 27% / 30% /
  18% (DEV / 30y / 96y). That's working as designed (Carver: assume the live edge is 75% of the backtest and keep
  costs ≤ ⅓ of it), but it means the gate bundle rejects any +1 pp idea that trades 4× a year, whatever the data length.
  The absolute basis (risk-reduction sleeves) is never binding here.
- **Sharpe > SPY:** a weak filter: 26–46% of zero-edge strategies pass it, and it loses power as TE rises (TE adds
  volatility). Rarely the binding gate once SPA passes, at these settings.
- **Vol-matched SPA:** less power than the excess-return SPA for a β = 1 book (96y, TE 6%, +1 pp: 28% vs 66%), since
  matching vol charges tracking noise at the market's Sharpe. It's the right test for "a better Sharpe", the wrong one
  for Jeff's 2026-11-17 goal "more money than SPY".
- **Max drawdown ≤ SPY's:** close to a coin flip for a β = 1 book even with a real edge (DEV: 44% at +1 pp, 50% at
  +2 pp, TE 4%). The goal composite SPA ∧ CAGR ∧ DD ∧ speed therefore has about half the power of SPA alone.

## What this means (decisions)

1. **"Nothing passed" mostly means "can't tell" below ≈ 2 pp/yr.** On DEV alone a real +1 pp/yr edge at a typical 4%
   tracking error passes SPA about **27%** of the time (15% inside a 40-variant family). Our ~175 DEV failures are
   strong evidence against edges ≥ 3 pp/yr at TE ≤ 4% (≥ 77% power each), and weak evidence about +0.5–1 pp edges.
   Report verdicts on edges < 2 pp/yr as *underpowered*, not *no edge*.
2. **Return claims need ≥ 30 years.** For a +1 pp/yr edge: 50% power needs ≈ 26 years at TE 4% (1993+ SPY era just
   reaches it); 80% needs ≈ 72 years (French 1926+ / OSAP 1963+ only). Low-TE ideas (≤ 2%) are testable on 1993+.
   Don't spend more trials on DEV-only return claims with edge priors under 2 pp/yr: more trials only deepen the family
   penalty. Keep the current gates for return claims (they hold their 10% size), and keep the long-history checks.
3. **Turnover kills small edges by design.** A return claim with expected edge e (pp/yr) needs annual turnover
   ≤ e / 0.35 to clear the speed limit at 10 bps; screen ideas on that before building them.
4. **Drawdown ≤ SPY's is a design property, not a test,** for books with SPY-like exposure: it's a coin flip at
   β ≈ 1. Books meant to meet Jeff's goal should get their drawdown edge from structure (crash protection, β < 1 in
   bears), checked over many bear markets, not from one window.
5. **Implementation changes get their own bar** (rule proposed below and recorded in ISSUES.md → Decisions): they
   don't claim a return edge, and SPA vs SPY tests the whole book: a +0.1 pp/yr improvement to a book with 4%
   tracking error vs SPY is IR 0.025, which moves its pass probability by about 1 pp on any history we have.

### Rule: return claims vs implementation changes (Claude, 2026-11-18)

- **Return claim** = a new signal, asset mix, factor tilt, timing rule or leverage level, i.e. anything whose case is
  "this predicts or earns more". Gates unchanged (SPA p ≤ 0.10 over the family, speed limit, Sharpe/DD bars, prereg,
  holdout or forward exam). Verdicts on expected edges < 2 pp/yr add "underpowered on DEV (≈ 27% power at +1 pp)".
- **Implementation change** = the same target exposure delivered better: cheaper or tighter-tracking vehicle, cash
  parking (T-bill fund vs cash), execution timing and order type, rebalance mechanics (bands, tranches, lag), tax-lot
  handling. It qualifies only if all hold: (a) the mechanism is an A/B-graded cost, fee, tax or execution fact, not a
  return forecast; (b) tracking error vs the unchanged book ≤ 1%/yr and no exposure change (otherwise it's a return
  claim); (c) no free parameter fitted on DEV. It is **adopted** when a pre-registered non-inferiority check passes on
  the longest available history, using the core-lag1 bars (excess-of-T-bill Sharpe ≥ base − 0.05, max DD ≤ base ×
  1.15), plus an expected-value estimate net of all costs ≥ 0 computed from the measured mechanism (fees, spreads,
  tax), and a bounded downside (worst rolling 12-month shortfall vs the base book ≤ 1 pp). No SPA vs SPY is required;
  the rows are logged as trials in their own family. Live changes still follow §3/§4 (real money needs Jeff).

## Limits

- β = 1 and serially independent tracking error. Real books with β < 1 or autocorrelated active returns (trend,
  vol targeting) have wider p-value spreads; that would lower power further, not raise it.
- The family model has one candidate plus correlated siblings; the registry's real family structure is messier.
- IC t ≥ 2 (stock-signal gate) and DSR are not modeled; DSR with the global N is stricter than SPA, so these powers
  are upper bounds for gates that add it.
- SPA B = 500 (the runner uses 2,000): adds ≈ 1.3 pp noise to a p-value near 0.10, no bias.
