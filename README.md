# alpha-bot

An automated stock-trading bot. **The goal (Jeff, 2026-11-17):** end with more money than simply buying and holding
the S&P 500 (SPY) after all costs, without ever falling further than SPY does, even if it wins only by a little.

> **Honest framing:** most strategies, retail and professional, fail to beat a plain S&P 500 index fund once fees,
> slippage and taxes are counted. The benchmark is always "what if I had just bought SPY?"

## Status (2026-11-30)

- **Paper money only.** Nine Alpaca paper accounts ("slots") have traded on their own since 2026-11-02, plus a set
  of simulated "virtual" forward tests. No real money is invested.
- **slot2 became the flagship SB-3 book** (`superbot_growth`) on 2026-11-30: it sells its old stock-momentum
  holdings and buys the SB-3 funds from the first verified release that carries the change (expected 2026-12-01).
- **The forward exam** decides whether any book is good enough for real money. Its three candidates (slot1 B1,
  slot8 core portfolio, slot5 growth) are judged on their own paper record; the **earliest verdict is 2027-05-06**.
  Both one-time tests on 2023+ history failed, so a passing paper record is now the only path.
- **Real-money plan, only after a pass:** $1,000 in Jeff's IRA, then more added step by step as the live record
  proves out (leverage only once an unlevered book has won with real money). Until a book passes, the real-money
  default is plain SPY. Going live always needs Jeff's go-ahead ([`docs/GO_LIVE.md`](./docs/GO_LIVE.md)).
- What's being worked on: [`ISSUES.md`](./ISSUES.md). Research so far: [`RESEARCH.md`](./RESEARCH.md).

## How Jeff uses it

- **Just ask Claude in a chat** ("how goes it?"). There is no dashboard and nothing to check, click or approve.
  The reports on the `paper-reports` branch are inputs for Claude and the bot's self-healing code, not for reading.
- Claude makes the technical, strategy and risk decisions and records them in ISSUES.md → Decisions. Jeff decides
  only about real money, new spending, credentials and account settings (CLAUDE.md §3).
- **Keep the Mac awake** on weekdays (Amphetamine on, lid open): it is the backup runner if GitHub doesn't run a job.

## What runs on its own, and what uses Claude

| Runs without Claude (no Claude usage) | Uses Claude (Claude plan usage) |
|---|---|
| **GitHub Actions** (free plan, 2,000 min/month): pre-open trading per slot, post-open pass, day-trade labs, after-close monitor and weekly report, the 07:15 UTC release check, spare-minute jobs | **Cloud routines:** the AI analysts (FWD-AI-1 top 100 and FWD-AI-2 next 400, Tue–Sat), the Fed reader (FWD-FED-1, only on Fed release days and Monday sweeps since 2026-11-30), the cloud dispatcher (small Haiku runs per phase that ask GitHub to run a late job), the weekly maintenance review and the weekly research scout |
| **Mac launchd fallback** (`ops/launchd/`): asks GitHub to run any job whose schedule didn't fire, runs it on the Mac if GitHub still hasn't, and merges valid score-only routine PRs each evening | **Chat sessions** with Jeff (fixes, research, improvements) |

The daily research engineer routine is paused until the May 2027 exam (no new research modules until then).
Trading never depends on Claude: if every routine stopped, the accounts would keep trading and monitoring themselves.

## How the project works

A strategy moves through stages and advances only when the current one proves itself:

1. **Research and backtest** on 2016–2022 only, with costs, compared with SPY, every trial counted.
2. **Paper trading** on an Alpaca paper account (or virtually, simulated on live prices).
3. **Live, small**: only after the forward exam, with Jeff's approval, a capital cap and a kill switch
   ([`docs/GO_LIVE.md`](./docs/GO_LIVE.md)). The live code path is built and tested but switched off.

## The paper accounts

Which strategy runs where is set in **`config/paper_slots.yml`**. Each real account answers a question a simulation
can't:

