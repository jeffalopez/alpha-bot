# Pre-registration: FWD-AI-1 "AI analyst" forward test `ai_tilt_top100` (EXPLORATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. Your friend's edge is reading 10-Ks and earnings releases and judging them. This test has Claude do the same
   reading every day for the ~100 biggest US companies and score each filing with a fixed checklist.
2. A pretend (virtual, no orders) portfolio holds those 100 companies by size and leans a bit toward the
   companies with good scores and away from bad ones. We compare it with the same portfolio without the lean.
3. It can only be tested going forward: Claude has read the news of 2016–2022, so any "backtest" would be cheating.
4. The rules below are written before any score exists. The earliest verdict is **2027-12-01** (12 monthly
   rebalances); a second and final look is **2028-12-01**. One year is short, so a pass needs a strong effect.
5. A pass only earns a bigger follow-up test. It never moves money by itself.

Registered: **2026-11-02 (UTC), before any score exists and before any forward return of either portfolio.** No
score file has been written; the scoring rubric (`ops/routines/ai_analyst_rubric.md`, version **1.0**), the
strategy code and the routine are written after this file and must implement it. Nothing below may change after a
forward result is seen. Amendments are allowed only before the first tilted decision (2026-11-30 close), must be
dated, and may only make the bars stricter.

