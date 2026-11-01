# Frontier AI/ML for market prediction (2023-2026)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** 2027-05-01 (fast-moving: every 6 months)
> **Grade summary:** mostly B; foundation-model forecasting claims C; one A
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
  approval.**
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
