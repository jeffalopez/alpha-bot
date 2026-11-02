# Pre-registration: EAP-1 `eap_8k_window` (EXPLORATION track)

Copy of `research/prereg/TEMPLATE.md`, filled in and **committed alone before the first run**. Nothing below may
change after a result is seen. Amendments are allowed only before any result, must be dated, and may only make the
bars stricter. (Hand-run script like TM-1/E-PEAD8K, not the YAML runner: the runner has no way to feed the
predicted-date table to a top-500 strategy. No front-matter block for that reason.)

Registered: 2026-11-02, before any results. Results seen so far for this idea: **none**. Related, already seen
on the same DEV top-500 panel: E-PEAD8K (drift *after* the 8-K Item 2.02, 2016–22; FAIL), which used the same
realized announcement dates for a different window and signal. Nothing about returns *before/around predicted*
announcement dates has been computed in this repo (grep of `research/` and `trials.csv`, 2026-11-02).

## 1. Hypothesis
Among point-in-time top-500 US stocks, holding the names whose earnings announcement is **predicted** (from the
prior year's same-quarter 8-K Item 2.02 date) to fall inside the next ~2 weeks earns a positive abnormal return
vs SPY: event-time mean net abnormal return over the predicted window > 0 with month-clustered t ≥ 2.0, and a
long-only daily portfolio of those names (SPY when there are few) has PSR(excess vs SPY) ≥ 0.80 on DEV after
costs. Expected size if the premium survives on large caps after 2016: excess ≈ +2 to +6 %/yr before costs; if it
has decayed like most anomalies (McLean-Pontiff): ≈ 0 and costs make it negative.

## 2. Causal mechanism: who pays us, and why
- **Story.** (i) Risk: announcements resolve firm and market-wide earnings news, so announcers carry priced
  systematic risk in that window (Savor & Wilson 2016). (ii) Attention / buying pressure: announcements draw
  retail attention and buying, pushing prices up into and through the event (Frazzini & Lamont 2007; Barber &
  Odean 2008). Barber, De George, Lehavy & Trueman (2013) find the premium in 9 of 20 countries, linked to the rise
  in idiosyncratic volatility at announcements.
- **Other side:** investors who sell into the event or stay away from event risk (risk story), and the
  attention-driven buyers who buy late at elevated prices (behavioral story).
- **Why it may be gone:** published since the 1980s–2007; cheap to trade for large caps; McLean-Pontiff decay.
  Costs: the portfolio turns over almost completely every ~2 weeks.
- **No post-outcome conditioning:** the decision uses only the prior year's realized announcement session; the
  current quarter's actual 8-K date is never used for trading (it is used only for a descriptive "oracle" table
  and a prediction hit-rate, both labeled as not tradeable).

## 3. Berkin-Swedroe criteria (each: evidence + source)
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Frazzini-Lamont (2007, NBER w13090, abstract read): "appears consistently since 1927"; 7–18 %/yr for monthly strategies [B: gross, in-sample]. Savor-Wilson (JF 2016): announcers earn ≈ 9.9 %/yr abnormal [B, abstract]. |
| Pervasive | Barber et al. (JFE 2013): 9 of 20 countries significant [B, abstract]. |
| Robust | Monthly (F-L, S-W) and daily-window versions; F-L: "not only confined to the three-day window", "lasts about 20 days" [B]. Plateau below. |
| Investable | F-L: "strong in large capitalization stocks". Turnover is high (≈ 20–25 full turns/yr): speed limit below decides. |
| Intuitive | §2. |

## 4. Exact spec (frozen)
- **Window:** DEV, 2016-01-01 → 2022-12-30 (positions decided ≤ 2022-12-29, evaluated to the last DEV session).
  Code refuses any panel or event past 2022-12-31 (`HoldoutViolation`). 2015 8-K **dates** (no prices) are read
  only to predict 2016 announcements.
- **Universe:** point-in-time top-500 v2 (`load_universe(500, tag="v2")`, dq1 fixes, −30 % delisting haircut),
  the A1 / TM-1 panel. A name is eligible for a window if it is in the universe at the **entry decision close**.
- **Realized announcement sessions:** every `8-K` (not 8-K/A) with Item 2.02 in the submissions JSON of every
  CIK (with predecessors, `edgar.cik_history`) mapped to a universe instrument (TM-1 `cik_chains`), accepted
  2015-01-01 → 2022-12-31; acceptance time = submissions-JSON `acceptanceDateTime` (UTC → Eastern); d0 by
  `events.announcement_sessions` (pre-09:30 on a session → that session, else the next session; NYSE rule
  calendar); `events.dedupe_announcements` (one per issuer-d0, then ≥ 30-day gap). No universe filter at d0.
