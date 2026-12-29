# Research Log

> **Check here before searching the web.** This file is the decision-grade **summary** of everything
> researched for alpha-bot. The detail (every finding, number, source link, audit note and erratum) lives in
> one file per topic under [`research/topics/`](research/topics/). How the knowledge base works:
> [`research/README.md`](research/README.md).
>
> **Hard cap: 40,000 characters; self-prune at 32,000** (pre-push doc gate, `scripts/check_docs.py`; Jeff
> approved 2026-11-01). Topic files are capped at 60,000 (keep each ≲ 40,000; split if larger).

## How to use this file

1. Read this file first: quality standard, conclusions, slot evidence, Index.
2. Open only the topic files you need. Each starts with *Last reviewed*, *Re-verify by*, *Grade summary* and
   *Related slots*. If a topic is inside its *Re-verify by* date, use it and don't search the web.
3. If it's stale or missing: research primary sources, then **update the topic file in place** (dated, graded A/B/C,
   meaning for the bot, sources) and the matching conclusion, slot and Index rows here; retractions get ~~strikeout~~
   and a dated erratum.
4. Superseded material moves to [`research/archive/`](research/archive/) with a pointer to what replaced it
   (git keeps history; nothing is deleted).

## Research quality standard

**Adopted 2026-11-01 (own-research audit, `research/audit/2026-11_own_research_audit.md`).** It applies to every
result in this file and to every literature entry used to justify a trial.

- **Grade every claim.**
  - **A (strong):** net of costs, out of sample (holdout or genuinely unseen history), survives the family's
    multiple testing (SPA or DSR with the family N), and holds in more than one regime.
  - **B (suggestive):** real in history, but regime-dependent, or not confirmed out of sample.
  - **C (weak or unsupported):** inside the noise (the CI spans zero), or no independent test (designed after
    seeing the data).

  "Beats SPY" needs A. Paper slots may run B or C strategies as learning or forward tests, labeled as such.
- **Primary sources.** A literature claim cites the paper or official document actually read, not a blog's or a
  model's summary. Unread claims are marked "unverified".
- **Net of cost, excess of T-bills.** At least 5 bps per side (per-name spread costs below the top 500). Sharpe in
  excess of T-bills (DTB3) next to rf = 0, against SPY total return over the same days and costs. Leverage in
  comparisons is financed at T-bills (`excess_matrix(mode="vol_matched_rf")`), never at 0%.
- **Out of sample.** Design on DEV only. Say which windows were seen before a test was designed. A test on seen
  data is reported as such and can't earn grade A.
- **Uncertainty.** Report the Sharpe SE or a bootstrap CI of the difference vs SPY, plus the family's trial count
  (N distinct configurations), next to every headline number.
- **Reproducibility.** Every registry row saves its daily returns (`returns_hash`). Headline results are re-run
  from the frozen spec before they're relied on (`kind="rerun"`, max daily difference 0). An error gets a dated
  erratum with before/after numbers; rows and text are never silently overwritten.

Literature grades (used inline in topic files) follow the same letters: **[A]** replicated, net of costs, out of
sample (for a fact such as a fee or rule: verified on the official source); **[B]** one credible study, or gross,
or in-sample; **[C]** unverified, abstract-only, vendor or blog. ✎ marks a correction made by the 2026-11 audits
(`research/audit/`).

## What's new

*(Max 10 lines, newest first, one line each; pruned monthly. Detail goes into the topic file.)*