| Slot | Role | Strategy | What only this account answers |
|---|---|---|---|
| slot1 | exam candidate | `spy_voltarget` (B1): SPY vs T-bills at steady risk | Do real fills track the simulator (GO_LIVE G3)? |
| slot2 | flagship | `superbot_growth` (SB-3): the growth core plus 20% gold and a small-cap value tilt, 20% volatility via leveraged ETFs, never borrows (was `stmom_top500_long` until 2026-11-29) | Real fills of the flagship book (its simulated twin `sb3_superbot` keeps running) |
| slot3 | learning (large caps) | `quality_core` (A1, failed its bar): 50 quality stocks, monthly | Real single-stock costs vs the model |
| slot4 | day-trade lab | overnight QQQ/SPY: bought at the close, sold at the next open | How realistic are auction fills? |
| slot5 | exam candidate (growth) | `core_growth`: the core portfolio at 20% volatility with leveraged ETFs, never borrows | Real fills of leveraged ETFs |
| slot6 | learning (small/mid caps) | `smallmid_composite` (SM-1, failed its bar by 0.01): 100 names, monthly | Real small-cap costs vs the model |
| slot7 | day-trade lab 2 | SPY after a ≥ 1.5% down day; IWM and TLT every night | Overnight moves across asset classes |
| slot8 | exam candidate (core) | `core_portfolio` (R4-1): SPY, EFA, IEF, TLT, GLD, DBC, BIL | GO_LIVE G3 shadow test for the core |
| slot9 | control | `buy_and_hold` SPY through the same engine | Pure paper-execution noise ("vs control") |

Learning slots and labs are data only: they are never proposed for real money without a new pre-registration.
Virtual forward tests (no account) include the exam books' twins, SB-3, the AI-analyst and Fed-reader books, and the
FWD-BENCH benchmarks.

**A trading day:** before the open, each slot (with only its own keys) checks the calendar, reconciles the broker's
positions with what it expects (stops for the day on a mismatch), gets prices, asks its strategy for target weights,
runs the safety checks (stale or bad prices, impossible weights, unusually large trading; any failure means no
orders), and places collared limit orders at the open (no more than 2% past the previous close, 5% for leveraged
funds). Order IDs are derived from date, slot, strategy, symbol and side, so a repeated run never trades twice.
A post-open pass places legs that waited for cash. After the close, the monitor checks every account and writes
`health.json` and alerts; on Fridays, a plain-English weekly report. When something is wrong the bot pauses new
trades, keeps checking, and resumes by itself once the problem clears. It never changes a strategy by itself.
Nothing is emailed and no GitHub Issues are opened.

**Safety rails:** paper is hardcoded in every workflow; the live path refuses to start unless every lock passes.
Kill switch: repo variable `ALPHA_BOT_KILL_SWITCH` (`halt` stops trading, `flatten` sells everything at the next open).

## How changes reach trading

Development lands on `main`, but trading never runs a change the moment it is merged. The weekday 07:15 UTC
`release.yml` run lints, tests and dry-runs every account, lab, virtual test and the monitor; only if **all** pass
does it move the `last-green` tag. Every trading run (and the Mac backup) uses the `last-green` commit, with packages
from hash-locked `requirements*.txt`. Roll back with `bash scripts/rollback_release.sh <sha>` (refuses commits without
a green record; it stays until `gh workflow run release.yml -f force=true`); `RELEASE_FREEZE=1` (repo variable) holds promotion; an urgent release: `gh workflow run release.yml`.
Residual risk: GitHub always runs `main`'s workflow files, so those are kept thin. Details:
[`ARCHITECTURE.md`](./ARCHITECTURE.md) → Verified release.

