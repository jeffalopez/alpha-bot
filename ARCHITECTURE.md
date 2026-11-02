# Architecture

> The **current** structure only, one line per module; detail lives in docstrings, and git history is the
> changelog. Update it on structural changes (rules: CLAUDE.md §2); cap 40,000 chars, warning above 32,000.
> `tests/test_architecture_doc.py` checks every `src/alpha_bot` module and script is listed and all paths exist.
> Archived: the pre-2026-11-01 detailed text in
> [`docs/history/architecture-detail-2026-11-01.md`](./docs/history/architecture-detail-2026-11-01.md), the old
> change logs in [`docs/history/architecture-changelog-2026.md`](./docs/history/architecture-changelog-2026.md).

## Overview

The bot is a pipeline. Each stage is a separate module behind a small interface, so the same strategy code runs
unchanged in backtest, paper, and live modes.

```
 market data ──► features/signals ──► strategy ──► risk manager ──► execution ──► broker
      ▲                                                                             │
      └────────────────────── portfolio state / fills ◄─────────────────────────────┘
                                         │
                                         ▼
                             logging, metrics, reports (vs SPY)
```

Three kinds of work run on it:
- **Research** (local or the research runner): DEV 2016–2022 and earlier robustness windows only; every trial is
  logged to `research/trials.csv`. The holdout is reachable only through `backtest/holdout.py`.
- **Paper trading** (GitHub Actions, local fallback on Jeff's Mac): nine Alpaca paper accounts ("slots",
  `config/paper_slots.yml`): seven trading slots and two day-trade labs, plus simulated virtual forward tests.
- **Monitoring and ops**: after-close monitor, tiered alerts, weekly digest, phone dashboard, and the Actions
  minute-budget guard. Everything is written to the `paper-reports` branch; no emails or notifications.

## Module map (`src/alpha_bot/`)

Paths are relative to `src/alpha_bot/`. ⚗️ = exploration or failed research code.

**Core and config**

| Module | Responsibility |
|---|---|
| `__init__.py` | Package marker (version). |
| `config.py` | Settings from env/`.env`. Paper by default; live needs `TRADING_MODE=live` **and** `LIVE_TRADING_APPROVED=yes`; the repr hides keys. |
| `core/types.py` | Shared types: `Timeframe`, `Account` (incl. `order_buying_power`), `Position`, `OrderRequest` (OPG/day, market/limit, client id), `TargetWeights`. |

**Data (`data/`)**: every research loader is point-in-time and refuses the holdout.

| Module | Responsibility |
|---|---|
| `data/base.py` | `DataSource` protocol: `get_bars(symbols, timeframe, start, end)`. |
| `data/alpaca.py` | `AlpacaDataSource`: adjusted SIP bars with a pickle cache; daily bars split-repaired. |
| `data/corporate_actions.py` | Detects and repairs splits Alpaca's adjusted bars miss (e.g. BIL 2017). |
| `data/benchmark.py` | Total-return SPY benchmark: patches distributions Alpaca missed. |
| `data/crosscheck.py` | Cross-source price validation, Alpaca vs Yahoo: research audit (`symbol_report`) and the daily held-symbol check (`today_check`). |
| `data/bulk.py` | `BulkBars`: batched multi-symbol daily downloads, grow-only per-symbol cache, `split_segments()`. |
| `data/universe.py` | Survivorship-aware month-end top-N universe by median raw dollar volume (`build_membership`); `load_universe(fixes="auto")` returns the `dq1` data-fixed copy when built. |
| `data/panel_fixes.py` | Research-only data fixes `dq1` for the Alpaca universe panels (ticker handoffs, late-print closes confirmed by Yahoo, spin-offs/stock dividends Alpaca ignored or mis-factored); not used by the live path. |
| `data/delisted.py` | Dead US tickers from SEC Form 3/4/5 data to close the survivorship gap (`v2` universe). |
| `data/minute.py` | `MinuteBars`: 1-minute SIP bars, regular session from Alpaca's calendar, DEV only. |
| `data/longhist.py` | Pre-2016 daily history (Yahoo total return, FRED DTB3 as `CASH`, VIXCLS as `VIX`); `long_panels`. |
| `data/deephist.py` | 1926/1954/1962→2022 monthly proxies (French market, DGS10 par bonds, gold, T-bills) for the deep-history check. |
| `data/levered.py` | Leveraged-ETF series for R7-1: synthetic daily-reset funds spliced onto actual fund bars. |
| `data/riskfree.py` | Daily 3-month T-bill returns (excess-of-T-bill Sharpe). |
| `data/alfred.py` | ALFRED vintages: macro series as known on each decision date. |
| `data/edgar.py` | SEC EDGAR fundamentals keyed by filing date (`fundamentals_as_of`, `fundamentals_panel`) and Form 4 trades. |
| `data/edgar_search.py` | EDGAR quarterly form index, full-text search and filing-document text, for event studies. |
| `data/events.py` | EDGAR event table (activist 13Ds, red flags) keyed by acceptance time, DEV only. |
| `data/stock_inputs.py` | Month-end point-in-time signal panels for the stock strategies (`strategies/library.py`). |
| `data/filing_text.py` | ⚗️ Lazy Prices 10-K text similarity data (signal data only, holdout-guarded). |
| `data/text_peers.py` | ⚗️ X1: Item 1 TF-IDF text peers outside the firm's SIC-2. |
| `data/hype_text.py` | ⚗️ X2: buzzword density in 10-K text and real-investment growth. |
| `data/geo.py` | ⚗️ Point-in-time HQ location from 10-K headers and a ZIP → CBSA crosswalk (FR-X4). |
| `data/thirteenf.py` | ⚗️ SEC 13F holdings, point-in-time, and concentrated managers' "best ideas". |
| `data/wikiviews.py` | ⚗️ Wikipedia daily pageviews per stock and the attention-shock signal (XWIKI). |
| `data/cef.py` | ⚗️ Closed-end funds: point-in-time list, NAV and discount panels (X-CEF). |
| `data/merger_deals.py` | ⚗️ All-cash US takeover deals from EDGAR, point-in-time (X-MA). |
| `data/macro_predictors.py` | ⚗️ Goyal equity-premium predictors with release lags (X-MM). |
| `data/congress.py` | ⚗️ CG-1: House Clerk PTR filings (PDF text via optional `pypdf`) and the GPO leadership roster, point-in-time. |
| `data/xlsx.py` | Dependency-free `.xlsx` reader (Goyal data). |
| `data/live.py` | Live data path: recent bars through t, monthly cached live top-N universe (`AlpacaLiveData`). |
| `data/live_inputs.py` | Live fundamentals provider for the paper engine (`--fundamentals`): quality and STMOM inputs. |
| `data/form4_live.py` | Live Form 4 insider trades from EDGAR daily indexes, after the latest bulk quarter. |
| `data/live_13d.py` | Forward-only activist 13D events for SM-1's live `activist_13d` input. |
| `data/daylab_data.py` | Market data for the day-trade labs: IEX 1-min close windows, auction prints (live operation). |

