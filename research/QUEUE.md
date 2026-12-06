# Research idea queue

The list the autonomous research engineer (`ops/routines/research_engineer.md`) picks from, one idea per day.
Humans read the prose; the routine and `tests/test_research_queue.py` read the YAML block between the
`queue:start` / `queue:end` markers. **Seeded 2026-11-02** from the ranked top 10 of
[`results/evidence_map_2026-11.md`](results/evidence_map_2026-11.md) §4, checked against `research/trials.csv` and
`research/prereg_runs.csv`. Nine of the ten have already been run or built, so the queue also carries backlog
ideas from ISSUES.md → *Exploration ideas*. Most of those are `blocked` until the main session adds a data loader.

**Run on the Mac 2026-11-02** (main session, venue `mac_sandbox`): every refill entry is `done` (3 PASS, 8 FAIL →
[`topics/results-research-queue.md`](topics/results-research-queue.md)); only the cloud-venue known-answer rerun stays queued. The
blocked seed entry `ni-quarterly` (it needs the Mac's DEV fundamentals panel) was then run there too: FAIL.

**Refilled 2026-11-01** (main session): 9 new runnable entries, priorities 3–11, sources graded in
[`topics/strategy-evidence.md`](topics/strategy-evidence.md) → *Queue refill 2026-11-01*. They favour the live core's
execution and robustness tests of live sleeves on unseen data; the top 3 have validated draft preregs.

**Refilled 2026-11-03** (research agent, Mac): `fomc-cycle` and `tom-oos` queued with validated drafts (sources in
[`topics/fed-communication.md`](topics/fed-communication.md) and [`topics/intraday-literature.md`](topics/intraday-literature.md));
`redflag-exit5` blocked (no unseen window, no power); CL-1 `comment-letters` run on the Mac (FAIL). Few runnable ideas
with strong out-of-sample evidence remain that are not already seen on DEV or exhausted.

**Refilled 2026-11-03, whole-internet sweep** (research agent, Mac; [`topics/sweep_2026-11.md`](topics/sweep_2026-11.md)):
18 ideas graded, only `factor-mom-styles` is runnable and not exhausted (validated draft); `borrow-fee-veto`,
`dividend-month` and `sbc-bond-regime` are blocked on data. The rest overlap tested families, cost more than they earn
at our 5 bps floor, or have no free history.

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
| `prereg` | `rerun-` entries only: the already-committed prereg to dispatch unchanged (its file name need not equal the id; its front-matter `id:` does). |
| `mac_run` | Optional: a run made on the Mac by a main session ahead of the cloud engineer (venue `mac_sandbox`), with its verdict. A `done` entry with `mac_run` needs no cloud run. |
| `prereg_draft` | Optional: a validated draft prereg (`research/prereg/draft_<date>_<id>.md`; not a registration). The engineer copies it to `research/prereg/<id>.md` on the idea's branch, re-checks it (bars may only get stricter) and commits it alone first. |

## Rules for adding, removing and picking

1. **Picking (the routine):** take the `queued` entry with the lowest `priority` whose branch `research/<id>` does
   not exist on origin yet (`git ls-remote --heads origin 'research/*'`). An idea with a branch is taken, whatever
   `main` says, because status changes live on the research branch until it is merged. At most one idea a day.
2. **Status changes are made on the idea's own research branch** (`running`, then `awaiting-merge`). The main
   session sets `done` when it merges, or sets `dropped` with a reason. The routine never edits this file on `main`.
3. **Adding.** The routine adds at most one new entry per day; the main session may add a reviewed batch (a
   refill, e.g. 2026-11-01). Every entry, from either, must meet all of these:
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
  prereg: research/prereg/rerun_r3_1_spy_carver.md
  note: >
    No new prereg and no strategy code: dispatch the existing file (`prereg:` above, underscores) on branch
    research/rerun-r3-1-spy-carver.
    Rows log as kind=rerun, not trials. If it does not reproduce, stop: file a Known Bug in ISSUES.md (on the
    branch) and set every other entry's work on hold until the main session explains the difference.
  result: null
  mac_run: >
    Mac reproduction 2026-11-02 (venue mac_sandbox, cold cache, scrubbed env): PASS, reproduced true (research/results/rerun-r3-1-spy-carver.md). Kept queued on purpose: this entry is the known-answer check of the CLOUD venue, which a Mac run does not test; it costs 0 Actions minutes in the routine's sandbox.
- id: mom-qqq
  status: done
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
  result: research/results/mom-qqq.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL: CAGR and excess Sharpe beat SPY, family SPA p 0.18 > 0.10 (grade C).
- id: r31-oos
  status: done
  priority: 3
  hypothesis: >
    The frozen R3-1 rule (20% of the R4-1 core) applied unchanged to 7 country ETFs (USD, 2000-2022) beats each
    country's buy-and-hold on excess-of-T-bill Sharpe in >= 5/7 with <= 0.7x its max drawdown, and does the same on
    the US market 1928-1960. Robustness of a live sleeve on data never evaluated for it on its own.
  data: "longhist [SPY, CASH] extend=true; INTL 2000-01-01..2022-12-31 gate (7 country ETFs via SymbolSwap) + DEEPHIST 1928-01-31..1960-12-31 gate (Ken French daily)"
  cost_min: 8
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (Moskowitz-Ooi-Pedersen 2012 [B];
    Georgopoulou-Wang RoF 2017 [B]); R4-1 gates (results-audit-holdouts.md) for what was already seen
  family: r3_spy_carver
  prereg_draft: research/prereg/draft_20261101_r31-oos.md
  note: >
    Draft prereg ready (validated): copy it to research/prereg/r31-oos.md on the branch, re-check, commit it alone.
    No new strategy code (round3:SpyCarver, frozen params), so step 5's code commit is skipped (say so in the PR).
    The runner computes no SPA on INTL/DEEPHIST; the draft's §7 explains why there is no SPA bar (robustness gate of
    an already-registered rule). Kill: Sharpe bar fails in >= 3/7 countries or 1928-1960 (= "risk reducer only").
  result: research/results/r31-oos.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL: Sharpe beats buy-and-hold in 2/7 countries; drawdown bars pass 7/7 and 1928-60 (risk reducer only; B for DD).
