# Pre-registration: FWD-FED-1 "AI Fed reader" forward test `spy_voltarget_fed` (EXPLORATION track, forward data only)

**For Jeff, in plain English (5 lines):**
1. Professional investors read every word the Federal Reserve publishes. This test has Claude read the Fed's main
   documents (the meeting statement, the Chair's press conference, and the minutes) and score each one with a
   fixed checklist: did the Fed sound tougher or softer than last time?
2. A pretend (virtual, no orders) copy of our champion strategy B1 holds less stock for three weeks after a
   "tougher" reading and a bit more after a "softer" one (never borrowing). We compare it with plain B1 and SPY.
3. It can only be tested going forward: Claude already knows what the Fed and markets did in the past.
4. Rules are written before any score exists. First look **2028-12-01**, final **2029-12-01**. There are only ~16
   Fed documents-events a year, so the honest expectation is "no proof either way"; it costs no money.
5. A pass only earns a bigger follow-up test. It never moves money by itself.

Registered: **2026-11-02 (UTC), before any Fed score exists and before any forward return of either ledger.** The
rubric (`ops/routines/fed_reader_rubric.md`, version **1.0**), the fetcher, the strategy and the routine are written
after this file and must implement it. Nothing below may change after a forward result is seen. Amendments are
allowed only before the first counted event (the 2026-11-18 minutes), must be dated, and may only make bars
stricter.

**Results seen so far:** none. There is no backtest and there will never be one (§2). Literature: the graded note
`research/topics/fed-communication.md` (2026-11-02): tone moves stocks on the day [B], post-event drift [C], no
out-of-sample LLM Fed-text return study [C].

## 1. Hypothesis

A fixed-rubric LLM reading of each new FOMC statement, Chair press-conference transcript and FOMC minutes, scored as
the **change** in hawkishness and risk tone versus the previous comparable communication, predicts SPY's excess
return over the next 15 sessions: the Spearman correlation ρ across events between the event score and that return
is > 0. Used as a ±50% dial on B1's exposure for 21 calendar days after each document, it beats plain B1 after 5 bps
costs. Expected effect (honest prior, §7 of the note): ρ ≈ 0.00–0.15; a net edge needs ρ ≳ 0.03–0.05. The test
detects only ρ ≳ 0.31–0.37 (§7), so **the most likely outcome is FAIL by power**, which is accepted.

## 2. Mechanism, and why forward-only

- **Who pays:** the stock reaction to Fed communication is mostly immediate (priced by the close of day 0), but one
  in-sample study finds a further ~2 pp drift over the 15 days after FOMC surprises (Neuhierl-Weber 2018) and tone
  works through risk premia (Schmeling-Wagner 2025), which can adjust slowly. Counterparties: investors who
  under-react to the nuance of long documents (press-conference answers, minutes) beyond the headline rate decision.
- **Why no backtest:** an LLM has read the post-2016 commentary on every FOMC document and knows what followed
  (memorization: `research/topics/ai-ml-prediction.md`). Forward-only removes recall: every document scored is
  published after the model's training cutoff, and every return that counts is earned after the score is written.
- **What would kill it:** if the market fully prices the text on day 0, ρ ≈ 0. A null is a useful result.

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | Fed-announcement effects since the 1990s [B]; post-event drift in-sample only [C] |
| Pervasive | Neuhierl-Weber: across industries and countries [C]; ECB tone effects (Schmeling-Wagner) [C] |
| Robust | One rubric, one dial rule, no variants (§4.4); no plateau test possible (forward) |
| Investable | SPY/BIL only, ~16 events/yr, banded at 0.10: ~15–25 bps/yr of costs |
| Intuitive | §2 |

## 4. Exact spec (frozen)

### 4.1 Documents (all free, www.federalreserve.gov only)
- `statement`: each "Federal Reserve issues FOMC statement" item of `https://www.federalreserve.gov/feeds/press_monetary.xml`
  (scheduled and unscheduled meetings). `published` = the feed's `pubDate`.
- `press_conference`: the Chair's transcript `/mediacenter/files/FOMCpresconf<YYYYMMDD>.pdf` for a statement dated
  YYYYMMDD (if it exists). `published` = the statement's `pubDate` + 30 minutes (the conference starts 14:30 ET).
- `minutes`: each "Minutes of the Federal Open Market Committee, …" item; the text is the
  `/monetarypolicy/fomcminutes<YYYYMMDD>.htm` page its press release links. `published` = the feed's `pubDate`.
- Not scored in v1: governors' and Chair speeches, testimony, the SEP tables, discount-rate minutes (weakest
  evidence and most usage; a speech variant would be a new version, §8).