**Backtest and research harness (`backtest/`, `research/`)**

| Module | Responsibility |
|---|---|
| `backtest/__main__.py` | CLI `python -m alpha_bot.backtest`: one strategy vs SPY buy-and-hold. |
| `backtest/engine.py` | Bar-by-bar backtester: decide at close t, fill at open t+1, slippage + commission. |
| `backtest/vector.py` | Fast cross-sectional engine (dates × symbols), same timing; `with_initial_decision`. |
| `backtest/intraday.py` | Minute-bar backtester for single-instrument day strategies (flat every night). |
| `backtest/costs.py` | Per-name cost model from daily bars (range-based spread proxy) for small/mid caps. |
| `backtest/delisting.py` | Delisting haircut: conservative exit bar for names that stop trading in distress. |
| `backtest/research.py` | DEV harness: `DEV`/`HOLDOUT`, `clip_to_dev`, `run_dev`, sweeps, walk-forward, trial registry, DSR. |
| `backtest/periods.py` | Extra windows before DEV (`PRE_DEV` 1993–2015): `run_predev`. |
| `backtest/validation.py` | Return store, `trial_stats`, Hansen SPA, PBO, Harvey-Liu haircut, Carver speed limit. |
| `backtest/holdout.py` | **The only** code path that evaluates the holdout; flag-gated, logs to `research/holdout_log.csv`. |
| `backtest/events.py` | Event-study harness: next-open entry after acceptance, CARs, clustered t-stats (DEV only). |
| `backtest/xsection.py` | Shared evaluation for cross-sectional explorations: monthly IC, quintiles, portfolios. |
| `backtest/academic.py` | OSAP and Ken French academic portfolio returns, long-leg-vs-market metrics. |
| `backtest/monthly_proxy.py` | Monthly approximations of the core portfolio's rules for the 1970–1992 check. |
| `backtest/stress.py` | Crash rehearsals: historical episodes, shocks, block bootstrap, `reports/stress/`. |
| `backtest/leverage.py` | ⚗️ Levered-portfolio simulation (research only; live stays gross ≤ 1). |
| `backtest/small_account.py` | Small-account simulator ($2k–$1M) under real broker constraints; buys budgeted like the live engine (`shadow.plan_engine_legs`). |
| `backtest/tax.py` | After-tax lot ledger for a taxable account (lot methods, wash sales, §1256, federal + state); research only. |
| `backtest/outcomes.py` | Investor-outcome distributions (stationary bootstrap, alpha haircut); report only. |
| `backtest/bear_episodes.py` | Ex-post bear/correction dating and per-episode crash metrics. |
| `research/__init__.py` | Package marker for the autonomous research tooling. |
| `research/prereg.py` | Parses and validates a pre-registration's YAML front-matter (schema v1, ≤ 3 free params, no holdout). |
| `research/runner.py` | Autonomous research runner: runs a committed prereg end to end, logs trials, gates, writes `research/results/`. |
| `research/forward_exam.py` | Paper forward exam FX-2026-11 evaluator (`research/prereg/forward_exam_2026-11.md`): rules A/B/C, verdict timing, reviews, control void, audit check, append-only verdict log; forward data only. |

