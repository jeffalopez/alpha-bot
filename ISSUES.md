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
  it only if it passes.** *Round 2 (2026-10-31): the auction-only overnight, month-end, and
  turn-of-month trials, plus a CLS-exit cost re-test, also fail at the §6 floor. Nothing
  graduates (RESEARCH.md → Intraday round 2).* *Status 2026-10-31: engine built; the Gao and noise-area trials all
  failed after costs (RESEARCH.md). Not deployed. A new hypothesis would need a new
  pre-registration.* Minute-bar engine with realistic intraday costs (≥2 bps per
  side plus close-auction slippage). Test the best-evidenced candidates on 2016–2022
  1-minute SIP bars (free): Gao et al. last-half-hour SPY momentum, the Zarattini
  noise-area filter, and any new candidates as research finds them. Same §6 bar (DSR,
  cost stress). A strategy that passes gets its own capital slice under the allocator.
  Live multi-stock intraday would need the $99/month SIP plan: ask Jeff only if a
  strategy passes.
- **Allocator (later).** Splits capital across whichever strategies prove themselves.

## 📋 Backlog

- [ ] **Execution vehicle:** trade VOO (or IVV) for the "SPY" sleeve while keeping SPY as the benchmark (+6–7 bps/yr), with cash in SGOV/BIL. The B1 holdout is still evaluated on SPY as pre-registered.
- [ ] **Tax-aware backtesting** (`tax/` module: lot ledger, after-tax IRR vs SPY). Measure B1's tax drag. Build only if the account will be taxable.
- [ ] **Pro process upgrades** (RESEARCH.md → professional quant funds):
      - `research/prereg/<id>.md` required before any trial, enforced by `log_trial`;
      - a plateau test (±25% neighbors);
      - CSCV/PBO and a Harvey-Liu haircut;
      - marginal-contribution admission for new sleeves;
      - `research/deployments.csv` (sha, frozen params, kill rules);
      - `monitor/` with HALT-SAFE, DEGRADE, and LOG tiers, a heartbeat, and PSI/KS input
        drift;
      - a portfolio-level allocator (fixed risk budgets blended with Ledoit-Wolf inverse
        volatility, quarterly rebalance).
- [ ] Candidate diversifying sleeve: multi-asset trend (GTAA-5), tested on DEV *and* pre-2016.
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

- (none)

## ✅ Done

- 2026-10-31: **Intraday round 2 (exploration track): auction-only and low-turnover ideas; nothing graduates.**
  - **Research:** Phase A literature review in RESEARCH.md → Intraday round 2. Rejected
    without spending a trial: cross-sectional end-of-day reversal (3.4 bp/day in large caps),
    pre-FOMC drift (gone after 2015), gap fades, LETF/gamma flows, and ORB.
  - **Pre-registration:** `research/prereg/round2_intraday.md`, committed before any code or
    result.
  - **Built:**
    - `run_auction`, an OPG/CLS auction-fill simulator that can hold overnight;
    - closing-auction MOC exits for `run_intraday`;
    - 4 auction strategies and `scripts/intraday_round2.py`;
    - 13 new offline tests (look-ahead, hand-computed costs, flat at the end).
  - **Ran 5 trials** (8 base rows, `kind="exploration"`) plus 16 cost-stress rows: 24
    registry rows, N = 59.
  - **Nothing graduates.** Every trial fails the pass bars at the §6 floor of 5 bp per round
    trip:
    - **R2I-1 overnight hold:** Sharpe −0.30 on SPY.
    - **R2I-2 overnight after a late sell-off:** doubles the overnight edge to +7 bp (SPY) and
      +9.5 bp (QQQ) gross, but reaches only 0.27 / 0.46 vs SPY's 0.68.
    - **R2I-3 month-end rebalancing:** 0.22. **R2I-4 turn of month:** 0.33.
    - **R2I-5 noise-area with a CLS exit:** 0.15 on SPY, 0.58 on QQQ (QQQ PSR 0.94).
    - DSR is 0.00 for all.
  - **Decision: S3 stays research-only.** QQQ R2I-2 and R2I-5 beat SPY's Sharpe only at the
    1 bp auction base cost, so they'd be revisited only with *measured* auction costs.
    Alpaca paper can't provide that, because it fills OPG/CLS like market orders.
  - **Side effect, fixed:** the first run's daily loader asked for 2016-01-01, which missed
    the manifest's 2016-01-04 start. BulkBars then rewrote the shared
    `~/alpha-bot/data/cache/bulk_all/{SPY,QQQ}.pkl` with DEV-only copies (they had run to
    2026-10).
    - The loader now asks from 2016-01-04.
    - BulkBars re-downloads automatically when a later range is requested, so nothing is
      lost. I deliberately did not re-download 2023+ myself.
    - IEF's file had already been rewritten DEV-only by another process at 17:32.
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