- id: core-lag1
  status: done
  priority: 4
  hypothesis: >
    Executing every target of the frozen R4-1 core one session late (the self-heal case of a missed daily run)
    costs <= 0.05 excess-of-T-bill Sharpe and <= +15% max drawdown on PRE_DEV 2007-02..2015 at 10 bps, and the
    delayed core still beats SPY's excess Sharpe. Tests whether the strongest live book's evidence needs same-day
    execution.
  data: "longhist [SPY, EFA, IEF, TLT, GLD, DBC, CASH] extend=true; PRE_DEV 2007-02-28..2015-12-31 gate, DEV non-inferiority"
  cost_min: 12
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (vol clustering, Moreira-Muir 2017 [B];
    delay evidence practitioner only [C]); R4-1 results (results-round4.md)
  family: core_exec
  prereg_draft: research/prereg/draft_20261101_core-lag1.md
  note: >
    Draft prereg ready (validated). Code: strategies/rq_core_lag1.py::CoreLag1 = round4.CorePortfolio weights
    shifted by `lag` sessions (spec and tests in the draft §4). Comparator `core` = unchanged CorePortfolio (rerun
    rows). SPA bar is vol-matched (risk reducer). Kill: Sharpe loss > 0.05 or DD > 1.15x.
  result: research/results/core-lag1.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). PASS: one-session delay costs 0.023 excess Sharpe, DD 1.06x (grade B); no change.
- id: core-tranche
  status: done
  priority: 5
  hypothesis: >
    Splitting the core's monthly trend sleeve into 4 tranches rebalanced on month-end + 0/5/10/15 sessions keeps the
    core's excess-of-T-bill Sharpe within 0.03 and max DD within +5% of the untranched core (PRE_DEV 2007-02..2015,
    10 bps) at <= 1.25x turnover, removing rebalance-timing luck from the live book.
  data: "longhist [SPY, EFA, IEF, TLT, GLD, DBC, CASH] extend=true; PRE_DEV 2007-02-28..2015-12-31 gate, DEV non-inferiority"
  cost_min: 16
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (Hoffstein-Sibears-Faber, J. Index Investing
    2019 [B]; Newfound 2019 and Zarattini-Pagani SSRN 5747964 [C])
  family: core_exec
  prereg_draft: research/prereg/draft_20261101_core-tranche.md
  note: >
    Draft prereg ready (validated). Code: strategies/rq_core_tranche.py (TranchedTrendSleeve + CoreTranche; spec and
    tests in the draft §4; n_tranches=1 must reproduce CorePortfolio). 1 free param (n_tranches 4, plateau 3/5).
    Same family as core-lag1: run them on separate days; the second one's SPA includes the first's rows. On
    GitHub Actions those rows' saved returns are missing (the return store is a per-branch cache), so the runner
    refuses this prereg there (2026-11-02 fix; nothing is logged): if core-lag1 has run, set this entry
    `blocked` (blocked_by: family returns not on the runner; the main session runs it on the Mac).
  result: research/results/core-tranche.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). PASS (non-inferiority): -0.007 excess Sharpe, DD 1.04x, same turnover, plateau 3/5 fine (grade B); virtual core_tranche added.
