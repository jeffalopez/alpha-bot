# DRAFT pre-registration: FWD-LEAN, SB-3 with liquid leveraged funds only (forward only, virtual twin)

**Status: DRAFT, not registered.** Nothing runs until a registering commit adds the config entry and its test and
renames this file to `research/prereg/fwd_lean_<date>.md` (dated, before day 0). Drafted 2026-11-30 from
[beat-spy-levers-2026-11](../topics/beat-spy-levers-2026-11.md) §2.3 / §4.1. Forward-only, simulated, no orders, no
backtest selection (ISSUES.md → Decisions 2026-11-24).

**For Jeff, in plain English (5 lines):**
1. The growth books borrow through leveraged funds. Two of them (EFO, 2× international stocks; TYD, 3× 7–10-year
   Treasuries) are tiny, thinly traded and could be closed; EFO also costs about 1.5 pp a year more to borrow through.
2. We run a pretend copy of the flagship SB-3 book that uses only the big, liquid funds (UPRO, TMF, UGL) and holds
   international stocks and 7–10-year bonds without leverage. Same signals; nothing tuned.
3. After two years we check it didn't do worse than SB-3 by more than 1 pp a year, and that it wasn't forced to hold
   less exposure too often.
4. If it passes, SB-3 would use these funds whenever real money grows past the size where EFO/TYD block it. It is a
   plumbing decision, not a new strategy.
5. Cost: one more small ledger in the daily virtual job (≈ 1 s/day), no data or LLM spend.

## 0. Results seen so far

The SB-3 spec and its PRE_DEV/DEV results ([superbot prereg](superbot_2026-11.md)); the leveraged-fund tracking study
([levered_etf_tracking_2026-11](../results/levered_etf_tracking_2026-11.md), 2010–22 plus a 2023+ data-quality check)
whose recommendation this is; the `sb3_superbot` virtual ledger since 2026-11-02 (weekly reviews). **No run of this
twin exists**, on any data. It is not run on history before registration (that would be a backtest choice).

## 1. Hypothesis

`sb3_lean` (SB-3 with leverage only through UPRO, TMF and UGL) is **non-inferior** to `sb3_superbot` over two forward
years: its daily return difference d_t = r_lean − r_sb3 has mean > −1.0 pp/yr with one-sided 90% confidence, its
target gross exposure is cut by the capital-feasibility cap on few sessions, and its drawdown is not materially
deeper. Expected d: +0.1 to +0.2 pp/yr from cheaper financing (EFO spread ≈ 2.0 vs UPRO 0.64 / TMF 0.42 over
T-bills, 2010–22), minus whatever exposure the feasibility cap removes in bond-heavy, high-leverage months
(IEF now needs 1× capital). Prior: non-inferior, small sign either way.

## 2. Mechanism

No return premium is claimed. Two cost channels: (a) financing spread inside the funds (measured A, 2010–22; it rises
with rates, CME's June 2026 equity roll was +81 bps over SOFR); (b) bid-ask and closure risk of ≈ $25 M funds (EFO
traded on 10% of days before 2016; wide quotes on slot5, 11-27 review). What could make it worse: when the core is
bond-heavy and L is high, 1× IEF uses capital, `growth_weights`' feasibility cap scales the whole book down, and the
twin under-earns SB-3 in a rally.

## 3. Exact spec (frozen at registration)

| Field | `sb3_lean` | differs from `sb3_superbot`? |
|---|---|---|
| strategy | `superbot_growth` | no |
| params | `{cash_symbol: BIL, gold_share: 0.2, scv_symbol: AVUV, funds: {SPY: [UPRO, 3], TLT: [TMF, 3], GLD: [UGL, 2]}}` | **`funds` only** (default = also EFA→EFO ×2, IEF→TYD ×3) |
| symbols | SPY, EFA, IEF, TLT, GLD, DBC, BIL, AVUV, UPRO, TMF, UGL | EFO, TYD removed |
| lookback | 1400 | no |
| costs, fills | virtual runner default: next open + 5 bps, 1% cash buffer | no |