**Strategies (`strategies/`)**: subclass `Strategy` or `SignalStrategy` and register by name.

| Module | Responsibility |
|---|---|
| `strategies/base.py` | `Strategy` ABC and the `@register` registry. |
| `strategies/signal.py` | `SignalStrategy` for the vector engine, `@register_signal`, `scores_to_weights()`. |
| `strategies/builtin.py` | `buy_and_hold` (benchmark, slot9 control) and `trend_sma`. |
| `strategies/smoke.py` | `momentum_12_1` pipeline smoke test (not a candidate). |
| `strategies/library.py` | Round-1 library: `quality_core` (A1, slot3), A2–A3, B1 `spy_voltarget` (slot1), B2 `spy_trend_vol`, C1 `best_A_voltarget`. |
| `strategies/round2.py` | R2-1 `stmom_top500_long` (slot2, learning) and R2-2 `spy_vixtarget` (both failed). |
| `strategies/round3.py` | R3-1 `spy_carver`, R3-2 `etf_trend_sleeve` / `b1_trend_blend`. |
| `strategies/round4.py` | C2 `b1_gold` and R4-1 `core_portfolio` (`CorePortfolio`, slot8). |
| `strategies/round4_macro.py` | ⚗️ C3 `b1_growth_trend` (failed). |
| `strategies/round4_text.py` | ⚗️ R4-1 Lazy Prices exclusion overlay on A1 (failed). |
| `strategies/round5.py` | ⚗️ R5-1 `broad_trend_sleeve` (failed). |
| `strategies/round6.py` | ⚗️ R6-1 `spy_crash_only` (failed). |
| `strategies/stacking.py` | ⚗️ P7 return stacking and LEV-0 control. |
| `strategies/round7.py` | R7-1 `core_growth` (`CoreGrowth`, slot5): the core at 20% vol through leveraged ETFs. |
| `strategies/robustness.py` | Builders for the pre-committed R4-1 robustness gates (variants, country swaps). |
| `strategies/smallmid.py` | SM-1 `smallmid_composite` (slot6, learning; failed as a candidate). |
| `strategies/intraday.py` | ⚗️ Intraday research strategies (Gao momentum, noise-area, LAB-TME `tlt_month_end`). |
| `strategies/ml.py` | ⚗️ E1 `lgbm_ranker` and baseline `ml_feature_composite`. |
| `strategies/freakonomics.py` | ⚗️ Freakonomics round 1 (X1–X3, all failed). |
| `strategies/explore_special.py` | ⚗️ X-CEF, X-MA, X-MM strategies. |
| `strategies/explore_geo.py` | ⚗️ FR-X4 geographic lead-lag. |
| `strategies/explore_pead.py` | ⚗️ E-PEAD8K post-earnings drift keyed to the 8-K. |
| `strategies/explore_lowvol.py` | ⚗️ LV-1 `lowvol_top500`. |
| `strategies/explore_sector_rs.py` | ⚗️ SRS-1 `sector_rs_rotation`. |
| `strategies/factor_etf.py` | ⚗️ C1 `factor_etf_blend`: equal-risk QUAL/USMV/MTUM blend. |
| `strategies/explore_diversifier.py` | ⚗️ D8 diversifier-first trend sleeve. |

**Machine learning (`ml/`)** ⚗️

| Module | Responsibility |
|---|---|
| `ml/features.py` | E1 point-in-time feature panel (25 month-end features). |
| `ml/ranker.py` | E1 LightGBM ranker with a purged, embargoed annual walk-forward (optional `ml` extra). |

**Risk, portfolio, reports**

| Module | Responsibility |
|---|---|
| `risk/manager.py` | `RiskManager`: final gate; per-symbol and gross caps, no shorts, drops invalid weights, `kill()`. |
| `portfolio/allocator.py` | Combines sleeve weight panels (fixed / Ledoit-Wolf inverse-vol / blend), `PortfolioStrategy`. |
| `portfolio/deployments.py` | Deployment registry `research/deployments.csv` (sha, frozen params, kill rules). |
| `reports/metrics.py` | Metrics vs the benchmark: CAGR, vol, Sharpe (rf = 0 and excess of T-bills), max DD, alpha/beta. |

**Execution (`execution/`)**: paper only; every order path goes through `ExecutionBroker`.

