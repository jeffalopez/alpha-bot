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

- 2026-10-31: **Paper execution design (Claude, hands-off).** It fills at the opening auction:
  the daily run happens before the open, sizes at the prior close, and sends whole-share **OPG**
  orders plus a fractional `day` leg (Alpaca has no fractional OPG). That matches the backtests'
  "decide at close t, fill at open t+1". Safeguard policy:
  - A bad *symbol* (stale, missing, an unexplained >40% move, not tradable) is **frozen**: left
    untraded, with no renormalization.
  - Feed-level or strategy-level problems **abort** the run: SPY data bad, >20% of target weight
    frozen, invalid weights (non-finite, short, >10% stock / >100% ETF, gross >1), turnover above
    max(25%, 1.5× the strategy's own max), or order-sanity failures. The next run retries
    automatically.
  - A reconciliation mismatch **halts** the run. The same mismatch on 3 distinct days
    re-baselines to the broker, with an alert.
  - A partial or rejected rebalance is **repaired** on up to 3 following days.
  - Invalid weights are rejected rather than clamped, because clamped weights would trade
    something the backtest never saw.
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

- [ ] **Set two GitHub Actions secrets** (repo → Settings → Secrets and variables → Actions):
      `ALPACA_API_KEY` and `ALPACA_SECRET_KEY` (the **paper** keys from `.env`). The paper bot
      (`.github/workflows/paper-trade.yml`) runs once they exist and the branch is pushed. Nothing
      else is needed. Optional repo *variables* (not secrets): `PAPER_STRATEGY` (default
      `buy_and_hold`), `PAPER_PARAMS`, `ALPHA_BOT_KILL_SWITCH` (`halt`/`flatten`).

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

- Research campaign: research, the EDGAR data, and the harness are ✅ merged. **Next: the
  strategy library and testing phase** (shortlists in RESEARCH.md).
- Paper engine ✅ built. It runs `buy_and_hold` SPY until a strategy passes the §6 bar. Then set
  the `PAPER_STRATEGY` variable. Stock-selection strategies that need fundamentals also need a
  live `--fundamentals module:function` provider (wrapping `data/stock_inputs.py`), which isn't
  built yet.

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
- **Allocator (later).** Splits capital across whichever strategies prove themselves.

## 📋 Backlog

- [ ] Cost stress test on every candidate: rerun at 2× and 4× the base slippage (10 and 20 bps); reject anything that only wins at 5 bps.
- [ ] Risk policy items not built yet: sector cap (needs SIC codes from EDGAR) and
      volatility targeting (strategy library).
- [ ] **Reliability suite, rest:** property-based tests (`hypothesis`) for engine, rebalance and
      risk invariants (cash ≥ 0, caps never broken, no leverage), and deterministic replay tests.
      Failure drills and reconciliation are done (`tests/test_execution.py`).
- [ ] **Live fundamentals provider** for the paper engine (`--fundamentals`): latest EDGAR
      signals for the current universe (needs the current-quarter insider data below for
      insider signals). EDGAR cache would join `actions/cache`.
- [ ] **First execute run check:** confirm Alpaca accepts pre-market fractional `day` orders
      (RESEARCH.md → Alpaca order types). If not, switch the workflow to `--order-style opg_whole`.
- [ ] Review the shadow-test tracking error after ~20 paper sessions. It must be small and
      explained before any live proposal (CLAUDE.md §4).
- [ ] **Next: S1 Quality Compounder.** The EDGAR adapter is done (`data/edgar.py`). Next are the screen and the backtest on a point-in-time universe.
- [ ] Insider data for the *current* quarter (the bulk sets lag a quarter): daily EDGAR index plus Form 4 XML, needed before paper-trading any insider signal.
- [ ] Universe survivorship: find a source of pre-2018 delisted small/mid-cap tickers (e.g. EDGAR
      CIK→ticker history) to close the gap documented in RESEARCH.md → Alpaca historical universe data.

## 🐛 Known Bugs

- (none)

## ✅ Done

- 2026-10-31: **Paper execution engine.** It has seven parts:
  - `AlpacaBroker`: paper-only, raw-data, retries, idempotent submits;
  - `plan_rebalance`: band, $25 minimum, 1% cash buffer, fractional/whole shares, OPG + day
    legs, no shorts or leverage;
  - safeguards: data integrity, pre-trade validation, turnover sanity, order sanity,
    reconciliation with automatic retry and re-baseline, deterministic client ids;
  - the shadow test: fill slippage vs the open, and simulator equity with tracking error;
  - a daily `LiveEngine` with CLI (dry-run default, clock/calendar window, rebalance-day logic,
    bootstrap/repair, kill switch, capital cap, markdown + JSON reports);
  - a lightweight live data path (cold top-500 universe build ~60 s, warm ~10 s);
  - the `paper-trade` GitHub workflow (reports on the `paper-reports` branch, ~2 min/run).

  There are 40 offline tests with a `FakeBroker`, including failure drills. A real paper dry run
  of `buy_and_hold` (Sat 2026-10-31) planned 131 SPY market-on-open shares for 2026-11-02. A
  `momentum_12_1` dry run on the live top-500 universe planned 99 orders, with all safeguards
  green. No orders were placed, because it was a weekend and outside the OPG window.
- 2026-10-31: Intraday branch merged. Corrected its trial count from N = 31 to 22 in RESEARCH.md; no verdict changed.
- 2026-10-31: **S3 intraday built and tested; nothing passes.** I built minute SIP data (DEV only, calendar sessions, DST and
  half-days), an intraday backtester (fills at the next bar open, 2 bps/side + 1 bp MOC, no leverage, flat overnight), and the
  Gao and noise-area strategies with offline look-ahead tests (mutation-checked). I ran 6 pre-registered trials (I1/I1b/I2/I2b/
  I3/I3b), stress tests at 4 and 6 bps, and QQQ robustness, for 19 registry rows. Best: noise-area long-only, Sharpe 0.20 vs
  SPY's 0.71, PSR 0.70, DSR 0.00 (N = 31), negative at 4 bps. Gao loses in every year. **Decision: intraday stays
  research-only.** No paper deployment and no SIP plan purchase. Any future version would be long-only. Details are in
  RESEARCH.md → Our backtest results → Intraday.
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
