# AI tests review (FWD-AI-1, FWD-AI-2, FWD-FED-1). Reviewer `ai`, 2026-12-29

**Bottom line.** No look-ahead found: every score was in a GitHub PR, with GitHub's own clock, before any return it is judged on.
The tilt follows the scores exactly. But the tests are fed some wrong documents, they trade the scores about a month late, and they
will almost certainly outlive the model they started with. `ai_q5_top100` +4.2% vs SPY is noise (t = 0.8). Nothing here can misfire
an order (virtual ledgers only), so no P0. No running test was changed. Scripts: `ai_scripts/`.

## Findings, ranked

### 1. P1. Fed reader scores the Chair's opening statement as if it were the whole press conference
- `src/alpha_bot/data/fed_docs.py`, `fetch_packet`: a transcript PDF counts as posted once it has 50 words.
- It happened on 12-09. PR #44 and the row's rationale both say "opening statement only". The row is permanent (one row per `doc_id`).
  The prereg's document is the transcript, and its stated mechanism is "press-conference answers", so the Q&A is what is missing.
- Repro (`doc_repro.py`): a 1,500-word PDF is accepted as the transcript. It can recur at every meeting; **next is 2027-01-27**.
- The Fed's own staff paper finds press conferences carry more about future policy than other Fed documents (FEDS 2026-029).
- Fix: treat under ~4,000 words as "not posted yet"; the routine already retries for 3 business days. Fetch-only, so prereg §8 calls it
  "not a version". It changes what a virtual ledger sees, so it is the lead's call. Confidence: high.

### 2. P1. About 1 in 25 earnings rows (19 of 487) comes from the wrong document and is recorded as "neutral"
- From the rows' own rationales, before the 11-30 decision. Next-400: 16 of 390 rows. Four hold only the 8-K cover page (A, HPE, J, ZM);
  twelve hold only a supplement or tables (STT, PNC, USB, CFG, TRV, SYF, CCI, FCNCA, CINF, IRM, EOG, DTE). Top-100: C (a list of
  registered securities, confidence 0.05), COP and MS (numbers only). I counted by reading rationales; the packets are not archived.
- Cause A: `edgar_filings.fetch_packet` falls back to the 8-K wrapper when `index.json` fails (PR #29: 404 on 4 of 5 filings). The
  packet carries no flag. The row then blocks any re-read, because scored accessions are skipped.
- Cause B: `choose_document` looks for type "EX-99.1", but SEC's `index.json` type is an icon name ("text.gif", see the repo's own
  fixture), so that branch never fires. If the file name lacks "ex99", it takes the **largest** other .htm, often the supplement.
  Repro: `a4q26financialsupplement.htm` beats `a4q26earningsrelease.htm`. Which file each bank row really used is not confirmed.
- Effect: not random. 8 of the 12 supplement rows are banks or insurers. Most of these rows score 0, so P1 drops the name from the IC, the
  tilt treats it as neutral, and the P3 coverage check still counts it as covered.
- Fix before the January season (~01-12): on an index failure write no packet, so the next run retries; choose the exhibit from the
  filing's `-index.htm` type column; store the document name in the PR or row. Four existing tests encode the old behaviour, so this
  needs a deliberate change. `plumbing_sketch.patch` is a sketch: my 3 new tests pass, those 4 old ones fail. Confidence: high.

### 3. P1 (design, all three tests). The model will change before any verdict, and there is no plan for it
- All 694 rows say `claude-opus-5-5`. The routine's setting is "latest Opus available". Opus 5.6 came out 2026-12-21. Opus 5.5 is
  "legacy", retiring no sooner than **2027-09-22**; the first AI verdict is 2027-12-01, the Fed ones 2028 and 2029.
- The prereg says a model change is not a version and that IC will be shown by model id. It has no overlap check. A shift in average
  score or spread changes the tilt's size and mixes two raters inside one month's ranking.
- The id is typed by the scorer, not read from the platform. The prompt also hard-codes "Opus 5.5" in the commit trailer.
- Do now: check which model the routine really uses, and pin `claude-opus-5-5` (dateless ids are fixed snapshots). At the forced switch,
  score 40+ filings with both models. The baseline for "same rater" now exists (see "Sound": r = 0.92).