- Fetcher: `src/alpha_bot/data/fed_docs.py` (body text between the page's `article` and `lastUpdate` markers; PDF
  text by `pypdf`). Each packet carries the document text (≤ 80,000 chars, `truncated` flag), and as context the
  previous statement (for a statement) or the same meeting's statement (for a press conference or minutes).

### 4.2 Scores
- Per document, Claude (model id per row) fills rubric v1.0 from the packet text and its own PRIOR rows only.
  Dimensions, integers −2..+2, each a **change vs the previous comparable communication**: `policy_path` (+ = more
  hawkish), `inflation_concern` (+ = more concern), `growth_outlook` (+ = more upbeat), `risk_concern` (+ = more
  emphasis on downside risks / uncertainty / financial stress). Also `stance_level` (−2 very dovish … +2 very
  hawkish; **diagnostic only**, the level-vs-change question), `confidence` (0..1), a ≤ 2-sentence rationale.
  Validator: `src/alpha_bot/research/fed_scores.py`.
- Document composite c = (−policy_path − inflation_concern + growth_outlook − risk_concern) / 4 ∈ [−2, 2]
  (positive = risk-on).
- A row counts for decision close d only if valid, rubric 1.0, and the UTC dates of `scored_at` **and** `published`
  are both < d; the first valid row per `doc_id` (earliest `scored_at`) counts.
- Signal S_d = Σ conf_k c_k / Σ conf_k over counted documents with 1 ≤ (d − published date) ≤ `window_days`;
  s_d = clip(S_d / `score_scale`, −1, 1); no such document (or Σ conf = 0) → s_d = 0.

### 4.3 Ledgers (virtual, `config/paper_slots.yml`)
- `fed_b1_control` = `spy_voltarget` (B1: w = min(1, 12% / σ̂_20d), daily, band 0.10, cash BIL): plain B1 on the
  same simulator (slot1's real account fills differ, so the control is virtual too).
- `fed_dial_b1` = `spy_voltarget_fed`: raw exposure e_t = clip(w_B1,t × (1 + `dial` × s_t), 0, 1), then B1's own
  band 0.10 and cash BIL. With s = 0 it is exactly B1. (B1 is often at its cap of 1, so the dial mostly cuts risk
  after hawkish changes; no leverage, CLAUDE.md §4.)
- Both: start = the first session after the run that creates their ledgers (`next_session`), 5 bps slippage, next
  open fills, SPY reported by the runner. Scores are read from the release checkout; a score that reaches the
  release after a decision is not used for it (ledgers are append-only).

### 4.4 Free parameters (3, fixed now, never tuned)
| Parameter | Value | Source |
|---|---|---|
| dial | 0.5 (exposure × 0.5…1.5 at |s| = 1, capped at 1) | moderate active risk; same size as FWD-AI-1's tilt |
| window_days | 21 calendar days (≈ 15 sessions) | Neuhierl-Weber post-meeting drift horizon; also the meeting → minutes gap |
| score_scale | 1.0 | rubric scale: a composite of ±1 = "clearly more hawkish/dovish on balance" |
Structural, not free: equal-weight composite, confidence weighting, B1's σ* 12% / 20-day vol / band 0.10, rubric 1.0.

## 5. Data
Forward only. Prices: the virtual runner's Alpaca total-return bars (SPY, BIL). Scores:
`research/fed_scores/<YYYY-MM-DD>.jsonl` committed by the routine through score-only PRs (`research/fed-scores-<date>`).
Documents published 2026-10-01 → 2026-11-03 may be scored as back-fill (PRIOR context; they may move the dial) but
**are not events for P1**.

## 6. Primary metric and bars (at a look, all must hold for PASS)

**Event** = an FOMC meeting (its `statement` and `press_conference` rows together) or a `minutes` release, first
published on or after 2026-11-04 (first: the Oct 27-28 minutes, 2026-11-18). Event score E = Σ conf c / Σ conf over
the event's counted rows scored within 3 business days of publication. Event return R = SPY total return minus BIL
total return from the open of the first session after d_e to the close 15 sessions later, d_e = the first session
whose close is after the UTC date of the event's first `scored_at` (information content; release latency is P3's).

