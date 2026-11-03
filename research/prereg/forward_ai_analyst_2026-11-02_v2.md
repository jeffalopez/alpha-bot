# Pre-registration: FWD-AI-2 "AI analyst" variant family (EXPLORATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. FWD-AI-1 has Claude score the filings of the 100 biggest US companies. One year of that can only spot a large
   effect, so this adds a few side-by-side pretend (virtual, no orders) portfolios that get evidence faster.
2. The one that costs extra AI reading: the same checklist on the press releases of the **next 400** companies
   (ranks 101–500). Four times as many companies makes a real effect visible about twice as fast.
3. Two more cost nothing extra: they reuse the same daily scores to ask "hold the lean 3 months instead of 1?" and
   "is the signal mostly in the worst-scored companies?" They inform the design of any follow-up but can't pass.
4. The rules are written before any score of the new companies exists. Earliest verdict **2027-12-01**, final
   **2028-12-01**. A pass only earns a follow-up test; nothing here moves money.
5. Honest cost: adding a second scored test makes FWD-AI-1's own bar stricter (its §8 rule). That is the price of
   a second, independent shot at a bigger, less-watched universe.

Registered: **2026-11-02 (UTC)**, before any next-400 score exists, before the next-400 universe file is committed,
and before any forward return of any portfolio named below (all of them start at the **2026-11-30 close**, §4.4).
FWD-AI-1 (`research/prereg/forward_ai_analyst_2026-11.md`, "v1") is **not edited**: its universe, rubric, scores,
routine, tilt and ledgers are untouched. This file is its §8 "v2" (a universe/scope change), plus two zero-cost
diagnostics that carry no verdict. Amendments only before the 2026-11-30 decision, dated, and only stricter.

**Results seen so far:** none for any member. No backtest exists or may be run (v1 §2: recall contamination).
Literature: `research/topics/ai-ml-prediction.md` → "LLM reading of filings and earnings text (2026-11-02)".

## 1. Members and the question each answers

| Member | Ledger(s) (`config/paper_slots.yml` → `virtual`) | Extra AI usage | Verdict? | Question (literature) |
|---|---|---|---|---|
| **V2 breadth** | `ai_tilt_next400` vs control `next400_capweight` | yes (§5) | **yes** | Does the v1 rubric rank returns outside the mega-caps? Lopez-Lira-Tang (post-cutoff, B): the LLM headline edge is driven by smaller stocks; Kim-Muhn-Nikolaev (C): edge in small firms; Glasserman-Lin (B): "distraction" by the model's priors is worst for the largest names |
| **D-H horizon** | `ai_tilt_top100_h3` vs `top100_capweight` (and vs `ai_tilt_top100`) | none | no | Is the information slow (Lazy Prices, B: returns arrive over months, with later news) or fast (Lopez-Lira-Tang: next-day drift, decaying)? |
| **D-D direction** | `ai_q5_top100` and `ai_q1_top100` (spread = q5 − q1) | none | no | Is the signal mostly in the bad-news leg a long-only tilt barely uses? Lopez-Lira-Tang: short leg Sharpe 2.0 vs long 0.8; Stambaugh-Yu-Yuan 2012: anomalies concentrate in the short leg |
| **D-S depth** (statistic only, no ledger) | — | none | no | Does the earnings release alone carry the signal (the read V2 uses), or do the 10-Q/10-K add to it? Computed from v1's own rows (§4.5) |

