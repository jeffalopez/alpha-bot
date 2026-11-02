# Pre-registration: SB "super bot" combinations SB-1 / SB-2 / SB-3 (CONFIRMATION-candidate track, no holdout look)

Registered: 2026-11-02 (UTC), **before any run of any member of this family** (no `superbot_*` row exists in
`research/trials.csv`; registry N = 523 by `trial_stats()` at registration). This file has **no runner
front-matter on purpose** (as P7): `research/runner.py` only knows the `longhist` / `alpaca_universe` sources and
cannot build the daily small-cap-value sleeve from Ken French data, splice the leveraged funds, or run one family of
members plus components as one SPA set. The family is run by `scripts/superbot_2026_11.py`, which applies the
runner's rules itself: it refuses unless this file, the script and `strategies/superbot.py` are committed and clean;
it records this file's sha256 in `research/prereg_runs.csv` on the first run (any later edit → refused; re-runs are
logged `kind="rerun"`); it sets `ALPHA_BOT_RESEARCH_ONLY=1`; every loader refuses ≥ 2023-01-01. It reuses the
runner's own `evaluate_window` / `daily_metrics` (same metrics, same speed limit) and `validation.spa_test`.

## ⚠️ 0. Disclosure: every component has been seen on every window used here

Jeff's goal (2026-11-02): one combined "super bot" that could eventually trade real money. This family asks whether a
combination of components that **individually passed** beats SPY risk-adjusted after costs with smaller drawdowns,
and whether it is a better real-money candidate than slot5 (`core_growth`) or slot8 (`core_portfolio`) alone.

**Results already seen (so the reader can discount):** R4-1 `core_portfolio` on PRE_DEV 1993–2015, DEV, 1970–92
proxy, international and holdout look #2 (failed narrowly); R7-1 `core_growth` on PRE_DEV (CAGR 11.1% vs SPY 8.9%,
excess Sharpe 0.494 vs 0.407, max DD −46.0% vs −55.2%), DEV (12.7% vs 11.6%, 0.660 vs 0.613, −29.1% vs −33.7%),
international, 1970–92; C2 `b1_gold` 2005–2015 and DEV; SCV-1 (French monthly 1926–2015 and DEV 2016–22, flat on
DEV), SCV-INTL (FAIL narrowly). **No combination below has ever been run.** Because the components' paths on
PRE_DEV and DEV are known, a PASS here can earn at most grade **B** (no unseen data); forward paper is the only
out-of-sample test. The holdout (2023-01-01 →) is **not touched in any form** (ISSUES.md decision 2026-11-01: no
more holdout looks for the vol-target/trend family, of which every member here is a part).

## 1. Hypothesis
Composing already-passed components, with weights fixed in advance from their own registered parameters, improves
on the parent book: (SB-1) tilting 25% of the growth book's S&P 500 exposure to small-cap value adds the
small-value premium (≈ +0.25 × 3–4 pp/yr on the tilted exposure, SCV-1) to `core_growth`; (SB-2) a 20% gold sleeve
adds a low-correlation diversifier to `core_portfolio` the way it did to B1 (C2: +0.12 Sharpe); (SB-3) both
together, levered to the same 20% vol target as `core_growth`. Each member beats SPY on excess-of-T-bill Sharpe with
a shallower max drawdown on PRE_DEV 1993–2015 **and** DEV 2016–2022 at 10 bps, **and** beats its parent's excess
Sharpe on both windows. **Prior: weak.** The SCV premium was ≈ 0 after 1993 in daily-tradable terms (t 1.45, DEV
flat), gold has no agreed premium (Erb-Harvey 2013) and is idle in our daily data before 2004-11; the family SPA
(vol-matched) for `core_growth` alone was p ≈ 0.15–0.16, so the SPA bar is the likely failure.

## 2. Causal mechanism: who pays us, and why
- **Small-cap value** (SB-1, SB-3): the value/size risk premium, paid by investors who avoid distressed, illiquid,
  unglamorous firms (Fama-French 1993; Davis-Fama-French 2000) [B]; decayed after publication (McLean-Pontiff 2016,
  RESEARCH.md conclusion 9) [A]. Our own SCV-1: +1.22 pp/yr 1926–2015 (t 3.3), +0.88 post-1993 (t 1.45).
- **Gold** (SB-2, SB-3): no cash-flow premium; a crisis/inflation diversifier with near-zero equity correlation
  (Erb-Harvey 2013 [B]). The payer, if any, is the investor who needs equity-crash insurance. C2's gain was
  diversification (lower vol, same return), not return.
