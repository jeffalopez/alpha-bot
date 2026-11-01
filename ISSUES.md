# Issues & Goals

> The pre-push hook requires this file to be updated on **every** push. Move items between
> sections as they change state, and log completed work under *Done*.

## 🎯 Goals

1. **North star:** beat buy-and-hold SPY on a risk-adjusted (Sharpe), after-cost basis
   over a full paper-trading period.
2. Build a trustworthy backtester first. Bad backtests are how most bots "win" on paper
   and then lose money.
3. Never risk real money before a strategy passes backtest *and* paper trading.

## 📌 Decisions made

- 2026-10-31: **Two research tracks** (Jeff wants continuous improvement, including
  offbeat ideas):
  - **Exploration:** cheap and unconventional tests, labeled exploratory, never
    deployable directly.
  - **Confirmation:** pre-registered in `research/prereg/`, must pass DEV + pre-2016 +
    holdout + paper incubation before getting capital.

  Round 2 confirmation candidates: R2-1 STMOM and R2-2 VIX-target.
- 2026-10-31: **Round-1 candidate: B1 `spy_voltarget`** (SPY at w = min(1, 16%/σ̂₂₀d), the
  rest in BIL, 0.10 band), chosen on DEV evidence only. Its DEV Sharpe was 0.80 vs SPY's
  0.72, max drawdown −20% vs −34%, about 2 points a year less CAGR, and it survives 20 bps.
  The stock sleeves (A1–A3, C1) didn't beat SPY and were rejected for round 1. **The
  holdout is deferred** until (1) the reliability suite finishes, so engine bugs can't
  invalidate the one-shot test, and (2) B1 has been checked on pre-2016 history
  (2000–02 and 2008), logged as `robustness_predev`. The decision rule is set *now*:
  B1 passes the holdout if its Sharpe ≥ SPY's and its max drawdown is smaller, at
  10 bps. Otherwise round 1 fails and nothing is deployed beyond paper.
  **Pre-2016 gate, set before running (2026-10-31):** over PRE_DEV (1993–2015, cash in
  `longhist` CASH), B1 passes if its Sharpe > SPY buy-and-hold's **and** its max drawdown
  is smaller, at 5 bps, and both still hold at 10 bps. If B1 fails this gate, the holdout
  isn't run.
  **Result: ✅ PASSED** (Sharpe 0.63 vs 0.55, max DD −45% vs −55%; holds at 10 bps). Remaining
  gate: the reliability suite.
- 2026-10-31: **Hosting: GitHub Actions** (Jeff). The paper bot runs daily before the
  open on a schedule. Alpaca *paper* keys go in encrypted repo secrets, which Jeff sets
  with one command once the workflow is ready. Daily reports go to the `paper-reports`
  branch.
- 2026-10-31: **Final DEV candidate = B1 `spy_voltarget` alone, 100% of capital** (SPY at
  w = min(1, 16%/σ̂₂₀), rest in BIL, traded only when |Δw| > 0.10). Reasoning, from DEV evidence only
  (RESEARCH.md → Our backtest results):
  - It is the only one of the 6 pre-registered trials with a Sharpe above SPY's (0.80 vs 0.72)
    that survives 20 bps (0.76). It halves the drawdown (−20% vs −34%), and its DSR is 0.949 at
    N = 16.
  - The quality composites (A1–A3) had a lower Sharpe than SPY and negative alpha, and the
    extra signals added nothing.
  - C1 (vol-scaled A) was worse than both.
  - Blending A with B1 would be a new, untested trial, and DEV gives no reason to expect A to
    add value. A blend would have to be pre-registered and counted.
  - σ_target 16% was fixed before any run.
  - Caveat: the excess-over-SPY PSR is only 0.17, so "beats SPY" isn't established. B1 trades
    some CAGR (−2 pts/yr) for lower risk.
- 2026-10-31: **Hands-off operation.** Jeff delegates all strategy, risk, and technical
  decisions to Claude, with no human monitoring. The **daily loss limit and the
  drawdown check-ins are removed.** Safety comes from code correctness plus automated
  *bug* safeguards: input validation, data-integrity checks, broker reconciliation with
  automatic retry, order sanity checks, and a paper-vs-simulator shadow test. Jeff's
  only decisions: real money (go-live and amount) and spending money. **Go-live happens
  only when Jeff and Claude both agree the code is solid**, after the reliability suite
  and the paper shadow test pass. CLAUDE.md §3–4
  were updated at his direction.