- Training cutoffs: 5.5 June 2026 (so the prereg's claim holds for these rows), 5.6 October 2026.

### 4. P1 (design). The scores are about a month old when they are traded
- At the 11-30 decision the median filing was **31 days** old in both tests; only 4% (top-100) and 3% (next-400) were 7 days or newer.
  Median delay from filing to score: 7.6 and 11.8 days, inflated by the back-fill.
- The published text effect in S&P 500 stocks is short: IC 0.119 at 1 day, 0.065 at 10, 0.032 at 21, half-life 6-7 trading days (arXiv
  2604.13260; gross of costs, FinBERT on calls, not our setup). Lopez-Lira & Tang: drift of 1-2 days, mostly small stocks.
- So a null here says "monthly, stale, large-cap tilt doesn't pay". It does **not** say "Claude can't read filings".
- Cheap remedy that touches no frozen rule: log each score's 1/5/20/60-day return from the next open, information only. The repo's own
  literature note suggested this; I found no code for it.

### 5. P2. `scored_at` is typed by the model, and nothing checks it
- Next-400 file of 12-16: one row's `scored_at` is after its own commit and 43 s after GitHub created the PR.
- `validate_row` accepts a 2027 date, and a row back-dated to one minute after filing (both run). P3's "zero look-ahead rows" and the
  P1 date filter rest on this field. The evaluator reports late-merged rows but still counts them.
- No harm so far. Fix: `append` stamps the clock itself; at the verdict, count a row only if its file reached `main` before the decision.

### 6. P2. The 3-month diagnostic (D-H) is judged against a control that started a month earlier
- `ai_tilt_top100_h3` was still in cash overnight into 12-01; `top100_capweight` was already invested. That one night cost 0.46 points out
  of the 0.50 the h3 ledger trails by. Excluding 12-01 the gap is 0.04.
- D-H compares IRs on ~0.4-0.7% yearly tracking error, so 0.46 points can flip its answer in year one. It also enters P5's SPA series.
- Fix in the readout: start D-H and the q5/q1-vs-control legs at the 12-01 close. The v1 and V2 tilt-vs-control pairs are fair.
- The same gap applies to every virtual ledger's "vs SPY" on the leaderboard: SPY gets the first night, the strategy doesn't.

### 7. P2. Smaller points
- Fed minutes are scored as a change vs the same meeting's short statement. Minutes are always more detailed, so they lean hawkish: both
  minutes so far got policy_path +2. For October the statement scored −1 and its own minutes +2. Two cases only, so a warning, not proof.
- The Fed dial can't add when B1 is already at 100%. In a simple simulation a no-skill reader costs ~0.2%/yr (IR −0.1); at a slightly
  hawkish average, ~0.6%/yr (IR −0.2), against a +0.30 bar.
- P5 (SPA) asks whether the *best of four* series beats 0, so a lucky q5−q1 could satisfy it for V2.
- P2 (IR ≥ 0.5) is passed by ~30% of no-skill tilts at 12 months in my simulation. P1 does the real work.
- 10-Qs pull S toward 0 (average composite 0.01, vs 0.43 for releases), as they mostly repeat the release. D-S already tracks this.
- ISSUES.md says BeOne (ONC) gets "the 10% cap" in both V2 ledgers. The ledgers show 3.3% (control) and 3.9% (tilt); true ~0.3%.
- Process slips the routine reported itself: on 11-19 parallel scorers briefly read each other's text (caught, re-scored); on 11-25 a
  row was drafted before its filing was read (deleted). Good reason to make "every number in the rationale is in the packet" a check.

## `ai_q5_top100` +4.2% vs SPY: what it is worth
| 18 sessions, 11-30 to 12-24 | Sum of daily gaps | t | 95% CI |
|---|---|---|---|
| q5 − SPY | +4.4% | 0.77 | −7.6% to +16.4% |
| q5 − top-100 cap-weight | +4.2% | 0.74 | −7.7% to +16.0% |
| q5 − q1 | +5.3% | 0.77 | −9.2% to +19.9% |
| q5 alpha after SPY beta (1.38) | +3.8% | 0.71 | −7.7% to +15.3% |
- Without its best two days it is −1.3%. 8 of its 20 names are AI hardware or memory (MU, SNDK, STX, WDC, DELL, AMAT, NVDA, ANET).
- It is the top of 23 ledgers, a diagnostic that can't pass, on one decision. The actual test, tilt − control, is **−0.33%** (t −1.8);
  next-400 is +0.10% (t 0.4). Worth: nothing yet. At this volatility a true +10%/yr edge needs ~18 years to reach t = 2.

## Power (simulated with the real 11-30 scores and weights)
| True monthly IC | v1 pass P1+P2 at 12 / 24 months | V2 at 12 / 24 months | Extra return if real |
|---|---|---|---|
| 0.02 | 1% / 2% | 3-6% / 4-9% | ~0.2%/yr |
| 0.03 | 3-4% / 3-5% | 8-14% / 14-31% | ~0.3-0.4%/yr |
| 0.05 | 9-12% / 17-25% | 24-52% / 53-88% | ~0.5-0.6%/yr |

Ranges: scorer independent of beta, or correlated 0.3 with it. Months to an *expected* t = 2 on V2 (monthly IC sd 0.056-0.079): IC 0.02 needs
~31-62, IC 0.03 ~14-28, IC 0.05 ~5-10. For v1 (sd ~0.105-0.117): ~110-137, ~49-61, ~18-22. The prereg's 12-month V2 figure (0.046)
is the best case. Even a real IC of 0.03 is worth ~0.3-0.4% a year at this tilt size.

## Checked and sound
- **Timing.** 52 score files. Commits follow the last score by about a minute or less, and 51 of 52 PRs were opened within ~1.2 minutes (the 11-13 one was opened by
  hand on 11-19). All November files were on `main` by 11-29 20:01 UTC. No file was edited after it was added.
- **Tilt.** I recomputed S from the raw rows without the repo's code. Tilt/control weight ÷ (1 + 0.5 s) is one constant across all uncapped
  names in both tests. The q5 and q1 lists match exactly.
- **Reliability.** Unmerged PRs caused 58 filings to be scored twice: composite r = 0.92 (next-400, 46), 0.86 (top-100, 12), no sign
  flips. Rater noise is not the bottleneck.
- **Spread.** Not saturated: S sd 0.27 / 0.38, 22% / 12.5% negative, mean positive (+0.20 / +0.28). ~15% of releases score exactly 0.
- **Coverage at 11-30.** 97/100 and 369/400 scored. The gaps are mostly companies whose quarter ends off-calendar (AVGO, ORCL, CRM, ADBE, SNOW...),
  so tilted to tech for one month; by 12-31 it is 100 and 395. GE's 10-Q was unreadable until 12-01 (fixed).
- **Web access.** The network allow-list is real: the first Fed run was blocked until the Fed site was added. I can't see whether WebSearch is
  truly off in the routine's settings. The clone also fetches `paper-reports`, which holds prices; only the prompt forbids reading it.
- **Injection.** 0 of 688 filing rows flagged. The packet is plain text with
  `display:none` divs stripped; white or tiny text would still get through. Low risk for large filers.
  The likelier problem is legal: releases worded to please AI readers (Cao et al., NBER 27950). Rows from flagged text still count.

## What the research says (2024-2026)
- **Look-ahead is large in backtests and fades after the cutoff.** Gao-Jiang-Yan (2512.23847): the memory effect is significant in
  sample and gone after it. Recall is worst for the largest firms (0.24 vs 0.05 correlation; survey 2612.05165). Forward-only is right.
- **Live and clean tests mostly find beta.** "LLM Trading Agents Earn Beta, Not Alpha" (2611.19530): 91 runs, 56 large US stocks, none
  with significant alpha, mean −2.3%/yr. KTD-Fin (2605.28359) agrees. A 10-month live IBEX-35 test (2603.19944) reports gains, without costs.
- **Decay.** Lopez-Lira & Tang (2304.07619): Sharpe 6.5 (2021Q4), 3.7, 2.3, 1.2 (early 2024); unprofitable at 20 bp round trip.
- **Large-cap drift.** Subrahmanyam (2025, via UCLA Anderson): without microcaps, earnings drift t = 1.43, 2001-2024.
- **Same-day reading works.** Koijen-Levy (BFI 2026-100): Opus 4.5 explains 14-17% of announcement-day moves vs 5% for the surprise alone.
  That is the reaction, not a tradable drift.
- **Fed text.** Evidence is on yields and policy expectations; a 2026 Warwick paper finds no significant S&P reaction to inflation language in
  the minutes. I found no clean out-of-sample study of Fed text predicting stocks over 15 days.

## Next pre-registered version (new clock; do not edit the running ones)
1. Event-based: enter at the next open after the score, hold 5 and 20 sessions, primary = 5. Beta-, sector- and size-neutral returns.
2. All ~500 names in one test with one primary number; earnings releases only; one row per company-quarter.
3. Two controls scored on the same filings: the plain earnings surprise plus announcement-day return, and a word-count tone score. The AI
   must add to those, or it is only repeating the price reaction.
4. Pinned model; an overlap batch at every change; clock stamped by code; packet, document name and hash archived.
5. Rank scores within sector and season before use, so model or season shifts can't change the bet size.
6. Fed: compare minutes with the previous minutes, full transcript only, and treat it as a study. ~16 events a year can't decide a trade.
7. Size the test by simulation using the observed IC spread, and state up front what the edge would be worth in dollars.

## Sources
[2611.19530](https://arxiv.org/pdf/2611.19530) · [2612.05165](https://arxiv.org/pdf/2612.05165) · [2512.23847](https://arxiv.org/html/2512.23847v1) ·
[2304.07619](https://arxiv.org/html/2304.07619v6) · [2604.13260](https://arxiv.org/pdf/2604.13260) · [2605.28359](https://arxiv.org/html/2605.28359) ·
[2603.19944](https://arxiv.org/pdf/2603.19944v1) · [BFI 2026-100](https://bfi.uchicago.edu/wp-content/uploads/2026/07/BFI_WP_2026-100.pdf) ·
[UCLA on PEAD](https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again) · [NBER 27950](https://www.nber.org/papers/w27950.pdf) (title only) ·
[FEDS 2026-029](https://www.federalreserve.gov/econres/feds/the-feds-fine-tune-coarse-statements-and-predictive-pressers.htm) (abstract) ·
[Warwick 1619](https://warwick.ac.uk/fac/soc/economics/research/workingpapers/2026/twerp_1619-guerrieri-damati.pdf) ·
[Opus 5.5](https://platform.claude.com/docs/en/models/opus-5-5/overview) · [Opus 5.6](https://platform.claude.com/docs/en/models/opus-5-6/overview) ·
[model ids](https://platform.claude.com/docs/en/about-claude/models/model-ids-and-versions). Read through a page summariser, not line by line.
PR texts were read (read-only) from the repo's own pull requests.
