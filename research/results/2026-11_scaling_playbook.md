# Real-money scaling playbook (2026-11-01)

**Status:** execution study, not a trial (no strategy parameter chosen, nothing logged to `research/trials.csv`).
DEV 2016-01-04 → 2022-12-30 only; holdout never loaded. **Re-verify by:** 2027-02-01 (liquidity, fees, Alpaca
account rules), and re-run the liquidity probe before every capital raise.

Reproduce:

```
PYTHONPATH=src .venv/bin/python scripts/liquidity_probe.py --end 2026-10-30      # read-only, no orders
PYTHONPATH=src:scripts .venv/bin/python scripts/scaling_playbook.py
```

Full tables: `reports/live_readiness/scaling_playbook.md` (+ `scaling_results.json`, `liquidity_probe.json`).
Earlier study at $2k–$25k with market/collar policy: `reports/live_readiness/small_account_and_order_policy.md`.

---

## One page for Jeff (plain English)

**Smallest sensible first amount: $5,000.** It's enough for the champion strategy (B1, which holds only SPY and a
cash fund) to track its own model as closely as a $1 million account would, because the broker lets the bot buy
fractions of a share. Fees are a rounding error at every size (about $1 a year at $5,000). Below $5,000 the bot
still works for B1, but the two-strategy portfolios start skipping small trades, and a drawdown could take the
account under Alpaca's $2,000 line, where the account rules change.

**If fractional orders turn out not to work** (the paper accounts test this from Monday 2026-11-02), the bot has to
round to whole shares. Then the smallest amount that passes our own accuracy test is **$25,000**, not $10,000 as the
earlier note said. Claude's advice in that case: wait for a fix rather than start bigger.

**How the amount would grow (only with your yes each time):** $5k → $25k → $100k → $250k → $1M, at least 3 months
at each of the first steps and 6 months at the later ones, and only if a written checklist passes (the bot did
what the simulator said it would, fills cost what we assumed, nothing broke that needed a human). Making money is
*not* on the checklist: a good or bad quarter is luck. If something goes wrong, Claude can **lower** the amount the
bot uses on its own, but can never raise it. Fastest possible path to $1M: about 21 months.

**What doesn't scale:** the leveraged "growth" book (R7-1) uses two tiny funds (EFO, about $200,000 traded per day;
TYD, about $500,000). Above roughly **$25,000** its own trades would be a noticeable share of those funds' trading
and would push their prices. B1 and the plain core portfolio have room for **millions** before that happens.

**One surprise worth knowing:** Alpaca doesn't offer true cash accounts; every account is technically a margin
account. The "no borrowing" lock therefore has to be an account *setting* (margin multiplier 1, shorting off),
and the bot needs a small fix so it never asks for more cash than it has before its sells go through. Until that
fix is built, a large B1 account would sit mostly in cash. This is on the build list; nothing is live.

---

## 1. Facts used (with grades)

