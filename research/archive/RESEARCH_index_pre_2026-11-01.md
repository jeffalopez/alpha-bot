# Archived: RESEARCH.md preamble and Index before the 2026-11-01 restructure

> **Superseded on 2026-11-01** by the new [RESEARCH.md](../../RESEARCH.md) (graded summary + Index of topic files). Kept for history; links below were re-pointed to the topic files that now hold each section.
> The duplicated "Our backtest results" index lines were stale status lines (one per merge).

# Research Log

> **Check here before searching the web.** Every topic lists the date it was researched,
> its sources, and the findings. If a topic is time-sensitive (prices, regulations, API
> limits) and older than **90 days**, re-verify it online, then update the entry in place.
> Don't add a duplicate.
>
> Format: `## Topic` → **Researched:** date · **Re-verify by:** date (for time-sensitive
> topics) → findings → sources. Newest topics go at the top. Mark retracted findings ~~like this~~.

## Index

- [Research quality standard](../../RESEARCH.md#research-quality-standard) (grades A/B/C, primary sources, net of cost, OOS, reproducibility) and the [audit erratum and evidence grades, 2026-11](../topics/results-audit-holdouts.md#-audit-erratum-and-evidence-grades-2026-11-01-own-research-audit)
- [Monthly research scout, 2026-11](../topics/strategy-evidence.md#monthly-research-scout-2026-11-anomaly-decay-vol-targeting-llm-look-ahead-pdtalpaca-attention)
- [Leveraged ETFs for the core's legs (funds, fees, inception, data quality)](../topics/leverage-costs-taxes.md#leveraged-etfs-for-the-cores-legs-funds-fees-inception-data-quality)
- [Our backtest results → Round 7: R7-1 `core_growth` (core × 20% vol via leveraged ETFs) ✅ PASS](../topics/results-rounds6-7.md#round-7-r7-1-core_growth-core--20-vol-via-leveraged-etfs-run-once-2026-11-01--pass)
- [Freakonomics-style incentive and linkage edges](../topics/freakonomics-edges.md#freakonomics-style-incentive-and-linkage-edges-exploration-scouting) (incl. [FR-X4 geographic lead-lag results](../topics/results-exploration-stocks.md#fr-x4-geographic-lead-lag-exploration-dev-run-2026-10-31-fail))
- [SM-1 small/mid-cap composite (ranks 501–2000, spread costs)](../topics/results-exploration-stocks.md#sm-1-smallmid-cap-composite-ranks-5012000-spread-costs-exploration-run-once-2026-10-31--fail-ic-t-199-vs-bar-20-beats-iwm-not-spy)
- [Freakonomics-style incentive and linkage edges](../topics/freakonomics-edges.md#freakonomics-style-incentive-and-linkage-edges-exploration-scouting)
- [Live readiness: small accounts, protective orders, GitHub live-key isolation](../topics/broker-alpaca-live.md#live-readiness-small-accounts-protective-orders-github-live-key-isolation)
- [Books: actionable lessons](../topics/practitioner-lessons.md#books-actionable-lessons-book-playbook)
- [Macro, cross-asset, and options edges](../topics/macro-cross-asset-options.md#macro-cross-asset-and-options-edges)
- [Unconventional and alternative-data edges](../topics/alt-data-behavioral.md#unconventional-and-alternative-data-edges-exploration-scouting)
- [Frontier AI/ML for market prediction](../topics/ai-ml-prediction.md#frontier-aiml-for-market-prediction-20232026)
- [Intraday round 2: auction fills, overnight drift, and flow effects](../topics/intraday-literature.md#intraday-round-2-auction-fills-overnight-drift-and-flow-effects)
- [Behavioral and pattern-recognition edges](../topics/alt-data-behavioral.md#behavioral-and-pattern-recognition-edges-round-2-scouting)
- [Structural edges: taxes, leverage, costs, and pre-2016 stock data](../topics/leverage-costs-taxes.md#structural-edges-taxes-leverage-costs-and-pre-2016-stock-data)
- [How professional quant funds work, and a target architecture](../topics/practitioner-lessons.md#how-professional-quant-funds-work-and-a-target-architecture)
- [Long price history (pre-2016) for ETF robustness checks](../topics/long-history-data.md#long-price-history-pre-2016-for-etf-robustness-checks)
- [Lazy Prices signal data (10-K text similarity)](../topics/sec-edgar-data.md#lazy-prices-signal-data-10-k-text-similarity)
- [Stock-selection signals: what survives](../topics/strategy-evidence.md#stock-selection-signals-what-survives-cross-sectional)
- [Timing, allocation, ML, and intraday: evidence review](../topics/strategy-evidence.md#timing-allocation-ml-and-intraday-evidence-review)
- [Alpaca historical universe data (delisted names, survivorship)](../topics/survivorship-universe.md#alpaca-historical-universe-data-delisted-names-survivorship)
- [Deflated Sharpe ratio (multiple-testing correction)](../topics/validation-methods.md#deflated-sharpe-ratio-multiple-testing-correction)
- [Key results restated (excess-of-T-bill Sharpe)](../topics/results-audit-holdouts.md#key-results-restated-excess-of-t-bill-sharpe): which "beats SPY risk-adjusted" claims survive net of T-bills
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 ETF portfolios](../topics/results-round4.md#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31), [Round 5 levered core (exploration)](../topics/results-round5.md#round-5-exploration-levered-core-portfolio-run-once-2026-10-31-beats-spy-only-partially))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 ETF portfolios](../topics/results-round4.md#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31), [Round 5 broad trend sleeve](../topics/results-round5.md#round-5-r5-1-broad_trend_sleeve-33-etfs-9-groups-run-once-2026-10-31--fail))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [R4-1 robustness gates before holdout look #2](../topics/results-audit-holdouts.md#r4-1-robustness-gates-before-holdout-look-2-2026-10-31--both-gates-pass), [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 ETF portfolios](../topics/results-round4.md#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 C3 growth-trend](../topics/results-round4.md#round-4-macro-c3-b1_growth_trend-run-once-2026-10-31))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31), [Round 4 Lazy Prices](../topics/results-round4.md#round-4-r4-1-lazy-prices-10-k-text-ic-test--a1-exclusion-overlay-run-once-2026-10-31--fail))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Exploration X-CEF / X-MA / X-MM](../topics/results-exploration-stocks.md#exploration-x-cef--x-ma--x-mm-cef-discounts-cash-merger-arb-b1-macro-modifier-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [Validation toolkit: SPA, PBO, haircuts, speed limit, IC](../topics/results-round1.md#validation-toolkit-on-the-round-1-registry-run-2026-10-31), [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31))
- [Our backtest results](../topics/backtest-results.md#our-backtest-results) (incl. [13F best ideas and Wikipedia attention](../topics/results-exploration-stocks.md#alternative-data-13f-best-ideas-x13f-and-wikipedia-attention-xwiki--exploration-dev-only-run-2026-11-01), [Pre-2016 signal check (OSAP/French)](../topics/results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31), [Round 3 ETF sleeves](../topics/results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31))
- [Our backtest results → E-PEAD8K: post-earnings drift keyed to the 8-K Item 2.02 ❌ not promising](../topics/results-exploration-edgar.md#e-pead8k-post-earnings-drift-keyed-to-the-8-k-item-202-exploration-dev-only-run-2026-10-31--not-promising)
- [Our backtest results → Round 6: R6-1 `spy_crash_only` (crash-only vol overlay) ❌ FAIL](../topics/results-rounds6-7.md#round-6-r6-1-spy_crash_only-crash-only-vol-overlay-run-once-2026-11-01--fail)
- [Strategy evidence: what actually beats the market](../topics/strategy-evidence.md#strategy-evidence-what-actually-beats-the-market)
- [Reference: "Investing 101" deck (Roni's long-term approach)](../topics/practitioner-lessons.md#reference-investing-101-deck-ronis-long-term-approach)
- [SEC EDGAR free fundamentals and insider data](../topics/sec-edgar-data.md#sec-edgar-free-fundamentals-and-insider-data)
- [Survivorship: does Alpaca have delisted stocks?](../topics/survivorship-universe.md#survivorship-does-alpaca-have-delisted-stocks)
- [Alpaca paper trading: keys and simulation limits](../topics/broker-alpaca-live.md#alpaca-paper-trading-keys-and-simulation-limits)
- [Alpaca order types for the daily run (OPG, fractional, client ids)](../topics/broker-alpaca-live.md#alpaca-order-types-for-the-daily-run-opg-fractional-client-ids)
- [Broker choice: Alpaca vs IBKR vs Tradier](../topics/broker-alpaca-live.md#broker-choice-alpaca-vs-ibkr-vs-tradier)
- [Alpaca market data plans (free IEX vs paid SIP)](../topics/broker-alpaca-live.md#alpaca-market-data-plans-free-iex-vs-paid-sip)
- [Pattern Day Trader (PDT) rule status](../topics/broker-alpaca-live.md#pattern-day-trader-pdt-rule-status)

---
