# alpha-bot

An experiment in building an automated stock-trading bot that tries to beat the market,
even if only by a little.

> **Honest framing:** most strategies, retail and professional, fail to beat a plain
> S&P 500 index fund once fees, slippage, and taxes are counted. The goal here is to learn
> and to *measure* honestly. The benchmark is always "what if I had just bought SPY?"

> **Jeff:** just ask Claude in a session ("how goes it?"). There is no dashboard to check; the reports on the
> `paper-reports` branch are machine inputs for Claude and the self-healing code.

## Status

🟡 **Paper trading starts Mon 2026-11-02** (3 Alpaca paper accounts plus virtual forward tests, and a 4th paper account as a day-trade lab once its secrets are set).
No real money.

| | Where it stands (2026-10-31) |
|---|---|
| **Slot 1: B1** (SPY + volatility dial) | Passed its 2016–22 and 1993–2015 tests. **Narrowly failed its one-shot 2023+ final test** (Sharpe 1.344 vs SPY 1.356; smaller drawdown). Kept as the paper reference |
| **Slot 2: B1 + multi-asset trend** | Passed its pre-registered tests (2008: about −5% vs SPY −37%). Earns less than SPY in bull markets |
| **Slot 3: Carver trend combination** | Passed its pre-registered tests. A drawdown reducer |
| **Core portfolio** (all three combined) | Passed its pre-registered tests and the extra robustness gates (nearby settings, 7 of 7 foreign markets). **Next in line for the final test** once its paper-trading wrapper is built. Weak spot: on a day when stocks, bonds and gold all fall, it loses about 70% as much as SPY |
| **Slot 1: B1** (SPY + volatility dial) | Passed its 2016–22 and 1993–2015 tests, but its edge over SPY after T-bill interest is thin (2016–22: 0.67 vs 0.61; 1993–2015: 0.43 vs 0.41). **Failed its one-shot 2023+ final test** (Sharpe 1.34 vs SPY 1.36; 0.99 vs 1.05 after T-bills; smaller drawdown). Kept as the paper reference |
| **Slot 2: B1 + multi-asset trend** | Passed its pre-registered tests (2008: about −5% vs SPY −37%). Better return per unit of risk than SPY after T-bills (2016–22: 0.75 vs 0.61), but less return: 6.6% a year vs 11.6% |
| **Slot 3: Carver trend combination** | Passed its pre-registered tests. A drawdown reducer; only slightly better than SPY per unit of risk after T-bills (2016–22: 0.65 vs 0.61) |
| **Core portfolio** (all three combined) | Passed its pre-registered tests (after T-bills, 2016–22: 0.75 vs SPY 0.61; 6.7% a year vs 11.6%). **Next in line for the final test** after robustness gates, which it must pass on both Sharpe conventions |
| **Slot 5: Growth** (core portfolio scaled up with 2×/3× leveraged ETFs, no margin) | Passed its pre-registered tests (2026-11-01): 1993–2015 earned 11.1% a year vs SPY 8.9% with about the same swings (20% vs 19% a year) and a smaller worst crash (−46% vs −55%); beat foreign buy-and-hold in 6 of 7 markets. **Not a smooth ride**: a 1987-style crash costs about a third (like SPY), 2008 about −35% peak to trough, and a bad year can be −40%. Waits for its paper keys as GitHub secrets; on the virtual list from 2026-11-02 |
| Stock picking, day trading, AI/ML, text signals, macro timing | Tested honestly. Nothing beat SPY after costs and multiple-testing corrections (see research/topics/backtest-results.md) |
| Broader trend sleeve (33 ETFs instead of 6) | Failed its pre-registered test. It did better on its own but moved too much with stocks to help B1, so slot 2 keeps the 6-ETF sleeve |

Honest summary: the bot today is a **smoother-ride S&P 500**, with much smaller crashes, not a
market-beater. B1 grows at roughly SPY's long-run rate; the trend and core portfolios grow more slowly.
The numbers above are Sharpe ratios after T-bills: return per unit of risk, after counting the interest
cash earns. The older rf = 0 figures made cash-heavy mixes look better (research/topics/results-audit-holdouts.md → Key results
restated). See [`ISSUES.md`](./ISSUES.md) for what's in progress.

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
| `RESEARCH.md` | Both | Graded summary of everything researched (≤ 40k chars); detail per topic in `research/topics/` (see `research/README.md`). Checked before any new web search |
| [`docs/GO_LIVE.md`](./docs/GO_LIVE.md) | Both | Going live with real money: what you decide, the gates Claude checks, how to stop it, the first 30 days. **Not live yet** |

