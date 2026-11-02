# Adversarial review: verified-release pipeline (branch `worktree-agent-af6e53da9504e9bab`, 43f2ebc)

Reviewed 2026-11-02 (00:00-01:00 UTC), on a copy of `main` (fc15bc5) with the branch merged (one conflict in
`src/alpha_bot/ops/budget.py`: main's MR-1 `selftest_hold` and the branch's `releases_today`/`catch_up`; both
kept). Scope: `release.yml`, the four trading workflows, `ops/release.py`, `scripts/promote_release.sh`,
`scripts/rollback_release.sh`, `ops/fallback.py`, the state schema guard, the budget class `release`, README
"How updates reach trading", `tests/test_release.py`. Drills ran against local bare repos only; nothing was
pushed, no order was sent.

Facts used below: `ops/budget.json` on paper-reports (2026-11-01 23:24 UTC): tier GREEN, used 315 min,
reserve 1,422, **headroom 263 min** for the rest of November, projection 1,582 (without any release minutes).
`origin/main` got 68 first-parent commits on 2026-11-01 and this Mac alone pushed main ~35 times that day.
No `last-green` tag or release record exists on the remote yet.

Status legend: **FIXED** = implemented on this branch with tests; **OPEN** = recommendation, not implemented.

## Critical

### C1. Per-push cost would exhaust the Actions budget in about 3 days and then stop trading. FIXED
- **Scenario.** `release.yml` ran on every push to main. Two jobs start on every push whatever the guard
  says: `workflows` (never guarded: pip install + 5 test files, ~2 billed min) and `tests` (checkout,
  ls-remote, guard: >= 1 billed min, since jobs bill rounded up to the minute). That is >= 3 min x ~35 pushes =
  **~100+ min/day outside any cap**, on top of up to 2 verified runs (~16-20 min each) plus the nightly. The
  263 spare minutes would be gone in ~2-3 days. After that the unguarded jobs keep eating the essential
  reserve. Past 2,000 min, GitHub stops **all** Actions, trading included. The guard can't stop it because the
  spend is in jobs it doesn't control.
- **Fix (done).** `push` now has `paths: [".github/workflows/**"]`: only workflow edits, which are rare and are
  the edits that need a fast check (G1), start a run on push. Code reaches trading through a **weekday 07:15
  UTC pre-market run** (`cron "15 7 * * 1-5"`, before the 12:50 UTC trading run; weekend runs would verify
  code that can't trade until Monday's run re-verifies it anyway), or through `gh workflow run release.yml`
  for an urgent fix. Cost: ~16-20 min per weekday when main moved, ~3 min when it didn't.
- **Residual (M5).** Even that is ~340-420 min/month against 263 headroom (+~8 min of reserve release per
  weekday). Late in the month the reserve floor will skip some pre-market runs, so `last-green` can be 1-3
  days old (`release_stuck` LOG). Trading itself is safe: it keeps the last verified release.

## High

### H1. A rollback was undone by the next unrelated green commit. FIXED
- **Scenario.** v3 misbehaves live, so the operator runs `rollback_release.sh v1`. A cloud routine then pushes a
  docs commit v4, which still contains v3's code. The next release run verifies v4 (green: the tests didn't
  catch v3's problem in the first place) and promotes it. **v3's bug is back in trading** within a day. The
  only protection was remembering to set `RELEASE_FREEZE`, which the script didn't do and the README called
  optional.
