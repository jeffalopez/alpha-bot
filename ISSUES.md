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

- 2026-10-31: **Paper trading only to start.** Jeff wants to vet the bot before any real
  money. Live mode stays off until he explicitly approves it here.

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **Optional machine-wide clone hook:** a global git template that enables hooks on any
      plain `git clone` of a jeffalopez repo, even outside Claude Code. Needs Jeff to run
      it, since it changes global git config.
- [ ] **Language/stack.** Recommended: Python (pandas, plus a broker SDK).
- [ ] **Broker for paper and live trading.** Recommended: Alpaca. It's commission-free,
      has a solid API, and gives you a free paper account. Alternatives: Interactive
      Brokers, or Tradier.
- [ ] **Market data source.** Recommended: Alpaca's data to start; yfinance for quick
      research. Paid vendors (Polygon, etc.) can come later.
- [ ] **Trading style / time horizon** (day, swing, or long-term rebalancing). This drives
      everything downstream.
- [ ] **Strategy idea(s) to test first.** Examples: momentum, mean reversion, trend
      following.
- [ ] **Risk tolerance & eventual live capital** (e.g. "max $X, stop if down Y%").

## 🔨 In Progress

- (nothing yet)

## 📋 Backlog

- [ ] Set up the project skeleton (package layout, dependency management, test runner).
- [ ] Data module: download and cache daily bars for SPY plus a small universe.
- [ ] Backtester with commissions, slippage, and an SPY benchmark.
- [ ] First strategy and its backtest report.
- [ ] Paper-trading loop against the broker's paper account.
- [ ] Risk manager: caps, daily loss limit, kill switch.

## 🐛 Known Bugs

- (none)

## ✅ Done

- 2026-10-31: Hooks auto-enable in fresh clones opened with Claude Code (SessionStart hook).
- 2026-10-31: Repo created (private), with README, CLAUDE.md, ARCHITECTURE.md, ISSUES.md,
  and a pre-push doc gate.