- **Leverage aversion** (SB-1, SB-3, inherited from R7-1): leverage-constrained investors overpay for equity beta
  (Frazzini-Pedersen 2014 [B]); a higher-Sharpe base levered through daily-reset funds earns more per unit of risk.
- Why it could fail: the SCV premium is gone or negative in 1993–2022 (it was −0.5 pp/yr in 2006–15); SCV's ≈ 1.3×
  market beta deepens equity crashes (SCV-1 median bear DD ratio 1.08); gold's 2011–15 bear (−45%); the core already
  holds gold through its trend sleeve, so a static gold sleeve may only dilute the core's crash protection; more
  capital in 1× legs (SCV, gold before UGL) leaves less room for the funds and can bind the feasibility cap.
- No conditioning on outcomes: every weight uses data ≤ t; the tilt and gold shares are the components' own
  registered values, not estimated here.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | SCV 7/9 decades 1926–2015 (SCV-1) [B]; core Sharpe edge 1970–2022 (R4-1 gates) [B]; gold: one secular cycle (C2) [C] |
| Pervasive | SCV positive in 4/4 international regions 1990–2015 but pooled t 1.96 (SCV-INTL, FAIL narrowly) [B]; core 7/7 countries on Sharpe [B] |
| Robust | Plateau ±25% on both free parameters (§5) |
| Investable | Live vehicles exist: SPY/IVV + UPRO, AVUV or IJS (SCV, no leveraged SCV fund exists), GLD + UGL, EFA + EFO, IEF + TYD, TLT + TMF, DBC, BIL; speed limit (§7) |
| Intuitive | §2 |

## 4. Exact spec (frozen)
Code: `src/alpha_bot/strategies/superbot.py` → `SuperbotCore` (registered `superbot_core`, unlevered) and
`SuperbotGrowth` (registered `superbot_growth`, a `CoreGrowth` whose base is a `SuperbotCore`). **No new signal
logic:** both compose existing registered pieces only (`CorePortfolio` R4-1, `drifting_two_sleeve_fraction` C2,
`CoreGrowth` R7-1's leverage/fund split, SCV-1's tilt share).

**Composed base `SuperbotCore(tilt, gold_share)`**, on the panel [SPY, EFA, IEF, TLT, GLD, DBC, SCV, cash]:
1. Core weights w = `CorePortfolio(cash, fdm = R3_1_FDM)` (R4-1, unchanged) on [SPY, EFA, IEF, TLT, GLD, DBC, cash].
2. **SCV tilt** (if tilt > 0): on every row where SCV has a price, move `tilt` × w[SPY] from SPY to SCV (the core's
   SPY *signals* are unchanged; only the vehicle for 25% of its S&P exposure changes). Between decision dates the
   SPY/SCV split drifts; it is reset to 75/25 at every decision date of the base.
3. **Gold sleeve** (if gold_share > 0), C2's mechanics exactly: the tilted core is sleeve A at 1 − gold_share, GLD
   is sleeve B at gold_share; capital fractions drift with each sleeve's returns (sleeve A = the tilted core's own
   causal simulated returns, `round3._simulate`, 5 bps) and are reset at every month-end close and whenever A's
   fraction drifts > 5 pp (`drift_band` 0.05) from target. Before GLD has a price, the base is sleeve A alone.
4. Decision dates = the core's decision dates ∪ the gold resets.

**Members**

| Member | Strategy | Parent (bar B3/B4) | Live vehicles |
|---|---|---|---|
| **SB-1** growth + SCV | `SuperbotGrowth(tilt=0.25, gold_share=0)` | `core_growth` (slot5) | R7-1's + AVUV (or IJS) 1× |
| **SB-2** core + gold | `SuperbotCore(tilt=0, gold_share=0.20)` | `core_portfolio` (slot8) | R4-1's (GLD is already one) |
| **SB-3** growth + SCV + gold | `SuperbotGrowth(tilt=0.25, gold_share=0.20)` | `core_growth` (slot5) | R7-1's + AVUV 1×; gold via GLD/UGL |

