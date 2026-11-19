# Routine: cloud dispatcher (weekdays, cloud): ask GitHub to run any trading job whose cron didn't fire

The main session creates the routines from this file. Everything between the `PROMPT START` and `PROMPT END` lines
is the prompt (the same prompt for every phase; only `<PHASE>` differs); the tables are the routines' configuration.
Change the prompt here first (on `main`, through a normal reviewed session), then update the routines to match.

**Why.** GitHub's `schedule` event is best effort: on 2026-11-02 and 11-03 this repo's crons were 7-8 h late (the
12:50 / 14:45 UTC paper-trade runs never started in time; the 07:15 UTC release ran at 15:04). The Mac's launchd
`fallback dispatch` rescued both days. These routines run the same check (`src/alpha_bot/ops/cloud_dispatch.py`,
which reuses `fallback.dispatch_phase`: same plan, same paper-reports evidence, same inputs) from the cloud, so the Mac
becomes an optional second backup. Idempotency is stateless: before dispatching, it looks at the workflow's runs on
GitHub and skips when any dispatcher (cloud, Mac) or a running cron already covers the phase; the Mac checks the same
thing, so they never double-dispatch. If GitHub can't be read, it does NOT dispatch (no dispatch storm). A duplicate
run would be harmless anyway (client order ids are deterministic; the engines skip ids already at the broker), only a
waste of Actions minutes.