| Module | Responsibility |
|---|---|
| `execution/base.py` | `Broker` / `ExecutionBroker` protocols. |
| `execution/alpaca_broker.py` | `AlpacaBroker`: paper only, retries, idempotent ids (client-id look-up after any rejection); refuses orders under `ALPHA_BOT_RESEARCH_ONLY=1`. |
| `execution/fake.py` | `FakeBroker` / `FakeData` for offline tests and failure drills (`margin_multiplier=` reservation model). |
| `execution/live.py` | `LiveEngine` + CLI: daily pre-open paper run per slot (strategy → vehicle map → safeguards → rebalance → buying-power clip → orders → report); kill switch fails closed. With a `vehicles` map the strategy sees signal symbols and everything after the decision (orders, positions, reconciliation, price checks, collar, decision log/shadow, reports) uses the traded symbol at its own prices. |
| `execution/rebalance.py` | Pure `plan_rebalance`: targets + positions → OPG whole-share + `day` fractional legs (sells first, buys budgeted against them). |
| `execution/orders_policy.py` | Pure protective order policy: collared limit orders vs market-on-open. |
| `execution/safeguards.py` | Bug safeguards: data integrity, pre-trade validation, turnover, reconciliation, idempotency. |
| `execution/shadow.py` | Paper shadow test: fills and equity vs the simulator; `plan_engine_legs` = the engine's plan → collar → never-borrow clip, shared with `small_account`. |
| `execution/costlog.py` | Per-order cost log: real paper fills vs the modeled cost (slots with `cost_log: true`). |
| `execution/state.py` | Per-strategy JSON state, written atomically. |
| `execution/report.py` | Daily report `reports/<slot>/YYYY-MM-DD.{md,json}`. |
| `execution/slots.py` | Parses and validates `config/paper_slots.yml` (`Slot`, `VirtualSpec`, `SlotsConfig`). |
| `execution/vehicles.py` | Pure signal → traded symbol map (`vehicles:` slot option, go-live only): validation, run-time fallback, transitions, `--vehicles-preview` text. |
| `execution/virtual.py` | Virtual forward tests: strategies without an account, simulated on live data; FWD-0 fund benchmarks, slot5 `financing_gap`. |
| `execution/daylab.py` | Day-trade labs (slots 4 and 7): auction-only overnight sleeves, measured against real auctions. |

**Monitoring (`monitor/`)**

| Module | Responsibility |
|---|---|
| `monitor/__init__.py` | Package docstring: tiers, heartbeat, drift, digest. |
| `monitor/__main__.py` | CLI `python -m alpha_bot.monitor --root <paper-reports> --slot NAME`. |
| `monitor/run.py` | The daily per-slot monitor run (after the close; before the close today is not evaluated). |
| `monitor/selftest.py` | `TRADING_CRITICAL` test set: only those self-test failures DEGRADE; stale self-test holds clear. |
| `monitor/records.py` | Reads the `paper-reports` layout (`Layout`), trading calendar, retries. |
| `monitor/heartbeat.py` | Dead-man checks, safeguard outcome → tier, after-close broker checks. |
| `monitor/drift.py` | Implementation drift (fills, TE, turnover, cash, weights) and model drift (vol, KS, PSI). |
| `monitor/tiers.py` | Alert tiers HALT_SAFE / DEGRADE / LOG, alert lifecycle (a same-day re-run with a passing self-test clears its DEGRADE), flag sync. |
| `monitor/flags.py` | `HALT_SAFE` / `DEGRADE` / `RESYNC` flag files shared with the engine. |
| `monitor/digest.py` | Weekly plain-English one-pager for Jeff. |
| `monitor/combined.py` | Root `health.json` and weekly digest over all slots and the virtual leaderboard. |
| `monitor/dashboard.py` | Phone dashboard `DASHBOARD.md` + per-account SVG trend lines on `paper-reports`; optional "Road to real money" from `reports/golive/status.json`. |
| `monitor/bands.py` | Expected-range bands: where each slot's live metrics sit vs its pre-2023 bootstrap fan. |
| `monitor/crosscheck.py` | LOG check `data_crosscheck`: held symbols vs Yahoo after the close (≤ 20 s), `reports/monitor/<slot>/crosscheck.csv`. |

**Ops (`ops/`)**: standard library only; runs inside Actions or launchd.

| Module | Responsibility |
|---|---|
| `ops/__init__.py` | Package docstring. |
| `ops/budget.py` | GitHub Actions minute-budget guard (2,000 min/month), surplus planner, `ops/budget.json`. |
| `ops/fallback.py` | Local fallback runner on Jeff's Mac: runs a job only when GitHub's run left no trace. |
| `ops/golive.py` | Read-only GO_LIVE Part B gates G1–G9 per candidate (slot1/8/5) from the repo + the paper-reports ref (`git ls-tree`/`show` only; forward-exam hook `golive_verdict`). Never enables anything. Not stdlib-only. |
| `ops/release.py` | Release pointer: which commit trading runs (`last-green` if recorded green, else newest record). |

## Data flows

### Research

