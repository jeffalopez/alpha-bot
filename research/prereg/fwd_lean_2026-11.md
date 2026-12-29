# Pre-registration: FWD-LEAN, SB-3 with liquid leveraged funds only (forward only, virtual twin)

**Registered 2026-11-30** (Claude), under ISSUES.md Decision 2026-11-24 (forward-only, simulated, pre-registered tests
may be added any time: no orders, no real money, no backtest selection). This file is committed **before** the
`virtual.strategies.fwd_lean_sb3` entry in `config/paper_slots.yml` and before any run of the twin, on any data. It
supersedes the draft `research/prereg/draft_20261130_fwd-lean.md` (deleted in the registering commit; it is in git
history), from [beat-spy-levers-2026-11](../topics/beat-spy-levers-2026-11.md) §2.3 / §4.1. Changes from the draft:
the ledger name (`fwd_lean_sb3`, was `sb3_lean`), the clock stated as a date, two power figures corrected (§6), the
day-1 entry cost stated (§4). No rule, bar or parameter changed. Nothing below may change after day 0; an amendment
before day 0 must be dated and may only make the bars stricter.

**For Jeff, in plain English (5 lines):**
1. The growth books borrow through leveraged funds. Two of them (EFO, 2× international stocks; TYD, 3× 7–10-year
   Treasuries) are tiny, thinly traded and could be closed; EFO also costs about 1.5 pp a year more to borrow through.
2. We run a pretend copy of the flagship SB-3 book that uses only the big, liquid funds (UPRO, TMF, UGL) and holds
   international stocks and 7–10-year bonds without leverage. Same signals; nothing tuned.
3. After two years we check it didn't do worse than SB-3 by more than 1 pp a year, and that it wasn't forced to hold
   less exposure too often.
4. If it passes, SB-3 would use these funds whenever real money grows past the size where EFO/TYD block it. It is a
   plumbing decision, not a new strategy.
5. Cost: one more small ledger in the daily virtual job (about a second a day), no data or LLM spend.

## 0. Results seen so far

The SB-3 spec and its PRE_DEV/DEV results ([superbot prereg](superbot_2026-11.md)); the leveraged-fund tracking study
([levered_etf_tracking_2026-11](../results/levered_etf_tracking_2026-11.md), 2010–22 plus a 2023+ data-quality check)
whose recommendation this is; the `sb3_superbot` virtual ledger since 2026-11-02 (weekly reviews). **No run of this
twin exists**, on any data. It is not run on history before or after registration (that would be a backtest choice);
the registering tests run it only on synthetic bars.

**Disclosure 2026-11-30 (after this file was committed, before day 0; no rule changed):** to measure the runner's
cost, one `--dry-run` (nothing written) ran the frozen spec from the 2026-10-30 close through 2026-11-27 on a
scratch copy of the config. Its last target (11-23 decision) was identical to `sb3_superbot`'s (total exposure < 1,
so no fund held and d = 0 by construction). Those sessions are before day 0 and never count.

## 1. Hypothesis

`fwd_lean_sb3` (SB-3 with leverage only through UPRO, TMF and UGL) is **non-inferior** to `sb3_superbot` over two
forward years: its daily return difference d_t = r_lean − r_sb3 has mean > −1.0 pp/yr with one-sided 90% confidence,
its target gross exposure is cut by the capital-feasibility cap on few sessions, and its drawdown is not materially
deeper. Expected d: +0.1 to +0.2 pp/yr from cheaper financing (EFO spread ≈ 2.0 vs UPRO 0.64 / TMF 0.42 over
T-bills, 2010–22), minus whatever exposure the feasibility cap removes in bond-heavy, high-leverage months
(IEF now needs 1× capital). Prior: non-inferior, small sign either way.

## 2. Mechanism

No return premium is claimed. Two cost channels: (a) financing spread inside the funds (measured A, 2010–22; it rises
with rates, CME's June 2026 equity roll was +81 bps over SOFR); (b) bid-ask and closure risk of ≈ $25 M funds (EFO
traded on 10% of days before 2016; wide quotes on slot5, 11-27 review). What could make it worse: when the core is
bond-heavy and L is high, 1× IEF uses capital, `growth_weights`' feasibility cap scales the whole book down, and the
twin under-earns SB-3 in a rally.

## 3. Exact spec (frozen)

