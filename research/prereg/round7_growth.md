# Pre-registration: R7-1 `core_growth` (CONFIRMATION-candidate track, evaluated WITHOUT a holdout look)

Registered: 2026-11-01 (UTC), before any run of this rule. Nothing below may change after a result is seen.
Amendments are allowed only before any result, must be dated, and may only make the bars stricter.

## ⚠️ 0. Disclosure: the motivation came after the holdout and DEV were seen

Jeff asked for a "growth" version of the core that **targets a higher return than SPY by taking more
risk**, to run side by side with the smooth-ride portfolio. That request came after holdout looks #1/#2,
where B1 and the core earned less than SPY in the 2023–26 bull market (RESEARCH.md → Our backtest results).
So **2023-01-01 → today is NOT evaluated here in any form** (no backtest, no plot, no quick look). ISSUES.md →
Decisions (2026-11-01) also says no more holdout looks for the vol-target/trend family, and this rule is a
levered member of that family. If it passes, its only out-of-sample arbiter is **forward paper trading**
(slot 5) that starts after registration.

**Results seen so far for this idea (all of them, so the reader can discount):**
- R4-1 core (`CorePortfolio`) on every window: PRE_DEV 1993-01-29 → 2015 (CAGR 7.8%, vol 7.9%, Sharpe 0.99,
  excess-of-T-bill Sharpe 0.65, max DD −12.5%), 2007–15, DEV (6.7% / 7.5% / 0.90 / 0.75 / −11.3%), the
  robustness gates (7 country ETFs 2000–2022: core Sharpe beat buy-and-hold 7/7, but core CAGR was *below*
  buy-and-hold in Canada, Australia and Switzerland), the 1970–1992 monthly proxy (11.5% CAGR, −16.5% DD),
  the 1980–2022 crash rehearsal (1987 −18.1%, 2008 −8.3%, COVID −9.8%, 2022 −9.3%), the correlated shocks
  (≈ 70% of SPY's loss on a correlation-1 day) and holdout look #2.
- **R5-X1 levered core** (exploration): the same core levered to SPY's trailing 252-day vol with L ≤ 2.0, by
  margin and by a synthetic 2× SSO on the SPY leg only: PRE_DEV CAGR 10.3% / 9.7% vs SPY 8.9%, DEV 10.5% /
  10.4% vs SPY 11.6% (−1.1 pp), max DD −28.5% / −30.7% (PRE_DEV), 1987 episode −20.8%, and the L cap of 2.0
  bound, so the book ran at ≈ 13.5% vol. **So the direction of a levered-core result on PRE_DEV and DEV is
  known**, and this design (higher vol target, 3× funds on more legs) is chosen knowing that the 2.0 cap and
  the SPY-only leg were what held R5-X1 back. That's why the bars are stricter than R5-X1's
  (+2 pp CAGR, not "> SPY") and why international and deep-history windows are part of the evidence.
- The ex-post vol-matched SPA in Round 4 (p = 0.037, frictionless).
- **Data checks, not strategy results:** Yahoo availability and first bars of the leveraged ETFs (checked
  2026-11-01: UPRO 2009-06, TMF and TYD 2009-04, UGL 2008-12, EFO 2009-06; UCD (2× commodities) is delisted,
  no data). Fund facts from issuer pages (below). No leveraged-ETF return series has been looked at.
- The `core_growth` rule itself has never been run on any window.

## 1. Hypothesis
The R4-1 core (US-listed ETFs, long-only, no borrowing), scaled by **daily-reset leveraged ETFs** to a 20%
target volatility (gross exposure ≤ 2.5×), earns a **CAGR at least 2 pp/yr above SPY buy-and-hold, with an
excess-of-T-bill Sharpe at least SPY's and a max drawdown no worse than SPY's**, over 1993–2015 at 10 bps,
with all leveraged-fund fees and financing inside the fund returns. Expected (prior, from §0): CAGR ≈ SPY +
2–4 pp, excess Sharpe ≈ 0.45–0.60 (below the unlevered core's 0.65 by fees/financing), vol ≈ 17–20%, max DD
≈ −30% to −45% (SPY −55%). The edge is the core's higher Sharpe; the extra return is paid for with extra
volatility, so most years it should beat SPY in up markets *and* lose less in bears.

## 2. Causal mechanism: who pays us, and why
- **Leverage aversion** (Frazzini-Pedersen 2014 "Betting against beta"; Asness-Frazzini-Pedersen 2012
  "Leverage aversion and risk parity"): investors who can't or won't borrow overweight equities to reach
  their return target, so diversified, lower-vol portfolios earn a higher Sharpe. Whoever can lever the
  higher-Sharpe portfolio gets more return per unit of risk than holding equities. The "payer" is the
  leverage-constrained investor overpaying for equity beta. The core's own Sharpe edge over SPY (vol
  targeting + trend + diversification) is RESEARCH.md → Round 4 / robustness gates.
- **Implementation without margin:** a daily-reset leveraged ETF borrows inside the fund (swaps/futures)
  at ≈ T-bill + a small spread and charges ~0.9–1.3%/yr. Holding it in a cash account, the most we can lose
  is the capital: **no margin call, no loan, no forced liquidation by a broker.** The fund's own daily reset
  means a fund can lose at most 100% (a 3× fund at a −33% day), and only that fund's capital.
- **Guardrails without loss-based pauses** (CLAUDE.md §4): the vol target itself de-levers as volatility
  rises (63-day window, re-evaluated every session), and a hard gross cap of 2.5× limits exposure when vol is
  low. There is no drawdown stop, no crash circuit.
- **Kelly sizing check** (RESEARCH.md → Books → Kelly): the growth-optimal (full-Kelly) volatility of a
  portfolio is ≈ its excess Sharpe ratio. With a conservative forward excess Sharpe for the core of
  0.40–0.50 (below its 0.65 in 1993–2015 and 0.75 on DEV, after a haircut for selection and the holdout's
  0.87), full Kelly is ≈ 40–50% vol. **20% is ≈ 0.4–0.5 Kelly**: about half-Kelly or less, which keeps most
  of the growth rate while halving the variance and protecting against an overestimated Sharpe (at 2×
  Kelly the growth rate is zero). SPY's own excess Sharpe ≈ 0.4 puts its full-Kelly vol at ≈ 40%, so 20%
  is also near half-Kelly for plain equities: a risk level investors already accept.
- What would make it fail: the core's Sharpe edge shrinking below what fees and financing cost (≈ 1–1.5%/yr
  on the levered part); a correlation-1 crash (stocks and bonds falling together, 2022) at full gross; a
  one-day gap from a calm, fully levered start (1987), which no vol rule can dodge; rising rates (financing =
  T-bill + spread) eat the bond legs' carry.
