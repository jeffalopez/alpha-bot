# Research idea queue

The list the autonomous research engineer (`ops/routines/research_engineer.md`) picks from, one idea per day.
Humans read the prose; the routine and `tests/test_research_queue.py` read the YAML block between the
`queue:start` / `queue:end` markers. **Seeded 2026-11-02** from the ranked top 10 of
[`results/evidence_map_2026-11.md`](results/evidence_map_2026-11.md) §4, checked against `research/trials.csv` and
`research/prereg_runs.csv`. Nine of the ten have already been run or built, so the queue also carries backlog
ideas from ISSUES.md → *Exploration ideas*. Most of those are `blocked` until the main session adds a data loader.

## Fields

| Field | Meaning |
|---|---|
| `id` | `[a-z0-9][a-z0-9-]{1,40}`. It is the prereg id, the branch `research/<id>` and `research/results/<id>.md`. |
| `status` | `queued` (ready) · `running` (branch pushed, dispatched) · `awaiting-merge` (result on the branch, PR open) · `done` (result on `main`) · `not-a-trial` (built or measured, nothing to run) · `blocked` (`blocked_by` says why) · `dropped` (`why` says why) |
| `priority` | 1 = next. Ties go to the lower `cost_min`. Only `queued` entries are picked. |
| `hypothesis` | One falsifiable sentence. The prereg's §1 makes it exact. |
| `data` | The runner's data source (`longhist` symbols or `alpaca_universe`) and the windows. Free sources only. |
| `cost_min` | Expected billed Actions minutes for one research-run.yml run (setup ≈ 3 + runner + publish ≈ 1). The guard always charges 40 (the timeout), so a run needs ≥ 40 spare minutes today. |
| `source` | Where the idea and its evidence come from. |
| `family` | SPA family tag. Ideas sharing a family are pre-registered together, so the selection among them is counted. |
| `result` | The results file, once there is one. |

## Rules for adding, removing and picking

1. **Picking (the routine):** take the `queued` entry with the lowest `priority` whose branch `research/<id>` does
   not exist on origin yet (`git ls-remote --heads origin 'research/*'`). An idea with a branch is taken, whatever
   `main` says, because status changes live on the research branch until it is merged. At most one idea a day.
2. **Status changes are made on the idea's own research branch** (`running`, then `awaiting-merge`). The main
   session sets `done` when it merges, or sets `dropped` with a reason. The routine never edits this file on `main`.
3. **Adding (routine or main session), at most one new entry per day, and only if all of these hold:**
   - The source is in RESEARCH.md or a `research/topics/` file, with a grade and a primary source. Web finds go
     into the topic file first (CLAUDE.md §5).
   - The idea is runnable by `alpha_bot.research.runner`: a `longhist` symbol set, `alpaca_universe` (DEV only),
     or the SPY + CASH sleeves for DEEPHIST/INTL. If it needs a new data loader, it is `blocked`.
   - It needs ≤ 3 free parameters, each at a literature default. Free data only.
   - It is not a variant of a family the registry has already exhausted (vol timing on SPY, about 140 rows). It
     must not re-test on a window already seen for this idea; if DEV was seen, the gate must be pre-2016.
   - It names its expected cost and its family.
4. **Removing:** never delete an entry. Set `dropped` (or `blocked`) with a reason, so the history of what was
   considered stays visible. The main session may prune `done` and `dropped` entries older than 3 months into
   `research/archive/`.
5. **Blocked entries** say what would unblock them. The main session owns those changes: data loaders, the
   harness, the runner, workflows and config are outside the research branch allow-list in
   `scripts/research_dispatch.py`.
6. **Empty queue:** if nothing is `queued`, the routine does not dispatch. It may add one entry under rule 3 and
   stop for the day.

## Queue

