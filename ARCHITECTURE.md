# Architecture

> The **map** of the current structure: overview, one short row per module, data flows, design rules. Detail lives in
> [`docs/architecture/`](./docs/architecture/) (full module rows: `docs/architecture/modules.md`; scripts, repo
> tooling and tech stack: `docs/architecture/tooling.md`; not size-capped) and in docstrings; git history is the
> changelog, old snapshots are in `docs/history/`. Update it on structural changes (CLAUDE.md §2); cap 40,000 chars,
> keep it ≲ 30,000 by putting detail in `docs/architecture/`. `tests/test_architecture_doc.py` checks every
> `src/alpha_bot` module, script and workflow is listed (here or in `docs/architecture/`) and that all paths exist.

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
- **Monitoring and ops**: after-close monitor, tiered alerts, weekly digest, and the Actions
  minute-budget guard. Everything is written to the `paper-reports` branch; no emails or notifications.

## Module map (`src/alpha_bot/`)

One short row per module; the full row text is in [`docs/architecture/modules.md`](./docs/architecture/modules.md)
(add a new module to both). Paths are relative to `src/alpha_bot/`. ⚗️ = exploration or failed research code.

**Core and config**

| Module | Responsibility |
|---|---|
| `__init__.py` | Package marker (version). |
| `config.py` | Paper settings from env/`.env`; `load_live_settings` reads live keys from the process env only. |
| `core/types.py` | Shared types: `Timeframe`, `Account`, `Position`, `OrderRequest`, `TargetWeights`. |

**Data (`data/`)**: every research loader is point-in-time and refuses the holdout.

| Module | Responsibility |
|---|---|
| `data/base.py` | `DataSource` protocol. |
| `data/alpaca.py` | `AlpacaDataSource`: adjusted SIP bars, pickle cache, split-repaired. |
| `data/corporate_actions.py` | Repairs splits Alpaca misses; `KNOWN_BAR_PATCHES` for hand-checked bar defects. |
| `data/benchmark.py` | Total-return SPY benchmark. |
| `data/crosscheck.py` | Alpaca vs Yahoo price validation (research audit + daily held-symbol check). |
| `data/bulk.py` | `BulkBars`: batched daily downloads, grow-only cache. |
| `data/universe.py` | Survivorship-aware month-end top-N universe (`dq1` fixed copy when built). |
| `data/panel_fixes.py` | Research-only `dq1` data fixes for the universe panels. |
| `data/delisted.py` | Dead tickers from SEC Forms 3/4/5 (`v2` universe). |
| `data/minute.py` | `MinuteBars`: 1-minute SIP bars, DEV only. |
| `data/session_bars.py` | 23/5 guard: daily open from the SIP trade tape; fix flag (off). |
| `data/longhist.py` | Pre-2016 daily history (Yahoo TR, T-bill `CASH`, `VIX`). |
| `data/deephist.py` | 1926→2022 monthly proxies for the deep-history check. |
| `data/levered.py` | Synthetic + actual leveraged-ETF series (R7-1). |
| `data/riskfree.py` | Daily 3-month T-bill returns. |
| `data/alfred.py` | ALFRED macro vintages. |
| `data/edgar.py` | SEC fundamentals keyed by filing date; Form 4 trades. |
| `data/edgar_search.py` | EDGAR form index, full-text search, filing text. |
| `data/edgar_filings.py` | FWD-AI-1/2 filing packets for the AI-analyst routines. |
| `data/fed_docs.py` | FWD-FED-1 FOMC document packets. |
| `data/top100.py` | FWD-AI-1 top-100 US universe (quarterly CSV) + its paired FWD-AI-2 next-400 in one run; `--check` pairing. |
| `data/borrow_fees.py` | Forward archive of IBKR stock-loan fees (fail-soft). |
| `data/ssga_shares.py` | SPDR shares outstanding, DEV-clipped (EFR-1). |
| `data/forward_archive.py` | G5 forward archive: FINRA short volume, Form 144, SPDR shares. |
| `data/rule605.py` | Monthly archive of Alpaca's SEC Rule 605 summaries + bp/side reader (live-cost reference). |
| `data/events.py` | EDGAR event table (13Ds, red flags), DEV only. |
| `data/comment_letters.py`, `data/fomc_dates.py` | CL-1 comment letters; FOMC dates + cycle week. DEV only. |
| `data/stock_inputs.py` | Month-end point-in-time panels for the stock strategies. |
| `data/share_counts.py` | Sanity checks for SEC share counts. |
| `data/xlsx.py` | Dependency-free `.xlsx` reader. |
| `data/live.py` | Live bars and cached live top-N universe (`AlpacaLiveData`). |
| `data/live_inputs.py` | Live fundamentals for the paper engine. |
| `data/form4_live.py` | Live Form 4 insider trades. |
| `data/live_13d.py` | Forward-only activist 13D events (SM-1). |
| `data/daylab_data.py` | Day-lab market data (IEX close windows, auction prints). |
| `data/cache_format.py` | Cache format marker; foreign caches are moved aside. |
| ⚗️ exploration data | `data/filing_text.py` (Lazy Prices), `data/text_peers.py` (X1), `data/hype_text.py` (X2), `data/geo.py` (FR-X4), `data/ff49.py` (TM-1), `data/thirteenf.py` (13F), `data/wikiviews.py` (XWIKI), `data/cef.py` (X-CEF), `data/merger_deals.py` (X-MA), `data/merger_breaks.py` (X-MA-H), `data/macro_predictors.py` (X-MM), `data/congress.py` (CG-1). |