- id: halloween-postpub
  status: done
  priority: 6
  hypothesis: >
    Holding SPY (or the country ETF) November-April and T-bills May-October (Bouman-Jacobsen rule, 0 free params)
    beats buy-and-hold on excess-of-T-bill Sharpe after its 2002 publication: in >= 5/7 country ETFs 2003-2022 and
    in the US 2003-2015, with max DD <= buy-and-hold's. DEEPHIST 1928-1969 is a report.
  data: "longhist [SPY, CASH]; INTL 2003-01-01..2022-12-31 gate, PRE_DEV 2003-01-02..2015-12-31 gate, DEEPHIST 1928-1969 + DEV reports"
  cost_min: 7
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (Bouman-Jacobsen AER 2002 [B];
    Andrade-Chhaochharia-Fuerst FAJ 2013 out-of-sample 37 markets [B]; Jacobsen-Zhang JIMF 2021 [B])
  family: halloween
  note: >
    Code: strategies/rq_halloween_postpub.py, a SPY+CASH SignalStrategy: decide at the last session of October
    (-> 100% SPY) and of April (-> 100% cash), fill next open. No prereg draft: write it from TEMPLATE.md. SPA bar
    on PRE_DEV vol-matched (half the time in cash, so raw SPA vs SPY fails by construction). Never seen on any
    window by us. Kill: Sharpe bar fails in >= 3/7 countries or the US 2003-2015 window. Not a core change by
    itself: a PASS would justify a later prereg of a summer de-risking modifier for B1/core.
  result: research/results/halloween-postpub.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL: US excess Sharpe 0.454 vs 0.456, 4/7 countries, SPA vol-matched p 0.43 (grade B against the effect).
- id: r31-iwm
  status: done
  priority: 7
  hypothesis: >
    The frozen R3-1 rule applied to IWM (small caps; NAESX before 2000) instead of SPY beats IWM buy-and-hold on
    excess-of-T-bill Sharpe with <= 0.7x its max drawdown over PRE_DEV 1993-2015 at 10 bps (pervasiveness of the
    core's trend-exit sleeve across US indices; never run on IWM).
  data: "longhist [SPY, IWM, CASH] extend=true; PRE_DEV 1993-01-29..2015-12-31 gate, DEV report"
  cost_min: 7
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (TSMOM pervasive across indices,
    Moskowitz-Ooi-Pedersen 2012 / Georgopoulou-Wang 2017 [B])
  family: r3_spy_carver
  note: >
    Code: strategies/rq_r31_iwm.py: a registered SignalStrategy wrapping robustness.SymbolSwap(SpyCarver(frozen),
    "IWM"), plus an IWM buy-and-hold SignalStrategy as comparator (the runner's benchmark is SPY only). 0 free
    params. Bars vs the IWM comparator and also report vs SPY. QQQ is left to mom-qqq (B1 on QQQ). Kill: Sharpe or
    drawdown bar fails.
  result: research/results/r31-iwm.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL: excess Sharpe 0.368 vs IWM 0.378; DD 0.46x IWM's (risk reducer only).
- id: b1-shy-riskoff
  status: done
  priority: 8
  hypothesis: >
    B1 with its de-risked capital in short Treasuries (SHY; VFISX before 2002) instead of T-bills beats B1-with-cash
    on excess-of-T-bill Sharpe and CAGR over PRE_DEV 1993-2015 at 10 bps with no deeper drawdown (short notes earn
    the highest term premium per unit of risk and tend to rally in equity sell-offs). The timing rule is frozen; only
    the risk-off asset changes.
  data: "longhist [SPY, SHY, CASH] extend=true; PRE_DEV 1993-01-29..2015-12-31 gate, DEV report (contains the 2022 rate shock)"
  cost_min: 6
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (Frazzini-Pedersen JFE 2014 Treasury
    Sharpe by maturity [B]); longhist proxy table (long-history-data.md)
  family: riskoff_asset
  note: >
    No new code: library:SpyVolTarget with params {cash_symbol: SHY}; comparator b1 = SpyVolTarget(cash_symbol=
    CASH). 0 free params. Not a vol-timing variant (the exhausted family): the exposure path is identical, only the
    cash leg differs. Implementation-level effect, expected +0.1-0.3 pp/yr. Kill: CAGR or Sharpe below B1-with-cash,
    or a deeper drawdown (1994 bond rout is inside PRE_DEV). SPA: no SPA bar (a non-inferiority test vs the b1
    comparator, not a claim vs SPY; the runner still reports the family SPA). kind exploration; the speed-limit bar
    stays (absolute basis). Plumbing-checked 2026-11-02 on the Mac (validate + runner, cold caches).
  result: research/results/b1-shy-riskoff.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). PASS: +0.021 excess Sharpe, +0.29 pp/yr CAGR, shallower DD on 1993-2015; DEV slightly worse (grade B-); virtual b1_shy added.
- id: trend-def-12m
  status: done
  priority: 9
  hypothesis: >
    The core's ETF trend sleeve is robust to its trend definition: the canonical 12-month time-series momentum
    signal (Moskowitz-Ooi-Pedersen) in place of the frozen 1/3/6/12-month blend gives a sleeve excess-of-T-bill
    Sharpe within 0.10 and max DD within 1.25x of the frozen sleeve on PRE_DEV 2007-02..2015 and DEV.
  data: "longhist [SPY, EFA, IEF, TLT, GLD, DBC, CASH] extend=true; PRE_DEV 2007-02-28..2015-12-31 gate, DEV gate (non-inferiority)"
  cost_min: 6
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (MOP 2012 12-month TSMOM [B]); round 3 sleeve
    results (results-rounds2-3.md)
  family: etf_trend_def
  note: >
    No new code: round3:EtfTrendSleeve with params {horizons: [252]}; comparator sleeve = frozen EtfTrendSleeve
    (rerun rows). 0 free params (plateau false: horizons is a tuple). A definition-robustness check of a live sleeve,
    not a new trend sleeve; a PASS changes nothing, a FAIL flags the core's sleeve as definition-sensitive (a
    caveat on its A-grade drawdown evidence). Kill: Sharpe gap > 0.10.
  result: research/results/trend-def-12m.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL (narrow): PRE_DEV +0.14, DEV -0.106 vs the -0.10 bar; the trend sleeve is definition-sensitive (grade B).
