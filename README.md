# alpha-bot

An experiment in building an automated stock-trading bot that tries to beat the market,
even if only by a little.

> **Honest framing:** most strategies, retail and professional, fail to beat a plain
> S&P 500 index fund once fees, slippage, and taxes are counted. The goal here is to learn
> and to *measure* honestly. The benchmark is always "what if I had just bought SPY?"

## Status

🟡 **Backtesting.** The backtester works on real data. No strategy has beaten SPY yet. Paper trading only. See [`ISSUES.md`](./ISSUES.md) for what's in progress
and which decisions are still open.

## How this project works

The bot moves through stages, and it doesn't advance until the current stage proves itself:

1. **Research.** Pick a strategy idea and write down why it should work.
2. **Backtest.** Run it on historical data, compare it to buy-and-hold SPY, and account for
   fees and slippage.
3. **Paper trade.** Run it live with fake money through a broker's paper account for weeks
   or months.
4. **Live, small.** Only with your explicit approval, a capital cap, and a kill switch.

## Repo docs

| File | Who it's for | What's in it |
|---|---|---|
| `README.md` | Humans | This overview and setup |
| `CLAUDE.md` | Claude Code | Operating rules for the AI assistant (40k-character cap) |
| `ARCHITECTURE.md` | Both | How the code is organized and how data flows |
| `ISSUES.md` | Both | Current work, bugs, goals, and decisions waiting on you |
| `RESEARCH.md` | Both | Everything researched so far, with dates and sources. Checked before any new web search |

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

## Disclaimer

This is a personal learning project, not financial advice. Never trade money you can't
afford to lose.