- No conditioning on outcomes: L uses trailing vols only; the fund mapping is fixed.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | BAB / leverage aversion 1926–2012 (Frazzini-Pedersen 2014); risk parity levered Sharpe 1926–2010 (Asness-Frazzini-Pedersen 2012); core vs SPY on 1970–1992 proxy and 1993–2015 (RESEARCH.md, Round 4 gates) |
| Pervasive | Same papers across equities, bonds, credit, futures; core beat country buy-and-hold on Sharpe 7/7 (Round 4 gates); tested again here on CAGR and DD |
| Robust | Plateau ±25% on all three free parameters (§5) |
| Investable | Real US-listed leveraged ETFs on 5 of the core's 6 risky legs (table below); fees and financing in the returns; 10 bps; speed limit |
| Intuitive | §2 |

## 4. Exact spec (frozen)
**Base:** `CorePortfolio(cash_symbol=CASH research / BIL live, fdm=1.131574531594665)` (R4-1, unchanged),
computed on the underlying panel [SPY, EFA, IEF, TLT, GLD, DBC, cash]. Its weights x (risky, cash dropped)
are causal on data ≤ t.

**Vol estimate:** σ̂_t = std of the core's own causal simulated daily returns (`round3._simulate`, 5 bps,
as in R5-X1 and the allocator) over the trailing **63** sessions (min 42) × √252.