- id: gem-dual-mom
  status: done
  priority: 10
  hypothesis: >
    Antonacci's Global Equity Momentum (month-end: if SPY's 12-month return > T-bills', hold the better of SPY/EFA
    over 12 months, else AGG; 0 free params) beats SPY on excess-of-T-bill Sharpe and CAGR (>= SPY - 0.5 pp) with
    <= 0.8x SPY's max DD over PRE_DEV 1997-2015 at 10 bps. Prior: probably fails (C evidence, overlaps trend).
  data: "longhist [SPY, EFA, AGG, CASH] extend=true (EFA = VGTSX, AGG = VBMFX before inception); PRE_DEV 1997-06-30..2015-12-31 gate, DEV report"
  cost_min: 6
  source: "research/topics/strategy-evidence.md → Timing table row 'Dual momentum (GEM)' [C] (listed #4, never tested)"
  family: dual_momentum
  note: >
    Code: strategies/rq_gem_dual_mom.py (month-end decisions via library.month_end_decisions, 12-month total
    returns, fill next open). Return claim, so the SPA bar is raw spa_p <= 0.10. Kill: any bar fails; it then stays
    out of the core (the trend sleeve already holds SPY/EFA/bonds).
  result: research/results/gem-dual-mom.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL: point estimates beat SPY (0.546 vs 0.304), SPA p 0.23; DEV Sharpe 0.37 vs 0.67 (grade C).
- id: country-mom
  status: done
  priority: 11
  hypothesis: >
    Cross-country momentum: each month hold the top 3 of 8 markets (7 country ETFs + SPY) by 12-1 month return,
    equal weight, each slot in T-bills if its 12-1 return is below T-bills', beats SPY on excess-of-T-bill Sharpe
    over PRE_DEV 1997-2015 at 10 bps. Prior: probably fails (sector RS failed; country momentum weak after 2000).
  data: "longhist [SPY, EWJ, EWG, EWU, EWC, EWA, EWL, EWQ, CASH]; PRE_DEV 1997-04-30..2015-12-31 gate, DEV report"
  cost_min: 7
  source: >
    research/topics/strategy-evidence.md → Queue refill 2026-11-01 (Asness-Moskowitz-Pedersen JF 2013
    country-index momentum [B, table numbers unverified])
  family: country_mom
  note: >
    Code: strategies/rq_country_mom.py. 1 free param (top_n 3; plateau 2/4). Return claim, raw spa_p bar. Lowest
    priority: a rotation idea, not a core improvement. Kill: any bar fails.
  result: research/results/country-mom.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, main session's research agent; prereg committed alone first, one run). FAIL: SPA p 0.42 and speed limit fail (grade C).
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
  status: done
  priority: 4
  hypothesis: "A quarterly net-issuance / A1 composite (IC rises with horizon, t about 2-2.5 at lags 3-6) earns a positive long-only excess on DEV."
  data: "alpaca_universe 500 + SEC fundamentals, DEV only"
  cost_min: 30
  source: "ISSUES.md → Exploration ideas; research/results/explore_netiss_smallmid.md"
  family: netiss
  note: >
    Was blocked only because the DEV fundamentals panel (~/alpha-bot/data/cache/stock_inputs_dev.pkl) lives on the
    dev Mac; run there, so no cloud run is needed. Prereg research/prereg/ni-quarterly.md (exploration: DEV is
    in-sample for the signal); code strategies/rq_ni_quarterly.py.
  result: research/results/ni-quarterly.md
  mac_run: >
    Ran on the Mac 2026-11-02 (venue mac_sandbox, normal HOME for the local panel; prereg committed alone first, one run). FAIL 5/8 bars: beats EW top-500 (Sharpe(T-bill) 0.546 vs 0.472, CAGR 11.2% vs 8.3%) but not SPY (Sharpe 0.599 vs 0.680, PSR 0.51, DSR 0.05, family SPA p 0.75, speed limit fails). Net-issuance panel starts 2017-01, and the EW comparator is understated by the 0.002 band; neither changes the verdict. Daily corr with A1 0.89; not worth adding to slot3/slot6 (grade C).
