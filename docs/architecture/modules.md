# Module detail (`src/alpha_bot/`)

> Full row text for every module, maintained alongside [`ARCHITECTURE.md`](../../ARCHITECTURE.md), which
> keeps one short row per module. Not size-capped by the doc gate. Docstrings are the primary detail.
> Update a row here when a module's behavior changes; add new modules to both files. Older snapshots: the
> pre-2026-11-01 detailed text [`docs/history/architecture-detail-2026-11-01.md`](../history/architecture-detail-2026-11-01.md),
> the old change logs [`docs/history/architecture-changelog-2026.md`](../history/architecture-changelog-2026.md).


Paths are relative to `src/alpha_bot/`. ⚗️ = exploration or failed research code.

**Core and config**

| Module | Responsibility |
|---|---|
| `__init__.py` | Package marker (version). |
| `config.py` | Paper settings from env/`.env` (default); `load_live_settings`: only `ALPACA_LIVE_*` + mode/approval/cap from the process env, never `.env`. Repr hides keys. |
| `core/types.py` | Shared types: `Timeframe`, `Account` (incl. `order_buying_power`), `Position`, `OrderRequest` (OPG/day, market/limit, client id), `TargetWeights`. |

**Data (`data/`)**: every research loader is point-in-time and refuses the holdout.