**Results seen so far:** none. There is no backtest and there will never be one (§2). Literature: the graded note
in `research/topics/ai-ml-prediction.md` → "LLM reading of filings and earnings text (2026-11-02)" (published
studies are in-sample to the models' training data: grade B/C at best).

## 1. Hypothesis

For the ~100 largest US-listed common stocks (domestic SEC filers, §4.1), a fixed-rubric LLM reading of each new
earnings release (8-K Item 2.02, exhibit 99.1), 10-Q and 10-K, aggregated per company with a 91-day half-life,
ranks next-month total returns: the monthly cross-sectional Spearman IC of the company score is > 0. A cap-weighted
portfolio tilted ±50% by that score beats the identical untilted cap-weighted portfolio after 5 bps costs.
Expected effect (honest prior): small. Large caps are the most efficient segment; a plausible forward IC is
0.00–0.05, i.e. an active return of 0–1%/yr on a tracking error of ~1.5–3%/yr. A 12-month sample detects only an
IC ≳ 0.065 (§7), so the most likely 12-month outcome is "not decided" (extend), not PASS.

## 2. Mechanism, and why forward-only

- **Mechanism (who pays):** slow or inattentive digestion of long, dense disclosure (Cohen-Malloy-Nguyen "Lazy
  Prices": changes in 10-K language predict returns; post-earnings drift). Counterparties are investors who trade on
  headline numbers and price in the tone/guidance/risk content of the text slowly. Mega-caps have the most analyst
  coverage, so any edge here is the hard case; if it exists at all it should be small.
- **Why no backtest:** any LLM available to us was trained on text through its cutoff, including the 2016–2022
  outcomes of the very filings it would score (look-ahead / memorization: Glasserman-Lin 2023 and the
  memorization critiques in the research note). A historical test cannot separate reading skill from recall.
  Forward-only removes that: every filing scored here is filed after the model's training cutoff, and every return
  that counts is earned after the score is written.
- **Who is on the other side, and what would make it disappear:** cheap LLM reading is now everywhere. If the
  market already prices filing text within days, the IC is ≈ 0 and the test says so. That is a real, useful result.

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | Text-based anomalies (Lazy Prices, PEAD) are long-lived; LLM-specific evidence is 2021+ and in-sample (grade C/B) |
| Pervasive | Published LLM results are strongest in small caps; this test deliberately uses large caps only (the investable, hardest case) |
| Robust | One rubric, one tilt rule, no variants (§4.4); no plateau test possible (forward) |
| Investable | Monthly rebalance of 100 mega-caps, ≤ ±50% of cap weight: turnover and costs are small |
| Intuitive | §2 |

## 4. Exact spec (frozen)

### 4.1 Universe
- `research/universe/top100_us_2026-10-30.csv`: the 100 largest US-listed common stocks by market capitalization at
  the 2026-10-30 close among companies that file 10-K/10-Q with the SEC (domestic filers; 20-F/40-F foreign filers
  and ADRs excluded because they don't file the forms we read), one line per company (one share class), built by
  `python -m alpha_bot.data.top100` from SEC `company_tickers.json` + XBRL `dei:EntityCommonStockSharesOutstanding`
  × the 2026-10-30 close. Source and date are in the file header.
- **Refresh quarterly** (first weekend of Feb/May/Aug/Nov) by the same command, as a new dated file. A snapshot is
  used for decisions dated on or after its own date. Both portfolios switch together. This is part of the spec, not
  a change. Survivorship bias is irrelevant forward: the list is fixed before the returns it is judged on.

### 4.2 Scores
- Per filing, Claude (model id recorded per row) fills the rubric v1.0 JSON from the supplied filing text only
  (no web, no recall of later events). Fields: `guidance_change`, `risks_materializing`, `promises_kept`,
  `balance_sheet_stress`, `surprise_vs_prior_tone` (integers −2..+2), `confidence` (0..1), a ≤ 2-sentence
  rationale citing the filing section. Validator: `src/alpha_bot/research/ai_scores.py`.
- Filing composite c = (guidance_change − risks_materializing + promises_kept − balance_sheet_stress +
  surprise_vs_prior_tone) / 5 ∈ [−2, 2] (positive = good news).
- **Point-in-time:** a row counts for decision date d only if its `scored_at` UTC date < d **and** its filing
  `accepted` UTC date < d (strictly before), its `rubric_version` is `1.0`, and it validates. Rows that fail any check
  are ignored (and counted, §6 P3).
- Company score at d: S = [Σ_k w_k c_k / Σ_k w_k] × max_k δ_k with δ_k = 0.5^(age_k / 91 days), age from the filing's
  accepted date to d, w_k = δ_k × confidence_k, over the company's counted filings of the last 365 days. No filing →
  S = 0 (neutral). Tilt signal s = clip(S, −1, 1).

### 4.3 Portfolios (virtual runner, `config/paper_slots.yml` → `virtual.strategies`)
- **Benchmark `top100_capweight`:** weight ∝ snapshot market cap × (adjusted close_d / adjusted close at the
  snapshot date) (split-safe drift of cap weights), capped at 10% per name with the excess redistributed pro rata to
  the uncapped names, fully invested. Monthly rebalance at the last session of each month (decide at close, fill at
  next open, 5 bps slippage, the runner's 0.2% band).
- **`ai_tilt_top100`:** the benchmark's pre-cap cap weight × (1 + 0.5 × s), renormalized to 1, then the same 10%
  cap. With no counted scores it is exactly the benchmark. Same schedule, costs and engine.
- SPY total return is reported next to both (the runner does this).
- Both start at the 2026-10-30 close (first fill 2026-11-02 open: future at registration) and run untilted until
  scores land. **The verdict clock starts at the first tilted rebalance, the 2026-11-30 close** (scores for the
  Q3 2026 filings, filed ~2026-10-01 → 11-30, are written in November by the routine's backfill; they are all after
  the model's training cutoff). If fewer than 50 universe names have s ≠ 0 at the 2026-11-30 decision, the clock
  starts at the first month-end where ≥ 50 do (coverage only, decided without returns), and every date below shifts
  by the same number of months.

### 4.4 Free parameters (3, fixed now, never tuned)
| Parameter | Value | Source |
|---|---|---|
| tilt | 0.5 (±50% of cap weight at |s| = 1) | owner's spec (moderate active risk for a mega-cap tilt) |
| half_life_days | 91 | one fiscal quarter: a score is half-stale when the next quarter's filing is due |
| score_scale | 1.0 (s = clip(S/1.0, −1, 1)) | rubric scale: a composite of ±1 = "clearly better/worse on balance" |
Structural, not free: 10% name cap, monthly rebalance, 365-day max age, rubric v1.0.

## 5. Data
Forward only, from the 2026-10-30 close. Prices: the virtual runner's Alpaca total-return bars. Scores:
`research/ai_scores/<YYYY-MM-DD>.jsonl` committed to the repo (reach `main` → the verified release, which is what
the virtual job runs). A score that reaches the release only after a decision is simply not used for it.

## 6. Primary metric and bars (at the verdict, all must hold for PASS)

Months = the monthly holding periods after the clock start (12 at the first look).

| # | Bar | Pass rule |
|---|---|---|
| P1 | Forward IC: per month, Spearman correlation across universe names with s ≠ 0 at the decision between S and the next month's total return (decision close → next decision close); mean over months | mean > 0 and t = mean / (sd / √months) ≥ **2.24** (two looks, Bonferroni α = 0.025 one-sided each). Months with < 20 scored names are skipped and counted |
| P2 | `ai_tilt_top100` vs `top100_capweight`, after costs, same days | cumulative active return > 0 **and** information ratio (annualized mean daily active return / annualized TE) ≥ 0.50 |
| P3 | Process integrity | ≥ 95% of score rows valid; **zero** rows with `scored_at` ≤ `accepted` (a timestamp bug = look-ahead: voids the test until fixed and re-audited); every row has model id + rubric 1.0; from 2027-02-01, ≥ 70% of universe names have a counted filing in each trailing 100 days |
| P4 | Audit | A fresh independent audit (CLAUDE.md §6) of code, score files and ledgers before the verdict is written |

SPY: reported (tilt − SPY, benchmark − SPY), **no bar**: the hypothesis is the tilt, and top-100-vs-S&P-500
concentration is not part of it. The clean comparison is P2's.

**Verdicts.** Look 1 at **2027-12-01**: PASS if P1–P4 hold; KILL as below; otherwise EXTEND. Look 2 (final) at
**2028-12-01** (24 months): PASS if P1–P4 hold over all 24 months; otherwise FAIL. No third look. PASS = candidate
for a confirmation prereg (e.g. a paper slot or a wider universe); never live money directly (CLAUDE.md §4).

**Kill (stop early, FAIL):** from month 6, at any monthly check, mean IC < 0 with t ≤ −2.0 (it is actively
harmful); or P3's timestamp bug found and not fixable without rescoring; or the scorer can't run for 30
consecutive days. Monthly numbers are otherwise informational: no other early decision.

## 7. Power (why 12 months is short)
With ~100 names the monthly IC's standard deviation is ≈ 1/√100 = 0.10, so t ≈ IC × √months / 0.10: 12 months need
IC ≳ 0.065 for t ≥ 2.24, 24 months ≳ 0.046. The prior (§1) is below that, so EXTEND or FAIL are the likely results.
That is accepted: it costs plan usage only, no money, and a null is informative.

## 8. Multiple testing and trial accounting
- Family `fwd_ai_analyst`, size 1 (one rubric, one tilt, one universe). Backtest registry rows: 0 (no backtest).
- **Any change** to the rubric, the composite, the aggregation, the tilt rule or the universe rule is a new version:
  a new prereg (`forward_ai_analyst_<date>_v2.md`), a new virtual entry name, its own clock, and the family grows;
  P1's t threshold becomes 2.24 × √(versions) rounded up to 0.01 for every version's verdict. Model upgrades by the
  routine platform are recorded (model id per row) but are not a version change; a verdict reports IC by model id.
- Prompt/plumbing fixes that don't change what the model is asked (fetching, parsing, caps) are not versions.

## 9. Integrity rules
- The scorer sees only the filing text the routine supplies (`data/edgar_filings.py` packets) and the rubric. No
  web search, no fetches beyond www.sec.gov / data.sec.gov, no prices, no other companies' scores.
- Score files are append-only: a committed row is never edited; a re-score is a new row that the aggregation ignores
  (first valid row per accession counts).
- Nothing here feeds any other strategy, slot or research selection.