| Field | `fwd_lean_sb3` | differs from `sb3_superbot`? |
|---|---|---|
| strategy | `superbot_growth` | no |
| params | `{cash_symbol: BIL, gold_share: 0.2, scv_symbol: AVUV, funds: {SPY: [UPRO, 3], TLT: [TMF, 3], GLD: [UGL, 2]}}` | **`funds` only** (default `fund_map()` = these three plus EFA→EFO ×2, IEF→TYD ×3) |
| symbols | SPY, EFA, IEF, TLT, GLD, DBC, BIL, AVUV, UPRO, TMF, UGL | EFO, TYD removed (they are no longer funds of this spec) |
| lookback | 1400 | no |
| costs, fills | virtual runner default: decide at the close, fill next session's open, 5 bps slippage | no |
| start | `"2026-12-31"` (first decision close; see Clock) | yes (the twin's own clock) |

- **Free parameters: 0.** The fund set is the tracking study's recommendation (drop EFO) plus the conclusion-26 live
  blocker (TYD), fixed before any twin result. UGL stays (liquid; its extra cost is known and charged by its price).
- **Code: none new.** `funds` is a `CoreGrowth` default param (`round7.py`) inherited by `SuperbotGrowth`
  (`superbot.py`); `CoreGrowth.weights` passes it to `growth_weights`, where a leg without a fund is a 1× leg (as DBC
  and AVUV already are). The registering commit adds the `virtual.strategies.fwd_lean_sb3` entry and tests: the
  config parses and equals `sb3_superbot` except `funds` / the two dropped fund symbols / `start`; the twin's target
  weights equal SB-3's whenever no EFA/IEF exposure is levered (total exposure ≤ 1, or zero EFA and IEF weight) and
  never hold EFO or TYD; weights are long-only, sum ≤ 1 (no borrowing; leverage only inside the funds' multiples) and
  causal (`check_no_lookahead`); `update_ledger` runs the entry offline on synthetic bars.
- **Clock:** day 0 = the **last NYSE session of the month in which the registering commit lands, not earlier than
  2026-12-31** = **2026-12-31** (the commit lands 2026-11-30). The virtual runner's convention: the entry's `start`
  is its first decision close, the first simulated fill is the next session's open (2027-01-04). Sessions are counted
  after day 0 (session 1 = 2027-01-04). **Look 1 = session 252** (≈ 2028-01-03), **look 2 (final) = session 504**
  (≈ 2029-01-03); the session count on the runner's NYSE calendar binds, the dates are approximate.

## 4. Comparisons (evaluator to be written and tested on synthetic data before look 1)

- d_t = r_lean,t − r_sb3,t on the two ledgers' daily equity series for sessions 1…N (same bars, same engine;
  `sb3_superbot` has run since 2026-10-30, only its sessions after day 0 count). Statistic: Newey-West (lag 10)
  standard error of the annualized mean of d; **t_NI = (252·mean(d) + 0.010) / SE**. Session 1 includes the twin's
  one-time entry cost (≈ 5 bps × gross traded, which SB-3's ledger paid in 2026-11); it stays in (it can only hurt
  the twin, ≈ 0.03 pp/yr over two years).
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
| Power of N1 at true d = 0 | 94% | 55% | 37% | 28% |
| Power of N1 at true d = +0.15 pp/yr | 98% | 64% | 42% | 32% |

A true +0.15 pp/yr adds ≈ 4–8 pp of power (the draft said 3–5; corrected). Superiority (d > 0) is not tested: at
true d = +0.15 a one-sided 10% test would have only 12–20% power (vs a 10% false-positive rate). So the test can
confirm "no material harm", not "better". Look 1 can only KILL, so it costs N1 no power at look 2.

## 7. Multiple testing, accounting, integrity

- Family `fwd_lean`, size 1. **Registry rows now: 0**; at the final look (or a KILL) one `kind="exploration"` row,
  `prereg=` this file, window = the forward sessions only.
- Ledgers are append-only. Weekly reports may show the twin; nothing acts on interim numbers (no resizing, no switch
  of slot2's or slot5's funds before look 2).
- Not in the forward exam FX-2026-11 or the slot-checkpoint prereg; changes neither.

## Amendment 1 (2026-12-29, before day 0; no forward session exists)

*Disclosure, no bar loosened:* arithmetic on SB-3's published average exposures and a synthetic-market check (independent
review 2026-12-28/29, handoff/review-2026-12 writeups/r3_r3virtual.md §2), neither a backtest of this twin, indicate that
the feasibility cap binds on most sessions when SB-3's gross exposure is above ~1.75×. A KILL or FAIL on cap share is
therefore the most likely outcome in normal volatility. *Stricter, new bar N4 (look 2):* SB-3 must have held EFO or TYD on
at least 25% of sessions; otherwise FAIL ("not tested"). The 25% is a judgment, not a derived number.

**Note (2026-12-29, before day 0).** Purchases funded by same-day sales fill one session later in the virtual runner. This
applies to the twin and its baseline alike and stays as is until look 2.