- id: tme-auction
  status: blocked
  priority: 5
  hypothesis: "LAB-TME's month-end TLT return is explained by index extension at T, not the 2/5/7-year auction cycle."
  data: "TLT daily / auction prints"
  cost_min: 5
  source: "research/results/lab_tme_tlt_month_end.md caveat 1"
  family: tlt_month_end
  blocked_by: "DEV and PRE_DEV are both already seen. Registered 2026-11-18 as research/prereg/lab_tme_confirm.md (forward TLT closes 2026-12 -> 2029-11, verdict on/after 2029-12-01); not runnable before then."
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
    Re-checked 2026-11-18 (no run): a lookback/weighting variant of etf_trend on already-seen windows only;
    see research/results/gtaa5-duplicate-check.md.
  result: research/results/gtaa5-duplicate-check.md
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
- id: eap-8k
  status: done
  priority: 12
  hypothesis: >
    Top-500 names inside their predicted earnings window (last year's 8-K Item 2.02 session + 52 weeks, held
    P-10 .. P+1, rest in SPY) earn a positive abnormal return vs SPY after costs on DEV.
  data: "alpaca top-500 v2 + EDGAR submissions JSON (8-K 2.02 dates 2015-2022), DEV only (no free PRE_DEV)"
  cost_min: 0
  source: "research/topics/strategy-evidence.md -> Earnings-announcement premium (Frazzini-Lamont 2007, Savor-Wilson 2016, Barber et al. 2013; B)"
  family: eap_8k
  result: research/results/explore_eap_8k.md
  mac_run: >
    Main session 2026-11-02 (venue mac_sandbox, hand-run script, prereg research/prereg/explore_eap_8k.md): FAIL on
    every bar. Event screen -0.04%/window (t -0.26), actual-date oracle ~0; 8.6%/yr vs SPY 11.6%. Grade C. 9 rows.