**Actions minutes:** the repo is private on GitHub Free (2,000 min/month; at the cap GitHub blocks every workflow).
A budget guard (`ops/budget.py`, `config/budget.yml`) keeps a reserve for trading and monitoring, which are never
skipped, and spends spare minutes on optional checks. Override with the repo variable `BUDGET_OVERRIDE`.
The 2,000 minutes are the whole account's, so the guard sets aside 500 minutes a month for Jeff's other private repos
(Screeps, Brix; `BUDGET_OTHER_REPOS_MINUTES` changes it). Nothing to set up. An optional `ACCOUNT_ACTIONS_TOKEN`
secret (read-only Actions + Metadata, all repositories) would make it count their real minutes instead.

## Setup (after cloning)

```bash
./scripts/setup.sh                                 # turns on the repo's git hooks (required)
python3.12 -m venv .venv && PIP=".venv/bin/python -m pip" bash scripts/pip_install.sh dev   # the locked versions
.venv/bin/pip install -e ".[ml]"                   # optional: ML research (E1); macOS: brew install libomp
cp .env.example .env                               # then add your Alpaca *paper* API keys
.venv/bin/pytest -q -n auto                        # run the tests
```

In **Claude Code**, `.claude/settings.json` runs `setup.sh` at session start if the hooks aren't on yet.

**Secrets (GitHub repo):** slot1 uses `ALPACA_API_KEY` / `ALPACA_SECRET_KEY`; slots 2–9 use
`ALPACA_PAPER<N>_API_KEY` / `ALPACA_PAPER<N>_SECRET_KEY`. All are paper keys. A slot whose keys are missing never
borrows another's: it is skipped and the monitor shows it as "not started".

**Mac fallback:** `./scripts/install_fallback.sh` (safe to re-run), `./scripts/uninstall_fallback.sh` to remove;
pause with `touch ~/alpha-bot-fallback/DISABLE`; log `~/alpha-bot/logs/fallback.log`. After a dependency bump:
`PIP=".venv/bin/python -m pip" bash scripts/pip_install.sh dev`.

**The doc gate:** a `pre-push` hook (`scripts/check_docs.py`) blocks a push unless `ISSUES.md` was updated,
`ARCHITECTURE.md` was updated on a structural change, and the capped docs stay within their size limits
(CLAUDE.md §2). Git doesn't run hooks that arrive in a clone, so each clone turns them on with `setup.sh`.

## Commands

```bash
./scripts/local_dryrun_all.sh                    # practice run of every job on the Mac, no orders (~2 min)
./scripts/local_dryrun_all.sh --ref last-green   # exactly the code trading runs
.venv/bin/python -m alpha_bot.execution.live --slot slot2           # dry run of one slot (its own keys)
.venv/bin/python -m alpha_bot.backtest --strategy trend_sma --symbols SPY --start 2016-01-01
.venv/bin/python -m alpha_bot.backtest.research --strategy momentum_12_1 --params '{"top_n": 50}'
PYTHONPATH=src .venv/bin/python -m alpha_bot.monitor --root ../paper-reports --slot slot1 --weekly force --dry-run
PYTHONPATH=src .venv/bin/python scripts/forward_exam.py status       # forward exam, read-only
```

Research runs are hard-limited to 2016–2022 and every run is logged in `research/trials.csv`. The 2023+ holdout is
reachable only through `python -m alpha_bot.backtest.holdout`, which refuses without
`--i-understand-this-is-the-final-test` and logs every look. Autonomous research (pre-registration first, the runner
enforces the rules, it can never trade): `research/README.md` and `ops/routines/research_engineer.md`.

## Repo docs

| File | What's in it |
|---|---|
| `README.md` | This overview |
| `CLAUDE.md` | Operating rules for Claude |
| `ISSUES.md` | Current work, decisions, backlog (lower priority: `docs/BACKLOG_LATER.md`) |
| `ARCHITECTURE.md` | The code map and data flows; detail in `docs/architecture/` |
| `RESEARCH.md` | Graded summary of all research; detail in `research/topics/` |
| `docs/GO_LIVE.md` | Going live with real money: gates, caps, kill switch, first 30 days. **Not live yet** |
| `docs/history/` | Archived history |

## Disclaimer

This is a personal learning project, not financial advice. Never trade money you can't afford to lose.
