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
| `core/types.py` | ✅ | Shared types: `Timeframe` (1Min–1Week), `Account`, `Position`, `OrderRequest`, `TargetWeights` |
| `data/base.py` | ✅ | `DataSource` protocol: `get_bars(symbols, timeframe, start, end)` |
| `data/alpaca.py` | ✅ | `AlpacaDataSource`: SIP bars (free once >15 min old), fully adjusted for splits and dividends, pickle cache in `data/cache/` (gitignored) |
| `data/edgar.py` | ✅ | **Point-in-time** SEC EDGAR data (free). Ticker↔CIK map; XBRL `companyfacts` → tidy facts keyed by `filed` date; `fundamentals_as_of(tickers, date)` (latest values filed ≤ date − `lag_days`, default 1; TTM = FY + YTD − prior YTD, YoY, gross profitability, debt/assets); `fundamentals_panel(tickers, dates)` (date × ticker, one snapshot per filing). Form 4 open-market P/S trades from SEC's quarterly Insider Transactions Data Sets (2015+): roles, CEO/CFO, 10b5-1 flag, "routine" flag; `insider_purchases()`, `insider_buy_signal()` (distinct buyers in 90d, cluster ≥2 in 30d). Cache in `data/cache/edgar/` |
| `strategies/base.py` | ✅ | `Strategy` ABC (`timeframe`, `symbols`, `target_weights()`) and an `@register` name registry |
| `strategies/builtin.py` | ✅ | `buy_and_hold` (benchmark) and `trend_sma` (S2 starter: hold while above the N-day average, else cash) |
| `strategies/` (S1 quality, etc.) | 🔲 | See the ISSUES.md roadmap |
| `risk/manager.py` | ✅ | `RiskManager`: per-symbol cap, gross exposure cap, no shorts by default, drops invalid weights, `kill()` goes flat. No loss-based pauses (hands-off design) |
| `execution/base.py` | ✅ | `Broker` protocol: account, positions, submit order |
| `execution/` (Alpaca, engine) | 🔲 | Alpaca broker adapter; engine that turns weights into orders |
| `backtest/engine.py` | ✅ | `run_backtest`: decides at bar *t* close and fills at bar *t+1* open (no look-ahead). Slippage defaults to 5 bps plus optional commission; fractional shares; 1% rebalance band |
| `backtest/__main__.py` | ✅ | CLI: `python -m alpha_bot.backtest --strategy X --symbols A,B --start YYYY-MM-DD`; always prints a comparison with SPY buy-and-hold |
| `reports/metrics.py` | ✅ | Total return, CAGR, volatility, Sharpe, max drawdown, alpha and beta vs benchmark, side-by-side report |
| `config.py` | ✅ | Settings from env/`.env`. Paper by default; live requires `TRADING_MODE=live` **and** `LIVE_TRADING_APPROVED=yes` |
| `tests/` | ✅ | `test_foundation.py` (config, risk, registry), `test_backtest.py` (costs, no look-ahead, next-open fills, trend, metrics), `test_edgar.py` (fixtures in `tests/fixtures/`: no-look-ahead proof, restatements, tag variants, TTM, insider parsing/signal). Offline by default; `pytest -m network` runs the opt-in SEC smoke test |

Paths below are relative to `src/alpha_bot/` unless they start with `tests/`.

## Repo tooling (exists)

| Path | Status | Purpose |
|---|---|---|
| `.githooks/pre-push` | ✅ | Runs the doc gate before every push |
| `scripts/check_docs.py` | ✅ | Doc gate: checks ISSUES/ARCHITECTURE updates and the CLAUDE.md size cap (RESEARCH.md counts as a doc) |
| `scripts/setup.sh` | ✅ | Points `core.hooksPath` at `.githooks` (run once per clone) |
| `scripts/check_connection.py` | ✅ | Verifies the Alpaca **paper** keys in `.env` (read-only, refuses live mode) |
| `.claude/settings.json` | ✅ | Claude Code `SessionStart` hook: runs `setup.sh` if hooks aren't enabled |

## Risk policy (medium posture; see ISSUES.md → Decisions)

No leverage, no shorts, at most 10% per stock (`RiskLimits.max_position_weight`; strategies
holding broad ETFs may raise it). **Hands-off:** there are no loss-based pauses.
`RiskManager` drops invalid weights (NaN, inf, non-numeric) and enforces the caps.
`kill()` flattens. Planned: a 30% sector cap, volatility targeting, and execution-layer
safeguards (data integrity, broker reconciliation, order sanity, idempotency).

## Key design rules

- **One code path for every mode.** Backtest, paper, and live differ only in which data
  source and broker adapter get injected.
- **No look-ahead.** Strategies only receive data timestamped at or before the current
  decision time.
- **Risk manager has the final say.** No order reaches execution without passing it.

## Tech stack

Python ≥3.11, `alpaca-py`, `pandas`, `python-dotenv`, `requests` (SEC EDGAR). Dev tools: `pytest`, `ruff`. Packaged with hatchling in a src layout.
**Multi-strategy by design:** every trading style (intraday, swing, long-term) is a `Strategy` with its own `Timeframe`,
run by the same engine. A future allocator can split capital across vetted strategies.

## Change log (structural changes only, newest first)

- 2026-10-31: Added `data/edgar.py` (point-in-time SEC fundamentals + Form 4 insider trades) with fixtures and a `network` pytest marker (deselected by default). `requests` is now a direct dependency.
- 2026-10-31: Hands-off risk model: daily loss limit removed from `RiskManager` and the engine; invalid-weight rejection added.
- 2026-10-31: `.claude/worktrees/` (parallel agent copies) gitignored.
- 2026-10-31: Default per-position cap lowered to 10% (medium-risk policy).
- 2026-10-31: Research-integrity rules added (CLAUDE.md §6). The campaign branches are built off this commit.
- 2026-10-31: Backtester, Alpaca data adapter, metrics/report, built-in strategies, CLI. The daily loss limit now pauses instead of liquidating.
- 2026-10-31: Added `scripts/check_connection.py` (paper key check).
- 2026-10-31: Python package skeleton: config, core types, Strategy/DataSource/Broker interfaces, RiskManager, tests. Added RESEARCH.md.
- 2026-10-31: Added a Claude Code SessionStart hook so fresh clones enable git hooks automatically.
- 2026-10-31: Repo scaffolded: docs, doc-gate hook, setup script. No trading code yet.
