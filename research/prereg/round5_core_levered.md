# Pre-registration: R5-X1 `core_levered` (EXPLORATION track)

Registered: 2026-10-31, before any run of a levered core portfolio. **Leverage is a policy change Jeff
hasn't approved** (CLAUDE.md §4: live paths are "no leverage"; ISSUES.md → Needs Jeff: "Margin stays off
unless the holdout shows a clear net benefit and Jeff opts in"). This trial is **information only**: it
can't be deployed, paper-traded, or sent to the holdout from this registration.

**Results seen so far for this idea:**
- The unlevered R4-1 core on its registered windows (RESEARCH.md → Round 4): primary 2007-02 → 2015
  Sharpe 0.819, CAGR 6.4%, vol 8.0%, max DD −10.2%; DEV Sharpe 0.899, CAGR 6.7%, vol 7.5%; SPY over
  the primary window Sharpe 0.40. And the 1980–2022 crash rehearsal (core 1987 −18.1%, 2008 −8.3%,
  COVID −9.8%).
- The **ex-post vol-matched SPA** in Round 4 (each ETF series levered to SPY's vol after the fact, no
  financing cost, not implementable): p(SPA_c) = 0.037, core t ≈ 2.2. That is a costless preview of
  this exact question, so the *direction* of a frictionless result is known. What isn't known is
  the effect of realistic financing, causal (trailing) leverage, the gross cap, and margin mechanics.
- During today's parity check of the registered `core_portfolio` wrapper, the unlevered core on
  PRE_DEV **1993-01-29 → 2015** was computed once (Sharpe 0.986, not logged). It's disclosed here and
  logged by this run as a comparator row.
- RESEARCH.md → Structural edges estimated "levering B1 to SPY's vol adds +30–90 bps/yr with wide error
  bars". Not run on the core portfolio.

## 1. Hypothesis
For the R4-1 core portfolio (US-listed ETFs, long-only), levering it causally to SPY's trailing
volatility (gross ≤ 2.0) and paying realistic financing gives a **higher CAGR than SPY buy-and-hold with
a Sharpe at least equal to SPY's** on PRE_DEV 1993–2015 and on DEV 2016–2022 (expected: CAGR ≈ SPY's
± 2 pp; Sharpe below the unlevered core's by ≈ 0.1–0.2 because financing costs ≈ T-bill + 2.6 pp on
the borrowed part; max DD worse than the core's, better than SPY's).

## 2. Causal mechanism: who pays us, and why
- **Leverage aversion** (Frazzini-Pedersen 2014 "Betting against beta"; Asness-Frazzini-Pedersen 2012
  "Leverage aversion and risk parity"): investors who can't or won't borrow buy high-vol assets to get
  return, so low-vol, diversified portfolios have higher Sharpe. An investor who can borrow levers the
  higher-Sharpe portfolio instead. The "payer" is the leverage-constrained investor overpaying for
  equity beta.
- The **cost of the trade** is the financing spread. Retail margin (≈ T-bill + 2.6 pp at Alpaca) is far
  above institutional rates (≈ T-bill + 0.3–0.5 pp), and that spread can eat the whole edge. A 2× daily
  ETF finances at roughly the T-bill rate inside the fund, but charges a 0.89% expense ratio and has
  daily-reset path dependence.
- What would make it disappear: a Sharpe edge of the core over SPY that's smaller than about (spread ×
  borrowed fraction) / vol; rising rates (financing is T-bill + spread); a correlation-1 crash, where the
  diversification that justified the leverage fails on the day it's needed.
- No conditioning on outcomes: leverage uses trailing vols only.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Low-risk / BAB effect over 1926–2012 in US equities and across 20 markets (Frazzini-Pedersen 2014); risk parity's levered Sharpe advantage 1926–2010 (Asness-Frazzini-Pedersen 2012) |
| Pervasive | Same papers: across equities, Treasuries, credit, futures |
| Robust | Untested here; no plateau run (exploration) |
| Investable | The question this trial answers: retail margin cost and a 2× ETF proxy |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Base:** `CorePortfolio()` (`strategies/round4.py`, registered R4-1 wrapper; exact parity with
  `core_portfolio()`: sleeves B1 / R3-1 / trend sleeve, budgets 40/20/40, blend 0.5, quarterly, 5% band,
  FDM frozen 1.131574531594665, cash = `CASH`). Core weights are causal on all history ≤ the window end.
- **Leverage rule** (`backtest/leverage.py::vol_match_leverage`): L = σ_SPY / σ_core, where σ_SPY = std
  of SPY's daily close-to-close returns and σ_core = std of the core's own causal vector-engine
  simulation at 5 bps (`round3._simulate`), both over the trailing 252 sessions (≥ 126 obs). Evaluated at
  each month-end close only, held in between, changed only if |raw − held| > 0.10. Clipped to [0, 2.0].
  L = 1 before the first valid evaluation.
