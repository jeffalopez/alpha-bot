# The research knowledge base (for agents)

Everything alpha-bot has researched, organized so an agent can find what it needs without reading 350k chars.
Restructured 2026-11-01 (Jeff approved a hard size cap on RESEARCH.md; ISSUES.md → Decisions).

## Layout

| Path | What | Cap |
|---|---|---|
| [`RESEARCH.md`](../RESEARCH.md) | Decision-grade summary: quality standard, current conclusions (graded, linked), evidence per paper slot, backtest results index, open questions, Index of topic files, pruning rules, "What's new" | **40,000 chars hard** (gate fails); prune at 32,000 (gate warns) |
| `research/topics/<slug>.md` | One file per topic: the full findings, numbers, sources, audit notes and errata | gate fails > 60,000; keep ≲ 40,000 (split if larger) |
| `research/topics/results-*.md` | Our own backtest/holdout results by round; index in `topics/backtest-results.md` | same |
| `research/archive/` | Superseded material, each file starting with a "Superseded on <date> by <link>" note | none |
| `research/audit/` | The 2026-11 audit reports (own research, strategy literature, intraday/alt-data, data/broker) | none |
| `research/decisions.md` | Decision journal: big calls with checkable expectations, graded (outcome vs process) by the weekly review; lessons | none |
| `research/reviews/` | Weekly per-account reviews (written by the weekly maintenance routine) | none |
| `research/QUEUE.md` | The idea queue the daily research engineer picks from (`ops/routines/research_engineer.md`); rules inside | none |
| `research/universe/` | FWD-AI-1/2 dated universe snapshots `top100_us_<date>.csv`, `next400_us_<date>.csv` (`data/top100.py`) | none |
| `research/ai_scores/` | FWD-AI-1 daily score rows `<date>.jsonl`, append-only (`research/ai_scores.py`) | none |
| `research/ai_scores_next400/` | FWD-AI-2 next-400 earnings-release score rows, same format, append-only | none |
| `research/prereg/` | Pre-registrations (`TEMPLATE.md`); `trials.csv`, `holdout_log.csv`, `deployments.csv` | none |

All of `research/` and `RESEARCH.md` count as docs for the pre-push gate (`scripts/check_docs.py`).

## Rules

1. **Read `RESEARCH.md` first**, then only the topic files you need (its Index says what each holds and when it
   must be re-verified). Don't load every topic file.
2. **Fresh = inside *Re-verify by*.** Use it and don't search the web. Stale or missing: research from primary
   sources, then update the topic file **in the same session**.
3. **Update in place.** Edit the existing entry; never add a duplicate section. Corrections get a dated ✎ note
   (before/after); retracted findings are struck through ~~like this~~, not deleted.
4. **Grade every claim** A/B/C per RESEARCH.md → Research quality standard. "Beats SPY" needs A. Cite the primary
   source you actually read; mark the rest "unverified".
5. **Topic file header** (keep it current): `Last reviewed`, `Re-verify by`, `Grade summary`, `Related slots`.
6. **Keep RESEARCH.md in sync:** if a grade, conclusion or slot's evidence changes, update its one line there and
   the Index row's dates. Summaries only; detail stays in the topic file.
7. **Archive superseded material** with `git mv` (or by moving the text) into `research/archive/`, with a pointer
   to what replaced it. Never delete research content.
8. **Weekly scout:** each dated entry goes INTO the relevant topic file (a new topic gets a new file + Index row),
   plus one line in RESEARCH.md → "What's new" (max 10 lines; prune lines older than a month).
9. **Weekly review** writes `research/reviews/weekly_<date>_<slot>.md`; it doesn't edit RESEARCH.md unless a
   finding changes a conclusion.
10. **Sizes:** `wc -m RESEARCH.md` before editing; past 32,000 prune first (RESEARCH.md → Pruning rules). A topic
    file approaching 40,000: split it by sub-topic or round.