- 2026-12-29: independent review: no look-ahead, B1 replicates; 3 new ideas (8 runs) none promoted (C); a zero-edge book passes the go-live rule ~half the time → [independent-review](research/topics/independent-review-2026-12.md); source corrections marked ✎ (no verdict changes)
- 2026-12-28: post-open fill cost slot2/3/6 (+14.5/+19.3/−11.9 bp) was mostly the IEX-mid benchmark (A); true ≈ +4–5 bp (B, NBBO half-spread); no trading change, telemetry reference fixed → [execution-postopen-cost](research/topics/execution-postopen-cost-2026-12.md)
- 2026-12-27: scout (intraday): 3rd-Friday expiry spike +11.7 bp/event post-2011 (B) → draft `draft_20261227_3fps_spy` (DEV check: no overnight spike in SPY's open print → don't register); 23/5 live, auctions same (A); live OPG/CLS: confirm with sales (A) → [intraday-literature](research/topics/intraday-literature.md#weekly-research-scout-2026-12-27-focus-day-trading--auctions--fill-realism).
- 2026-12-22: bench screen: FWD-MF registered (SB-3 + 20% DBMF inside the growth engine; trend premium A, 20% diversifier B; virtual `fwd_mf_sb3` from 12-31, power ≤ 30%); 6 candidates rejected → [beat-spy-levers §6](research/topics/beat-spy-levers-2026-11.md#6-forward-bench-widening-2026-12-22-candidate-screen-one-accepted-fwd-mf).
- 2026-12-22: after-tax value of every slot if sold today (assumed 40.8/23.8%): 7 weeks, all short-term, gaps ≈ 0.6× pre-tax; turnover is the tax problem (growth 8×/yr) → [after-tax](research/topics/after-tax-2026-12.md); FWD-TLH SPY↔SCHX registered → [prereg](research/prereg/fwd_tlh_2026-12.md).
- 2026-12-20: scout (costs): TAF at 2026 rates through 2028 (A); Alpaca 605: S&P 500 market orders ≈ 1–1.6 bp/side live (B; 5 bp floor conservative); fredgraph CSV bot-blocked (B) → [leverage-costs-taxes](research/topics/leverage-costs-taxes.md#weekly-research-scout-2026-12-20-focus-data-broker-regulation-costs).
- 2026-12-20: B1 sized by downside vol (Wang-Yan 2021, read: B): ❌ DEV +0.05 excess Sharpe, 1993–2015 −0.03, deeper DD; B1 stays → [results-downside-vol](research/topics/results-downside-vol-2026-12.md).
- 2026-12-13: scout (risk/allocation): ProShares 2026-12-09 closes 11 niche funds, none ours (A); Boyd et al. SPY/AGG/GLD vol control maxDD 16–18% vs SPY 55% (B), return edge in-sample (C) → [leverage-costs-taxes](research/topics/leverage-costs-taxes.md#weekly-research-scout-2026-12-13-focus-risk--allocation--trend--vol-targeting--leveraged-etfs).

## Current conclusions

The findings that drive the bot. Format: **grade** · date · finding → topic file. "Beats SPY" needs A; nothing
we have is A on return or Sharpe.

1. **A** · 2026-11-01 · No strategy we tested beats SPY on return after the search: SPA over the whole ETF
   family p = 0.18–0.73 on raw returns; DSR ≈ 0 for every candidate (N = 297 global, 70 for the ETF family) →
   [results-audit-holdouts](research/topics/results-audit-holdouts.md#-audit-erratum-and-evidence-grades-2026-11-01-own-research-audit)
2. **A** · 2026-11-01 · R4-1 `core_portfolio` gives **much smaller drawdowns** than the market in **every** tested bear
   (US median ≈ 0.34× the market's drop over 14 bears since 1961, 0.43× without 2000–02/2008, worst 0.55×; ✎ 12-29: the
   "0.22×" pools in 85 correlated foreign bears; R8-BEAR). **B1 only ≈ 0.85× (grade C: late de-risking)**; growth ≈ 0.94× →
   [research/results/round8_bear_markets_oos.md](research/results/round8_bear_markets_oos.md)
3. **C** · 2026-10-31 · B1's Sharpe ≥ SPY's **failed holdout look #1** (excess Sharpe 0.990 vs 1.045, 2023–26) →
   [results-audit-holdouts](research/topics/results-audit-holdouts.md#-holdout-look-1-b1-spy_voltarget-2026-10-31--fail-narrowly)
4. **B−** · 2026-11-01 · R4-1 core's higher excess Sharpe is historical and bear-market-only; **failed holdout
   look #2** (0.885 vs bar 0.902) → [results-audit-holdouts](research/topics/results-audit-holdouts.md#-holdout-look-2-r4-1-core_portfolio-2026-11-01--fail-narrowly-on-excess-sharpe)
5. **B** · 2026-11-01 · The risk-adjusted edge of every ETF book is **regime-dependent**: it comes from the
   2000–02 and 2008 bear markets; ex those years it is ≈ 0 (B1 +0.00, core +0.02, growth −0.09) →
   [results-audit-holdouts](research/topics/results-audit-holdouts.md#-audit-erratum-and-evidence-grades-2026-11-01-own-research-audit)
6. **A** · 2026-11-01 · Report Sharpe **in excess of T-bills**: at rf = 0 cash-heavy books look better; DEV edges
   of R3-2/R4-1 shrink ≈ 40% (+0.23 → +0.14), 1993–2015 edges shrink more →
   [results-audit-holdouts](research/topics/results-audit-holdouts.md#key-results-restated-excess-of-t-bill-sharpe)
7. **C** · 2026-11-01 · R7-1 `core_growth` (core × 20% vol via leveraged ETFs) PASSED its bars (PRE_DEV CAGR
   11.1% vs SPY 8.9%, excess Sharpe 0.49 vs 0.41, max DD −46% vs −55%) but was designed after seeing the data;
   active +2.2%/yr [−1.5, +6.0]; forward paper is its only OOS test. **Closest live funds (risk parity) lost to SPY at SPY's
   vol: AQRIX −1.7, ABRZX −3.9 pp/yr over 16–17 y** ([evidence map R10](research/results/evidence_map_2026-11.md)) →
   [results-rounds6-7](research/topics/results-rounds6-7.md#round-7-r7-1-core_growth-core--20-vol-via-leveraged-etfs-run-once-2026-11-01--pass)
8. **A** · 2026-11-01 · Vol targeting cuts drawdowns but its Sharpe gain is not reliable out of sample
   (Cederburg et al. JFE 2020); a crash-only overlay (R6-1) and a downside-vol estimator (2026-12-20, B) FAILED →
   [strategy-evidence](research/topics/strategy-evidence.md#timing-allocation-ml-and-intraday-evidence-review), [results-downside-vol](research/topics/results-downside-vol-2026-12.md)
9. **A** (decay) / **B** (long-only) · 2026-11-01 · Published anomalies decay: −26% OOS, −58% post-publication (McLean-Pontiff);
   after costs the average long-short anomaly earns a few bp/month (Chen-Velikov), after borrow fees ≈ 0 (MPP JF 2025). Assume
   ≈ 0 long-only: our own tests say so; ✎ 12-29: which leg pays is disputed (MPP: short; Blitz 2020: long) → [strategy-evidence](research/topics/strategy-evidence.md#stock-selection-signals-what-survives-cross-sectional), [sweep_2026-11](research/topics/sweep_2026-11.md)
10. **B** · 2026-11-01 · Profitability/quality is the best-supported stock signal (gross, long-short); insider buys
    an overlay (opportunistic, not routine); our large-cap tests (A1, X3) and SM-1 still FAILED their bars →
    [strategy-evidence](research/topics/strategy-evidence.md#strategy-evidence-what-actually-beats-the-market)
11. **C** · 2026-10-31 · A1 quality, R2-1 STMOM, R3-1 and the trend sleeves: "beats SPY" grade C; run only as
    forward/learning tests → [results-round1](research/topics/results-round1.md#strategy-library-pre-registered-trials-a1c1-dev-only-run-2026-10-31),
    [results-rounds2-3](research/topics/results-rounds2-3.md#round-2-confirmation-r2-1-stmom-and-r2-2-vix-target-2026-10-31--both-fail)
12. **C+** · 2026-10-31 · SM-1 small/mid composite beats IWM (PSR 0.948) but not SPY; failed its IC bar (t 1.99 vs
    2.0) → [results-exploration-stocks](research/topics/results-exploration-stocks.md#sm-1-smallmid-cap-composite-ranks-5012000-spread-costs-exploration-run-once-2026-10-31--fail-ic-t-199-vs-bar-20-beats-iwm-not-spy)
13. **B** · 2026-11-01 · Overnight drift is real but thin (≈ +3.5 bp/night gross vs 2–5 bp costs); its 2–3 a.m. ET core is
    ≈ 0 in 2021–25 (its authors; ✎ 12-29: they give no full close→open figure); nothing intraday graduates; labs = learning data → [results-intraday](research/topics/results-intraday.md#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31),
    [intraday-literature](research/topics/intraday-literature.md)
14. **A** · 2026-11-01 · Auction orders (OPG/CLS) are the main execution-cost lever; live Alpaca routes them to the
    primary auction. **Paper has no real auctions** (B/A: paper CLS = market order at the close, most expired
    2026-11-02) → paper labs enter by late `day` limit → [intraday-literature](research/topics/intraday-literature.md),
    [broker-alpaca-live](research/topics/broker-alpaca-live.md#alpaca-order-types-for-the-daily-run-opg-fractional-client-ids)
15. **B** · 2026-11-01 · Backtest → live decay is large (bank alt-beta median Sharpe 1.20 → 0.31); risk-based
    weights only, demote only at quarterly reviews → [practitioner-lessons](research/topics/practitioner-lessons.md#how-professional-quant-funds-work-and-a-target-architecture)
16. **A** · 2026-11-01 · Most macro return predictors fail out of sample (Goyal-Welch-Zafirov 2024); our B1 macro
    modifier X-MM FAILED → [macro-cross-asset-options](research/topics/macro-cross-asset-options.md)
17. **B** · 2026-11-02 · ML/LLM: foundation models don't predict returns well; LLM tests need point-in-time models or
    forward data; clean LLM text edges are small-cap and decaying (large-cap IC 0–0.03) →
    [ai-ml-prediction](research/topics/ai-ml-prediction.md#llm-reading-of-filings-and-earnings-text-2026-11-02), [results-round1](research/topics/results-round1.md#e1-lightgbm-ranker-vs-equal-weight-composite-exploration-dev-only-run-2026-10-31)
18. **B** · 2026-11-02 · Taxable account: after tax B1/core trail SPY on DEV by ≈ 2.0/4.6 pp/yr (C6 brackets; TLH study flat
    rates); TLH on SPY adds only +0.1–0.35 pp/yr (+0.2–0.6 held to step-up), HIFO more than TLH on the strategies; account
    type is decisive → [tax-aware](research/topics/tax-aware.md), [c6_after_tax](research/results/c6_after_tax.md) (✎ was "30–100 bp, unmeasured")
19. **A** · 2026-11-01 · Leveraged-ETF fees and inception dates for R7-1's legs (UPRO 0.88%, TMF 0.90% net, ...)
    verified on issuer pages; synthetic pre-inception model within ±1 pp/yr →
    [leverage-costs-taxes](research/topics/leverage-costs-taxes.md#leveraged-etfs-for-the-cores-legs-funds-fees-inception-data-quality)
20. **A** · 2026-11-01 · Alpaca has prices for delisted names (survivorship-free backtests possible) but not the
    historical *list* or delisting returns; SIP daily from 2016-01-04; adjusted bars miss spin-offs, closes are
    sometimes late prints → `dq1` panels; preregs from 2026-11-18 use `v2` + EDGAR end-reason haircuts → [survivorship-universe](research/topics/survivorship-universe.md)
21. **A** · 2026-11-01 · EDGAR fundamentals and Form 4: free, point-in-time (filing date) → [sec-edgar-data](research/topics/sec-edgar-data.md)
22. **A** · 2026-11-01 · Free long history (Yahoo TR, DTB3, French) from 1993 → [long-history-data](research/topics/long-history-data.md)
23. **A** · 2026-11-01 · PDT rule and $25k minimum gone (effective 2026-06-04, broker phase-in to 2027-10-20) →
    [broker-alpaca-live](research/topics/broker-alpaca-live.md#pattern-day-trader-pdt-rule-status)
24. **A** · 2026-11-01 · Free IEX data suits daily-bar research; intraday needs SIP (free SIP is 15 min delayed) → [broker-alpaca-live](research/topics/broker-alpaca-live.md#alpaca-market-data-plans-free-iex-vs-paid-sip)
25. **A** · 2026-11-01 · DSR/PSR formulas verified on the paper's worked example (unit-tested); 2026-11-18: gates hold
    their size but have ≈ 27% power for a +1 pp/yr edge on DEV (≈ 26y for 50%); no verdict flipped →
    [validation-methods](research/topics/validation-methods.md)
26. **A** (facts) / **B** ($) · 2026-11-01 · Live vehicles: SPY's 5-y tracking gap is −0.14 vs IVV −0.02 pp/yr (UIT); trade
    IVV/IEFA/GLDM/SGOV live (paper unchanged) for ≈ +11 (B1) / +10 (core) / +5 (growth) bps/yr; EFO/TYD block R7-1 live ≥ $100k →
    [execution_vehicles_2026-11](research/results/execution_vehicles_2026-11.md)
27. **B** · 2026-11-01 · 100/50 return stacks built from SSO (2×) + trend/gold/Treasury overlays do **not** beat SPY
    after measured costs (1993–2015 +0.1–0.5 pp/yr, SPA p 0.30; lose 1970–92); they beat plain SSO leverage at
    equal vol by ≈ 1 pp/yr → [results-stacking](research/topics/results-stacking.md)
28. **B** · 2026-11-01 · A 25% small-cap-value tilt (annual rebalance, ETF-like 0.25% fee and costs) beat the market
    by +1.2 pp/yr over 1926–2015 (t 3.3) but only +0.9 pp after 1993 (t 1.45; ≈ +0.6 after rebalance tax), lost in
    2006–15, flat on DEV; slightly deeper crashes (median bear DD ratio 1.08). International check (1990–2015): positive
    in 4/4 regions, but pooled t 1.96 missed the pre-set 2.0 (FAIL). An equity-leg tilt choice, not proof of
    beating SPY → [strategy-evidence](research/topics/strategy-evidence.md#small-cap-value-tilt-own-deep-history-test-scv-1-2026-11-01)
29. **A** (dividends, auctions) / **B** (fees) / **C** (splits) · 2026-11-02 · Alpaca PAPER pays no dividends or
    regulatory fees, applies no splits or mergers, has no real OPG/CLS auction. Raw paper understates live by ≈ 115
    (SPY) to 300 (core) bps/yr of dividends; fees ≈ 0.3-5 bps/yr, labs ≈ 45; every slot is measured with
    `monitor/paper_adjust.py` → [broker-alpaca-live](research/topics/broker-alpaca-live.md#paper-vs-live-every-difference-and-how-measurement-adjusts-2026-11-02)

## Evidence per paper slot

The 9 paper slots (`config/paper_slots.yml`). None is A-grade on "beats SPY"; each runs as what it is.

| Slot | Strategy | Role | Supporting evidence | Grade |
|---|---|---|---|---|
| slot1 | B1 `spy_voltarget` | main candidate | Drawdown only ≈ 0.85× market across 1926–2015 bears (R8-BEAR, late de-risking); Sharpe ≥ SPY failed holdout #1 → [round8_bear_markets_oos](research/results/round8_bear_markets_oos.md), [results-audit-holdouts](research/topics/results-audit-holdouts.md) | DD **C** / Sharpe **C** |
| slot2 | SB-3 `superbot_growth` (from 2026-12-01; stmom retired) | flagship candidate | SB family PASS on seen data (B / C) → [superbot prereg](research/prereg/superbot_2026-11.md), [beat-spy-levers](research/topics/beat-spy-levers-2026-11.md) | **C** |
| slot3 | A1 `quality_core` | learning (failed bar) | Profitability literature [B]; A1 Sharpe below SPY on DEV → [results-round1](research/topics/results-round1.md), [strategy-evidence](research/topics/strategy-evidence.md) | **C** |
| slot4 | day-trade lab 1 (R2I-2 / R2I-1 overnight, QQQ/SPY) | LAB, learning data | Overnight drift B, 2–3 a.m. part ≈ 0 since 2021; R2I-2 near miss → [results-intraday](research/topics/results-intraday.md), [intraday-literature](research/topics/intraday-literature.md) | **C** |
| slot5 | R7-1 `core_growth` | growth book | PASS on seen data, noise-sized margin; LETF facts A → [results-rounds6-7](research/topics/results-rounds6-7.md), [leverage-costs-taxes](research/topics/leverage-costs-taxes.md) | **C** |
| slot6 | SM-1 `smallmid_composite` | learning (failed IC bar) | Beats IWM C+, SPY C; anomaly decay A → [results-exploration-stocks](research/topics/results-exploration-stocks.md) | **C+ / C** |
| slot7 | day-trade lab 2 (IWM/TLT overnight, SPY after down day) | LAB, learning data | Never backtested (r_spy); asset-class comparison of overnight drift → [intraday-literature](research/topics/intraday-literature.md) | none (LAB) |
| slot8 | R4-1 `core_portfolio` | challenger, G3 shadow test | Drawdown **A** in every tested bear (US ≈ 0.34× market, R8-BEAR); excess Sharpe B−; failed holdout #2 → [results-audit-holdouts](research/topics/results-audit-holdouts.md), [results-round4](research/topics/results-round4.md) | DD **A** / Sharpe **B−** |
| slot9 | buy-and-hold SPY | control | Paper-execution noise baseline (not a claim) | n/a |

Virtual forward tests (no account, `virtual.strategies`): R2-2 `spy_vixtarget` (FAILED, C), R3-2 `b1_trend_blend` (B−, as
the core), `etf_trend_sleeve` (C), R3-1 `spy_carver` (C), R4-1 `core_portfolio`, R7-1 `core_growth`, C2 `b1_gold` (PASS
2005–15, ρ 0.94 with B1; from 2026-11-02), SCV-1 `fwd0_scv_avuv`/`fwd0_scv_ijs` (B), SB-2 `sb2_core_gold` / SB-3 `sb3_superbot` (PASS 2026-11-02, B / C; from 2026-11-02), FWD-LEAN/TURN/MF twins of SB-3/core (from 12-31), FWD-0 fund benchmarks (no grade) →
  also `b1_shy` (B− with SHY as risk-off asset) and `core_tranche` (B, 4-tranche trend sleeve; both from 2026-11-02, [results-research-queue](research/topics/results-research-queue.md)),
[results-rounds2-3](research/topics/results-rounds2-3.md), [results-round4](research/topics/results-round4.md).

## Our backtest results

Full index with every section and verdict: [research/topics/backtest-results.md](research/topics/backtest-results.md).
Trial registry: `research/trials.csv` (N = 637 distinct by `trial_stats()` on 2026-11-02 after SB + the research-queue batch; 297 right after the 2026-11 dedup); holdout looks:
`research/holdout_log.csv` (2 looks used, both FAILED; ✎ 12-29: plus one unlogged pre-lock look, trend rule 2016–26 → results-audit-holdouts).

| Round / file | What | Verdict (grade) |
|---|---|---|
| [results-audit-holdouts](research/topics/results-audit-holdouts.md) | Audit erratum and grades; holdout looks #1 (B1) and #2 (R4-1); key results restated net of T-bills; R4-1 and B1 robustness gates; stress rehearsals 1980–2022 | Both holdout looks ❌; gates ✅; drawdown A |
| [results-round1](research/topics/results-round1.md) | Strategy library A1–C1; validation toolkit (SPA, PBO, haircuts, speed limit, IC); OSAP/French pre-2016 check; E1 LightGBM | Nothing beats SPY after SPA; B1 the only literature-consistent result |
| [results-rounds2-3](research/topics/results-rounds2-3.md) | R2-1 STMOM, R2-2 VIX target; R3-1 `spy_carver`, R3-2 `b1_trend_blend` | R2 ❌ both; R3 ✅ both (C / B−) |
| [results-round4](research/topics/results-round4.md) | C2 `b1_gold`, R4-1 `core_portfolio`, C3 growth-trend, Lazy Prices | C2, R4-1 ✅ on DEV; C3, Lazy Prices ❌ |
| [results-round5](research/topics/results-round5.md) | Levered core (exploration), R5-1 broad trend sleeve | partial / ❌ |
| [results-rounds6-7](research/topics/results-rounds6-7.md) | R6-1 crash-only overlay; R7-1 `core_growth` | R6 ❌; R7 ✅ (C) |
| [results-stacking](research/topics/results-stacking.md) | P7 return stacking STK-T/G/B/MIX via SSO + LEV-0 control | ❌ all four (B); beat LEV-0 at equal vol |
| [results-intraday](research/topics/results-intraday.md) | S3 pre-registered intraday; R2I-1 … R2I-5 | nothing graduates |
| [results-exploration-stocks](research/topics/results-exploration-stocks.md) | SM-1; Freakonomics X1–X3; CEF/merger/macro; 13F/Wikipedia; FR-X4 | all ❌ (SM-1 beats IWM, C+) |
| [results-exploration-edgar](research/topics/results-exploration-edgar.md) | E-13D, E-VETO, E-PEAD8K, E-FRI8K; CL-1 comment letters ([results](research/results/explore_comment_letters.md)) | not promising; CL-1 ❌ |
| [long-history-near-misses](research/results/long-history-near-misses.md) | LH: C3, TM-B, GP near misses on unseen 1927–92 data (21 trials) | C3 ❌, GP ❌; TM-B ✅ (B; investable version ❌ below) |
| [tmb-investable](research/results/tmb-investable.md) | TMB-I: VW momentum decile of the point-in-time top 1000 × vol brake, DEV; tracking gate vs French + 8-config return test (10 trials + 10 reruns) | ❌ (C); tracks `Hi PRIOR` |
| [merger_arb_hold](research/results/merger_arb_hold.md) | X-MA-H: X-MA's cash deals held to close / break, T-bill sleeve, DEV (10 trials) | ❌ (B); merger arb closed |
| [intl_robustness](research/results/intl_robustness_2026-11.md) | INTL-R: B1/core/growth frozen on 12 untested markets vs local B&H (36 trials) | core, growth hold up; B1 mixed (B) |
| [etf-flow-reversal](research/results/etf-flow-reversal.md) | EFR-1 sector-SPDR flow reversal, 2006–22 (12 trials) | ❌ (A) |
| [results-downside-vol](research/topics/results-downside-vol-2026-12.md) | B1 sized by downside vol, DEV + 1993–2015 (9 trials) | ❌ (B) |
| [results-research-queue](research/topics/results-research-queue.md) | Research-queue batch 2026-11-02: core lag/tranches, R3-1 abroad/IWM/1928–60, Halloween, B1+SHY, trend definition, QQQ, GEM, country momentum | 3 ✅ (B/B−), 8 ❌ |

## Open questions

- **Does any book beat SPY out of sample in a calm bull?** Both holdout looks say no; only forward paper (and a new
  pre-registered hypothesis) can change that. Next holdout use would be look #3.
- **R7-1:** is the growth book's +2.2%/yr active return real? Only forward paper can tell (years, not months).
- **Paper vs simulator fills** (GO_LIVE G3): auction fill realism on paper, especially for OPG/CLS and small caps.
- **Unregistered drafts:** `research/prereg/draft_*.md` (newest: 3FPS, 2026-12-27); the research queue
  (`research/QUEUE.md`) is paused until the May 2027 forward exam.
- Carver's *The Art and Science of Trading* (2026): unread.

## Index of topic files

| Topic file | What's in it | Last reviewed | Re-verify by |
|---|---|---|---|
| [independent-review-2026-12](research/topics/independent-review-2026-12.md) | Outside review 2026-12-29: what replicates, years to know, go-live rule odds, paper dividends, 3 new ideas tested (N + 8), don't-redo list | 2026-12-29 | 2027-05-14 |
| [strategy-evidence](research/topics/strategy-evidence.md) | What beats the market (verdict), stock-selection signals, timing/allocation/ML/intraday evidence review, monthly scout 2026-11 (anomaly decay, vol targeting, LLM look-ahead, attention) | 2026-11-01 | 2027-11-01 (scout Alpaca items 2027-01-31) |
| [broker-alpaca-live](research/topics/broker-alpaca-live.md), [execution-postopen-cost](research/topics/execution-postopen-cost-2026-12.md) | Broker choice, Alpaca paper limits (OPG LIMIT probe: 229/238 expired), paper vs live differences + adjustments, API rate limit, order types (OPG/CLS cutoffs, half days, fractional, client ids), paper CLS fills, data plans (+ indicative options feed), PDT rule, live readiness, GitHub key isolation and schedule reliability | 2026-11-02 | 2027-01-31 (order types 2027-04-30) |
| [alpaca-accounts-liquidity](research/topics/alpaca-accounts-liquidity.md) | No cash accounts at Alpaca, account-config fields (multiplier, `no_shorting`, fractional), 2026-10 liquidity snapshot + capacity ceilings (R7-1 ≈ $25k); IRA facts | 2026-11-22 | 2027-01-31 (IRA 2027-02-14; liquidity: each ladder rung) |
| [leverage-costs-taxes](research/topics/leverage-costs-taxes.md) | Taxes, margin rates, cost floors, pre-2016 stock data options; leveraged-ETF table for R7-1; scouts 2026-11-15 (18f-4, Fed FSR, vol/LETF/trend C items), 11-22 (tick size, Kalshi), 12-13 (closures, stock/bond/gold vol control), 12-20 (TAF/CAT/§31 fees, Alpaca 605 costs + API changes, FRED access) | 2026-12-20 | 2027-01-31 (§31 2027-03-31; LETF 2027-02-01; tick 2027-10-15; 18f-4 2027-05-15; tax 2027-10) |
| [tax-aware](research/topics/tax-aware.md), [after-tax](research/topics/after-tax-2026-12.md) | Tax-loss harvesting: wash-sale rule, substantially identical funds, $3k offset, deferral vs step-up, graded literature, our TLH test; after-tax standings of each slot vs SPY (method, turnover, go-live) | 2026-12-22 | 2027-10-31 |
| [practitioner-lessons](research/topics/practitioner-lessons.md) | Book Playbook, how professional quant funds work, Investing 101 deck | 2026-11-01 | 2027-11-01 (Books: after 2026-12-01) |
| [macro-cross-asset-options](research/topics/macro-cross-asset-options.md) | Macro timing, cross-asset signals, option overlays | 2026-11-01 | 2027-04-30 (options); yearly |
| [alt-data-behavioral](research/topics/alt-data-behavioral.md) | Unconventional/alt-data scouting; behavioral and pattern-recognition edges (STMOM, lottery, buybacks) | 2026-11-01 | 2027-11-01 |
| [news-shocks](research/topics/news-shocks.md) | Market/stock reactions to news shocks (wars, pandemics, scandals, squeezes), buy-the-dip evidence, news vs no-news drift, 33-event catalog 1987–2022 (+ holdout illustration), every-big-drop table 1926–2022, NS-1..5 | 2026-11-14 | 2027-11-14 |
| [behavioral-psychology](research/topics/behavioral-psychology.md) | Investor psychology: disposition/overhang, anchoring, attention/salience, mood, sentiment, lottery/herding; post-publication decay; 27-effect table, H1–H4 | 2026-11-14 | 2027-11-14 |
| [gap-analysis-2026-11](research/topics/gap-analysis-2026-11.md) | What might we have missed: coverage map of ~1,006 registry rows, ranked gaps (goal/regret profile, IRA on Alpaca, gate power, real-money execution pilot, data archiving, veto overlay, direct-index TLH, forward-selection log), don't-redo list | 2026-11-14 | 2027-05-14 |
| [freakonomics-edges](research/topics/freakonomics-edges.md) | Incentive and linkage ideas X1–X4; geographic lead-lag | 2026-11-01 | 2027-11-01 (HUD 2027-01-31) |
| [ai-ml-prediction](research/topics/ai-ml-prediction.md) | Frontier AI/ML (LLMs, foundation time-series models); LLM reading of filings/earnings text for FWD-AI-1 | 2026-11-02 | 2027-05-01 |
| [fed-communication](research/topics/fed-communication.md) | Fed communication and stocks, LLM Fedspeak reading, post-FOMC drift; FWD-FED-1 design and Fed feed/URL facts | 2026-11-02 | 2027-05-01 |
| [intraday-literature](research/topics/intraday-literature.md) | Auction fills, overnight drift, flow effects; scouts 11-29, 12-27 (3FPS, 23/5, auction costs, fills) | 2026-12-27 | 2027-01-31 (Alpaca rules); yearly |
| [long-history-data](research/topics/long-history-data.md) | Pre-2016 price sources, proxies, cross-validation | 2026-11-01 | 2027-01-31 |
| [sec-comment-letters](research/topics/sec-comment-letters.md) | SEC comment letters (UPLOAD/CORRESP): literature, release rule, dissemination-day dating, CL-1 test (❌) | 2026-11-02 | 2027-11-01 |
| [sec-edgar-data](research/topics/sec-edgar-data.md) | EDGAR fundamentals and insider data; Lazy Prices text-similarity data; semiannual 10-S proposal (2026-11-22) | 2026-11-22 | 2027-04-30 (10-S 2027-02-28) |
| [survivorship-universe](research/topics/survivorship-universe.md) | Delisted names in Alpaca; historical universe build; research defaults, share counts | 2026-11-18 | 2027-04-30 |
| [sweep_2026-11](research/topics/sweep_2026-11.md) | Whole-internet sweep 2026-11: 18 ideas ranked (grade, OOS evidence, free data, overlap, edge, runnable); short-sale-cost and smart-beta meta-evidence; queued/blocked ideas | 2026-11-03 | 2027-05-03 (LLM items); rest 2027-11-03 |
| [forward-data-archive](research/topics/forward-data-archive.md) | G5 forward archive: free daily snapshots without free history (borrow fees, FINRA short volume, Form 144 index, SPDR ETF shares, Alpaca indicative options IV/greeks), schedule, storage, earliest test dates | 2026-11-18 | 2027-05-18 |
| [etf-flow-reversal](research/topics/etf-flow-reversal.md) | ETF flow reversal (BDR 2021), SSGA share timing/quality, EFR-1 | 2026-11-19 | 2027-05-19 |
| [beat-spy-levers-2026-11](research/topics/beat-spy-levers-2026-11.md) | 2023–26 levers for SB-3/R7-1/core/B1: rebalancing pressure, dynamic trend speed, LETF legs, gold, vol-managed, IRA rebalancing, all-equity intl; FWD-LEAN/FWD-TURN preregs; scout 2026-12-13 #2 (stop-loss, SMA leverage; downside vol tested 12-20 ❌); 12-22 bench screen (FWD-MF) | 2026-12-22 | 2027-05-30 (LETF, trend, gold); 2027-01-31 (§5 items 2–3: read PDFs); 2027-11-30 rest |
| [validation-methods](research/topics/validation-methods.md) | Deflated Sharpe ratio (PSR/DSR); gate power (G3) | 2026-11-18 | none (formulas, own simulation) |
| [backtest-results](research/topics/backtest-results.md) | Index of the eleven `results-*.md` files (see "Our backtest results" above) | 2026-11-01 | none (results) |

Also: `research/audit/` (2026-11 audit reports), `research/reviews/` (weekly reviews),
`research/prereg/` (pre-registrations), `research/archive/` (superseded material, each with a pointer).
Where did an old RESEARCH.md section go? See the section map in [`research/README.md`](research/README.md).

## Pruning rules

- **Update in place.** One topic = one file; one finding = one line here. Change the existing line and the topic
  entry, add a dated ✎ note for corrections; never append a second copy.
- **This file holds summaries only:** no tables of numbers beyond the slot and results tables, no source lists
  (they live in the topic files). A conclusion line is ≤ 3 lines and carries grade, date and link.
- **At 32,000 chars, prune before adding**, in this order: (1) drop "What's new" lines older than a month;
  (2) merge or drop conclusions that no longer drive a decision (the topic file keeps the detail); (3) shorten.
- **Topic files:** keep each ≲ 40,000 chars (gate fails at 60,000). Split by sub-topic or round and add the new
  file to the Index. Bump *Last reviewed* / *Re-verify by* in the header when you re-check.
- **Archive, don't delete.** Superseded entries, stale status lines and replaced first drafts go to
  `research/archive/<name>.md`, starting with a "Superseded on <date> by <link>" line.
- **Weekly scout:** dated entry into the relevant topic file, plus at most one "What's new" line here; refresh
  the conclusions/slot table only when a grade or decision changes.