- **Fix (done).** **Rollback hold.** `rollback_release.sh` writes the annotation `rollback: ...`.
  `promote_release.sh` refuses to move a `rollback:` tag unless `RELEASE_EVENT=workflow_dispatch` (exit 0, a
  warning). `release.yml`'s `Already released?` step skips the paid verification in the same case. Resume: once
  the fix is on main, run `gh workflow run release.yml`. Rolling forward to the **newest** record writes
  `repromote:` and leaves no hold. The README no longer offers the by-hand `git tag -f` equivalent, which would
  write no marker.
  Tests: `test_after_a_rollback_only_a_dispatch_moves_the_tag_forward_again`,
  `test_rolling_forward_to_the_newest_record_sets_no_hold`, and `test_already_released_step_drill` (runs the
  step's real shell against a bare repo).

### H2. slot1 could trade a strategy that was never verified. FIXED
- **Scenario.** `paper-trade.yml` passes the repo variables `PAPER_STRATEGY` / `PAPER_PARAMS` / `PAPER_SYMBOLS`
  (slot1 overrides) and `ALPHA_BOT_KILL_SWITCH`. `release.yml`'s dry run passed none of them, so with an
  override set, release verified slot1's default strategy while trading ran a different one.
- **Fix (done).** The slot job gets the same three `vars.*` values, and `ALPHA_BOT_KILL_SWITCH` is set at
  workflow level, as in paper-trade/daylab. The dispatch inputs `strategy`/`params` are manual by definition.
  Test: `test_release_slot_dry_run_sees_the_same_overrides_as_trading`.

### H3. main's untested resolver ran on any tag-fetch hiccup, in a job holding a write token and slot keys. FIXED
- **Scenario.** Every trading job first checks out main HEAD, then runs `git fetch last-green && git show
  last-green:release.py`. If that failed for any reason (a network blip, a rate limit), it fell back to
  **main's** `release.py`. That copy is untested and runs in a job with `contents: write` and the slot's keys
  in `env`. A buggy main resolver (for example, one returning main HEAD) would put untested code into a
  trading run.
- **Fix (done).** main's copy is used only when `git ls-remote --exit-code` says the tag does not exist
  (exit 2: the bootstrap case). Otherwise the step retries the fetch 3 times, and if the copy still can't be
  read, the step **fails**. This is the same outcome as a real remote outage, where the checkout would fail
  anyway. Changed identically in all 11 resolver steps. Test:
  `test_resolver_step_drill_main_copy_only_while_no_release_exists`, which runs the real step shell in three
  cases: no tag, tag, unreachable remote.

### H4. The full test suite slept ~6 real minutes, close to the 15-minute step timeouts. FIXED (pre-existing on main)
- **Scenario.** `tests/test_rehearsal_week.py` runs the Mac fallback with a test clock but the real
  `time.sleep`. With the GitHub status unknown, the fallback waits until open - 10 min, which is **368 s of real
  sleep**: the file alone took 6:08. The whole suite then takes ~9 min locally and more on a 2-core runner.
  Two jobs run it under a 15-minute limit: `release.yml`'s "Full test suite" step and `monitor.yml`'s self-test
  (timeout-minutes 15). If it times out, **every release fails, so no `last-green` ever exists** (trading stays
  on main HEAD). For the self-test it is worse: an "unknown failure", which by MR-1 is a DEGRADE hold on
  trading.
- **Fix (done).** The rehearsal passes `sleep=lambda _s: None`. The fallback's clock already advances by every
  sleep (`_slept`), so the rehearsal's behavior is unchanged. 368 s became 8 s.

### G1. Workflow YAML is always main's. OPEN (residual, documented)
- **Scenario.** A cloud routine or agent pushes a broken `paper-trade.yml` at 12:40. The 12:50 cron runs it,
  release or not. With the paths filter, that push starts `release.yml`, and its `workflows` job fails within
  ~2-4 min, but nothing reverts the edit and nobody is notified. Worse, a YAML that doesn't parse is
  **silently not scheduled**: no failed run appears at all. The only detection is the monitor's missed-session
  check (RESYNC) at 21:30 UTC, after the trading window has passed.
- **Fix (recommended, next session).** Turn each trading workflow into a ~15-line trampoline whose job is
  `uses: <owner>/alpha-bot/.github/workflows/<name>-body.yml@last-green` with `secrets: inherit`. A reusable
  workflow called by `owner/repo/path@ref` runs **that ref's** YAML, so the job bodies would follow the release
  too. Only the trampoline (cron + inputs) stays main's. Too large to do safely for tonight's run: it touches
  every trading job, the security tests and the key-isolation matrix. Until then, keep workflow edits rare and
  check the red X on the release run.

## Medium

### M1. Push storms and dispatches could cancel the verification that matters. FIXED
`cancel-in-progress: true` let any newer run kill a running one: a push during the nightly run, or a burst of
pushes, could starve verification all day. A cancelled run that had already billed >= 2 min of tests also
counted against the daily cap. Now `cancel-in-progress: false`: a running verification always finishes, and
GitHub still collapses pending runs to the newest one.

### M2. An urgent fix dispatched by hand was refused by the daily count. FIXED
Only `schedule` was exempt. Now `budget.release_catch_up()` also exempts `workflow_dispatch` from the daily
count. The tier and the reserve still bind it. Test:
`test_release_count_exemption_is_for_the_pre_market_run_and_deliberate_dispatches_only`.

### M3. Dependencies are unpinned. FIXED (follow-up branch, 2026-11-02)
**Done:** hash-locked `requirements.txt` / `requirements-dev.txt` (`scripts/lock_deps.sh`), every workflow installs via
`scripts/pip_install.sh` from the checked-out release; `tests/test_deps_lock.py`. Residual: the Mac venv (ISSUES).
`pyproject.toml` uses only `>=` ranges. Each trading job runs `pip install -e .` again, so a pandas, numpy or
alpaca-py release between the 07:15 verification and the 12:50 run reaches trading untested. A rollback doesn't
roll the dependencies back either.
**Fix:** commit a lock or constraints file generated on ubuntu-latest / py3.12 (`pip freeze` from a release
run). Use `pip install -c constraints.txt -e .` in release and trading alike, and have the release job verify
exactly that file. This is a pyproject/structure change, so it needs an ARCHITECTURE.md update.

### M4. Observability: a failing or skipped release is invisible for 3 days. FIXED (follow-up branch, 2026-11-02)
**Done:** LOG `release_failed` (newest release.yml outcome, kept in `ops/budget.json` by the existing refresh: no new
API calls) and `release_hold` (the tag annotation each job fetches) in `health.json` and the dashboard.
A budget-skipped run still counts as success (only `release_stuck` covers it).
Nothing notifies anyone (by design: hands-off). The only signals are a red run in the Actions tab and
`release_stuck` after more than 3 days. A rollback hold is visible only in the release log.
**Fix:** in the monitor's combined job (it already has a budget API client), read the latest `release.yml`
run's conclusion and the `last-green` tag's subject. Raise LOG `release_failed` the same day and
`release_hold` while a rollback hold is on, both into `health.json` and the dashboard. Optionally lower
`STUCK_DAYS` to 2 once releases are daily.

### M5. Budget capacity for releases is thin (see C1 residual). OPEN
~16-20 min per verified run against a monthly spare of ~260-370 min allows ~15-20 releases a month.
**Fix options:** (a) when `git diff last-green..HEAD` touches only docs (`*.md`, `research/`, `reports/`),
promote after `workflows` + `tests` only; (b) put `release` into the budget projection's scheduled profile
so the tiers anticipate it. `RELEASE_COST=16` probably understates the real cost (~20); the reserve check is
then slightly optimistic.

### M6. Dry runs don't cover every path trading takes. PARTLY FIXED
Not exercised by a release run: `--execute` order submission, `save_state`, `migrate_legacy` (execute only),
`push_paper_reports.sh`, the lab's entry/exit logic at real intraday times (the 07:15 UTC dry run is outside
market hours, so `--phase auto` sees no live window), `budget refresh` and `budget surplus --dispatch`. All are
covered by pytest only.
**Done:** the lab job now also runs `daylab monitor` (monitor.yml runs it every evening) on the copy.
**Open:** a lab dry run with `--now <today 15:20 ET>` once the data layer can replay the last session's bars.

