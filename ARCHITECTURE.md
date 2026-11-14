# Architecture

> The **current** structure only, one line per module; detail lives in docstrings, and git history is the
> changelog. Update it on structural changes (rules: CLAUDE.md §2); cap 40,000 chars, warning above 32,000.
> `tests/test_architecture_doc.py` checks every `src/alpha_bot` module and script is listed and all paths exist.
> Archived: the pre-2026-11-01 detailed text in
> [`docs/history/architecture-detail-2026-11-01.md`](./docs/history/architecture-detail-2026-11-01.md), the old
> change logs in [`docs/history/architecture-changelog-2026.md`](./docs/history/architecture-changelog-2026.md).
> Six data-flow diagrams (research, runner, labs, monitoring, budget, fallback): `docs/history/architecture-detail-2026-11-02.md`.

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
| `data/edgar_filings.py` | FWD-AI-1/2: new 8-K 2.02 / 10-Q / 10-K filings per universe since a date → capped section packets for the AI-analyst routines (`--kinds earnings_release`: next-400). |
| `data/fed_docs.py` | FWD-FED-1: new FOMC statements, press-conference transcripts (PDF, `pdf` extra) and minutes from the Fed's RSS feed, packets with the prior statement as context. |
| `data/top100.py` | FWD-AI-1 universe: top-100 domestic-filer US stocks by market cap, `research/universe/top100_us_<date>.csv` (quarterly); `--exclude` → FWD-AI-2 `next400_us_<date>.csv` (ranks 101–500). |
| `data/borrow_fees.py` | Forward archive (`borrow-fee-veto`): IBKR's public US stock-loan file (FTP, stdlib, fail-soft) → common stocks' fee/rebate/available + file timestamp, paper-reports `data/forward/borrow_fees/<asof>.csv.gz` (monitor). |
| `data/events.py` | EDGAR event table (activist 13Ds, red flags) keyed by acceptance time, DEV only. |
| `data/comment_letters.py`, `data/fomc_dates.py` | CL-1 UPLOAD/CORRESP dated by EDGAR dissemination day; FOMC meetings 1993–2022 + cycle week. DEV only. |
| `data/stock_inputs.py` | Month-end point-in-time signal panels for the stock strategies (`strategies/library.py`). |
| `data/filing_text.py` | ⚗️ Lazy Prices 10-K text similarity data (signal data only, holdout-guarded). |
| `data/text_peers.py` | ⚗️ X1: Item 1 TF-IDF text peers outside the firm's SIC-2. |
| `data/hype_text.py` | ⚗️ X2: buzzword density in 10-K text and real-investment growth. |
| `data/geo.py` | ⚗️ Point-in-time HQ location from 10-K headers and a ZIP → CBSA crosswalk (FR-X4). |
| `data/ff49.py` | ⚗️ Fama-French 49 industries from SIC (French's `Siccodes49`; TM-1). |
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
| `data/cache_format.py` | Format marker for `data/cache/{live,daylab}`: a cache written by another format or pandas/numpy is moved aside, never read. |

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
| `backtest/tlh.py` | Tax-loss-harvesting simulator (own daily loop, substitute pairs, flat rates); research only. |
| `backtest/outcomes.py` | Investor-outcome distributions (stationary bootstrap, alpha haircut); report only. |
| `backtest/bear_episodes.py` | Ex-post bear/correction dating and per-episode crash metrics. |
| `research/__init__.py` | Package marker for the autonomous research tooling. |
| `research/prereg.py` | Parses and validates a pre-registration's YAML front-matter (schema v1, ≤ 3 free params, no holdout). |
| `research/runner.py` | Autonomous research runner: runs a committed prereg end to end, logs trials, gates, writes `research/results/`. |
| `research/ai_scores.py` | FWD-AI-1 score rows: strict schema (rubric v1.0), validator, append-only `research/ai_scores/<date>.jsonl`, point-in-time company score with decay. |
| `research/fed_scores.py` | FWD-FED-1 score rows: strict schema (rubric v1.0), validator, append-only `research/fed_scores/<date>.jsonl`, 21-day point-in-time signal, P1 events. |
| `research/forward_exam.py` | Paper forward exam FX-2026-11 evaluator (`research/prereg/forward_exam_2026-11.md`): rules A/B/C, verdict timing, reviews, control void, audit check, append-only verdict log; forward data only. |

**Strategies (`strategies/`)**: subclass `Strategy` or `SignalStrategy` and register by name.

| Module | Responsibility |
|---|---|
| `strategies/base.py` | `Strategy` ABC and the `@register` registry. |
| `strategies/signal.py` | `SignalStrategy` for the vector engine, `@register_signal`, `scores_to_weights()`. |
| `strategies/builtin.py` | `buy_and_hold` (benchmark, slot9 control) and `trend_sma`. |
| `strategies/smoke.py` | `momentum_12_1` pipeline smoke test (not a candidate). |
| `strategies/ai_tilt.py` | FWD-AI-1 virtual: `top100_capweight` (10% cap, monthly) and `ai_tilt_top100` (±50% cap-weight tilt by AI-analyst scores known before each decision); FWD-AI-2: `next400_capweight` / `ai_tilt_next400` (earnings-release scores of the next-400 routine), diagnostics `ai_tilt_top100_h3` (3-month signal mean) and `ai_quintile_top100` (q5/q1 legs). |
| `strategies/fed_dial.py` | FWD-FED-1 virtual `spy_voltarget_fed`: B1 exposure × (1 + 0.5 s), capped to [0, 1], s = Fed-reader signal known before each close. |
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
| `strategies/superbot.py` | SB super-bot combinations: `superbot_core` (core + SCV tilt + C2 gold sleeve) and `superbot_growth` (`CoreGrowth` on that base); composition only. |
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
| `strategies/explore_roni.py` | ⚗️ RONI-1 `roni_method` (Investing 101 deck, steps 3–7). |
| `strategies/explore_theme_mom.py` | ⚗️ TM-1 `industry_mom_top500`, `mom12_1_volscaled_top500`. |
| `strategies/explore_eap.py` | ⚗️ EAP-1 `eap_8k_window` (earnings-announcement premium on predicted 8-K dates). |
| `strategies/factor_etf.py` | ⚗️ C1 `factor_etf_blend`: equal-risk QUAL/USMV/MTUM blend. |
| `strategies/explore_diversifier.py` | ⚗️ D8 diversifier-first trend sleeve. |
| `strategies/rq_mom_qqq.py` | ⚗️ Research queue MOM-QQQ `qqq_voltarget`: the frozen B1 rule on QQQ. |
| `strategies/rq_core_lag1.py` | ⚗️ Research queue CORE-LAG1 `core_lag1`: the R4-1 core executed one session late. |
| `strategies/rq_core_tranche.py` | ⚗️ Research queue CORE-TRANCHE `core_tranche`: the core with a 4-tranche trend sleeve. |
| `strategies/rq_halloween_postpub.py` | ⚗️ Research queue HALLOWEEN-POSTPUB `halloween_postpub`: SPY Nov–Apr, T-bills May–Oct. |
| `strategies/rq_r31_iwm.py` | ⚗️ Research queue R31-IWM `r31_iwm` (frozen R3-1 on IWM) and the `symbol_buy_hold` comparator. |
| `strategies/rq_gem_dual_mom.py` | ⚗️ Research queue GEM-DUAL-MOM `gem_dual_mom`: Antonacci's Global Equity Momentum. |
| `strategies/rq_country_mom.py` | ⚗️ Research queue COUNTRY-MOM `country_mom`: top 3 of 8 markets by 12-1 momentum, cash filter. |
| `strategies/rq_ni_quarterly.py` | ⚗️ Research queue NI-Q `ni_quarterly`: net-issuance top 50 of the top 500, quarterly; loads the DEV panel. |
| `strategies/rq_comment_letters.py` | ⚗️ CL-1: next-open event exit/avoid overlay on EW top-500 and A1. |
| `strategies/rq_ns1_mac5_tilt.py` | ⚗️ NS-1 `ns1_mac5_tilt`(`_vix`): SPY/cash 0.7–1.0 tilt on the MAC(5) 5-day reversal. |
| `strategies/rq_news_veto.py` | ⚗️ NS-2: 60-session veto on A1 after a ≤ −5% 8-K day (FAIL). |
| `strategies/rq_ns3_shock_freeze.py` | ⚗️ NS-3 `spy_voltarget_shockfreeze`: B1 with a 5-session no-de-risk floor after a SPY shock day. |
| `strategies/rq_lottery_veto.py` | ⚗️ LOT-1: cap-weighted universe minus top-decile MAX5/ST. |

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
| `execution/alpaca_broker.py` | `AlpacaBroker`: paper only, paced (`RequestPacer`, ≤ 170 req/min), jittered retries, idempotent ids (client-id look-up after any rejection); refuses orders under `ALPHA_BOT_RESEARCH_ONLY=1`. |
| `execution/fake.py` | `FakeBroker` / `FakeData` for offline tests and failure drills (`margin_multiplier=` reservation model, `api=ApiModel` 429 + latency, `FakeTradingClient`). |
| `execution/live.py` | `LiveEngine` + CLI: daily pre-open paper run per slot (strategy → vehicle map → corporate actions → safeguards → rebalance → buying-power clip → orders → report); `--phase postopen` completes legs the auction left unfilled (sells then buys, day limits capped at the original collar, spread guard on wide IEX quotes); kill switch fails closed. A `vehicles` map trades a substitute symbol after the decision. |
| `execution/postopen.py` | Post-open pass rules, stdlib only (due whenever the morning sent legs): ET window [open + 5, 11:00), `blocker(state)` eligibility, `gate` CLI for the workflow step. |
| `execution/rebalance.py` | Pure `plan_rebalance`: targets + positions → OPG whole-share + `day` fractional legs (sells first, buys budgeted against them). |
| `execution/orders_policy.py` | Pure protective order policy: collared limit orders vs market-on-open. |
| `execution/safeguards.py` | Bug safeguards: data integrity, pre-trade validation, turnover, reconciliation, idempotency. |
| `execution/corpactions.py` | Corporate actions on held symbols (pure): dead positions, split ex-date freeze, paper's split ledger (shares owed) and the planners' live-equivalent view. |
| `execution/shadow.py` | Paper shadow test: fills and equity vs the simulator; `plan_engine_legs` = the engine's plan → collar → never-borrow clip and `plan_postopen_legs` = the post-open pass (`postopen_limit`: current-price collar capped at the original), both shared with `small_account` (the simulators keep the real-auction model). |
| `execution/costlog.py` | Per-order cost log: real paper fills vs the modeled cost (slots with `cost_log: true`). |
| `execution/telemetry.py` | Execution telemetry, every slot (observation only): quote/timestamps/resizes at submission → `reports/<slot>/execution.json`; fill + official-open join (monitor after the close, else next run) → `reports/<slot>/execution.csv` and `reports/<slot>/fill_explanations_needed.md`, `health/<slot>.json` `execution`. |
| `execution/state.py` | Per-strategy JSON state, written atomically. |
| `execution/report.py` | Daily report `reports/<slot>/YYYY-MM-DD.{md,json}`. |
| `execution/slots.py` | Parses and validates `config/paper_slots.yml` (`Slot`, `VirtualSpec`, `SlotsConfig`); a virtual entry's `max_missing` (≤ 5% of its symbols) lets the runner proceed when that many symbols lack a bar (FWD-AI-2 next-400). |
| `execution/vehicles.py` | Pure signal → traded symbol map (`vehicles:` slot option, go-live only): validation, run-time fallback, transitions, `--vehicles-preview` text. |
| `execution/virtual.py` | Virtual forward tests: strategies without an account, simulated on live data (the ledgers listed in `config/paper_slots.yml`: FWD-0 funds, SCV-1, C2, SB-2/SB-3, queue PASSes, FWD-AI-1/2, FWD-FED-1, slot5 `financing_gap`). |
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
| `monitor/dashboard.py` | Phone dashboard `DASHBOARD.md` + per-account SVG trend lines on `paper-reports`; optional "Road to real money" from `reports/golive/status.json`; "Today" section first. |
| `monitor/bands.py` | Expected-range bands: where each slot's live metrics sit vs its pre-2023 bootstrap fan. |
| `monitor/paper_adjust.py` | Paper-vs-live measurement for every slot (observation only): dividends, live fees, splits, auction expiries → `reports/paper_adjust/<slot>.json` (raw / `ca_adjusted` / `adjusted`); read by combined, bands, dashboard. |
| `monitor/crosscheck.py` | LOG check `data_crosscheck`: held symbols vs Yahoo after the close (≤ 20 s), `reports/monitor/<slot>/crosscheck.csv`. |

**Ops (`ops/`)**: standard library only; runs inside Actions or launchd.

| Module | Responsibility |
|---|---|
| `ops/__init__.py` | Package docstring. |
| `ops/budget.py` | GitHub Actions minute-budget guard (2,000 min/month), surplus planner, `ops/budget.json`. |
| `ops/fallback.py` | Local fallback runner on Jeff's Mac: `dispatch` first asks GitHub (workflow_dispatch) to run a job whose cron didn't fire; `run` runs it locally only when GitHub's run left no trace by the deadline. |
| `ops/cloud_dispatch.py` | The same dispatch check from a cloud routine (`GH_TOKEN` only, no Mac/`gh`/Alpaca): `fallback.dispatch_phase` + stateless `github_runs_gate`; `--phase release` (budget-gated); `--check-token`. |
| `ops/merge_scores.py` | `fallback merge-scores`: merges a valid score-only AI-routine PR (one dated score file + inbox line; no fork/conflict). |
| `ops/golive.py` | Read-only GO_LIVE Part B gates G1–G9 per candidate (slot1/8/5) from repo + paper-reports (`ls-tree`/`show`; hook `golive_verdict`). Enables nothing. Not stdlib-only. |
| `ops/release.py` | Release pointer: which commit trading runs (`last-green` if recorded green, else newest record). |
| `ops/precheck.py` | Keyless no-op gates (retries, lab triggers, monitor non-session, self-test reuse); fail open. |
| `ops/lease.py` | Per-slot lease `leases/<slot>.json` on paper-reports (M5): claimed by push before an engine runs (paper, labs; Actions + fallback), released in the result commit; held → no-op; fail open. |

## Data flows

### Research

Research data flow (loaders, panels, engines, registry, validation; survivorship limits): [archived detail](./docs/history/architecture-detail-2026-11-02.md#research)

### Autonomous research runner (`research/runner.py`, `.github/workflows/research-run.yml`)

Runner flow (venues A/B, the daily cloud research engineer, prereg checks, data providers, results; no holdout, RESEARCH_ONLY lock): [archived detail](./docs/history/architecture-detail-2026-11-02.md#autonomous-research-runner-researchrunnerpy-githubworkflowsresearch-runyml)

### Verified release (`.github/workflows/release.yml`, `ops/release.py`)

```
weekday 07:15 UTC / dispatch / push editing .github/workflows ─► concurrency `release` (never cancels a run)
  ├─ workflows (push runs only): workflow-structure tests (never budget-skipped)
  ├─ tests: released / rollback hold / docs-only? ─► budget guard (--job release) ─► YAML parse, ruff, pytest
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
Dependencies follow the release too: every install is `scripts/pip_install.sh` from the checked-out commit
(hash-locked `requirements.txt` / `requirements-dev.txt`), and the data caches carry a format marker
(`data/cache_format.py`), so a rollback also rolls back the packages and never reads a newer cache. Same-day
visibility: LOG `release_hold` (the tag's `rollback:` annotation, in each job record) and `release_failed`
(newest release.yml run's outcome in `ops/budget.json`) in `health.json` → `release` and the dashboard.

### Live paper trading (`.github/workflows/paper-trade.yml`)

Engine flow (12:50 run, 13:50 retry and 14:45 post-open leg behind the keyless gate, reconcile, data checks, never-borrow clip, orders, shadow, virtual): [archived detail](./docs/history/architecture-detail-2026-11-02.md#live-paper-trading-githubworkflowspaper-tradeyml)

The engine reads `state/<slot>/HALT_SAFE|DEGRADE` (stop after the order checks, status `held`) and `RESYNC`
(trade toward the current target on the next run, reason `resume`).

### Day-trade labs (`.github/workflows/daylab.yml`, slots 4 and 7)

Lab flow (crons, exits, entries, fill measurement, multi-night lots, replay golden file): [archived detail](./docs/history/architecture-detail-2026-11-02.md#day-trade-labs-githubworkflowsdaylabyml-slots-4-and-7)

Entry venue (2026-11-03, `config/paper_slots.yml` slot4/slot7 `paper_close_style: day_limit_late`): Alpaca paper has
no closing auction, so on paper the decision run (15:00–15:44 data cap, unchanged) records decision + sizing and
`DayLab._late_entries` sends ONE marketable `day` limit per sleeve (last IEX bar × 1.005, cash re-checked) in
[close − 10, close − 3) under the CLS leg's client id; crons 19:52/20:52 UTC, gate `precheck.LAB_LATE_TRIGGERS`,
Mac phase `close`. A lot bought today is plan `hold`. `measure` compares it with the official close (`venue`).

### Monitoring (`.github/workflows/monitor.yml`, weekdays 21:30 UTC)

Monitor flow (self-test, per-slot checks, tiers and flags, lab monitors, budget, combined health, dashboard; tier clearing rules): [archived detail](./docs/history/architecture-detail-2026-11-02.md#monitoring-githubworkflowsmonitoryml-weekdays-2130-utc)

### Actions minute budget (`ops/budget.py`, `config/budget.yml`)

Budget flow (Actions API → `ops/budget.json` → tier; guarded vs essential jobs, `tests/test_budget.py` classes every job): [archived detail](./docs/history/architecture-detail-2026-11-02.md#actions-minute-budget-opsbudgetpy-configbudgetyml)

Gates (`ops/precheck.py`, 2026-11-03; keyless no-op gates, fail open): [archived detail](./docs/history/architecture-detail-2026-11-13.md#gates)

### Local fallback (`ops/fallback.py`, launchd on Jeff's Mac)

Fallback flow (launchd phases morning / postopen / afternoon / evening; `close` added 2026-11-03 for the labs' paper late
day-limit entries, 15:53 ET, dispatch 15:46–15:49, release pick, GitHub-trace plan, retries, no duplicate orders): [archived detail](./docs/history/architecture-detail-2026-11-02.md#local-fallback-opsfallbackpy-launchd-on-jeffs-mac)

Dispatch first (2026-11-02): launchd `dispatch` asks GitHub to run a missing job before the Mac runs it itself (gate, windows, double-run safety): [archived detail](./docs/history/architecture-detail-2026-11-13.md#dispatch-first)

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

## Tech stack

Python ≥ 3.11, src layout, packaged with hatchling (`pyproject.toml`). Runtime: `alpaca-py`, `pandas`, `numpy`,
`pyarrow`, `requests`, `python-dotenv`, `pyyaml`. Dev extra: `pytest`, `ruff`, `hypothesis`, `scipy`
(research-only TF-IDF). Optional `ml` extra: `lightgbm`; optional `pdf` extra: `pypdf` (CG-1 only, imported lazily). CI and scheduling: GitHub Actions (private repo, Free plan).
Versions are locked with hashes in `requirements.txt` (runtime) and `requirements-dev.txt` (+ dev), regenerated by
`scripts/lock_deps.sh` (uv, universal markers, py3.12) and installed by `scripts/pip_install.sh`; pyproject keeps the ranges.

## Repo tooling and layout

| Path | Purpose |
|---|---|
| `.githooks/pre-push` | Runs the doc gate before every push. |
| `scripts/check_docs.py` | Doc gate (CLAUDE.md §2): ISSUES.md every push, ARCHITECTURE.md on structural changes, size caps. |
| `scripts/setup.sh` | Points `core.hooksPath` at `.githooks` (once per clone). |
| `scripts/promote_release.sh` | release.yml's tag-only promote: green record + `last-green` in one atomic push. |
| `scripts/rollback_release.sh` | Move `last-green` back to a commit that has a green release record (refuses others). |
| `scripts/pip_install.sh` | The one install step of every workflow job: the hash-locked deps, then the project with `--no-deps`. |
| `scripts/lock_deps.sh` | Regenerates both lock files from `pyproject.toml` (a dependency bump = a normal PR through release). |
| `scripts/push_paper_reports.sh` | The one commit+push step of every job that writes `paper-reports` (per-path add, backoff, rebase retry, never force). |
| `.claude/settings.json` | `SessionStart` hook: runs `scripts/setup.sh` if hooks are off. |
| `config/paper_slots.yml` | Slots 1–9 (strategy, params, account, key variables, order policy; optional `vehicles` map, unused on paper) and virtual tests (FWD-AI-1 top-100 pair from 2026-10-30; FWD-AI-2 next-400 pair + top-100 diagnostics from 2026-11-30). |
| `config/budget.yml` | Optional-job priority list, costs, and the `research_run` switch. |
| `config/expected_bands.json` | Expected-range bands per slot (built by `scripts/build_expected_bands.py`). |
| `.github/workflows/paper-trade.yml` | Weekday pre-open paper run per trading slot, the gated post-open buy leg (14:45 UTC), prewarm, virtual forward tests. |
| `.github/workflows/daylab.yml` | Day-trade lab runs (slots 4, 7); essential, never budget-guarded. |
| `.github/workflows/monitor.yml` | After-close self-test, per-slot monitor, lab monitor, budget, combined, dashboard, borrow-fee archive. |
| `.github/workflows/optional.yml` | Optional jobs dispatched by the surplus planner (`intraday` dry runs, `thorough` tests). |
| `.github/workflows/release.yml` | Verifies main pre-market on weekdays / on dispatch / on workflow edits (tests + every slot/lab dry run); moves `last-green` only if all pass. |
| `.github/workflows/research-run.yml` | Optional venue B for the research runner (fallback of `sandbox-run`): read-only `research` job on the research branch, push-only `publish` job. |
| `scripts/research_dispatch.py` | Cloud research engineer's helper (stdlib): local prereg/branch checks; `sandbox-run` (default venue: the runner in the routine's own session, scrubbed env + empty HOME, commits the publish job's files; exit 6 = no data, fall back); budget pre-check, dispatch + poll research-run.yml, artifact, draft PR; exit 75 = try tomorrow. |
| `ops/routines/research_engineer.md` | The daily cloud routine's prompt and settings (model, schedule, tools, network). |
| `ops/routines/ai_analyst.md` | FWD-AI-1 daily scoring routine (prompt, settings); frozen rubric v1.0 in `ops/routines/ai_analyst_rubric.md`. `ops/routines/ai_analyst_next400.md`: the FWD-AI-2 next-400 routine (same procedure and rubric, scope overrides only). |
| `ops/routines/cloud_dispatcher.md` | Haiku routines per phase (UTC crons for EST + EDT) running `ops/cloud_dispatch.py`; token needs Actions write. |
| `ops/routines/fed_reader.md` | FWD-FED-1 weekday 22:30 UTC Fed-reader routine (PR-only, `research/fed-scores-<date>`); frozen rubric v1.0 in `ops/routines/fed_reader_rubric.md`. |
| `research/QUEUE.md` | The research idea queue (YAML block; rules for picking, adding, removing; `tests/test_research_queue.py`). |
| `ops/launchd/` | launchd plists for the fallback runner (morning, postopen, afternoon, close, evening; `dispatch`: the dispatch-first trigger). |
| `scripts/install_fallback.sh`, `scripts/uninstall_fallback.sh` | Install / remove the launchd fallback agents. |
| `scripts/local_dryrun_all.sh` → `scripts/local_dryrun.py` | Mac practice run (CLAUDE.md §7): every workflow job as a dry run with `ops/fallback.py`'s commands, one slot's keys per child, CI env, `.env` off, scratch `paper-reports` archive + COW cache; `--ref last-green` via `git worktree`. |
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
| Robustness and reruns | `scripts/robustness_gates.py`, `scripts/robustness_gates_extra.py`, `scripts/longhist_checks.py`, `scripts/slot_audit.py`, `scripts/rerun_stmom_for_audit.py`, `scripts/rerun_stmom_v2.py`, `scripts/rerun_data_fixes.py`, `scripts/rerun_dq1.py` (`dq1` reruns, `kind="rerun"`), `scripts/rerun_band_rf_fixes.py` |
| Forward exam (G1), slot checkpoints | `scripts/forward_exam.py` (`status`/`verdict`/`review`; paper-reports read-only via git archive; verdict log in reports/forward_exam), `scripts/slot_checkpoints.py` (SC-2026-11 KEEP/REPLACE per slot + ranked bench, `research/prereg/slot_checkpoints_2026-11.md`; read-only) |
| Reports (live readiness) | `scripts/stress_rehearsal.py` (`reports/stress/`), `scripts/live_readiness_study.py`, `scripts/scaling_playbook.py`, `scripts/tax_analysis.py` (C6), `scripts/tlh_study.py`, `scripts/outcomes_report.py`, `scripts/levered_tracking_study.py` (slot5), `scripts/smallmid_collar_study.py`, `scripts/execution_vehicle_study.py` |
| Explorations ⚗️ | `scripts/intraday_trials.py`, `scripts/intraday_round2.py`, `scripts/run_e1_lgbm.py`, `scripts/explore_events.py`, `scripts/explore_friday_8k.py`, `scripts/explore_pead_8k.py`, `scripts/explore_13f.py`, `scripts/explore_wiki.py`, `scripts/explore_cef_merger_macro.py`, `scripts/explore_freakonomics_r1.py`, `scripts/explore_geo_leadlag.py`, `scripts/explore_smallmid.py`, `scripts/explore_lowvol_top500.py`, `scripts/explore_sector_rs.py`, `scripts/explore_netiss_smallmid.py`, `scripts/c1_factor_etf.py`, `scripts/explore_d8_diversifier_trend.py`, `scripts/explore_tlt_month_end.py`, `scripts/explore_congress.py` (CG-1), `scripts/p7_return_stacking.py`, `scripts/explore_scv1_smallvalue_tilt.py` (SCV-1), `scripts/scv_intl.py` (SCV-INTL; French international loader `academic.load_french_intl`), `scripts/explore_roni_method.py` (RONI-1), `scripts/explore_theme_mom.py` (TM-1), `scripts/explore_eap_8k.py` (EAP-1), `scripts/explore_comment_letters.py` (CL-1), `scripts/explore_news_veto.py` (NS-2), `scripts/superbot_2026_11.py` (SB super-bot family) |
| Explorations ⚗️ | `scripts/intraday_trials.py`, `scripts/intraday_round2.py`, `scripts/run_e1_lgbm.py`, `scripts/explore_events.py`, `scripts/explore_friday_8k.py`, `scripts/explore_pead_8k.py`, `scripts/explore_13f.py`, `scripts/explore_wiki.py`, `scripts/explore_cef_merger_macro.py`, `scripts/explore_freakonomics_r1.py`, `scripts/explore_geo_leadlag.py`, `scripts/explore_smallmid.py`, `scripts/explore_lowvol_top500.py`, `scripts/explore_sector_rs.py`, `scripts/explore_netiss_smallmid.py`, `scripts/c1_factor_etf.py`, `scripts/explore_d8_diversifier_trend.py`, `scripts/explore_tlt_month_end.py`, `scripts/explore_congress.py` (CG-1), `scripts/p7_return_stacking.py`, `scripts/explore_scv1_smallvalue_tilt.py` (SCV-1), `scripts/scv_intl.py` (SCV-INTL; French international loader `academic.load_french_intl`), `scripts/explore_roni_method.py` (RONI-1), `scripts/explore_theme_mom.py` (TM-1), `scripts/explore_eap_8k.py` (EAP-1), `scripts/explore_comment_letters.py` (CL-1), `scripts/rq_lottery_veto.py` (LOT-1), `scripts/superbot_2026_11.py` (SB super-bot family) |