**Leverage:** raw L_t = σ* / σ̂_t with **σ* = 20%**. Held L is re-evaluated **every session** and changed only
if |raw − held| > 0.10 × held (B1's 0.10 band, relative). L = 1 before the first valid σ̂.

**Exposure:** e_i = L·x_i for each risky leg; if Σe > **gross cap 2.5**, all e_i are scaled down
proportionally to Σe = 2.5.

**Funds (one leveraged ETF per leg; fixed, not chosen on returns):**

| Leg | Fund | Multiple | Issuer, inception | Fee used (gross ER, conservative) |
|---|---|---|---|---|
| SPY | UPRO ProShares UltraPro S&P500 | 3 | ProShares, 2009-06-23 | 0.91% |
| EFA | EFO ProShares Ultra MSCI EAFE | 2 | ProShares, 2009-06-02 | 1.28% (gross; net 0.95% under a waiver to 2027-09) |
| IEF | TYD Direxion Daily 7-10 Year Treasury Bull 3X | 3 | Direxion, 2009-04-16 | 1.08% |
| TLT | TMF Direxion Daily 20+ Year Treasury Bull 3X | 3 | Direxion, 2009-04-16 | 1.04% |
| GLD | UGL ProShares Ultra Gold | 2 | ProShares, 2008-12-01 | 1.19% (highest figure seen; ProShares page shows 0.95%) |
| DBC | none (UCD 2× commodities delisted) | 1 | | |

3× funds where they exist (less capital in the fund per unit of exposure, so less fee); 2× otherwise.

**Fund return series:** from each fund's first Yahoo bar, its **actual** total-return series (longhist
adjustment; fees, swap financing and tracking error are in the price). Before that, a **synthetic
daily-reset** series chain-linked onto the first actual close: r = m·r_u − (m − 1)·r_cash − (fee + (m − 1)·
0.50%)·days/365, floored at −100% (the fund is then worth 0 forever), where r_u is the underlying's close-to-
close total return (longhist, `extend=True` proxies), r_cash the `CASH` (DTB3) daily return and 0.50%/yr the
**swap financing spread** over T-bills on the borrowed (m − 1)× exposure. Synthetic open = prior close ×
(1 + m·(underlying open / underlying prior close − 1)). A data check (not a bar) compares synthetic vs actual
on the overlap 2010–2022 (annualized return gap, tracking error, correlation) and is reported.

**Amendment 2026-11-01 (data integrity; after the §4 data check, before any strategy result).** The data check
(synthetic vs actual daily returns, 2010–2022) found UPRO / TMF / UGL track m × underlying closely (correlation
0.999 / 0.997 / 0.996; return gap −0.09 / +0.90 / −0.61 pp/yr), but **EFO and TYD don't** (0.81 / 0.84): they are
illiquid (417 / 294 zero-volume days on Yahoo) and have isolated erroneous prints that revert the next day (EFO
2014-12-04 −25% then +28%; TYD 2014-11-26 −13% then +16% while IEF was flat). The vector engine fills at those
prints, so they'd create fake P&L. Rule added: **an actual fund series is used only if its daily returns
correlate ≥ 0.95 with the synthetic twin on the overlap (≤ the window end); otherwise the synthetic series is
used throughout** (`data/levered.ACTUAL_MIN_CORR`). Effect known now: EFO and TYD are synthetic everywhere. On
the overlap TYD's synthetic earned 1.3 pp/yr *less* than its prints, EFO's 0.14 pp/yr more, so the change is
conservative-to-neutral. Bars unchanged. Live trading of EFO/TYD stays a liquidity risk (see limitations).

