# Our backtest results: index

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results); re-run from frozen spec before relying on a number
> **Grade summary:** see RESEARCH.md → Current conclusions; B1/R4-1 drawdown A; Sharpe claims B− or C
> **Related slots:** all
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): the "Our backtest results" section (about 230k chars), split into results files by round.

## Our backtest results

Results are split by round. Each file keeps the original sections verbatim (newest edits marked with dated errata).

- [Results: audit erratum, holdout looks, robustness gates, stress rehearsals](results-audit-holdouts.md): Own-research audit grades, holdout looks #1/#2, key results restated net of T-bills, B1/R4-1 gates
  - [🔧 Audit erratum and evidence grades (2026-11-01, own-research audit)](results-audit-holdouts.md#-audit-erratum-and-evidence-grades-2026-11-01-own-research-audit)
  - [R4-1 robustness gates before holdout look #2 (2026-10-31): ✅ both gates PASS](results-audit-holdouts.md#r4-1-robustness-gates-before-holdout-look-2-2026-10-31--both-gates-pass)
  - [🔧 Erratum (2026-11-01): holdout looks #1 and #2 recomputed with the harness fix. **Verdicts unchanged.**](results-audit-holdouts.md#-erratum-2026-11-01-holdout-looks-1-and-2-recomputed-with-the-harness-fix-verdicts-unchanged)
  - [🔒 HOLDOUT look #2: R4-1 `core_portfolio` (2026-11-01): ❌ FAIL (narrowly, on excess Sharpe)](results-audit-holdouts.md#-holdout-look-2-r4-1-core_portfolio-2026-11-01--fail-narrowly-on-excess-sharpe)
  - [Key results restated (excess-of-T-bill Sharpe)](results-audit-holdouts.md#key-results-restated-excess-of-t-bill-sharpe)
  - [🔒 HOLDOUT look #1: B1 `spy_voltarget` (2026-10-31): ❌ FAIL (narrowly)](results-audit-holdouts.md#-holdout-look-1-b1-spy_voltarget-2026-10-31--fail-narrowly)
  - [Stress rehearsals: B1 vs SPY on 1980–2022 (2026-10-31, not trials)](results-audit-holdouts.md#stress-rehearsals-b1-vs-spy-on-19802022-2026-10-31-not-trials)
  - [B1 pre-2016 robustness gate (2026-10-31, rule pre-committed in ISSUES.md)](results-audit-holdouts.md#b1-pre-2016-robustness-gate-2026-10-31-rule-pre-committed-in-issuesmd)
- [Results: rounds 6-7 (R6-1 crash-only overlay, R7-1 core_growth)](results-rounds6-7.md): R7-1 PASS (grade C), R6-1 FAIL
  - [Round 7: R7-1 `core_growth` (core × 20% vol via leveraged ETFs), run once 2026-11-01: ✅ PASS](results-rounds6-7.md#round-7-r7-1-core_growth-core--20-vol-via-leveraged-etfs-run-once-2026-11-01--pass)
  - [Round 6: R6-1 `spy_crash_only` (crash-only vol overlay), run once 2026-11-01: ❌ FAIL](results-rounds6-7.md#round-6-r6-1-spy_crash_only-crash-only-vol-overlay-run-once-2026-11-01--fail)
- [Results: return stacking (P7 STK-T/G/B/MIX + LEV-0)](results-stacking.md): all four FAIL on PRE_DEV (grade B); beat LEV-0 at equal vol
  - [P7 return stacking, run once 2026-11-01: ❌ all four members FAIL](results-stacking.md#p7-return-stacking-run-once-2026-11-01--all-four-members-fail)
- [Results: downside-volatility sizing for B1 (B1-DOWNSIDE-VOL, 2026-12-20)](results-downside-vol-2026-12.md): ❌ FAIL (B); better on DEV, worse on 1993–2015, deeper drawdown, more turnover; B1 stays
- [Results: research-queue batch (core lag/tranches, R3-1 abroad/IWM/1928–60, Halloween, B1+SHY, trend definition, QQQ, GEM, country momentum)](results-research-queue.md): 3 PASS (core-lag1, core-tranche B; b1-shy-riskoff B−), 8 FAIL; run on the Mac 2026-11-02
  - [Mac batch 2026-11-02: 10 preregs + 1 rerun, one run each](results-research-queue.md#mac-batch-2026-11-02-10-preregs--1-rerun-one-run-each)
- [LH long-history near-miss re-tests (C3 1961–92, TM-B 1927–89, GP 1963–89)](../results/long-history-near-misses.md): C3 ❌, GP ❌ (underpowered, DD deeper), TM-B vol-scaled momentum winners ✅ all bars (grade B; lost at period costs, decays after 2008, DEV-window −4.5 pp)
- [X-MA-H merger arb held to close (X-MA's 353 cash deals, T-bill sleeve, DEV)](../results/merger_arb_hold.md): ❌ FAIL
  (0.37%/yr vs BIL 0.89%, PSR 0.44, max DD −13%; deals + SPY 6.2% vs 11.6%; family SPA p 1.00; 10 trials)
- [EFR-1 ETF flow reversal on the 9 sector SPDRs (pooled 2006-08..2022-12, SSGA shares lag 1)](../results/etf-flow-reversal.md): ❌ FAIL (−0.78 pp/yr vs SPY, SPA p 0.73, rank IC ≈ 0; 12 trials; closed for sector SPDRs)
- [SCV-1 small-cap value tilt (Ken French 1926–2015)](../results/explore_scv1_smallvalue_tilt.md): exploration PASS (grade B); post-1993 +0.9 pp/yr, t 1.45
- [CL-1 SEC comment letters (top 500, EDGAR dissemination day, DEV)](../results/explore_comment_letters.md): exploration ❌ FAIL (grade C); CAR50 −0.34% (t −0.8), exit overlay lowers EW and A1, SPA p 0.61
- [RONI-1 Roni's "Investing 101" method (steps 3–7 as rules, top 500, DEV)](../results/roni_method_2026-11.md): exploration ❌ FAIL (grade C); 6.7%/yr vs SPY 11.2%, trend gate costs most, insider boost ≈ 0
- [Results: stock-level exploration (SM-1, Freakonomics, CEF/merger/macro, 13F/Wikipedia, FR-X4)](results-exploration-stocks.md): Exploration trials on stocks and alt data; all FAIL except SM-1 beats IWM
  - [SM-1 small/mid-cap composite (ranks 501–2000, spread costs), EXPLORATION, run once 2026-10-31: ❌ FAIL (IC t 1.99 vs bar 2.0; beats IWM, not SPY)](results-exploration-stocks.md#sm-1-smallmid-cap-composite-ranks-5012000-spread-costs-exploration-run-once-2026-10-31--fail-ic-t-199-vs-bar-20-beats-iwm-not-spy)
  - [Freakonomics round 1 (X1 text peers, X2 hype veto, X3 opportunistic insiders), EXPLORATION, run once 2026-10-31: ❌ all three FAIL](results-exploration-stocks.md#freakonomics-round-1-x1-text-peers-x2-hype-veto-x3-opportunistic-insiders-exploration-run-once-2026-10-31--all-three-fail)
  - [Exploration X-CEF / X-MA / X-MM: CEF discounts, cash merger arb, B1 macro modifier (2026-10-31)](results-exploration-stocks.md#exploration-x-cef--x-ma--x-mm-cef-discounts-cash-merger-arb-b1-macro-modifier-2026-10-31)
  - [Alternative data: 13F best ideas (X13F) and Wikipedia attention (XWIKI) — EXPLORATION, DEV only, run 2026-11-01](results-exploration-stocks.md#alternative-data-13f-best-ideas-x13f-and-wikipedia-attention-xwiki--exploration-dev-only-run-2026-11-01)
  - [X13F — best ideas of concentrated small 13F managers](results-exploration-stocks.md#x13f--best-ideas-of-concentrated-small-13f-managers)
  - [XWIKI — Wikipedia attention shock](results-exploration-stocks.md#xwiki--wikipedia-attention-shock)
  - [FR-X4 geographic lead-lag (exploration, DEV, run 2026-10-31): FAIL](results-exploration-stocks.md#fr-x4-geographic-lead-lag-exploration-dev-run-2026-10-31-fail)
- [Results: EDGAR event studies (E-13D, E-VETO, E-PEAD8K, E-FRI8K)](results-exploration-edgar.md): 8-K and 13D event studies; none promising
  - [EDGAR event studies E-13D and E-VETO (EXPLORATION, DEV only, run 2026-10-31)](results-exploration-edgar.md#edgar-event-studies-e-13d-and-e-veto-exploration-dev-only-run-2026-10-31)
  - [E-PEAD8K: post-earnings drift keyed to the 8-K Item 2.02 (EXPLORATION, DEV only, run 2026-10-31): ❌ not promising](results-exploration-edgar.md#e-pead8k-post-earnings-drift-keyed-to-the-8-k-item-202-exploration-dev-only-run-2026-10-31--not-promising)
  - [E-FRI8K: bad-news 8-Ks dumped Friday night / holiday eve (EXPLORATION, DEV only, run 2026-10-31): ❌ not promising](results-exploration-edgar.md#e-fri8k-bad-news-8-ks-dumped-friday-night--holiday-eve-exploration-dev-only-run-2026-10-31--not-promising)
- [Results: round 1 (strategy library A1-C1, validation toolkit, OSAP pre-2016 check, E1 LightGBM)](results-round1.md): First pre-registered library, validation gates on the registry, OSAP/French check, ML ranker
  - [E1 LightGBM ranker vs equal-weight composite (EXPLORATION, DEV only, run 2026-10-31)](results-round1.md#e1-lightgbm-ranker-vs-equal-weight-composite-exploration-dev-only-run-2026-10-31)
  - [Strategy library, pre-registered trials A1–C1 (DEV only, run 2026-10-31)](results-round1.md#strategy-library-pre-registered-trials-a1c1-dev-only-run-2026-10-31)
  - [Validation toolkit on the round-1 registry (run 2026-10-31)](results-round1.md#validation-toolkit-on-the-round-1-registry-run-2026-10-31)
  - [Pre-2016 signal check (OSAP/French), round 1 (run 2026-10-31)](results-round1.md#pre-2016-signal-check-osapfrench-round-1-run-2026-10-31)
- [Results: intraday (S3 pre-registered, R2I-1 … R2I-5 exploration)](results-intraday.md): Minute-bar trials; nothing graduates; basis for the day-trade labs
  - [Intraday (S3) — pre-registered trials, 2026-10-31](results-intraday.md#intraday-s3--pre-registered-trials-2026-10-31)
  - [Intraday round 2 (R2I-1 … R2I-5) — exploration trials, 2026-10-31](results-intraday.md#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)
- [Results: rounds 2-3 (R2-1 STMOM, R2-2 VIX target, R3-1/R3-2 ETF sleeves)](results-rounds2-3.md): Round 2 FAIL; round 3 PASS (R3-1 spy_carver, R3-2 b1_trend_blend)
  - [Round 2 confirmation: R2-1 STMOM and R2-2 VIX target (2026-10-31): ❌ both FAIL](results-rounds2-3.md#round-2-confirmation-r2-1-stmom-and-r2-2-vix-target-2026-10-31--both-fail)
  - [Round 3 (ETF sleeves): pre-registered R3-1 and R3-2, run once 2026-10-31](results-rounds2-3.md#round-3-etf-sleeves-pre-registered-r3-1-and-r3-2-run-once-2026-10-31)
- [Results: round 4 (C2 b1_gold, R4-1 core_portfolio, C3 growth-trend, Lazy Prices)](results-round4.md): R4-1 core PASS on DEV (later failed holdout look #2); C3 and Lazy Prices FAIL
  - [Round 4 (ETF portfolios): C2 `b1_gold` and R4-1 `core_portfolio`, run once 2026-10-31](results-round4.md#round-4-etf-portfolios-c2-b1_gold-and-r4-1-core_portfolio-run-once-2026-10-31)
  - [Round 4 (macro): C3 `b1_growth_trend`, run once 2026-10-31](results-round4.md#round-4-macro-c3-b1_growth_trend-run-once-2026-10-31)
  - [Round 4: R4-1 Lazy Prices (10-K text) IC test + A1 exclusion overlay, run once 2026-10-31: ❌ FAIL](results-round4.md#round-4-r4-1-lazy-prices-10-k-text-ic-test--a1-exclusion-overlay-run-once-2026-10-31--fail)
- [Results: round 5 (levered core exploration, R5-1 broad trend sleeve)](results-round5.md): Levered core beats SPY only partially; broad trend sleeve FAIL
  - [Round 5 (exploration): levered core portfolio, run once 2026-10-31: beats SPY only partially](results-round5.md#round-5-exploration-levered-core-portfolio-run-once-2026-10-31-beats-spy-only-partially)
  - [Round 5: R5-1 `broad_trend_sleeve` (33 ETFs, 9 groups), run once 2026-10-31: ❌ FAIL](results-round5.md#round-5-r5-1-broad_trend_sleeve-33-etfs-9-groups-run-once-2026-10-31--fail)