Rejected and why: "top 200, full read" (≈ 2× v1's usage for +100 names: a small power gain); a full-read top 500
(≈ 5× usage, peak days ≈ 100+ filings, more than one routine run can score); a separate "skim" scoring run on the
top 100 (D-S answers the same question from rows we already have, at zero cost).

## 2. Hypotheses
- **V2:** for the next 400 US domestic filers by market cap, the v1 rubric (unchanged text, version 1.0) applied to
  each earnings release (8-K Item 2.02, EX-99.1) and aggregated exactly as v1 (§4.2 of v1: composite, 91-day
  half-life, confidence weights, 365-day max age) has a monthly cross-sectional Spearman IC with next-month total
  return > 0, and the ±50% cap-weight tilt beats the untilted cap-weighted next-400 book after 5 bps costs.
  Honest prior: IC 0.01–0.05 (less covered than the top 100, still large/mid caps; the published edges decay with
  LLM adoption).
- **D-H:** the 3-month-held tilt's information ratio vs the benchmark is ≥ the 1-month tilt's (slow information).
- **D-D:** the q5 − q1 equal-weight spread has a mean > 0, and more of it comes from q1 underperforming than from
  q5 outperforming.

## 3. Mechanism and who is on the other side
As v1 §2: slow digestion of dense disclosure; counterparties who trade headline numbers. Ranks 101–500 have fewer
analysts and less institutional attention per dollar, so slow digestion is more plausible there. What would kill it:
cheap LLM reading is everywhere, so the text may be priced within days; then IC ≈ 0 and the test says so.

## 4. Exact spec (frozen)

### 4.1 V2 universe
- `research/universe/next400_us_<date>.csv`: built by the v1 builder (`python -m alpha_bot.data.top100`, same
  sources, same domestic-filer and share-count rules) at the same close as the v1 snapshot it pairs with, ranking
  the top 500 and then **excluding every CIK in the v1 `top100_us_<same date>.csv`**, keeping the next 400 by market
  cap (ranks renumbered 101–500). Disjoint from v1 by construction, so V2's evidence is independent of v1's names.
- First file: the **2026-10-30** close, built 2026-11-02 (`--n 400 --exclude research/universe/top100_us_2026-10-30.csv`).
  Refreshed with every v1 refresh (same weekend, same close date); a snapshot is used for decisions dated on/after its
  own date. Part of the spec, not a change.

### 4.2 V2 scores
- Scored by a separate daily routine (`ops/routines/ai_analyst_next400.md`) that follows v1's routine prompt with
  scope overrides only: universe = the latest `next400_us_*.csv`; **earnings releases only** (`--kinds
  earnings_release`); ≤ 40 filings per run; rows in `research/ai_scores_next400/<YYYY-MM-DD>.jsonl` (never in v1's
  `research/ai_scores/`, so v1's input cannot change); same rubric text v1.0, same schema, same validator, same model
  family (Opus, model id per row). PRIOR context comes from the next-400 files only.
- Point-in-time and aggregation: identical to v1 §4.2 (a row counts for decision d only if `scored_at` and
  `accepted` UTC dates are both < d; first valid row per accession; S = [Σ w c / Σ w] × max δ; s = clip(S, −1, 1)).
  Rows with `kind` ≠ `earnings_release` in the next-400 files are ignored (and counted under P3).

### 4.3 Portfolios (virtual runner; decide at the month's last close, fill next open, 5 bps, 0.2% band)
- `next400_capweight`: v1's benchmark rule on the next-400 snapshot (cap × split-safe drift, 10% name cap,
  monthly). `ai_tilt_next400`: × (1 + 0.5 s), renormalized, same cap. No counted scores → exactly the control.
  The runner may process a day with ≤ 8 of the 400 symbols missing a bar (`max_missing: 8`; names without a close
  are left out of that decision, a held name without bars is marked and sold at its last close) so one delisting
  can't stall the record. Both V2 ledgers use the same setting.
- `ai_tilt_top100_h3` (D-H): v1's tilt rule but with s replaced by the mean of the v1 signals computed at this
  month-end decision and the two before it (each with only the rows counted at its own date; a decision before the
  clock start, or a name absent at it, contributes s = 0). Same universe, cap, costs, schedule.
- `ai_q5_top100` / `ai_q1_top100` (D-D): at each month-end, among top-100 names with a counted v1 score and a close,
  sort by S (ties: lower CIK first); q5 = the top ⌈20%⌉, q1 = the bottom ⌈20%⌉, equal weight within the leg. With
  fewer than 50 such names, both hold the equal-weighted top-100 universe (spread 0 by construction). Spread return
  = daily return of q5 − daily return of q1 (two long-only ledgers; no shorting anywhere).
- SPY total return is reported next to every ledger (the runner does this).

### 4.4 Clock
All five ledgers start at the **2026-11-30 close** (first fill 2026-12-01 open), the same date as v1's clock. V2's
clock starts there if ≥ 200 of the 400 names have s ≠ 0 at that decision; otherwise at the first month-end where
≥ 200 do (coverage only, decided without returns), and V2's dates below shift by the same number of months.

### 4.5 D-S statistic
At each look: v1's IC computed with S rebuilt from v1's own rows restricted to `kind == earnings_release`, next to
v1's full IC, same months and names. Informational.

### 4.6 Free parameters
None new. V2 inherits v1's three (tilt 0.5, half-life 91 d, score scale 1.0). Structural: next-400 rule, earnings
releases only, `max_missing` 8 (V2), D-H 3 tranches, D-D quintiles and the 50-name floor.

## 5. Usage (plan, not paid API) and data
- SEC EDGAR volume, ranks 101–500: ≈ 400 companies × 4 earnings releases = **≈ 1,600 filings/yr ≈ 6 per business day
  on average**; ~80% land in 4–5 weeks after each quarter end, i.e. **20–40 a day in season, 60+ on the peak days**
  (the 40/run cap then clears the backlog within days, inside the 45-day listing window). Back-fill of the Q3 2026
  season (≈ 350–400 releases since 2026-10-01) at 40/run, 5 runs/week: ≈ 2 weeks, before the 11-30 decision.
- Packet size: earnings-release packets are capped at 40,000 chars (results 30k + guidance 10k), typically
  15–30k ≈ 4–8k tokens, vs up to 80k chars (≈ 20k tokens) for v1's 10-Q/10-K packets. Per year V2 reads ≈ 1,600 ×
  ~6k ≈ 10M packet tokens vs v1's ≈ 400 × 6k + 400 × 18k ≈ 10M: **V2 ≈ 1× v1's usage (roughly doubles the AI
  analyst's total)**; ~60k packet tokens a day on average, up to ~250–300k on a capped peak day, before the
  routine's own overhead. Diagnostics: 0.
- Prices: the virtual runner's Alpaca total-return bars (free). Universe: SEC + Alpaca (free).
- If plan limits bind, the next-400 routine is paused first (`- PAUSED: ai-analyst-next400`); v1 keeps priority.

## 6. Bars

### 6.1 V2 verdict (all must hold for PASS)
| # | Bar | Rule |
|---|---|---|
| P1 | V2 forward IC (v1 §6 P1 definition, next-400 names with s ≠ 0; months with < 80 such names skipped and counted) | mean > 0 and t ≥ **3.17** |
| P2 | `ai_tilt_next400` vs `next400_capweight`, after costs, same days | cumulative active > 0 and IR ≥ 0.50 |
| P3 | Process integrity (v1 §6 P3 on the next-400 files, plus: only `earnings_release` rows) | as v1; coverage from 2027-02-01: ≥ 70% of names with a counted filing in the trailing 100 days |
| P4 | Fresh independent audit (CLAUDE.md §6) | before the verdict |
| P5 | Family selection: Hansen SPA (`backtest.validation.spa_test`) on the daily active returns of the four family series {v1 tilt − v1 control, V2 tilt − V2 control, D-H − v1 control, q5 − q1} against 0 | p ≤ 0.10 |

**Multiplicity (honest cost to v1).** Family `fwd_ai_analyst` now has **2 verdict-bearing versions** (v1, V2), so by
v1 §8 **both** need P1 t ≥ 2.24 × √2 = **3.17** (v1's bar rises from 2.24; nothing else about v1 changes). The
diagnostics D-H, D-D, D-S carry no verdict and are not versions. Any later prereg that picks a hold length,
direction or read depth from them counts **all three** as trials in its family (k = 1 + 3) and runs on a fresh
forward clock.

**Power.** With N names the monthly IC sd ≈ 1/√N (optimistic: names co-move): V2 (400 names, sd ≈ 0.05) needs a mean
IC ≳ **0.046 at 12 months**, ≳ 0.032 at 24. v1 at the new bar needs ≳ 0.092 at 12 and ≳ 0.065 at 24. So V2 is the
only member with a realistic 12-month PASS (if its IC is at the top of the prior); the honest expectation is
EXTEND at 12 months and a real verdict at 24.

### 6.2 Looks, kill, promotion
- **Look 1: 2027-12-01** (12 months), **Look 2 (final): 2028-12-01** (24). V2: PASS if P1–P5 hold; at look 1 KILL
  as below, otherwise EXTEND; at look 2 PASS or FAIL. No third look. PASS = candidate for a confirmation prereg
  (paper slot, wider read); never live money directly.
- **V2 kill (FAIL early):** from month 6, at any monthly check, mean IC < 0 with t ≤ −2.0; a P3 timestamp bug not
  fixable without rescoring; or the next-400 scorer can't run for 30 consecutive days.
- **Diagnostics** are reported at both looks (and monthly, informational). D-H: IR vs `top100_capweight`, IR of
  (h3 − `ai_tilt_top100`), and v1's IC at lags 1/2/3 months. D-D: spread mean and t (monthly), q5 − control and
  control − q1 legs (control = `top100_capweight`). They are dropped (ledgers moved to `skipped`) if v1 is killed or
  fails; they never PASS, are never promoted on their own, and never change v1 or V2.
- **SPY:** reported for every member (tilt − SPY, control − SPY); **no bar**. The clean comparisons are tilt vs its
  own cap-weighted control (V2: `next400_capweight`, which carries the mid-cap size exposure; v1: `top100_capweight`).

## 7. Integrity
- v1 §9 applies to V2's routine verbatim (filing text only, no web, untrusted text, append-only score files).
- V2 scores never feed v1 (separate directory, separate loader path) and nothing here feeds any other strategy,
  slot or research selection. No backtest of any member, ever (recall contamination, v1 §2).
- Registry: family `fwd_ai_analyst`, forward-only, 0 backtest trial rows. Versions: v1 (2026-11-02), V2 (this file).

## Amendment log
- 2026-11-03 (before any score or return; no bar changed): clock note: "2026-11-02" above is the US date; the
  registration commit (61c8bbb) is ~04:00 UTC 2026-11-03. The first next-400 file was built with
  `--candidates 1300` (the 400th name is a ~$18B cap, far inside the first 1,300 SEC tickers).