**Fund split (no borrowing):** capital = 1. If Σe ≤ 1: hold e_i in the 1× ETFs, the rest in cash. Otherwise
one uniform fraction f ∈ (0, 1] of every leveraged-capable leg's exposure goes through its fund: fund weight
f·e_i/m_i, 1× weight (1 − f)·e_i, legs without a fund at e_j, with f = (Σe − 1) / Σ_lev e_i(1 − 1/m_i) so that
capital sums to 1. If f > 1 would be needed, f = 1 and all exposures are scaled down until capital = 1
(feasibility cap). Weights are always ≥ 0 and sum ≤ 1 (cash residual).

**Trading:** decision dates = the core's decision dates ∪ L-change dates; decide at close t, fill at the open
of t+1 (vector engine, band 0.002, `max_gross` 1). Between decisions holdings drift (the funds reset daily
internally, the 1× legs don't).

| Parameter | Value | Source |
|---|---|---|
| σ* (vol target) | 20% | a bit above SPY's long-run vol (≈ 15–19%); ≈ 0.4–0.5 Kelly (§2) |
| Gross cap | 2.5× | caps a 1987-style day at ≈ −2.5 × the core's equity loss; above Reg T 2.0 (no margin used) |
| Vol window | 63 sessions (min 42) | one quarter: between B1's 20 days and the allocator's 252; fast enough to de-lever inside a quarter (Harvey et al. 2018 vol-targeting uses 1–3 month estimates) |

Inherited (not free): the core (frozen R4-1), the 0.10 band (B1), the 5-bps internal simulation (R5-X1), the
fund table, the 0.50% swap spread (a cost assumption fixed now, never estimated).

- Costs: **10 bps** (gate) on every trade, funds included; 5 and 20 bps reported.
- Code path: `strategies/round7.py::CoreGrowth` (registered `core_growth`); fund series
  `data/levered.py`; runner `scripts/round7_growth.py --log` (one run per window).

## 5. Plateau test (±25%)
Each free parameter at ×0.75 and ×1.25, others at default, PRE_DEV 1993–2015, 10 bps: σ* 15% / 25%, gross cap
1.875 / 3.125, vol window 47 / 79. Logged `kind="plateau"`. σ* and the cap are risk-scale knobs, so the
neighbors are **not** held to the CAGR bar (a lower vol target is meant to earn less). **Pass requires every
neighbor to clear the two risk-adjusted bars**: excess-of-T-bill Sharpe ≥ SPY's and max DD no worse than SPY's.

## 6. Primary metric
CAGR vs SPY buy-and-hold on PRE_DEV 1993-01-29 → 2015-12-31 at 10 bps, same dates. Secondary: Sharpe (rf = 0 and
excess of T-bills), vol, max DD, per-year table, mean / max gross, mean L, fund weight, turnover.

## 7. Pass bars (all must hold; decided now)
On **PRE_DEV 1993-01-29 → 2015-12-31, 10 bps**:
1. CAGR ≥ SPY's CAGR + 2.0 pp.
2. Excess-of-T-bill Sharpe ≥ SPY's.
3. Max DD no worse than SPY's (|DD| ≤ |SPY DD|).
4. Carver speed limit at 10 bps, `basis="excess"` vs SPY (it's an excess-return claim): cost ≤ ⅓ × 0.75 ×
   pre-cost Sharpe.
5. Plateau (§5): all 6 neighbors clear bars 2 and 3.

On **international 2000-01-03 → 2022-12-30, 10 bps** (7 country ETFs EWJ/EWG/EWU/EWC/EWA/EWL/EWQ in place of
SPY in the B1 and R3-1 sleeves, `SymbolSwap`, as in the R4-1 gates; the trend sleeve and its funds unchanged;
cash = US T-bills; USD view). The country leg is levered through a **synthetic 2× daily fund of that country
ETF** (fee 0.95% + 0.50% swap spread), because only Japan has a real one (EZJ); this tests the economics, not
an investable product, and is labeled so:
6. CAGR > that country's buy-and-hold CAGR in ≥ 5 of 7.
7. Max DD no worse than buy-and-hold's in ≥ 5 of 7.

**Reported, not bars** (template bars that don't fit a levered-return claim, plus §0's required gates):
Hansen SPA vs SPY on excess returns over the family (center + 6 plateau neighbors) and vol-matched; PSR of
excess vs SPY; DSR with N = full registry; Harvey-Liu haircut; Sharpe at 20 bps.

**Deep history 1970–1992 (evidence, report only, with a reading rule decided now):** monthly proxy. The R4-1
core proxy's monthly returns (`scripts/robustness_gates.deep_history`), levered monthly: L_m = min(σ* /
σ̂_12m, 2.5), σ̂ from the trailing 12 monthly returns (min 6) × √12 (63 days can't be estimated monthly), set at
month-end t for month t+1; r = L·r_core − (L − 1)·r_cash − (L − 1)⁺ × (0.50% + 1.0%/2)/12 (spread plus a 1.0%
fee on the ≈ ½ of capital the funds take per unit of extra exposure at 3×), 10 bps on |ΔL|. Treating the
whole core as risky caps L conservatively (the daily rule's gross cap applies to the risky part only). Reading:
"consistent" iff CAGR > market and excess Sharpe ≥ market's; otherwise disclosed as a limitation.

**DEV 2016-01-04 → 2022-12-30, 10 bps:** report only (seen for the core and R5-X1).

**Stress rehearsal (report, not logged):** 1980–2022 longhist from the first active decision, 5 bps:
- episode returns, max DD and worst day for 1987 (1987-08-25 → 12-04), 2008 GFC (2007-10-09 → 2009-03-09),
  COVID (2020-02-19 → 03-23), 2022 (2022-01-03 → 2022-10-12), vs SPY and the unlevered core; gross and L at
  each start;
- **worst single day** over 1980–2022, and the bound: with no margin, the maximum loss is the capital; a
  one-day loss is bounded by Σ_i weight_i × min(1, m_i × asset fall);
- correlated one-day shock (SPY/EFA −8%, TLT −5%, IEF −3%, GLD −5%, DBC −6%; each fund at m × its leg's move)
  on the 60 quarterly base dates 2008-01 → 2022-10;
- block-bootstrap Monte Carlo (10,000 paths, 21-day blocks): **1-year 1-in-100 (p99) max drawdown**, vs SPY.

## 8. Data windows
- longhist (Yahoo + FRED DTB3, `extend=True` proxies), leveraged funds per §4, cash = `CASH`. Weights causal
  on data ≤ the window end; evaluation from the window's first session with a forced initial decision.
- **PRE_DEV:** 1993-01-29 → 2015-12-31, run once (gate + plateau).
- **International:** 2000-01-03 → 2022-12-30, once.
- **Deep history:** 1970-01 → 1992-12, once (report).
- **DEV:** 2016-01-04 → 2022-12-30, once (report).
- **Holdout:** not touched (§0).

## 9. Track
Confirmation candidate without a holdout. **If every bar passes:** paper slot 5 "growth" (`config/paper_slots.yml`,
keys `ALPACA_PAPER5_*`) and the virtual list, ≥ 3 months of forward paper before any live proposal. Live needs
Jeff's go-ahead on real money, and leveraged ETFs are a risk policy he should explicitly accept then (they are
not margin, but they are leverage). **If any bar fails:** no paper, no variants run; the write-up proposes (does
not run) the best alternative.

## 10. Trial accounting
PRE_DEV center @10 (`robustness_predev`) + @5 and @20 (`stress`) = 3; plateau 6 (`plateau`); international 7
(`robustness_intl`) + US reference 1 (`robustness_intl`); deep history 1 (`robustness_deephist`); DEV 1 (`dev`).
**19 trials.** Comparators re-run for saved returns (unlevered core on PRE_DEV @10, DEV @10) = 2 `rerun`.
Stress rehearsal and the synthetic-vs-actual data check are not logged.