- **(a) Margin** (`margin_weights` + `simulate_margin`): risky targets x_i = L·w_i (core weights without
  the cash column); if Σx > 2.0, scale to 2.0 (Reg T 50% initial margin). The cash balance is the
  residual. Credit balance earns the `CASH` index (FRED DTB3 bond-equivalent) daily return; a debit pays
  that return **+ 2.6 pp × calendar days / 360**, accrued daily. Decision dates = core's decision dates ∪
  L-change dates; fill at the next open, 5 bps slippage, per-symbol band 0.002 (vector-engine rules).
  **Maintenance 30% on longs:** if equity / LMV < 0.30 at an open (gap) or a close, it's a margin call:
  all longs are sold pro rata at that open (or the next open, after a close breach) back to equity / LMV
  = 0.50. Equity ≤ 0 = wiped out.
- **(b) 2× ETF proxy** (`synthetic_2x` + `sso_weights`): synthetic "SSO" with daily close-to-close
  return 2·r_SPY − r_CASH − 0.89% × days/365 (open = prior close × (1 + 2·(SPY open gap))). **Only the SPY
  leg** is levered: SPY exposure L·w_SPY with the same capital: L ≥ 1 → SPY (2 − L)·w_SPY + SSO
  (L − 1)·w_SPY; L < 1 → SPY L·w_SPY, rest to cash. EFA, IEF, TLT, GLD, DBC and cash stay at the core's
  weights. Same L series and decision dates. No borrowing → normal vector engine, 5 bps, band 0.002.
  (Because only SPY is levered, (b) runs below SPY's vol by construction. That's the point: it shows
  what a margin-free account can do.)

| Parameter | Value | Source |
|---|---|---|
| Vol window / min obs | 252 / 126 | allocator default window (RESEARCH.md → professional quant funds); B1-style trailing estimate |
| Leverage band / schedule | 0.10, month-ends | B1's band; R3-2 monthly schedule |
| Gross cap | 2.0 | Reg T initial margin (RESEARCH.md → Structural edges) |
| Margin spread | T-bill + 2.6 pp, act/360 | Alpaca 6.50% ≈ T-bill + 2.6 pp (RESEARCH.md → Structural edges) |
| Maintenance / reset | 30% / 50% | FINRA 25% minimum, broker house 30%; Reg T initial 50% |
| 2× ETF fee | 0.89%/yr + T-bill financing on 1× | ProShares SSO gross expense ratio, as specified for this trial (RESEARCH.md lists 0.84%; the higher figure is the conservative one) |

- Costs: 5 bps base; 10 bps stress on PRE_DEV 1993–2015.
- Code: `backtest/leverage.py`; runner `scripts/round5_core_levered.py --log` (one run).

## 5. Plateau test
Not run (exploration). No variants: no other spreads, caps, windows or bands. A sensitivity is easy to
compute by hand from the reported financing drag, and the write-up may do that arithmetic, but no extra
backtests.

## 6. Primary metric
CAGR and Sharpe (rf = 0, house convention) of (a) and (b) vs SPY buy-and-hold and vs the unlevered core,
same dates and costs. Also reported: Sharpe of returns over T-bills, vol, max DD, mean L, mean / max
gross, financing drag (debit interest / average equity per year), margin calls, minimum equity / LMV, and
mean SSO weight.

## 7. Reading rule (decided now; information, not a deployment bar)
"Levered core beats SPY after realistic financing" = **YES** iff implementation (a) has CAGR > SPY's
**and** Sharpe ≥ SPY's on **both** PRE_DEV 1993–2015 and DEV at 5 bps. Otherwise NO (reported as
"partially" if exactly one window passes). (b) is reported against the same conditions but doesn't
decide the answer. Whatever the result: no deployment. A YES only justifies writing up a proposal for Jeff
(policy: margin) and, if he opts in, a new CONFIRMATION pre-registration with its own holdout look.

**Margin stress** (rehearsal, not a bar, not logged): the full 1980–2022 longhist history from the core's
first active decision, at 5 bps. For 1987-08-25 → 12-04, 2007-10-09 → 2009-03-09 and 2020-02-19 → 03-23:
episode return, max DD and worst day for (a), (b), core and SPY; for (a), L and gross at the episode
start, max gross, minimum equity / LMV, the number of margin calls, and the one-day fall of the long book
that would trigger a call (x* = 1 − loan / (0.7 · LMV)), at the start and at its minimum.

## 8. Data windows
- longhist (Yahoo + FRED DTB3, `extend=True` proxies), cash = `CASH`. Weights causal on history ≤ the
  window end; evaluation from the window's first session with a forced initial decision.
- **PRE_DEV:** 1993-01-29 → 2015-12-31 (primary for the reading rule) and the R4-1 window 2007-02-28 →
  2015-12-31 (reported).
- **DEV:** 2016-01-04 → 2022-12-30 (seen for the unlevered core; the levered version is new).
- **Holdout:** not touched by this registration.

## 9. Track
Exploration. Never deployable directly; promotion would need Jeff's policy approval for margin and a
new confirmation pre-registration.

## 10. Trial accounting
Registry rows: (a) and (b) × {PRE_DEV 1993, primary 2007, DEV} at 5 bps = 6 `exploration`; (a) and (b)
on PRE_DEV 1993 at 10 bps = 2 `stress`; the unlevered core on PRE_DEV 1993 at 5 bps = 1 `exploration`
(a new window for that spec); the unlevered core on primary and DEV at 5 bps = 2 `rerun` (identical R4-1
specs, for saved returns). **9 trials + 2 reruns.** The 1980–2022 margin stress is a rehearsal, not
logged.