- 2026-10-31: **Risk policy: medium posture.** No leverage, no shorts, at most 10% per
  stock (broad ETFs exempt), at most 30% per sector (once sector data exists), and
  portfolio volatility at or below SPY's via automated volatility targeting. *(The daily
  loss limit and drawdown check-ins were superseded by the hands-off decision above.)*
- 2026-10-31: **Research campaign launched**, with the guardrails in CLAUDE.md §6:
  development 2016–2022, holdout 2023–today locked for one final test, point-in-time data
  only, every trial counted.
- 2026-10-31: **Python** for the language.
- 2026-10-31: **Alpaca** as the broker (see RESEARCH.md → Broker choice). Jeff asked for
  online research to confirm. Alpaca is the best fit for paper-first Python; IBKR is the
  upgrade path for wider markets.
- 2026-10-31: **Claude chooses the strategies.** Jeff is new to investing and defers to
  Claude, but wants the most capable, best-informed bot possible. Roni's "Investing 101"
  deck is the reference for the long-term strategy (summarized in RESEARCH.md).
- 2026-10-31: **All trading styles.** The bot is a multi-strategy platform covering
  intraday, swing, and long-term, all on one engine. Each strategy still gets vetted on
  its own (backtest → paper → live).
- 2026-10-31: **Paper trading only to start.** Jeff wants to vet the bot before any real
  money. Live mode stays off until he explicitly approves it here.

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **Optional spend:** E3, a forward-only Claude filing reader (about $8–10/month, $25 hard cap). It logs only, with no trading for 12–24 months.
- [ ] **Later, after paper trading proves out:** first live test size (recommended: a small
      amount that would be fine to lose, cash only, no margin), and account type (taxable vs
      IRA). Account type decides whether tax-loss harvesting is worth building. Margin
      stays off unless the holdout shows a clear net benefit and Jeff opts in.
- [ ] **Optional machine-wide clone hook:** a global git template that enables hooks on any
      plain `git clone` of a jeffalopez repo, even outside Claude Code. Needs Jeff to run
      it, since it changes global git config.
- [ ] **Optional, later: LLM analysis of 10-K filings and earnings calls** (Claude API,
      a paid usage cost). Needed for steps 1–2 of Roni's method. Decide before strategy S1 v2.
- [ ] **Market data budget (not urgent).** Alpaca's free data is enough for daily-bar
      strategies. Intraday strategies would need the $99/month plan or another vendor
      (see RESEARCH.md). *2026-10-31: no intraday strategy passed DEV, so there's no
      need to buy it now.*
- [ ] **Risk tolerance & eventual live capital** (e.g. "max $X, stop if down Y%").

## 🔨 In Progress

- Research campaign: research, the EDGAR data, the harness, and intraday (all failed) are ✅ merged.
  **Running:** strategy library (6 pre-registered trials), the paper-trading engine with the
  GitHub Actions workflow, and the reliability suite (property-based tests).
- Research campaign: research, the EDGAR data, the harness, and the first strategy library (6
  pre-registered trials) are ✅ done. **Next: the holdout run on the final candidate, B1
  `spy_voltarget`** (not run yet, see Decisions), then the reliability suite and paper loop.

## 🗺️ Strategy roadmap (each one goes backtest → paper → live, with Jeff's sign-off at each stage)

- **S1 "Quality Compounder" (long-term, monthly rebalance).** Based on Roni's deck plus
  the evidence. Universe: liquid US stocks. Rank by gross profitability, revenue and
  income growth, and low debt-to-assets. Boost the score on clustered insider buying.
  Buy only names trading above their 200-day average. Scale into positions and cap each
  one with the RiskManager.
- **S2 "Trend Rider" (swing, daily bars).** Time-series momentum and moving-average trend
  following across stocks and ETFs. Fully free data.
- **S3 "Intraday" (day trading). Jeff wants full capability: build it, test it, and deploy
  it only if it passes.** *Status 2026-10-31: engine built; the Gao and noise-area trials all
  failed after costs (RESEARCH.md). Not deployed. A new hypothesis would need a new
  pre-registration.* Minute-bar engine with realistic intraday costs (≥2 bps per
  side plus close-auction slippage). Test the best-evidenced candidates on 2016–2022
  1-minute SIP bars (free): Gao et al. last-half-hour SPY momentum, the Zarattini
  noise-area filter, and any new candidates as research finds them. Same §6 bar (DSR,
  cost stress). A strategy that passes gets its own capital slice under the allocator.
  Live multi-stock intraday would need the $99/month SIP plan: ask Jeff only if a
  strategy passes.
