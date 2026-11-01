# Archived: monthly research scout 2026-11, first (snippet-level) pass

> **Superseded on 2026-11-01** by the audited version (redone against the primary papers; corrections ✎), now in [topics/strategy-evidence.md](../topics/strategy-evidence.md#monthly-research-scout-2026-11-anomaly-decay-vol-targeting-llm-look-ahead-pdtalpaca-attention). Source: RESEARCH.md at commit 3a5097f. Several claims below were wrong (see the ✎ marks in the audited version); do not cite this file.

## Monthly research scout, 2026-11 (anomaly decay, vol targeting, LLM look-ahead, PDT/Alpaca, attention)

**Researched:** 2026-11-01 (fresh web search, snippet-level only: search results, not full papers read) ·
**Re-verify by:** 2027-01-31 for the Alpaca/regulatory items; the paper summaries are not time-sensitive.
Re-verification pass: every `Re-verify by` date in this file is still in the future (earliest 2027-01-31),
so no entry was stale and nothing was changed in place.

- **Anomaly decay.** Bowles-Reed-Ringgenberg "Predicting Anomalies" (SSRN 2026): returns look
  predictable *before* a signal is published, and recent predictability concentrates in signals that are
  hard to forecast (**unverified: abstract-level only**). Tobek-Hronec (153 anomalies): US gross returns fall
  sharply out of sample, similar outside the US, and the most widespread anomalies decay most; many results
  are gross of costs. Brogaard et al.: decay tracks structural liquidity gains more than publication.
  *For us:* reinforces the §6 stance (5 bps floor, SPA, count trials); no rule change.
- **Vol targeting / trend.** "Volatility Targeting Is Trendy" (seminar abstract, **unverified**) argues the
  edge of vol targeting over buy-and-hold is mostly embedded trend exposure (leverage effect), over a long
  equity history and 14 index futures. BlackRock "Single-Asset Adaptive Leveraged Volatility Control"
  (arXiv 2603.01298; only the opening seen); NextVoL white paper (Distaso-Mele-Zarattini, Apr 2026, industry,
  not peer reviewed): forecast quality drives vol-targeting results. *For us:* consistent with B1 holdout
  look #1 and R6-1 (`spy_crash_only`): the crash-only overlay captures the trend-like part. Nothing new to
  test; the trend-vs-vol decomposition could be a free diagnostic on existing returns (no trial) if anyone
  wants it.
- **LLM look-ahead.** Gao-Jiang-Yan "Detecting Lookahead Bias in LLM Forecasts" (arXiv 2512.23847, June 2026
  revision): the memorization signal collapses once the recall date passes the model's cutoff (Llama-3.3-70B,
  Dec 2023). Yan et al. "DatedGPT" (arXiv 2603.11838, Mar 2026): models with annual cutoffs 2013–2024; reports
  a Sharpe of 3.20 on 61k news headlines in a bias-free setup. **Treat that Sharpe as unverified and
  implausible net of costs** (headline-level, short-horizon, no cost model seen). Checkpoints not yet released.
  *For us:* the protocol above stands (post-cutoff + 3 months, time-stamped models only). If DatedGPT
  checkpoints are released, they would make E2-style tests feasible, but stay in the exploration track.
- **Attention.** Da-Hua-Hung-Peng (Mgmt Sci): aggregate retail attention negatively predicts next-week market
  returns. A Jan 2026 Indonesia Stock Exchange paper finds attention predicts volume, not direction. No new
  net-of-cost US large-cap evidence found. Our Wikipedia-attention trials already failed (X-WIKI).
- **Alpaca / regulation.** PDT: SEC approved FINRA Rule 4210 changes 2026-04-14, effective 2026-06-04
  (Notice 26-10); broker phase-in reported to run to roughly Oct 2027 (consistent with the existing PDT entry,
  unchanged). Alpaca's docs changelog (Aug 2026) shows PDT and DTBP fields/endpoints deprecated as of
  2026-06-03, a v1 trade-events endpoint removed, and a new on-chain activity type; Alpaca registered as a
  futures commission merchant (Aug 2026, prediction markets; out of scope). No fee change found for Oct
  2026. *For us:* none of this affects the daily-bar bot; watch the PDT-field deprecation if `daylab` reads
  those account fields.
- **Queued (drafts only, not run):** `research/prereg/draft_202611_sector_rs_rotation.md` (industry momentum
  on 9 SPDR sector ETFs; prior: probably fails) and `research/prereg/draft_202611_lowvol_top500.md`
  (low-volatility top-500 sleeve; prior: coin flip). Both checked against `research/trials.csv`: no
  relative-strength sector rule or low-vol stock sleeve has been tried (R5-1 used the sectors with an
  absolute trend rule only; `osap_ResidualMomentum`/`devleg_high_52w` are different signals).
- Literature support for the drafts (not fully verified): Moskowitz-Grinblatt 1999 (industry momentum,
  6–12 month horizon; replications mixed ex-US; recent work says profits shrink after adjusting for
  time-varying factor exposures); Baker-Bradley-Wurgler 2011 (low-vol anomaly, benchmarks as limits to
  arbitrage); Li-Sullivan-Garcia-Feijóo 2014 (costs shrink long-short low-vol, effect concentrated in
  illiquid stocks).

Sources: [Quantpedia: AI agent replicating nine anomalies](https://quantpedia.com/guardrails-make-the-researcher-what-an-ai-agent-got-right-and-wrong-replicating-nine-equity-anomalies/) ·
[CXO: exploitability of anomalies worldwide](https://www.cxoadvisory.com/equity-premium/exploitability-of-stock-anomalies-worldwide) ·
[Bath: data-mined anomalies](https://researchportal.bath.ac.uk/en/publications/data-mined-anomalies-and-the-expected-market-return/) ·
[arXiv 2603.01298](https://arxiv.org/html/2603.01298v1) · [Man Institute on vol targeting](https://www.man.com/insights/the-impact-of-volatility-targeting) ·
[NextVoL white paper](https://concretumgroup.com/wp-content/uploads/2026/04/NextVol_WhitePaper.pdf) ·
[MCFAM seminar: Volatility Targeting Is Trendy](https://cse.umn.edu/node/165016) ·
[Gao-Jiang-Yan](https://huggingface.co/papers/2512.23847.md) · [DatedGPT](https://www.alphaxiv.org/abs/2603.11838) ·
[Da et al., attention](https://pubsonline.informs.org/doi/fpi/10.1287/mnsc.2023.01294) ·
[Indonesia attention paper](https://journal.unnes.ac.id/journals/jcs/article/view/53895) ·
[Alpaca EU changelog](https://docs.alpaca.markets/eu/changelog) ·
[Alpaca FCM registration](https://secure.businesswire.com/news/home/20260806991651/en/Alpaca-Registers-as-Futures-Commission-Merchant-with-the-CFTC-and-NFA-to-Advance-Launch-of-Prediction-Markets) ·
[SoFi on PDT phase-in](https://www.sofi.com/learn/content/pattern-day-trading-rules/) ·
[BBW 2011](https://www.cfainstitute.org/en/research/financial-analysts-journal/2011/benchmarks-as-limits-to-arbitrage-understanding-the-low-volatility-anomaly) ·
[Li et al. 2014](https://aqr.com/Insights/Research/Journal-Article/The-Limits-to-Arbitrage-and-the-Low-Volatility-Anomaly) ·
[Moskowitz-Grinblatt 1999](https://ideas.repec.org/a/bla/jfinan/v54y1999i4p1249-1290.html)

---