## Setup (after cloning)

```bash
./scripts/setup.sh                                 # turns on the repo's git hooks (required)
python3.12 -m venv .venv && PIP=".venv/bin/python -m pip" bash scripts/pip_install.sh dev   # the locked versions
.venv/bin/pip install -e ".[ml]"                   # optional: ML research (E1); macOS: brew install libomp
cp .env.example .env                               # then add your Alpaca *paper* API keys
.venv/bin/pytest -q                                # run the tests (add `-n auto` for all cores: pytest-xdist)
```

If you open the repo in **Claude Code**, you can skip this step: `.claude/settings.json`
runs `setup.sh` at the start of every session if the hooks aren't on yet.

### The doc gate

A `pre-push` hook ([`scripts/check_docs.py`](./scripts/check_docs.py)) **blocks `git push`**
unless:

- `ISSUES.md` was updated in the commits being pushed,
- `ARCHITECTURE.md` was updated if the push makes a structural change (a file added, deleted or renamed under
  `src/`, `scripts/` or `.github/workflows/`, a `pyproject.toml` dependency change, or any change to
  `config/paper_slots.yml` / `config/budget.yml`; editing existing files alone doesn't need it), and
- `CLAUDE.md`, `RESEARCH.md`, `ARCHITECTURE.md` and `ISSUES.md` are each 40,000 characters or fewer (warning
  above 32,000), and each `research/topics/*.md` 60,000 or fewer. Old history lives in `docs/history/` (uncapped).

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

The bot trades nine Alpaca **paper** accounts ("slots", three per Alpaca login) by itself, with no human in the loop,
and follows a few more strategies "virtually" (simulated on live prices, no account). Which
strategy runs where is set in **`config/paper_slots.yml`**. Each real account has to answer a
question a simulation can't (slot audit, 2026-11-01, ISSUES.md):

| Slot | Role | Strategy | The question only this account answers | Paper account |
|---|---|---|---|---|
| slot1 | champion | `spy_voltarget` (B1): S&P 500 vs Treasury bills, steady risk | Do real fills track the simulator well enough to go live (GO_LIVE G3 shadow test)? | PA33TQDMN ($100k) |
| slot2 | flagship | `superbot_growth` (SB-3): the growth core plus 20% gold and a small-cap value tilt (AVUV), 20% volatility via leveraged ETFs; never borrows. Switched from `stmom_top500_long` (R2-1) on 2026-11-29; the first run sells the old stocks (`strategy_switch`) | Real fills of the flagship candidate (its simulated twin `sb3_superbot` keeps running) | PA3KM8HIF ($1M) |
| slot3 | learning (large caps) | `quality_core` (A1, failed its bar): 50 quality stocks of the 500 most traded, monthly | Real single-stock fills vs the flat 5 bps cost model; forward record | PA3N9OKES ($1M) |
| slot4 | day-trade lab | learning experiment: overnight QQQ/SPY bought in the closing auction, sold in the next opening auction (see below) | How realistic are auction fills? | PA3JTDXQT ($100k) |
| slot5 | growth | `core_growth`: the core portfolio scaled to 20% volatility with leveraged ETFs (UPRO, TMF, TYD, UGL, EFO); never borrows | Go-live shadow test for the growth version; real fills of leveraged ETFs | PA3TDVDQG (second login) |
| slot6 | learning (small/mid caps) | `smallmid_composite` (SM-1, failed its bar by 0.01): 100 small/mid-cap names (most-traded ranks 501–2000), monthly | Real small-cap fills vs the modeled cost (max(15 bps, 0.10 × typical daily range)), the uncertain part of SM-1's backtest | PA3ZM6X06 ($1M, second login) |
| slot7 | day-trade lab 2 | learning experiment, same machinery as slot4 with different rules: SPY bought at the close only after a ≥ 1.5% down day; IWM (small caps) and TLT (long Treasuries) every night; all sold at the next open | Does the overnight move differ across asset classes, and does a big down day bounce overnight? More auction-fill samples | PA320QDK4 ($100k, third login) |
| slot8 | core shadow test | `core_portfolio` (R4-1): the core portfolio (SPY, EFA, IEF, TLT, GLD, DBC, BIL), 2% collar | GO_LIVE G3 paper shadow test for R4-1: its own real fills vs the simulator (the virtual entry stays for comparison) | PA3SWK4K4 ($1M, third login) |
| slot9 | control | `buy_and_hold` SPY through the same engine, collar and checks | Pure paper-execution noise: every slot's return is also shown "vs control" | PA3KSYXFK ($1M, third login) |
| virtual | forward tests | `spy_vixtarget`, `etf_trend_sleeve`, `b1_trend_blend`, `spy_carver`, `core_portfolio`, `core_growth` | none (same ETFs as slots 1 and 5, 0.90–0.99 correlated with them) | none |

The learning slots (slot3, slot6) are forward tests of strategies that failed their pre-registered bars.
They will not be proposed for real money without a new pre-registration. Stock slots trade once a
month; on other days they only check the account. They log each order's real cost
(`reports/<slot>/costs.csv`), and the weekly report has a "modeled vs real cost" line. Alpaca paper
fills are simulated, so these costs are a lower bound on live costs.

A GitHub Actions workflow (`.github/workflows/paper-trade.yml`) runs every weekday morning before
the market opens, once per slot (each with only its own keys), then updates the virtual tests:

1. It checks the market clock and calendar. On holidays, outside 06:00–09:25 ET, or after
   today's run has finished, it does nothing.
2. It checks that the broker's positions match what the bot expects. If they don't, it stops
   for the day and tries again next run.
3. It downloads recent prices and asks the strategy for its target portfolio. A monthly
   strategy only trades on the first trading day of a new month.
4. It runs the safety checks: bad or stale prices, impossible weights, unusually large trading.
   If any fails, it places no orders.
5. It places orders that fill at the opening price as the backtests assume. All paper slots
   use *collared* limit orders (`order_policy` in `config/paper_slots.yml`): the bot won't pay more
   than 2% above (or sell more than 2% below) the previous close, 5% for slot 5's leveraged funds. If the open gaps
   past that, the order simply doesn't fill and the next run retries at a fresh price. This
   protects against selling into a flash crash. Each order has an ID derived from the date, slot, strategy, symbol, and side, so a repeated
   run never trades twice and two accounts can never be confused.
6. It writes a report.

**Where to look:** daily reports are on the **`paper-reports`** branch, in
`reports/<slot>/YYYY-MM-DD.md` (with a `.json` copy; slot1's history before the slots lives in
`reports/paper/`). Virtual tests: `reports/virtual/leaderboard.md` and
`reports/virtual/<strategy>/latest.md`. Each report shows equity, cash, positions,
the orders placed or skipped and why, every safety check, the return since the start next to
SPY's, and the **shadow test** (actual fills vs the opening prices the simulator assumed, and
the paper-vs-simulator tracking gap). `runs.log` and `alerts.log` are in the same folder.