**Backtest and research harness (`backtest/`, `research/`)**

| Module | Responsibility |
|---|---|
| `backtest/__main__.py` | CLI: one strategy vs SPY. |
| `backtest/engine.py` | Bar-by-bar backtester: decide at close t, fill at open t+1, costs on. |
| `backtest/vector.py` | Fast cross-sectional engine, same timing. |
| `backtest/intraday.py` | Minute-bar backtester (flat every night). |
| `backtest/costs.py` | Per-name cost model for small/mid caps. |
| `backtest/delisting.py` | Delisting haircuts. |
| `backtest/research.py` | DEV harness: `run_dev`, sweeps, walk-forward, trial registry, DSR. |
| `backtest/periods.py` | Pre-DEV windows (`run_predev`). |
| `backtest/validation.py` | Hansen SPA, PBO, Harvey-Liu, Carver speed limit. |
| `backtest/holdout.py` | **The only** holdout path; flag-gated and logged. |
| `backtest/events.py` | Event-study harness (DEV only). |
| `backtest/xsection.py` | Cross-sectional evaluation (IC, quintiles). |
| `backtest/academic.py` | OSAP / Ken French portfolio returns. |
| `backtest/monthly_proxy.py` | Monthly proxy of the core rules (1970–1992). |
| `backtest/stress.py` | Crash rehearsals (`reports/stress/`). |
| `backtest/leverage.py` | ⚗️ Levered-portfolio simulation. |
| `backtest/small_account.py` | Small-account simulator under broker constraints. |
| `backtest/small_account_fidelity.py` | $500–$1,000 fidelity check on a slot's paper record (GO_LIVE_PLAN T4g). |
| `backtest/tax.py`, `backtest/tlh.py` | After-tax ledger; tax-loss-harvesting simulator (research only). |
| `backtest/outcomes.py` | Investor-outcome distributions. |
| `backtest/bear_episodes.py` | Bear/correction dating and crash metrics. |
| `research/__init__.py` | Package marker for the research tooling. |
| `research/prereg.py` | Pre-registration parser and validator. |
| `research/runner.py` | Autonomous research runner. |
| `research/ai_scores.py`, `research/fed_scores.py` | FWD-AI-1 / FWD-FED-1 score schemas, validators, point-in-time signals. |
| `research/forward_exam.py` | Paper forward exam FX-2026-11 evaluator. |
| `scripts/forward_bench.py` | FWD-BENCH forward-test evaluator (status, look 1 KILL-only, single-shot verdict). |
| `research/event_log.py` | FWD-EVENTS forward log. |

