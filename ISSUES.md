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

- 2026-10-31: **Python** for the language.
- 2026-10-31: **Alpaca** as the broker (see RESEARCH.md → Broker choice). Jeff asked for
  online research to confirm. Alpaca is the best fit for paper-first Python; IBKR is the
  upgrade path for wider markets.
- 2026-10-31: **All trading styles.** The bot is a multi-strategy platform covering
  intraday, swing, and long-term, all on one engine. Each strategy still gets vetted on
  its own (backtest → paper → live).
- 2026-10-31: **Paper trading only to start.** Jeff wants to vet the bot before any real
  money. Live mode stays off until he explicitly approves it here.

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **Optional machine-wide clone hook:** a global git template that enables hooks on any
      plain `git clone` of a jeffalopez repo, even outside Claude Code. Needs Jeff to run
      it, since it changes global git config.
- [ ] **Alpaca paper account and API keys.** Sign up at https://app.alpaca.markets,
      generate *paper* keys, and put them in `.env` (never commit them).
- [ ] **Which strategy to build first.** Recommended: a daily-bar strategy (trend or
      momentum). Free data is good for daily bars; intraday needs the $99/month data plan.
- [ ] **Market data budget (not urgent).** Alpaca's free data is enough for daily-bar
      strategies. Intraday strategies will need the $99/month plan or another vendor
      (see RESEARCH.md). Decide when we get to intraday.
- [ ] **Risk tolerance & eventual live capital** (e.g. "max $X, stop if down Y%").

## 🔨 In Progress

- (nothing yet)

## 📋 Backlog

- [ ] Data module: download and cache daily bars for SPY plus a small universe.
- [ ] Backtester with commissions, slippage, and an SPY benchmark.
- [ ] First strategy and its backtest report.
- [ ] Paper-trading loop against the broker's paper account.
- [ ] Risk manager: caps, daily loss limit, kill switch.

## 🐛 Known Bugs

- (none)

## ✅ Done

- 2026-10-31: Python skeleton: config (paper default, live double-gated), core types, Strategy/DataSource/Broker
  interfaces, RiskManager, 8 passing tests, ruff clean.
- 2026-10-31: RESEARCH.md created and seeded with broker, market data, and PDT research.
- 2026-10-31: Hooks auto-enable in fresh clones opened with Claude Code (SessionStart hook).
- 2026-10-31: Repo created (private), with README, CLAUDE.md, ARCHITECTURE.md, ISSUES.md,
  and a pre-push doc gate.