- **Free parameters: 0.** The fund set is the tracking study's recommendation (drop EFO) plus the conclusion-26 live
  blocker (TYD), fixed before any twin result. UGL stays (liquid; its extra cost is known and charged by its price).
- Code: none new (`funds` is a `CoreGrowth` default param inherited by `SuperbotGrowth`). The registering commit adds
  the `virtual.strategies.sb3_lean` entry and one test: the twin's target weights equal SB-3's whenever no EFA/IEF
  exposure is levered (L ≤ 1 or zero EFA/IEF weight), and hold no EFO/TYD ever.
- **Clock:** day 0 = the **last NYSE session of the month in which the registering commit lands**, not earlier than
  2026-12-31; sessions counted after it. Look 1 = session 252, look 2 (final) = session 504.

## 4. Comparisons (evaluator to be written and tested on synthetic data before look 1)

- d_t = r_lean,t − r_sb3,t on the two ledgers' equity series (same bars, same engine). Statistic: Newey-West (lag 10)
  standard error of the annualized mean of d; **t_NI = (252·mean(d) + 0.010) / SE**.
- **Cap share:** sessions where the twin's target gross exposure (Σ weights × fund multiples) is more than 2% below
  `sb3_superbot`'s on the same day, as a share of sessions.
- Max drawdown of each ledger over the window; both vs SPY (reported).
- Reported, no bar: turnover of each, share of value in each fund, d split by year, cost estimate of EFO/TYD quotes
  if the quote archive has them.

## 5. Verdict rule

- **Look 1 (session 252): KILL only** if t_NI ≤ −1.28 (lean is worse by clearly more than the margin) or the cap share
  > 40%. Otherwise continue. No PASS at look 1.
- **Look 2 (session 504): PASS** only if all hold: **N1** t_NI ≥ 1.28; **N2** cap share ≤ 15%; **N3** lean's max
  drawdown ≤ SB-3's + 2 pp; **A1** a fresh independent audit (CLAUDE.md §6) re-derives both ledgers' decisions from
  bars (same decisions, equity within 1 bp/day). Otherwise FAIL. No third look, no extension.
- **What a PASS means:** the LEAN fund set becomes SB-3's default vehicle set for any live size at which EFO or TYD
  would block it (GO_LIVE vehicles step; an ISSUES.md decision citing this file). It is not a claim about beating SPY
  and changes no paper slot by itself. A FAIL keeps EFO/TYD and leaves the conclusion-26 size limit in place.
- If EFO or TYD is closed by its issuer during the window, SB-3's ledger loses that leg: the look still runs and the
  closure is reported (it is part of the hypothesis).

## 6. Honest power

Non-inferiority with margin 1.0 pp/yr over 2 years, if the true d = 0: power = Φ(margin/SE − 1.28), SE = σ_d/√2.
σ_d (tracking error of the twin vs SB-3) is not known and is **not** estimated on history (that would need a backtest):

| σ_d (pp/yr) | 0.5 | 1.0 | 1.5 | 2.0 |
|---|---|---|---|---|
| Power of N1 at true d = 0 | 94% | 55% | 36% | 28% |

A true +0.15 pp/yr adds ≈ 3–5 pp of power. Superiority (d > 0) is not tested: at plausible σ_d it would have < 10%
power. So the test can confirm "no material harm", not "better".

## 7. Multiple testing, accounting, integrity

- Family `fwd_lean`, size 1. **Registry rows now: 0**; at the final look (or a KILL) one `kind="exploration"` row,
  `prereg=` this file's registered id, window = the forward sessions only.
- Ledgers are append-only. Weekly reports may show the twin; nothing acts on interim numbers (no resizing, no switch
  of slot2's or slot5's funds before look 2).
- Not in the forward exam FX-2026-11 or the slot-checkpoint prereg; changes neither.