```
Alpaca assets + corporate actions + KNOWN_DELISTED (+ EDGAR dead tickers, data/delisted.py) ─► candidates
  └─► BulkBars raw ─► split_segments ─► build_membership (month-end top N) ─► members
        └─► BulkBars adjusted, split-repaired (+ SPY) ─► Panels ─► clip_to_dev ─► SPY dividend patch
              ─► SignalStrategy.weights ─► run_vector_backtest ─► metrics vs SPY
                    ─► research/trials.csv (+ returns parquet in the cache) ─► validation.py (DSR, SPA, PBO, speed limit)
EDGAR companyfacts / submissions / Form 4 ─► data/stock_inputs (PIT month-end panels) ─► strategies/library
EDGAR indexes, 13D, 8-K, FTS, 13F, 10-K text, Wikipedia ─► data/{events,thirteenf,filing_text,…} ─► backtest/{events,xsection}
House Clerk PTR zips/PDFs + GPO CDIR ─► data/congress (filing-date PIT, leaders) ─► scripts/explore_congress (backtest/events CARs)
Alpaca research panels vs Yahoo ─► data/crosscheck ─► scripts/data_crosscheck (audit)
  universe pickle + corporate actions + minute closes + Yahoo ─► data/panel_fixes ─► universe_*dq1_*.pkl (load_universe default)
data/longhist ─► long_panels ─► periods.run_predev (PRE_DEV only) ─► trials.csv (robustness_predev)
data/deephist ─► backtest/monthly_proxy (1970–1992 report-only check)
sleeve strategies ─► portfolio/allocator ─► vector engine ; stress.rehearse ─► reports/stress/ ─► kill rules
holdout.py (flag-gated, logged) is the only consumer of data after 2022-12-31.
```

Survivorship limits: SIP history starts 2016-01-04; dead names come from Alpaca's inactive list, corporate
actions (mid-2018+), `KNOWN_DELISTED` and (`v2`) SEC insider-filing tickers; exchange and common-stock status are
today's (`research/topics/survivorship-universe.md`).

### Autonomous research runner (`research/runner.py`, `.github/workflows/research-run.yml`)

```
cloud agent: strategies/<module>.py + research/prereg/<id>.md (front-matter) ─► commit on a research branch
  ├─ venue A (local): python -m alpha_bot.research.runner run research/prereg/<id>.md
  └─ venue B: dispatch research-run.yml {prereg, ref} ─► budget guard (--job research: SURPLUS tier only,
        switch read from the default branch's config/budget.yml) ─► runner with ALPHA_BOT_RESEARCH_ONLY=1
cloud routine (ops/routines/research_engineer.md, daily 23:00 UTC): research/QUEUE.md ─► branch research/<id> ─►
  scripts/research_dispatch.py: local checks (runner validate, branch allow-list, pushed head) ─► one dispatch per
  UTC day ─► budget pre-check ─► dispatch + poll ─► artifact ─► exit 0 ran | 75 try tomorrow | 2/3/4/5 ─► draft PR
runner: prereg.parse (schema, ≤ 3 free params, no holdout) ─► prereg + code committed, sha256 unchanged since the
  first run (research/prereg_runs.csv) ─► data provider (longhist / country panels / deephist / Alpaca universe,
  every panel < 2023-01-01) ─► run_dev | evaluate | deephist ─► log_trial ─► DSR, family SPA, speed limit ─► bars
  ─► research/results/<id>.{md,json} ─► (venue B) commit to the research branch, never to main
```

The runner has no holdout window and no flag for one. `ALPHA_BOT_RESEARCH_ONLY=1` makes `AlpacaBroker`
order submit/cancel raise before the client is touched.

### Verified release (`.github/workflows/release.yml`, `ops/release.py`)

```
weekday 07:15 UTC / dispatch / push editing .github/workflows ─► concurrency `release` (never cancels a run)
  ├─ workflows: workflow-structure tests (never budget-skipped)
  ├─ tests: already released / rollback hold? ─► budget guard (--job release) ─► ruff ─► full pytest
  │    └─► slot ×7 / lab ×2 / rest: dry runs on a detached copy of paper-reports, each slot's own keys
  │          (live.py + monitor; daylab run + monitor; virtual, combined, dashboard)
  └─► promote (ALL succeeded, ref = main): scripts/promote_release.sh ─► one atomic tag push:
        refs/tags/release/history/<UTC>-run<id> (append-only record) + last-green (force-moved, tags only)
trading job (paper-trade, daylab, monitor, optional; Mac fallback): checkout ─► release.py resolve
  (git ls-remote: last-green with a record ─► else newest record ─► else main + LOG alert)
  ─► checkout THAT sha (code + config/) ─► run ─► release/used/<job>.json on paper-reports ─► health.json `release`
rollback: scripts/rollback_release.sh <sha> (must have a record) ─► last-green moved back, "rollback:" hold
  (only a workflow_dispatch promotes again; back to the newest record = "repromote", no hold)
```

Code and `config/` follow the release; state stays on `paper-reports`; workflow YAML is always main's (read at
trigger time): keep it thin and compatible with the release. Older code refuses newer-schema state.