### M7. One slot that can't pass its dry run blocks every release. OPEN
Examples: an account restricted at the broker, a key rotated wrongly, an Alpaca outage for one account. With
fail-fast and promote needing every check, no release can ship, including fixes for the other slots. Trading
stays safe on the old code.
**Fix:** a repo variable `RELEASE_SKIP_SLOTS`, honored only when that slot is also HALT_SAFE or unconfigured,
logged as a LOG alert. Its design needs care, so it is not implemented.

### M8. Caches carry no code version. FIXED (follow-up branch, 2026-11-02)
**Done:** `data/cache_format.py` marker (format + pandas/numpy) checked when the data layer opens a cache; a
mismatch moves it aside (cold rebuild); `tests/test_cache_format.py` fingerprints the writers. The pip cache key
follows `requirements.txt` and `--require-hashes` re-verifies every cached wheel. A rollback to a release from
before this guard is unprotected.
`data/cache/live`, `data/cache/daylab` and the pip cache are keyed by month/run, not by code version. After a
rollback, older code restores caches written by newer code; a format change there could crash the older engine.
The pip cache saved by a release run of unverified main is restorable by trading jobs, which is an attack
vector for malicious code only (wheels are not re-verified).
**Fix:** bump a `vN` in the cache key whenever a cache format changes, and add the test that
enforces it for state files.

## Low

- **L1. RED tier:** no release runs at all, the pre-market run included, until the 1st. Trading keeps the
  last-green it has, and an urgent fix needs `BUDGET_OVERRIDE`. This follows the budget policy; documented.
- **L2. Schema guard covers only engine and lab state.** `monitor.json`, the virtual ledgers, `ops/budget.json`
  and `health.json` have no version check. A rollback across a format change of those can crash or misread.
  Extend the `upgrade()` pattern when one of them changes.
- **L3. StateSchemaNewer after a rollback across a schema bump** halts that slot until a roll-forward. This is
  intended (it refuses rather than misreads). The engine's HALT_SAFE flag is cleared by the monitor's
  `sync_flags` on its next run, so no flag is left stuck; the engine refuses on every run regardless.