<!-- queue:start -->
```yaml
- id: rerun-r3-1-spy-carver
  status: queued
  priority: 1
  hypothesis: >
    Venue-B smoke test, not a new idea. The unchanged, already-run prereg research/prereg/rerun_r3_1_spy_carver.md
    reproduces on GitHub Actions exactly as it did locally (verdict PASS, reproduced = true). This is a known-answer
    check of the cloud path before any new idea spends minutes there.
  data: "longhist [SPY, CASH], DEV + PRE_DEV (as in the prereg)"
  cost_min: 6
  source: "ISSUES.md → In Progress → Autonomous research runner; research/prereg_runs.csv (2 local runs)"
  family: spy_carver
  note: >
    No new prereg and no strategy code: dispatch the existing file on branch research/rerun-r3-1-spy-carver.
    Rows log as kind=rerun, not trials. If it does not reproduce, stop: file a Known Bug in ISSUES.md (on the
    branch) and set every other entry's work on hold until the main session explains the difference.
  result: null
- id: mom-qqq
  status: queued
  priority: 2
  hypothesis: >
    The frozen B1 vol-target rule (sigma* 16%, 20-day window, cap 1, 10% band, cash otherwise) applied to QQQ
    instead of SPY beats SPY on CAGR and excess-of-T-bill Sharpe over PRE_DEV 1993-2015 at 10 bps. That window
    contains 2000-02, so the crash control is tested on the Nasdaq crash. Prior: probably FAILS, because the
    2000-02 drawdown dominates 1993-2015.
  data: "longhist [QQQ, SPY, CASH] extend=true (QQQ = ^NDX price-only before 1999-03: dividends understated, conservative); PRE_DEV gate, DEV report"
  cost_min: 7
  source: "evidence_map_2026-11.md §4 item 10 (R8: QQQ +2.1 pp/yr vs SPY over 27.6 y live, DD -83%; grade C+)"
  family: mom_qqq
  note: >
    DEV and live 2016+ QQQ returns were seen in the evidence map, so DEV is a report and PRE_DEV is the gate
    (disclose this in the prereg's "results already seen"). Code: a new strategies/rq_mom_qqq.py with a
    subclass of library._SpyTiming whose weights() puts the exposure on QQQ (the base class hard-codes the
    SPY column). Free params: 0 (B1's frozen values); plateau on sigma_target and vol_window as a report.
    Comparator: B1 on SPY (library:SpyVolTarget, cash_symbol CASH).
  result: null
- id: fwd-0
  status: not-a-trial
  priority: 9
  hypothesis: "Virtual forward series for the stacking ETFs and the LETF financing gap (information only)."
  data: "forward only"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 1"
  family: fwd0
  note: "Built: execution/virtual.py fixed-weight entries + financing gap (FWD-0)."
  result: null
- id: stk-t
  status: done
  priority: 9
  hypothesis: "100% SPY + 50% stacked ETF trend sleeve beats SPY on PRE_DEV."
  data: "longhist + synthetic SSO, PRE_DEV gate"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 2"
  family: return_stack
  result: research/results/p7_return_stacking.md
- id: cost-1
  status: not-a-trial
  priority: 9
  hypothesis: "Trade VOO/IVV for SPY legs and SGOV for cash (implementation, about +4-7 bps/yr)."
  data: "quotes and fees"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 3"
  family: cost1
  note: "Engine vehicle map built; the switch happens at go-live (GO_LIVE Part G)."
  result: research/results/execution_vehicles_2026-11.md
- id: tax-1
  status: not-a-trial
  priority: 9
  hypothesis: "After-tax CAGR of every running strategy vs SPY (measurement, 0 trials)."
  data: "PRE_DEV + DEV"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 4"
  family: tax1
  result: research/results/c6_after_tax.md
- id: stk-g
  status: done
  priority: 9
  hypothesis: "100% SPY + 50% stacked gold beats SPY on PRE_DEV."
  data: "longhist + deephist gold"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 5"
  family: return_stack
  result: research/results/p7_return_stacking.md
- id: stk-b
  status: done
  priority: 9
  hypothesis: "100% SPY + 50% stacked intermediate Treasuries beats SPY on PRE_DEV."
  data: "longhist + deephist bonds"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 6"
  family: return_stack
  result: research/results/p7_return_stacking.md
- id: stk-mix
  status: done
  priority: 9
  hypothesis: "100% SPY + 50% equal-risk trend + gold + Treasuries stack beats SPY on PRE_DEV."
  data: "longhist + deephist"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 7"
  family: return_stack
  result: research/results/p7_return_stacking.md
- id: lev-0
  status: done
  priority: 9
  hypothesis: "Constant 1.25x / 1.5x SPY control (a baseline, not a candidate)."
  data: "longhist + synthetic SSO"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 8"
  family: return_stack
  result: research/results/p7_return_stacking.md
- id: scv-1
  status: done
  priority: 9
  hypothesis: "75% SPY + 25% small-cap value tilt beats SPY pre-2016 (exploration)."
  data: "Ken French 1926-2015"
  cost_min: 0
  source: "evidence_map_2026-11.md §4 item 9"
  family: scv_tilt
  result: research/results/explore_scv1_smallvalue_tilt.md
- id: scv-intl
  status: done
  priority: 3
  hypothesis: >
    SCV-1 confirmation on unseen data: a 25% small-value tilt beats the market in Ken French developed ex-US
    2x3 size/value portfolios, 1990-2015.
  data: "Ken French international 2x3 (free), pre-2016 only"
  cost_min: 5
  source: "ISSUES.md → Exploration ideas (SCV-1 follow-up, grade B)"
  family: scv_tilt
  why: >
    Unblocked 2026-11-01 by the main session: loader academic.load_french_intl + script run (scripts/scv_intl.py,
    prereg research/prereg/scv_intl.md; the daily runner has no monthly French source). FAIL narrowly: positive in
    4/4 regions (+0.65..+0.78 pp/yr), Developed ex-US +0.90 (t 1.81), pooled t 1.96 < 2.0. SCV-1 stays grade B.
  result: research/results/scv_intl.md
- id: ni-quarterly
  status: blocked
  priority: 4
  hypothesis: "A quarterly net-issuance / A1 composite (IC rises with horizon, t about 2-2.5 at lags 3-6) earns a positive long-only excess on DEV."
  data: "alpaca_universe 500 + SEC fundamentals, DEV only"
  cost_min: 30
  source: "ISSUES.md → Exploration ideas; research/results/explore_netiss_smallmid.md"
  family: netiss
  blocked_by: "DEV fundamentals panel lives only on the dev machine, and the cold Alpaca universe build may exceed the 34-minute step."
  result: null
- id: tme-auction
  status: blocked
  priority: 5
  hypothesis: "LAB-TME's month-end TLT return is explained by index extension at T, not the 2/5/7-year auction cycle."
  data: "TLT daily / auction prints"
  cost_min: 5
  source: "research/results/lab_tme_tlt_month_end.md caveat 1"
  family: tlt_month_end
  blocked_by: "DEV and PRE_DEV are both already seen for this idea, so only the forward lab (slot7, from 2027-02-03) is unseen data."
  result: null
- id: llm-pit
  status: blocked
  priority: 6
  hypothesis: "A point-in-time LLM (DatedGPT checkpoints) reading 10-K text ranks DEV returns (exploration)."
  data: "free checkpoints + EDGAR text"
  cost_min: 300
  source: "RESEARCH.md → Open questions; research/topics/ai-ml-prediction.md"
  family: llm_pit
  blocked_by: "Compute: far beyond the 40-minute research job on a free runner."
  result: null
- id: gtaa-5
  status: dropped
  priority: 9
  hypothesis: "Faber GTAA-5 multi-asset trend as a diversifying sleeve."
  data: "longhist"
  cost_min: 0
  source: "ISSUES.md → Exploration ideas"
  family: etf_trend
  why: >
    Covered by etf_trend_sleeve (32 rows), broad_trend_sleeve and D8. Standalone managed futures have a negative
    live record (evidence map R9, grade C). DBC has no free proxy before 2006.
  result: null
- id: intl-diversifier
  status: dropped
  priority: 9
  hypothesis: "International equity as a diversifier."
  data: "longhist"
  cost_min: 0
  source: "evidence_map_2026-11.md R12"
  family: intl
  why: "A goal question for Jeff (benchmark robustness), not a strategy test."
  result: null
```
<!-- queue:end -->
