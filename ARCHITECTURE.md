# Architecture

> Keep this file current. The pre-push hook requires it to be updated whenever anything
> other than the four docs changes. Describe what **exists**. Mark planned pieces 🔲 and
> built pieces ✅.

## Overview

The bot is a pipeline. Each stage is a separate module behind a small interface, so the
same strategy code runs unchanged in backtest, paper, and live modes.

```
 market data ──► features/signals ──► strategy ──► risk manager ──► execution ──► broker
      ▲                                                                             │
      └────────────────────── portfolio state / fills ◄─────────────────────────────┘
                                         │
                                         ▼
                             logging, metrics, reports (vs SPY)
```

## Modules

| Module | Status | Responsibility |
|---|---|---|
| `core/types.py` | ✅ | Shared types: `Timeframe` (1Min–1Week), `Account` (+ `last_equity`), `Position`, `OrderRequest` (+ `time_in_force` "day"/"opg", `client_order_id`), `TargetWeights` |
| `data/base.py` | ✅ | `DataSource` protocol: `get_bars(symbols, timeframe, start, end)` |
| `data/alpaca.py` | ✅ | `AlpacaDataSource`: SIP bars (free once >15 min old), fully adjusted for splits and dividends, pickle cache in `data/cache/` (gitignored) |
| `data/edgar.py` | ✅ | **Point-in-time** SEC EDGAR data (free). Ticker↔CIK map; XBRL `companyfacts` → tidy facts keyed by `filed` date; `fundamentals_as_of(tickers, date)` (latest values filed ≤ date − `lag_days`, default 1; TTM = FY + YTD − prior YTD, YoY, gross profitability, debt/assets); `fundamentals_panel(tickers, dates)` (date × ticker, one snapshot per filing). Form 4 open-market P/S trades from SEC's quarterly Insider Transactions Data Sets (2015+): roles, CEO/CFO, 10b5-1 flag, "routine" flag; `insider_purchases()`, `insider_buy_signal()` (distinct buyers in 90d, cluster ≥2 in 30d). Cache in `data/cache/edgar/` |
| `data/bulk.py` | ✅ | `BulkBars`: batched multi-symbol daily-bar download (100 symbols/request, 10k-bar pages, ≤180 req/min, retries, drops invalid symbols), per-symbol pickle cache + manifest in `~/alpha-bot/data/cache/bulk_<adjustment>/`. `split_segments()` drops Alpaca's zero-volume filler bars and splits reused tickers into separate instruments |
| `data/live.py` | ✅ | `LiveDataSource` protocol + `AlpacaLiveData`: the lightweight live data path. Recent bars only (fresh every run, inclusive of decision date t). The live top-N universe uses the research rule (`build_membership`) on *today's* active Alpaca common stocks, computed once per month-end and cached as JSON in `data/cache/live/`. Corporate-action lookup for suspicious moves |
| `data/minute.py` | ✅ | `MinuteBars`: 1-minute SIP bars (`adjustment=all`), **DEV only** (raises `HoldoutViolation` past 2022-12-31), monthly pickles in `~/alpha-bot/data/cache/minute/` (gitignored). Regular session from Alpaca's trading calendar (`/v2/calendar`, cached): bars with `open ≤ t < close` in New York time, so DST and half-days (210 bars) come from timestamps, not a bar count; the bar stamped at the close (auction + after-hours) is dropped. `session_grid()` puts each session on a full minute grid (gaps forward-filled, volume 0). `load_minute_bars(symbol)` |
| `data/universe.py` | ✅ | Survivorship-aware universe: on each month-end, top N US common stocks by trailing 60-session median **raw** dollar volume, raw close > $5, using data ≤ that date. Candidates = active + inactive Alpaca assets + corporate-action symbols + `KNOWN_DELISTED` (ETFs/ADRs/preferreds rejected by current asset record). `reconcile_adjusted()` repairs Alpaca's misapplied spin-off/reverse-split adjustments against raw bars, and splits ticker transfers into separate instruments. `build_universe()` / `load_universe()` return `UniverseData` (adjusted `Panels` with a daily `universe` mask and SPY benchmark), cached as `universe_top{N}_{end}.pkl` |
| `strategies/base.py` | ✅ | `Strategy` ABC (`timeframe`, `symbols`, `target_weights()`) and an `@register` name registry |
| `strategies/builtin.py` | ✅ | `buy_and_hold` (benchmark) and `trend_sma` (S2 starter: hold while above the N-day average, else cash) |
| `strategies/signal.py` | ✅ | `SignalStrategy` ABC for the vector engine (`weights(data: Panels, fundamentals) → dates × symbols`), `@register_signal` registry, `scores_to_weights()` (top-N / top-quantile; equal, score, or inverse-vol weights; weight cap; eligibility mask; market trend filter), `market_trend_filter()`, `trailing_volatility()`, and `check_no_lookahead()` (recomputes on truncated data; every new strategy should test with it) |
| `strategies/smoke.py` | ✅ | `momentum_12_1`: trivial 12-1 momentum top-N, monthly. Pipeline smoke test only, not a candidate |
| `strategies/` (S1 quality, etc.) | 🔲 | See the ISSUES.md roadmap |
| `risk/manager.py` | ✅ | `RiskManager`: per-symbol cap, gross exposure cap, no shorts by default, drops invalid weights, `kill()` goes flat. No loss-based pauses (hands-off design) |
| `execution/base.py` | ✅ | `Broker` protocol (account, positions, submit order) and `ExecutionBroker` (+ orders by client id, open/all orders, cancel, clock, calendar, asset tradable/fractionable); `OrderInfo`, `ClockInfo`, `SessionInfo`, `AssetInfo`, `BrokerError`, `DuplicateClientOrderId` |
| `execution/alpaca_broker.py` | ✅ | `AlpacaBroker`: **paper only** (constructor refuses live mode). Every call uses `raw_data=True` (avoids the alpaca-py 0.44 `TXSE` enum crash). Transient errors (network, 429, 5xx) are retried with backoff, then raised as `BrokerError`. Submission is idempotent: after an error the client id is looked up, and a duplicate-id rejection resolves to the existing order. Buying power = non-marginable (no leverage) |
| `execution/rebalance.py` | ✅ | Pure `plan_rebalance(targets, positions, prices, equity, cash)` → orders: 1% cash buffer, drift band (full exits always), $25 min notional, fractional (1e-6) vs whole-share rounding toward zero, whole-share **OPG** leg + fractional **day** leg (Alpaca has no fractional OPG), never short, buys capped at cash + sells, sells first |
| `execution/safeguards.py` | ✅ | Bug safeguards, each returning `Check(action=freeze/abort/halt)`: data integrity (stale, missing, implausible >40% moves vs corporate actions, frozen-weight cap), pre-trade validation (finite, no shorts, 10% stock / 100% ETF cap, gross ≤ 1), turnover limit (vs the strategy's own history), order sanity, position reconciliation (split-aware, re-baseline after 3 identical mismatch days), deterministic `client_order_id` |
| `execution/shadow.py` | ✅ | Shadow test: fill slippage vs the official open (bps, signed); `simulate_equity` replays the engine's decision log with backtest rules (fill at open + 5 bps); `tracking()` (cumulative gap, annualized TE) |
| `execution/state.py` | ✅ | Per-strategy JSON state (baseline, pending intents, last target, decision log, equity log, shadow fills, mismatch counter, alerts), written atomically |
| `execution/report.py` | ✅ | Daily report `reports/paper/YYYY-MM-DD.{md,json}` (`.dry-run.*` for dry runs) |
| `execution/live.py` | ✅ | `LiveEngine` + CLI `python -m alpha_bot.execution.live --strategy NAME [--params JSON] [--execute]`. Strategy-agnostic (any registered `SignalStrategy` or `Strategy`). Pre-open daily run: clock/calendar window, kill switch, reconciliation, data checks, rebalance-day logic (bootstrap/repair), validation, idempotent submission, shadow test, report. Dry-run is the default |
| `execution/fake.py` | ✅ | `FakeBroker` (in-memory `ExecutionBroker`: opening-auction fills, partial fills, rejections, injected failures) and `FakeData` for offline tests |
| `backtest/engine.py` | ✅ | `run_backtest`: decides at bar *t* close and fills at bar *t+1* open (no look-ahead). Slippage defaults to 5 bps plus optional commission; fractional shares; 1% rebalance band |
| `backtest/vector.py` | ✅ | Fast cross-sectional engine `run_vector_backtest(weights, opens, closes, ...)`: same timing as `engine.py` (decide at close t, fill at open t+1), slippage on turnover, daily/weekly/monthly rebalancing, rebalance band, forced exit at last close when a symbol's data ends (delisting), long-only, gross and weight caps, optional `RiskManager.apply` per rebalance. Matches the reference engine on BuyAndHold and TrendSMA (test). `Panels` = aligned OHLCV panels + universe mask + SPY benchmark |
| `backtest/research.py` | ✅ | DEV-only research harness. `DEV`/`HOLDOUT` constants; `clip_to_dev()` physically removes rows after 2022-12-31 (prices and fundamentals) and raises `HoldoutViolation` past DEV; `run_dev()`, `per_year_metrics()`, `sweep()`, `walk_forward()` (expanding window, yearly steps); trial registry `research/trials.csv` (every run, with commit sha); PSR, expected max Sharpe, and the deflated Sharpe ratio (Bailey & López de Prado 2014). CLI: `python -m alpha_bot.backtest.research --strategy X --params '{...}'` |
| `backtest/intraday.py` | ✅ | Intraday backtester for single-instrument day strategies. `MinutePanel` (sessions × minute matrices; `price_before(m)` / `vwap_before()` = data from bars that closed before bar *m*). `run_intraday(panel, trades)`: trades = (session, entry_minute, exit_minute or NaN = MOC, weight); fills at the entry bar's **open**, MOC at the last bar's close; `cost_bps` per side (≥ 2) + `moc_extra_bps` (1); \|weight\| ≤ 1, non-overlapping, flat by the close; returns **daily** equity so `reports/metrics.py` and the research PSR/DSR/registry work. `evaluate()` = metrics vs SPY, per-year, correlation, PSR, and `log_trial` |
| `strategies/intraday.py` | ✅ | Intraday research strategies → trade lists: `intraday_momentum_gao` (Gao et al. 2018; `filtered`, `long_only`), `noise_area_momentum` (Zarattini et al. 2024: `noise_sigma` from prior 14 sessions only, gap-adjusted `noise_bands`, VWAP; `long_only`). Shorts are research-only |
| `backtest/holdout.py` | ✅ | The **only** code path that evaluates the holdout. Needs `--i-understand-this-is-the-final-test`, prints the number of prior looks, and logs every look to `research/holdout_log.csv` |
| `research/trials.csv` (repo root) | ✅ | Committed trial registry: every dev run (strategy, params, period, metrics, timestamp, commit sha) |
| `backtest/__main__.py` | ✅ | CLI: `python -m alpha_bot.backtest --strategy X --symbols A,B --start YYYY-MM-DD`; always prints a comparison with SPY buy-and-hold |
| `reports/metrics.py` | ✅ | Total return, CAGR, volatility, Sharpe, max drawdown, alpha and beta vs benchmark, side-by-side report |
| `config.py` | ✅ | Settings from env/`.env`. Paper by default; live requires `TRADING_MODE=live` **and** `LIVE_TRADING_APPROVED=yes` |
| `tests/` | ✅ | `test_foundation.py` (config, risk, registry), `test_backtest.py` (costs, no look-ahead, next-open fills, trend, metrics), `test_edgar.py` (point-in-time fundamentals and insider trades, offline fixtures), and `test_research_harness.py` (vector vs reference engine, score→weights look-ahead, DEV clipping, registry, DSR), `test_intraday.py` (synthetic minute data: DST/half-day sessions, no look-ahead in signals/VWAP/bands, fills at bar open, flat overnight, cost accounting, holdout refusal), and `test_execution.py` (rebalance math, every safeguard, idempotent re-runs, reconciliation halt/re-baseline, window/holiday no-ops, monthly rebalance days, dry-run, failure drills: API errors mid-run, timeouts that landed, partial fills, rejections, missing data, kill switch). Network tests are opt-in (`-m network`) |

Paths below are relative to `src/alpha_bot/` unless they start with `tests/`.

## Repo tooling (exists)

| Path | Status | Purpose |
|---|---|---|
| `.githooks/pre-push` | ✅ | Runs the doc gate before every push |
| `scripts/check_docs.py` | ✅ | Doc gate: checks ISSUES/ARCHITECTURE updates and the CLAUDE.md size cap (RESEARCH.md counts as a doc) |
| `scripts/setup.sh` | ✅ | Points `core.hooksPath` at `.githooks` (run once per clone) |
| `scripts/intraday_trials.py` | ✅ | Runs the pre-registered intraday trials (I1–I3b), 4/6 bps stress and the QQQ robustness run; writes to the registry only with `--log` |
| `scripts/check_connection.py` | ✅ | Verifies the Alpaca **paper** keys in `.env` (read-only, refuses live mode) |
| `.github/workflows/paper-trade.yml` | ✅ | Weekday pre-open paper run (cron 12:50 and 13:50 UTC; the script no-ops outside 06:00–09:25 ET), `TRADING_MODE=paper` hardcoded, state and reports committed to the `paper-reports` branch, small `actions/cache` of `data/cache/live`. ~2 min per run |
| `.claude/settings.json` | ✅ | Claude Code `SessionStart` hook: runs `setup.sh` if hooks aren't enabled |

## Risk policy (medium posture; see ISSUES.md → Decisions)

No leverage, no shorts, at most 10% per stock (`RiskLimits.max_position_weight`; strategies
holding broad ETFs may raise it). **Hands-off:** there are no loss-based pauses.
`RiskManager` drops invalid weights (NaN, inf, non-numeric) and enforces the caps.
`kill()` flattens. The execution layer adds bug safeguards (`execution/safeguards.py`: data integrity, pre-trade
validation, turnover sanity, reconciliation, idempotency), a capital cap (`--capital-cap`), and a kill switch
(`ALPHA_BOT_KILL_SWITCH=halt|flatten`). Planned: a 30% sector cap and volatility targeting.

## Key design rules

- **One code path for every mode.** Backtest, paper, and live differ only in which data
  source and broker adapter get injected.
- **No look-ahead.** Strategies only receive data timestamped at or before the current
  decision time.
- **Risk manager has the final say.** No order reaches execution without passing it.

## Tech stack

Python ≥3.11, `alpaca-py`, `pandas`, `numpy`, `requests` (SEC EDGAR + bulk bar downloads), `python-dotenv`. Dev tools: `pytest`, `ruff`. Packaged with hatchling in a src layout.
**Multi-strategy by design:** every trading style (intraday, swing, long-term) is a `Strategy` with its own `Timeframe`,
run by the same engine. A future allocator can split capital across vetted strategies.

## Research data flow

```
Alpaca assets (active+inactive) + corporate actions + KNOWN_DELISTED ─► candidates (~14k)
   └─► BulkBars raw bars ─► split_segments ─► build_membership (month-end top N) ─► members
         └─► BulkBars adjusted bars (members + SPY) ─► Panels(+universe mask, +SPY)
               └─► clip_to_dev ─► SignalStrategy.weights ─► run_vector_backtest ─► metrics vs SPY
                                                                    └─► research/trials.csv (+DSR)
   holdout.py (flag-gated, logged) is the only consumer of data after 2022-12-31.
```

**Survivorship limits of the universe:** Alpaca's SIP history starts 2016-01-04, so signal
warm-up eats into the start of DEV. Delisted names are only included if they appear in
Alpaca's inactive-asset list, its corporate-actions feed (which only starts in mid-2018), or
`KNOWN_DELISTED`. Exchange membership and "common stock" status come from today's asset
metadata. See RESEARCH.md → Alpaca historical universe data.

## Live (paper) data flow

```
cron 12:50/13:50 UTC ─► live.py: Alpaca clock + calendar ─► in [06:00, 09:25) ET on a session? else no-op (runs.log)
  └─► state (paper-reports branch) ─► reconcile: broker positions vs baseline + fills of last run's orders ─► halt?
        └─► data/live.py: bars through t (= previous session) for strategy symbols ∪ held ∪ SPY
              (+ monthly cached top-N universe) ─► check_data (stale/missing/implausible → freeze/abort)
              └─► Strategy / SignalStrategy weights at t ─► trade only on rebalance day | bootstrap | repair
                    └─► validate_weights ─► RiskManager.apply ─► plan_rebalance ─► check_orders (turnover, sanity)
                          └─► intents saved ─► OPG (whole) + day (fraction) orders, deterministic client ids
                                └─► shadow (fills vs open, simulator equity) ─► reports/paper/YYYY-MM-DD.{md,json}
```

## Change log (structural changes only, newest first)

- 2026-10-31: Paper execution engine: `execution/{alpaca_broker,rebalance,safeguards,shadow,state,report,live,fake}.py`, `data/live.py` (lightweight live data path), `ExecutionBroker` protocol, `OrderRequest.time_in_force`/`client_order_id`, `Account.last_equity`, `.github/workflows/paper-trade.yml` (reports on the `paper-reports` branch), `tests/test_execution.py`. `reports/paper/` and `state/` gitignored on main.

- 2026-10-31: Intraday capability: `data/minute.py` (DEV-only minute SIP bars, calendar-based regular session), `backtest/intraday.py` (minute-bar day-trading backtester, daily equity out), `strategies/intraday.py` (Gao momentum, noise-area momentum), `scripts/intraday_trials.py`, `tests/test_intraday.py`. Minute cache in `~/alpha-bot/data/cache/minute/`.
- 2026-10-31: Added `data/edgar.py` (point-in-time SEC fundamentals + Form 4 insider trades) with fixtures and a `network` pytest marker (deselected by default). `requests` is now a direct dependency.
- 2026-10-31: Hands-off risk model: daily loss limit removed from `RiskManager` and the engine; invalid-weight rejection added.
- 2026-10-31: `.claude/worktrees/` (parallel agent copies) gitignored.
- 2026-10-31: Default per-position cap lowered to 10% (medium-risk policy).
- 2026-10-31: Research harness: vector engine, `SignalStrategy` + `scores_to_weights`, bulk Alpaca downloader, survivorship-aware universe, DEV-only research tooling (walk-forward, sweeps, trial registry, PSR/DSR), and a flag-gated holdout runner. Added `numpy` and `requests` as direct dependencies.
- 2026-10-31: Research-integrity rules added (CLAUDE.md §6). The campaign branches are built off this commit.
- 2026-10-31: Backtester, Alpaca data adapter, metrics/report, built-in strategies, CLI. The daily loss limit now pauses instead of liquidating.
- 2026-10-31: Added `scripts/check_connection.py` (paper key check).
- 2026-10-31: Python package skeleton: config, core types, Strategy/DataSource/Broker interfaces, RiskManager, tests. Added RESEARCH.md.
- 2026-10-31: Added a Claude Code SessionStart hook so fresh clones enable git hooks automatically.
- 2026-10-31: Repo scaffolded: docs, doc-gate hook, setup script. No trading code yet.
