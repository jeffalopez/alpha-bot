# alpha-bot

An experiment in building an automated stock-trading bot that tries to beat the market,
even if only by a little.

> **Honest framing:** most strategies, retail and professional, fail to beat a plain
> S&P 500 index fund once fees, slippage, and taxes are counted. The goal here is to learn
> and to *measure* honestly. The benchmark is always "what if I had just bought SPY?"

## Status

🟡 **Backtesting.** The backtester works on real data. No strategy has beaten SPY yet. The paper-trading engine is built and runs the SPY benchmark until a strategy qualifies (see below). Paper trading only. See [`ISSUES.md`](./ISSUES.md) for what's in progress
and which decisions are still open.

## How this project works

The bot moves through stages, and it doesn't advance until the current stage proves itself:

1. **Research.** Pick a strategy idea and write down why it should work.
2. **Backtest.** Run it on historical data, compare it to buy-and-hold SPY, and account for
   fees and slippage.
3. **Paper trade.** Run it live with fake money through a broker's paper account for weeks
   or months.
4. **Live, small.** Only with your explicit approval, a capital cap, and a kill switch. The checklist and
   runbook are in [`docs/GO_LIVE.md`](./docs/GO_LIVE.md).

## Repo docs

| File | Who it's for | What's in it |
|---|---|---|
| `README.md` | Humans | This overview and setup |
| `CLAUDE.md` | Claude Code | Operating rules for the AI assistant (40k-character cap) |
| `ARCHITECTURE.md` | Both | How the code is organized and how data flows |
| `ISSUES.md` | Both | Current work, bugs, goals, and decisions waiting on you |
| `RESEARCH.md` | Both | Everything researched so far, with dates and sources. Checked before any new web search |
| [`docs/GO_LIVE.md`](./docs/GO_LIVE.md) | Both | Going live with real money: what you decide, the gates Claude checks, how to stop it, the first 30 days. **Not live yet** |

## Setup (after cloning)

```bash
./scripts/setup.sh                                 # turns on the repo's git hooks (required)
python3.12 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pip install -e ".[ml]"                   # optional: ML research (E1); macOS: brew install libomp
cp .env.example .env                               # then add your Alpaca *paper* API keys
.venv/bin/pytest -q                                # run the tests
```

If you open the repo in **Claude Code**, you can skip this step: `.claude/settings.json`
runs `setup.sh` at the start of every session if the hooks aren't on yet.

### The doc gate

A `pre-push` hook ([`scripts/check_docs.py`](./scripts/check_docs.py)) **blocks `git push`**
unless:

- `ISSUES.md` was updated in the commits being pushed,
- `ARCHITECTURE.md` was updated whenever anything other than the docs (or `research/` records) changed, and
- `CLAUDE.md` is 40,000 characters or fewer.

Git won't run hooks that arrive in a clone (a security feature), so each clone has to
turn them on, either with `setup.sh` or with the Claude Code session hook above.

## Running a backtest

```bash
.venv/bin/python -m alpha_bot.backtest --strategy trend_sma --symbols SPY --start 2016-01-01
```

The output always compares the strategy with simply buying and holding SPY.

**Research runs (many stocks, development period only).** Cross-sectional strategies run on
a liquid ~500-stock universe that is rebuilt every month-end from data available then. The
universe and bar data are downloaded once (about 15 minutes) and cached in `data/cache/`.

```bash
.venv/bin/python -m alpha_bot.backtest.research --strategy momentum_12_1 --params '{"top_n": 50}'
```

These runs are hard-limited to 2016–2022. Every run is logged in `research/trials.csv` and
reported with a deflated Sharpe ratio that accounts for how many ideas have been tried.
The 2023-onward holdout is reserved for one final test via `python -m alpha_bot.backtest.holdout`,
which refuses to run without `--i-understand-this-is-the-final-test` and logs every look.

## The paper-trading bot

The bot trades the Alpaca **paper** account by itself, with no human in the loop. A GitHub
Actions workflow (`.github/workflows/paper-trade.yml`) runs every weekday morning before the
market opens:

1. It checks the market clock and calendar. On holidays, outside 06:00–09:25 ET, or after
   today's run has finished, it does nothing.
2. It checks that the broker's positions match what the bot expects. If they don't, it stops
   for the day and tries again next run.
3. It downloads recent prices and asks the strategy for its target portfolio. A monthly
   strategy only trades on the first trading day of a new month.
4. It runs the safety checks: bad or stale prices, impossible weights, unusually large trading.
   If any fails, it places no orders.
5. It places market-on-open orders, which fill at the opening price as the backtests assume.
   Each order has an ID derived from the date, strategy, symbol, and side, so a repeated run
   never trades twice.
6. It writes a report.

**Where to look:** daily reports are on the **`paper-reports`** branch, in
`reports/paper/YYYY-MM-DD.md` (with a `.json` copy). Each report shows equity, cash, positions,
the orders placed or skipped and why, every safety check, the return since the start next to
SPY's, and the **shadow test** (actual fills vs the opening prices the simulator assumed, and
the paper-vs-simulator tracking gap). `runs.log` and `alerts.log` are in the same folder.

To run it by hand:

```bash
.venv/bin/python -m alpha_bot.execution.live --strategy buy_and_hold                # dry run (default): plans, places nothing
.venv/bin/python -m alpha_bot.execution.live --strategy buy_and_hold --execute      # really submits to the PAPER account
.venv/bin/python -m alpha_bot.execution.live --strategy momentum_12_1 --params '{"top_n": 50}'
```

Setup for the scheduled bot: add the repo secrets `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`
(paper keys). Optional repo variables: `PAPER_STRATEGY`, `PAPER_PARAMS`, and
`ALPHA_BOT_KILL_SWITCH` (`halt` stops trading, `flatten` sells everything at the next open).
The workflow never trades live: `TRADING_MODE=paper` is hardcoded, and the broker adapter
refuses live mode.

### Monitoring and the weekly report (nothing for Jeff to do)

A second workflow (`.github/workflows/monitor.yml`) runs every weekday after the market closes
(21:30 UTC). It checks that the morning run happened, that orders filled, that the account looks
sane, and that real results track the simulation. It also re-runs the test suite and a practice
(dry) run. **It never emails anyone and never opens GitHub Issues.** Everything is written as
files on the `paper-reports` branch:

- **`reports/weekly/YYYY-MM-DD.md`**: every Friday, a plain-English one-pager (how the bot did vs
  the S&P 500 this week and since the start, what it owns, trades and why, alerts, and a
  green/yellow/red health line). Optional reading.
- `health.json` and `alerts/open|resolved/*.json`: precise, machine-readable details for the
  scheduled maintenance check (Claude).

When something is wrong the bot protects itself automatically. It pauses new trades (positions
are held), keeps checking daily, and resumes by itself once the problem has cleared (2 clean
checks for a safety pause, 1 for smaller issues). It also catches up on any trade it skipped.
It retries broker errors, cancels its own leftover orders, and never trades on stale prices. Self-healing never
changes the strategy or its settings. Thresholds and tiers: ARCHITECTURE.md → Monitoring data flow.

To run the monitor by hand against a local checkout of `paper-reports` (writes nothing):

```bash
PYTHONPATH=src .venv/bin/python -m alpha_bot.monitor --root ../paper-reports --strategy spy_voltarget \
  --symbols SPY,BIL --weekly force --dry-run
```

## Disclaimer

This is a personal learning project, not financial advice. Never trade money you can't
afford to lose.