- **Predicted date** for the next year: **P = the first NYSE session ≥ d0_prev + 364 calendar days** (52 weeks:
  same weekday), for every realized event d0_prev. CIK → instrument at P (instrument listed on P, TM-1 mapping
  with spans). Nothing from the current quarter is used.
- **Holding window** (decision rows; the engine fills row t at the open of t+1): rows from session P − pre − 1
  (entry decision close) through session P + post, so the name is held from the open of P − pre to the open of
  P + post + 1 (covers an after-close announcement on P and its reaction day). Sessions counted on the NYSE rule
  calendar (known in advance; no data dependence). A name is dropped from a row if it has no close that day.
- **Weights:** n = names in window on row t; each gets 1 / max(n, 30); **SPY** gets the rest (1 − n / max(n, 30)).
  The 30-name floor is a structural diversification constant (not tuned, not a free parameter; no other value
  is run). Daily rebalance, band 0.2 % (run_dev default). Long only, no leverage.
- **Free parameters (2):**

| Parameter | Value | Source |
|---|---|---|
| pre (sessions before P) | 10 | Frazzini-Lamont: premium "lasts about 20 days" (≈ 2 weeks of sessions around the date) and "not only the three-day window" |
| post (sessions after P) | 1 | the reaction session of an after-close announcement; d0 convention of E-PEAD8K |

- Costs: 5 bps base per side; stress 10 and 20 bps flat; plus the per-name range spread model used for the
  top-500 in TM-1 (`costs.range_cost_bps`, k 0.10, window 21, floor 5 bps).
- Code: `src/alpha_bot/strategies/explore_eap.py::EapWindow`, `scripts/explore_eap_8k.py`.

## 5. Plateau test
pre ∈ {8, 12} (×0.75/×1.25 rounded) at post 1; post ∈ {0, 2} at pre 10 (×0.75/×1.25 of 1 round back to 1, so
the integer neighbors are used). 4 neighbors + base = the SPA family (5 configs). Each neighbor must have
PSR(excess) ≥ 0.70.

## 6. Primary metric
PSR of daily excess-over-SPY returns of the base portfolio at 5 bps, SPY total return on the same dates.

## 7. Pass bars (all must hold; decided now)
1. **Event-time screen (before the portfolio):** over all predicted windows of eligible names, the abnormal return
   (stock − SPY, close(P−pre−1) → close(P+post), compounded each) net of 10 bps round trip has mean > 0 and
   CR1 month-clustered t ≥ 2.0 (`backtest.events.clustered_t`), n ≥ 2,000.
2. PSR(excess vs SPY) ≥ 0.80 (base, 5 bps).
3. DSR > 0.95 with N = the full registry (`trial_stats()`).
4. Hansen SPA (excess, stationary bootstrap, 5,000 draws) over the 5-config family: p_c ≤ 0.10.
5. Carver speed limit at 10 bps, basis excess: pass.
6. Harvey-Liu BHY-haircut excess Sharpe > 0 (`validation.summarize`).
7. Sharpe (excess of T-bills) > SPY's at 20 bps.
8. CSCV PBO < 0.5 over the 5 configs.
9. Every plateau neighbor PSR(excess) ≥ 0.70.
- Descriptive (no bar): same portfolio vs the equal-weight top-500 (EW tilt check: the window names are EW, so
  part of any edge vs SPY can be the EW/size tilt); per-year table; prediction hit rate (|actual d0 − P| ≤ 3
  sessions); "oracle" event-time table on *actual* d0 (not tradeable); spread-model run.

## 8. Data windows
- **DEV only.** **PRE_DEV is not possible with free data here:** Alpaca bars start 2016 and EDGAR's 8-K Item 2.02
  only exists from Aug 2004 (no free point-in-time pre-2016 stock panel with survivorship-correct membership in
  this repo). INTL/DEEPHIST: no free announcement dates. So even a PASS is grade **C** (DEV seen, one window)
  and can only become a virtual forward test plus a new confirmation pre-registration.
- Holdout: not touched.

## 9. Track
**Exploration.**

## 10. Trial accounting
Registry rows: `eap_8k_window` base @5 (exploration), 4 plateau neighbors @5 (plateau), base @10, @20 and @spread
(stress), plus one event-time screen row (exploration, no Sharpe) = **9 rows**. Nothing else is varied.

Sources: Frazzini, A. & Lamont, O. (2007), "The Earnings Announcement Premium and Trading Volume", NBER w13090
(abstract, aqr.com, read 2026-11-02). Savor, P. & Wilson, M. (2016), "Earnings Announcements and Systematic Risk",
JF 71(1) 83–138 (abstract). Barber, B., De George, E., Lehavy, R. & Trueman, B. (2013), "The earnings announcement
premium around the globe", JFE 108(1) 118–138 (abstract). McLean, D. & Pontiff, J. (2016), JF.
