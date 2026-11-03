# Frontier AI/ML for market prediction (2023-2026)

> **Last reviewed:** 2026-11-01 (filings/LLM section and FWD-AI-1 backtest question 2026-11-02) · **Re-verify by:** 2027-05-01 (fast-moving: every 6 months)
> **Grade summary:** mostly B; foundation-model forecasting claims C; LLM filing-read return claims B/C (none clean for large caps); one A
> **Related slots:** none (E1 LightGBM failed)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Frontier AI/ML for market prediction (2023–2026)".

## Frontier AI/ML for market prediction (2023–2026)

**Researched:** 2026-10-31 by the research agent (fresh web search) · re-check every 6
months (fast-moving) · **audited 2026-11-01** (arXiv pages opened; grades as in
[Strategy evidence](strategy-evidence.md#strategy-evidence-what-actually-beats-the-market))

- **⚠️ Frontier LLM backtests on 2016–2026 are invalid by construction.** Models trained
  on text through mid-2026 "remember" outcomes:
  - Sarkar-Vafa "Lookahead Bias in Pretrained Language Models" (ICML 2025) [B]; Gao-Jiang-Yan "Detecting
    Lookahead Bias in LLM Forecasts" (lookahead propensity ≈ 0 right after the cutoff) [B];
  - Lopez-Lira-Tang-Zhu "Memorization Problem" (anonymizing doesn't stop recall) [B];
  - Glasserman-Lin distraction effect, strongest in large caps [B].
  - **Fix:** time-stamped models (ChronoBERT/ChronoGPT, one vintage per cutoff
    1999–2024, open weights, MIT license) [B]. At least 54% of news-return predictability survives
    without leakage (a lower bound vs leaky larger models; arXiv 2510.11677) [B]. Or forward-only shadow logging with Claude.
- **Kim-Muhn-Nikolaev "LLMs beat analysts" (2024) was WITHDRAWN** (arXiv v3, 2025-02-20: "a co-author
  identified inconsistencies in the data and analyses"; still withdrawn, never published) [A].
- Agent trading frameworks (TradingAgents: Jan–Mar 2024 backtest on a few tech stocks [C]; FINSABER
  2004–2024, 100+ symbols: FinAgent Sharpe −0.38 in bear markets, earlier LLM edges "deteriorate
  significantly" [B]) ❌. LLM/agentic alpha search overfits to validation regimes (survey, arXiv 2608.31041
  [C]; *audit: it is an agentic-trading survey, not an alpha-mining survey*) ❌.
- **Time-series foundation models** have negative zero-shot OOS R² on daily stock returns (Chronos-large
  −1.37%, TimesFM −2.80%; CatBoost −0.03 to −0.10%, i.e. nothing predicts well) [B] ❌. *Audit 2026-11: the
  paper reports no LightGBM figure.* They're possibly useful as
  volatility forecasters, which is unproven.
- **Kelly-Malamud-Zhou "Virtue of Complexity" (JF 2024):** Nagel (NBER w34104) shows it mechanically produces
  vol-timed momentum, and Buncic attributes the gains to a zero-intercept restriction [B] ❌.
  RL portfolio agents are not robust (arXiv 2306.10950) [B] ❌. GNN lead-lag: Ridge beat GCN/GAT in a student-club
  test [C] ❌. LLM news signals are stronger in small stocks and shorts (Lopez-Lira & Tang, arXiv 2304.07619) [B],
  so large-cap long-only use needs a haircut.
- **Best ML practice (Numerai-style):** era-wise Spearman IC, partial neutralization of
  the riskiest features, era-split CV with purging and embargo, and seed/window
  ensembles. Net-of-cost large-cap gains over linear rank composites are mixed.

**Exploration-track experiments (ranked):**
- **E1:** a LightGBM ranker on about 25 point-in-time rank features vs an equal-weight
  composite. Fixed hyperparameters, 5 seeds × 3 windows, walk-forward with purge and
  embargo. **1 trial**, $0, minutes on a laptop. **Run 2026-10-31: ❌ no edge.** Model IC was about 0
  (paired t vs composite −0.80), and its Sharpe was 0.32 vs the composite's 0.39 vs SPY's 0.52 at 10 bps.
  See [Our backtest results](backtest-results.md#our-backtest-results) → E1.
- **E2:** "Lazy Prices 2.0," the ChronoBERT embedding change of 10-K Item 1A/7, using a
  vintage with cutoff before the filing year. $0, CPU-hours.
- **E3:** a forward-only Claude filing reader, logged and never traded for 12–24 months.
  About $8–10/month with Sonnet 5.5 batch and a $25 cap. **Needs Jeff's spending
  approval.** ✎ 2026-11-02: superseded by FWD-AI-1 (top-100 tilt, forward only); evidence in the section below.
- **E4:** Chronos-Bolt vs HAR/EWMA as the volatility forecaster for B1. Low priority.

**LLM anti-contamination protocol:**
- Count evidence only after the model's training cutoff + 3 months.
- Backtest only with time-stamped models.
- Pin exact model IDs; any model or prompt change is a new series.
- Use append-only, hashed logs written before outcomes are known.
- No tools or web access during scoring.
- Anonymize as defense in depth only.
- Run a LAP canary test first.

Sources: [Sarkar-Vafa](https://www.semanticscholar.org/paper/e5097ccd4477c454e0df52945cef4ba74d255b91) ·
[Gao-Jiang-Yan LAP](https://arxiv.org/abs/2512.23847) · [Memorization problem](https://arxiv.org/html/2504.14765v2) ·
[Glasserman-Lin](https://arxiv.org/abs/2309.17322) · [ChronoBERT/GPT](https://arxiv.org/abs/2502.21206) ·
[≥54% survives](https://arxiv.org/html/2510.11677v1) · [Kim et al. withdrawn](https://arxiv.org/abs/2407.17866) ·
[TradingAgents](https://arxiv.org/html/2412.20138v5) · [FinAgent eval](https://arxiv.org/html/2505.07078v5) ·
[Alpha-mining survey](https://arxiv.org/html/2608.31041v1) · [TSFMs in finance](https://arxiv.org/abs/2511.18578) ·
[Nagel critique](https://www.nber.org/system/files/working_papers/w34104/w34104.pdf) ·
[Buncic critique](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5239006) ·
[RL robustness](https://www.arxiv.org/abs/2306.10950) · [BSIC GNN test](https://bsic.it/trading-the-network-ii-what-should-an-edge-mean/) ·
[Numerai models](https://docs.numer.ai/numerai-tournament/models) · [Krauss-Do-Huck](https://ideas.repec.org/a/eee/ejores/v259y2017i2p689-702.html)

## LLM reading of filings and earnings text (2026-11-02)

**Researched:** 2026-11-01 by a research agent for the forward test FWD-AI-1 (`research/prereg/forward_ai_analyst_2026-11.md`)
· **Re-verify by:** 2027-05-01 · reused from this file and [strategy-evidence](strategy-evidence.md): Sarkar-Vafa,
Gao-Jiang-Yan, DatedGPT/ChronoGPT, Lazy Prices, the Kim et al. withdrawal; everything else fresh (arXiv/NBER pages
opened 2026-11-01). "In-sample" = the outcomes fall inside the model's training window. Grades per RESEARCH.md
(abstract-only reads are C).

**Filing / financial-statement reads**
- **Kim-Muhn-Nikolaev, "Financial Statement Analysis with LLMs" (Booth WP, arXiv 2407.17866 v2, 2024-11)** [C]: still
  **withdrawn** since v3 (2025-02-20: "inconsistencies in the data and analyses") [A, fact]. Numbers below are from the
  withdrawn v2 and can't be relied on. GPT-4-Turbo got anonymized, standardized Compustat balance sheet + income
  statement (no names, years relabeled t, t−1, **no text**) and predicted the sign of next-year EPS change.
  Compustat 1968–2021 (150,678 firm-years). Chain-of-thought accuracy 60.3% vs analysts' 1-month consensus 52.7%
  and an ANN 60.5% (GPT ≈ ANN, not significant). Post-cutoff check (2022 data → 2023 EPS): 59.0% vs ANN 59.1%.
  Long-short top/bottom ~10%, held 1 year from June 30: **equal-weight Sharpe 3.36 (2.84 after 10 bp), value-weight
  1.47 (0.95 after 10 bp)**; value-weight 6-factor alpha 0.37%/mo (t 2.43), *below the ANN's 0.50*. The edge sits in
  small, loss-making firms. Almost all of it is in-sample, the "anonymization" is defeated by the memorization result
  below, and there's no large-cap split. *For us:* the only large-cap-relevant number (value-weighted) says an LLM
  adds nothing over a plain ML model on statement numbers. Our rubric reads *text*, which this paper never tested.
- **Lazy Prices (Cohen-Malloy-Nguyen, JF 2020, 1995–2014)** [B, reused]: firms that change 10-K/10-Q language
  underperform; up to 188 bps/mo alpha (best spec, long-short, gross), and returns arrive later with news and
  earnings, not at filing. This is the pre-LLM text baseline. **Our R4-1 Lazy Prices IC test failed.**
- **Kim-Muhn-Nikolaev, "Bloated Disclosures" (BFI WP 2023-59, arXiv 2306.10224)** [C]: GPT-3.5 summaries of MD&A and
  calls measure redundant text ("bloat"); bloat goes with lower price efficiency and more information asymmetry.
  It isn't a return signal, but it supports the mechanism: long filings get digested slowly.
- **Kim-Muhn-Nikolaev, "From Transcripts to Insights" (arXiv 2310.17721 v2, 2025-03)** [C]: ChatGPT risk scores from
  calls (political, climate, AI risk) predict abnormal volatility, investment and innovation. They work "within and
  outside" the training window, so the information is real, but it shows up as risk, not return.
- **Jha-Qian-Weber-Yang, "ChatGPT and Corporate Policies"** (arXiv 2409.17933; 74,586 call transcripts, 2006–2020)
  [C, secondary summaries only]: an LLM capex-plan score predicts investment up to 9 quarters ahead, and high-score
  firms earn **lower** later returns (≈ −1.4 to −1.8% next quarter per 1 SD, unverified). All in-sample.
- **Koijen-Levy, "Optimized Agentic AI Systems for Asset Pricing" (NBER w35431, 2026-07)** [C, abstract]: a
  **real-time, out-of-sample** benchmark (Q4 2025 earnings; ≈ 1,849 announcements per a CXO summary). Optimized
  agents reading call transcripts raise the R² of *announcement-window* returns from ≈ 8% to ≈ 20%. This is the best
  design in the field. But it explains the same-day reaction, which a monthly-rebalanced tilt can't capture: we only
  earn **post-announcement drift**.
- **Lehner-Lopez-Lira, "ChatGPT as a Time Capsule" (arXiv 2604.21433, 2026-04)** [C, abstract]: 12 OpenAI snapshots
  (2021–25), ≈ 7,000 US stocks, sector-neutral "outlook score" → 1-month returns (pooled t 6.02). The effect is
  *stronger* with high analyst coverage, a mild counterpoint to "large caps = no effect". The abstract gives no
  before/after-cutoff split.

**News / headline sentiment**
- **Lopez-Lira & Tang, "Can ChatGPT Forecast Stock Price Movements?" (arXiv 2304.07619 v6, 2025-10; not yet in a
  journal)** [B]: GPT-4 (cutoff Sep 2021) on headlines Oct 2021–May 2024, 4,123 stocks, **post-cutoff**. Next-day
  drift long-short Sharpe 2.97, gross. It is driven by **small stocks** (interaction 0.40 vs base 0.09) and **negative
  news** (short leg Sharpe 2.0 vs long 0.8). **It decays fast: Sharpe 6.5 (2021Q4) → 3.7 (2022) → 2.3 (2023) → 1.2
  (Jan–May 2024).** It is unprofitable at 20 bps round trip, and "returns decline as LLM adoption rises". *For us:*
  this is the closest thing to clean evidence, and it says the large-cap, long-tilt, monthly version of the edge
  would be small and shrinking.
- **Chen-Kelly-Xiu, "Expected Returns and Large Language Models"** (SSRN WP) [C, seminar abstracts only]: LLM
  embeddings of news (16 markets, 13 languages) beat word-count sentiment; prices react slowly. In-sample for the
  embedding models.

**Look-ahead and contamination**
- **Glasserman-Lin (arXiv 2309.17322)** [B]: in-sample, *anonymized* headlines beat named ones, so "distraction" by
  the model's prior view of a company matters more than look-ahead. **This is strongest for large companies.**
  Forward, look-ahead vanishes but distraction remains.
- **Lopez-Lira-Tang-Zhu, "The Memorization Problem" (arXiv 2504.14765 v2, 2025-12)** [B]: LLMs recall exact
  pre-cutoff economic and financial values, even when told not to. Masking names and dates doesn't help (they're
  reconstructed from context). **There is no recall after the cutoff.**
- **Wu-Yang-Ying-Zhou, "Anonymization and Information Loss" (arXiv 2511.15364 v2, 2026-09)** [C]: anonymizing text
  destroys real information (raw text beats anonymized text for predicting S&P downgrades).
- Sarkar-Vafa (ICML 2025) [B] and Gao-Jiang-Yan (look-ahead propensity ≈ 0 right after the cutoff) [B], reused.
  DatedGPT/ChronoGPT time-stamped models [B] are the only clean way to backtest.

**What it means for FWD-AI-1 (top-100, ±50% cap-weight tilt, monthly)**
- **No study tests what we test.** No study gives a clean (post-cutoff), value-weighted, large-cap, long-tilt result
  for LLM reads of filings. The clean evidence (Lopez-Lira & Tang) is small-cap, short-side and decaying. The
  filing evidence (Kim et al.) is withdrawn and in-sample, and its value-weighted edge didn't beat plain ML.
  Koijen-Levy's real signal is in the announcement window, before we can trade.
- **Expected effect.** The forward monthly IC is probably **0.00–0.03**; 0.05 would be a good outcome. The tilt's
  active share is ≈ 0.25 × mean|s| (≤ 25%). If the high-minus-low half spread is 0–3%/yr, the active return is
  **≈ 0 to +0.75%/yr** on a TE of ≈ 1.5–3%/yr, so IR ≈ 0–0.3.
- **Horizon.** An IR of 0.3 needs ≈ (2/0.3)² ≈ 45 years to reach t = 2 on returns. The IC route is far more
  powerful but still needs IC ≳ 0.065 in 12 months, or ≳ 0.046 in 24 (prereg §7). Names inside one sector are
  correlated, so the effective N is below 100, which makes those bars optimistic. **The likely 12-month verdict is
  EXTEND.** That's an honest null, not a failure of design.
- **Contamination in our design.** Look-ahead is gone by construction: filings are post-cutoff and scores are
  timestamped before returns. The real risks are: (1) **leakage through tools**: web or news access would show the
  post-earnings price move. Give the model the filing text only, check `scored_at` > `accepted`, and keep append-only
  hashed logs. (2) **Distraction**: the model's prior about mega-caps (Glasserman-Lin, strongest in large firms) may
  drive scores more than the filing does. (3) A silent **model-ID change** mid-test.
- **Design suggestions.** Don't anonymize: forward look-ahead doesn't exist, mega-caps can't be disguised, and
  masking loses information (Wu et al.). Keep "surprise vs prior tone" anchored to the *previous filing's text*
  supplied in the prompt, not to recall. If cost allows, log (no bar) event-level returns at 1, 5, 20 and 60 days
  from the next open after each score, to see whether any signal is drift or just the already-priced reaction.
  Treat an 8-K 2.02 and the later 10-Q for the same quarter as one information event; the 10-Q's news is mostly
  priced.

Sources: [Kim et al. v2 (withdrawn)](https://arxiv.org/abs/2407.17866) ·
[Lazy Prices](https://www.nber.org/papers/w25084) · [Bloated disclosures](https://arxiv.org/abs/2306.10224) ·
[Transcripts to insights](https://arxiv.org/abs/2310.17721) · [ChatGPT & corporate policies](https://arxiv.org/abs/2409.17933) ·
[Koijen-Levy](https://www.nber.org/papers/w35431) · [Time capsule](https://arxiv.org/abs/2604.21433) ·
[Lopez-Lira & Tang](https://arxiv.org/abs/2304.07619) · [Glasserman-Lin](https://arxiv.org/abs/2309.17322) ·
[Memorization problem](https://arxiv.org/abs/2504.14765) · [Anonymization & info loss](https://arxiv.org/abs/2511.15364) ·
Chen-Kelly-Xiu (SSRN; primary not opened)

## FWD-AI-2: which forward variants buy the most evidence (design note, 2026-11-02)

**Source:** this file's literature above (no new search). **Re-verify by:** 2027-05-01. Prereg:
`research/prereg/forward_ai_analyst_2026-11-02_v2.md`.
- **Breadth is the only real accelerator.** Monthly IC sd ≈ 1/√N, so 400 names halve the noise of 100. The clean
  evidence (Lopez-Lira & Tang) says the LLM edge lives in smaller, less-watched stocks, and Glasserman-Lin's
  "distraction" is worst for mega-caps. Chosen: **V2 = ranks 101–500, disjoint from v1**, so it is independent
  evidence. Earnings releases only: ≈ 1,600 filings/yr, packets ≤ 40k chars, ≈ 1× v1's plan usage. A full read of
  the 400 would be ≈ 3× v1 and exceed one run's capacity on peak days.
- **Zero-cost diagnostics from v1's own scores:** hold 3 months vs 1 (Lazy Prices: slow; Lopez-Lira: fast and
  decaying), q5 − q1 spread (Lopez-Lira: the short leg carries most of the edge, which a long-only tilt barely
  uses), earnings-release-only IC (is the 10-Q/10-K read worth its cost?). They carry no verdict: making them
  versions would raise every version's bar by √k under v1 §8 for highly correlated tests.
- **Cost of V2:** v1 §8 raises both versions' P1 bar to t ≥ 3.17. V2 needs IC ≳ 0.046 at 12 months (0.032 at 24);
  v1 now needs ≳ 0.092 / 0.065. V2 is the only member with a plausible 12-month PASS. The honest expectation is
  still EXTEND at 2027-12-01 and a real verdict at 2028-12-01.

## Can FWD-AI-1 be backtested on 2016–2022? (data question, 2026-11-02)

**Written:** 2026-11-02 (main-session research batch; no backtest run, no 2023+ data read) · **Re-verify by:**
2027-05-01, or whenever the routine's model changes · **Answer: no. No slice of DEV is fair, the only fair
historical slice is inside the locked holdout, and the forward test stays the only valid test.** Grade of the
reasoning: A for the contamination fact (the literature above plus our own data rule); B for the recommendation.

**Why a 2016–2022 LLM backtest of the analyst is contaminated** (each point is enough on its own):
1. **The scorer's training data covers the outcomes.** The routine runs "the latest Opus available to routines"
   (`ops/routines/ai_analyst.md`). Every such model was trained on text published years after 2022. The model
   running this session, for example, states a June 2026 knowledge cutoff. Its training text includes the
   2016–2022 filings *and* what happened next: earnings, price moves, guidance cuts, scandals, bankruptcies, index
   changes and commentary on each filing. A score of a 2019 10-K is therefore partly the model remembering 2020.
   LLMs recall exact pre-cutoff financial values even when told not to (Lopez-Lira-Tang-Zhu [B]), and look-ahead
   propensity is high before the cutoff and ≈ 0 only after it (Gao-Jiang-Yan [B]; Sarkar-Vafa [B]).
2. **Masking doesn't work for our universe.** FWD-AI-1 scores the ~100 largest US companies. A mega-cap's 10-K
   identifies the company from its segment names, products and numbers, so anonymizing fails. It also destroys
   information (Wu et al. [C]). The "distraction" bias (the model's prior opinion of a famous company) is strongest
   for large caps (Glasserman-Lin [B]).
3. **The contamination has a known direction.** It makes scores line up with *later* returns, which is exactly
   what the bars measure (forward IC, tilt vs untilted book). A positive backtest would be uninterpretable, and the
   result would look "too good to be true" (CLAUDE.md §3 trigger).
4. **Our own rules forbid it anyway.** FWD-AI-1's prereg §2 already says "Why no backtest". A DEV score file would
   also be a new free choice (rubric wording, prompt) tuned on seen data.

**Is any slice fair?** A slice is fair only if the filing is accepted, *and* its returns are earned, **after** the
scoring model's training cutoff, with a margin (this file's protocol: cutoff + 3 months; the boundary is fuzzy,
since the stated "knowledge cutoff" isn't a hard data cutoff).
- **Inside DEV (2016–2022): none.** Every model the routine can use has a cutoff after 2022.
- **After the cutoff: about mid-2026 to today.** That lies entirely inside the **locked holdout (2023-01-01 →
  today)**. This is the conflict. Scoring those filings and measuring returns would be a holdout look on FWD-AI-1.
  The holdout may be touched exactly once, on a final candidate, after an audit (CLAUDE.md §6). FWD-AI-1 is not a
  final candidate, and a slice of a few months (≲ 5 monthly ICs) has no power: the prereg needs t ≥ 2.24, which at
  IC ≈ 0.03 takes years. We would spend the one look and learn nothing.
- **Time-stamped open models** (ChronoBERT/ChronoGPT, one vintage per year up to 2024 [B]) *can* score each
  2016–2022 filing with a vintage trained only on text before that filing. That is a clean DEV test, but of a
  different, much smaller reader, not of FWD-AI-1's Claude scorer. It would be a separate exploration (this file's
  E2 "Lazy Prices 2.0" idea), with its own prereg, and its result says nothing direct about FWD-AI-1.

**Recommendation (decided; nothing for Jeff):**
1. **No historical backtest of FWD-AI-1, on DEV or on the post-cutoff slice.** The holdout stays locked. The
   registered forward test (first tilted rebalance 2026-11-30, earliest verdict 2027-12-01) is the test.
2. **Never re-score past filings with a newer model.** If the routine's Opus is upgraded, its training data may
   cover filings and returns already in the test, so a re-score would be contaminated. New model IDs score only new
   filings (prereg §8–§9 already record model IDs and make score files append-only). An audit check worth adding:
   for every counted row, the model's published training cutoff must be before the filing's acceptance date.
3. If a historical LLM-text test is wanted, run E2 with time-stamped vintages on DEV under its own prereg. Free:
   CPU-hours, open weights. Not queued now: Lazy Prices already failed our IC test (R4) and the LLM evidence for
   large caps is weak (section above).