- **L4. Seeding by hand** (README step 1) writes a `run0` record from a local ruff + pytest run only, with no
  slot dry runs. Prefer `gh workflow run release.yml` right after the merge; the README now says so.
- **L5. Records are forgeable** by anyone with push rights. They protect against accidents (a hand-moved or
  deleted tag), not against an attacker, who could edit the YAML anyway (G1). Accepted.
- **L6. Manual `ref` input** lets a human run untested code with `execute=true`. This is deliberate, logs LOG
  `manual_ref`, and no automation sets it (`budget surplus` dispatches optional.yml without `ref`).

## Questions from the brief, answered

- **(a) Untested code reaching a trading run:** via G1 (YAML), M3 (deps), the manual `ref` input (L6), and
  before the seed (main-fallback, loud). The H3 path is closed.
- **(b) Stuck or stopped trading:**
  - Bootstrap: **no deadlock**. Release dry runs check out main directly, never the resolver, and promote skips
    the ancestry check when no tag exists. The merge push edits workflows, so it starts the first release run by
    itself.
  - Budget: C1 fixed, M5 residual. Push storms: M1 fixed. Nightly exemption: kept, and extended to dispatches (M2).
  - One failing slot: M7.
- **(c) Rollback / re-promote:** H1 fixed. Re-promote via the script to the newest record works. promote can't
  re-promote a commit that was rolled back from (by design); use the script.
- **(d) State across releases:** newer state with older code is refused, never misread (engine + lab). Older
  state with newer code goes through `MIGRATIONS`. Other state files: L2. Caches: M8.
- **(e) Secrets and write tokens:**
  - The jobs running unverified main code (`workflows`, `tests`, `slot`, `lab`, `rest`) all have
    `contents: read`, so none of them can push tags, move last-green or write paper-reports.
  - `slot`/`lab` hold one slot's **paper** keys and run only after the full pytest passed. A dry-run bug could
    still submit paper orders: same exposure as before this branch, now gated by tests first.
  - `promote` (write) runs `promote_release.sh` from the verified commit. A malicious commit could rewrite it,
    but such a commit could equally rewrite trading YAML (G1). No new exposure.
- **(f) 12:50 run vs what was verified:** H2 fixed (env). Still different: `--execute` vs `--dry-run` (M6),
  deps (M3), cache contents (M8), time of day (07:15 vs 12:50: universe and bars as of the previous session).
- **(g) YAML from main:** G1. A workflow edit is now checked on its own push within ~2-4 min (paths filter), but
  only a red run shows it; an unparsable file is silently not scheduled.
- **(h) Cloud routines pushing to main:** their code no longer starts a run per push (C1). It reaches trading
  only through the pre-market verification. Their workflow edits are G1.
- **(i) Observability:** M4.

## Verification
- `ruff check .`: exit 0. Full `pytest -q`: exit 0, 1,577 passed in ~3:50 locally (it was ~9 min before H4).
- New and changed tests are in `tests/test_release.py` and `tests/test_budget.py`. `tests/test_release.py` is
  now classified in `monitor/selftest.py` `REVIEWED_NON_CRITICAL`: pipeline wiring and git drills, while the
  schema guard lives in the critical `test_execution.py`. Main's MR-1 classification test failed on the
  unmodified merge.

## Safe to enable for the 12:50 UTC run on 2026-11-02? **Yes, with the fixes above and four conditions.**

Why yes:
- The worst case on day one is today's behavior (trading runs main HEAD) plus a loud `no_green_release` LOG
  alert, and only if no release exists yet.
- Once a release exists, untested main can no longer reach trading through code, config or the resolver.
- Rollback is safe and sticky.
- Without C1 the pipeline would have burned the November budget within days. With the fix it costs ~3-20 min
  a weekday.

Conditions:
1. Merge only with ruff + full pytest green on the merged tree.
2. Before ~12:20 UTC, make sure a release exists. The merge push starts `release.yml`; check that its
   `promote` job succeeded (`git ls-remote origin refs/tags/last-green`). If it hasn't, run
   `gh workflow run release.yml` or seed by hand (README step 1).
3. Exercise the new trading steps once before 12:50, because the second checkout and the resolver are new
   failure points in every trading job:
   - `gh workflow run paper-trade.yml -f execute=false -f virtual=false`;
   - check that the log says `resolver: last-green's copy` and `source last-green`.
4. After the 12:50 run, check that `health.json` → `release.in_use` is the `last-green` sha.

If condition 2 or 3 fails, trading still runs, either on main HEAD (as today) or by failing a job loudly.
Nothing trades untested code silently.
