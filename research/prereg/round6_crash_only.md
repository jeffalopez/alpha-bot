# Pre-registration: R6-1 `spy_crash_only` (CONFIRMATION-candidate track, evaluated WITHOUT a holdout look)

Registered: 2026-11-01 (UTC), before any run of this rule. Nothing below may change after a result is seen.
Amendments are allowed only before any result, must be dated, and may only make the bars stricter.

## ⚠️ 0. Disclosure: this idea was motivated by the holdout, so the holdout can't be evidence

The idea comes straight from holdout looks #1 and #2 (RESEARCH.md → Our backtest results). Both B1
`spy_voltarget` and R4-1 `core_portfolio` failed narrowly in 2023–26 because a calm bull market is
their worst case: B1 sat below 100% SPY for much of a calm, rising market. "De-risk only in extreme
regimes" is a direct reaction to that result. **So 2023-01-01 → today is NOT evaluated here, at all,
in any form** (no backtest, no plot, no "quick look"). ISSUES.md → Decisions (2026-11-01) also says no
further holdout looks for the vol-target/trend family, and this rule is a member of that family. Its
only out-of-sample arbiter, if it passes the bars below, is the **forward virtual test** that starts after
registration.

**Results seen so far for this idea (all of them, so the reader can discount):**
- B1 (σ* = 16%, 20-day vol, band 0.10) on PRE_DEV 1993–2015 (CAGR 8.0%, Sharpe 0.63, max DD −44.9% at
  5 bps; 7.9% / 0.62 / −45.3% at 10 bps), on DEV (Sharpe 0.76 / −19.5% max DD with CASH), the 1980–2022
  stress rehearsals, B1 alone on the 7 country ETFs (beat buy-and-hold on Sharpe in 3/7), B1 on the
  1970–1992 French daily proxy (excess Sharpe 0.27 vs market 0.28), and both holdout looks.
- General knowledge of when US equity volatility spiked (1987, 1998, 2000–02, 2008, 2011, 2015, 2018,
  2020, 2022). I know roughly that SPY was down ~20% from its 2007 peak before 20-day vol first passed
  25% in 2008. That knowledge shapes my expectations (§1) but no parameter was chosen with it.
- **Data, not strategy results:** the 1980-01-02 → 1993-01-28 distribution of VFINX 20-day realized vol
  (§4), computed once on 2026-11-01 to anchor the two thresholds. Nothing from 1993 on was looked at.
- The crash-only rule itself has never been run on any window.

Because DEV and PRE_DEV have both been looked at for close relatives (B1), neither window is pristine
for this family. That's why the bars below compare **against B1 on the same window**, not only SPY, and
why the international and deep-history windows are part of the evidence.

## 1. Hypothesis
For SPY (US-listed, long-only, no leverage, rest in T-bills), holding 100% SPY unless 20-day realized
vol is above 25% annualized, then scaling to a 20% vol target, will **match SPY's CAGR within 0.5 pp/yr,
beat SPY's Sharpe (rf = 0 and in excess of T-bills), stay within 0.05 of B1's Sharpe, and cut SPY's max
drawdown by ≥ 20%** over 1993–2015 at 10 bps. Expected: CAGR ≈ SPY's ± 0.5 pp (higher than B1's by
≈ 0.5–1 pp), excess Sharpe ≈ SPY's + 0.03–0.10, max DD ≈ −40% to −48% (SPY −55%). The edge, if any,
comes from volatility clustering in the left tail (2008, 1987-style episodes), and it should give up
essentially nothing in calm years (expected time in market ≥ 90%).

