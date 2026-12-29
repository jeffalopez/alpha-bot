# Pre-registration: FWD-TURN, core with a dynamic-speed trend sleeve (forward only, virtual twin)

**Registered 2026-11-30** (Claude), under ISSUES.md Decision 2026-11-24 (forward-only, simulated, pre-registered tests
may be added any time: no orders, no real money, no backtest selection). This file is committed **before** any code,
any data run and the `virtual.strategies.fwd_turn_core` entry. It supersedes the draft
`research/prereg/draft_20261130_fwd-turn.md` (deleted in this commit; it is in git history), from
[beat-spy-levers-2026-11](../topics/beat-spy-levers-2026-11.md) §2.2 / §4.2. Changes from the draft: the formulas were
checked against the authors' own derivation (§4, "Verification"); the estimation procedure, its data and the
small-sample rule are stated exactly; the ledger is named `fwd_turn_core`; the clock is a date; one power figure is
corrected (§6). No bar was loosened. Nothing below may change after day 0; an amendment before day 0 must be dated and
may only make the bars stricter.

**For Jeff, in plain English (5 lines):**
1. The core book's trend part asks each month "is this fund trending up?" using an average of 1-, 3-, 6- and
   12-month returns. A 2023 study (Duke/Research Affiliates) found that this kind of fixed blend loses money right
   after trends turn, which has happened more often since 2009, and that a smarter rule fixes much of it.
2. We run a pretend copy of the core whose trend part uses that rule (adapted to "own it or hold cash"), next to the
   real core's pretend copy. Nothing is tuned on our own past results.
3. After two years we check whether the copy beat the core by more than luck, with no deeper fall.
4. Honestly, two years is short: even if the idea works, it will most likely read "not proven" (§6).
5. Cost: a small new sleeve option and one more ledger (about a second a day); no paid data.

## 0. Results seen so far

Goulding-Harvey-Mazzoleni (GHM) JFE 2023 / FAJ 2023 (gross, long-short, US equity 1926–2018 and 43 futures 1990–2022).
Our own: the core and its trend sleeve on PRE_DEV/DEV, trend-def-12m (12-month-only sleeve: better PRE_DEV, worse
DEV, ❌ narrow), core-tranche, the `core_portfolio` virtual ledger since 2026-10-30. **No dynamic-speed sleeve has
ever been run** on any data, and no state-conditional return of our assets has been looked at. The mixing weights
(§4) are estimated once on ≤ 2022 history after this file is committed: parameter *estimation* by the paper's formula,
one shot, no variants, no strategy return computed.

## 1. Hypothesis

`fwd_turn_core` (R4-1 `core_portfolio` with the dynamic rule in its trend sleeve) earns more than the
`core_portfolio` ledger over two forward years, with no deeper drawdown: one-sided Newey-West t of the paired daily
difference ≥ 1.28. Expected size: +0.0 to +0.4 pp/yr (the trend sleeve is ≈ ⅓ of the core's risk; the published gain
is long-short and gross). Prior: weak (C+).

## 2. Mechanism

Slow trend reacts late at turning points; fast trend gives false alarms. When they disagree (correction: 12-month up,
2-month down; rebound: the reverse), each asset's own history says which to trust and by how much (GHM Proposition 5:
the Sharpe-maximizing state-conditional speed). Who pays: the same slow-moving and constrained investors who pay trend
followers in general, plus the post-turning-point returns a static blend gives back. Why it could fail: the long-only
version loses the short side where much of the published gain sits; 6 ETFs give far less breadth than 43 futures;
turning points may revert to pre-GFC frequency (then static and dynamic converge); the estimated weights may be noise.

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | US equity 1926–2018 (JFE WP), futures 1990–2022 incl. the post-GFC weak-trend decade (FAJ 2023) [B] |
| Pervasive | 43 futures across 4 asset classes [B]; international equity indices in the JFE paper [B, WP read] |
| Robust | causal mixing weights; formula-derived, no free parameter tuned [B]; never tested long-only [C] |
| Investable | same 6 ETFs, same month-end schedule as the running sleeve |
| Intuitive | §2 |

## 4. Exact spec (frozen)

- **Base:** `core_portfolio` exactly as the `core_portfolio` virtual entry (cash BIL, R3-1 FDM frozen), B1 and R3-1
  sleeves, budgets 40/20/40, `CORE_ALLOCATOR` unchanged. **Only the trend sleeve's on/off rule changes**; the 63-session
  inverse-vol base weights, the asset list (SPY, EFA, IEF, TLT, GLD, DBC), the month-end decision sessions
  (`library.month_end_decisions`), the cash remainder and next-open fills are unchanged.