**Strategies (`strategies/`)**: subclass `Strategy` or `SignalStrategy` and register by name.

| Module | Responsibility |
|---|---|
| `strategies/base.py` | `Strategy` ABC and `@register`. |
| `strategies/signal.py` | `SignalStrategy`, `@register_signal`, `scores_to_weights()`. |
| `strategies/builtin.py` | `buy_and_hold` (slot9 control), `trend_sma`. |
| `strategies/smoke.py` | `momentum_12_1` smoke test. |
| `strategies/ai_tilt.py`, `strategies/fed_dial.py` | FWD-AI-1 and FWD-FED-1 virtual strategies. |
| `strategies/library.py` | Round 1: `quality_core` (slot3), `spy_voltarget` (slot1), others. |
| `strategies/round2.py` | R2-1 `stmom_top500_long`, R2-2 (failed). |
| `strategies/round3.py` | R3-1, R3-2 trend sleeves (`EtfTrendSleeve.trend_position` = the swappable on/off rule). |
| `strategies/round4.py` | C2 `b1_gold`, R4-1 `core_portfolio` (slot8). |
| `strategies/round7.py` | R7-1 `core_growth` (slot5). |
| `strategies/superbot.py` | `superbot_core` / `superbot_growth` (SB-3, slot2). |
| `strategies/fwd_mf.py` | ⚗️ FWD-MF `superbot_growth_mf` (SB-3 + 20% DBMF sleeve; forward-only virtual twin, prereg `fwd_mf_2026-12`). |
| `strategies/fwd_ens.py` | ⚗️ FWD-ENS `exam_ensemble` (1/3 each of B1, core, growth, reset at month-ends; forward-only virtual, prereg `fwd_ens_2026-12`). |
| `strategies/robustness.py` | R4-1 robustness-gate builders. |
| `strategies/smallmid.py` | SM-1 `smallmid_composite` (slot6). |
| ⚗️ failed or exploration | `strategies/round4_macro.py`, `strategies/round4_text.py`, `strategies/round5.py`, `strategies/round6.py`, `strategies/stacking.py`, `strategies/intraday.py`, `strategies/ml.py`, `strategies/freakonomics.py`, `strategies/explore_special.py`, `strategies/merger_hold.py`, `strategies/explore_geo.py`, `strategies/explore_pead.py`, `strategies/explore_lowvol.py`, `strategies/explore_sector_rs.py`, `strategies/etf_flow_reversal.py`, `strategies/explore_roni.py`, `strategies/explore_theme_mom.py`, `strategies/explore_eap.py`, `strategies/tmb_investable.py`, `strategies/factor_etf.py`, `strategies/explore_diversifier.py`. |
| ⚗️ research queue | `strategies/rq_mom_qqq.py`, `strategies/rq_core_lag1.py`, `strategies/rq_core_tranche.py`, `strategies/rq_core_turn.py` (FWD-TURN `core_turn`), `strategies/rq_halloween_postpub.py`, `strategies/rq_r31_iwm.py`, `strategies/rq_gem_dual_mom.py`, `strategies/rq_country_mom.py`, `strategies/rq_ni_quarterly.py`, `strategies/rq_comment_letters.py`, `strategies/rq_ns1_mac5_tilt.py`, `strategies/rq_news_veto.py`, `strategies/rq_ns3_shock_freeze.py`, `strategies/rq_lottery_veto.py`, `strategies/rq_fomc_cycle.py`, `strategies/rq_b1_downside_vol.py` (B1 with a downside-volatility estimator, research only). |

**Machine learning (`ml/`)** ⚗️: `ml/features.py` (E1 feature panel), `ml/ranker.py` (LightGBM walk-forward ranker).

**Risk, portfolio, reports**