- **Allocator: ✅ built** (`portfolio/allocator.py`, 2026-10-31). It splits capital across whichever strategies prove themselves. With B1 alone it's a pass-through until a second sleeve is admitted.

## 📋 Backlog

- [ ] **Exploration: EDGAR event harness** plus the 8 unconventional ideas (RESEARCH.md → Unconventional). Start with the red-flag veto overlay and activist 13D drift.
- [ ] Exploration E1 (LightGBM ranker vs composite, 1 trial) and E2 (ChronoBERT Lazy Prices 2.0). Specs are in RESEARCH.md → Frontier AI/ML.
- [ ] **Execution vehicle:** trade VOO (or IVV) for the "SPY" sleeve while keeping SPY as the benchmark (+6–7 bps/yr), with cash in SGOV/BIL. The B1 holdout is still evaluated on SPY as pre-registered.
- [ ] **Tax-aware backtesting** (`tax/` module: lot ledger, after-tax IRR vs SPY). Measure B1's tax drag. Build only if the account will be taxable.
- [ ] **Pro process upgrades** (RESEARCH.md → professional quant funds):
      - `research/prereg/<id>.md` required before any trial, enforced by `log_trial`;
      - a plateau test (±25% neighbors);
      - CSCV/PBO and a Harvey-Liu haircut;
      - marginal-contribution admission for new sleeves;
      - ~~`research/deployments.csv` (sha, frozen params, kill rules)~~ ✅ 2026-10-31;
      - `monitor/` with HALT-SAFE, DEGRADE, and LOG tiers, a heartbeat, and PSI/KS input
        drift;
      - ~~a portfolio-level allocator (fixed risk budgets blended with Ledoit-Wolf inverse
        volatility, quarterly rebalance)~~ ✅ 2026-10-31 (`portfolio/allocator.py`).
- [ ] Candidate diversifying sleeve: multi-asset trend (GTAA-5), tested on DEV *and* pre-2016.
- [ ] **Execution: no plain market-on-open orders.** The stress rehearsal showed that a −20% flash crash at the open
      on a B1 fill day costs 2–3% of equity (it sells the traded slice at the crashed price). The paper/live
      execution layer should use limit orders collared to the prior close (or MOC). It should DEGRADE (skip and
      retry) when the open is more than a set % from the prior close. Add a stress test for it.
- [ ] Record B1's deployment row (kill rules from `reports/stress/spy_voltarget.md` p99 bands, BIL/SGOV cash)
      in `research/deployments.csv` when B1 goes to paper. Re-run `scripts/stress_rehearsal.py` with the
      deployed cash symbol first.
- [ ] Stress bootstrap sensitivity: 63- and 126-session blocks, or a stationary bootstrap. 21-session blocks
      understate multi-year bears (real 2000–02 B1 −44.9% is past the 5-year p99 of −43%).