To run it by hand:

```bash
.venv/bin/python -m alpha_bot.execution.live --slot slot2                          # dry run of a slot (config + its own keys)
.venv/bin/python -m alpha_bot.execution.virtual --all --root ../paper-reports       # update the virtual forward tests
.venv/bin/python -m alpha_bot.execution.live --strategy buy_and_hold                # dry run (default): plans, places nothing
.venv/bin/python -m alpha_bot.execution.live --strategy buy_and_hold --execute      # really submits to the PAPER account
.venv/bin/python -m alpha_bot.execution.live --strategy momentum_12_1 --params '{"top_n": 50}'
```

Setup for the scheduled bot: repo secrets `ALPACA_API_KEY`/`ALPACA_SECRET_KEY` (slot1),
`ALPACA_PAPER2_API_KEY`/`ALPACA_PAPER2_SECRET_KEY` (slot2) and
`ALPACA_PAPER3_API_KEY`/`ALPACA_PAPER3_SECRET_KEY` (slot3) and `ALPACA_PAPER6_*` (slot6), all paper keys. A slot whose keys are
missing refuses to run (it never borrows another slot's keys). Optional repo variables:
`ALPACA_PAPER3_API_KEY`/`ALPACA_PAPER3_SECRET_KEY` (slot3) and `ALPACA_PAPER5_API_KEY`/`ALPACA_PAPER5_SECRET_KEY`
(slot5), all paper keys. A slot whose keys are missing never borrows another slot's keys: the workflows skip it
with a notice (the job still succeeds) and the monitor shows it as "not started". Optional repo variables:
`PAPER_STRATEGY`, `PAPER_PARAMS`, `PAPER_SYMBOLS` (override **slot1 only**, for back-compat) and
`ALPHA_BOT_KILL_SWITCH` (`halt` stops trading, `flatten` sells everything at the next open; all
slots). Slots 7–9 (third login) use `ALPACA_PAPER7_*`, `ALPACA_PAPER8_*`, `ALPACA_PAPER9_*`. Actions usage: about
920 of the 2,000 free minutes a month for the scheduled jobs (9 slots, since 2026-11-03), plus release checks and
spare-minute jobs; see "GitHub Actions minutes" below.
The workflow never trades live: `TRADING_MODE=paper` is hardcoded, and the broker adapter
refuses live mode.

### The day-trade labs (slots 4 and 7, learning experiments)

Every intraday idea we backtested failed after costs, so slot4 doesn't try to make money: it
learns how real (paper) auction orders behave. Its own workflow (`.github/workflows/daylab.yml`)
runs twice a day on weekdays:

- **Afternoon (~15:20 ET, decision no later than 15:44):** if QQQ or SPY fell more than usual
  between 15:00 and now (the bottom third of the same window over the past year), it buys in the
  closing auction (a market-on-close order, sent before Alpaca's 15:50 cutoff). A second part buys
  QQQ every afternoon as a baseline. 30% of the account each, never borrowed money.
  **On paper (since 2026-11-03)** Alpaca doesn't run a real closing auction (Monday's market-on-close buys
  expired unfilled), so the same decision is sent instead as a normal limit buy at about 15:52 ET, just above
  the last price, by a second afternoon run. Its fill is still compared with the official closing price.
- **Morning (~08:50 ET):** it sells everything in the opening auction (a market-on-open order,
  before 09:28). Nothing is ever held into a second day; if the morning run is missed, the next run
  sells at market and raises an alert.
- **What it measures:** each fill vs the official closing/opening auction price (from the next day's
  daily bars). `reports/slot4/fill_realism.csv` and `trips.csv` on `paper-reports`, and the
  "Day-trade lab" section of the Friday report.

**Slot7** runs on the same schedule and code with its own account and different rules: SPY is bought at
the close only when it is at least 1.5% below the previous day's close (a bet on an overnight bounce),
and IWM (small caps) and TLT (long Treasury bonds) are bought every night, 30% each, to compare the
overnight move across asset classes with slot4's QQQ. Like slot4, it is learning data only: these rules
were never backtested and nothing here can be promoted to real money. Rules that need a trade at any
other time (fading the opening gap, intraday breakouts) can't run reliably on GitHub's late-starting
schedule, so the labs only use the closing and opening auctions.

Setup: repo secrets `ALPACA_PAPER4_API_KEY` / `ALPACA_PAPER4_SECRET_KEY` (slot4) and `ALPACA_PAPER7_*`
(slot7). Without them a lab does nothing. By hand:
`PYTHONPATH=src .venv/bin/python -m alpha_bot.execution.daylab run --slot slot7 --root ../paper-reports`
(dry run; `--now 2026-10-30T15:32` simulates a time).

### Monitoring and the weekly report (nothing for Jeff to do)

A second workflow (`.github/workflows/monitor.yml`) runs every weekday after the market closes
(21:30 UTC). It checks that the morning run happened, that orders filled, that the account looks
sane, and that real results track the simulation. It also re-runs the test suite and a practice
(dry) run. **It never emails anyone and never opens GitHub Issues.** Everything is written as
files on the `paper-reports` branch:

- **`reports/weekly/YYYY-MM-DD.md`**: every Friday, a plain-English report covering every
  account: which strategy is doing best and what that means, then for each account how it did vs
  the S&P 500 this week and since the start, what it owns, trades and why, alerts, and a
  green/yellow/red health line, then the virtual leaderboard. Optional reading. The ranking table
  has a "vs control" column (each account's return minus the buy-and-hold SPY control account's,
  slot9, over the same days) and a "How noisy are paper fills?" paragraph: the control vs SPY's
  price move (paper-execution noise) and vs SPY's official total return (adds the dividends paper
  accounts never receive). An "Is each account behaving normally?" section says where each
  account's recent numbers fall in the range its strategy showed in pre-2023 backtests ("slot5 is
  at the 30th percentile of what we expected: normal"); numbers outside the 5th-95th percentile are
  logged as notes for a closer look and never pause trading (`config/expected_bands.json`).
