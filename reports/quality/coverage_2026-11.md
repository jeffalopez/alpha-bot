# Coverage audit: the order path, ranked by risk (2026-11-01)

**What this is.** Line and branch coverage of `src/alpha_bot` under the offline suite (`pytest -q`, network tests
deselected), measured before and after this audit. The uncovered code was ranked by how much money or safety
it guards, and the highest-risk branches got tests. Property tests (hypothesis) were used wherever an
invariant fits. Six bugs were found and fixed. Three more are in files this audit was not allowed to edit
(`execution/live.py`, `execution/alpaca_broker.py`); they are written up below with the fixes they need.

**Method.** `pytest-cov` (coverage.py 7, `--cov-branch`) over the whole suite. *Before* = a clean export of
`f036bbb` (this branch's base). *After* = this branch. The "combined" column is coverage.py's number:
(covered lines + covered branches) / (lines + branches). All tests pass under the default `ci` hypothesis
profile; the new property files also pass under `HYPOTHESIS_PROFILE=thorough` (3,000 examples per property).

```
PYTHONPATH=src .venv/bin/python -m pytest -q --cov=alpha_bot --cov-branch --cov-report=term-missing
HYPOTHESIS_PROFILE=thorough PYTHONPATH=src .venv/bin/python -m pytest -q tests/property
```

## Totals

| | statements | lines covered | branches | branches covered | line % | branch % | combined % |
|---|---:|---:|---:|---:|---:|---:|---:|
| before (`f036bbb`) | 17,944 | 14,958 | 5,192 | 3,729 | 83.4 | 71.8 | **80.8** |
| after (this branch) | 17,984 | 15,231 | 5,210 | 3,862 | 84.7 | 74.1 | **82.3** |

Tests: 954 → 1,059 passing (+4 expected failures that document an open finding). The suite-wide gain is small
because most of the code base is research code (`data/`, `strategies/`, `backtest/`). This audit
deliberately left that code alone and targeted the code that can place, size, block or miss an order.

## Per module (order path, safety and operations)

Statements = before. Coverage in %.

| module | stmts | line before | branch before | combined before | line after | branch after | combined after |
|---|---:|---:|---:|---:|---:|---:|---:|
| `alpha_bot/risk/manager.py` | 46 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| `alpha_bot/execution/orders_policy.py` | 69 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| `alpha_bot/execution/base.py` | 55 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| `alpha_bot/execution/rebalance.py` | 140 | 92.9 | 85.7 | 91.2 | 97.3 | 95.7 | **96.9** |
| `alpha_bot/execution/safeguards.py` | 200 | 95.0 | 90.3 | 93.8 | 95.5 | 91.7 | 94.5 |
| `alpha_bot/execution/state.py` | 28 | 92.9 | 66.7 | 88.2 | 100.0 | 100.0 | **100.0** |
| `alpha_bot/execution/live.py` | 811 | 87.5 | 80.8 | 86.0 | 89.3 | 84.6 | 88.2 |
| `alpha_bot/execution/alpaca_broker.py` | 155 | 56.1 | 34.8 | 51.2 | 84.5 | 73.9 | **82.1** |
| `alpha_bot/execution/daylab.py` | 817 | 91.2 | 81.6 | 88.5 | 92.9 | 85.3 | 90.8 |
| `alpha_bot/execution/slots.py` | 230 | 93.9 | 87.2 | 92.1 | 95.8 | 89.8 | 94.2 |
| `alpha_bot/execution/shadow.py` | 105 | 95.2 | 85.0 | 92.4 | 95.2 | 85.0 | 92.4 |
| `alpha_bot/execution/report.py` | 112 | 97.3 | 92.9 | 95.8 | 97.3 | 92.9 | 95.8 |
| `alpha_bot/execution/costlog.py` | 67 | 97.0 | 81.2 | 94.0 | 97.0 | 81.2 | 94.0 |
| `alpha_bot/execution/fake.py` | 153 | 91.5 | 84.1 | 89.8 | 91.5 | 84.1 | 89.8 |
| `alpha_bot/execution/virtual.py` | 239 | 74.5 | 61.4 | 71.5 | 74.5 | 61.4 | 71.5 |
| `alpha_bot/data/live.py` | 97 | 59.8 | 18.2 | 52.1 | 89.7 | 90.9 | **89.9** |
| `alpha_bot/monitor/__main__.py` | 77 | 0.0 | 0.0 | 0.0 | 90.9 | 75.0 | **86.7** |
| `alpha_bot/monitor/tiers.py` | 112 | 97.3 | 95.0 | 96.7 | 97.3 | 97.5 | 97.4 |
| `alpha_bot/monitor/flags.py` | 42 | 95.2 | 100.0 | 95.8 | 95.2 | 100.0 | 95.8 |
| `alpha_bot/monitor/heartbeat.py` | 113 | 93.8 | 86.0 | 91.4 | 93.8 | 86.0 | 91.4 |
| `alpha_bot/monitor/run.py` | 202 | 86.1 | 75.0 | 83.1 | 86.1 | 76.3 | 83.5 |
| `alpha_bot/monitor/drift.py` | 188 | 93.1 | 82.3 | 90.4 | 93.6 | 83.9 | 91.2 |
| `alpha_bot/monitor/records.py` | 167 | 88.6 | 77.5 | 86.5 | 88.6 | 77.5 | 86.5 |
| `alpha_bot/monitor/combined.py` | 224 | 88.4 | 86.6 | 87.9 | 88.4 | 86.6 | 87.9 |
| `alpha_bot/monitor/digest.py` | 180 | 93.3 | 78.4 | 89.0 | 93.3 | 78.4 | 89.0 |
| `alpha_bot/ops/budget.py` | 667 | 79.0 | 70.4 | 76.6 | 85.3 | 76.2 | **82.7** |
| `alpha_bot/ops/fallback.py` | 591 | 72.9 | 60.9 | 69.9 | 74.1 | 66.3 | 72.1 |
| `alpha_bot/backtest/holdout.py` | 74 | 81.1 | 64.3 | 78.4 | 82.4 | 71.4 | 80.7 |
| `alpha_bot/backtest/research.py` | 377 | 80.6 | 73.3 | 78.9 | 81.0 | 75.4 | 79.6 |
| `alpha_bot/config.py` | 29 | 93.1 | 75.0 | 90.9 | 93.1 | 75.0 | 90.9 |

The full per-file listing (every module, with missing line numbers) comes from the command above.

## Risk ranking of the uncovered code (before)

Ranked by what an untested branch could do in an unattended paper (later live) account. *Risk* = how bad a
silent failure would be × how plausible the path is.

| # | area | what was uncovered (before) | risk | done |
|---|---|---|---|---|
| 1 | Planner (`rebalance.py`) | only example tests; no invariant over random books (fractional positions, buying power, frozen symbols, all order styles) | **high**: sizes every order | property suite: found bugs 1 and 2 |
| 2 | Alpaca adapter (`alpaca_broker.py`, 51%) | account parsing (cash vs margin buying power, blocked accounts), 404 look-ups, calendar/early close, asset cache, request validation, submit retry after a timeout | **high**: the only door to the broker | fake-client tests (82%) |
| 3 | Engine submission (`live.py`) | stale open orders → halt + cancel; 4xx vs 5xx/429 vs duplicate-id submit errors; broker-side rejection after submit; the clock re-check right before submitting; frozen-weight abort; capital cap | **high** | engine drills on `FakeBroker` |
| 4 | Day-trade lab exits (`daylab.py`) | exit submission that errors but lands; lot missing at the broker; residual next to a working entry; parameter validation | **high**: overnight positions must be sold every morning | found bug 3 |
| 5 | Kill switch (`live.kill_switch`) | file content variants, env precedence | **high** | found open finding F1 |
| 6 | Local fallback (`ops/fallback.py`, 70%) | evening plan (monitors), child-env isolation over arbitrary parents, evidence edge cases | **medium-high**: the backup runner | found bug 4 |
| 7 | Monitor CLI (`monitor/__main__.py`, 0%) | the entry point monitor.yml runs per slot | **medium-high**: a crash here silences monitoring | CLI tests (87%) |
| 8 | Monitor tiers/self-heal | no sequence-level invariants (multi-day, same-day re-runs, unevaluated days) | **medium** | property suite |
| 9 | Budget guard CLI (`ops/budget.py` `main`) | the `check` entry point every guarded job calls; API/caching failures | **medium**: "never fails its job" is the guarantee | property + CLI tests |
| 10 | Data integrity (`data/live.py`, 52%) | corporate-action lookup (it unfreezes >40% moves), quote batching, universe cache | **medium** | mocked-HTTP tests (90%) |
| 11 | Slot config (`slots.py`) | malformed-value handling, NaN thresholds | **medium** | property fuzz: found bug 5 |
| 12 | Holdout lock (`research._clip_obj`, `holdout.run_holdout`) | unsorted/intraday/tz-aware stamps; frames indexed by period with a filing date; refusals before a look is counted | **medium** (research integrity) | property suite: hardening 6 |
| 13 | State persistence (`state.py`, 88%) | version/strategy mismatch, alert cap, round-trip | **medium** | property round-trip (100%) |
| 14 | Risk manager | already 100% with property tests (no gross > 1, no negative weights, invalid values rejected, idempotent, kill) | covered | re-run under `thorough` |

Not targeted (low risk for money): research data loaders (`data/cef.py`, `wikiviews.py`, `edgar_search.py`,
`minute.py`, …), `backtest/__main__.py`, `execution/virtual.py` (virtual forward tests: no orders),
`monitor/combined.py` (reporting).

## What the new tests assert

Property tests (`tests/property/`, hypothesis):

- `test_prop_execution.py`, planner and order safeguards: for random books (0–6 symbols, whole and 9-decimal
  fractional positions, prices $0.01–$5,000, cash from −$5k to $500k, optional buying power, frozen symbols, every
  order style, band and minimum notional):
  buys ≤ cash + sell proceeds and ≤ buying power + sell proceeds (order quantities never exceed buying power),
  sells ≤ shares held, frozen symbols never traded, quantities > 0 and finite, whole shares on every OPG leg and
  non-fractionable asset, sells before buys; **every plan passes `check_orders`' own leverage/oversell/qty checks**.
  Negative targets and bad equity are refused. Client ids are unique across random (day, slot, strategy, symbol,
  side, leg) keys (incl. the lab's multi-character legs and dashed/dotted symbols), deterministic, ≤ 128 chars.
  Reconciliation: identical books never halt, the result is symmetric, clean split ratios are accepted and
  other ratios halt. State: `save_state` → `load_state` round-trips any JSON-native content, never mutates its
  input, caps alerts at 100, leaves no `.tmp`, refuses a wrong strategy or version.
- `test_prop_risk.py` (existing) re-run under `thorough`: no output weight above the cap, no gross above the
  limit, no negative weight when shorts are off, invalid values always rejected, idempotent, kill = flat.
- `test_prop_monitor.py`, self-heal over random 1–15-day histories: an open alert's tier never goes down; an
  alert resolves only after `CLEAR_AFTER[tier]` consecutive *evaluated* clean days (HALT_SAFE 2); unevaluated
  days never count; a same-day re-run changes nothing; after `sync_flags` the HALT_SAFE/DEGRADE files exist
  iff such an alert is open and `read_hold` reports the strongest.
- `test_prop_slots.py`: up to four random edits of the committed `config/paper_slots.yml` (junk types, NaN,
  bad dates, shared key variables) either parse into slots that keep the safety rules or raise
  `SlotConfigError`, never another exception.
- `test_prop_budget.py`: essential jobs run under every tier, day, headroom and cost; guarded jobs never spend
  into the reserve and never run in RED; RED whenever used ≥ 1,940 or used + reserve ≥ 2,000; the surplus
  planner never commits more than today's allowance at the 1.6× worst case. The `check` CLI exits 0 for every
  job under four kinds of API failure plus a corrupt cache file, falls back to GREEN, uses a fresh cached
  RED, and never carries last month's RED into a new month.
- `test_prop_fallback.py`: a job is planned to run only when there is no evidence GitHub ran it, its keys are
  set, its slot has started and the clock is in its window; every lab slot is planned; the child environment
  is an allow-list (any parent variables, incl. other slots' keys, `GH_TOKEN`, `LIVE_TRADING_APPROVED`) with
  `TRADING_MODE=paper`.
- `test_prop_holdout.py`: nothing dated after 2022-12-31 survives `clip_to_dev` for unsorted/duplicated
  stamps with times of day; rows published after the DEV end are dropped even when the index is in DEV (tz-aware
  or naive); unclippable objects raise; a refused holdout run (no flag, slippage < 5 bps) never counts or
  logs a look.

Example tests: `tests/test_order_path_gaps.py` (engine drills listed in rank 3, kill-switch file, Alpaca
adapter on a fake client, corporate-action/quote parsing), `tests/test_daylab_gaps.py`, `tests/test_monitor_cli.py`.

## Bugs found and fixed

Each has a regression test that failed before the fix.

1. **Full exit of a fractional position sold more than held** (`execution/rebalance.py`). The fractional leg
   was `round(q − whole, 6)`: holding 1.9609375 shares (Alpaca reports 9 decimals), the exit became
   1 + 0.960938 > held. And `floor(q + 1e-9)` turned 2.999999999 into a 3-share OPG sell. Alpaca rejects both
   ("insufficient qty"), so the position never exits: repair retries hit the same rejection. Fix: remainders
   truncate (with float-noise tolerance); a full exit sends the exact remainder; a sell's whole-share leg never
   rounds up. Found by the planner property test. Test:
   `test_prop_execution.py::test_full_exit_of_a_nine_decimal_position_never_oversells`.
2. **The planner could produce a plan its own safeguard aborts** (`execution/rebalance.py`). Buys were
   budgeted against the *planned* sell proceeds, including sub-$1 fractional sell remainders the planner
   then drops. With cash near zero (a fully invested account), buys exceeded cash + actual sells and
   `check_orders` aborted the whole run as "leverage", every run, until the monitor's safeguard-abort streak
   set HALT_SAFE. Fix: sell legs are emitted first and buys are budgeted against them. Found by
   `test_every_plan_passes_the_safeguard_leverage_and_oversell_checks`.
3. **Day-trade lab: a landed exit could be sold twice** (`execution/daylab.py`). When a sell's submission
   raised (timeout) after Alpaca had accepted it, the order was stored as `error` and never looked up again.
   The 09:15 retry saw the lot still open and placed a second sell under a new leg id. The paper accounts
   allow shorting (research/audit/2026-11_data_broker_ops_audit.md), so that is a possible short. Fix: `_submit`
   confirms by client id after an error (as `live.py` does), and `refresh_orders` re-checks `error`/`not_found`
   orders of the last 7 days. Tests: `test_daylab_gaps.py::test_exit_that_timed_out_but_landed_is_never_sold_twice`,
   `::test_exit_marked_failed_is_rechecked_by_the_next_run`.
4. **The local fallback ignored the second day-trade lab** (`ops/fallback.py`). `plan()` took
   `next(iter(cfg.lab_slots()))`, so slot7 had no morning-exit, afternoon-entry or monitor fallback. If Actions
   missed a morning, slot7's overnight lots would be held past the open. Fix: every lab slot is planned. Test:
   `test_prop_fallback.py::test_run_only_when_missing_keyed_started_and_in_window`.
5. **Slot config validation gaps** (`execution/slots.py`). A wrong-typed value (`collar_pct:` left empty,
   `initial_equity: null`) escaped as `TypeError` instead of `SlotConfigError`. `virtual.slippage_bps: .nan`
   passed the ≥ 5 bps floor (NaN comparisons are false), breaking the CLAUDE.md §6 cost floor for the virtual
   forward tests. A non-positive `initial_equity` was accepted. Fix: all are `SlotConfigError` (`not x >= 5`,
   a finite positive equity). Found by `test_prop_slots.py`.
6. **Hardening: DEV clipping kept rows published in the holdout** (`backtest/research.py`). A fundamentals
   frame indexed by fiscal period with a `filed`/`accepted` column kept, for example, a Q4-2022 10-K filed in
   February 2023. A point-in-time strategy wouldn't use that row inside DEV, so no logged result changes, but
   the "hard clip" guarantee is now true for frames that aren't used point-in-time as well. Test:
   `test_prop_holdout.py`.

## Open findings in files this audit could not edit

`execution/live.py` and `execution/alpaca_broker.py` are being changed by another agent. These go to that
change (also listed in ISSUES.md → Known Bugs).

- **F1 (high): the kill switch fails open on an unrecognized value** (`live.py:327-332`). `kill_switch()`
  returns None for `ALPHA_BOT_KILL_SWITCH=true` / `1` / `stop` / `yes`, *and* because the env var is non-empty
  it never reads the `state/<slot>/KILL_SWITCH` file, so a set file is masked too. Someone reaching for the kill
  switch in a hurry is exactly who types `true`. The day-trade lab reads the same function. Fix:
  ```python
  v = os.environ.get("ALPHA_BOT_KILL_SWITCH", "").strip().lower()
  if not v and f.exists():
      v = f.read_text().strip().lower() or "halt"
  if not v or v in ("0", "off", "none", "false", "no"):
      return None
  return v if v in ("halt", "flatten") else "halt"      # anything else: fail closed
  ```
  A ready test (`tests/test_order_path_gaps.py::test_unrecognized_kill_switch_value_fails_closed`, 4 cases) is
  marked `xfail(strict=False)`. Remove the marker with the fix.
- **F2 (low): `get_orders` paging can skip or loop** (FIXED 2026-11-18, `tests/test_execution_robustness.py`)
  (`alpaca_broker.py:173-189`). After a full page of 500
  it sets `until = min(submitted_at)`. If Alpaca's `until` is exclusive, orders sharing that exact timestamp
  that didn't fit the page are skipped (reconciliation could miss an unknown order). If it is inclusive and
  500 orders share one timestamp, the loop never advances. Only reachable above 500 orders in the look-back
  window (today: < 20 per run). Fix: request `until = min_ts + 1 µs`, dedupe by id (already done), and stop
  when a page adds no new id.
- **F3 (low): one transient failure is treated as permanent** (FIXED 2026-11-03) (`alpaca_broker.py:155-166`). In
  `submit_order`'s retry loop, a `BrokerError` raised by the confirming `get_order_by_client_id` (network
  error → no status code) fails `_is_transient` and is raised at once instead of retried. It's safe, because
  `LiveEngine._submit` looks the id up again before retrying, just less resilient. Fix: treat
  `BrokerError(status_code=None)` from the look-up as transient.
- Known before this audit, not repeated here: the duplicate-id `and`/`or` precedence (`alpaca_broker.py:150`)
  and the monitor canceling orders before the open (`heartbeat.py:104-110`). See ISSUES.md → Known Bugs
  (research audit 2026-11).

Also noted, no change needed: `data/live.py` `corporate_action_symbols` reads one page (limit 1,000) and
ignores `next_page_token`. A missed page fails safe (the >40% move stays frozen).

## Residual uncovered code worth a test next (after)

- `live.py` 129-138 (`risk_adjusted_performance` errors), 475-478 (universe-load abort), 684-691 (light-run
  data abort), 821-830 (cancel failure during the stale-order halt), 1088-1118 (CLI `main`).
- `alpaca_broker.py` 84-87 (constructor without keys), 174-189 (`get_orders` paging; needs a fake alpaca-py
  request type), 165-168 (the F3 path).
- `ops/fallback.py` (72%): `setup`, `main`, the git `Repo` error paths. These are covered by the git-backed
  drills only in part; they decide what gets committed, not what gets traded.
- `monitor/run.py` 87-98, 254-258 (broker error paths), `execution/virtual.py` CLI.