- id: short-interest
  status: blocked
  priority: 13
  hypothesis: >
    (a) Avoiding the top days-to-cover decile of the top 500 beats the EW top 500; (b) high aggregate short interest
    forecasts low SPY returns (Rapach-Ringgenberg-Zhou 2016), usable to de-risk the SPY sleeve.
  data: "needs point-in-time short interest for exchange-listed stocks 2016-2022"
  cost_min: 0
  source: "research/topics/alt-data-behavioral.md -> Short interest and fails-to-deliver (2026-11-02)"
  family: short_interest
  blocked_by: >
    No free point-in-time data: FINRA's free files cover exchange-listed stocks only from June 2021 (OTC before);
    NYSE/Nasdaq history is licensed (paid = Jeff's decision); Goyal-Welch shtint is full-sample detrended
    (look-ahead); SEC fails-to-deliver are not short interest. Unblocked only by a paid history.
  result: null
- id: fomc-cycle
  status: done
  priority: 2
  hypothesis: >
    Holding SPY only on sessions in even weeks of the FOMC cycle (week 0 = trading days -1..+3 around a scheduled
    meeting; Cieslak-Morse-Vissing-Jorgensen JF 2019), T-bills otherwise, beats SPY's excess-of-T-bill Sharpe on DEV
    2016-2022 at 10 bps (after the paper's 1994-2016 sample; never looked at by us), and replicates on 1994-2015.
  data: "longhist [SPY, CASH] extend=true + data/fomc_dates.py (scheduled meetings 1993-2022, federalreserve.gov); DEV gate, PRE_DEV 1994-02-04..2015-12-31 replication gate"
  cost_min: 6
  source: >
    research/topics/fed-communication.md -> FOMC-cycle even weeks (Cieslak-Morse-Vissing-Jorgensen JF 2019: even-week
    strategy 11.8%/yr excess, Sharpe 0.88 gross, 1994-2015; held 2014-2016 per the authors; C, abstract/summaries)
  family: fomc_cycle
  prereg_draft: research/prereg/draft_20261102_fomc-cycle.md
  note: >
    Draft prereg ready (validated). Code: strategies/rq_fomc_cycle.py::FomcCycleEvenWeeks = 100% SPY on rows whose
    NEXT session is in an even week (fomc_dates.even_week), else 100% CASH, rebalance daily; 0 free params. The
    meeting table is on main (data/fomc_dates.py, tested). ~56 sides/yr: the speed limit at 10 bps is a real risk.
  result: research/results/fomc-cycle.md
- id: tom-oos
  status: queued
  priority: 3
  hypothesis: >
    Holding the market only over the 4-day turn of the month (last trading day through the 3rd trading day of the
    next month; Lakonishok-Smidt 1988, McConnell-Xu FAJ 2008), T-bills otherwise, beats buy-and-hold on
    excess-of-T-bill Sharpe at 10 bps in the US 1928-1992 (with max DD <= the market's), in >= 5/7 country ETFs
    2000-2022, and in the US 1993-2015. DEV was seen (R2I-4), so it is a report.
  data: "longhist [SPY, CASH] extend=true; DEEPHIST 1928-01-31..1992-12-31, INTL 2000-01-01..2022-12-31 and PRE_DEV 1993-01-29..2015-12-31 gates, DEV report"
  cost_min: 8
  source: >
    research/topics/intraday-literature.md -> Turn of the month: long-history and international evidence (McConnell-Xu
    2008: all US excess return 1987-2005 earned at TOM, out of sample for Lakonishok-Smidt; 31/35 countries; C abstract)
  family: tom
  prereg_draft: research/prereg/draft_20261102_tom-oos.md
  note: >
    Draft prereg ready (validated). Code: strategies/rq_tom_oos.py::TurnOfMonth, calendar only (model:
    rq_halloween_postpub.py); 0 free params. Seen: the SPY TOM rule on DEV (R2I-4, untagged `turn_of_month` rows).
  result: null
- id: redflag-exit5
  status: blocked
  priority: 14
  hypothesis: >
    For names HELD by A1 quality_core (and SM-1), selling at the next open after a newly public red flag (8-K 4.01
    auditor resignation, NT 10-K/10-Q, going-concern 10-K, 8-K 4.02 non-reliance) and re-entering after 5 sessions
    raises the sleeve's excess-of-T-bill Sharpe vs the unfiltered sleeve. Long-only. Exit-side counterpart of
    E-VETO's 60-day entry veto (which FAILED): same events, so the SPA family must include the E-VETO A1 rows.
  data: "Mac-only EDGAR red-flag table (~/alpha-bot/data/cache/edgar/events/events_dev.pkl, top-500 issuers) + alpaca top-500, DEV"
  cost_min: 0
  source: >
    research/topics/results-exploration-edgar.md -> E-VETO ("revisit only with a pre-registered short-window
    version"; seen: pooled top-500 red-flag CAR 5d -0.8%, t -1.79, n 458, then nothing; C)
  family: redflag_exit
  blocked_by: >
    (1) No unseen window: the 5-session exit is chosen from E-VETO's DEV event table (the 1-5 day reaction was seen), so a
    DEV run is grade C at best and QUEUE rule 3 needs a pre-2016 gate; there is no free point-in-time pre-2016 stock
    panel and 2023+ is the locked holdout. (2) Power: A1 held only 46 flagged names at decisions in 7 years; even if the
    seen -0.8% were real the sleeve gains ~+0.1%/yr (t ~0.8), undetectable. (3) SM-1 (ranks 501-2000) has no red-flag
    table, and the cloud runner cannot read the Mac's event table. Unblock: a pre-registered FORWARD log (virtual
    sleeve = A1 with the exit rule from the registration day), reusing strategies/rq_comment_letters.py's overlay with
    the red-flag events. Comment letters are NOT added: CL-1 (2026-11-03) did not support them.
  result: null
- id: comment-letters
  status: done
  priority: 15
  hypothesis: >
    A newly public SEC filing-review comment letter (UPLOAD/CORRESP, dated by EDGAR's dissemination day) is followed
    by a <= -1% net 50-session CAR on top-500 names, and a 50-session next-open exit raises EW top-500 and A1.
  data: "EDGAR daily dissemination index 2016-2022 (data/comment_letters.py) + alpaca top-500 v2, DEV only"
  cost_min: 0
  source: "research/topics/sec-comment-letters.md (Dechow-Lawrence-Ryans TAR 2016, drift 1-5% over 50 days; C, abstract)"
  family: comment_letters
  result: research/results/explore_comment_letters.md
  mac_run: >
    Research agent 2026-11-03 (venue mac_sandbox, hand-run script, prereg research/prereg/explore_comment_letters.md):
    FAIL on every bar. Periodic-review CAR50 -0.34% (t -0.8, n 640, 2016-2020 only: the UPLOAD header lost its
    reference field after 2020); exit overlay lowers EW and A1; SPA p 0.61. Grade C. 12 rows.
- id: factor-mom-styles
  status: queued
  priority: 4
  hypothesis: >
    Time-series factor momentum, long-only: at each month-end the book is split equally across the available style
    sleeves (VIVAX value, VIGRX growth, NAESX small, VISVX small value), each holding its fund if the fund's 12-month
    total return beats SPY's and SPY otherwise. It beats both SPY and the static equal-weight style mix on
    excess-of-T-bill Sharpe over PRE_DEV 1993-11..2015 at 10 bps. Prior: probably fails.
  data: "longhist [SPY, VIVAX, VIGRX, NAESX, VISVX, CASH] extend=true (Vanguard fund NAV total returns; VISVX from 1998-05); PRE_DEV 1993-11-30..2015-12-31 gate, DEV report"
  cost_min: 8
  source: >
    research/topics/sweep_2026-11.md row 1 (Ehsani-Linnainmaa JF 2022: avg factor +1 bp/mo after a losing year,
    +53 bp after a winning one; Arnott-Kalesnik-Linnainmaa RFS 2023; international mixed, Cakici et al.; B)
  family: factor_mom
  prereg_draft: research/prereg/draft_20261103_factor-mom-styles.md
  note: >
    Draft prereg ready (validated). Code: strategies/rq_factor_mom_styles.py::FactorMomStyles (modelled on
    rq_gem_dual_mom.py; `rule: tsfm` = the signal, `rule: static` = the comparator; spec and tests in the draft §4).
    1 free param (lookback 252, plateau 189/315). Not an exhausted family: C1 held factor ETFs statically on DEV, and
    sector/country rotation are relative-strength rules across markets, not style-vs-market timing. DEV is a report
    (2016-22 style returns are common knowledge; VLUE seen in C1). Kill: any PRE_DEV bar fails.
  result: null
- id: borrow-fee-veto
  status: blocked
  priority: 16
  hypothesis: >
    Dropping names with a high stock-borrow fee (top decile of the IBKR fee file at the decision date) from SM-1's and
    A1's long books raises their excess-of-T-bill Sharpe vs the unfiltered books (anomaly returns live in high-fee
    names: Muravyev-Pearson-Pollet JF 2025 [A]; Drechsler-Drechsler NBER w20282 [B]).
  data: "needs point-in-time borrow fees; none free historically (MPP used paid Markit)"
  cost_min: 0
  source: "research/topics/sweep_2026-11.md row 2"
  family: borrow_fee
  blocked_by: >
    archive running since 2026-11-03 (first file once the change reaches main and the evening monitor runs); testable
    from ~2027-11 with >= 12 months. No free history exists, so only the forward archive counts: data/borrow_fees.py,
    paper-reports data/forward/borrow_fees/<asof>.csv.gz (US common stocks: fee, rebate, available, file timestamp),
    written by monitor.yml's combined job. Then a pre-registered forward veto test on SM-1/A1. Never a DEV test.
  result: null
- id: dividend-month
  status: blocked
  priority: 17
  hypothesis: >
    Top-500 names predicted to pay a dividend this month (an ex-date in the same calendar month a year earlier;
    Hartzmark-Solomon JFE 2013 [B]) earn a positive abnormal return vs SPY after costs on DEV, and a monthly tilt into
    them beats the EW top 500.
  data: "alpaca top-500 v2 + a point-in-time ex-dividend-date table 2015-2022, DEV only (unseen)"
  cost_min: 0
  source: "research/topics/sweep_2026-11.md row 3"
  family: dividend_month
  blocked_by: >
    Needs a loader: per-name ex-dividend dates as known at each date (Alpaca /v1/corporate-actions or Yahoo events),
    which the runner's alpaca_universe panels do not carry. Prior weak: EAP-1 (scheduled-event premium, same
    universe) failed; ~12 turns a year at 5-10 bps likely erase a 0-0.5 pp/yr gross edge.
  result: null
- id: sbc-bond-regime
  status: blocked
  priority: 18
  hypothesis: >
    Holding a 60/40 SPY/10-year-Treasury mix with the bond leg in T-bills whenever the trailing 36-month stock-bond
    return correlation is positive raises excess-of-T-bill Sharpe and lowers max DD vs the plain 60/40 over 1956-2015
    (the stock-bond correlation is persistent and macro-driven: Brixton et al. JPM 2023 [B]; timing gain C).
  data: "needs FRED GS10 synthetic constant-maturity bond returns 1953+ paired with the Ken French daily market"
  cost_min: 0
  source: "research/topics/sweep_2026-11.md row 4"
  family: sbc_regime
  blocked_by: >
    1993-2015 (longhist bonds) holds one regime change (~2000), so there is no power there. Unblock: a synthetic
    Treasury return loader from FRED yields plus a runner window pairing it with DEEPHIST, so the 1966-1999 positive-
    correlation era is in sample. Expected use: risk reduction for the core's bond legs only (its trend sleeve already
    exits bonds in bond downtrends).
  result: null
- id: ns1-mac5-tilt
  status: done
  priority: 14
  hypothesis: "An SPY/BIL overlay that leans in after 5-day index losses (Baltussen MAC(5), w in [0.7, 1.0]) beats SPY risk-adjusted on DEV after costs (2 trials: plain, VIX-conditioned)."
  data: "longhist SPY + CASH; FRED VIXCLS; DEV 2016-2022, pre-DEV 1993-2015 as a second regime"
  cost_min: 6
  source: "research/topics/news-shocks.md -> Testable hypotheses NS-1 (Baltussen-van Bekkum-Da JFE 2019, Nagel RFS 2012; B)"
  family: index_reversal_tilt
  note: "Code: strategies/rq_ns1_mac5_tilt.py (Mac5ReversalTilt, Mac5ReversalTiltVix); preregs ns1-mac5-tilt.md (plain) + ns1-mac5-tilt-vix.md (VIX), registered together, one run each."
  result: research/results/ns1-mac5-tilt.md
  mac_run: >
    Ran on the Mac 2026-11-14 (venue mac_sandbox, research agent; both preregs committed alone first, one run each, 2 trials). FAIL: DEV @5 bps excess Sharpe 0.529 (VIX 0.549) vs SPY 0.614, SPA vol-matched p 1.00, turnover 25x (15x)/yr; PRE_DEV 0.371 (0.406) vs 0.406 (grade B against the effect).
- id: ns3-shock-freeze
  status: done
  priority: 15
  hypothesis: "B1 with a 5-session no-de-risk freeze after a <= -3% SPY day beats plain B1 (trades less, sells fewer liquidity-crash lows)."
  data: "longhist SPY + CASH PRE_DEV 1993-2015 and French daily 1927-1992 (gates); DEV report (B1 holdout spent: 2nd look rules)"
  cost_min: 6
  source: "research/topics/news-shocks.md -> NS-3 (own catalog median 17-session recovery; C)"
  family: spy_vol_timing
  note: "2 trials: ns3-shock-freeze (-3%) and ns3-shock-freeze-2p5 (-2.5%); code strategies/rq_ns3_shock_freeze.py; full-family SPA by research/prereg/ns3_shock_freeze_analysis.py."
  result: research/results/ns3-shock-freeze.md
  mac_run: >
    Ran on the Mac 2026-11-14 (venue mac_sandbox; preregs committed alone first, each run once). FAIL: PRE_DEV 1993-2015 passed every bar (excess Sharpe 0.445 vs B1 0.424, CAGR 8.2% vs 7.8%, same DD and turnover) but French daily 1927-1992 excess Sharpe 0.414 vs 0.418 (-2.5%: 0.417) and family SPA vol_matched_rf p 0.274; DEV context worse (0.498 vs 0.662, DD -33.7% vs -19.6%, COVID). Gain hinges on 3 events. Grade C.
- id: ns2-news-veto
  status: done
  priority: 16
  hypothesis: "Vetoing a top-500 name for 60 sessions after a <= -5% SPY-adjusted day with an 8-K accepted that day improves the A1 quality sleeve (2 trials: any item; items 5.02/4.02/8.01/1.05)."
  data: "alpaca_universe top 500 DEV; EDGAR submissions acceptanceDateTime + items"
  cost_min: 0
  source: "research/topics/news-shocks.md -> NS-2 (Chan 2003, Jiang-Li-Wang 2021, Cline-Walkling-Yore; B)"
  family: news_shock_veto
  result: research/results/ns2-news-veto.md
  mac_run: >
    Research agent 2026-11-14 (venue mac_sandbox, normal HOME for the local panel, hand-run script
    scripts/explore_news_veto.py, prereg research/prereg/ns2-news-veto.md): FAIL on every bar, both trials. Vetoed
    names rebound (CAR60 vs SPY +0.95%, t 0.7, n 2,629; +2.9% for A1 holdings); veto lowers A1 (Sharpe 0.541 / 0.524
    vs 0.547, CAGR -0.9 %/yr); SPA p 1.00. 4 counted rows + 2 reruns.
- id: lottery-veto
  status: done
  priority: 17
  hypothesis: "Cap-weighted top 500 minus the top decile by MAX5 (mean of last month's 5 largest daily returns), monthly, beats cap-weighted top 500 on DEV (variants: salience measure; ranks 501-2000)."
  data: "alpaca_universe top 500 and 501-2000, DEV"
  cost_min: 20
  source: "research/topics/behavioral-psychology.md -> H2 (Bali-Cakici-Whitelaw 2011, Hou-Xue-Zhang 2020; A/B: weak prior, +0.1-0.5 pp/yr)"
  family: lottery_veto
  note: "Unblocked 2026-11-14: overlay strategies/rq_lottery_veto.py (LotteryVeto / CapWeightUniverse), hand-run scripts/rq_lottery_veto.py; prereg research/prereg/lottery-veto.md."
  result: research/results/lottery-veto.md
  mac_run: >
    Research agent 2026-11-14 (venue mac_sandbox, normal HOME for the local panels; prereg committed alone first, one run, 13 rows).
    FAIL, 0/3 variants. Top-500 MAX5 veto vs unvetoed cap-weighted top 500: -0.03 %/yr (t -0.04), Sharpe(T-bill) 0.628 vs 0.612 (SPY 0.615);
    ST veto -0.13 %/yr. Ranks 501-2000: veto +1.9 %/yr vs its CW (t 1.0, IC t 2.2) but Sharpe 0.551 < SPY 0.615. Family SPA vs SPY p 0.32. Grade C.
```
<!-- queue:end -->