| Module | Responsibility |
|---|---|
| `risk/manager.py` | `RiskManager`: final gate (caps, no shorts, `kill()`). |
| `portfolio/allocator.py` | Combines sleeve weights; `PortfolioStrategy`. |
| `portfolio/deployments.py` | Deployment registry `research/deployments.csv`. |
| `reports/metrics.py` | Metrics vs the benchmark. |

**Execution (`execution/`)**: paper; the live path is built but INACTIVE (locks in `execution/live_locks.py`). Every
order path goes through `ExecutionBroker`.

| Module | Responsibility |
|---|---|
| `execution/base.py` | `Broker` / `ExecutionBroker` protocols. |
| `execution/alpaca_broker.py` | `AlpacaBroker`: paper, paced, idempotent ids. |
| `execution/fake.py` | Fakes for offline tests and drills. |
| `execution/alpaca_live.py` | `AlpacaLiveBroker` (only from a `LiveAuthorization`). |
| `execution/live_locks.py` | The live locks (incl. L5 the go-live table / play-money exception) → `LiveAuthorization`. |
| `execution/live_gate.py` | Keyless pre-flight of live-trade.yml (every lock but the keys). |
| `execution/live_rehearsal.py` | Read-only live rehearsal on a paper key (locks, engine dry run, monitor, shadow). |
| `execution/live_mode.py` | `--live` mode: locks first, hard caps, per-order gate. |
| `execution/circuit_breaker.py` | Live catastrophic-loss breaker. |
| `execution/live.py` | `LiveEngine` + CLI: the daily pre-open paper run per slot. |
| `execution/postopen.py` | Post-open pass rules. |
| `execution/rebalance.py` | Pure `plan_rebalance` (OPG whole shares + fractional `day` legs). |
| `execution/orders_policy.py` | Collared limit vs market-on-open policy. |
| `execution/safeguards.py` | Bug safeguards: data integrity, pre-trade, turnover, reconciliation, idempotency. |
| `execution/corpactions.py` | Corporate actions on held symbols. |
| `execution/shadow.py` | Paper shadow test vs the simulator. |
| `execution/costlog.py` | Per-order cost log vs the model. |
| `execution/telemetry.py` | Execution telemetry (observation only). |
| `execution/state.py` | Per-strategy JSON state; fail closed on corruption. |
| `execution/report.py` | Daily slot report. |
| `execution/slots.py` | Parses `config/paper_slots.yml`. |
| `execution/vehicles.py` | Signal → traded symbol map (go-live only). |
| `execution/virtual.py` | Virtual forward tests on live data. |
| `execution/tlh_swap.py` | FWD-TLH tax-loss-harvesting swap adapter (virtual only). |
| `execution/daylab.py` | Day-trade labs (slots 4, 7). |

**Monitoring (`monitor/`)**