- [ ] Cost stress test on every candidate: rerun at 2× and 4× the base slippage (10 and 20 bps); reject anything that only wins at 5 bps.
- [ ] Risk policy items not built yet: sector cap (SIC codes are now fetched in
      `data/stock_inputs.py`; today's SIC, not point-in-time).
- [ ] Stock-selection follow-ups (each one a new, counted trial): SUE keyed to the 8-K Item 2.02
      date; GP coverage is only ~57% of the universe (many firms don't tag COGS/GrossProfit);
      share-class duplicates (GOOG/GOOGL, FOX/FOXA, UA/UAA, LBTYA/K) can both be held.
- [ ] **Pro-level reliability suite**, required before paper trading runs unattended:
      property-based tests (`hypothesis`) for engine and risk invariants (cash ≥ 0, caps
      never broken, no leverage), deterministic replay tests, failure drills (API down,
      partial fills, missing or stale data), and broker reconciliation.
- [ ] **Paper shadow test:** a daily job compares paper fills and equity with the
      simulator's prediction for the same days, then reports tracking error.
- [ ] Insider data for the *current* quarter (the bulk sets lag a quarter): daily EDGAR index plus Form 4 XML, needed before paper-trading any insider signal.
- [ ] Universe survivorship: find a source of pre-2018 delisted small/mid-cap tickers (e.g. EDGAR
      CIK→ticker history) to close the gap documented in RESEARCH.md → Alpaca historical universe data.
- [ ] Paper-trading loop against the broker's paper account.
- [ ] Risk manager: caps, daily loss limit, kill switch.

## 🐛 Known Bugs

- [ ] **Alpaca's adjusted BIL bars are wrong:** BIL's 1-for-2 reverse split on 2017-11-30 isn't
      applied, which creates a fake **+100% day**. Found by the long-history cross-check
      (RESEARCH.md → Long price history). Any DEV strategy that parks cash in Alpaca BIL (GTAA,
      dual momentum) is badly inflated. Fix: repair the split in the Alpaca loader (the
      `reconcile_adjusted` approach), or use `longhist` `CASH`/BIL for cash.
      **Partly handled:** `data/stock_inputs.repair_unadjusted_splits()` already repairs it for the
      strategy library (B1/B2/C1 were rerun, with identical results). Still to do: move the repair
      into the Alpaca loader itself, so every user gets clean BIL.
- [ ] **Alpaca's adjusted SPY misses two dividends** (ex 2016-03-18 and 2018-06-15, ~0.5% each),
      so the DEV SPY benchmark is understated by ~15 bp/yr. Also, Alpaca's daily closes differ
      from the official close on volatile days (e.g. SPY 2020-03-12: 255.24 vs 248.11). This is
      noise, not bias. Low priority: note it when an edge vs SPY is under ~0.2%/yr.

## ✅ Done

- 2026-10-31: **Portfolio allocator + crash rehearsals.**
  - `portfolio/allocator.py`: fixed risk budgets, Ledoit-Wolf inverse-vol, or a 50/50 blend; quarterly with a
    5% band; optional vol overlay; RiskManager caps applied after aggregating across sleeves; no expected returns.
    `PortfolioStrategy` runs a combined portfolio through the engine.
  - `backtest/stress.py`: historical episodes 1987–2022, synthetic shocks, and block-bootstrap DD/underwater
    bands. `research/deployments.csv` (header) + `portfolio/deployments.py`. 23 tests.
  - **B1 vs SPY, 1980–2022** (not trials, nothing logged): Sharpe 0.72 vs 0.64, max DD −44.9% vs −55.2%. 2008:
    −34.5% vs −54.8%. COVID: −19.1% vs −33.4%. 1987: −25.6% vs −32.9%. 2000–02: −43% vs −47%, recovering
    *later* than SPY. Gaps hit B1 fully. Monte Carlo p99 max DD: −19% per quarter, −29.5% per year, −40% per
    3 years. Tables are in RESEARCH.md → Stress rehearsals and `reports/stress/`.
  - **Decision (Claude):** B1's kill rules use these p99 bands at quarterly review only (draft in
    `portfolio/deployments.py`). They get recorded when B1 goes to paper.

- 2026-10-31: Alpaca paper keys stored as encrypted GitHub Actions secrets (`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`).
- 2026-10-31: Doc gate now treats `research/` records as docs (Jeff approved).
- 2026-10-31: **Long pre-2016 history for ETF robustness.** Added `data/longhist.py` (Yahoo chart API + FRED DTB3,
  free and keyless; Stooq is now CAPTCHA-gated and Tiingo needs a key). It computes its own total-return adjustment,
  which matches Yahoo's adjclose to 0.0 bp, repairs misdated distributions, adds a T-bill `CASH` index and optional
  mutual-fund proxies back to 1980, and refuses holdout dates. Also added `backtest/periods.py` (`PRE_DEV` 1993–2015
  and `run_predev`, logged as `robustness_predev`), `scripts/longhist_checks.py`, and offline tests. Cross-checked
  against Alpaca on DEV: 10 of 13 ETFs agree within ±6 bp/yr. SPY is +15 bp (Alpaca misses dividends), DBC is −21 bp,
  and BIL is broken in Alpaca (see Known Bugs). There were 3 sanity trials on PRE_DEV. Faber 10-month SMA: 10.1% CAGR,
  Sharpe 0.81, −20% DD, vs SPY's 8.9%, 0.54, −55%. `trend_sma` 200d: 6.8%, 0.59, −29%. Details are in RESEARCH.md.
  **Decision:** PRE_DEV is a run-once robustness check per finished DEV candidate, never a tuning set.

- 2026-10-31: Intraday branch merged. Corrected its trial count from N = 31 to 22 in RESEARCH.md; no verdict changed.
- 2026-10-31: **S3 intraday built and tested; nothing passes.** I built minute SIP data (DEV only, calendar sessions, DST and
  half-days), an intraday backtester (fills at the next bar open, 2 bps/side + 1 bp MOC, no leverage, flat overnight), and the
  Gao and noise-area strategies with offline look-ahead tests (mutation-checked). I ran 6 pre-registered trials (I1/I1b/I2/I2b/
  I3/I3b), stress tests at 4 and 6 bps, and QQQ robustness, for 19 registry rows. Best: noise-area long-only, Sharpe 0.20 vs
  SPY's 0.71, PSR 0.70, DSR 0.00 (N = 31), negative at 4 bps. Gao loses in every year. **Decision: intraday stays
  research-only.** No paper deployment and no SIP plan purchase. Any future version would be long-only. Details are in
  RESEARCH.md → Our backtest results → Intraday.
- 2026-10-31: **Strategy library + 6 pre-registered DEV trials.** It has these parts:
  - `strategies/library.py` (A1–A3 quality composites with a 50/100 buffer, B1–B2 SPY
    vol-target/trend sleeves, C1 vol-scaled A);
  - `data/stock_inputs.py` (point-in-time EDGAR signal panels, CIK resolution via Form 4 issuer
    CIKs, SIC, split-adjusted issuance, SUE, insider buyers);
  - `backtest/delisting.py` (−30% bankruptcy haircut);
  - runner scripts and 23 new tests (look-ahead checks for all six strategies, buffer,
    haircut, vol target).

  Bugs fixed: the GOOGL-type split timing in issuance, XBRL share-unit errors, and BIL's
  unadjusted 2017 reverse split. Results, DSRs, and stress tests are in RESEARCH.md. None
  beats SPY with confidence; B1 is the candidate. Registry now has 16 rows. Holdout not touched.
- 2026-10-31: `data/edgar.py` built: point-in-time SEC fundamentals (by filing date, 1-day lag, TTM/YoY, monthly
  panel) and Form 4 insider trades 2015+ from the bulk data sets (P/S, roles, 10b5-1 and routine flags, cluster-buy
  signal). Offline tests include a no-look-ahead proof. Sanity-run on 10 large caps. Found that the XOM ticker moved to
  a new CIK in 2026 (handled), and that Alpaca has bars for delisted stocks but an incomplete asset list
  (RESEARCH.md → Survivorship).
- 2026-10-31: Fix: agent worktree links committed by mistake were removed, and `.claude/worktrees/` is now gitignored.
- 2026-10-31: **Research harness.** It has five parts:
  - a fast vector engine that matches the bar-by-bar engine exactly on real SPY and 6-ETF data;
  - a `SignalStrategy` interface with `scores_to_weights` and a look-ahead checker;
  - a bulk Alpaca downloader and a survivorship-aware, monthly top-500 liquid universe;
  - DEV-only tooling (hard clip, walk-forward, sweeps, trial registry `research/trials.csv`, PSR/DSR);
  - a flag-gated, logged holdout runner.

  Smoke test results (12-1 momentum) are in RESEARCH.md → Our backtest results.
- 2026-10-31: Backtester built and run on real 2016–2026 data (results in RESEARCH.md → Our backtest results). 14 tests passing.
- 2026-10-31: Alpaca paper keys installed. Connection verified (PA33TQDMN, active, $100k).
- 2026-10-31: Researched strategy evidence, Roni's deck, SEC EDGAR, and Alpaca paper limits (RESEARCH.md).
  Added `scripts/check_connection.py`.
- 2026-10-31: Python skeleton: config (paper default, live double-gated), core types, Strategy/DataSource/Broker
  interfaces, RiskManager, 8 passing tests, ruff clean.
- 2026-10-31: RESEARCH.md created and seeded with broker, market data, and PDT research.
- 2026-10-31: Hooks auto-enable in fresh clones opened with Claude Code (SessionStart hook).
- 2026-10-31: Repo created (private), with README, CLAUDE.md, ARCHITECTURE.md, ISSUES.md,
  and a pre-push doc gate.