- **Signals** at each decision close t, per asset, as excess returns over the cash asset with the running sleeve's
  own construction (`round3.trend_on`): x_S = (P_t/P_{t−252} − 1) − (B_t/B_{t−252} − 1), x_F the same over 42
  sessions (the FAJ paper's 12- and 2-month horizons). **State:** Bull if x_S ≥ 0 and x_F ≥ 0; Correction if
  x_S ≥ 0 > x_F; Bear if both < 0; Rebound if x_S < 0 ≤ x_F (GHM's ≥ 0 convention). A NaN signal makes the asset
  ineligible that day, as today.
- **Long-only position** (replaces `trend_on`): Bull 1; Bear 0; Correction clip(1 − 2·a_Co, 0, 1); Rebound
  clip(2·a_Re − 1, 0, 1). GHM's long-short weight is w = (1 − a)·w_SLOW + a·w_FAST with w ∈ {−1, +1}: after a
  correction (w_SLOW = +1, w_FAST = −1) that is 1 − 2a, after a rebound (−1, +1) it is 2a − 1; the long-only image is
  the positive part. Sleeve weight = inverse-vol base × position; the remainder is cash.
- **Mixing weights** (GHM JFE working paper Proposition 5, eqs. 22–23 = FAJ 2023 Appendix C, eqs. 8–10), per asset,
  with r = the asset's monthly excess return in the month after a month-end in state s:
  C = (F_Bu/F_BuBe)·AVG[r|Bu]/AVG[r²|BuBe] − (F_Be/F_BuBe)·AVG[r|Be]/AVG[r²|BuBe] (F = count of months, BuBe = Bull
  or Bear); **a_Co = ½·(1 − AVG[r|Co] / (C·AVG[r²|Co]))**; **a_Re = ½·(1 + AVG[r|Re] / (C·AVG[r²|Re]))**; each
  clipped to [0, 1].
  - *Verification (2026-11-30):* the signs were checked on the rendered equations of the authors' working paper
    (Garg, Goulding, Harvey, Mazzoleni, "Momentum Turning Points", version 2020-12-11, AEA 2021 preliminary program,
    https://benny.aeaweb.org/conference/2021/preliminary/paper/492Ds6fk, p. 29, eqs. 22–23: "1 −" for a_Co, "1 +"
    for a_Re, valid when E[r|Bu]P[Bu] > E[r|Be]P[Be]) and re-derived independently (maximize steady-state
    mean/√second-moment over the Correction and Rebound positions x_Co, x_Re: the first-order conditions give
    x_s = (B/A)·E[r|s]/E[r²|s] with A = E[r|Bu]P[Bu] − E[r|Be]P[Be], B = E[r²|BuBe]P[BuBe], i.e. 1/C; x_Co = 1 − 2a_Co,
    x_Re = 2a_Re − 1). The FAJ 2023 PDF (https://people.duke.edu/~charvey/Research/Published_Papers/P167_Breaking_bad_trends.pdf,
    p. 12) prints eq. (9) with "1 −", which contradicts its own stated intuition (positive returns after rebounds →
    a_Re > 0.5) and the working paper: a misprint; we follow the derivation. The published JFE version was not
    readable (paywalled); its formula is assumed equal to the working paper's (the 2023 FAJ text cites it with the
    same intuition). Detail: the topic file §2.2.
- **Estimation data and procedure (one shot, by the committed script `scripts/fwd_turn_alpha.py`):** daily
  total-return closes from `data.longhist.long_panels(["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "CASH"],
  end="2022-12-31", extend=True)` (Yahoo + FRED DTB3, the PRE_DEV data; proxies VFINX, VGTSX, VFITX, VUSTX before the
  ETFs' inception; GLD and DBC from their own inception; CASH = DTB3 T-bill index, standing in for BIL). Decision
  months = `month_end_decisions` on that panel. For each asset and each pair of consecutive month-ends (m, m+1) with
  both closes, both cash closes and both signals at m defined: state s_m from x_S, x_F at m (same code as the sleeve),
  r = (P_{m+1}/P_m − 1) − (CASH_{m+1}/CASH_m − 1). All pairs from each asset's first one through m+1 ≤ 2022-12-31
  (equal weight, AVG = sample mean, F = count). **Small-sample rule:** if any of the four states has < 12 pairs for an
  asset, or C ≤ 0 (the maximizer condition fails), that asset gets a_Co = a_Re = 0.5 (the no-information point; in
  the long-only map both turning-point states then hold cash, as GHM exclude the asset). No winsorizing, no
  shrinkage, no re-estimation.
- **Frozen constants:** the script writes the 12 values, the pair counts per state, C, and the SHA-256 of its monthly
  input table to `research/prereg/fwd_turn_alpha.json`; the same values are copied into the `fwd_turn_core` params
  (a test checks they are equal). They are **never re-estimated** (GHM re-estimate every 30 months; a two-year window
  would add at most one update, dropped for simplicity and disclosed).
- **Disclosed deviations from GHM:** long-only; 6 ETFs; signals are compounded session returns over 252/42 sessions
  (as our sleeve), not arithmetic means of 12/2 calendar-month returns; excess over T-bills; positions scaled by the
  sleeve's inverse-vol base, not equal-risk 10% vol; held as one sleeve of the core.
- **Free parameters: 0** (horizons and formula from the paper; holding rules from the running sleeve).
- **Clock:** day 0 = the **last NYSE session of the month in which the registering commit lands, not earlier than
  2026-12-31** = **2026-12-31** (decide at that close; first simulated fill 2027-01-04 open), entry `start:
  "2026-12-31"`, the FWD-LEAN convention. Sessions are counted after day 0. **Look 1 = session 252** (≈ 2028-01-03),
  **look 2 (final) = session 504** (≈ 2029-01-03); the session count on the runner's NYSE calendar binds.

## 5. Comparisons and verdict (evaluator written and tested on synthetic data before look 1)

- d_t = r_turn,t − r_core,t on the `fwd_turn_core` and `core_portfolio` virtual ledgers (same engine, bars, 5 bps),
  sessions 1…N after day 0 only. Statistic: one-sided Newey-West (lag 10) t of mean(d) > 0. Session 1 includes the
  twin's one-time entry cost; it stays in.
- **Look 1 (session 252): KILL only** if t ≤ −2.33. No PASS.
- **Look 2 (session 504): PASS** only if all hold: **S1** t ≥ 1.28 (α 0.10, family size 1); **D1** `fwd_turn_core`'s
  max drawdown ≤ `core_portfolio`'s over the window; **A1** a fresh independent audit (CLAUDE.md §6) re-derives the
  decisions from bars and re-computes the α file from its frozen inputs (identical values). Otherwise FAIL. No third
  look, no extension.
- Reported, no bar: each sleeve's turnover, turning-point months per asset, the twin vs SPY and vs the same-risk
  SPY + BIL mix, slot8's paper record as a cross-check of the core ledger.
- **What a PASS means:** grade-C forward evidence that the dynamic rule helps our long-only sleeve; it permits a
  confirmation prereg (PRE_DEV gate, family SPA) for a core/SB-3 version. It never changes a slot or real money by
  itself. A FAIL closes the idea for the long-only sleeve.

## 6. Honest power

Power ≈ Φ(IR·√2 − 1.28) for S1 (gate-power closed form, [gate_power_2026-11](../results/gate_power_2026-11.md)):

| True IR of d | 0.25 | 0.5 | 1.0 | 1.5 |
|---|---|---|---|---|
| Power, 504 sessions | 18% | 28% | 55% | 80% |

(The draft said 77% at IR 1.5; Φ(0.841) = 0.80.) The plausible IR is 0.1–0.4. **The most likely outcome is "not
proven"**, accepted: the twin's value is an untouched record that a later, better-powered confirmation can cite.

## 7. Cost, accounting, integrity

- New code: a `trend_rule` option on `EtfTrendSleeve` (default = today's rule; a golden test pins every running
  ledger's and paper slot's weights so they stay byte-identical), a registered `core_turn` strategy, the
  `fwd_turn_core` virtual entry, the estimation script. ≈ 1 s/day in the existing job.
- Family `fwd_turn`, size 1. **Registry rows now: 0** (the α estimation is a prereg artifact, not a trial); one
  `kind="exploration"` row at the final look (or KILL), forward window only. Ledgers are append-only; nothing acts on
  interim numbers.
- Not in FX-2026-11 or the slot checkpoints; changes neither.

**Note (2026-12-29, before day 0).** Purchases funded by same-day sales fill one session later in the virtual runner. This
applies to the twin and its baseline alike and stays as is until look 2 (independent review 2026-12-28/29: the effect on
the pair's yearly gap is ≤ 0.1 point on average).