| Module | Responsibility |
|---|---|
| `data/base.py` | `DataSource` protocol: `get_bars(symbols, timeframe, start, end)`. |
| `data/alpaca.py` | `AlpacaDataSource`: adjusted SIP bars with a pickle cache; daily bars split-repaired. |
| `data/corporate_actions.py` | Detects and repairs splits Alpaca's adjusted bars miss (e.g. BIL 2017); `KNOWN_BAR_PATCHES`: hand-checked non-split defects (XLF 2016, EWA 2019-03-06), applied by `BulkBars` / `AlpacaDataSource`. |
| `data/benchmark.py` | Total-return SPY benchmark: patches distributions Alpaca missed. |
| `data/crosscheck.py` | Cross-source price validation, Alpaca vs Yahoo: research audit (`symbol_report`) and the daily held-symbol check (`today_check`). |
| `data/bulk.py` | `BulkBars`: batched multi-symbol daily downloads, grow-only per-symbol cache, `split_segments()`. |
| `data/universe.py` | Survivorship-aware month-end top-N universe by median raw dollar volume (`build_membership`); `load_universe(fixes="auto")` returns the `dq1` data-fixed copy when built. |
| `data/panel_fixes.py` | Research-only data fixes `dq1` for the Alpaca universe panels (ticker handoffs, late-print closes confirmed by Yahoo, spin-offs/stock dividends Alpaca ignored or mis-factored); not used by the live path. |
| `data/delisted.py` | Dead US tickers from SEC Form 3/4/5 data to close the survivorship gap (`v2` universe). |
| `data/minute.py` | `MinuteBars`: 1-minute SIP bars, regular session from Alpaca's calendar, DEV only. |
| `data/session_bars.py` | 23/5 guard: daily open rebuilt from the SIP trade tape by Alpaca's condition rules; fix flag `ALPHA_BOT_DAILY_OPEN_SOURCE=regular` (default off, applied in `data/live.py`). |
| `data/longhist.py` | Pre-2016 daily history (Yahoo total return, FRED DTB3 as `CASH`, VIXCLS as `VIX`); `long_panels`. |
| `data/deephist.py` | 1926/1954/1962→2022 monthly proxies (French market, DGS10 par bonds, gold, T-bills) for the deep-history check. |
| `data/levered.py` | Leveraged-ETF series for R7-1: synthetic daily-reset funds spliced onto actual fund bars. |
| `data/riskfree.py` | Daily 3-month T-bill returns (excess-of-T-bill Sharpe). |
| `data/alfred.py` | ALFRED vintages: macro series as known on each decision date. |
| `data/edgar.py` | SEC EDGAR fundamentals keyed by filing date (`fundamentals_as_of`, `fundamentals_panel`) and Form 4 trades. |
| `data/edgar_search.py` | EDGAR quarterly form index, full-text search and filing-document text, for event studies. |
| `data/edgar_filings.py` | FWD-AI-1/2: new 8-K 2.02 / 10-Q / 10-K filings per universe since a date → capped section packets for the AI-analyst routines (`--kinds earnings_release`: next-400). |
| `data/fed_docs.py` | FWD-FED-1: new FOMC statements, press-conference transcripts (PDF, `pdf` extra) and minutes from the Fed's RSS feed, packets with the prior statement as context. |
| `data/top100.py` | FWD-AI-1 universe: top-100 domestic-filer US stocks by market cap, `research/universe/top100_us_<date>.csv` (quarterly); `--exclude` → FWD-AI-2 `next400_us_<date>.csv` (ranks 101–500). A plain `--asof` build writes both files (`build_pair`, v2 prereg §4.1); `pairing_problems` / `--check` (and a test on the committed files) fail when a refresh leaves them unpaired; `cap_order_warnings` flags next-400 names above the top-100 floor. |
| `data/borrow_fees.py` | Forward archive (`borrow-fee-veto`): IBKR's public stock-loan file (FTP, fail-soft) → fee/rebate/available, paper-reports `data/forward/borrow_fees/<asof>.csv.gz` (monitor). |
| `data/ssga_shares.py` | Research loader: SPDR shares outstanding from State Street NAV history, clipped at 2022-12-31, point-in-time row cleaning (EFR-1). |
| `data/forward_archive.py` | G5 forward archive (fail-soft, monitor): FINRA short vol, EDGAR Form 144 index, SPDR ETF shares (keyless); `options` = Alpaca indicative chain (own step, slot4 data key) → `data/forward/{finra_shvol,form144,etf_shares,options}/`; `--day` (name by the session date) and `--dates` (catch-up days) for the Mac fallback ([note](research/topics/forward-data-archive.md)). |
| `data/rule605.py` | Monthly archive (fail-soft, keyless; index read at most weekly) of Alpaca's SEC Rule 605 execution-quality summary CSV per reporter (APCA, ALPO) → paper-reports `data/forward/rule605/<REPORTER>/<YYYY-MM>.csv.gz` + an index-check stamp; `monthly_cost_bps` = effective half-spread in bp/side, the GO_LIVE shadow test's external live-cost reference (monitor.yml step pending; Mac fallback `archive:rule605`). |
| `data/events.py` | EDGAR event table (activist 13Ds, red flags) keyed by acceptance time, DEV only. |
| `data/comment_letters.py`, `data/fomc_dates.py` | CL-1 UPLOAD/CORRESP dated by EDGAR dissemination day; FOMC meetings 1993–2022 + cycle week. DEV only. |
| `data/stock_inputs.py` | Month-end point-in-time signal panels for the stock strategies (`strategies/library.py`). |
| `data/share_counts.py` | Cap sanity checks for SEC share counts (cap range, turnover unit-error test, 20-F/40-F filer test); shared by cap-based research (TMB-I). |
| `data/filing_text.py` | ⚗️ Lazy Prices 10-K text similarity data (signal data only, holdout-guarded). |
| `data/text_peers.py` | ⚗️ X1: Item 1 TF-IDF text peers outside the firm's SIC-2. |
| `data/hype_text.py` | ⚗️ X2: buzzword density in 10-K text and real-investment growth. |
| `data/geo.py` | ⚗️ Point-in-time HQ location from 10-K headers and a ZIP → CBSA crosswalk (FR-X4). |
| `data/ff49.py` | ⚗️ Fama-French 49 industries from SIC (French's `Siccodes49`; TM-1). |
| `data/thirteenf.py` | ⚗️ SEC 13F holdings, point-in-time, and concentrated managers' "best ideas". |
| `data/wikiviews.py` | ⚗️ Wikipedia daily pageviews per stock and the attention-shock signal (XWIKI). |
| `data/cef.py` | ⚗️ Closed-end funds: point-in-time list, NAV and discount panels (X-CEF). |
| `data/merger_deals.py` | ⚗️ All-cash US takeover deals from EDGAR, point-in-time (X-MA). |
| `data/merger_breaks.py` | ⚗️ Deal-break dates from the target's 8-K item 1.02 (X-MA-H). |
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
| `backtest/delisting.py` | Delisting haircut: conservative exit bar for names that stop trading in distress; opt-in EDGAR end reasons and per-reason haircuts (`EDGAR_HAIRCUTS`, used by new preregs). |
| `backtest/research.py` | DEV harness: `DEV`/`HOLDOUT`, `clip_to_dev`, `run_dev`, sweeps, walk-forward, trial registry (prereg required), DSR. |
| `backtest/periods.py` | Extra windows before DEV (`PRE_DEV` 1993–2015): `run_predev`. |
| `backtest/validation.py` | Return store, Hansen SPA, PBO, Harvey-Liu haircut, Carver speed limit. |
| `backtest/holdout.py` | **The only** code path that evaluates the holdout; flag-gated, logs to `research/holdout_log.csv`. |
| `backtest/events.py` | Event-study harness: next-open entry after acceptance, CARs, clustered t-stats (DEV only); opt-in delisting haircut in CARs (`delist_haircut=`, from `delisting.delisting_haircuts`). |
| `backtest/xsection.py` | Shared evaluation for cross-sectional explorations: monthly IC, quintiles, portfolios. |
| `backtest/academic.py` | OSAP and Ken French academic portfolio returns, long-leg-vs-market metrics. |
| `backtest/monthly_proxy.py` | Monthly approximations of the core portfolio's rules for the 1970–1992 check. |
| `backtest/stress.py` | Crash rehearsals: episodes, shocks, block bootstrap, review bands, `reports/stress/`. |
| `backtest/leverage.py` | ⚗️ Levered-portfolio simulation (research only; live stays gross ≤ 1). |
| `backtest/small_account.py` | Small-account simulator ($2k–$1M) under real broker constraints; buys budgeted like the live engine (`shadow.plan_engine_legs`). |
| `backtest/small_account_fidelity.py` | Small-account fidelity check: the engine planner (default `RebalanceConfig`: $25 minimum trade, $1 fractional minimum) on a paper slot's recorded targets and prices at $500 / $750 / $1,000; entry from cash (weight error, cash, dropped legs) and the path vs the same planner at $1M; pre-set PASS bar; `reports/live_readiness/small_account_fidelity.json` feeds GO_LIVE_PLAN row T4g with G5. |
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
| `research/event_log.py` | FWD-EVENTS forward log (fail-soft monitor step, slot4 data key): top-100 dips, 424B4 IPOs, simulated fills → paper-reports data/forward/events. |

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
| `strategies/round2.py` | R2-1 `stmom_top500_long` (slot2 learning until the SB-3 switch) and R2-2 `spy_vixtarget` (both failed). |
| `strategies/round3.py` | R3-1 `spy_carver`, R3-2 `etf_trend_sleeve` / `b1_trend_blend`. `EtfTrendSleeve.trend_position` is the on/off rule hook (default `trend_on`, unchanged; pinned by `tests/replay/test_etf_ledger_golden.py`). |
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
| `strategies/merger_hold.py` | ⚗️ X-MA-H merger arb held to close: own event simulator (no re-weighting). |
| `strategies/explore_geo.py` | ⚗️ FR-X4 geographic lead-lag. |
| `strategies/explore_pead.py` | ⚗️ E-PEAD8K post-earnings drift keyed to the 8-K. |
| `strategies/explore_lowvol.py` | ⚗️ LV-1 `lowvol_top500`. |
| `strategies/explore_sector_rs.py` | ⚗️ SRS-1 `sector_rs_rotation`. |
| `strategies/etf_flow_reversal.py` | ⚗️ EFR-1 `etf_flow_reversal`: SPY + sleeve in the 3 sectors with the largest share outflows (failed). |
| `strategies/explore_roni.py` | ⚗️ RONI-1 `roni_method` (Investing 101 deck, steps 3–7). |
| `strategies/explore_theme_mom.py` | ⚗️ TM-1 `industry_mom_top500`, `mom12_1_volscaled_top500`. |
| `strategies/explore_eap.py` | ⚗️ EAP-1 `eap_8k_window` (earnings-announcement premium). |
| `strategies/tmb_investable.py` | ⚗️ TMB-I `tmb_investable_vw_top1000`: VW top-decile 12-1 momentum, own-vol brake. |
| `strategies/factor_etf.py` | ⚗️ C1 `factor_etf_blend`: equal-risk QUAL/USMV/MTUM blend. |
| `strategies/explore_diversifier.py` | ⚗️ D8 diversifier-first trend sleeve. |
| `strategies/rq_mom_qqq.py`, `strategies/rq_core_lag1.py`, `strategies/rq_core_tranche.py`, `strategies/rq_halloween_postpub.py`, `strategies/rq_r31_iwm.py`, `strategies/rq_gem_dual_mom.py`, `strategies/rq_country_mom.py` | ⚗️ Research queue: MOM-QQQ, CORE-LAG1, CORE-TRANCHE, HALLOWEEN-POSTPUB, R31-IWM (+ `symbol_buy_hold`), GEM-DUAL-MOM, COUNTRY-MOM (one module each; spec in its docstring and prereg). |
| `strategies/rq_core_turn.py` | ⚗️ FWD-TURN (forward-only virtual `fwd_turn_core`, prereg `research/prereg/fwd_turn_2026-11.md`): `core_turn` = R4-1 core with `DynamicTrendSleeve` (GHM 12/2-month states, long-only mixing positions from frozen `FWD_TURN_ALPHAS`); `ghm_alphas` / `turn_pairs` = the one-shot ≤ 2022 estimation used by `scripts/fwd_turn_alpha.py`. |
| `strategies/rq_ni_quarterly.py` | ⚗️ Research queue NI-Q `ni_quarterly`: net-issuance top 50 of the top 500, quarterly; loads the DEV panel. |
| `strategies/rq_comment_letters.py` | ⚗️ CL-1: next-open event exit/avoid overlay on EW top-500 and A1. |
| `strategies/rq_ns1_mac5_tilt.py`, `strategies/rq_news_veto.py`, `strategies/rq_ns3_shock_freeze.py`, `strategies/rq_lottery_veto.py` | ⚗️ News-shock/psychology tests 2026-11-14 (NS-1 MAC(5) tilt, NS-2 8-K veto, NS-3 B1 shock freeze, LOT-1 MAX5 veto): all FAIL. |
| `strategies/rq_fomc_cycle.py` | ⚗️ FOMC-cycle even-week SPY timing (research queue, 2026-11-04): FAIL (gross Sharpe replicates 1994–2015; ~50 switches/yr cost 0.69 Sharpe; DEV gross 0.24 vs SPY 0.67). |
| `strategies/fwd_mf.py` | ⚗️ FWD-MF (forward-only virtual `fwd_mf_sb3`, prereg `research/prereg/fwd_mf_2026-12.md`): `superbot_core_mf` = SB-3's base + a drifting 20% managed-futures fund sleeve (DBMF, C2 mechanics); `superbot_growth_mf` = the unchanged growth engine on it (fund held 1×). |
| `strategies/fwd_ens.py` | ⚗️ FWD-ENS (forward-only virtual `fwd_ens_exam`, prereg `research/prereg/fwd_ens_2026-12.md`): `exam_ensemble` = 1/3 of capital in each forward-exam book (`spy_voltarget`, `core_portfolio`, `core_growth`, built from their own classes with `cash_symbol` only), each held as its own book (`held_book`: targets on its decision dates, drift between), sleeve fractions drifting and reset to 1/3 at month-ends (`drifting_fractions`), summed by symbol; decisions = month-ends ∪ every component's decision dates. |
| `strategies/rq_b1_downside_vol.py` | ⚗️ B1 with a downside-volatility estimator (`spy_downvol_target`, Wang & Yan 2021; research round 2026-12-20, prereg `b1-downside-vol`): research only, not in any slot. |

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

**Execution (`execution/`)**: paper; the live path is built but INACTIVE (every lock in `execution/live_locks.py`, GO_LIVE Part F hook 8). Every order path goes through `ExecutionBroker`.

| Module | Responsibility |
|---|---|
| `execution/base.py` | `Broker` / `ExecutionBroker` protocols. |
| `execution/alpaca_broker.py` | `AlpacaBroker`: paper only, paced (`RequestPacer`, ≤ 170 req/min), jittered retries, idempotent ids (client-id look-up after any rejection); refuses orders under `ALPHA_BOT_RESEARCH_ONLY=1`. |
| `execution/fake.py` | `FakeBroker` / `FakeData` / `FakeLiveBroker` (paper=False) for offline tests and drills (reservation model, `ApiModel` 429 + latency, `FakeTradingClient`). |
| `execution/alpaca_live.py` | `AlpacaLiveBroker` (live endpoint, only from a `LiveAuthorization`, `L-` ids only) + `config_problems` (margin multiplier 1, account active). |
| `execution/live_locks.py` | The live locks, pure: `LIVE_ENABLED`, the go-live config file, Jeff's approval line, live workflow on main, live keys, cap agreement, L5 the GO_LIVE_PLAN decision table re-run on reports/golive/plan_evidence.json (or the one named play-money exception: a `play_money` block + its own Jeff line) → `LiveAuthorization`. |
| `execution/live_gate.py` | `python -m alpha_bot.execution.live_gate --github-output`: the live-trade.yml gate job's keyless lock check (every lock but L4, placeholder keys, never a real one); fail closed with a notice and exit 0, so an unarmed repository shows no failure. |
| `execution/live_rehearsal.py` | `python -m alpha_bot.execution.live_rehearsal --paper-slot slot8 --cap 1000`: the live pipeline end to end with no real money: locks on a scratch repository outside this one, `run_live` in dry run through `RehearsalBroker` (a paper broker shown as a fresh cash-only account; submit/cancel raise), then the live monitor and its shadow test; `<out>/rehearsal.json`. |
| `execution/live_mode.py` | `--live`: locks before any broker call, account check, `LiveModeEngine` (circuit breaker hold, hard caps on the plan, per-order gate). |
| `execution/circuit_breaker.py` | Live catastrophic breaker (pure): phantom loss > 2% / one-day loss > 25% (55% growth) → `CIRCUIT_BREAKER` hold; next-session re-check. |
| `execution/live.py` | `LiveEngine` + CLI: daily pre-open paper run per slot (strategy → vehicle map → corporate actions → safeguards → rebalance → buying-power clip → orders → report); `--phase postopen` completes legs the auction left unfilled (sells then buys, day limits capped at the original collar, spread guard on wide IEX quotes); kill switch fails closed. A `vehicles` map trades a substitute symbol after the decision. |
| `execution/postopen.py` | Post-open pass rules, stdlib only (due whenever the morning sent legs): ET window [open + 5, 11:00), `blocker(state)` eligibility, `gate` CLI for the workflow step. |
| `execution/rebalance.py` | Pure `plan_rebalance`: targets + positions → OPG whole-share + `day` fractional legs. |
| `execution/orders_policy.py` | Pure protective order policy: collared limit orders vs market-on-open. |
| `execution/safeguards.py` | Bug safeguards: data integrity, pre-trade validation, turnover (bootstrap; `strategy_switch` = held + new gross + 5%, evidence `live.previous_strategy_holdings`; 205% cap), reconciliation, idempotency; LOG-only SIC-2 sector concentration. |
| `execution/corpactions.py` | Corporate actions on held symbols (pure): dead positions, split ex-date freeze, paper's split ledger (shares owed) and the planners' live-equivalent view. |
| `execution/shadow.py` | Paper shadow test: fills and equity vs the simulator; `plan_engine_legs` = the engine's plan → collar → never-borrow clip and `plan_postopen_legs` = the post-open pass (`postopen_limit`: current-price collar capped at the original), both shared with `small_account` (the simulators keep the real-auction model). |
| `execution/costlog.py` | Per-order cost log: real fills vs the modeled cost (`cost_log: true`). |
| `execution/telemetry.py` | Execution telemetry, every slot (observation only): quote/timestamps/resizes at submission → `reports/<slot>/execution.json`; fill + official-open join (monitor after the close, else next run) → `reports/<slot>/execution.csv` and `reports/<slot>/fill_explanations_needed.md`, `health/<slot>.json` `execution`. |
| `execution/state.py` | Per-strategy JSON state, atomic writes; a corrupt file is `StateUnreadable` (fail closed). |
| `execution/report.py` | Daily report `reports/<slot>/YYYY-MM-DD.{md,json}`. |
| `execution/slots.py` | Parses and validates `config/paper_slots.yml` (`Slot`, `VirtualSpec`, `SlotsConfig`); a virtual entry's `max_missing` (≤ 5% of its symbols) lets the runner proceed when that many symbols lack a bar (next-400: 8; top-100 ledgers: 5, since 2026-11-18). |
| `execution/vehicles.py` | Pure signal → traded symbol map (`vehicles:` slot option, go-live only): validation, run-time fallback, transitions, `--vehicles-preview` text. |
| `execution/virtual.py` | Virtual forward tests: strategies without an account, simulated on live data (the ledgers listed in `config/paper_slots.yml`: FWD-0 funds, SCV-1, C2, SB-2/SB-3, FWD-LEAN `fwd_lean_sb3` (SB-3 with `funds` = UPRO/TMF/UGL only, from 2026-12-31), FWD-TURN `fwd_turn_core` (core with the dynamic trend rule, from 2026-12-31), queue PASSes, FWD-AI-1/2, FWD-FED-1, slot5 `financing_gap`); each ledger's metrics also carry its after-tax return if sold at the last close (`monitor/after_tax.py`, from the simulator's own fills). |
| `execution/tlh_swap.py` | FWD-TLH (`research/prereg/fwd_tlh_2026-12.md`): `strategy: tlh_swap`, a stateless virtual-only adapter that holds SPY and swaps the whole position into SCHX (and back) when it is ≥ 5% below cost, never re-buying a fund within 31 days of its loss sale; entry kind `tax_test` (not ranked). |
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
| `monitor/verdict.py` | "Could this slot trade today?": one verdict per slot and session from the daily report, `runs.log` and (labs) the lab state. Not traded = no run, only late runs, a run held by the monitor's own flag (status `ok` or `held`), abort / halt / crash / kill switch, or a lab's missed morning / afternoon / close phase. LOG `session_not_traded` (yellow; never a hold), with why and what was due. `health.json`: `trade_verdict`, `not_traded_recent`, `sessions_not_traded`; the weekly digest lists the week's. |
| `monitor/equity_log.py` | The engine logs a session's closing equity on the NEXT session's run, so a missed or aborted run leaves a hole. After each close the monitor fills holes from the next session's report (`account.last_equity`), its monitor file (`today_broker.last_equity`) or the broker (`last_equity`); rows are only added, never changed. Nothing to fill from → LOG `equity_log_gap`. |
| `monitor/drift.py` | Implementation drift (fills, TE, turnover, cash, weights) and model drift (vol, KS, PSI). |
| `monitor/tiers.py` | Alert tiers HALT_SAFE / DEGRADE / LOG, alert lifecycle (a same-day re-run with a passing self-test clears its DEGRADE), flag sync. |
| `monitor/flags.py` | `HALT_SAFE` / `DEGRADE` / `RESYNC` (+ live `CIRCUIT_BREAKER`) flag files shared with the engine. |
| `monitor/digest.py` | Weekly plain-English one-pager for Jeff. |
| `monitor/combined.py` | Root `health.json` and weekly digest over all slots and the virtual leaderboard; LOG alerts from the Friday slot5 fund-closure watch. With a live account (config/live.json), a `live` block read from `<live-reports>/health/live.json` (`--live-root`), `LIVE:<id>` open alerts, live sessions in `sessions_not_traded`, its tier in the overall tier (red while the circuit breaker holds) and a "LIVE account (real money)" weekly section; without one, a single "no real-money account" line. |
| `monitor/live.py` | The LIVE account's monitor (`python -m alpha_bot.monitor.live --root <live-reports>`), GO_LIVE Part H. No config/live.json = prints so and writes nothing; never builds a broker or reads a key. Runs `run_monitor` with slot `live` on the live engine's files (heartbeat, could-it-trade verdict, missed/late/held runs, reconciliation streaks, equity log, fills, alert tiers and lifecycle, flags in `state/live` that the live engine obeys, `health/live.json`, `alerts/live/`, Friday weekly page in reports/weekly/live) plus `LiveChecks` (the `extra` hook): HALT_SAFE `live_impossible_state` (cash < 0, a short, margin buying power) and `live_order_outside_plan`; DEGRADE/HALT_SAFE `live_hard_cap`; LOG `live_capital_cap`, `live_circuit_breaker` (health red; the breaker clears itself), `live_cash_flow`, `live_run_refused`, `live_config_invalid`, `live_cash_drag` / `live_weight_drift` on the capped book (replacing the paper `cash_drag` / `weight_drift` / `tracking_*`). Plain-English weekly section (held, did, vs SPY net of deposits, vs its model, problems and what the bot did). |
| `monitor/live_shadow.py` | GO_LIVE Part G shadow test, pure over the files: per session live return (deposits and idle / above-cap cash netted) vs the engine's `sim_equity_last` for the same decisions, fills vs the simulator's predicted fill (open ± 5 bps), attribution (fill prices, timing incl. residual, idle cash, modeled SEC/TAF fees). Bar: gap ±0.50% / fill > 25 bps / fees > 2× / clip > 2 runs → LOG; D1 gap ±1.0% or TE > 150 bps over 63 sessions → HALT_SAFE; D2 slippage > 2× model two months → LOG. Files `reports/monitor/live/shadow/<session>.json` and a summary.json. |
| `monitor/bands.py` | Expected-range bands: where each slot's live metrics sit vs its pre-2023 bootstrap fan. |
| `monitor/paper_adjust.py` | Paper-vs-live measurement for every slot (observation only): dividends, live fees, splits, auction expiries → `reports/paper_adjust/<slot>.json` (raw / `ca_adjusted` / `adjusted`); read by combined, bands. |
| `monitor/after_tax.py` | After-tax measurement (observation only): FIFO tax lots from each slot's fills (`backtest/tax.py` ledger), short/long-term gains, wash sales on the same symbol, qualified vs ordinary dividends from the paper_adjust ledger, tax due if everything were sold today at flat assumed rates (`config/tax_rates.yml`); SPY bought and held on the same terms. Read by combined (weekly page columns "After tax (if sold today)" and "vs S&P 500 after tax"; "—" when not computable). |
| `monitor/crosscheck.py` | LOG check `data_crosscheck`: held symbols vs Yahoo after the close (≤ 20 s), `reports/monitor/<slot>/crosscheck.csv`. |
| `monitor/bar_guard.py` | LOG check `daily_bar_23x5` from 2026-12-07: daily open vs trade-tape open (SPY/QQQ/IWM/TLT + held, today and the previous session), `reports/monitor/<slot>/bar_guard.csv`. |

