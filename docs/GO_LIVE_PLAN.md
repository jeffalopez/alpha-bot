# Go-live plan: from the forward exam to real money (mechanical)

> Written **2026-12-22, before any forward-exam verdict exists** (earliest 2027-05-06). Nothing here enables live
> trading. Real money, its amount and switching an account to live are always Jeff's decision (CLAUDE.md §3/§4).
> This file adds the *decision rule* on top of [GO_LIVE.md](GO_LIVE.md) (gates, keys, caps, kill switch, first 30
> days), which it does not repeat. Code: `src/alpha_bot/ops/golive_plan.py`; journal entry D7.

## For Jeff, in plain English

- In May 2027 the paper exam grades three books. This plan says, in advance, what we do with each possible result,
  so nobody picks after seeing the numbers.
- **The default for real money is plain S&P 500 (SPY).** A book replaces it only if it passed the exam **and**
  made more money than SPY on paper, after costs, without falling further than SPY did.
- **Only one book goes live**, with **$1,000** in your IRA. More money is added in steps, each step only after the
  live account has tracked its model for months (time and tracking, never a good month).
- **No leverage** until an unleveraged book has beaten SPY with real money for a year.
- If a live book breaks its rules, we stop it and go back to SPY. Losing money alone is not a rule (any book can
  trail SPY for a while); breaking the model, or trailing SPY for two full years, is.
- Your only jobs: say yes (or no), open and fund the IRA, and create the live key. Everything else is automatic.

## 1. Inputs (all read-only, all logged before this decision)

Per candidate (b1 = slot1 B1, core = slot8 R4-1, growth = slot5 R7-1; control = slot9 SPY):

- **Verdict**: the single-shot record in `reports/forward_exam/verdicts.jsonl` (`scripts/forward_exam.py verdict`,
  prereg §8). PASS / FAIL; nothing logged = PENDING (too early, the B1 rebalance extension to ≤ session 252, or a
  control-void suspension, §8.4); a spec change = ENDED (§9, same as FAIL).