| Fact | Grade | Source |
|---|---|---|
| All 15 symbols probed (SPY, VOO, BIL, SGOV, EFA, IEF, TLT, GLD, DBC, UPRO, EFO, TYD, TMF, UGL, EZJ) are `fractionable` at Alpaca | **A** | `/v2/assets` probe 2026-11-01 |
| Fractional/notional orders are `day` only (no OPG); engine splits whole-share OPG + fractional `day` leg; $1 fractional minimum | B | RESEARCH.md → Alpaca order types (audit 2026-11) |
| Pre-market fractional `day` *limit* accepted | C | unverified until the 2026-11-02 paper runs |
| SEC Section 31 $20.60 per $1M of sales since 2026-04-04 | B | RESEARCH.md → Live readiness (audit 2026-11; not re-searched) |
| FINRA TAF paused 2026-10-01 → 12-31 (SR-FINRA-2026-021); 2026 rate $0.000195/sh cap $9.79, 2027 $0.000232/sh cap $11.61 | B | RESEARCH.md (audit 2026-11; not re-searched). **Simulation uses the 2027 rate** (higher; the pause only lowers costs for two months) |
| Alpaca charges fees per trading day, rounded up on the total | B | RESEARCH.md; we round per order (conservative) |
| **Alpaca offers no cash accounts: "All accounts are set up as margin accounts."** Accounts < $2,000 equity are "limited margin" with 1× buying power and can trade on unsettled funds | **B** | [Alpaca support: cash accounts](https://alpaca.markets/support/alpaca-cash-accounts), fetched 2026-11-01 (**fresh search**; contradicts GO_LIVE Part A point 4 "ask for a cash account") |
| Account configuration `max_margin_multiplier` accepts "1", "2", "4"; `no_shorting: true` = long-only mode | B | [PATCH /v2/account/configurations](https://docs.alpaca.markets/reference/patchaccountconfig-1), fetched 2026-11-01 (fresh) |
| Open buy orders reduce buying power at submission; pending sells don't add to it until filled | C | Alpaca forum (staff) + support pages; to verify on paper with multiplier 1 (see §6) |
| Liquidity (median $ volume Aug–Oct 2026, quoted SIP spreads, opening-auction print) | **A** (measured) | `reports/live_readiness/liquidity_probe.json` (5 sample sessions 2026-10-26 → 10-30 for spreads/prints) |

Liquidity snapshot (the numbers that matter):

| Leg | Median $ volume/day | Spread median / p90 | Median opening print |
|---|---|---|---|
| SPY | $30.7B | 0.3 / 0.4 bps | $90M |
| BIL | $811M | 1.1 / 1.1 bps | $13M |
| EFA / IEF / TLT / GLD | $0.8–3.5B | 0.5–1.2 bps | $3–10M |
| DBC | $22M | 3.0 / 3.0 bps | $382k |
| UPRO / TMF / UGL | $130–276M | 2–3.4 bps | $0.4–1.1M |
| **EFO** (2× EAFE) | **$195k** (p10 $70k) | **18.6 / 99 bps** | **$352** |
| **TYD** (3× 7-10y) | **$488k** (p10 $160k) | **24 / 33 bps** | **$7k** |
| EZJ (2× Japan, intl gate only) | $94k | 18.5 / 148 bps | ≈ $0 |

## 2. Method

`backtest/small_account.py` replays each candidate's DEV target weights through the engine's own planner
(`execution/rebalance.plan_rebalance`: 1% cash buffer, 0.2% band, $25 minimum trade, $1 fractional minimum, OPG
whole + `day` fractional legs, or `opg_whole`) with the deployed order policy (collar 2% for B1 and R4-1, 5% for
R7-1; unfilled legs retried up to 3 times), sells before buys, and new for this study:

- **Liquidity-aware cost per order:** max(5 bps, ½ × p90 quoted spread) + √-law impact
  σ_daily × √(order $ / median daily $ volume) (coefficient 1; σ from DEV daily returns). Today's ADV is applied
  to all of DEV (a "this liquidity, this size" scenario).
- **No-borrow account mode** (`sells_fund_buys=False`): buys are submitted pre-open with the sells, so they can
  use only the cash held before the session, reserved at the *limit* price. `cash_account` = the engine as it is
  today (a buy that doesn't fit is rejected; repair retries next session); `cash_account_clip` = the proposed
  fix (shrink the buy to fit, buy the rest on the repair run).
- Reference = the research vector backtest at 5 bps flat. *Liquidity cost* = drag minus the same simulation at
  5 bps flat (spreads + impact only). Collar runs differ from market-order runs by gap-day noise (±20–60 bps/yr;
  the sign is noise, as in the earlier study).

Candidates: B1 `spy_voltarget`, R4-1 `core_portfolio`, R7-1 `core_growth` (cash via BIL). **None currently has
a G1 pass:** B1 failed holdout look #1, R4-1 failed look #2, R7-1 is grade C pending its own forward record
(ISSUES.md). The playbook applies to whichever candidate eventually clears Part B.

## 3. Results: size, share granularity, fees

DEV, collared orders, liquidity-aware cost, fractional legs ("frac") or whole shares only ("whole"). Drag vs the
research backtest in bps/yr (positive = real account worse); TE = tracking error, bps/yr.

| Capital | B1 frac drag / TE | B1 whole drag / TE | R4-1 frac | R4-1 whole | R7-1 frac | R7-1 whole | R7-1 liquidity cost |
|---|---|---|---|---|---|---|---|
| $2k | −0 / 25 | +54 / 112 | +10 / 22 (328 skipped trades) | +64 / 131 | −16 / 104 (494 skipped) | −108 / 240 | +27 |
| $5k | −1 / 25 | +25 / 50 | +6 / 20 (137 skipped) | +23 / 56 | −21 / 107 | −107 / 182 | +29 |
| $10k | −2 / 26 | +15 / 35 | +6 / 19 (3 skipped) | +13 / 34 | −19 / 106 | −32 / 124 | +32 |
| $25k | −2 / 27 | +2 / 30 | +6 / 19 | +11 / 23 | −13 / 107 | −20 / 109 | +38 |
| $50k | −2 / 27 | −0 / 28 | +5 / 19 | +7 / 21 | −7 / 107 | −11 / 108 | +45 |
| $100k | −2 / 27 | −1 / 27 | +5 / 19 | +7 / 20 | +3 / 107 | −3 / 107 | +55 |
| $250k | −2 / 27 | −2 / 27 | +6 / 19 | +6 / 19 | +21 / 107 | +20 / 107 | +73 |
| $1M | −2 / 27 | −2 / 27 | +7 / 19 | +7 / 19 | +72 / 110 | +71 / 110 | +124 |

- **Fees:** B1 0.29–1.2 bps/yr ($2.56 over 7 years at $2k, $311 at $1M), R4-1 0.42–3.9, R7-1 1.0–7.2. Never a
  deciding factor. The TAF pause (Oct–Dec 2026) changes nothing material.
- **Fractional vs whole:** with fractional legs, B1 and R4-1 track the same at $10k as at $1M. Whole shares only:
  idle cash 5.7% (B1) / 6.5% (R4-1) at $2k, 2.5% at $5k, 1.8% / 1.6% at $10k; G5 (drag ≤ 25, TE ≤ 30) first
  passes at **$25k** (B1 TE 30, R4-1 TE 23).
- **Rounding drift** = the whole-share TE above; with fractional legs it disappears above ~$5k (B1) / ~$10k (R4-1,
  where the $25 minimum, not rounding, causes the skips).
- **Cash buffer drag:** the 1% buffer costs ≈ 8 bps/yr (B1: −9.8 without vs −1.5 with, at $10k), 6 (R4-1), 11
  (R7-1). Keep it: without it B1 has 36–52 "cash-short" cut buys over DEV.
- **OPG/collar vs market:** collars add 7–75 bps of TE vs research (B1 26 vs 19; R7-1 106 vs 31, because 3× funds
  gap 3× as far and the 5% collar misses legs) and move CAGR by gap-day noise. The flash-crash protection is the
  reason to keep them (earlier study).
- **R7-1 liquidity cost** grows with size: +27 bps/yr at $2k (EFO/TYD half-spreads), +55 at $100k, +124 at $1M.

## 4. Capacity per leg (share of capital from DEV × today's ADV)

Capital at which the **largest position** reaches 1% / 5% of the leg's median daily $ volume, the **p95 single
trade** reaches 1% / 5%, and the p95 trade equals the **median opening-auction print** (an OPG order would be most
of the auction).

| Strategy | Binding leg | Position 1% / 5% ADV | p95 trade 1% / 5% ADV | p95 trade = open print |
|---|---|---|---|---|
| B1 | BIL (78% max weight) | $10.4M / $52M | $34M / $169M | $56M |
| B1 | SPY | $307M / $1.5B | $1.2B / $6.1B | $358M |
| R4-1 | DBC (7.7% max) | $2.9M / $14M | $4.3M / $21M | $7.4M |
| R4-1 | BIL / IEF | $9.9M / $32M | $45M / $54M | $26M (IEF) |
| R7-1 | **EFO** (13.6% max) | **$14k / $71k** | **$26k / $128k** | **$5k** |
| R7-1 | **TYD** (19.7% max) | **$25k / $124k** | **$44k / $220k** | $60k |
| R7-1 | DBC (25.5% max) | $868k / $4.3M | $1.9M / $9.3M | $3.2M |
| R7-1 | UPRO (71.6% max) | $3.9M / $19M | $20M / $100M | $7.9M |

**Capacity ceilings (rule: largest position ≤ 5% of ADV and p95 trade ≤ 1% of ADV, every leg):**
B1 ≈ **$10M**; R4-1 ≈ **$2.9M** (DBC; ≈ $10M if DBC were ignored); R7-1 ≈ **$25k** (EFO: p95 trade 1% ADV at $26k,
position 5% ADV at $71k). EFO's opening auction is essentially empty ($352 median print): any R7-1 OPG order on
EFO above ~$5k of account size trades against the market maker at its quote, so the realistic cost is the spread
(19 bps median, 99 bps p90), not 5 bps. Raising R7-1's ceiling needs a new pre-registration (e.g. EFA exposure
through 1× EFA only, or a different fund) and Jeff's separate leveraged-ETF decision; it is not an execution tweak.

## 5. No-borrow accounts: the biggest real-money gap found

Alpaca has no cash accounts (fact table). The second "no borrowing" lock becomes **account configuration
`max_margin_multiplier = "1"` + `no_shorting = true`**, read back by the engine before every live run. With
multiplier 1, buying power ≈ cash, and pre-open buys can't count on sells that haven't filled yet (grade C until
tested). Simulated:

| Strategy | Capital | Normal (paper-like) drag / TE | No-borrow, engine as is | No-borrow + clip fix |
|---|---|---|---|---|
| B1 | $10k | −2 / 26 | −11 / 70 (81 rejected buys) | +11 / 45 |
| B1 | $1M | −2 / 27 | **+590 / 922, 56% idle cash** | +12 / 45 |
| R4-1 | $10k | +6 / 19 | +2 / 40 (313 rejected) | +15 / 29 |
| R4-1 | $1M | +7 / 19 | +7 / 41 | +15 / 28 |
| R7-1 | $10k | −19 / 106 | −3 / 434 (739 rejected) | +1 / 149 |
| R7-1 | $1M | +72 / 110 | +157 / 539 | +92 / 153 |

Why B1 collapses at $1M without the fix: an all-in buy of 99% of equity reserves 99% × 1.02 (the 2% collar limit)
> 100% of cash and is rejected every retry; at small sizes the fractional remainder leaves headroom. **The fix
(GO_LIVE Part F hook 8, extended):** before submitting, shrink buys so Σ qty × limit ≤ buying power; mark the
shortfall incomplete so the repair path buys it after the sells have filled. Cost: ≈ 13 bps/yr for B1, 9 for R4-1,
20 for R7-1, mostly a one-session delay on the part of a rotation funded by sells. **G5 note (for the Part B
owner, not changed here):** B1's TE vs research under no-borrow + clip is 45 bps at every size, above G5's 30;
either G5 is measured with the account mode that will be used (as the gate text says: "the order style that will
actually be used") and the 30 bps bar re-examined, or multiplier 2 is used with the engine's own cash check as the
only lock (a missed sell + filled buy then leaves an overnight debit, ≈ 1–2% of B1 order days). Claude's
recommendation: **multiplier 1 + clip** (true no-borrow, consistent with CLAUDE.md §4 and Part A's "no margin").

**Update 2026-11-02: post-open buy leg** (`src/alpha_bot/execution/postopen.py`). The one-session delay is gone:
after the auction, once the sells have filled, a second engine pass buys the clipped part the same morning as
collared `day` limits, inside the same never-borrow budget. Re-run (`scripts/scaling_playbook.py`, DEV, fractional,
drag / TE vs research; `next_day_lag` = the clip with the next-day repair, as in the table above):

| Strategy | $10k | $100k | $1M | `next_day_lag` $10k / $1M |
|---|---|---|---|---|
| B1 | −2 / 26 | −2 / 27 | −2 / 27 | +12 / 47 · +12 / 45 |
| R4-1 | +5 / 19 | +5 / 19 | +7 / 19 | +15 / 30 · +14 / 28 |
| R7-1 | −17 / 113 | +2 / 113 | +68 / 116 | +0 / 144 · +81 / 146 |

The no-borrow mode now costs ≈ 0 against the old paper-like model (`margin_legacy`) for B1 and R4-1 (R7-1: drag
≈ 0, TE +5–7 bps), and B1 passes G5 (≤ 30 bps)
at every size with fractional legs; with whole shares only it first passes at $25k (TE 30), as before.

## 6. Staged capital ladder (pre-written rules)

Rungs (account size = Jeff's deposit = `capital_cap`):

| Rung | Capital | Minimum time at rung | Who may hold it |
|---|---|---|---|
| R1 | $5,000 (fractional verified) or $25,000 (whole only) | 3 months: ≥ 63 sessions **and** ≥ 3 executed rebalances | any candidate that cleared Part B |
| R2 | $25,000 | 3 months, ≥ 3 rebalances | B1, R4-1, R7-1 (R7-1's ceiling) |
| R3 | $100,000 | 3 months, ≥ 3 rebalances | B1, R4-1 |
| R4 | $250,000 | 6 months (≥ 126 sessions) | B1, R4-1 |
| R5 | $1,000,000 | 6 months | B1, R4-1 (above $1M: a fresh capacity study first) |

Never more than 5× per step; never a raise in the first 3 months (Part D.5). Fastest path R1 → R5: 21 months.

**Promotion: all must hold over the rung's window. Claude checks, writes the evidence in ISSUES.md, then asks
Jeff (a raise is a real-money decision, CLAUDE.md §3).**

- P1 Time at rung met (table).
- P2 Live vs simulator (same order policy and account mode, dividends added back): annualized TE ≤ 100 bps,
  cumulative gap within ±0.50%, no 5-session break.
- P3 Fills: notional-weighted mean slippage vs the official open ≤ 5 bps on legs with ≥ $100M ADV, ≤ the model's
  per-symbol cost (½ p90 spread + impact) on thinner legs; every fill worse than 25 bps (liquid) / 2× model (thin)
  explained in writing.
- P4 Fees ≤ 2× the model (`FeeSchedule`) for the window.
- P5 Operations: last 4 weekly digests green; no reconciliation halt that needed a human; every buying-power
  rejection or clip completed by the repair path within 2 runs; one kill-switch `halt` drill at the rung (set,
  verify no orders, clear).
- P6 Capacity at the **next** rung, from a fresh `scripts/liquidity_probe.py` run: every leg's largest position
  ≤ 5% of ADV and p95 trade ≤ 1% of ADV; any leg whose p95 trade exceeds 25% of its median opening print must
  trade as a `day` limit instead of OPG (to build) or the rung is blocked.
- P7 `scripts/scaling_playbook.py` at the next rung passes G5 (with the account mode in use).
- P8 Jeff's dated approval line in ISSUES.md; `config/live.json` and `LIVE_CAPITAL_CAP` updated by the Part D.5
  procedure.
- Not a criterion: P&L, in either direction.

**Demotion: objective and automatic. Claude may lower, never raise.** Mechanism (to build with hook 8):
`config/live.json` gets `active_cap ≤ capital_cap`; the engine sizes with min(equity, active_cap); Claude may lower
`active_cap` by commit without Jeff (risk-reducing), and the surplus stays as cash in the account.

- D1 Live-vs-sim TE > 150 bps over the trailing 63 sessions, or cumulative gap beyond ±1.0% → stop new buys
  (`halt`) until explained; a bug → fix and resume; a cost-model miss → demote one rung and re-model.
- D2 Mean fill slippage > 2× model for 2 consecutive calendar months → demote one rung.
- D3 Capacity breach at the current rung (re-probe each quarter: a leg's ADV falls so P6 fails at the current
  size) → demote to the largest rung that passes; a fund closure or liquidation notice → that leg to cash at the
  next rebalance and a re-registration question.
- D4 Position value > cap × 1.10 (Part D.3), a reconciliation mismatch not self-healed within 2 runs, or account
  configuration drift (multiplier ≠ 1, shorting on) → `halt` (existing safety path), then fix.
- D5 Two demotions within 12 months → back to R1 and a written review.
- Not a trigger: losses. Drawdowns are expected (B1 −43% in the 2000–02 rehearsal).

## 7. Follow-ups (logged in ISSUES.md)

1. Hook 8 scope: buying-power clip at the limit price + repair; account-config check (`max_margin_multiplier ==
   "1"`, `no_shorting == true`, `fractional_trading == true`) instead of "is a cash account"; `active_cap`.
2. Verify the pending-sell buying-power behavior on paper: one paper account at `max_margin_multiplier = "1"`
   (account setting: main session's call).
3. Per-symbol order style (`day` limit after the open, or a smaller-than-auction OPG) for thin legs (EFO, TYD)
   before R7-1 trades real money.
4. G5 threshold vs the no-borrow account mode: Part B owner's decision.
5. GO_LIVE Part A point 4 corrected (no cash accounts at Alpaca).

## Limitations

- Today's ADV and spreads applied to 2016–2022 trades; the √-law with coefficient 1 is a rule of thumb (± 2×).
  Leveraged-ETF liquidity is partly "hidden" (market makers create units against the underlying), so ADV-based
  impact is pessimistic for EFO/TYD at small sizes, but their quoted spreads are real.
- EFO and TYD use synthetic series in research (stale actual prints) and here; the synthetic high/low equals
  max/min(open, close), which understates `day`-limit fills.
- Spreads were sampled on 5 sessions × 3 one-minute windows; the opening print on 5 sessions.
- No-borrow behavior is modeled, not observed (grade C until the paper test).
- Adjusted prices: whole-share granularity is slightly understated in early years (as in the earlier study).