| # | Bar | Pass rule |
|---|---|---|
| P1 | Forward event correlation: Spearman ρ(E, R) over all events with a score | ρ > 0 and t = ρ√(N−2)/√(1−ρ²) ≥ **2.24** (two looks, Bonferroni α = 0.025 one-sided each); N ≥ 24 events, else EXTEND |
| P2 | `fed_dial_b1` vs `fed_b1_control`, after costs, same days | cumulative active return > 0 **and** IR (annualized mean daily active / annualized TE) ≥ 0.30 |
| P3 | Process integrity | ≥ 95% of rows valid; **zero** rows with `scored_at` ≤ `published` (look-ahead: voids the test until fixed and re-audited); every row has model id + rubric 1.0; ≥ 90% of events scored within 3 business days; median `scored_at` → in-release latency ≤ 2 business days (else P2 is not decidable: EXTEND) |
| P4 | Audit | A fresh independent audit (CLAUDE.md §6) of code, score files and ledgers before the verdict |

SPY: reported (dial − SPY, control − SPY), **no bar**. Diagnostics, no bar: ρ by document kind; ρ of
`stance_level` (level) vs E (change); ρ by model id.

**Verdicts.** Look 1 at **2028-12-01** (~33 events): PASS if P1–P4 hold; KILL as below; otherwise EXTEND. Look 2
(final) at **2029-12-01** (~49 events): PASS if P1–P4 hold; otherwise FAIL. No third look. PASS = candidate for a
confirmation prereg (e.g. adding Chair speeches, or a paper slot); never live money directly (CLAUDE.md §4).

**Kill (stop early, FAIL):** from 16 events, ρ < 0 with t ≤ −2.0; or P3's timestamp bug found and not fixable
without rescoring; or the scorer can't run for 45 consecutive days. Monthly numbers are otherwise informational.

## 7. Power (why this is long and likely null)
N ≈ 16 events/yr. t ≥ 2.24 needs ρ ≈ 0.37 at N = 33 and ≈ 0.31 at N = 49. The prior is 0.00–0.15, so FAIL by power
is the likely result. Accepted: it costs plan usage only (~22 runs/month, almost all of them no-op checks), no money.

## 8. Multiple testing and trial accounting
- Family `fwd_fed_reader`, size 1 (separate from `fwd_ai_analyst`: different documents, asset and hypothesis).
  Backtest registry rows: 0.
- Any change to the rubric, composite, document set, window, dial rule or base strategy is a new version: a new
  prereg (`forward_fed_reader_<date>_v2.md`), a new virtual entry, its own clock; P1's threshold becomes
  2.24 × √(versions) rounded up to 0.01 for every version's verdict. Routine model upgrades are recorded per row, not
  a version change. Fetching/parsing fixes that don't change what the model is asked are not versions.

## 9. Integrity rules
- The scorer sees only the packet (Fed text from www.federalreserve.gov via the repo fetcher), the rubric and its own
  PRIOR rows. No web search, no other site, no prices, no market commentary, no FWD-AI scores.
- Score files are append-only; a re-score is a new row that the signal ignores (first valid row per `doc_id`).
- Nothing here feeds any other strategy, slot or research selection.
