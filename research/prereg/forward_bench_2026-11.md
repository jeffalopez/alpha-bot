# Pre-registration: FWD-BENCH three near misses, forward only (EXPLORATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. Three strategies we already built came close in their backtests but failed one bar each. We can't learn more
   from old data (we've seen it), so we start pretend (virtual, no orders) copies of them on live prices from the
   30 Nov 2026 close.
2. Their rules are frozen as they were tested. Nothing gets tuned.
3. After two years (30 Nov 2028) each one is judged once against SPY and against a plain SPY + T-bill mix with the
   same ups and downs. To pass, it must beat SPY, fall no deeper than SPY, and beat the mix by more than luck.
4. Honestly, two years is very short. A real but small edge will most likely *not* show up in time (§6). The usual
   result will be "not proven", and that's expected.
5. A pass only makes a strategy a reserve candidate for a paper account. It never moves money by itself. Cost:
   about 2 seconds of compute a day in a job that runs anyway.

Registered: **2026-11-22**, before the first counted forward session. The config entries
(`config/paper_slots.yml` → `virtual.strategies.bench_*`) and their tests were written first, in the same commit.
Nothing below may change after a forward result is seen. Amendments must be dated, made before the look they
affect, and may only make bars stricter.

**Results seen so far:** every member's PRE_DEV and DEV backtests (their own results files, §0). DEV can't count
as evidence for them. Also, a local timing dry run on 2026-11-22 (§8) printed each spec's virtual returns for the
15 sessions 2026-10-30 → 11-20. Those sessions fall **before** this file's window and were seen after the specs
were frozen. They are not used for anything.

## 0. Selection (at most 4; existing code only, no new module, ISSUES.md → Decisions 2026-11-19)

Criteria: built and registered; long-only, no borrowing, low turnover (passed Carver's speed limit); a near miss or
a plausible goal fit (≈ SPY's return or better at a shallower drawdown in a backtest window); **not** already a
paper slot or virtual ledger; live inputs available to the virtual runner (Alpaca ETF bars; the only signal input
it serves is FRED VIX).

| Candidate | Decision | One-line reason |
|---|---|---|
| MOM-QQQ `qqq_voltarget` | **PICK** | B1's frozen rule on QQQ: PRE_DEV CAGR 11.4% vs SPY 8.9% at DD −44.5% vs −55.2%, and DEV 12.5% vs 11.6% at −22.0% vs −33.7%. Failed only SPA (p 0.18). The best goal fit we have ([mom-qqq](../results/mom-qqq.md)) |
| R6-1 `spy_crash_only` | **PICK** | SPY unless 20-day vol > 25%: PRE_DEV CAGR 8.6% vs 8.4% at −50.1% vs −55.2%, DEV 10.7% vs 11.6% at −23.5% vs −33.7%. Failed only "DD ≤ 0.8× SPY". It's a "SPY with a seat belt" book ([rerun-r6-1](../results/rerun-r6-1-crash-only.md)) |
| GEM `gem_dual_mom` | **PICK** | Monthly SPY / EFA / AGG switch: PRE_DEV 9.8% vs 6.5% at −23.5% vs −55.2%, passed every bar except SPA (p 0.23). DEV lost (4.9% vs 11.6%). The one rotation-style book, and the most-followed retail rule ([gem-dual-mom](../results/gem-dual-mom.md)) |
| TMB-I momentum (braked or unbraked) | reject | Needs the point-in-time top-1000 universe and share counts. The virtual runner can't build that, and the braked version failed on DEV ([tmb-investable](../results/tmb-investable.md)) |
| C3 `b1_growth_trend` | reject | Needs ALFRED UNRATE vintages (the runner only serves VIX). It also failed again on unseen 1961–92 data ([LH](../results/long-history-near-misses.md)) |
| GP long leg | reject | No ETF-proxy strategy exists (a French portfolio only). Building one would be a new spec |
| SCV-INTL | reject | Tested on French data only, with no registered ETF strategy. The US version already runs as `fwd0_scv_avuv` / `fwd0_scv_ijs` |
| SB-1 (growth + SCV) | reject | Failed on DEV. Its parts already run (slot5 `core_growth`, `sb3_superbot`, `fwd0_scv_*`), so it adds little new information |
| C1 `factor_etf_voltarget` | reject | 0.97 daily correlation with B1 on DEV: a near copy of slot1 |
| B2 `spy_trend_vol`, R5-1, trend-def-12m, R3-1 abroad/IWM, Halloween | reject | Return far below SPY (crash-protection sleeves, CAGR 3–7%): not goal fits |
| country-mom, NI-quarterly | reject | Failed the speed limit (turnover) as well as SPA |

## 1. Hypothesis

Each frozen member, run forward on live prices at 5 bps, ends the window with **more total return than SPY, a
max drawdown no deeper than SPY's**, and a positive mean daily return over the same-risk SPY + T-bill mix. Prior,
from the backtests (excess CAGR vs SPY: QQQ +2.5 / +0.9 pp, crash-only +0.1 / −0.9 pp, GEM +3.3 / −6.7 pp on
PRE_DEV / DEV): true information ratios vs the mix of **≈ 0 to 0.5**, at best.

## 2. Mechanism (why each might work forward; none is new)

- `qqq_voltarget`: the vol-target premium that B1 earns on SPY (lower drawdowns, leverage-averse investors), on a
  higher-beta, higher-growth index. Risk: the 1999–2022 tech run is the whole backtest.
- `spy_crash_only`: volatility clusters, and returns after high-vol days are worse per unit of risk (Moreira-Muir).
  It cuts exposure only in clearly stressed markets, so it keeps most of SPY's bull-market return.
- `gem_dual_mom`: time-series and cross-sectional momentum (Antonacci 2014). Who pays: slow-moving allocators.
  Risk: whipsaw in choppy markets (it lost on DEV).

## 3. Exact spec (frozen; `config/paper_slots.yml` at this commit)

| Entry | Strategy, params | Symbols | Lookback | Rebalance |
|---|---|---|---|---|
| `bench_qqq_voltarget` | `qqq_voltarget` {σ* 0.16, vol window 20, band 0.10, symbol QQQ, cash BIL} | QQQ, BIL | 320 | daily check, trade if \|Δw\| > 0.10 |
| `bench_spy_crash_only` | `spy_crash_only` {v_hi 0.25, v_target 0.20, vol window 20, band 0.10, cash BIL} | SPY, BIL | 320 | same |
| `bench_gem_dual_mom` | `gem_dual_mom` {lookback 252, SPY / EFA / AGG, cash BIL} | SPY, EFA, AGG, BIL | 400 | month-end close |

- **Free parameters: 0.** All values are each strategy's registered defaults. Cash is BIL, the virtual runner's
  T-bill ETF, where the backtests used FRED DTB3 `CASH` (for GEM's absolute-momentum test too). That's an
  implementation difference, disclosed, not a choice made after seeing results.
- **Clock:** day 0 = the **Mon 2026-11-30 close** (first decision); first simulated fill = Tue 2026-12-01 open.
  Sessions = NYSE sessions after day 0: **252 = 2027-12-01, 504 = 2028-11-30.**
- **Data:** the virtual ledgers (`state/virtual/bench_*.json`, `reports/virtual/bench_*/equity.csv`, Alpaca
  `adjustment=all` total-return bars, fills at the next open + 5 bps, 1% cash buffer). SPY = the same runner's SPY
  total-return close series. BIL = its BIL close series.
- Any change to a spec, symbol, cash asset, cost or lookback is a **new version**: a new prereg, a new entry name and
  its own clock. Engine bug fixes that leave the decisions unchanged are not versions. A fix that changes past
  decisions voids that member: ENDED, and it restarts as a new version.

## 4. Comparisons

Over sessions 1…T (daily returns r_t on the ledger's equity; r^SPY_t, r^BIL_t from the same bars):

- **vs SPY:** total-return difference Π(1 + r) − Π(1 + r^SPY), and max drawdown (close-to-close, from the window's
  start) of each.
- **vs the same-risk mix:** c = min(1, σ(r) / σ(r^SPY)) over the window. m_t = c · r^SPY_t + (1 − c) · r^BIL_t
  (rebalanced daily, cost-free, which slightly favours the mix). d_t = r_t − m_t. The statistic is the one-sided
  Newey-West (lag 10) t of mean(d) > 0. This matches the vol-matched SPA idea: a de-risked book must beat
  "just own less SPY".
- Reported, no bar: each member's Sharpe in excess of T-bills, the same for SPY, each member's correlation with
  slot1 B1, slot9 SPY and each other, turnover, exposure, and B4-style crash ratios if SPY falls ≥ 10%.

## 5. Verdict rule (single shot per look; no peeking in between)

**Look 1, session 252 (2027-12-01): KILL only.** A member is **KILLED (FAIL)** if t ≤ −2.33 vs the mix (a clear
shortfall, one-sided 1%), or **ENDED** if its ledger has been stuck (`waiting`) for ≥ 20 consecutive sessions for
a reason that can't be fixed (instrument delisted or no longer on Alpaca). Otherwise it continues. No PASS is
possible at look 1.

**Look 2 (final), session 504 (2028-11-30).** A member **PASSES** only if all of these hold:

| # | Bar |
|---|---|
| G1 | Total return > SPY's over sessions 1–504 |
| G2 | Max drawdown ≤ SPY's max drawdown over the same sessions (in depth) |
| S1 | Holm-adjusted one-sided p ≤ **0.10** for d vs the same-risk mix, across the members still alive at look 2 (family size 3) |
| A1 | A fresh independent audit (CLAUDE.md §6) of the ledgers, the evaluator and a from-bars re-run of each member's decisions: same decisions, same equity within 1 bp/day |

Otherwise **FAIL**. There is no third look and no extension. If the evaluator can't run on the look date, the
look moves to the first session it can, with the window still ending at session 504.

**What a PASS means:** grade **C** forward evidence ("beat SPY at no deeper fall, and beat the same-risk mix,
over 2 forward years"), never "beats SPY" at grade A. It makes the member eligible as a bench candidate (§7) and
for a confirmation prereg. It is **never** a route to real money by itself (CLAUDE.md §4; GO_LIVE + Jeff).

## 6. Honest power (gate-power study, [gate_power_2026-11](../results/gate_power_2026-11.md))

With the study's closed form (it matches the Monte Carlo within 1–3 pp), power ≈ Φ(IR · √years − z). S1 over 2
years at Holm's worst-case step (Bonferroni α = 0.10/3, z = 1.83):

| True IR vs the mix | 0.25 | 0.5 | 1.0 | 1.5 | 2.0 |
|---|---|---|---|---|---|
| Power of S1, 504 sessions | 7% | 13% | 34% | 61% | 84% |
| (Holm's last step, α 0.10, z 1.28) | 18% | 28% | 55% | 80% | 94% |

80% power needs IR ≈ 1.9. The plausible true IR (§1) is 0–0.5, so **the most likely outcome is FAIL by power**,
and that's accepted. G1 + G2 alone would often be passed by a zero-edge book in a calm or falling market (not estimated
here). That's why S1 is required, and why forward return alone is never a ranking key. Look 1's KILL only has power
against large shortfalls (t ≤ −2.33 at 1 year needs an IR of about −2). What this test buys cheaply: a clean,
untouched two-year record of three plausible books, available to later decisions as context and as a
pre-registered bar.

## 7. Interaction with slot checkpoints (SC-2026-11 §7, the bench)

- This file **doesn't amend** `research/prereg/slot_checkpoints_2026-11.md`. Before a PASS, every `bench_*` member
  is **not** bench-eligible (SC E2: they failed their backtest bars). `scripts/slot_checkpoints.py` already lists
  only its `BENCH` entries, so nothing changes there now.
- After a look-2 PASS, a member becomes eligible as a bench candidate at grade **C** (the lowest grade, so it ranks
  below every backtest-PASS entry). It is added to `BENCH` by a dated ISSUES.md decision that cites this file, and
  it still has to meet SC E1, E3 and E4 (≥ 63 sessions: met; new instruments or go-live question; forward
  correlation ≤ 0.90 with the remaining real slots). `bench_spy_crash_only` will likely fail E4 against slot9 SPY,
  and `bench_qqq_voltarget` may fail it against slot1 B1. That's reported, not pre-judged.
- Nothing here changes any paper slot, the forward exam FX-2026-11, or FWD-0 / FWD-AI / FWD-FED.

## 8. Cost

The three entries add 3 small ledgers to the existing daily `virtual` job (ETF bars only, ≤ 4 symbols each).
A local `python -m alpha_bot.execution.virtual --only bench_* --dry-run` (2026-11-22, cold cache, Alpaca bar
fetch included, 15 sessions each) took **3.2 s wall in total, of which ≈ 1 s is Python start-up**. That means ≈ 1–2 s
added per daily run. On GitHub Actions, which bills each job by the minute rounded up, that's ≈ 0 extra minutes
nearly every day. No paid data, no LLM usage.

## 9. Multiple testing and trial accounting

- Family `fwd_bench`, size 3 (S1 is Holm-corrected within it). These are forward tests of specs already in the
  registry. Their backtest rows stay as they are.
- **Registry rows now: 0.** At the final look (or at a KILL / ENDED), each member logs **one** row
  (`kind="exploration"`, `prereg="forward_bench_2026-11"`, period 2026-12-01 → its last session), following
  `e13d_forward.md`: **N + 3** in total. The harness extension that admits these post-2022 rows must accept only
  this window. Audit re-runs are `kind="rerun"`.
- Each look is logged once in RESEARCH.md and ISSUES.md → Decisions with the evaluator's commit.

## 10. Integrity rules

- The evaluator (`scripts/forward_bench.py`, to be written and tested on synthetic data **before 2027-12-01**)
  implements this file and may not change any number in it.
- Ledgers are append-only (`execution/virtual.py`: recorded decisions are never rewritten).
- Between the looks, weekly reports may print the leaderboard (as for every virtual entry). Nothing acts on it: no
  member is promoted, resized, retuned or replaced on interim numbers, and no other strategy's selection uses them.
