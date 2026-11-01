# Merge review: everything merged into main on 2026-11-01 that touches the live paper path

Reviewer: independent agent (MONDAY PREP P4), 2026-11-01 ~22:00 UTC, on a copy of main at `88722bf`.
Scope: `git diff 7b39d6c..88722bf` (7b39d6c = last commit before 2026-11-01 local time; 112 commits on the day)
over `src/alpha_bot/{execution,risk,monitor,ops,data/live*}`, `.github/workflows`, `scripts/push_paper_reports.sh`,
`config/`. I read the code; I did not rely on commit messages or ISSUES.md. No orders were sent; no src/ or
workflow file was edited.

Failing tests for the findings are in `tests/test_review_merge_2026_11_01.py`. All of them are
`xfail(strict=False)`. That is on purpose: the monitor's self-test runs the whole suite, so a hard failure (or an
XPASS under `strict=True`) would DEGRADE every slot (see MR-1). Each one fails for the stated reason under
`pytest --runxfail`. Full suite: 1338 passed, 3 xfailed (local, py3.12).

## Findings, most severe first

### MR-1 HIGH: one failing test halts every slot, and the budget guard can keep it halted for days or weeks
- **Where:** `.github/workflows/monitor.yml:97` (`pytest -q`, the whole suite), `src/alpha_bot/monitor/run.py:201-211`
  (`tests_rc != 0` gives a DEGRADE for every slot), `src/alpha_bot/ops/budget.py:302-304` (AMBER: self-test on Mondays
  only; RED: never), `monitor.yml:200` (the per-slot dry run is skipped too when the guard says no),
  `tiers.py` / `apply_findings` (an alert that isn't evaluated never clears).
- **Scenario:** an agent merges a change on day D that breaks any test. That includes research and docs tests,
  for example `tests/test_bands.py:215`, which reads `research/trials.csv`, a file research agents rewrite all
  the time. That evening's monitor sets DEGRADE on all 7 trading slots, and from the next morning
  `read_hold` makes every slot "held" (no orders). This already happened once on 2026-11-01 (see the
  docstring of `test_same_day_rerun_with_passing_selftest_clears_degrade`). If the budget tier is AMBER, the
  self-test then runs only on Mondays, and in RED it never runs. Nothing else can evaluate `selftest_tests` /
  `selftest_dryrun`, so the DEGRADE stays even after main is fixed: up to 4 lost sessions in AMBER, or the rest
  of the month in RED. The SURPLUS design deliberately aims each month at the cap, so AMBER late in the month
  is an expected state, not a rare one.
- **Test:** `test_mr1_selftest_degrade_is_not_stuck_when_the_selftest_is_budget_skipped`. DEGRADE on Monday,
  then guard-skipped Tue to Fri, and the slot is held all week.
- **Fix:** (1) The guard should never skip `selftest` while any `state/<slot>/DEGRADE` names `selftest_*`. It
  already reads paper-reports through the contents API, so this is one more file to read. Simpler: make
  `selftest` essential (about 4 min/day, about 90 min/month). (2) Only a trading-path subset of tests should
  gate trading. Mark engine, risk, broker, rebalance, monitor and workflow tests with `@pytest.mark.trading`
  and have the selftest DEGRADE on `pytest -m trading` only. A failure in the rest (research registry, bands
  provenance, docs, congress, crosscheck research) should be LOG. (3) Optional backstop: after N sessions with
  no evaluation, downgrade an open `selftest_*` alert to LOG.

### MR-2 MEDIUM (Monday process): workflow and monitor changes landed after the recorded freeze, and Actions never ran them
- **Where:** `ISSUES.md:17` says "Deferred until after Monday's first execute run: the security review ... so no
  new workflow changes land before the first trades". After that, `88722bf` / `0962780` merged all of these
  into main: job-level `permissions:` in all 5 workflows (workflow level is now `contents: read`), SHA-pinned
  actions, the `${{ inputs.* }}` to env-var rewrite, `research-run.yml`, and the monitor cross-check
  (`monitor/__main__.py`, now on by default in every essential slot-monitor job, up to 20 s of Yahoo calls).
  The "1,270 passed on Actions" selftest that cleared the DEGRADE flags predates them. The suite now has 1,338
  tests.
- **What I verified, statically:**
  - The SHA pins are the same commits as the floating tags used before: checkout v4.4.0 = `11d5960a` = `v4`,
    setup-python v5.6.0 = `a26af69b` = `v5`, cache v4.3.0 = `0057852b` = `v4` (checked with `git ls-remote`).
    So the pins change no behavior.
  - Every job that pushes has `contents: write`: paper, virtual, daylab lab/lab7, monitor slot/daylab7/daylab,
    optional.
  - Every budget-guard job has `actions: read`: prewarm, virtual, selftest, optional. Both surplus dispatchers
    have `actions: write`.
  - No Python in the live path calls the GitHub API outside `ops/budget.py`.
  - Every env var introduced by the injection fix is defined where it is used: WANT, EVENT_NAME,
    EXECUTE_INPUT, PHASE, WEEKLY, COST, TESTS_RC, DRYRUN_RC. Scheduled runs still get `--execute`.
  - The push script is called as `$GITHUB_WORKSPACE/scripts/...` after `cd "$OUT"` everywhere.
  - No job leaves tracked files modified outside the paths it pushes. That would break
    `git pull --rebase` with "unstaged changes" and loop until the push gives up.
- **Remaining risk:** none of these YAML changes has been executed on Actions. A YAML or permission mistake
  would show up at 12:50 UTC on the first execute run.
- **Fix (tonight):** on main, dispatch `paper-trade` (`execute=false`, `slot=all`, `virtual=true`), `daylab`
  (`execute=false`) and `monitor` (`selftest=true`), and confirm every job is green and its commit reached
  paper-reports. If that can't be done, revert the workflow hunks of `0962780` until after Monday, as
  ISSUES.md:17 intended. Then correct ISSUES.md:17, which no longer describes main.

### MR-3 MEDIUM: persistent partial fills use up the repair retries with no alert, and monthly slots stay under-invested for a month
- **Where:** `src/alpha_bot/execution/live.py:977-993` (a partial-only day resets `collar_misses` to 0;
  `collar_partials` is counted but never alerts), `live.py:577` (after `repair_limit`, `reason=None`, so the
  engine just holds), `live.py:753` `_reconcile_only_day` (from then on the monthly slots run reconcile-only
  and never retry), `monitor/heartbeat.py:158` `is_collar_miss` (partly filled limit legs are hidden from
  `unfilled_orders` too).
- **Scenario:** this is the interaction between the new partial-fill vs collar-miss labels and the monitor.
  Alpaca paper partial-fills auction orders at random. On slot2/3/6 (monthly, collar, max_retries 3), a name
  that partial-fills on the bootstrap and on all 3 repairs is abandoned. So is a mixed run of zero, partial,
  zero, partial fills, because each partial day resets the miss streak and the "> 2 consecutive" alert never
  fires. The slot then holds an incomplete target until the next month-end with no alert. LOG, DEGRADE and
  the engine alerts all stay silent.
- **Test:** `test_mr3_persistent_partial_fills_on_a_monthly_slot_raise_an_alert`. Reasons go bootstrap,
  repair, repair, None, None; `complete` stays False; there are 0 alerts.
- **Fix:** add an engine alert (LOG) when `reason is None` but `last_target.complete` is False and
  `repair_attempts >= repair_limit` ("trade abandoned incomplete: <names, % of target>"). Count partial and
  zero days together for the streak alert. Better still: don't charge partial-fill repairs to the retry budget,
  because a partial is a paper artifact, not a gap.

### MR-4 MEDIUM (live readiness, not Monday): at multiplier 1, every rotation's buys slip a session
- **Where:** `src/alpha_bot/execution/rebalance.py:205-209` (buys are funded by `cash + sell_notional` from
  the same auction), `live.py:193-245` / `717-741` (the clip ignores sells, and their proceeds aren't buying
  power before the open), `live.py:963` (`complete = full and not bp_clipped`).
- **Scenario:** at `max_margin_multiplier=1`, every rebalance that sells A to buy B has B's buys clipped by
  about A's sell notional. The account sits in cash for a session, `bp_clipped` fires on every rebalance, and
  repair buys B the next day at a different price. The shadow simulator (`simulate_equity`) assumes the whole
  trade at one open, so this creates systematic tracking error, which is exactly what the paper-to-live gate
  measures. Today only slot9 (buy-and-hold SPY, never sells) is at 1×, so Monday is unaffected (bootstrap:
  about 1290 of 1310 SPY shares, the rest the next day). But the scaling playbook plans live accounts at 1×.
- **Fix:** for 1× accounts, plan with `buying_power=order_buying_power` and exclude same-auction sell proceeds
  (sell today, buy at the next open, as an explicit two-step trade). Have the shadow simulator model the same
  deferral (`decisions[].deferred_buys`), so the tracking-error gate compares like with like. Or keep paper at
  multiplier ≥ 2 and gate only the leverage invariant (`check_orders`).

### MR-5 LOW-MEDIUM (Monday-specific): the Mac fallback can start a second engine while GitHub's retry is still running
- **Where:** `src/alpha_bot/ops/fallback.py:196-207` `paper_ran`. Its evidence is `last_completed` or a runs.log
  line, and an in-flight or step-timeout-killed GitHub run leaves neither. The fallback acts from 09:12 ET.
- **Scenario:** Monday is both bootstrap and month-end rebalance for slot2/3/6. Under EST the GitHub retry
  starts at 08:50 plus lateness, and its engine step can run up to 22 min, so it may still be running at
  09:12. The fallback (if installed) then runs the same slot locally. Orders are safe: ids are deterministic,
  and the clip and `existing` handle the second submitter. But two states race the push. One push gets a
  rebase conflict: the fallback drops its patch, or GitHub's step "fails loudly" with its state unpushed,
  which shows up as a run error the next day.
- **Fix:** before acting, have the fallback check `GET /repos/{repo}/actions/runs?status=in_progress` for
  paper-trade. Or have the engine push a tiny "started <run_id> <ts>" marker as its first step, and have
  `paper_ran` treat a marker younger than 30 min as present.

### MR-6 LOW (latent): the clip can turn a whole-share `day` leg into a fractional one
- **Where:** `src/alpha_bot/execution/live.py:228`. A leg counts as integral only when TIF is opg/cls, so a
  `day` leg of a non-fractionable symbol (`order_style: day`) is scaled to e.g. 5.55 shares and rejected
  (422). The submission loop then skips every remaining order.
- **Test:** `test_mr6_clip_keeps_whole_share_day_legs_whole`.
- **Fix:** keep integral quantities integral whatever the TIF (`integral = o.qty == int(o.qty) and o.leg != "f"`).
  No slot uses `order_style: day` today.

### MR-7 LOW: quote fetches for the cost log run after the last clock check
- **Where:** `live.py:642` (`_still_in_window`) runs before `live.py:658` (`_cost_info`). `latest_quotes` makes
  one request per 200 symbols with `timeout=30` (`data/live.py:143-153`). slot6 sends about 100 orders (more
  symbols on a rebalance).
- **Scenario:** a slow IEX quotes endpoint can push submission past 09:25, and OPG is rejected from 09:28.
  The run then aborts or errors on the rebalance morning.
- **Fix:** compute `cost_info` before the window check, or give quotes a total budget of about 5 s
  (best-effort logging should never delay orders).

## Checked and found OK (interactions named in the brief)
- **Kill switch fail-closed** (`live.py:384`): an unset repo variable gives `""`, which means None. Daylab and
  the fallback use the same function, and the fallback passes `""`. No repo variable is set (ISSUES.md:17).
  Note that any value now halts every slot, including "off" or "false".
- **Clip with sell-first ordering:** sell legs are emitted first and never clipped. Legs already at the
  broker are left out of the clip, and same-day reruns carry `bp_clipped` over. On a rerun where the clip
  removes a leg, the leg stays in `pending` and reconciles as "never submitted": incomplete, so it is
  repaired, and it doesn't halt.
- **Partial-fill labels vs the monitor:** the `kind` field is display-only. The monitor's `is_collar_miss`
  ignores it, so LOG-tier behavior is unchanged (but see MR-3).
- **Budget guard step order:** the guard runs on system python3 before setup-python and uses only the
  stdlib. It needs Python ≥ 3.11 (`datetime.UTC`); ubuntu-latest has 3.12. Essential jobs never call it. On
  API failure it falls back to the cached tier, then GREEN.
- **Push script:** it skips missing paths, retries with jitter and never forces. The paths match what each
  job writes.
- **Live inputs keys:** the slot's own data client reaches the inputs `prices=` argument, including
  `live_smallmid_inputs` through `**kw`.
- **Monday timing (EST from 2026-11-01):** 12:50 UTC is 07:50 ET (inside [06:00, 09:25)) and 13:50 UTC is a
  real retry. Virtual runs on 12:50 only. The monitor at 21:30 UTC is 16:30 ET, after the close, so
  `cancel_stale_own_orders` can't touch pre-open orders.
