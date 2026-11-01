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
| `data/longhist.py` | ✅ | Long daily history (pre-2016) for ETF robustness checks: Yahoo chart API (split-adjusted OHLC + dividend events, no key) and FRED DTB3. `load_long_history(symbols, start, end)` → total-return OHLCV computed here (multiplicative factors from ex-dates ≤ `end`, last close = real price, misdated large distributions repaired); `"CASH"` = 3-month T-bill index; `extend=True` splices mutual-fund/index proxies before ETF inception (`PROXIES`). `long_panels(...)` → `Panels` on the ETFs' union calendar, SPY benchmark, `meta` with splices and repairs. **Refuses `end` ≥ 2023-01-01** (`HoldoutViolation`) unless `allow_holdout=True`. Raw downloads cached in `~/alpha-bot/data/cache/longhist/` |
| `data/minute.py` | ✅ | `MinuteBars`: 1-minute SIP bars (`adjustment=all`), **DEV only** (raises `HoldoutViolation` past 2022-12-31), monthly pickles in `~/alpha-bot/data/cache/minute/` (gitignored). Regular session from Alpaca's trading calendar (`/v2/calendar`, cached): bars with `open ≤ t < close` in New York time, so DST and half-days (210 bars) come from timestamps, not a bar count; the bar stamped at the close (auction + after-hours) is dropped. `session_grid()` puts each session on a full minute grid (gaps forward-filled, volume 0). `load_minute_bars(symbol)`. `load_daily_auction_bars(symbol)`: DEV daily bars from the `BulkBars` cache (auction prices for `run_auction`), requested from 2016-01-04 so it never re-downloads over a longer shared cache |
| `data/universe.py` | ✅ | Survivorship-aware universe: on each month-end, top N US common stocks by trailing 60-session median **raw** dollar volume, raw close > $5, using data ≤ that date. Candidates = active + inactive Alpaca assets + corporate-action symbols + `KNOWN_DELISTED` (ETFs/ADRs/preferreds rejected by current asset record). `reconcile_adjusted()` repairs Alpaca's misapplied spin-off/reverse-split adjustments against raw bars, and splits ticker transfers into separate instruments. `build_universe()` / `load_universe()` return `UniverseData` (adjusted `Panels` with a daily `universe` mask and SPY benchmark), cached as `universe_top{N}_{end}.pkl` |
| `data/thirteenf.py` | ✅ | SEC **Form 13F data sets** (quarterly zips 2013q2+, cached + parsed pickles in `~/alpha-bot/data/cache/edgar/13f/`, gitignored): filings (filing date, period, type, amendment, other-managers count), small-filer holdings (SH, no options, $), cross-filer aggregates (Σ shares × median implied price, unit-error rows dropped) as a market-weight proxy. `manager_stats`/`eligible` (AUM, consecutive filings, top-10 weight, turnover, unit check), `best_ideas` (max portfolio − market weight of q−1), `active_counts` (**filing date + 1 day** gating, replaced by the next filing, stale after 135 days). CUSIP → ticker via keyless OpenFIGI (`OpenFigi`, ≤ 24 req/min, JSON cache) + `verify_mappings` (13F-implied price vs raw Alpaca close per period, so reused tickers can't leak) |
| `data/wikiviews.py` | ✅ | English-Wikipedia attention: Wikidata SPARQL mapping (P5531 CIK first, P414+P249 ticker fallback), MediaWiki redirects, Wikimedia per-article daily pageviews (≤ 4 req/s, Retry-After honoured, ≤ 2022-12-31 by default; cache `~/alpha-bot/data/cache/wiki/`), `abnormal_attention` (log mean views t−5…t−1 vs t−260…t−20; day t never used) |
| `backtest/xsection.py` | ✅ | Evaluation for cross-sectional exploration studies: `monthly_ic` (Spearman, month-end → next month-end, DEV-guarded), `evaluate_portfolio` (precomputed weights → vector engine, SPY on the same window, PSR of daily excess, per-year, optional registry row, extra benchmarks e.g. GURU), `log_ic_row` (IC rows with blank Sharpe), `tranche_weights`, `quintile_spreads` |
| `strategies/base.py` | ✅ | `Strategy` ABC (`timeframe`, `symbols`, `target_weights()`) and an `@register` name registry |
| `strategies/builtin.py` | ✅ | `buy_and_hold` (benchmark) and `trend_sma` (S2 starter: hold while above the N-day average, else cash) |
| `strategies/signal.py` | ✅ | `SignalStrategy` ABC for the vector engine (`weights(data: Panels, fundamentals) → dates × symbols`), `@register_signal` registry, `scores_to_weights()` (top-N / top-quantile; equal, score, or inverse-vol weights; weight cap; eligibility mask; market trend filter), `market_trend_filter()`, `trailing_volatility()`, and `check_no_lookahead()` (recomputes on truncated data; every new strategy should test with it) |
| `strategies/smoke.py` | ✅ | `momentum_12_1`: trivial 12-1 momentum top-N, monthly. Pipeline smoke test only, not a candidate |
| `strategies/library.py` | ✅ | Pre-registered strategy library. `quality_core` (A1: gross profitability, cash accruals, net issuance), `quality_plus` (A2: + insider buyers, SUE, 52-week-high proximity), `quality_plus_mom` (A3: + vol-scaled 12-1 momentum): winsorized percentile-rank composite (≥2 signals), monthly, 50 names equal weight, **buffer** (enter top 50, exit outside top 100), 10% cap. `spy_voltarget` (B1) and `spy_trend_vol` (B2): SPY exposure from a fixed 16% vol target (× multi-lookback trend for B2), rest in BIL, traded only when the exposure moves > 0.10 (`banded_exposure`; the strategy sets `self.rebalance` to those dates). `best_A_voltarget` (C1): an A sleeve scaled by the same rule on its own trailing 20-day vol (sleeve simulated causally with the vector engine). Month-end decisions come from `Panels.meta["calendar"]` so truncation can't create fake month-ends |
| `ml/features.py` | ✅ | E1 point-in-time feature panel: 25 month-end features (5 `stock_inputs` signals, 11 from the EDGAR `fundamentals_panel` via `cik_map` + raw close for market cap, 9 trailing price features); `build_feature_panels()`, `rank_features()` (per-era winsorized percentile ranks), `to_long()`, `forward_returns()` (label only), `truncate_inputs()`, `COMPOSITE_SIGNS` (pre-registered directions) |
| `ml/ranker.py` | ✅ | E1 LightGBM (native API, fixed params) with a purged + embargoed annual walk-forward: `training_eras()` (label end ≤ cutoff, minus embargo, optional trailing window), `retrain_schedule()` (model Y scores Dec Y−1 … Nov Y), seed × window ensemble, `riskiest_features()` (training eras only), `neutralize()`, `era_spearman()`, gain importances |
| `strategies/ml.py` | ✅ | EXPLORATION strategies `lgbm_ranker` (E1 model) and `ml_feature_composite` (equal-weight composite of the same 25 features): same eligible set, top 50 / buffer 100, 10% cap, fresh start at the first test decision. Needs the optional `ml` extra (`lightgbm`; macOS also `brew install libomp`). Not deployable |
| `strategies/round3.py` | ✅ | Round-3 confirmation trials (imports B1 helpers from `library.py`). `spy_carver` (R3-1): Carver EWMAC 16/64, 32/128, 64/256 with published scalars, ±20 caps, constant +10 forecast, handcrafted 0.5/0.5 weights, FDM from uncentered forecast correlations (floored at 0, capped 2.5) estimated once before `fdm_end`; exposure min(1, 16%/σ̂₂₀ × max(F,0)/10), 0.10 band. `etf_trend_sleeve` (R3-2 sleeve): month-end inverse-vol weights over eligible SPY/EFA/IEF/TLT/GLD/DBC × 1[mean 1/3/6/12-month excess-of-cash return > 0], rest in CASH. `b1_trend_blend`: B1 + sleeve at 70/30 risk weights (capital shares from trailing 252d vol of each sleeve's causal simulated returns, month-end), decisions = month-ends ∪ B1 change days |
| `data/stock_inputs.py` | ✅ | Point-in-time monthly signal inputs from EDGAR: instrument → CIK (`resolve_ciks`: Form 4 issuer CIK reported for that ticker while it traded, else SEC's current ticker map), SIC from EDGAR submissions (current, not point-in-time; financials 6000–6999 get no GP/accruals), GP/assets, accruals, split-adjusted net issuance (`split_ratio` from raw vs adjusted prices, rounded to clean split ratios), SUE on quarterly net income keyed to the 10-Q/10-K filing date, distinct non-10b5-1 insider buyers in 90 days. `repair_unadjusted_splits()` fixes split jumps Alpaca left in cash-ETF bars (BIL 2017). Shared cache `~/alpha-bot/data/cache/edgar/`; built panels in `~/alpha-bot/data/cache/stock_inputs_dev.pkl` |
| `backtest/delisting.py` | ✅ | `apply_delisting_haircut()`: pure data transform. Names whose bars end inside the window with last raw close < $5, a "Q" ticker, or a `KNOWN_BANKRUPTCIES` entry get a synthetic bar at last close × 0.7 (no open, not in universe) on the next session, so the engine exits them at −30%. Other delistings (acquisitions) still exit at the last close |
| `strategies/` (S2 trend rider, intraday, etc.) | 🔲 | See the ISSUES.md roadmap |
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
| `backtest/periods.py` | ✅ | `PRE_DEV = (1993-01-29, 2015-12-31)`, an extra out-of-sample robustness window before DEV for ETF strategies. `run_predev(strategy, panels)` hard-clips to PRE_DEV, backtests against SPY B&H over the same window, and logs `kind="robustness_predev"`. Run each finished DEV candidate on it once, and never tune on it |
| `backtest/stress.py` | ✅ | Crash rehearsals for any `SignalStrategy` or `PortfolioStrategy`, always vs SPY buy-and-hold, on long history (`long_panels(..., extend=True)`, SPY back to 1980 via VFINX). `EPISODES` (1987-10 … 2022): per-episode return, max DD, sessions to recover. `apply_shock` / `shock_table`: gap at the open (−10/−20%), a week of −3% days, a vol spike with no trend, flash crashes at the open (also "on a fill day") and intraday; the strategy is re-run on the shocked path. `bootstrap_table`: seeded circular block bootstrap → max-DD and longest-underwater percentiles per horizon; `kill_thresholds()` for demotion rules. `rehearse()` → `Rehearsal`; `write_report()` → `reports/stress/<strategy>.md`. Refuses data ≥ 2023-01-01. Not trials: logs nothing (`STRESS_KIND = "stress_rehearsal"` if ever logged) |
| `portfolio/allocator.py` | ✅ | Combines sleeve weight panels into one portfolio, with **no expected-return estimation**. `AllocatorConfig(method="fixed" \| "inverse_vol" \| "blend")`: fixed risk budgets, inverse-vol from the Ledoit-Wolf-shrunk 252-day covariance of sleeve returns (`ledoit_wolf`, same estimator as sklearn's, no new dependency), or a 50/50 blend. Quarterly (calendar quarter-ends from `meta["calendar"]`) with a 5% band on drifted fractions; optional portfolio vol-target overlay (scales non-cash weights, frees them to `cash_symbol`, never > 1). `allocate()` → `Allocation` (drifted fractions, decisions, δ, exposure); `combine()` = Σ fraction × sleeve weights, then the RiskManager caps (aggregate per-symbol cap, gross ≤ 1, no shorts; `apply_caps` = vectorized `RiskManager.apply`). `PortfolioStrategy(sleeves, config)` is a `SignalStrategy` (each sleeve simulated causally with the vector engine), so it runs through the engine and `stress.py` |
| `portfolio/deployments.py` | ✅ | Deployment registry `research/deployments.csv` (append-only; latest row per `deployment_id` wins): sleeve, strategy, commit sha, frozen params (JSON), risk budget, prereg id, holdout looks, kill rules (JSON), status/stage. `record_deployment()` validates it (prereg and kill rules required, clean sha when active, active budgets sum ≤ 1); `load_deployments()`, `active_budgets()` (→ `AllocatorConfig.risk_budgets`). The draft B1 row is in the module docstring |
| `backtest/intraday.py` | ✅ | Intraday backtester for single-instrument day strategies. `MinutePanel` (sessions × minute matrices; `price_before(m)` / `vwap_before()` = data from bars that closed before bar *m*). `run_intraday(panel, trades)`: trades = (session, entry_minute, exit_minute or NaN = MOC, weight); fills at the entry bar's **open**, MOC at the last bar's close; `cost_bps` per side (≥ 2) + `moc_extra_bps` (1); \|weight\| ≤ 1, non-overlapping, flat by the close; returns **daily** equity so `reports/metrics.py` and the research PSR/DSR/registry work. `evaluate()` = metrics vs SPY, per-year, correlation, PSR, and `log_trial` |
| `strategies/intraday.py` | ✅ | Intraday research strategies → trade lists: `intraday_momentum_gao` (Gao et al. 2018; `filtered`, `long_only`), `noise_area_momentum` (Zarattini et al. 2024: `noise_sigma` from prior 14 sessions only, gap-adjusted `noise_bands`, VWAP; `long_only`). Shorts are research-only |
| `backtest/academic.py` | ✅ | Academic portfolio returns for robustness checks of fixed signal definitions: cached OSAP (Chen-Zimmermann release 2026.10, Hugging Face parquet, CC-BY-4.0) long legs (`load_osap_long_legs`, highest port of the pre-signed sort), Ken French CSV tables (`parse_french_csv`, `load_french`, `market_and_rf`). **Every loader drops rows after 2022-12-31.** Metrics: `leg_stats` (long minus Mkt, t, Sharpe vs market, max DD), `passes` (pre-registered bar), `post_pub_months`, leg `composite`, `excess_corr`. Cache `~/alpha-bot/data/cache/osap/` |
| `scripts/osap_check.py` | ✅ | Runs the pre-registered round-1 pre-2016 check (`research/prereg/round1_osap_check.md`) and the DEV sanity comparison (our top-quintile legs vs the academic ones); `--log` writes `kind=robustness_osap` rows |
| `backtest/intraday.py` | ✅ | Intraday backtester for single-instrument day strategies. `MinutePanel` (sessions × minute matrices; `price_before(m)` / `vwap_before()` = data from bars that closed before bar *m*). `run_intraday(panel, trades)`: trades = (session, entry_minute, exit_minute or NaN = MOC, weight); fills at the entry bar's **open**, MOC at the last bar's close; `cost_bps` per side (≥ 2) + `moc_extra_bps` (1); \|weight\| ≤ 1, non-overlapping, flat by the close; returns **daily** equity so `reports/metrics.py` and the research PSR/DSR/registry work. Optional `close_auction` + `moc_cost_bps` (≥ 1) price MOC exits at the official closing auction. **Auction-only simulator** (round 2): `AuctionPrices.from_daily(bars)` (daily open = opening print, close = closing auction; refuses rows past DEV) and `run_auction(prices, exposure)`: exposure per session = `day` (open→close) and `night` (close→next open), long-only weights in [0, 1], cost \|Δw\| × `cost_bps` (≥ `AUCTION_MIN_COST_BPS` = 1) at each auction, flat at the window's last close, episodes as trades, `time_in_market`. `evaluate()` = metrics vs SPY, per-year, correlation, PSR, and `log_trial` |
| `strategies/intraday.py` | ✅ | Intraday research strategies → trade lists: `intraday_momentum_gao` (Gao et al. 2018; `filtered`, `long_only`), `noise_area_momentum` (Zarattini et al. 2024: `noise_sigma` from prior 14 sessions only, gap-adjusted `noise_bands`, VWAP; `long_only`). Shorts are research-only. Round-2 **auction strategies** → exposure frames (`AUCTION_STRATEGIES`): `overnight_hold`, `overnight_after_selloff` (`late_return` 15:00→15:50, `selloff_signal` trailing-quantile threshold, today excluded), `month_end_rebalance` (stock vs bond MTD at T−4), `turn_of_month`; `month_position()` helper |
| `backtest/holdout.py` | ✅ | The **only** code path that evaluates the holdout. Needs `--i-understand-this-is-the-final-test`, prints the number of prior looks, and logs every look to `research/holdout_log.csv` |
| `research/trials.csv` (repo root) | ✅ | Committed trial registry: every dev run (strategy, params, period, metrics, timestamp, commit sha) |
| `research/deployments.csv` (repo root) | ✅ | Deployment registry (header only until a sleeve goes to paper). See `portfolio/deployments.py` |
| `reports/stress/` (repo root) | ✅ | Committed crash-rehearsal reports (`spy_voltarget.md`, `spy_buy_hold.md`), regenerated by `scripts/stress_rehearsal.py` |
| `backtest/__main__.py` | ✅ | CLI: `python -m alpha_bot.backtest --strategy X --symbols A,B --start YYYY-MM-DD`; always prints a comparison with SPY buy-and-hold |
| `reports/metrics.py` | ✅ | Total return, CAGR, volatility, Sharpe, max drawdown, alpha and beta vs benchmark, side-by-side report |
| `config.py` | ✅ | Settings from env/`.env`. Paper by default; live requires `TRADING_MODE=live` **and** `LIVE_TRADING_APPROVED=yes` |
| `tests/` | ✅ | `test_foundation.py` (config, risk, registry), `test_backtest.py` (costs, no look-ahead, next-open fills, trend, metrics), `test_altdata.py` (13F parsing, filing-date gating, best ideas, price-verified mapping, pageview windows, IC), `test_edgar.py` (point-in-time fundamentals and insider trades, offline fixtures), and `test_research_harness.py` (vector vs reference engine, score→weights look-ahead, DEV clipping, registry, DSR), and `test_intraday.py` (synthetic minute data: DST/half-day sessions, no look-ahead in signals/VWAP/bands, fills at bar open, flat overnight, cost accounting, holdout refusal). Network tests are opt-in (`-m network`); `test_strategy_library.py` (look-ahead checks for all six library strategies, buffer, composite, vol-target exposure and band, delisting haircut, split-adjusted issuance, SUE and insider builders, CIK resolution). Network tests are opt-in (`-m network`); `test_longhist.py` (synthetic Yahoo/FRED payloads: holdout refusal, total-return math, point-in-time adjustment, distribution-date repair, T-bill index, proxy splice, cache, PRE_DEV runner, Faber look-ahead). Network tests are opt-in (`-m network`); `test_execution.py` (rebalance math, every safeguard, idempotent re-runs, reconciliation halt/re-baseline, window/holiday no-ops, monthly rebalance days, dry-run, failure drills: API errors mid-run, timeouts that landed, partial fills, rejections, missing data, kill switch). Network tests are opt-in (`-m network`); `test_intraday_round2.py` (auction simulator returns and costs by hand, flat at the end, input/holdout refusal, closing-auction MOC exits, no look-ahead in the sell-off and month-end signals, TOM pattern). Network tests are opt-in (`-m network`); `test_allocator.py` (Ledoit-Wolf vs brute force, inverse vol, quarterly schedule from the calendar, band, drift, determinism, caps equal to `RiskManager.apply`, vol overlay, `PortfolioStrategy` look-ahead, deployment registry); `test_stress.py` (each shock's price effect, gap and fill-day flash crash through the engine, drawdown/recovery stats, bootstrap seed reproducibility, end-to-end report, holdout refusal); `test_ml.py` (E1: features unchanged when future data are perturbed or truncated, purge/embargo and retrain schedule, neutralization, seed determinism, labels after a cutoff ignored, strategy look-ahead check); `test_round3.py` (EWMAC scaling/caps, uncentered correlation + FDM, exposure bounds, sleeve equal risk, blend risk weights, no look-ahead for all three round-3 strategies) |

Paths below are relative to `src/alpha_bot/` unless they start with `tests/`.

## Repo tooling (exists)

| Path | Status | Purpose |
|---|---|---|
| `.githooks/pre-push` | ✅ | Runs the doc gate before every push |
| `scripts/check_docs.py` | ✅ | Doc gate: checks ISSUES/ARCHITECTURE updates and the CLAUDE.md size cap (RESEARCH.md counts as a doc) |
| `scripts/setup.sh` | ✅ | Points `core.hooksPath` at `.githooks` (run once per clone) |
| `scripts/intraday_trials.py` | ✅ | Runs the pre-registered intraday trials (I1–I3b), 4/6 bps stress and the QQQ robustness run; writes to the registry only with `--log` |
| `scripts/round3_trials.py` | ✅ | One-shot runner for the round-3 pre-registrations: longhist panels (`extend=True`), causal weights on history ≤ window end, PRE_DEV / DEV / stress runs vs B1 re-runs, correlations, episodes, speed limit, verdicts; logs everything at the end with `--log` |
| `scripts/longhist_checks.py` | ✅ | Long-history checks: `crossval` (Yahoo vs Alpaca on DEV), `proxies` (proxy vs ETF tracking), `sanity [--log]` (PRE_DEV SPY B&H, `trend_sma` 200d, Faber 10-month SMA) |
| `scripts/intraday_round2.py` | ✅ | Runs the pre-registered intraday round-2 trials R2I-1 … R2I-5 (`research/prereg/round2_intraday.md`): base rows `kind="exploration"`, cost-stress rows `kind="stress"`, DSR with N = registry; writes to the registry only with `--log` |
| `scripts/stress_rehearsal.py` | ✅ | Runs `stress.rehearse` on B1 (`spy_voltarget`, cash = `CASH`) and SPY buy-and-hold over 1980–2022 and writes `reports/stress/*.md`. Logs no trials |
| `scripts/explore_13f.py` | ✅ | Study X13F (`research/prereg/explore_13f_wiki.md`): `prepare` (13F data sets, manager filter, best ideas, OpenFIGI + price verification, extra Alpaca bars to `~/alpha-bot/data/cache/edgar/13f/study/bars`), `run [--log]` (X13F-1 best ideas, X13F-2 non-best, 5/10 bps, GURU/SPY, best-idea-count IC) |
| `scripts/explore_wiki.py` | ✅ | Study XWIKI: `fetch` (mapping + pageviews), `run [--log]` (XWIKI-1 top-quintile 1-week, XWIKI-2 bottom-quintile 4-week tranches, 5/10 bps, monthly IC, quintile spreads) |
| `scripts/check_connection.py` | ✅ | Verifies the Alpaca **paper** keys in `.env` (read-only, refuses live mode) |
| `research/prereg/` | ✅ | Pre-registration records (hypothesis, exact spec, pass bar) committed **before** a confirmation-track trial runs |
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

Python ≥3.11, `alpaca-py`, `pandas`, `numpy`, `pyarrow` (OSAP parquet), `requests` (SEC EDGAR + bulk bar downloads), `python-dotenv`. Dev tools: `pytest`, `ruff`. Packaged with hatchling in a src layout.
**Multi-strategy by design:** every trading style (intraday, swing, long-term) is a `Strategy` with its own `Timeframe`,
run by the same engine. `portfolio/allocator.py` splits capital across vetted sleeves (risk budgets from `research/deployments.csv`).

## Research data flow

```
Alpaca assets (active+inactive) + corporate actions + KNOWN_DELISTED ─► candidates (~14k)
   └─► BulkBars raw bars ─► split_segments ─► build_membership (month-end top N) ─► members
         └─► BulkBars adjusted bars (members + SPY) ─► Panels(+universe mask, +SPY)
               └─► clip_to_dev ─► SignalStrategy.weights ─► run_vector_backtest ─► metrics vs SPY
                                                                    └─► research/trials.csv (+DSR)
   EDGAR companyfacts + submissions + Form 4 sets ─► data/stock_inputs (month-end PIT panels)
         └─► strategies/library (A/C) ; delisting haircut applied to the clipped panels
         └─► ml/features (25 PIT features) ─► ml/ranker (purged WF LightGBM) ─► strategies/ml (E1, exploration)
   SEC 13F data sets ─► data/thirteenf (filing-date PIT) ─► OpenFIGI + price check ─► best ideas ─► backtest/xsection
   Wikidata + Wikimedia pageviews ─► data/wikiviews (abn attention, day t excluded) ─► backtest/xsection (IC, quintiles)
   holdout.py (flag-gated, logged) is the only consumer of data after 2022-12-31.
```

**Survivorship limits of the universe:** Alpaca's SIP history starts 2016-01-04, so signal
warm-up eats into the start of DEV. Delisted names are only included if they appear in
Alpaca's inactive-asset list, its corporate-actions feed (which only starts in mid-2018), or
`KNOWN_DELISTED`. Exchange membership and "common stock" status come from today's asset
metadata. See RESEARCH.md → Alpaca historical universe data.

**Long history (ETF robustness):** `data/longhist.py` (Yahoo + FRED, cached) ─► `long_panels`
─► `periods.run_predev` (PRE_DEV 1993–2015 only) ─► `research/trials.csv` as `robustness_predev`.
It never feeds DEV selection, and it can't reach the holdout without `allow_holdout=True`.

**Portfolio + rehearsals:** sleeve `SignalStrategy`s ─► (each simulated alone) sleeve returns ─►
`allocator.allocate` (quarterly, LW inverse-vol / budgets) ─► `combine` (+ overlay, RiskManager caps) ─► one
weights panel ─► vector engine. `stress.rehearse(strategy or PortfolioStrategy, long panels)` ─► episodes, shocks,
bootstrap bands ─► `reports/stress/<name>.md` ─► kill thresholds in `research/deployments.csv`. No trial logging.

## Change log (structural changes only, newest first)

- 2026-10-31: Alternative-data exploration (13F best ideas, Wikipedia attention): `data/thirteenf.py`, `data/wikiviews.py`, `backtest/xsection.py`, `scripts/explore_13f.py`, `scripts/explore_wiki.py`, `tests/test_altdata.py`. External free APIs: SEC 13F data sets, OpenFIGI (keyless), Wikidata SPARQL, Wikimedia REST. No new dependencies.
- 2026-10-31: Round 3: `strategies/round3.py` (R3-1 `spy_carver`, R3-2 `etf_trend_sleeve` / `b1_trend_blend`), `scripts/round3_trials.py`, `tests/test_round3.py`. `library.py`, engine and harness unchanged; no new dependencies.
- 2026-10-31: Paper-trading engine merged (`execution/*`, `data/live.py`, GitHub Actions `paper-trade.yml`). The workflow supports a `PAPER_SYMBOLS` repo variable.
- 2026-10-31: Portfolio layer and crash rehearsals: `portfolio/allocator.py` (risk-based sleeve allocator, `PortfolioStrategy`), `portfolio/deployments.py` + `research/deployments.csv` (header only), `backtest/stress.py` (episodes, synthetic shocks, block-bootstrap DD/underwater bands), `scripts/stress_rehearsal.py`, `reports/stress/`, `tests/test_allocator.py`, `tests/test_stress.py`. Engine, library, and harness unchanged. No new dependencies.
- 2026-10-31: E1 exploration ML stack: new package `ml/` (`features.py`, `ranker.py`), `strategies/ml.py` (`lgbm_ranker`, `ml_feature_composite`), `scripts/run_e1_lgbm.py`, `tests/test_ml.py`. New optional dependency group `ml = [lightgbm]` (macOS needs `brew install libomp`). The registry gets a new `kind="exploration"`.
- 2026-10-31: The doc gate treats `research/` records (trial registry, pre-registrations) as docs (Jeff approved).
- 2026-10-31: Intraday round 2: `backtest/intraday.py` gains `AuctionPrices` + `run_auction` (auction-only, overnight-capable simulator) and closing-auction MOC exits in `run_intraday` (`close_auction`, `moc_cost_bps`; default behavior unchanged). `strategies/intraday.py` gains the auction strategies, `data/minute.py` gains `load_daily_auction_bars`, plus `scripts/intraday_round2.py`, `tests/test_intraday_round2.py`, and `research/prereg/round2_intraday.md`.
- 2026-10-31: `research/prereg/` added for confirmation-track pre-registrations (round 2: STMOM, VIX-target).
- 2026-10-31: Long pre-2016 history: `data/longhist.py` (Yahoo chart API + FRED DTB3, own total-return adjustment, proxies, holdout refusal), `backtest/periods.py` (`PRE_DEV`, `run_predev`), `scripts/longhist_checks.py`, `tests/test_longhist.py`. Cache in `~/alpha-bot/data/cache/longhist/`. No new dependencies (uses `requests`).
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
- 2026-10-31: Pre-2016 signal check: `backtest/academic.py` (OSAP / Ken French loaders, clipped at 2022-12, long-leg metrics), `scripts/osap_check.py`, `tests/test_academic.py`, `research/prereg/` (pre-registrations). New dependency `pyarrow` (OSAP parquet). Engine, data modules and strategies unchanged.
- 2026-10-31: Intraday capability: `data/minute.py` (DEV-only minute SIP bars, calendar-based regular session), `backtest/intraday.py` (minute-bar day-trading backtester, daily equity out), `strategies/intraday.py` (Gao momentum, noise-area momentum), `scripts/intraday_trials.py`, `tests/test_intraday.py`. Minute cache in `~/alpha-bot/data/cache/minute/`.
- 2026-10-31: Strategy library: `strategies/library.py` (A1–A3 quality composites with buffer, B1–B2 SPY vol-target/trend sleeves, C1 vol-scaled A), `data/stock_inputs.py` (point-in-time EDGAR signal panels, CIK resolution, SIC), `backtest/delisting.py` (bankruptcy haircut), `scripts/build_stock_inputs.py` and `scripts/run_strategy_library.py` (DEV campaign runner). Engine and harness unchanged; signal strategies may now set `self.rebalance` to a date list inside `weights()`.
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
