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
| `data/` | 🔲 | Fetch and cache historical and live market data behind one interface |
| `strategies/` | 🔲 | Pure functions/classes: market data in, target positions or signals out |
| `risk/` | 🔲 | Position sizing, exposure caps, daily loss limit, kill switch |
| `execution/` | 🔲 | Turn target positions into orders; broker adapter (paper or live) |
| `backtest/` | 🔲 | Event-driven simulator with commissions and slippage; SPY benchmark |
| `reports/` | 🔲 | Performance metrics: return, Sharpe, max drawdown, alpha vs SPY |
| `config/` | 🔲 | Settings and secrets via environment variables; paper/live mode flag |
| `tests/` | 🔲 | Unit tests with fake data and a fake broker; no network access |

## Repo tooling (exists)

| Path | Status | Purpose |
|---|---|---|
| `.githooks/pre-push` | ✅ | Runs the doc gate before every push |
| `scripts/check_docs.py` | ✅ | Doc gate: checks ISSUES/ARCHITECTURE updates and the CLAUDE.md size cap |
| `scripts/setup.sh` | ✅ | Points `core.hooksPath` at `.githooks` (run once per clone) |
| `.claude/settings.json` | ✅ | Claude Code `SessionStart` hook: runs `setup.sh` if hooks aren't enabled |

## Key design rules

- **One code path for every mode.** Backtest, paper, and live differ only in which data
  source and broker adapter get injected.
- **No look-ahead.** Strategies only receive data timestamped at or before the current
  decision time.
- **Risk manager has the final say.** No order reaches execution without passing it.

## Tech stack

*Undecided. See ISSUES.md → Needs Jeff.* Python is the leading candidate.

## Change log (structural changes only, newest first)

- 2026-10-31: Added a Claude Code SessionStart hook so fresh clones enable git hooks automatically.
- 2026-10-31: Repo scaffolded: docs, doc-gate hook, setup script. No trading code yet.