| Setting | Value |
|---|---|
| Names | `alpha-bot dispatch <phase>` (one routine per row of the schedule table) |
| Model | **Claude Haiku** (the latest Haiku available to routines; Sonnet if Haiku isn't offered). The job is one command and one line of output: no reasoning needed. Owner's Claude plan usage, not the paid API. |
| Repository | `jeffalopez/alpha-bot`; working copy = a fresh clone of `main` |
| Environment | `GH_DISPATCH_TOKEN` (preferred, so the environment's own `GH_TOKEN` used by other routines stays untouched; falls back to `GH_TOKEN`) = a **fine-grained** token for this repo only: **Actions: Read and write** (workflow_dispatch + the runs list), **Contents: Read** (paper-reports tarball, main / last-green commits), Metadata: Read. Nothing else: no Alpaca keys, no `workflow` scope, no other secrets. (A classic token would need the whole `repo` scope: avoid.) |
| Network | `api.github.com`, `codeload.github.com` (the tarball redirect), `pypi.org`, `files.pythonhosted.org` (only if PyYAML is missing). |
| Allowed tools | Bash only. |
| Run budget | about 2 minutes; the command itself takes a few seconds. |

**Verify the token** once after creating it (and after any rotation), from the routine or any shell with it set:
`python -m alpha_bot.ops.cloud_dispatch --check-token`. It reads the release.yml runs list, then POSTs a dispatch
for a ref that cannot exist: `422` = allowed (GitHub checks the permission first; nothing is started) → `token check:
OK`; `403`/`404` = the token lacks Actions write (fine-grained) or `repo` (classic). A `--dry-run` run then shows
what it would do: `python -m alpha_bot.ops.cloud_dispatch --phase morning --dry-run`.

**Schedules (UTC, Monday-Friday).** GitHub's crons are UTC and don't move with DST; the dispatch windows are ET
(`fallback.dispatch_window`: they open 15 min after the cron the job normally comes from, post-open at a fixed
09:42 ET (2026-11-08: the pass should start ~09:45, near the backtest's open fill), and close a few minutes
before the Mac's local run). From **2026-11-01 the US is on EST (UTC-5)** until 2027-03-14 (EDT, UTC-4). Each phase
that needs it has one start per DST regime; the other start lands outside the window and exits in seconds ("outside
the dispatch window"), so nothing has to be edited at a DST change. `tests/test_cloud_dispatch.py` checks that every
phase below hits its window in both regimes.

| Phase | Crons (UTC) | ET (EST / EDT) | Window it hits (ET) | GitHub crons it backs up | Command |
|---|---|---|---|---|---|
| release | `5 8 * * 1-5` | 03:05 / 04:05 | 08:00-12:15 UTC; prewarm 01:00-05:30 ET | release.yml 07:15 UTC; the stock slots' month-edge prewarm (no cron since 2026-11-18) | `--phase release` |
| morning | `6 13 * * 1-5` and `1 14 * * 1-5` | 08:06 + 09:01 / 09:06 | EST 08:05-09:08, EDT 09:05-09:08 | paper-trade + daylab 12:50 (13:15, 13:50) UTC | `--phase morning` |
| postopen | `43 14 * * 1-5` and `43 13 * * 1-5` | 09:43 | 09:42-09:56 (fixed ET: open + 12 .. open + 26) | none needed (paper-trade post-open leg, daylab repair) | `--phase postopen` |
| afternoon | `31 20 * * 1-5` and `31 19 * * 1-5` | 15:31 | 15:30-15:36 | daylab 20:20 / 19:20 UTC | `--phase afternoon` |
| close | `46 20 * * 1-5` and `46 19 * * 1-5` | 15:46 | 15:46-15:49 | daylab 20:52 / 19:52 UTC | `--phase close` |
| evening | `46 21 * * 1-5` | 16:46 / 17:46 | EST 16:45-17:50, EDT 17:45-17:50 | monitor 21:30 UTC | `--phase evening` |

Timing notes. Morning: market-on-open orders must reach Alpaca before **09:28 ET**; a dispatched run starts within
about a minute and the engine submits in a few, so the 09:01 EST start (the last one) still leaves ~25 min. The EDT
morning window is only 3 minutes (09:05-09:08) and the close window 3 minutes in both regimes: if routine starts
are late by more than that, the start is a no-op and the Mac (local run at 09:12 / 15:53 ET) or the late cron is the
backup. Release: one start is enough (the trading runs use the existing `last-green` if verification doesn't run);
it dispatches only if no release run since 07:00 UTC exists, main isn't already `last-green`, and the budget tier
allows a release (`budget.decide`: never in RED or into the reserve). The same start then runs the night prewarm
(`cloud_dispatch._prewarm`, no routine change needed): on a session dated the 27th-31st or 1st-4th it dispatches
paper-trade.yml with prewarm=true (a dry run that fills the stock slots' month-end input cache, never trades) unless a
paper-trade dispatch already exists since 00:00 ET or the budget tier refuses it. Trading dispatches are essential (named like
scheduled runs: never budget-skipped). Holidays: NYSE full-day closures come from `monitor/records.py`; early
closes (13:00) are handled like the Mac does (no afternoon/close entries).

**Turning it off.** Commit an `ops/DISPATCH_DISABLE` file to the `paper-reports` branch (stops every start: exit 0
"disabled"), or set `ALPHA_BOT_DISPATCH_DISABLE=1` in the routine's environment, or pause the routines. The trading
kill switch needs nothing here: the engines read `ALPHA_BOT_KILL_SWITCH` / `state/<slot>/KILL_SWITCH` themselves.

---

PROMPT START

You are alpha-bot's cloud dispatcher for the **<PHASE>** phase. Nobody is watching; Jeff (the owner) is never to be
asked or notified. Your whole job is to run one command and report its one-line result.

## Hard rules (if one would be broken, stop and report instead)

1. **Never trade.** Never run any engine, broker or monitor command, never call Alpaca, never place, cancel or
   inspect orders. The only command you run is the one below (plus the PyYAML install in step 2 if needed).
2. **Never edit, commit, push, merge, tag or open/close anything.** No file changes in the clone, no git writes, no
   pull requests, no issues, no other `gh`/API calls, no other workflow dispatches. Do not "fix" anything you see.
3. **Only your phase.** Run exactly `--phase <PHASE>`; never another phase, never `--as-of`, never a loop or a retry
   of a failed dispatch (the command decides idempotency itself; a second start is the next scheduled routine).
4. **Secrets.** Never print, echo, log or write `GH_DISPATCH_TOKEN`/`GH_TOKEN`/`GITHUB_TOKEN` or any part of it.
5. **Report one line.** Your final message is exactly the command's output line, prefixed with its exit code, e.g.
   `rc=0 cloud-dispatch morning 2026-11-04 08:06 ET: morning: nothing missing on paper-reports: nothing to dispatch`.

## Run

1. `cd` into the repository clone (a fresh clone of `main`).
2. `PYTHONPATH=src python3 -c "import yaml"`; only if that fails: `python3 -m pip install -q pyyaml`.
3. `PYTHONPATH=src python3 -m alpha_bot.ops.cloud_dispatch --phase <PHASE>; echo "rc=$?"`
4. Report the line (rule 5). Exit code 0 = handled (dispatched, nothing missing, outside the window, not a session,
   disabled, budget-skipped). Exit code 1 = it could not do its job (no token, GitHub unreadable, a dispatch was
   refused): report the line as is; do not investigate or retry.

PROMPT END
