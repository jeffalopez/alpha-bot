# DRAFT pre-registration: FWD-TURN, core with a dynamic-speed trend sleeve (forward only, virtual twin)

**Status: DRAFT, not registered.** Registration needs: the sleeve code + tests, the frozen α constants file (§4),
the config entry, and this file renamed to `research/prereg/fwd_turn_<date>.md`, all committed before day 0. Drafted
2026-11-30 from [beat-spy-levers-2026-11](../topics/beat-spy-levers-2026-11.md) §2.2 / §4.2. Forward-only, simulated,
no orders, no backtest selection (ISSUES.md → Decisions 2026-11-24).

**For Jeff, in plain English (5 lines):**
1. The core book's trend part asks each month "is this fund trending up?" using an average of 1-, 3-, 6- and
   12-month returns. A 2023 study (Duke/Capital Group) found that this kind of fixed blend loses money right after
   trends turn, which has happened more often since 2009, and that a smarter rule fixes much of it.
2. We run a pretend copy of the core whose trend part uses that rule (adapted to "own it or hold cash"), next to
   the real core's pretend copy. Nothing is tuned on our own past results.
3. After two years we check whether the copy beat the core by more than luck, with no deeper fall.
4. Honestly, two years is short: even if the idea works, it will most likely read "not proven" (§6).
5. Cost: a small new sleeve module and one more ledger (≈ 1 s/day); no paid data.

## 0. Results seen so far

Goulding-Harvey-Mazzoleni JFE 2023 / FAJ 2023 (gross, long-short futures, 1990–2022). Our own: the core and its trend
sleeve on PRE_DEV/DEV, trend-def-12m (12-month-only sleeve: better PRE_DEV, worse DEV, ❌ narrow), core-tranche, the
`core_portfolio` virtual ledger since 2026-10-30. **No dynamic-speed sleeve has ever been run** on any data. The α
constants (§4) are estimated on ≤ 2022 history: that is parameter *estimation* by the paper's formula, not a choice
among variants, and no strategy return is computed while doing it.

## 1. Hypothesis

`core_turn` (R4-1 `core_portfolio` with the dynamic trend rule in its trend sleeve) earns more than the
`core_portfolio` ledger over two forward years, with no deeper drawdown: one-sided Newey-West t of the paired daily
difference ≥ 1.28. Expected size: +0.0 to +0.4 pp/yr (the trend sleeve is ≈ ⅓ of the core's risk; the published
gain is long-short and gross). Prior: weak (C+).

## 2. Mechanism

Slow trend reacts late at turning points; fast trend gives false alarms. When they disagree (correction: 12-month
up, 2-month down; rebound: the reverse), each asset's own history says which to trust, and by how much (the
paper's mean-persistence vs realization-noise model). Who pays: the same slow-moving and constrained investors who
pay trend followers in general, plus the post-turning-point returns a static blend gives back. Why it could fail:
the long-only version loses the short side where much of the published gain sits; 6 ETFs give far less breadth than
43 futures; turning points may revert to pre-GFC frequency (then static and dynamic converge).

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | 1990–2022, incl. the post-GFC weak-trend decade (FAJ 2023) [B] |
| Pervasive | 43 futures across 4 asset classes [B]; "20 equity markets" claim secondary-source only [C] |
| Robust | causal mixing weights; formula-derived, no free parameter tuned [B]; never tested long-only [C] |
| Investable | same 6 ETFs, same month-end schedule as the running sleeve; turnover similar (reported) |
| Intuitive | §2 |

## 4. Exact spec (frozen at registration)

- **Base:** `core_portfolio` exactly as the `core_portfolio` virtual entry (cash BIL), B1 and R3-1 sleeves, budgets,
  allocator unchanged. **Only the trend sleeve's on/off rule changes**; inverse-vol weights (63 days), the asset list
  (SPY, EFA, IEF, TLT, GLD, DBC), month-end decisions and next-open fills are unchanged.