### Live paper trading (`.github/workflows/paper-trade.yml`)

```
cron 12:50 / 13:50 UTC ─► live.py --slot slotN (that slot's keys only): Alpaca clock + calendar ─► in the pre-open
  window on a session? else no-op (runs.log)
  └─► state (paper-reports) ─► reconcile broker vs baseline + last run's fills ─► halt on mismatch
        └─► data/live.py bars through t (+ monthly top-N universe) ─► check_data (stale/missing/implausible)
              ├─► [--fundamentals] data/live_inputs (+ form4_live, live_13d) ─► month-end signal panels
              └─► strategy weights at t ─► validate ─► RiskManager.apply ─► plan_rebalance ─► check_orders
                    ─► clip buys to the broker's order buying power (− 0.5%; `report.bp_clipped`, repair buys the rest)
                    └─► intents saved ─► OPG whole + day fractional orders (collared limits per slot policy),
                        deterministic client ids ─► shadow test ─► reports/<slot>/YYYY-MM-DD.{md,json}
then: execution/virtual.py --all ─► each virtual strategy's decisions on live bars ─► simulated equity
      (next open, 5 bps) ─► state/virtual/ + reports/virtual/
```

The engine reads `state/<slot>/HALT_SAFE|DEGRADE` (stop after the order checks, status `held`) and `RESYNC`
(trade toward the current target on the next run, reason `resume`).

### Day-trade labs (`.github/workflows/daylab.yml`, slots 4 and 7)

```
8 weekday crons (morning, 14:45 UTC `repair`, afternoon) ─► slot keys missing? no-op
  └─► daylab.py run --execute: account check ─► clock/calendar ─► refresh lab orders ─► reconcile lots
        ├─► exits: per-lot plan ─► one-night: OPG sells (before 09:27 ET) or market (late)
        │          multi-night (exit_session E): held; on E a CLS sell in [open, close−12); missed ─► next chance + alert
        ├─► entries in [close−60, close−12) min: data/daylab_data bars ─► each sleeve's signal ─► CLS buys
        └─► measure: real auction open/close prints ↔ fills ─► fill_realism.csv, trips.csv
monitor.yml `daylab` job ─► daylab.py monitor: checks ─► health/<slot>.json, flags, Friday lab reports
```