- `health.json` (all slots combined), `health/<slot>.json` and `alerts/<slot>/open|resolved/*.json`:
  precise, machine-readable details for the scheduled maintenance check (Claude).

When something is wrong the bot protects itself automatically. It pauses new trades (positions
are held), keeps checking daily, and resumes by itself once the problem has cleared (2 clean
checks for a safety pause, 1 for smaller issues). It also catches up on any trade it skipped.
It retries broker errors, cancels its own leftover orders, and never trades on stale prices. Self-healing never
changes the strategy or its settings. Tiers: ARCHITECTURE.md → Data flows → Monitoring; the full threshold table is in
[`docs/history/architecture-detail-2026-11-01.md`](./docs/history/architecture-detail-2026-11-01.md) (Monitoring data flow) and `monitor/tiers.py`.

### Backup runner on the Mac (if GitHub doesn't run)

If GitHub Actions doesn't run a job (the free minutes run out, an outage, a schedule that never
fires), the Mac can run it instead. It checks the `paper-reports` branch a little after each
scheduled time and runs only what is missing, with the same command and the same safety checks,
then saves the result to the same branch. It can't place an order twice, even if GitHub runs late.
The Mac must be awake around **06:12–06:30 Pacific** on weekdays (that's the run that trades; also
12:40–12:57 and 15:00 for the day-trade labs and the monitor). If the Mac sleeps through, it simply does
nothing that day. Details: ARCHITECTURE.md → Data flows → Local fallback.