- **Signals** at each month-end close t, per asset, on excess returns over the cash asset: slow x_S = 252-session
  return, fast x_F = 42-session return (the paper's 12- and 2-month horizons). State: Bull if x_S ≥ 0 and x_F ≥ 0;
  Correction if x_S ≥ 0 > x_F; Bear if both < 0; Rebound if x_S < 0 ≤ x_F.
- **Long-only position** (replaces `trend_on`): Bull 1; Bear 0; Correction clip(1 − 2·α_Co, 0, 1); Rebound
  clip(2·α_Re − 1, 0, 1). (The paper's long-short blend is (1 − α)·slow + α·fast with slow, fast ∈ {−1, +1}; its
  long-only image is the positive part.)
- **Mixing weights** (paper Appendix C, eqs. 8–10), per asset, from monthly excess returns r in months following
  each state, over the asset's history (longhist ETF + proxies) from its first month to **2022-12** only:
  C = (F_Bu/F_BuBe)·AVG[r|Bu]/AVG[r²|BuBe] − (F_Be/F_BuBe)·AVG[r|Be]/AVG[r²|BuBe];
  α_Co = ½·(1 − AVG[r|Co] / (C·AVG[r²|Co])); α_Re = ½·(1 + AVG[r|Re] / (C·AVG[r²|Re])); clipped to [0, 1].
  If an asset has < 12 months in a state, or C ≤ 0, its α = 0.5 (the paper's no-information point).
  **⚠ Before registering:** the operator signs above were reconstructed from the FAJ paper's stated intuition
  (positive returns after corrections → α_Co < 0.5; after rebounds → α_Re > 0.5) because the PDF text extraction lost
  them; check them against the JFE 2023 paper's derivation. A sign error found after day 0 voids the twin (new version).
- **Frozen constants:** the 12 α values are computed once by a committed script, written with the input data hash to
  `research/prereg/fwd_turn_alpha.json` in the registering commit, and **never re-estimated** (the paper re-estimates
  every 30 months; a two-year forward window would add ≤ 1 update, dropped for simplicity and disclosed). The script
  computes no strategy returns.
- **Free parameters: 0** (horizons and formula from the paper; holding rules from the running sleeve).
- **Clock:** day 0 = the last NYSE session of the month in which the registering commit lands, not earlier than
  2026-12-31. Look 1 = session 252, look 2 (final) = session 504.

## 5. Comparisons and verdict

- d_t = r_turn,t − r_core,t on the two virtual ledgers (same engine, bars, 5 bps). Statistic: one-sided Newey-West
  (lag 10) t of mean(d) > 0.
- **Look 1 (session 252): KILL only** if t ≤ −2.33. No PASS.
- **Look 2 (session 504): PASS** only if **S1** t ≥ 1.28 (α 0.10, family size 1); **D1** core_turn's max drawdown ≤
  core_portfolio's over the window; **A1** fresh independent audit re-derives decisions from bars and re-computes the
  α file from its frozen inputs (identical). Otherwise FAIL.
- Reported, no bar: each sleeve's turnover, the number of turning-point months per asset, the twin vs SPY and vs the
  same-risk SPY + BIL mix, the implied effect if applied inside SB-3 (sleeve-share scaling, descriptive only).
- **What a PASS means:** grade-C forward evidence that the dynamic rule helps our long-only sleeve; it permits a
  confirmation prereg (PRE_DEV gate, family SPA) for a core/SB-3 version. It never changes a slot or real money by
  itself.

## 6. Honest power

Power ≈ Φ(IR·√2 − 1.28) for S1 (gate-power closed form, [gate_power_2026-11](../results/gate_power_2026-11.md)):

| True IR of d | 0.25 | 0.5 | 1.0 | 1.5 |
|---|---|---|---|---|
| Power, 504 sessions | 18% | 28% | 55% | 77% |

The plausible IR is 0.1–0.4 (a ⅓-risk sleeve change of +0.0–0.4 pp/yr against an unknown but small tracking error).
**The most likely outcome is "not proven"**, accepted: the twin's value is an untouched record that a later,
better-powered confirmation can cite.

## 7. Cost, accounting, integrity

- New code: a `DynamicTrendSleeve` (or a `trend_rule` option on `EtfTrendSleeve`, default unchanged and golden-tested
  so every running ledger is byte-identical) and a `core_turn` virtual entry; ≈ 1 s/day in the existing job.
- Family `fwd_turn`, size 1. **Registry rows now: 0**; one `kind="exploration"` row at the final look (or KILL),
  forward window only. Ledgers append-only; nothing acts on interim numbers.
- Not in FX-2026-11 or the slot checkpoints; changes neither.