**Ops (`ops/`)**: standard library only; runs inside Actions or launchd.

| Module | Responsibility |
|---|---|
| `ops/__init__.py` | Package docstring. |
| `ops/budget.py` | GitHub Actions minute-budget guard (2,000 min/month), surplus planner, `ops/budget.json`. |
| `ops/fallback.py` | Local fallback runner on Jeff's Mac: `dispatch` first asks GitHub (workflow_dispatch) to run a job whose cron didn't fire; `run` runs it locally only when GitHub's run left no trace by the deadline. Evening: also monitor.yml's forward-data archive steps (`ARCHIVE_STEPS`, after the monitors, fail-soft, same keys and commit paths) and a capped FINRA / Form 144 catch-up (`archive_gaps`). |
| `ops/cloud_dispatch.py` | The same dispatch check from a cloud routine (`GH_TOKEN` only, no Mac/`gh`/Alpaca): `fallback.dispatch_phase` + stateless `github_runs_gate`; `--phase release` (budget-gated); `--check-token`. |
| `ops/fallback.py recheck` | Any day/hour: re-run the self-test and the monitors of slots whose hold comes only from self-test alerts; the monitor releases the hold if the tests pass. |
| `ops/gh_block.py` | `actions_blocked`: the newest completed run was refused for billing (failed, no steps, billing annotation) → `github_runs_gate` reports the phase covered, so nobody dispatches into a blocked account; unknown is never blocked; ends by itself. CLI exit 0 = blocked. |
| `ops/merge_scores.py` | `fallback merge-scores`: merges a valid score-only AI-routine PR (one dated score file + inbox line; no fork/conflict); opens the PR for a valid pushed score branch that has none. |
| `ops/golive.py` | Read-only GO_LIVE Part B gates G1–G9 per candidate (slot1/8/5) from repo + paper-reports (`ls-tree`/`show`; hook `golive_verdict`). Enables nothing. Not stdlib-only. |
| `ops/golive_plan.py` | docs/GO_LIVE_PLAN.md decision table, pure: per candidate verdict + vs-SPY figures (return after live fees, which must clear `required_lead` (a lead larger than luck, scaled by the tracking error vs slot9), drawdown vs slot9) → exactly one action (NOT_YET / WAIT / GO_BOOK / SPY_DEFAULT, rows T0–T4g), `live_config`, ladder `next_rung`, `leverage_allowed`, `STOP_RULES`; `check_proposal` refuses anything else. Enables nothing. |
| `ops/drill.py` | Monthly GitHub-off rehearsal (lesson L5) judges, pure: launchd agents loaded, launchd python, self-test speed vs 15 min, calendar cache, fallback plan of a recent / next session, gh auth, push dry run → PASS/FAIL/SKIP. |
| `ops/release.py` | Release pointer: which commit trading runs (`last-green` if recorded green, else newest record). |
| `ops/precheck.py` | Keyless no-op gates (retries, lab triggers, monitor non-session, self-test reuse); fail open. |
| `ops/lease.py` | Per-slot lease `leases/<slot>.json` on paper-reports (M5): claimed by push before an engine runs (paper, labs; Actions + fallback), released in the result commit; held → no-op; fail open. |