11. Code comments and docs cite research as `research/topics/<file>.md → <section>`.
12. **No trial row without a committed prereg** (2026-11-18, enforced by `research.log_trial` for
    `research/trials.csv`): the research runner tags its rows itself; a hand-run script names its
    `research/prereg/<id>.md` with `research.use_prereg("<id>")` (once, top of `main()`), `log_trial(..., prereg=)` /
    `run_dev(..., prereg=)`, or `ALPHA_BOT_PREREG=<id>`; the row gets `[prereg-file:<id>]` in its notes. The file
    must exist and be committed without later edits. **Exempt kinds:** `rerun` (identical-spec re-run of a logged
    trial), `walk_forward` (summary of logged candidates), `stress` (cost/shock variant of a pre-registered trial)
    and `methodology` (gate calibration, synthetic or harness checks: not a strategy test, not counted in N). Any
    other kind (`dev`, `exploration`, `robustness_*`, `plateau`, `sweep`, …) needs the prereg. Other registry paths
    (tests, scratch) are not checked.

## Where did an old RESEARCH.md section go?

Every section of the pre-2026-11-01 RESEARCH.md moved verbatim (headings and anchors unchanged) to:

| Old section | Now in |
|---|---|
| Research quality standard | `RESEARCH.md` (unchanged) |
| Preamble and old Index | `archive/RESEARCH_index_pre_2026-11-01.md` |
| Frontier AI/ML for market prediction (2023–2026) | `topics/ai-ml-prediction.md` |
| Unconventional and alternative-data edges (exploration scouting) | `topics/alt-data-behavioral.md` |
| Behavioral and pattern-recognition edges (round-2 scouting) | `topics/alt-data-behavioral.md` |
| Our backtest results | `topics/backtest-results.md` |
| Broker choice: Alpaca vs IBKR vs Tradier | `topics/broker-alpaca-live.md` |
| Alpaca paper trading: keys and simulation limits | `topics/broker-alpaca-live.md` |
| Alpaca order types for the daily run (OPG, fractional, client ids) | `topics/broker-alpaca-live.md` |
| Alpaca market data plans (free IEX vs paid SIP) | `topics/broker-alpaca-live.md` |
| Pattern Day Trader (PDT) rule status | `topics/broker-alpaca-live.md` |
| Live readiness: small accounts, protective orders, GitHub live-key isolation | `topics/broker-alpaca-live.md` |
| Freakonomics-style incentive and linkage edges (exploration scouting) | `topics/freakonomics-edges.md` |
| Freakonomics-style edges: geographic lead-lag (item 4) | `topics/freakonomics-edges.md` |
| Item 4: geographic lead-lag (Parsons, Sabbatucci & Titman, RFS 2020) | `topics/freakonomics-edges.md` |
| Intraday round 2: auction fills, overnight drift, and flow effects | `topics/intraday-literature.md` |
| Structural edges: taxes, leverage, costs, and pre-2016 stock data | `topics/leverage-costs-taxes.md` |
| After-tax standings of the slots vs SPY, tax-loss harvesting | `topics/after-tax-2026-12.md`, `topics/tax-aware.md` |
| Leveraged ETFs for the core's legs (funds, fees, inception, data quality) | `topics/leverage-costs-taxes.md` |
| Long price history (pre-2016) for ETF robustness checks | `topics/long-history-data.md` |
| Macro, cross-asset, and options edges | `topics/macro-cross-asset-options.md` |
| Books: actionable lessons (Book Playbook) | `topics/practitioner-lessons.md` |
| How professional quant funds work, and a target architecture | `topics/practitioner-lessons.md` |
| Reference: "Investing 101" deck (Roni's long-term approach) | `topics/practitioner-lessons.md` |
| Audit erratum and evidence grades (2026-11-01, own-research audit) | `topics/results-audit-holdouts.md` |
| R4-1 robustness gates before holdout look #2 (2026-10-31): ✅ both gates PASS | `topics/results-audit-holdouts.md` |
| Erratum (2026-11-01): holdout looks #1 and #2 recomputed with the harness fix… | `topics/results-audit-holdouts.md` |
| HOLDOUT look #2: R4-1 `core_portfolio` (2026-11-01): ❌ FAIL (narrowly, on exc… | `topics/results-audit-holdouts.md` |
| Key results restated (excess-of-T-bill Sharpe) | `topics/results-audit-holdouts.md` |
| HOLDOUT look #1: B1 `spy_voltarget` (2026-10-31): ❌ FAIL (narrowly) | `topics/results-audit-holdouts.md` |
| Stress rehearsals: B1 vs SPY on 1980–2022 (2026-10-31, not trials) | `topics/results-audit-holdouts.md` |
| B1 pre-2016 robustness gate (2026-10-31, rule pre-committed in ISSUES.md) | `topics/results-audit-holdouts.md` |
| EDGAR event studies E-13D and E-VETO (EXPLORATION, DEV only, run 2026-10-31) | `topics/results-exploration-edgar.md` |
| E-PEAD8K: post-earnings drift keyed to the 8-K Item 2.02 (EXPLORATION, DEV on… | `topics/results-exploration-edgar.md` |
| E-FRI8K: bad-news 8-Ks dumped Friday night / holiday eve (EXPLORATION, DEV on… | `topics/results-exploration-edgar.md` |
| SM-1 small/mid-cap composite (ranks 501–2000, spread costs), EXPLORATION, run… | `topics/results-exploration-stocks.md` |
| Freakonomics round 1 (X1 text peers, X2 hype veto, X3 opportunistic insiders)… | `topics/results-exploration-stocks.md` |
| Exploration X-CEF / X-MA / X-MM: CEF discounts, cash merger arb, B1 macro mod… | `topics/results-exploration-stocks.md` |
| Alternative data: 13F best ideas (X13F) and Wikipedia attention (XWIKI) — EXP… | `topics/results-exploration-stocks.md` |
| FR-X4 geographic lead-lag (exploration, DEV, run 2026-10-31): FAIL | `topics/results-exploration-stocks.md` |
| Intraday (S3) — pre-registered trials, 2026-10-31 | `topics/results-intraday.md` |
| Intraday round 2 (R2I-1 … R2I-5) — exploration trials, 2026-10-31 | `topics/results-intraday.md` |
| E1 LightGBM ranker vs equal-weight composite (EXPLORATION, DEV only, run 2026… | `topics/results-round1.md` |
| Strategy library, pre-registered trials A1–C1 (DEV only, run 2026-10-31) | `topics/results-round1.md` |
| Validation toolkit on the round-1 registry (run 2026-10-31) | `topics/results-round1.md` |
| Pre-2016 signal check (OSAP/French), round 1 (run 2026-10-31) | `topics/results-round1.md` |
| Round 4 (ETF portfolios): C2 `b1_gold` and R4-1 `core_portfolio`, run once 20… | `topics/results-round4.md` |
| Round 4 (macro): C3 `b1_growth_trend`, run once 2026-10-31 | `topics/results-round4.md` |
| Round 4: R4-1 Lazy Prices (10-K text) IC test + A1 exclusion overlay, run onc… | `topics/results-round4.md` |
| Round 5 (exploration): levered core portfolio, run once 2026-10-31: beats SPY… | `topics/results-round5.md` |
| Round 5: R5-1 `broad_trend_sleeve` (33 ETFs, 9 groups), run once 2026-10-31: … | `topics/results-round5.md` |
| Round 2 confirmation: R2-1 STMOM and R2-2 VIX target (2026-10-31): ❌ both FAIL | `topics/results-rounds2-3.md` |
| Round 3 (ETF sleeves): pre-registered R3-1 and R3-2, run once 2026-10-31 | `topics/results-rounds2-3.md` |
| Round 7: R7-1 `core_growth` (core × 20% vol via leveraged ETFs), run once 202… | `topics/results-rounds6-7.md` |
| Round 6: R6-1 `spy_crash_only` (crash-only vol overlay), run once 2026-11-01:… | `topics/results-rounds6-7.md` |
| SEC EDGAR free fundamentals and insider data | `topics/sec-edgar-data.md` |
| Lazy Prices signal data (10-K text similarity) | `topics/sec-edgar-data.md` |
| Strategy evidence: what actually beats the market | `topics/strategy-evidence.md` |
| Stock-selection signals: what survives (cross-sectional) | `topics/strategy-evidence.md` |
| Timing, allocation, ML, and intraday: evidence review | `topics/strategy-evidence.md` |
| Monthly research scout, 2026-11 (anomaly decay, vol targeting, LLM look-ahead… | `topics/strategy-evidence.md` |
| Survivorship: does Alpaca have delisted stocks? | `topics/survivorship-universe.md` |
| Alpaca historical universe data (delisted names, survivorship) | `topics/survivorship-universe.md` |
| Deflated Sharpe ratio (multiple-testing correction) | `topics/validation-methods.md` |

Frozen records (`research/prereg/`, `research/audit/`) and older ISSUES.md log entries (now archived in `docs/history/`) still say
`RESEARCH.md → <section>`: they were left as committed. Look the section name up in the table above.