| Module | Responsibility |
|---|---|
| `monitor/__init__.py` | Package docstring: tiers, heartbeat, drift, digest. |
| `monitor/__main__.py` | CLI. |
| `monitor/run.py` | Daily per-slot monitor run after the close. |
| `monitor/selftest.py` | `TRADING_CRITICAL` self-test set. |
| `monitor/records.py` | Reads the `paper-reports` layout. |
| `monitor/heartbeat.py` | Dead-man and after-close broker checks. |
| `monitor/verdict.py` | One verdict per slot and session: could it trade? LOG `session_not_traded`, never a hold. |
| `monitor/equity_log.py` | Fills `equity_log` rows a missed / aborted run left out; LOG `equity_log_gap`. |
| `monitor/drift.py` | Implementation and model drift. |
| `monitor/tiers.py` | Alert tiers HALT_SAFE / DEGRADE / LOG and lifecycle. |
| `monitor/flags.py` | Flag files shared with the engine. |
| `monitor/digest.py` | Weekly plain-English one-pager. |
| `monitor/combined.py` | Root `health.json` and the weekly digest over all slots (+ the LIVE account's section). |
| `monitor/live.py` | LIVE account monitor on `live-reports` (paper checks + live-only checks); no-op without config/live.json. |
| `monitor/live_shadow.py` | GO_LIVE Part G live-vs-simulator shadow test: daily gap, attribution, D1/D2 bar. |
| `monitor/bands.py` | Expected-range bands vs the bootstrap fan. |
| `monitor/paper_adjust.py` | Paper-vs-live measurement (observation only). |
| `monitor/after_tax.py` | After-tax value if sold today, per slot and vs SPY (observation only). |
| `monitor/crosscheck.py` | LOG check: held symbols vs Yahoo. |
| `monitor/bar_guard.py` | LOG check `daily_bar_23x5`: daily open vs trade tape, from 2026-12-07. |

**Ops (`ops/`)**: standard library only; runs inside Actions, launchd or cloud routines.

| Module | Responsibility |
|---|---|
| `ops/__init__.py` | Package docstring. |
| `ops/budget.py` | Actions minute-budget guard and surplus planner. |
| `ops/fallback.py` | Mac launchd fallback runner (dispatch first, then run locally). |
| `ops/cloud_dispatch.py` | The dispatch check from a cloud routine. |
| `ops/gh_block.py` | Detects GitHub refusing to start jobs (billing block): no dispatch, Mac release. |
| `ops/merge_scores.py` | Merges valid score-only routine PRs. |
| `ops/golive.py` | Read-only GO_LIVE gates G1–G9. |
| `ops/golive_plan.py` | GO_LIVE_PLAN decision table: exam verdicts → one action (book or SPY, $1k, ladder). |
| `ops/drill.py` | Monthly GitHub-off rehearsal judges (L5); `scripts/resilience_drill.py`. |
| `ops/release.py` | Release pointer (`last-green`). |
| `ops/precheck.py` | Keyless no-op gates (fail open). |
| `ops/lease.py` | Per-slot lease on paper-reports. |

## Data flows

Archived flow detail (diagrams as of 2026-11-02/13, not maintained): [2026-11-02](./docs/history/architecture-detail-2026-11-02.md), [2026-11-13](./docs/history/architecture-detail-2026-11-13.md).

### Research

Research data flow (loaders, panels, engines, registry, validation; survivorship limits): [archived detail](./docs/history/architecture-detail-2026-11-02.md#research)

### Autonomous research runner (`research/runner.py`, `.github/workflows/research-run.yml`)

Runner flow (venues A/B, the daily cloud research engineer, prereg checks, data providers, results; no holdout, RESEARCH_ONLY lock): [archived detail](./docs/history/architecture-detail-2026-11-02.md#autonomous-research-runner-researchrunnerpy-githubworkflowsresearch-runyml)

### Verified release (`.github/workflows/release.yml`, `ops/release.py`)

```
weekday 07:15 UTC / dispatch / push editing .github/workflows ─► concurrency `release` (never cancels a run)
  ├─ workflows (push runs only): workflow-structure tests (never budget-skipped)
  ├─ tests: released / rollback hold / docs- or score-only? ─► budget guard ─► parse, ruff, pytest
  │    └─► dryrun (a step per slot/lab, own keys + copy) / rest (virtual, combined)
  └─► promote (ALL succeeded, ref = main): scripts/promote_release.sh ─► one atomic tag push:
        refs/tags/release/history/<UTC>-run<id> (append-only record) + last-green (force-moved, tags only)
trading job (paper-trade, daylab, monitor, optional; Mac fallback): checkout ─► release.py resolve
  (git ls-remote: last-green with a record ─► else newest record ─► else main + LOG alert)
  ─► checkout THAT sha (code + config/) ─► run ─► release/used/<job>.json on paper-reports ─► health.json `release`
rollback: scripts/rollback_release.sh <sha> (must have a record) ─► last-green moved back, "rollback:" hold
  (only a workflow_dispatch promotes again; back to the newest record = "repromote", no hold)
```

Code, `config/` and dependencies follow the release (state stays on `paper-reports`; workflow YAML is always main's,
read at trigger time: keep it thin and release-compatible; older code refuses newer-schema state): every install is
`scripts/pip_install.sh` from the checked-out commit (hash-locked `requirements.txt` / `requirements-dev.txt`) and
caches carry a format marker (`data/cache_format.py`), so a rollback rolls back packages, never reads a newer cache.
Same-day visibility: LOG `release_hold` (the tag's `rollback:` annotation, in each job record) and `release_failed`
(newest release.yml run's outcome in `ops/budget.json`) in `health.json` → `release`.

### Live paper trading (`.github/workflows/paper-trade.yml`)

Engine flow (dispatched morning + post-open runs, a job per slot; 12:50 backup cron gated, reconcile, data checks, never-borrow clip, orders, shadow, virtual): [archived detail](./docs/history/architecture-detail-2026-11-02.md#live-paper-trading-githubworkflowspaper-tradeyml)

The engine reads `state/<slot>/HALT_SAFE|DEGRADE` (stop after the order checks, status `held`) and `RESYNC`
(trade toward the current target on the next run, reason `resume`).

### Day-trade labs (`.github/workflows/daylab.yml`, slots 4 and 7)

Lab flow (crons, exits, entries, fill measurement, multi-night lots, replay golden file): [archived detail](./docs/history/architecture-detail-2026-11-02.md#day-trade-labs-githubworkflowsdaylabyml-slots-4-and-7)

Entry venue on paper (2026-11-03, `paper_close_style: day_limit_late`: one late marketable `day` limit per sleeve): [archived detail](./docs/history/architecture-detail-2026-11-13.md#lab-entry-venue)

### Monitoring (`.github/workflows/monitor.yml`, weekdays 21:30 UTC)

Jobs: `selftest` gate ─► `slots` (a step per slot/lab: own keys, worktree, push) ─► `combined`. Monitor flow
(self-test, per-slot checks, tiers and flags, lab monitors, budget, combined health; tier clearing rules): [archived detail](./docs/history/architecture-detail-2026-11-02.md#monitoring-githubworkflowsmonitoryml-weekdays-2130-utc)

### Actions minute budget (`ops/budget.py`, `config/budget.yml`)

Budget flow (Actions API → `ops/budget.json` → tier; guarded vs essential jobs, `tests/test_budget.py` classes every job): [archived detail](./docs/history/architecture-detail-2026-11-02.md#actions-minute-budget-opsbudgetpy-configbudgetyml)

Account-wide (2026-12-14): the 2,000 minutes are shared by every private repo on Jeff's account. `refresh_others`
reads the other repos' runs/jobs with the `ACCOUNT_ACTIONS_TOKEN` secret (passed only to the guard steps), caches
them under `others` in `ops/budget.json`, and `summarize` reports `used` as the account total (`used_own`,
`used_other_repos`, `other_repos`), projecting the others at their month-to-date pace. The token is optional: without it the
others are `estimated` at `OTHER_REPOS_ALLOWANCE` (500 min/month, env `BUDGET_OTHER_REPOS_MINUTES`) spread evenly over
the calendar month, tiers unchanged. A set token that can't read a repo = blind = tier capped at AMBER. `BUDGET_ACCOUNT_REPOS` (comma list, or `none`) overrides the repo list.

Gates (`ops/precheck.py`, 2026-11-03; keyless no-op gates, fail open): [archived detail](./docs/history/architecture-detail-2026-11-13.md#gates)

### Local fallback (`ops/fallback.py`, launchd on Jeff's Mac)

Fallback flow (launchd phases morning / postopen / afternoon / evening; `close` added 2026-11-03 for the labs' paper late
day-limit entries, 15:53 ET, dispatch 15:46–15:49, release pick, GitHub-trace plan, retries, no duplicate orders): [archived detail](./docs/history/architecture-detail-2026-11-02.md#local-fallback-opsfallbackpy-launchd-on-jeffs-mac)

Forward-data archives on the Mac (2026-12-22; Actions billing-blocked since 12-16): the evening phase also runs monitor.yml's fail-soft combined-job archive steps (`ARCHIVE_STEPS`: borrow fees, FINRA / Form 144 / ETF shares, options and the event log with slot4's pair as `ALPACA_DATA_*`), only after the monitors are pushed, each present/absent by its own paper-reports file, never in the phase's exit code; plus a capped FINRA / Form 144 catch-up (`archive:backfill`, ≤ 8 days a run, 30-day window).

Dispatch first (2026-11-02): launchd `dispatch` asks GitHub to run a missing job before the Mac runs it itself (gate, windows, double-run safety): [archived detail](./docs/history/architecture-detail-2026-11-13.md#dispatch-first)

Night prewarm (2026-12-01): launchd `prewarm` (00:20 PT = 03:20 ET, weekdays; acts on month-edge session nights only)
─► `fallback prewarm` ─► each stock slot's engine `--dry-run` on an empty scratch state in `run/<slot>` (the Mac's own
cache, read by its morning job), one slot at a time, that slot's keys only. Never trades or pushes. Stock-slot engine
runs share one bound, `STOCK_ENGINE_TIMEOUT_MIN` (paper-trade engine + prewarm steps, release dry runs, fallback).

Score merge: launchd `merge-scores` (16:45/22:40/23:10 PT) ─► open `research/{fed-scores,ai-scores,ai-scores-next400}-<date>`
PRs ─► API diff vs merge base + file bytes ─► validator from the clone (`last-green`) ─► `PUT .../merge` at that sha.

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

## Tech stack and repo tooling

Python ≥ 3.11, src layout, hatchling (`pyproject.toml`), hash-locked `requirements.txt` / `requirements-dev.txt`;
CI and scheduling on GitHub Actions (private repo, Free plan). Full stack, the repo tooling table and every script
by group: [`docs/architecture/tooling.md`](./docs/architecture/tooling.md). The anchors:

| Path | Purpose |
|---|---|
| `.githooks/pre-push`, `scripts/check_docs.py` | Doc gate (CLAUDE.md §2). |
| `.githooks/pre-commit`, `scripts/prune_issues.py` | Self-pruning ISSUES.md. |
| `config/paper_slots.yml` | Slots 1–9 and the virtual forward tests (e.g. FWD-LEAN `fwd_lean_sb3`, a `funds`-only twin of SB-3; FWD-TURN `fwd_turn_core`, the core with a dynamic trend rule; FWD-MF `fwd_mf_sb3`, SB-3 with a 20% DBMF base sleeve; FWD-TLH `fwd_tlh_spy` / `fwd_tlh_spy_plain`, tax-loss harvesting vs plain SPY; FWD-ENS `fwd_ens_exam`, 1/3 each exam book): the source of truth. |
| `config/budget.yml` | Optional jobs, costs, the `research_run` switch. |
| `.github/workflows/paper-trade.yml` | Pre-open + post-open paper run per slot, virtual tests. |
| `.github/workflows/daylab.yml` | Day-trade labs (slots 4, 7). |
| `.github/workflows/monitor.yml` | After-close self-test, monitors, budget, combined health. |
| `.github/workflows/release.yml` | Verifies main; moves `last-green` only if all pass. |
| `.github/workflows/branch-check.yml` | Lint + full tests on every code push to a non-main branch (no secrets; guarded as `manual`), so a PR shows red before merge. |
| `.github/workflows/optional.yml` | Surplus-planner jobs. |
| `.github/workflows/research-run.yml` | Research runner venue B. |
| `.github/workflows/live-trade.yml` | LIVE run, INACTIVE until config/live.json + every lock (GO_LIVE switch-on checklist). |
| `ops/routines/` | Claude cloud-routine prompts (research engineer, AI analyst, Fed reader, cloud dispatcher). |
| `ops/launchd/` | Mac fallback launchd plists. |
| `docs/GO_LIVE.md` | Go-live runbook. |
| `docs/architecture/` | Architecture detail (this file's overflow). |
| `docs/history/` | Archived history; uncapped. |
| `RESEARCH.md`, `research/` | Knowledge base. |
| `tests/` | pytest suite (property, replay, security invariants). |