Labs are a learning track: measurement only, never a promotion path. Lots are per sleeve. A multi-night lot (sleeve
type `tlt_month_end`, exit = the month's last session from the Alpaca calendar) blocks only its own sleeve. It is
sized against cash like every buy, so concurrent lots never borrow. `tests/daylab_replay.py` and its golden file
`tests/fixtures/daylab_replay_head.json` pin the behaviour of the one-night sleeves.

### Monitoring (`.github/workflows/monitor.yml`, weekdays 21:30 UTC)

```
selftest (pytest once; budget-guarded) ─► per-slot matrix: engine --dry-run on a copy of state ─► monitor/run.py:
  calendar ─► heartbeat ─► broker checks (own leftover orders, fills, equity sanity) ─► drift
    ─► crosscheck (LOG: held symbols vs Yahoo ─► reports/monitor/<slot>/crosscheck.csv) ─► tiers.apply_findings
    ─► state/<slot>/{HALT_SAFE,DEGRADE,RESYNC}, alerts/<slot>/, health/<slot>.json, Friday weekly report
daylab job ─► lab monitors ─► ops.budget refresh + surplus (after_close) ─► monitor.combined (health.json, digest)
     (+ monitor/bands: config/expected_bands.json × each slot's equity log ─► outside 5–95 = LOG note)
  ─► monitor.dashboard (DASHBOARD.md + dashboard/<slot>.svg) ─► scripts/push_paper_reports.sh
```

Tiers: HALT_SAFE (hold), DEGRADE (plan but submit nothing), LOG (record only). HALT_SAFE clears after 2 clean
evaluated checks, the others after 1 (one check per day, except that a same-day re-run with a passing self-test
clears the self-test DEGRADE). Self-healing is operational only: nothing changes a strategy, its params,
or a threshold. A scheduled maintenance agent reads `health.json` and `alerts/`.

### Actions minute budget (`ops/budget.py`, `config/budget.yml`)

```
Actions API (runs + jobs) ─► ops/budget.json on paper-reports ─► used, profile, projection, reserve, tier,
  P(month-end ≥ 2,000)
guarded job: "Budget guard" step ─► run=true|false ─► rest of the job
monitor daylab job: refresh ─► surplus after_close ; daylab 19:20 UTC: surplus intraday ─► dispatch optional.yml
```

Essential jobs (paper `paper`, daylab `lab`, monitor `slot` + `daylab`) are never guarded. Guarded: monitor
`selftest`, paper-trade `prewarm` and `virtual`, optional.yml, research-run.yml (SURPLUS tier only; `research_run` enabled
on the default branch since 2026-11-02, proof in `tests/test_research_budget_safety.py`), release.yml `tests` (+ its dry runs and promote; release.yml
`workflows` is essential). `tests/test_budget.py` fails if a job is in neither class.

### Local fallback (`ops/fallback.py`, launchd on Jeff's Mac)

```
launchd (weekdays: morning / afternoon / evening) ─► fallback run --phase P ─► lock; DISABLE file? exit
  ─► Alpaca calendar (non-session → exit) ─► code/ := release.py's pick (last-green; moved? re-exec once)
  ─► plan(): per job, evidence that GitHub ran today on paper-reports? present → skip, else run in the act window
  ─► Actions API: a GitHub run in progress → wait, re-plan; still running at cutoff → skip
  ─► run missing jobs with the workflow's exact argv (own cwd/cache, that job's two key variables only)
  ─► one commit per job + a separate runs.log commit, push with cherry-pick retry; a conflicting commit is
     saved to rejected/ and dropped; GitHub unreachable → work from the local copy, replay commits later
```

Any execute trace counts as "ran". No duplicate orders by construction (deterministic client ids, the
engine skips ids already at the broker). Kill switch and flags come from the state files, as on GitHub.
Local dirs: `~/alpha-bot-fallback/`; log `~/alpha-bot/logs/fallback.log`.

## Key design rules

- **One code path for every mode.** Backtest, paper, and live differ only in the injected data source and broker.
- **No look-ahead.** Strategies only receive data timestamped at or before the decision time; fills at the next open.
- **Risk manager has the final say.** No order reaches execution without passing it.
- **Risk policy (medium posture, ISSUES.md → Decisions):** no leverage, no shorts, ≤ 10% per stock (broad ETFs
  exempt), no loss-based pauses (hands-off). Bug safeguards, a capital cap (`--capital-cap`) and a kill switch
  (`ALPHA_BOT_KILL_SWITCH=halt|flatten`; any other non-empty value halts) guard every run. Not built yet: a 30% sector cap.
- **Holdout isolation.** Data after 2022-12-31 is reachable only through `backtest/holdout.py`.
- **Least-privilege workflows.** Default token `contents: read` with per-job permissions, every action pinned to a
  commit SHA, dispatch inputs passed as env vars (never `${{ }}` in `run:`); `tests/test_security.py` enforces it.
- **Config is the source of truth.** `config/paper_slots.yml` defines slots and virtual tests; workflow matrices are
  test-checked against it (`tests/test_slots.py`). `config/budget.yml` defines optional jobs and the research switch.
- **Multi-strategy.** Every style is a `Strategy` with its own `Timeframe` on the same engine;
  `portfolio/allocator.py` splits capital across vetted sleeves.

## Tech stack

Python ≥ 3.11, src layout, packaged with hatchling (`pyproject.toml`). Runtime: `alpaca-py`, `pandas`, `numpy`,
`pyarrow`, `requests`, `python-dotenv`, `pyyaml`. Dev extra: `pytest`, `ruff`, `hypothesis`, `scipy`
(research-only TF-IDF). Optional `ml` extra: `lightgbm`; optional `pdf` extra: `pypdf` (CG-1 only, imported lazily). CI and scheduling: GitHub Actions (private repo, Free plan).

## Repo tooling and layout

| Path | Purpose |
|---|---|
| `.githooks/pre-push` | Runs the doc gate before every push. |
| `scripts/check_docs.py` | Doc gate (CLAUDE.md §2): ISSUES.md every push, ARCHITECTURE.md on structural changes, size caps. |
| `scripts/setup.sh` | Points `core.hooksPath` at `.githooks` (once per clone). |
| `scripts/promote_release.sh` | release.yml's tag-only promote: green record + `last-green` in one atomic push. |
| `scripts/rollback_release.sh` | Move `last-green` back to a commit that has a green release record (refuses others). |
| `scripts/push_paper_reports.sh` | The one commit+push step of every job that writes `paper-reports` (per-path add, backoff, rebase retry, never force). |
| `.claude/settings.json` | `SessionStart` hook: runs `scripts/setup.sh` if hooks are off. |
| `config/paper_slots.yml` | Slots 1–9 (strategy, params, account, key variables, order policy; optional `vehicles` map, unused on paper) and virtual tests. |
| `config/budget.yml` | Optional-job priority list, costs, and the `research_run` switch. |
| `config/expected_bands.json` | Expected-range bands per slot (built by `scripts/build_expected_bands.py`). |
| `.github/workflows/paper-trade.yml` | Weekday pre-open paper run per trading slot, prewarm, virtual forward tests. |
| `.github/workflows/daylab.yml` | Day-trade lab runs (slots 4, 7); essential, never budget-guarded. |
| `.github/workflows/monitor.yml` | After-close self-test, per-slot monitor, lab monitor, budget, combined, dashboard. |
| `.github/workflows/optional.yml` | Optional jobs dispatched by the surplus planner (`intraday` dry runs, `thorough` tests). |
| `.github/workflows/release.yml` | Verifies main pre-market on weekdays / on dispatch / on workflow edits (tests + every slot/lab dry run); moves `last-green` only if all pass. |
| `.github/workflows/research-run.yml` | Venue B for the research runner: read-only `research` job on the research branch, push-only `publish` job. |
| `scripts/research_dispatch.py` | Cloud research engineer's helper (stdlib): local prereg/branch checks, budget pre-check, dispatch + poll research-run.yml, artifact, draft PR; exit 75 = try tomorrow. |
| `ops/routines/research_engineer.md` | The daily cloud routine's prompt and settings (model, schedule, tools, network). |
| `research/QUEUE.md` | The research idea queue (YAML block; rules for picking, adding, removing; `tests/test_research_queue.py`). |
| `ops/launchd/` | launchd plists for the fallback runner (morning, afternoon, evening). |
| `scripts/install_fallback.sh`, `scripts/uninstall_fallback.sh` | Install / remove the launchd fallback agents. |
| `docs/GO_LIVE.md` | Go-live runbook: gates G1–G9, key isolation, capital cap, kill switch. |
| `docs/history/` | Archived history (change logs, done items, full decisions); uncapped. |
| `RESEARCH.md`, `research/` | Knowledge base (`research/README.md`): topics, archive, audits, prereg, results, registries. |
| `reports/` | Committed reports (stress, live readiness, security, quality). |
| `tests/` | pytest suite, incl. `tests/property/` (hypothesis), `tests/replay/` (golden master), `tests/test_security.py` (workflow invariants). |

**Scripts** (`scripts/`; one-shot research runners log trials only with `--log`):

| Group | Scripts |
|---|---|
| Checks (read-only) | `scripts/go_live_status.py` (G1–G9 table → `reports/golive/status.json`), `scripts/check_connection.py` (Alpaca keys), `scripts/check_live_inputs.py` (live = backtest inputs), `scripts/validate_form4_live.py` (Form 4 feed), `scripts/data_crosscheck.py` (Alpaca vs Yahoo: `dev`, `live`, `scan`), `scripts/liquidity_probe.py` |
| Cache and table builders | `scripts/build_data_fixes.py` (`dq1` panels), `scripts/build_stock_inputs.py`, `scripts/build_delisted.py` (`v2` universe), `scripts/build_events.py`, `scripts/build_monitor_reference.py` (`monitor/reference/`), `scripts/build_expected_bands.py` (`config/expected_bands.json`) |
| Rounds 1–8 trials | `scripts/run_strategy_library.py`, `scripts/validation_round1.py`, `scripts/osap_check.py`, `scripts/run_round2.py`, `scripts/round3_trials.py`, `scripts/round4_trials.py`, `scripts/round4_macro_trials.py`, `scripts/round4_lazy_prices.py`, `scripts/lazy_prices_diagnostics.py`, `scripts/round5_trials.py`, `scripts/round5_core_levered.py`, `scripts/round6_crash_only.py`, `scripts/round7_growth.py`, `scripts/bear_markets_oos.py` (R8-BEAR) |
| Robustness and reruns | `scripts/robustness_gates.py`, `scripts/robustness_gates_extra.py`, `scripts/longhist_checks.py`, `scripts/slot_audit.py`, `scripts/rerun_stmom_for_audit.py`, `scripts/rerun_stmom_v2.py`, `scripts/rerun_data_fixes.py` (P9 dq1 reruns) |
| Forward exam (G1) | `scripts/forward_exam.py` (`status` / `verdict` / `review`; reads paper-reports read-only via git archive, writes the verdict log under reports/forward_exam) |
| Reports (live readiness) | `scripts/stress_rehearsal.py` (`reports/stress/`), `scripts/live_readiness_study.py`, `scripts/scaling_playbook.py`, `scripts/tax_analysis.py` (C6), `scripts/outcomes_report.py`, `scripts/levered_tracking_study.py` (slot5), `scripts/smallmid_collar_study.py`, `scripts/execution_vehicle_study.py` |
| Explorations ⚗️ | `scripts/intraday_trials.py`, `scripts/intraday_round2.py`, `scripts/run_e1_lgbm.py`, `scripts/explore_events.py`, `scripts/explore_friday_8k.py`, `scripts/explore_pead_8k.py`, `scripts/explore_13f.py`, `scripts/explore_wiki.py`, `scripts/explore_cef_merger_macro.py`, `scripts/explore_freakonomics_r1.py`, `scripts/explore_geo_leadlag.py`, `scripts/explore_smallmid.py`, `scripts/explore_lowvol_top500.py`, `scripts/explore_sector_rs.py`, `scripts/explore_netiss_smallmid.py`, `scripts/c1_factor_etf.py`, `scripts/explore_d8_diversifier_trend.py`, `scripts/explore_tlt_month_end.py`, `scripts/explore_congress.py` (CG-1), `scripts/p7_return_stacking.py`, `scripts/explore_scv1_smallvalue_tilt.py` (SCV-1) |