`SuperbotGrowth` = R7-1 `CoreGrowth` unchanged (σ* = 20%, gross cap 2.5, 63-session vol window, min 42, 0.10
relative band, fund table `data/levered.FUNDS`, fund split `growth_weights`) applied to the composed base instead of
the bare core: σ̂ is the vol of the composed base's own causal simulated returns, so the vol target absorbs SCV's
higher vol. SCV has no leveraged fund (none exists), so it is a 1× leg (like DBC): it takes capital and the other
legs' funds carry more of the leverage; if they can't, R7-1's feasibility cap scales the book down.

**Leveraged funds: exactly as R7-1** (`scripts/round7_growth.growth_data`): actual Yahoo total-return bars from each
fund's inception, synthetic daily-reset before (fee + 0.50%/yr swap spread over T-bills on the borrowed part), actual
used only if its daily correlation with the synthetic twin is ≥ 0.95 (so EFO and TYD are synthetic throughout).

**Small-cap value sleeve "SCV" (research data):** Ken French `6_Portfolios_2x3_daily`, value-weighted **SMALL HiBM**
(the SCV-1 sleeve, daily version), minus SCV-1's own frictions applied daily: 0.25%/yr fund fee (= AVUV's ER) plus
SCV-1's internal trading cost 2 × 0.30 one-way turnover × (75 bps per side before 1997, 50 from 1997, 37 from 2001)
per year, spread over sessions by calendar days / 365. Close = the net index chained on the longhist (Yahoo SPY)
calendar (a French date missing from the panel compounds into the next panel date); **open = previous SCV close ×
(SPY open / SPY previous close)** (SPY's overnight gap stands in for SCV's; the engine fills at the next open). The
French sleeve is used on every window (as SCV-1 did) so the windows are comparable; AVUV (2019-09) is too short and
IJS (2000-07, S&P 600 value) is a different index. A data check (not a bar) reports correlation, tracking error and
the return gap of the French sleeve vs IJS (2000-08 → 2022) and AVUV (2019-10 → 2022) on daily and monthly returns.
GLD has no daily proxy before 2004-11-18 (`longhist.PROXIES`), so the gold sleeve (and the core's gold leg) is idle
before then; a 2005–2015 sub-period is reported for the gold members.

**Components (comparators, the SPA family and the "better than slot5/slot8" question; logged at their usual kinds):**
`core_portfolio` (R4-1, slot8), `core_growth` (R7-1, slot5), `b1_gold` (C2), and the SCV-1 tilt as a daily book
"scv_tilt" = 75% SPY + 25% SCV, reset to 75/25 at every month-end (FWD-0 `fwd0_scv_avuv`'s rule). LAB-TME (TLT
month-end) is **excluded**: it passed as exploration but fails the Carver speed limit (0.49 vs 0.24 SR/yr at 10 bps),
is a short-horizon timing lab, not a book component, and its live auction costs are unmeasured. Nothing that FAILED
its own bars is included (B1 alone failed holdout #1 and is only inside the core and C2; R6-1, P7 stacks, R5-1, A1,
R2-1, SM-1, TM-1, RONI-1, SCV-INTL's international variant are all excluded).

**Not run (and why):** a "risk-parity blend of `core_growth` and B1 + gold at SPY's vol" is **dropped**: `core_growth`
already holds B1 (40% risk budget of its core) and gold, so the blend would double-count B1, whose own crash
protection is grade C (≈ 0.85× the market); equal-risk comparison is provided instead by the vol-matched SPA and a
report-only "CAGR at SPY's vol" for every run (below). DEEPHIST (1970–92) and INTL are **not run**: the core's deep
history is a monthly proxy with no SCV/gold daily legs, and the international core test uses country ETFs with no
small-value counterpart; building those proxies is new data work, not a composition. This is a limitation.

| Parameter | Value | Source |
|---|---|---|
| `tilt` (share of S&P exposure moved to SCV) | 0.25 | SCV-1's registered tilt (prereg `explore_scv1_smallvalue_tilt.md`) |
| `gold_share` (gold sleeve capital) | 0.20 | C2's registered `1 − b1_share` (prereg `round2_b1_gold.md`) |

Inherited (not free): R4-1 core, R7-1's σ*, cap, vol window, band and funds, C2's 5 pp drift band and month-end
resets, SCV-1's fee and internal-cost schedule. **Free parameters: 2** (≤ 3 across the family).

- Costs: **10 bps** per side on every trade (gate), 5 and 20 reported; leveraged-fund fees and financing inside the
  fund returns as in R7-1.
- Runner: `PYTHONPATH=src:scripts .venv/bin/python scripts/superbot_2026_11.py --log` (one run).

## 5. Plateau test (±25%)
PRE_DEV, 10 bps, one parameter at a time: SB-1 tilt 0.1875 / 0.3125; SB-2 gold 0.15 / 0.25; SB-3 tilt 0.1875 /
0.3125 and gold 0.15 / 0.25. **8 neighbours**, logged `kind="plateau"`. Pass requires every neighbour of a member to
clear that member's bars B1, B2 and B3 on PRE_DEV.

## 6. Primary metric
Excess-of-T-bill Sharpe vs SPY buy-and-hold (same dates, same costs) on PRE_DEV 1993-01-29 → 2015-12-31 and DEV
2016-01-04 → 2022-12-30 at 10 bps. Secondary (all reported): CAGR, vol, max DD, worst calendar year, PSR of excess vs
SPY, DSR with N = the whole registry (`trial_stats()` after logging), Sharpe (rf = 0), turnover, mean leverage,
"CAGR at SPY's vol" (the run's T-bill excess return rescaled to SPY's vol and financed at T-bills; report only).

## 7. Pass bars (all must hold for a member; decided now)
At 10 bps:
- **B1** excess-of-T-bill Sharpe > SPY's, on PRE_DEV **and** on DEV.
- **B2** max DD shallower than SPY's (|DD| < |SPY DD|), on PRE_DEV **and** on DEV.
- **B3** excess-of-T-bill Sharpe > the parent's (same window, same costs), on PRE_DEV **and** on DEV.
- **B4** max DD no more than 2.0 pp deeper than the parent's, on PRE_DEV **and** on DEV.
- **B5** Carver speed limit at 10 bps on PRE_DEV: `basis="excess"` vs SPY for SB-1/SB-3 (an excess-return claim,
  as R7-1), `basis="absolute"` for SB-2 (a risk-reduction book, as R4-1).
- **B6** Hansen SPA vs SPY on PRE_DEV 10 bps, `excess_matrix(mode="vol_matched_rf")` (leverage financed at T-bills),
  over the **whole family**: 3 members + 8 plateau neighbours + the 4 components (15 series): p(SPA_c) ≤ 0.10.
- **B7** plateau (§5).
- **B8** excess-of-T-bill Sharpe > SPY's at 20 bps on PRE_DEV.

**Reported, not bars:** SPA on DEV (same family) and in `excess` mode; PSR(excess vs SPY) (a levered book's
excess-vs-SPY PSR mixes risk and skill; an unlevered one is below SPY on return by design); DSR with N = full registry
(≈ 0 for every ETF candidate at N ≈ 500; a DSR bar would be a foregone fail, which is itself the honest headline);
5 bps; 2005–2015 sub-period; crash episodes (2000–02, 2008, 2020, 2022); per-year table; SCV data check.

**Reading rule (decided now):** a member that passes every bar is a better *paper* candidate than its parent and goes
to the virtual forward list from 2026-10-30 (never a live slot change); it is **not** a better *real-money* candidate
until it beats its parent in forward paper, because B3 on seen windows is weak evidence. A member that fails B6 only
is reported as "not distinguishable from luck across the family" (grade C), with no paper.

## 8. Data windows
- longhist (Yahoo + FRED DTB3, `extend=True` proxies) + funds per R7-1 + SCV per §4; cash = `CASH`. Weights causal on
  data ≤ the window end; evaluation from the window's first session with a forced initial decision.
- **PRE_DEV:** 1993-01-29 → 2015-12-31 (gate). **DEV:** 2016-01-04 → 2022-12-30 (gate).
- **Holdout:** not touched (§0).

## 9. Track
Confirmation candidate without a holdout. PASS → virtual forward test (`config/paper_slots.yml` `virtual.strategies`,
start "2026-10-30", live vehicles AVUV/BIL) if the virtual runner can run it; ≥ 3 months forward before any proposal;
live needs Jeff's go-ahead on real money. FAIL → no paper, no variants run; the write-up says which bar failed.

## 10. Trial accounting
Members: PRE_DEV @10 (`robustness_predev`) + @5, @20 (`stress`) = 9; DEV @10 (`dev`) + @20 (`stress`) = 6;
plateau 8 (`plateau`). Components on PRE_DEV @10 and DEV @10 = 8 (`robustness_predev` / `dev`; exact duplicates of
earlier rows collapse under `trial_stats()`). **31 rows, 23 new member configurations.** The SCV data check is not
logged.