Before that, the Mac first asks GitHub to run a missed job right away (about 15 minutes after its scheduled
time; on Monday 2026-11-02 none of GitHub's trading schedules fired). This takes a few seconds, at about
05:06–06:06, 06:43–06:48, 12:31–12:48 and 13:46–14:46 Pacific. GitHub's servers then do the work, and the Mac
runs a job itself only if GitHub still hasn't done it by the deadline.

```bash
./scripts/install_fallback.sh      # install (safe to re-run)
./scripts/uninstall_fallback.sh    # remove
```

Pause it without uninstalling: `touch ~/alpha-bot-fallback/DISABLE`. Log: `~/alpha-bot/logs/fallback.log`.

**Practice run on the Mac** (no orders, writes nothing real, no GitHub minutes): runs every trading and monitor
job the way GitHub does, each account with only its own keys, on a scratch copy of `paper-reports`, and prints
one row per job (status, orders, clipped legs, warnings, seconds). Exit code is non-zero if any job failed.

```bash
./scripts/local_dryrun_all.sh                    # this checkout's code (~2 min)
./scripts/local_dryrun_all.sh --ref last-green   # exactly the code trading runs
./scripts/local_dryrun_all.sh --jobs paper --slots slot2 --now 2026-11-02T08:50
```

To run the monitor by hand against a local checkout of `paper-reports` (writes nothing):

```bash
PYTHONPATH=src .venv/bin/python -m alpha_bot.monitor --root ../paper-reports --slot slot1 --weekly force --dry-run
PYTHONPATH=src .venv/bin/python -m alpha_bot.monitor.combined --root ../paper-reports --weekly force --dry-run
```

### How updates reach trading (verified releases; nothing for Jeff to do)

Development lands on `main` all day, but the trading accounts never run a change the moment it is merged.
A weekday 07:15 UTC run of `release.yml` (budget below) checks `main`: lint, the full test suite, and a practice run (dry run, no orders) of
every account, both day-trade labs, the virtual tests, and the monitor, each with its own keys. Only
when **all** of them pass does it move the `last-green` tag to that commit and add a permanent record
(`release/history/<time>-run<id>` tag). Every trading run, and the Mac backup, uses the commit `last-green` points
to (code and `config/`); state stays on `paper-reports`. A change that fails any check simply never trades.

1. **Seed (once, right after this is merged):** the main session tags the current verified `main` (ruff + pytest
   green locally) as the first release, then checks the next trading run's log says `source last-green`:
   ```bash
   git fetch origin && SHA=$(git rev-parse origin/main) && REC=release/history/$(date -u +%Y%m%dT%H%M%SZ)-run0 && \
     git tag "$REC" "$SHA" && git tag -a last-green -m "seed: $SHA" "$SHA" && \
     git push --atomic origin "refs/tags/$REC" refs/tags/last-green
   ```
   (Or `gh workflow run release.yml` right after the merge: it promotes on its own if every check passes, in
   ~16-20 minutes; the merge push starts it only because it edits workflow files.) Until a release exists,
   trading runs `main` HEAD and every run logs a `no_green_release` alert.
2. **Roll back** to an earlier green release: `bash scripts/rollback_release.sh <sha>` (refuses any commit without
   a green record; always use the script: its tag message is what turns the hold on). This tag move is the one
   allowed force push (tags only, never a branch). **Rollback hold:** after a rollback nothing is promoted on its
   own (every newer commit still contains the code rolled back from) until the fix is on `main` and someone runs
   `gh workflow run release.yml` (a dispatch verifies main and moves the tag on). Rolling forward to the NEWEST
   green record with the same script is a re-promote and leaves no hold. `RELEASE_FREEZE=1` (repo variable) holds
   any promotion.
3. **Test a branch by hand:** dispatch any trading workflow with `ref` = the branch (default `last-green`).
4. **What's running:** `health.json` → `release` (sha, age, the latest
   automatic check's outcome); LOG alerts if a run used untested `main`, the tag was missing or hand-moved, no
   release was promoted for 3 days while `main` moved on (`release_stuck`), the newest `release.yml` run did not
   pass (`release_failed`, same evening, from the minute-budget data the monitor already reads), or a rollback
   hold is on (`release_hold`, from the tag's message).

Safety details: if `last-green` is deleted or points to a commit with no record, trading uses the newest recorded
commit; a promote that lands while a job starts can't split it (jobs check out the resolved sha); the tag only moves
from a run on `main`, forward (an older re-run can't move it back) and atomically with its record. Older code
refuses state written by a newer schema version (HALT_SAFE `state_schema_newer`) instead of misreading it.
Package versions follow the release as well (next section), and the data caches carry a format marker
(`data/cache_format.py`): a cache written by another format, pandas or numpy is moved aside and rebuilt cold (one
slower run), never read. Whoever changes what a cache file holds bumps `FORMATS` (a test insists).

**Dependency updates.** `pyproject.toml` keeps the version ranges; the exact versions, with the sha256 of every
file, are locked in `requirements.txt` (what trading installs) and `requirements-dev.txt` (+ pytest, ruff, ...;
what the tests install), pinning the same versions. Every workflow installs through `scripts/pip_install.sh` from the
commit it checked out, in pip's hash-checking mode, so a new pandas or alpaca-py on PyPI can't reach trading
between the 07:15 verification and the 12:50 run, and a rollback rolls the packages back too. To bump: edit
`pyproject.toml` if a range changes, run `UV=<path to uv> bash scripts/lock_deps.sh` (`python3 -m pip install uv`
in any scratch venv), commit both files: a normal change that trades only after `release.yml` passes with it.
`tests/test_deps_lock.py` fails if `pyproject.toml` changed without a fresh lock. The Mac backup uses
`~/alpha-bot/.venv`; after a bump: `PIP=".venv/bin/python -m pip" bash scripts/pip_install.sh dev`.

**Residual risk:** GitHub always runs the workflow *files* of `main` as they are when a schedule fires, so a broken
edit to `.github/workflows/*.yml` reaches trading immediately, release or not. The workflows are kept thin (check
out the release, run its code) and `release.yml` runs (workflow check first) on every push that edits a
workflow file, so a broken edit shows as a red run within minutes; nobody is notified, though. Requiring
that check before merging (branch protection) isn't offered for private repos on GitHub Free, and would also block
the cloud routines that push straight to `main`. If the repo ever moves to a paid plan: Settings → Branches → Add
branch ruleset → target `main` → "Require status checks to pass" → add `release workflow check`.

Budget: ~17 minutes per verified run (1 when main differs from the release only in docs: nothing to verify; the
separate workflow check runs on workflow-editing pushes only). Code changes are verified once a weekday at 07:15 UTC (before the 12:50
UTC trading run), not on every push: main gets ~35 pushes a day and even a 3-minute check per push would spend
the month's spare minutes in days. An urgent fix: `gh workflow run release.yml`. Pushes that edit workflow files
also run it (at most 4 / 2 / 1 / 0 such runs a day by budget level); nothing runs in RED or into the reserve.

### GitHub Actions minutes (budget guard; nothing for Jeff to do)

The repo is private on GitHub Free: 2,000 Linux minutes a month, and with no payment method GitHub
**blocks every workflow** at the cap until the 1st of next month, which would stop paper trading. A
budget guard (`src/alpha_bot/ops/budget.py`) keeps that from happening and spends the spare minutes:

- It measures this month's billed minutes from the Actions API (each job rounded up to a whole minute),
  projects the month-end, and holds back a **reserve** for the jobs that must always run (paper trading,
  the day-trade lab, the slot monitors).
- **Levels:** *surplus* (spare minutes: optional checks from `config/budget.yml` are dispatched, aiming at
  about 1,950 but never into the reserve), *green* (everything runs), *amber* (the self-test runs on
  Mondays only, the data prewarm only before the monthly rebalance, the virtual forward tests every 2nd
  weekday), *red* (only trading and monitoring). Trading and monitoring are never skipped.
- The daily monitor writes the level, minutes used / projected, the reserve and the simulated odds of
  hitting the cap to `health.json` (`budget`) and `ops/budget.json`; the Friday report says it in plain
  English. Skipped jobs are logged there, never emailed.
- **No waste (2026-11-03):** every job bills at least a whole minute, so retries and the crons that only matter
  in the other daylight-saving season first ask a small keyless "gate" job (`src/alpha_bot/ops/precheck.py`,
  1 minute) whether there is anything to do; the trading jobs are skipped only when the gate is sure (today's run
  already finished, outside the order window), and run whenever it isn't. The evening self-test reuses the
  release check's test result for the same code instead of re-running it. Roughly 1,370 → 920 scheduled minutes a
  month; the morning release check (~17 minutes when code changed, 1 when only docs did) comes on top.
- **Practice runs** (a manual run with "execute" off; any manual monitor run) are welcome: they are refused only
  when they would eat into the reserve or pass today's even share of the spare minutes (at least 60 a day).
  Tick `force` to run one anyway (logged).
- Force a level with the repo variable `BUDGET_OVERRIDE` (`surplus` | `green` | `amber` | `red`).
- By hand (read-only): `gh auth token | .venv/bin/python src/alpha_bot/ops/budget.py report --full --token-stdin`.

Rules and thresholds: ISSUES.md → Decisions (Actions minute budget); structure: ARCHITECTURE.md.

## How autonomous research works (no human, no Mac)

The bot can now test new strategy ideas on its own, so it keeps learning while nobody is watching, without
being able to cheat or to trade.

1. **Write the idea down first.** A research agent (Claude in the cloud) writes the strategy code and a
   *pre-registration*: a file in `research/prereg/` that says, before any result exists, exactly what will be
   tested, on which years, at what trading costs, and what counts as a pass. Its top block is machine-readable
   (format in `research/prereg/TEMPLATE.md`). It commits both on its own branch (never `main`).
2. **Run it.** Either on the agent's own machine, if it can reach the free data sources:
   `PYTHONPATH=src .venv/bin/python -m alpha_bot.research.runner run research/prereg/<file>.md`,
   or on GitHub (the `research-run` workflow, started *on the research branch itself* with the branch name and
   the file path; a run started on `main` is refused), which has the data caches. The GitHub run commits the results back to the same branch and attaches them as a download.
3. **The runner enforces the rules, so nobody has to.** It refuses to run a pre-registration that isn't
   committed, or that was changed after its first run (moving the goalposts), or that has more than 3 tuned
   settings, or that touches any date from 2023 on (those years are kept sealed for the one final exam). It
   logs every run in the results registry (`research/trials.csv`), so lucky winners are discounted by how many
   ideas were tried, and it compares everything with simply holding SPY over the same dates and costs.
4. **It can't trade.** Research runs set a lock (`ALPHA_BOT_RESEARCH_ONLY=1`) that makes any order to the
   broker fail immediately. On GitHub the paper-account keys are only passed when a test needs Alpaca's
   price data.
5. **It only uses spare GitHub minutes.** The research workflow runs only when the budget guard says there
   are surplus minutes. The switch in `config/budget.yml` is on since 2026-11-02, and only the `main` copy counts.
   Paper trading always comes first: trading and monitoring jobs never wait for, or lose minutes to, research
   (`tests/test_research_budget_safety.py`). In a tight month like November 2026 it will rarely run.
6. **Read the answer.** Each run writes `research/results/<id>.md`: PASS or FAIL against the bars set in
   advance, the gates every candidate must clear (Hansen SPA, Carver's speed limit, PSR and DSR), and, for a
   re-run, whether it reproduced the registry exactly. A PASS earns a place in the forward (paper) test, not
   real money.

`... runner validate <file>` checks a pre-registration without running it; `... runner status` lists them all.

**The daily research engineer.** A cloud Claude routine (prompt and settings: `ops/routines/research_engineer.md`)
runs this loop once a day at 23:00 UTC, without anyone:

1. It picks the top `queued` idea from `research/QUEUE.md`, at most one a day.
2. It writes the pre-registration and commits it first, then the strategy code and tests, on its own branch
   `research/<id>`.
3. It runs the research runner **in its own cloud session** (`scripts/research_dispatch.py sandbox-run`: no GitHub
   Actions minutes; fresh free data, no secrets, an empty home directory; earlier family members' saved returns are
   rebuilt from their own preregs) and commits the same result files the Actions run would. The helper refuses a
   branch that touches anything outside strategy code, tests, `research/` and the docs.
4. Only if the cloud session can't download the data (exit 6), or the idea needs Alpaca data, it falls back to the
   GitHub run (`precheck`, then `run`: spare minutes only; "try tomorrow", exit 75, means it stops).
5. It writes up the verdict on the branch and opens a draft pull request.

The main Claude session reviews and merges those pull requests: research never reaches `main` (or trading) on its
own. The routine may add one line to ISSUES.md → *Research inbox* on `main`; nothing else.

**The AI analyst (FWD-AI-1, forward-only).** A second cloud routine (`ops/routines/ai_analyst.md`, Tuesday–Saturday
03:30 UTC, on the Claude plan, not the paid API) reads the new earnings releases, 10-Qs and 10-Ks of the 100 largest
US companies straight from SEC EDGAR and scores each one with a fixed checklist (`ops/routines/ai_analyst_rubric.md`).
It commits only the score file `research/ai_scores/<date>.jsonl` (plus its one inbox line) on its own branch and opens a PR; the Mac's `fallback merge-scores` agent merges strictly validated score-only PRs into `main` every weekday evening (weekly maintenance is the backup; the routine never pushes to `main` itself). Two virtual
portfolios compare the plain cap-weighted top 100 (`top100_capweight`) with the same book tilted toward good scores
(`ai_tilt_top100`). There is no backtest, because the model already knows how 2016–2022 turned out. The rules were
fixed in advance (`research/prereg/forward_ai_analyst_2026-11.md`), and the first verdict is due 2027-12-01.

**FWD-AI-2 (variants, from the 2026-11-30 close).** A third routine (`ops/routines/ai_analyst_next400.md`, 05:00 UTC)
scores the earnings releases of the next 400 companies (ranks 101–500) with the same checklist into
`research/ai_scores_next400/`; `ai_tilt_next400` vs `next400_capweight` is a second, independent test. Two free
diagnostics reuse the top-100 scores: a 3-month hold (`ai_tilt_top100_h3`) and the best-vs-worst quintile spread
(`ai_q5_top100` − `ai_q1_top100`). Rules: `research/prereg/forward_ai_analyst_2026-11-02_v2.md`.

## Disclaimer

This is a personal learning project, not financial advice. Never trade money you can't
afford to lose.