- **Beats SPY** (Goals 1; Decisions 2026-11-17): exam-window *strategy return after live fees − SPY total return*
  > 0 (the evaluator's `reported_vs_spy`, prereg §7: reported, never an exam criterion) **and** the book's max
  drawdown ≥ slot9's over the same days (no deeper fall; a tie is allowed). Paper equity of both slots from the
  paper-reports execute reports.
- **12-month review** (§10, session 252, 2027-11-03): one pre-set second look for a book that passed but trailed.

`PYTHONPATH=src .venv/bin/python scripts/go_live_status.py --plan` prints the row and action;
`--plan --propose <b1|core|growth|spy> --amount N` exits 2 (REFUSED) unless the table allows exactly that.

## 2. The decision table

Each book gets one class: **qualifies** (PASS and beats SPY), **trails** (PASS, does not beat SPY), **fail**
(FAIL, ENDED, or a failed 12-month review), **pending**, or **unscored** (PASS but a figure is missing; fix the data,
never guess). The table walks the unlevered books in a fixed order, **b1 then core**. B1 is first because it is one
fund plus cash, so it tracks its model at $1,000 (the core skips trades under the $25 minimum) and has the largest
capacity. Growth is never the first book (§4).

| Row | Condition | Action | Book, first capital |
|---|---|---|---|
| T0 | today < 2027-05-06 | NOT_YET: paper only, no real money (D3) | none |
| T1 | the first book in the walk is pending or unscored | WAIT for it (at most session 252); no book; if Jeff funds meanwhile, plain SPY | SPY only, $1,000 |
| T2 | b1 qualifies | GO_BOOK: propose B1 | B1, $1,000 |
| T2r | b1 trailed at the verdict, then passed its 12-month review and beat SPY over sessions 1–252 | GO_BOOK: propose B1 | B1, $1,000 |
| T3 | b1 is final and not qualifying; core qualifies | GO_BOOK: propose core | core, $1,000 |
| T3r | as T3, core qualifying at its 12-month review | GO_BOOK: propose core | core, $1,000 |
| T4 | no unlevered book qualifies (any mix of fail / trails, growth's result ignored) | SPY_DEFAULT | plain SPY, $1,000 |
| T4g | the T2/T3 book fails the small-account check at $1,000: GO_LIVE G5 (DEV drag/TE, `scripts/scaling_playbook.py`) OR the fidelity check on its own paper record (`scripts/small_account_fidelity.py`) | SPY_DEFAULT; Claude asks Jeff once whether to start that book at the smallest amount passing both | plain SPY, $1,000 |

- GO_BOOK proposes; it never enables. GO_LIVE G2–G9 must all pass first (`scripts/go_live_status.py`).
- A book in T4 that later qualifies at its 12-month review replaces plain SPY (T2r/T3r), never a live book.
- Plain SPY runs through the same live path (`buy_and_hold`, paper shadow slot9, SPY traded as IVV), so the
  plumbing is proven at $1,000 while no book has earned the money. No manual trading.

## 3. Starting capital, caps and the circuit breaker

`config/live.json` as the table prescribes (`golive_plan.live_config`; Claude writes it on go-live day, GO_LIVE Part
H step 2): `capital_cap` = `active_cap` = **1000**; `account_type` `roth_ira` (traditional if Roth isn't allowed);
`strategy` / `paper_slot` / `book` of the chosen row (B1 `spy_voltarget`/slot1, core `core_portfolio`/slot8, SPY
`buy_and_hold`/slot9; all `unlevered`); vehicles SPY→IVV, EFA→IEFA, GLD→GLDM, BIL→SGOV (SPY row: SPY→IVV only).
Settings already in code, unchanged: collar 2%; margin multiplier 1 read back before every run; post-trade holdings
≤ cap × 1.10; circuit breaker trips on after-close equity > 2% below positions × closes + cash or a one-day drop
> 25% (unlevered; growth 55%); every order collared, `L-` ids, sells ≤ held, buys ≤ cash.

## 4. Deposit ladder (add by proof) and the leverage rule

| Rung | Capital | Minimum time at rung |
|---|---|---|
| L0 | $1,000 (start) | 63 live sessions and ≥ 3 executed rebalances |
| L1 | $5,000 (= Part D R1) | same |
| R2–R5 | $25k, $100k, $250k, $1M | GO_LIVE Part D (B1's time doubled from R2, INTL-R; growth stops at $25k) |

Each step: Part D **P1–P7** over the rung (live vs simulator TE ≤ 100 bps, gap ±0.50%, no 5-session break; fills
≤ 5 bps; fees ≤ 2× model; 4 green digests, one `halt` drill; capacity and G5 at the next rung), then **P8 Jeff's
dated yes**. Never more than 5× per step; no raise in the first 3 live months; P&L is not a criterion; the ladder
freezes while the book trails SPY at its 12-month mark (§5). `golive_plan.next_rung` encodes the table.

**Leverage** (Decisions 2026-11-19 (3), `golive_plan.leverage_allowed`): none in the first book. A levered book
(growth, 2x/3x funds) may be proposed only when **all** hold: an *unlevered book* (not plain SPY) has ≥ 252 live
sessions, beat SPY after costs over its live record, fell no deeper than SPY, and Part D P2–P5 are green; and
growth passed its exam, beat SPY on paper and passed its own 12-month review. Then it replaces the live book with
`active_cap` back at $1,000 (the rest stays cash) and climbs the ladder again to its $25k ceiling, each step Jeff's yes.

## 5. Stop and revert to SPY (written before the outcome; `golive_plan.STOP_RULES`)

| Event | Action | Who |
|---|---|---|
| §10 review fails on A (implementation) | `halt` now, then revert to SPY | Claude halts; Jeff's yes to revert |
| §10 review fails on B or C | revert to SPY at the next rebalance | Jeff's yes, Claude recommends |
| live + paper record trails SPY at the 24-month review | revert to SPY | Jeff's yes, Claude recommends |
| trails SPY at the 12-month review | freeze the ladder, keep the book | Claude |
| unlevered book falls deeper than 1.05 × SPY in a ≥ 10% SPY fall | `halt` (a bug); revert unless a fix explains it | Claude halts; Jeff's yes |
| Part D D1–D4 | halt or lower `active_cap` one rung | Claude |
| Part D D5 (two demotions in 12 months) | `active_cap` back to $1,000, written review | Claude |
| circuit breaker not cleared in 5 sessions | stay halted, then revert to SPY | Claude halts; Jeff's yes |
| Jeff writes a revocation line | every live run refuses | Jeff |

Reverting is a new approval line naming `strategy buy_and_hold` (the locks need it); Claude pre-writes it, Jeff
says yes in chat, Claude records his words. A loss alone is never a trigger (GO_LIVE Part E).

## 6. What Jeff does by hand (the only manual steps)

1. **Say yes** (or no) to the table's row: book, $1,000, IRA. Claude writes the approval line in his words
   (format: GO_LIVE Part H, `LIVE TRADING APPROVED (Jeff)`).
2. **Open and fund** the Alpaca IRA with $1,000 only (direct contribution, no automatic deposits); turn on
   fractional trading.
3. **Create the live API key** and paste `ALPACA_LIVE_API_KEY` / `ALPACA_LIVE_SECRET_KEY` as GitHub secrets; set
   `LIVE_CAPITAL_CAP=1000`, then `LIVE_ENABLED=yes`. Each later rung repeats steps 1–2 and the cap variable.

## 7. Everything else is automatic (existing scripts and flags)

1. Monthly until the verdict: `scripts/forward_exam.py status` (read-only) and this plan's
   `scripts/go_live_status.py --plan` (prints T0).
2. After session 126: the independent audit, then `scripts/forward_exam.py verdict --candidate <c> --single-shot`
   per candidate; then `go_live_status.py --plan` for the row and `go_live_status.py` for G1–G9;
   `go_live_status.py --plan --write-evidence` commits the table's evidence (`reports/golive/plan_evidence.json`),
   which the live lock L5 re-runs the table on every run (execution/live_locks.py).
3. Claude writes the proposal (row, evidence, G1–G9) and asks Jeff the §6 question.
4. After Jeff's steps: one reviewed commit with `config/live.json` and the armed-repository test (GO_LIVE Part H;
   `.github/workflows/live-trade.yml` already exists, inert without the file); the live rehearsal, the read-only
   live check, the
   day −7 / −1 dry runs (`execute=false`), then day 0 on the next rebalance day. The live path runs only in GitHub
   Actions on `main` (lock L3), never on the Mac: while Actions is blocked, go-live waits.
5. Weekly: the review reads the live digest, Part D P/D rules and §5; Claude halts or lowers `active_cap` itself
   and asks Jeff only for a raise or a revert.

### Small-account check (T4g; 2026-12-27, numbers: GO_LIVE Part H)

G5 AND the fidelity check on the book's paper record (`golive_plan.start_check`), both re-run 2026-12-28 with the live engine's own settings (`live_rebalance_config` / `live_postopen_config`, imported). Core, fractional legs: G5 PASS at $500 (drag +24.7 at its 25 limit, TE 17.6), $750 (+20.3 / 17.5), $1,000 (+18.0 / 17.5); fidelity PASS at all three. So core passes T4g at $500, $750 and $1,000 (whole shares: fail). Earlier G5 rows used paper settings.

## 8. Monthly "GitHub off" rehearsal (lesson L5)

Every backup was tested alone, never as the only runner. Once a month the Mac proves it could run a full trading
day with GitHub switched off:

    PYTHONPATH=src .venv/bin/python scripts/resilience_drill.py

PASS / FAIL per item, exit 1 on any FAIL; read-only (never trades, commits or pushes): no DISABLE file; every
`ops/launchd/` agent loaded (`launchctl list`); launchd's interpreter ≥ 3.11, importing the code clone, xdist
present; the whole self-test within half its 15-minute limit; the calendar cache fresh (≤ 7 days) and covering the
next session; the fallback's plan of every phase for the last session (every required job has its record; the
fail-soft archives don't count) and for the next one (every job would run, no slot without keys);
`fallback status --phase P --as-of` exit 0 per phase; `gh auth status`; `git push --dry-run` on paper-reports.
`--engines` adds `run --dry-run --as-of` per phase (engines read the paper broker, never order). `--offline --quick`
is the no-network form (network items SKIP).

**Weekly review instruction:** on the first weekend of each month, run the full form with `--engines` on the Mac,
paste the PASS/FAIL table into the review, and open a fix (Known Bugs) for every FAIL before the next session.
Two FAILs of the same item in a row: a decision-journal entry and a lesson. Routine prompts are unchanged; the
review reads this section.