**My honest prior:** the drawdown bar (≤ 0.8 × SPY's = −44.2%) is the most likely to fail, because slow
bears (2000–02) and the first leg of 2008 happen at vols below 25%, and B1 itself only reached −44.9%.

## 2. Causal mechanism: who pays us, and why
- **Volatility clustering and the leverage effect** (Engle 1982 ARCH; Bollerslev 1986 GARCH; Black 1976;
  Moreira-Muir 2017 "Volatility-managed portfolios"): high realized vol predicts high future vol but
  not proportionally higher future returns, so the Sharpe of equity exposure is lowest right after vol
  spikes. Scaling down then raises risk-adjusted return. Moreira-Muir and Harvey et al. 2018 ("The impact
  of volatility targeting") find most of the benefit is in the **tail**: vol targeting helps most for
  risk assets during the highest-vol episodes, and does little in normal times. That's the premise
  of restricting the overlay to the extreme regime.
- **Who is on the other side:** forced and constrained sellers and buyers in a crisis: risk-parity,
  vol-target and VaR-constrained funds, margin calls, and liquidity providers who charge more in stress.
  The overlay doesn't earn a premium from them. It **avoids paying** an insurance premium in calm times
  (B1's cost) and sidesteps part of the clustering loss in crises. Expected live Sharpe edge vs SPY is
  small (Carver 0.75× haircut, RESEARCH.md → Books). The honest purpose is "SPY minus part of the
  crash", not alpha.
- **What would make it disappear:** crashes that start with a gap (1987 day 1, any one-day shock), so
  the rule reacts after the loss; fast V-shaped recoveries while the rule is still de-risked (2020
  April, 1987 Dec); whipsaw around the 25% threshold (the exposure jumps 1.0 → ≤ 0.8, so each crossing
  trades ≥ 20% of the book); and slow bears that never reach 25% vol.
- No conditioning on outcomes: σ̂ is a trailing 20-session estimate known at the close of t; the fill is
  at the next open.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Vol clustering in US equities since 1926 (Schwert 1989; Moreira-Muir 2017 1926–2015). Tested here on 1993–2015 and reported on 1970–1992 |
| Pervasive | Harvey et al. 2018: vol targeting reduces tail risk in equities and credit across 60+ assets; tested here on 7 country ETFs |
| Robust | No plateau run (≤ 2 free params, both fixed from the pre-1993 distribution; §5) |
| Investable | One ETF + T-bills, trades only at regime switches; speed limit checked at 10 bps |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Universe:** SPY and cash. Research cash = `CASH` (FRED DTB3 T-bill index, longhist); live cash = BIL.
- **Signal:** σ̂_t = std of SPY's last 20 daily close-to-close returns × √252 (`library.realized_vol`,
  same estimator and window as B1). Raw exposure at the close of t:
  - e_t = 1.0 if σ̂_t ≤ V_hi;
  - e_t = min(1, V_target / σ̂_t) if σ̂_t > V_hi.
  - NaN during the 20-session warm-up.
- **Hysteresis:** B1's band (`library.banded_exposure`, band 0.10, evaluated daily): the held exposure
  changes to e_t only when |e_t − held| > 0.10; the first valid evaluation always sets it.
- **Weights:** SPY = held exposure, cash = 1 − held exposure (from the first decision). Long-only,
  gross ≤ 1, no leverage. Decision at close t, fill at open t+1 (vector engine, per-symbol band 0.002).
- **Free parameters: 2** (V_hi, V_target). The vol window (20) and band (0.10) are inherited from B1
  unchanged, not chosen here.

| Parameter | Value | Source |
|---|---|---|
| V_hi (regime threshold) | **25%** | ≈ the **95th percentile** (25.04%) of VFINX 20-day realized vol over 1980-01-02 → 1993-01-28 (3,287 valid days from 1980-01-30; full-sample daily vol 16.6%, median 13.0%). Above it on 5.1% of days in 9 episodes (1982 ×3, 1986 ×2, 1987-10 → 1988-02, 1989-10, 1990 ×2); 2.9% of days excluding 1987-10 → 1988-06. So "extreme" = the top 1-in-20 days of the pre-1993 distribution, a round number known before 1993 |
| V_target (de-risked target) | **20%** | ≈ the **90th percentile** (20.3%) of the same 1980–1992 distribution and ≈ 1.2× its full-sample vol (16.6%); between half-Kelly (≈ 15%) and full Kelly (≈ 30%) for an excess Sharpe ≈ 0.3–0.4 (RESEARCH.md → Books), so a de-risked book still carries normal-to-high equity risk rather than B1's 16%. At σ̂ just above 25% the exposure is ≤ 0.80 |
| Vol window | 20 (inherited) | B1 |
| Band | 0.10 (inherited) | B1 (Carver ~10% buffer) |

1980–1992 VFINX percentiles of 20-day vol (data only): p50 13.0%, p75 16.4%, p80 17.5%, p85 18.6%,
p90 20.3%, p95 25.0%, p97.5 28.9%, p99 35.0%. VFINX is a NAV series (98 exact-zero days, likely stale
records), which biases the vol estimate slightly low.

- Costs: **10 bps** for every gate (as the user's spec); PRE_DEV also at 5 bps (house base) and 20 bps
  (stress), both report-only.
- Code path: `strategies/round6.py::SpyCrashOnly` (registered `spy_crash_only`, a `_SpyTiming` subclass);
  runner `scripts/round6_crash_only.py --log` (one run).

## 5. Plateau test
**Not run.** Two parameters fixed from the pre-1993 distribution, and the user's spec forbids variants.
This is a known weakness: a 25% threshold sits on a steep part of the vol distribution, so a ±25%
neighbour (18.75% / 31.25%) is a materially different rule. The forward virtual test is the arbiter.

## 6. Primary metrics
Sharpe on **both** conventions: rf = 0 (house) and in excess of T-bills (daily `CASH` return), CAGR,
max DD, vs SPY buy-and-hold and B1 on exactly the same dates and costs. Also: vol, turnover, time in
market (share of sessions with held exposure = 1.0), mean exposure, number of regime switches,
per-year returns, calm-bull opportunity cost (2013 in PRE_DEV; 2017, 2019, 2021 in DEV: return vs SPY
and vs B1), crisis-year returns (2000–02, 2008, 2020, 2022).

## 7. Pass bars (ALL must hold; decided now)
**(a) PRE_DEV 1993-01-29 → 2015-12-31, 10 bps** (longhist `extend=True`, so the 20-day warm-up uses
VFINX before 1993; evaluation from 1993-01-29 with a forced first decision; same window for SPY and B1):
1. Excess-of-T-bills Sharpe ≥ SPY's **and** ≥ B1's − 0.05.
2. rf = 0 Sharpe ≥ SPY's **and** ≥ B1's − 0.05.
3. CAGR ≥ SPY's − 0.5 pp.
4. |max DD| ≤ 0.8 × |SPY's max DD|.
5. Carver speed limit at 10 bps (`validation.speed_limit_from_returns`, `basis="absolute"`, a
   risk-reduction overlay): cost in Sharpe units ≤ ⅓ × 0.75 × pre-cost Sharpe.

**(b) International, 2000-01-03 → 2022-12-30, 10 bps:** the same frozen rule on EWJ, EWG, EWU, EWC,
EWA, EWL, EWQ in place of SPY (`robustness.SymbolSwap`, `longhist.country_panels`; cash = US T-bills, a
USD investor's view; the same V_hi / V_target in USD terms, even though country ETFs are more volatile
than SPY, which lowers their time in market). Comparator: that ETF bought and held, same window and
costs. All three must hold:
1. Excess-of-T-bills Sharpe > B&H's in **≥ 5/7**;
2. rf = 0 Sharpe > B&H's in **≥ 5/7**;
3. CAGR ≥ B&H's − 1 pp ("within 1 pp"; beating B&H by more counts as within) in **≥ 5/7**.

**(c) Deep history 1970-01 → 1992-12 (report only):** the actual daily rule on the Ken French daily
market (`deephist.equity_panels`, fills at the next close), month-end returns, 10 bps, vs the market and
B1 on the same data. Excess Sharpe, rf = 0 Sharpe, CAGR, vol, max DD; 1973–74 bear, 1987-08 → 11.
Caveat: the thresholds come from the 1980–1992 vol distribution, so only 1970–1979 is independent of
the calibration (distributionally, not in performance).

**(d) DEV 2016-01-04 → 2022-12-30, 10 bps (report only; heavily seen for B1):** same metrics vs SPY
and B1, longhist Yahoo data with `CASH`.

Reported, not bars: Hansen SPA vs SPY (`validation.spa_test`, excess and vol-matched modes) on PRE_DEV
over the family {crash-only, B1}; Sharpe at 20 bps on PRE_DEV; PSR of excess over SPY. SPA isn't a bar
for the same reason it wasn't for B1 or the R4-1 gates: the claim is drawdown control at near-SPY return,
not excess return, and a ≥ 90%-invested SPY overlay can't show a significant mean excess return over
22 years.

**Stress rehearsal (report only, not trials, not logged):** `backtest/stress.rehearse` on 1980–2022
longhist SPY + CASH at 5 bps (same as B1's `reports/stress/spy_voltarget.md`): historical episodes
(1987, 2000–02, 2008, 2011, 2015, 2018, 2020, 2022), the default synthetic shocks, and the block
bootstrap; plus a **correlated shock** (`stress.shock_table` with SPY −8% in one day, no rebound, on the
60 quarterly base dates 2008-01 → 2022-10, the R4-1 gate's dates) vs B1 and SPY. For a SPY + T-bill
book the correlation-1 day reduces to the SPY leg, since T-bills don't fall.

**If ALL bars (a) and (b) pass:** add `spy_crash_only` to the **virtual** forward-test list in
`config/paper_slots.yml` (not a paper slot; slot changes are Claude-main's decision), with a dry run of
`execution/virtual.py`. **If any fails:** document, no variants, no re-runs with other thresholds.

## 8. Data windows
- **DEV** (report): 2016-01-04 → 2022-12-30 via `research.run_dev`, `kind="dev"`.
- **PRE_DEV** (gate): 1993-01-29 → 2015-12-31, `kind="robustness_predev"` (5 and 10 bps), 20 bps as
  `stress`.
- **International** (gate): 2000-01-03 → 2022-12-30, `kind="robustness_intl"`.
- **Deep history** (report): 1970-01 → 1992-12 monthly, `kind="robustness_deephist"`.
- **Holdout 2023+: never evaluated** (§0). Every loader used refuses end ≥ 2023-01-01.

## 9. Track
Confirmation candidate **without** a holdout look. Even a full pass only earns a virtual forward test;
promotion to a paper slot or capital needs Claude-main's slot decision and the forward record (≥ 3
months, ISSUES.md rule).

## 10. Trial accounting
Trials (count toward N): crash-only PRE_DEV at 5 and 10 bps (2 `robustness_predev`) and 20 bps (1
`stress`); DEV at 10 bps (1 `dev`); 7 countries + the US reference 2000–2022 (8 `robustness_intl`); deep
history (1 `robustness_deephist`). **13 trials.** Reruns (identical B1 specs, logged only to save
comparator returns): B1 PRE_DEV 10 bps, B1 DEV 10 bps, B1 on the 7 countries = **9 `rerun`**. B1 deep
history is recomputed for the table only (already logged by the R4-1 gates).
