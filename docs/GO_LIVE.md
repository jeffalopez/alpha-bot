# Going live: checklist and runbook

> **Status (2026-12-27): NOT live.** Everything runs on Alpaca *paper* accounts. The live code path (Part F
> hook 8 + the circuit breaker) is **built, tested and inactive**: no live key, no `config/live.json`, no approval
> line exist (the `live-trade` workflow is committed but inert without the file; switch-on checklist in Part H), and the engine refuses a live broker unless every lock passes (Part H). This document says what has to be true before that changes,
> who decides what, and how the first month would run. Going live needs **Jeff and Claude to
> agree** (ISSUES.md → Decisions, CLAUDE.md §3–4).

Part A is for Jeff, in plain English. Part B is the exact gates Claude checks. Parts C–H are the
design: key isolation, capital cap, kill switch, first 30 days, and the code still to build.
**Which book (or plain SPY) goes live after the forward exam, the $1,000 start, the deposit ladder from it, the
leverage rule and the revert-to-SPY rules: [GO_LIVE_PLAN.md](GO_LIVE_PLAN.md)** (decision table written
2026-12-22, before any verdict; `scripts/go_live_status.py --plan`).

---

## Part A: for Jeff (plain English)

**What "going live" means.** The bot would trade a small amount of your real money in a separate
Alpaca *live* account, using the same strategy and the same code that has been running on paper.
Nothing about how decisions are made changes; only the account does.

**What you decide (nobody else can):**

1. **The amount.** Pick an amount you'd be fine losing entirely. The bot runs unattended and a
   strategy can lose money for years, even when it works as designed (B1 fell 43% in the 2000–02
   rehearsal). **Jeff's decision (2026-11-19): start with $1,000**, adding by proof (ISSUES.md Decisions); Claude's earlier
  recommendation was $5,000 (why: Part G). With fractional
   shares, $5,000 tracks the model as well as $1 million does; below $5,000 the bot works for B1 alone,
   but portfolios skip small trades. If fractional orders don't work, the minimum is $25,000 (better:
   wait for a fix). Any later increase follows the capital ladder in Part D and needs your yes each time.
2. **The account type: an IRA (decided 2026-11-18, ISSUES.md → Decisions; Roth if you qualify).**
   - *Why:* no tax on trades inside the account. In a taxable account no book beat SPY after tax
     (C6, `research/results/c6_after_tax.md`), and the growth book only works tax-free.
   - *What you still confirm at go-live:* the annual contribution cap vs moving existing IRA/401(k)
     money (Alpaca may not support rollovers), the Roth income limit, and that withdrawals are locked
     until retirement age. A repurchase inside an IRA can permanently cancel a loss you took in a
     taxable account (wash-sale rule), so avoid trading the same funds in a taxable account.
   - *Taxable fallback (only if an IRA is impossible):* plain SPY, or a book that beats SPY **after
     tax** on paper; then the closed tax items come back (DBC → PDBC, a HIFO-capable broker, the TLH
     swap at ≥ $50k, the wash-safe/holding-period/December-TLH preregs; `research/results/c6_after_tax.md`,
     `research/results/tlh_2026-11.md`).
3. **Whose money it is.** If the money is shared (a spouse or anyone else), get their agreement
   first. The approval note in ISSUES.md records that you did.
4. **Cash only, no margin.** The bot never borrows. Alpaca doesn't offer true cash accounts (every account
   is technically a margin account, checked 2026-11-01), so the second lock is an account *setting*: margin
   multiplier 1 and shorting off, which the bot reads back before every run (Part D.4).
5. **A small spending decision (optional, recommended): GitHub Pro, about $4/month.** It lets the
   live keys be stored so that only the official `main` branch can use them (Part C). Without it
   there's a free fallback that is safe but weaker.

**What you do on go-live day (about 20 minutes, once):**

1. Open the Alpaca live account (type from point 2), fund it with **only** the agreed amount, and
   don't set up automatic deposits.
2. Create the live API key in Alpaca and paste it into GitHub yourself (Part C has the exact
   names). Claude never sees or handles live keys.
3. Write (or tell Claude to write) the approval line in ISSUES.md with the date, the amount, the
   account type, and "co-owner consent: yes/not applicable" (`yes` = the account holder's written consent when
   the account is in someone else's name; a play-money line also ends `account holder consent: yes; go.`).
4. Turn the live switch on in GitHub: Settings → Secrets and variables → Actions → Variables →
   `LIVE_ENABLED` = `yes`, on a trading day **after 09:25 ET**: the next morning's run is the first real trade
   (a bootstrap into the current target; Part H, "Timing of the switch-on").

**How to stop it, any time, for any reason (no permission needed from anyone):**

- **Pause trading, keep what it holds:** GitHub → Settings → Secrets and variables → Actions →
  Variables → set `ALPHA_BOT_KILL_SWITCH` to `halt`. Delete the variable to resume.
- **Sell everything at the next market open:** same place, set it to `flatten`.
- **Turn live off completely, always in this order** (Part E, "Emergency procedure"): (1) set
  `ALPHA_BOT_KILL_SWITCH` (`halt` or `flatten`); (2) GitHub → Actions → `live-trade` → "Run workflow" with
  **execute = true**: that run cancels the orders resting for today (and, under `flatten`, sells); (3) only then
  set `LIVE_ENABLED` to `no` (or "Disable workflow"). `LIVE_ENABLED = no` skips every job, the cancelling run too,
  so setting it first would leave today's resting orders live.
- **Emergency, from your phone** (only if GitHub can't be reached): in the Alpaca app or dashboard cancel the
  open orders and "Close all positions", then revoke the API key, and tell Claude. The bot can't trade without
  the key.

**What you won't be asked to do:** watch it, approve trades, or react to losses. Claude monitors
everything automatically and fixes bugs; you only hear about real-money decisions (more money,
or stopping for good).

---

## Part B: go-live gates (Claude checks every one; all must pass)

Each gate names its evidence. Claude records the evidence (links to reports, numbers) in ISSUES.md
in one "Go-live evidence" entry before proposing go-live. Any gate that fails means no proposal.
Current status of every gate per candidate: `scripts/go_live_status.py` (read-only) → `reports/golive/status.json`.

| # | Gate | Pass criterion | Evidence |
|---|---|---|---|
| G1 | **Holdout pass** | The strategy to go live passed its pre-registered holdout rule in its single look (B1: Sharpe ≥ SPY's and smaller max drawdown at 10 bps, 2023-01-01 → look date). A challenger needs its own pre-registered look. | `research/holdout_log.csv` row + research/topics/results-audit-holdouts.md entry |
| G1 | **Holdout pass OR pre-registered forward exam pass** (`research/prereg/forward_exam_2026-11.md`) | Either the strategy passed its pre-registered holdout rule in its single look (B1's rule was Sharpe ≥ SPY's and smaller max drawdown at 10 bps, 2023-01-01 → look date), **or** it passed the pre-registered forward exam: a single-shot verdict at session 126 of its own paper slot on implementation fidelity, behavior bands, crash cushion and no shortfall vs its own simulation; beating SPY is reported, not required. A challenger needs its own pre-registration and its own forward clock. | `research/holdout_log.csv` row + RESEARCH.md entry, or the exam verdict in RESEARCH.md + `reports/forward_exam/` |
| G2 | **Reliability suite** | `pytest -q` and `ruff check .` green on `main`, including the execution failure drills (`tests/test_execution.py`: API errors mid-run, landed timeouts, partial fills, rejections, missing data, kill switch) **and** the order-policy and small-account tests. The live code path (Part F) has its own drills on `FakeBroker` with `paper=False`, including "live key missing", "cap mismatch", "LIVE_ENABLED unset". | CI run on the go-live commit |
| G3 | **Paper shadow test ≥ 3 months** | ≥ 63 sessions and ≥ 3 executed rebalances on the candidate's own paper slot, with the collared order policy on for the last ≥ 21 sessions. Paper vs simulator (`execution/shadow.py`, same order policy, dividends added back): annualized tracking error **≤ 100 bps**, cumulative gap **within ±0.50%**, no 5-session break. Implementation shortfall: notional-weighted mean fill slippage vs the official open **≤ 5 bps** (the backtest assumption); every single fill worse than 25 bps explained in writing. | `reports/paper/*.json`, `health.json`, `reports/weekly/` |
| G4 | **Monitor green ≥ 4 weeks** | `health.json` green for the last 4 consecutive weekly digests: no open HALT_SAFE or DEGRADE alert, no reconciliation halt that needed a human, every LOG alert of the period resolved with a cause. | `reports/weekly/*.md`, `alerts/resolved/` |
| G5 | **Small-account simulation acceptable at the chosen amount** | At the approved capital and the order style that will actually be used (fractional legs only if G3 shows Alpaca accepted them; otherwise `opg_whole`): drag vs the research backtest **≤ 25 bps/yr** and tracking error vs research **≤ 30 bps** over DEV (`backtest/small_account.py`). | `reports/live_readiness/small_account_and_order_policy.md` (re-run if the strategy or engine defaults changed) |
| G6 | **Protective orders live in the engine** | Collared limit orders (default 2%) wired into the engine (Part F hooks 1–6), tested, and used on paper for ≥ 21 sessions without an unexplained missed fill. | tests + paper reports |
| G7 | **Key isolation and caps verified** | Part C set up by Jeff; a **read-only** live connection check (account + positions, no orders) succeeded; a dry run on the live account produced the same plan as the paper slot for the same day; capital cap from `config/live.json` matches the ISSUES.md approval. | dry-run report under `reports/live/` |
| G8 | **Fresh facts** | research/topics/broker-alpaca-live.md entries on Alpaca order types, fees, paper limits and GitHub environments are inside their re-verify dates (re-verify if not). | its header and RESEARCH.md → Index dates |
| G9 | **Jeff's approval** | ISSUES.md → Decisions has a dated line: amount, account type (IRA type; taxable only under the Part A fallback), cash-only, co-owner consent, and Jeff's explicit "go". `LIVE_TRADING_APPROVED=yes` is set only after that line exists. | ISSUES.md |

> **G1 amendment (2026-11-01).** Both holdout looks failed: B1 at look #1 and R4-1 `core_portfolio` at look #2
> (`research/holdout_log.csv`). CLAUDE.md §6 and ISSUES.md → Decisions forbid further looks for that
> vol-target/trend family, which includes R7-1. As written, G1 could never pass again. The forward exam was
> registered before any forward data existed (first fills 2026-11-02), and its thresholds come only from
> 1993–2022 history. It tests what a short sample can test (the code and the model behave as designed), not
> an edge vs SPY. G2–G9 are unchanged, and real money still needs Jeff's dated approval (G9).

### How each book is judged (2026-11 audits; criteria text, no gate number changed)

From `research/audit/2026-11_literature_strategy_audit.md` and `research/audit/2026-11_own_research_audit.md`.
These say what evidence a go-live proposal may cite; G1–G9 above stay as written.

- **B1 `spy_voltarget` (slot1, role key `champion`) is a drawdown-control book, not a Sharpe edge.** With a 1.0 cap
  the literature supports crash and left-tail control [A], not a higher Sharpe [C]; it failed holdout look #1. Judge
  its paper and live record on **max drawdown, worst month and time underwater vs SPY**, and expect about 0 Sharpe
  edge. A proposal never cites B1's Sharpe as its reason. (The role key stays `champion`: it is an identifier in
  config, reports and tests; the digest's words say "drawdown-control book".)
- **R7-1 `core_growth` (slot5) is evidence grade C.** Its PASS used windows seen while designing it; never cite the
  PRE_DEV PASS as validation. Before any live proposal it needs (1) **its own forward record**: G3 on slot5 itself,
  with the real-vs-synthetic gap tracked per fund (TMF and TYD differed by ≈ 1 pp/yr in our data check), and
  (2) **a pre-registered forward bar committed before that record is read**: the forward exam
  (`research/prereg/forward_exam_2026-11.md`, slot5 is in it) is that bar; a different bar needs its own prereg.
  Plus the Decisions 2026-11-17 rule (beat SPY's return on paper), Jeff's leveraged-ETF call, and the cap below.
- **R7-1 live cap (decided 2026-11-18): ≤ $25,000 until a new pre-registration.** EFO and TYD are too thin
  (ADV $0.2M / $0.7M, empty opening auctions, 19–24 bp median spreads; ceiling ≈ $25k by the Part D rule), so R7-1
  stops at ladder rung R2 and is never proposed above it. Lifting it needs a new prereg of a liquid version (e.g.
  unlevered IEFA/IEF legs with lower gross), not an execution tweak. Its thin legs trade as `day` limits after the
  open, not OPG, before the first real dollar (scaling-playbook follow-up (b)).
- **Learning slots are never promotion evidence.** slot2 `stmom_top500_long` (long-only top-500 STMOM was never
  tested in the literature, no out-of-sample replication), slot3 and slot6 run to learn fills and decay. If one is
  ever re-registered, its bar is excess return vs SPY, not a long-short spread.
- **Stock sleeves: plan on about half the backtest return** (published signals keep ≈ half after publication) and
  **≤ 20 bps/month net** for multi-signal composites. Any expected-return figure in a proposal uses these haircuts.
- **Day-trade labs (slots 4 and 7) are measurement only**: every sleeve grades C as an edge; never a go-live path.

Not a gate, by design: recent P&L. The holdout and paper period test *the code and the model*,
not luck. A losing paper quarter doesn't block go-live if G1–G9 pass; a winning one doesn't
replace any of them.

---

## Part C: live-key isolation

### What GitHub offers on this repo (researched 2026-10-31, research/topics/broker-alpaca-live.md → Live readiness)

> **2026-12-29: the repo has been PUBLIC since 2026-12-22.** Before any real money: run live from a separate PRIVATE
> repo (config/live.json carries the account number, live state goes to `live-reports`, and Actions logs of a public
> repo are public), and keep live keys in an environment limited to `main`, never as repository secrets. The text
> below was written when the repo was private.

The repo was **private** on a personal **GitHub Free** account. From GitHub's docs on deployment
environments:

| Feature | Private repo, Free | Private repo, Pro ($4/mo) | Public repo (any plan) |
|---|---|---|---|
| Environment **secrets** | ❌ | ✅ | ✅ |
| Deployment branch restrictions ("only `main` may use this environment") | ❌ | ✅ | ✅ |
| **Required reviewers** (manual approval before a job runs) | ❌ | ❌ (Enterprise only for private repos) | ✅ |
| Wait timers | ❌ | ❌ | ✅ |
| Protected branches / rulesets | ❌ | ✅ | ✅ |

So a "manual approval environment" with required reviewers is **not available** on a private repo
unless we pay for GitHub Enterprise or make the repo public. Neither is worth it, and a per-run
human approval would break the hands-off rule anyway (CLAUDE.md §4: no human in the loop), and it
couldn't be met reliably before the 09:28 ET order cutoff. The design below replaces "approve every
run" with **"arm once"**: Jeff's one-time actions (keys, `LIVE_ENABLED`, approval line, cap file)
are the approval; the daily runs are automatic.

### Design (Option A, recommended; needs Jeff's OK on GitHub Pro)

1. **Separate names.** Live secrets are `ALPACA_LIVE_API_KEY` / `ALPACA_LIVE_SECRET_KEY`. The paper
   names (`ALPACA_API_KEY`, `ALPACA_PAPER2_*`, `ALPACA_PAPER3_*`) are never reused for live, and the
   paper loader never reads the live names. A new `load_live_settings()` (Part F) reads only the
   live names and requires `TRADING_MODE=live`, `LIVE_TRADING_APPROVED=yes` and `LIVE_CAPITAL_CAP`.
2. **GitHub environment `live`** with the two live keys as *environment* secrets, deployment
   branches limited to `main`, and `main` protected (no force-push, no deletion, required status
   check = tests). A workflow on any other branch can't read the live keys.
3. **A separate workflow file** `.github/workflows/live-trade.yml` (template below). It is the only
   file allowed to mention `ALPACA_LIVE_`; a test fails the build if any other workflow does. **Committed 2026-12-27, inert:**
   it does nothing until `config/live.json` exists and every lock passes (Part H, switch-on checklist).
4. **Separate everything else:** state in `state/live/`, reports in `reports/live/`, branch
   `live-reports`, client-order-id prefix `L-`, its own concurrency group.
5. **Arming = four independent locks**, all required, each set by a different action:
   `LIVE_ENABLED=yes` (repo variable, Jeff), `config/live.json` on `main` (amount, account type,
   approval date; Claude commits it only after the ISSUES.md approval line exists),
   `LIVE_TRADING_APPROVED=yes` (in the workflow, read by `config.py`), and the live keys (Jeff).
   The engine refuses unless `LIVE_CAPITAL_CAP` (workflow) equals `capital_cap` in `config/live.json`.
6. **Claude never** creates, reads, rotates or stores live keys, sets `LIVE_ENABLED`, edits the
   environment, or raises the cap (CLAUDE.md §3: credentials and real money).

### Option B (free fallback, if Jeff declines Pro)

Same as A, but the live keys are repository secrets (no environment secrets on Free). Weakness: any
workflow on any branch could reference them. Mitigations: the "only `live-trade.yml` may mention
`ALPACA_LIVE_`" test; `if: github.ref == 'refs/heads/main'` on the job; only Jeff and Claude have
write access; and the real backstop, the Alpaca side: the account holds only the approved amount,
no margin, no automatic deposits, so the worst case is bounded by the cap either way.

### Rejected options

- *Public repo* (to get free required reviewers): exposes strategies, positions and reports.
- *Run live from Jeff's computer* (keys in the macOS Keychain): best key isolation, but the bot
  would stop whenever the computer is asleep at 08:50 ET. Kept as a contingency only.

### Security review 2026-11 additions (reports/security/2026-11_review.md)

- **Option B is not safe enough for real money.** On a private Free repo every workflow on every branch can
  read every repository secret, and cloud agents push to `main` and to research branches without review. With
  live keys as repository secrets, one bad push (a bug, or an agent misled by web content) could read them.
  Treat Option A (Pro + environment `live` + rulesets) as a **precondition** for go-live, not an option.
- **Even Option A trusts whatever is on the environment's allowed branch.** If that branch is `main`, every
  unreviewed push to `main` runs with the live keys the next morning. Strongest choice: point the `live`
  environment at a protected branch `live` that changes only through a pull request Jeff merges (rare: only
  when the live code changes). Weaker but hands-off: allow `main`, and rely on the Alpaca-side bound below.
- **Live keys never go on the Mac**: not in `~/alpha-bot/.env`, not in the fallback. The engines load `.env`
  wholesale, and the fallback runs the newest `main` with all `.env` values in its own process.
- **The real backstop is the account itself:** only the approved amount deposited, cash account (no margin), no
  automatic deposits. To our knowledge Alpaca trading-API keys can place orders but cannot move money out of the
  account; re-verify on the Alpaca dashboard at go-live.
- **The `live-trade.yml` template below must also:** pin every action to a commit SHA (as the paper workflows now
  do, `tests/test_security.py`); install from a hash-locked requirements file, not `pip install -e .` with open
  ranges; not use `cache: pip` or restore any data cache other workflows write (the paper jobs' caches hold
  pickles); keep `${{ }}` out of `run:` blocks.

### The `live-trade.yml` workflow (committed inert, 2026-12-27)

[`.github/workflows/live-trade.yml`](../.github/workflows/live-trade.yml) replaces the 2026-11-22 template (`docs/templates/`, removed:
one copy only). The security-review rules above apply (`tests/test_security.py`, `tests/test_live_path.py`), plus the
2026-12-27 audit's: it runs the **verified release** (`last-green` via `ops/release.py`, no `ref` input), pushes to
`live-reports` only through `scripts/push_paper_reports.sh` (rebase + retry, never `--force`), and shares the
concurrency group `live-reports` with the live monitor. Under Option B it has no `environment:`; with Pro, add
`environment: live` to its `live` job.

---

## Part D: capital cap (layered)

1. **The account balance is the real cap.** Only the approved amount is deposited; no automatic
   deposits. Withdrawals of gains are Jeff's choice.
2. **Engine cap:** `--capital-cap` = the approved amount; the engine already sizes with
   `min(account equity, cap)`, so gains above the cap stay in cash rather than compounding.
3. **Hard check (to build, Part F hook 8):** if the market value of positions exceeds
   cap × 1.10, halt and alert (something bought more than planned).
4. **No margin:** the engine uses non-marginable buying power and its own cash check. Alpaca has **no
   cash accounts** ("All accounts are set up as margin accounts", support page, 2026-11-01), so the second
   lock is the account configuration: `max_margin_multiplier = "1"` and `no_shorting = true` (set by Jeff on
   go-live day; `fractional_trading = true` too). The live engine reads `/v2/account/configurations` before
   every run and halts on any other value (replaces "halt if not a cash account" in hook 8).
   **Consequence (simulated, `reports/live_readiness/scaling_playbook.md` §2):** at multiplier 1, pre-open buys
   can't use the proceeds of sells that haven't filled, and a collared buy reserves cash at its limit price.
   Without a fix, B1 at $1M would sit 56% in cash (every all-in buy rejected). **Built (2026-11-01/02):** the
   never-borrow clip (Σ qty × limit ≤ min(buying power, cash) × 99.5%) plus the same-morning **post-open buy
   leg** (`execution/postopen.py`: after the auction the filled sells' cash buys what was clipped, as collared
   `day` limits). Cost vs the old margin-like model: ≈ 0 for B1 and R4-1 (TE vs research 26–27 and 19 bps),
   R7-1 TE +5–7 (113); the clip alone, with the next-day repair, cost B1 ≈ 13 bps/yr and TE 45 (`next_day_lag`).
5. **Raising the cap** needs a new dated ISSUES.md approval from Jeff, an edit to
   `config/live.json` on `main`, and an edit to `LIVE_CAPITAL_CAP` by Jeff. Any mismatch → refuse.
   No raise in the first 3 months of live trading. Raises follow the ladder below, one rung at a time.
6. **Lowering is Claude's call (to build with hook 8):** `config/live.json` gets `active_cap ≤ capital_cap`;
   the engine sizes with min(equity, `active_cap`). Claude may lower `active_cap` by commit without Jeff
   (risk-reducing; the surplus stays as cash); never raise it above `capital_cap`.

### Capital ladder (pre-written; full rules and evidence: `research/results/2026-11_scaling_playbook.md` §6)

| Rung | Capital | Minimum time | Candidates allowed (capacity ceiling) |
|---|---|---|---|
| R1 | $5,000 (fractional verified) / $25,000 (whole shares only) | 3 months, ≥ 63 sessions and ≥ 3 executed rebalances | whichever cleared Part B |
| R2 | $25,000 | 3 months, ≥ 3 rebalances | B1, R4-1, R7-1 (R7-1 stops here: EFO/TYD; live cap ≤ $25k until a new prereg, Part B) |
| R3 | $100,000 | 3 months, ≥ 3 rebalances | B1, R4-1 |
| R4 | $250,000 | 6 months | B1, R4-1 |
| R5 | $1,000,000 | 6 months | B1 (ceiling ≈ $10M), R4-1 (≈ $2.9M, DBC) |

Never more than 5× per step; fastest path R1 → R5 is 21 months. Capacity ceilings use "largest position ≤ 5% of
ADV and p95 trade ≤ 1% of ADV" on today's volumes: B1 ≈ $10M (BIL), R4-1 ≈ $2.9M (DBC), **R7-1 ≈ $25k** (EFO trades
≈ $195k/day with a 19/99 bps median/p90 spread and an empty opening auction; TYD ≈ $490k/day). Lifting R7-1's
ceiling needs a new pre-registration, not an execution tweak.

**Pace from INTL-R (2026-11-22, pre-set mapping, never an exam input; [results](../research/results/intl_robustness_2026-11.md)):**
R4-1 and R7-1 held up on 12 untested foreign markets → ladder as written; B1 was MIXED (shallower DD 12/12,
Sharpe vs local market only 4/12) → B1's minimum time at every rung from R2 upward is doubled (3 → 6 months, 6 → 12).

**Promote (all must hold over the rung; Claude checks, records evidence in ISSUES.md, asks Jeff):** P1 time at rung;
P2 live vs simulator TE ≤ 100 bps, cumulative gap ±0.50%, no 5-session break; P3 mean fill slippage vs the open
≤ 5 bps on legs with ≥ $100M ADV (≤ the per-symbol model on thinner legs), every fill worse than 25 bps explained;
P4 fees ≤ 2× model; P5 4 green weekly digests, no human-needed halt, every buying-power clip completed within 2
runs, one `halt` drill at the rung; P6 fresh `scripts/liquidity_probe.py`: at the *next* rung every leg's largest
position ≤ 5% ADV and p95 trade ≤ 1% ADV (thin legs whose trade exceeds 25% of the opening print must trade as a
`day` limit, not OPG); P7 `scripts/scaling_playbook.py` passes G5 at the next rung; P8 Jeff's dated approval.
P&L is not a criterion.

**Demote (automatic, Claude lowers `active_cap`):** D1 live-vs-sim TE > 150 bps over 63 sessions or cumulative gap
beyond ±1.0% → `halt` until explained, then fix (bug) or drop one rung (cost model wrong); D2 mean slippage > 2×
model two months running → drop one rung; D3 quarterly re-probe shows the current size breaks P6 → drop to the
largest rung that passes (a fund closure → that leg to cash, re-registration question); D4 position value > cap ×
1.10, reconciliation not self-healed in 2 runs, or account-config drift → `halt` (existing path); D5 two demotions
in 12 months → back to R1 with a written review. Losses are not a trigger.

## Part E: kill switch

| Setting (`ALPHA_BOT_KILL_SWITCH`) | Effect at the next run | Who uses it |
|---|---|---|
| unset | normal | default |
| `halt` | no orders; positions kept; reconciliation and reports still run | Jeff any time; Claude on a bug it can't fix within a run |
| `flatten` | sell everything at the next open (collared limit orders at a wider 5% collar, retried; see Part F hook 7), then stay flat | Jeff any time; Claude only with Jeff's agreement, or on a confirmed bug that leaves wrong positions |

The switch also works through a `KILL_SWITCH` file in the state directory. The monitor's
HALT_SAFE/DEGRADE flags pause trading on bugs automatically and resume when checks clear; they
never flatten.

**Emergency procedure (audit 2 N4, 2026-12-28).** The switch acts at the *next* live run, and a manual dispatch
defaults to `execute = false`: a dry run, which never cancels anything. Orders already resting for today (the
morning's opening-auction legs, the post-open `day` limits) stay live until a run with `execute = true` cancels them.
So, to stop **now**:

1. GitHub → Settings → Secrets and variables → Actions → Variables: `ALPHA_BOT_KILL_SWITCH` = `halt` (keep the
   holdings) or `flatten` (sell them).
2. GitHub → Actions → `live-trade` → "Run workflow" → **execute = true** (phase `auto`). That run cancels this
   fill day's own open orders (`L-` ids only; under `flatten` only the buys: the flatten's own sells go out in the
   next morning window, or sell in the Alpaca app now, step 3). It is not a practice run (the dispatchers count it).
3. Only after that run has finished: `LIVE_ENABLED` = `no` (or "Disable workflow"), if live is to stay off.
   Never before step 2: `LIVE_ENABLED = no` skips every job, the step-2 run included, so the day's resting orders
   would stay live. The order is always: kill switch → `live-trade` with execute = true → `LIVE_ENABLED = no`.
4. Or, only if GitHub can't be reached: in the Alpaca app or dashboard cancel the open orders (and "Close all
   positions" for a flatten), then revoke the API key, and tell Jeff/Claude (the next run then halts on the
   reconciliation mismatch until it is resolved, by design).

Why setting the switch does not itself start a run: a repository-variable change emits no workflow event, and the
`KILL_SWITCH` file lives on the `live-reports` branch, where a push-triggered real-money run would fail lock L3 by
design (live runs only from `refs/heads/main`, workflow `live-trade`). Widening L3 to another branch or trigger is
exactly what that lock prevents, so the extra dispatch in step 2 stays a deliberate, one-click action. Loss-based pauses don't exist by design (hands-off decision): stop rules are about
**bugs and tracking**, not P&L.

## Part F: integration hooks in `execution/live.py` (hooks 1–7 done 2026-10-31; hook 8 built inactive 2026-11-22)

Why the order policy matters (`execution/orders_policy.py`, results in
`reports/live_readiness/small_account_and_order_policy.md`): on B1's fill days, a flash crash at the
open that recovers by the close costs **−2.4% to −3.2% of equity** with market-on-open orders
(−20% flash) and −1.2% to −1.6% (−10% flash). With limit orders collared 2% around the prior close
the whole-share leg simply doesn't fill, the fractional leg fills near the collar, and the next run
retries: the loss drops to **≈ 0 (saves +2.4% to +3.8% of equity; +1.3% to +2.2% for −10%)**. Against a
real gap that persists, the collar only delays the trade a day (±0.5%). On normal days, SPY's
open is more than 2% from the prior close on 1.8% of sessions (1993–2022): under a 2% collar B1
missed a leg on 5 of 271 order days in 30 years, with no measurable cost.

**Status 2026-10-31:** hooks 1–7 are built and tested (`tests/test_execution_collar.py`); all three
paper slots run collared from the first execute session (2026-11-02): slot1 B1 2%, slot2
`b1_trend_blend` 2%, slot3 `spy_carver` 5% (`config/paper_slots.yml`; the study's pre-fixed rule
applied per strategy). This starts the G3/G6 "collared orders on paper ≥ 21 sessions" clock.
What was built differs from the plan in three small ways: (a) the collar alert counts consecutive
runs whose previous orders had an unfilled collar leg (`state["collar_misses"]`, alert at 3);
(b) an unfinished trade's turnover limit carries over to the run that completes it, because a
fully missed bootstrap would otherwise be aborted by the turnover sanity check on its retry;
(c) the 5% flatten collar applies when the slot's policy is `collar` (a market slot keeps a market
flatten, so default behavior is unchanged). Still unverified until the first execute runs: that
Alpaca paper accepts OPG *limit* orders and fractional `day` *limit* orders submitted pre-market,
and how its paper simulator fills a limit-on-open (research/topics/intraday-literature.md notes paper fills OPG like an
ordinary market order at the open). Must fix before live (hook 8 scope): a near-100% collared buy
reserves buying power at the *limit* price (≈ 101% of cash for B1 at a 2% collar); paper's 4× margin
buying power hides this, a cash account would reject the last legs.

1. ✅ `core/types.OrderRequest`: add `order_type: str = "market"` and `limit_price: float | None = None`
   (backward compatible).
2. ✅ `AlpacaBroker.submit_order`: send `LimitOrderRequest(limit_price=…)` when `order_type == "limit"`
   (TIF `opg` for whole-share legs, `day` for fractional legs; verify on paper that fractional
   `day` *limit* orders are accepted). `FakeBroker`: fill limit orders with
   `orders_policy.simulate_fill`.
3. ✅ `LiveConfig.order_policy: OrderPolicy` + CLI `--order-policy {market,collar} --collar-pct 0.02`.
4. ✅ Step 6 of `LiveEngine._run`: build each request from
   `orders_policy.to_order_spec(o.symbol, o.side, o.qty, o.time_in_force, prices[o.symbol], policy, o.leg)`
   (prices = the sizing close = the prior close); store `limit_price` in the pending intent and
   the report row.
5. ✅ An OPG limit that expires unfilled (status `canceled`/`expired`, `filled_qty == 0`) is a normal
   "not filled (collar)" outcome: mark the trade incomplete so the existing `repair` path retries
   (keep `max_repair_attempts == policy.max_retries`), and don't alert on it unless it happens on
   > 2 consecutive runs. Reconciliation must count it as a known zero-fill.
6. ✅ `shadow.simulate_equity`: price fills with `simulate_fill` under the same policy, so the shadow
   test compares like with like.
7. ✅ Kill-switch `flatten`: collared at 5% with retries (a crash shouldn't turn "flatten" into
   selling at the low; a persistent gap still sells within a session or two).
8. ✅ (built, inactive, 2026-11-22; Part H) Live mode, behind every lock in Part C: `--live` flag; `load_live_settings()`;
   a separate `AlpacaLiveBroker` (the paper `AlpacaBroker` stays paper-only); `LiveEngine` accepts a non-paper
   broker only when `--live` and all locks pass; `L-` client-id prefix; position-value hard check
   (Part D.3); halt if the account has margin enabled (account-config check, Part D.4).

## Part H: the live code path (built 2026-11-22, INACTIVE)

**What exists** (all offline-tested on `FakeLiveBroker`, `tests/test_live_path.py`, `tests/property/test_prop_live.py`):

- `python -m alpha_bot.execution.live --live --capital-cap N [--execute]` → `execution/live_mode.py`. It reads only
  the process environment (never `.env`), and the live spec comes from `config/live.json` plus its paper shadow slot
  (same strategy, params, symbols, collar). Paper-only flags (`--slot`, `--params`, `--now`, ...) are refused.
- **Locks, checked before any broker object exists** (`execution/live_locks.py`; any failure → `refused`, nothing
  else runs): L1 `LIVE_ENABLED=yes`; L2 `config/live.json` valid (`live_enabled: true`, `approved_by: "Jeff"`,
  `active_cap ≤ capital_cap`, IRA type, pinned `account_number`, growth book ≤ $25k); L2b **Jeff's dated approval
  line** in ISSUES.md → Decisions (or verbatim in `docs/history/done-*.md` after the pruner moves it), matching the
  file's date, amount, account type and strategy, with no later `**LIVE TRADING REVOKED (Jeff)**` line; L3
  `TRADING_MODE=live` + `LIVE_TRADING_APPROVED=yes` inside the `live-trade` workflow on `refs/heads/main` (never
  the Mac, never another branch: the Option B mitigation in code); L4 both `ALPACA_LIVE_*` keys; and
  `LIVE_CAPITAL_CAP` = `capital_cap` = the approved amount = `--capital-cap`. Not in a research process.
  The approval line format (one line, exact): `- <date>: **LIVE TRADING APPROVED (Jeff)**: amount $<cap>;
  account <roth_ira|traditional_ira|taxable>; strategy <name>; cash-only: yes; co-owner consent: <yes|not
  applicable>; go.`
- **Account check before the engine** (`execution/alpaca_live.config_problems`): `max_margin_multiplier` and the
  account multiplier must be 1, the account ACTIVE, trading not blocked → else `halted`, nothing sent, the next run
  re-checks. Shorting enabled / fractional trading off are notes (pre-trade validation refuses shorts; Jeff closed
  the `no_shorting` setting 2026-11-19).
- **Engine** = the paper engine (reconciliation halt + retry, data integrity, pre-trade validation, idempotent
  client ids now `L-YYYYMMDD-…`, kill switch, never-borrow clip, post-open pass) + live hooks in `LiveModeEngine`:
  sizing cap `active_cap`; every session fully checked (no reconcile-only days); cost log on; hard caps on the final
  order list (collared limits only, `L-` ids, sells ≤ held, buy reserve ≤ cash, post-trade holdings ≤ `capital_cap`
  × 1.10); a per-order gate re-reading the broker on every order path (morning, post-open, flatten).
- **Part D.3 as built:** the 1.10 bound is on **post-trade** holdings, not on the morning's marks: market gains
  above the cap are allowed to sit until the next rebalance trims them to the cap (a marks-based halt would stop a
  winning book for good); an unplanned buy is caught by reconciliation (halt).
- **Catastrophic circuit breaker** (`execution/circuit_breaker.py`, ISSUES.md Decisions 2026-11-19; live only, not
  wired to paper): on each morning run, after-close broker equity (`last_equity`) vs positions × that session's
  closes + cash; > 2% below, a one-day drop > 25% (unlevered) / > 55% (`book: growth`), or unverifiable → the
  `CIRCUIT_BREAKER` hold flag (no new orders, nothing liquidated; flatten and the overdraft cure still sell). From
  the next session each run re-checks: reconciliation passed + Yahoo's closes agree within 2% with the broker and
  with our closes (+ for a one-day-loss trip, Yahoo confirms the trip day) → flag removed, the skipped trade
  resumes; else it stays and alerts. A flag the re-check can't read never clears by itself.
- **L5, the go-live table (2026-12-27):** `check_locks` re-runs the GO_LIVE_PLAN decision table
  (`ops/golive_plan.decide`) on the committed evidence `reports/golive/plan_evidence.json` (`scripts/go_live_status.py
  --plan --write-evidence`; absent = every book pending) for the run's date, and refuses unless the table allows
  exactly the configured book and `capital_cap`. Before 2027-05-06 it says NOT_YET: nothing passes. **One named
  exception, the play-money account:** `config/live.json` carries `"play_money": {"book": "b1"|"core"|"spy",
  "max_amount": N, "approval_date": "YYYY-MM-DD"}` (N ≤ $5,000, `capital_cap` ≤ N, the book = the strategy) and
  ISSUES.md Decisions holds Jeff's matching line, format exactly: `- <date>: **PLAY MONEY ACCOUNT APPROVED (Jeff)**:
  book <b1|core|spy>; max amount $<N>; account holder consent: yes; go.` (`yes` = the account holder's written
  consent to this bot trading his account by API key, on file; final audit 2026-12-28. A revocation line refuses it
  too). Without the block, the table governs.
- **Inactive by construction:** `tests/test_live_path.py::test_repository_is_not_armed` fails if `config/live.json`
  exists or any approval line (live or play-money) appears anywhere in the repo's Markdown; the workflow exists but
  `test_live_workflow_is_inert_and_locked` checks that each job's first step refuses without the file, that the keys
  sit only in the engine step, and the release / push / concurrency rules. (Go-live day turns the first test into
  "armed exactly as approved" in the same reviewed commit that adds the file.) Paper orders are byte-identical to
  before (golden `tests/fixtures/live_mode_paper_golden.json`).

**What remains for go-live day** (after a passing verdict and G1–G9; in this order):

1. Jeff: open + fund the IRA (direct contribution, the approved amount only), create the live key, paste
   `ALPACA_LIVE_API_KEY` / `ALPACA_LIVE_SECRET_KEY` as repository secrets, set variables `LIVE_CAPITAL_CAP` and (last,
   after the rehearsal evidence line and after 09:25 ET on a trading day) `LIVE_ENABLED=yes`, write the approval line
   (or tell Claude to write his words verbatim).
2. Claude, one reviewed commit: `config/live.json` (from the read-only connection check: `account_number`), the
   `vehicles` map, and `test_repository_is_not_armed` turned into "armed exactly as approved" (the workflow is already
   on main, inert).
3. Day −7 / −1 checks of Part G. A `live-trade` dispatch with `execute=false` (a live dry run; all locks apply)
   needs `LIVE_ENABLED=yes`, which also arms the next morning: so it runs on the switch-on day after 09:25 ET, and
   the first execute run (a bootstrap) is the next morning (Part H, "Timing of the switch-on").
4. ✅ (built 2026-12-27, inactive until `config/live.json` exists) The live monitor and weekly digest reading
   `reports/live/` (`monitor/live.py`) and the Part G live-vs-simulator shadow comparison (`monitor/live_shadow.py`,
   the bar is this file's Part G + D1/D2 numbers; files `reports/monitor/live/shadow/`). Go-live day also adds its
   step to `monitor.yml` (a `live-reports` worktree; the monitor commits its flags there, so the live engine obeys
   them) and `--live-root` to the combined step. **Done 2026-12-27:** monitor.yml job `live` (no-op without
   config/live.json; pushes its flags to `live-reports` with the rebase-and-retry script; concurrency `live-reports`
   shared with the engine) and the combined step's `--live-root` (a read-only checkout of `live-reports`, only when the
   file and the branch exist). Fees (2026-12-27): each live run records the broker's `FEE` activities of the last 10
   days in `report["fees"]` (`live_mode.fee_record`, read-only; unreadable = `unknown`, never a measured 0; a paper
   account: "none charged (paper)"), and "fees > 2× model" compares them with the modeled SEC/TAF over the sessions
   whose fees are known (`live_shadow.measured_fees`). Alpaca's live `FEE` row shape is unverified from here (strict
   parse): check it on the first live statement. Known limit: the simulator has no capital cap, so cash held above
   `active_cap` is left out of the comparison.

### Switch-on checklist: a small play-money account (a second account holder, $500–$1,000, `core_portfolio`)

Nothing here is active until step 5. Real money, the amount, the account, the keys and the approval stay Jeff's
(CLAUDE.md §3). Before 2027-05-06 the go-live table (lock L5) allows nothing, so a January 2027 account runs only
through the **play-money exception**, which Jeff approves with its own line.

**By hand (Jeff, and the account holder for his own account), once:**

1. **Owner item, before anything else (Jeff).** (a) Confirm that Alpaca's terms (customer agreement, API terms)
   allow Jeff's bot to trade an account in the account holder's own name by an API key the account holder creates; if they
   don't, or it is unclear, stop here. (b) Get the account holder's **written** consent (a message or email Jeff
   keeps) to this bot trading his account, at this amount, with this stop procedure. The approval lines record
   it: the live line says `account taxable` (unless it is an IRA) and `co-owner consent: yes`, and the play-money
   line ends `account holder consent: yes; go.` (lock L5 refuses a line without it).
2. The account holder opens an Alpaca **live** account in his own name and funds it with only the agreed amount
   ($500–$1,000), no automatic deposits. The account must **start EMPTY: cash only**, no shares transferred in or
   bought by hand. The first live run refuses to trade while it holds anything (audit 2 N1). **`keep_positions` is
   not to be used for this play-money account**: `config/live.json` carries no `keep_positions` (it exists for an
   account that must keep shares it already holds; the first run refuses an entry the account doesn't hold in
   exactly that quantity). In its settings: margin multiplier 1 (`max_margin_multiplier = "1"`), shorting off,
   fractional trading on.
3. **The key, and who handles it.** The account holder creates the **live trading API key** in his own account
   (only he can). He gives it to Jeff directly, and **Jeff** pastes it into GitHub → Settings → Secrets and
   variables → Actions as `ALPACA_LIVE_API_KEY` / `ALPACA_LIVE_SECRET_KEY` (only a repository admin can). Nobody
   else sees or handles it: not Claude, not a chat, not a file. Rotating or revoking it later is the holder's
   call, but he tells Jeff first (a revoked key stops every run).
4. Tell Claude in plain words: the amount, the account type, the book (`core`), the consent from item 1, and the
   go. Claude writes Jeff's two lines verbatim into ISSUES.md → Decisions (the live approval line, Part H format,
   and the play-money line), and `config/live.json` with `capital_cap` = `active_cap` = the amount, the account
   number from the read-only check, `strategy: core_portfolio`, `paper_slot: slot8`, the `play_money` block (book
   `core`, `max_amount` = the amount, the same date) and no `keep_positions`.
5. **Switch-on**, only after the rehearsal evidence line below exists: set `LIVE_CAPITAL_CAP` = the amount, then
   (last) `LIVE_ENABLED` = `yes`, **on a trading day after 09:25 ET** (see the timing below).

**What the account holder must not do** once the bot runs (each one either halts the bot or fights it):

- no manual trades and no orders of his own in that account (buy, sell, cancel, "close all"), except in an
  emergency (below): the next run halts on the reconciliation mismatch until it is resolved;
- no deposits or withdrawals while orders are open (in practice: tell Jeff first, and Claude picks the moment;
  the circuit breaker nets cash flows out, but an unexplained one halts);
- no margin, options, shorting or crypto, and no change to the margin / shorting / fractional settings (the
  account check halts every run);
- don't revoke, rotate or regenerate the API key without telling Jeff first;
- close positions himself **only in an emergency** (Jeff and Claude unreachable, or GitHub down), then tell Jeff.

**The gate before step 5: the rehearsal** (on the Mac, paper key, no real money; Claude runs it):

    PYTHONPATH=src .venv/bin/python -m alpha_bot.execution.live_rehearsal --paper-slot slot8 --cap <amount>

It builds a scratch copy of the armed state outside the repository, runs every lock (incl. L5 via the play-money
block), the live engine in dry run on a fresh $<amount> cash-only account (slot8's paper key for clock, calendar,
assets and prices; nothing can be sent), the live monitor and its shadow test, and writes `rehearsal.json`. Exit 0 =
locks ok, engine ok/noop, monitor ran. Any failure = no step 5. **Required evidence**, written by Claude into
ISSUES.md → Decisions before step 5, one line, exactly:

    - <YYYY-MM-DD>: **LIVE REHEARSAL**: exit 0; slot8; cap $<amount>; last-green <40-hex sha>; rehearsal.json read.

The date is the rehearsal's own day and the sha is `git rev-parse last-green` at that moment. If `last-green` moves
before step 5, re-run the rehearsal and write a new line: the switch-on runs the code the rehearsal ran.

**Also before step 5: exercise the live cash policy against a real broker** (final audit M4, 2026-12-28; not built,
needs a paper key, so Jeff's). The live engine's post-open leftover-cash top-up (`INVEST_LEFTOVER`, `…-bq` orders,
the 1% target vs ~2.46% morning buffer) has run only on `FakeBroker` and in dry runs: paper slots don't use it and the
rehearsal can't send. The safest real exercise is an **execute-mode rehearsal on a dedicated paper account**: the
account holder's own Alpaca login comes with paper accounts; one is reset to the play amount ($500–$1,000, cash
only), its paper key is stored like the others, and `LiveModeEngine` runs against it with `execute=True` for at
least 3 sessions (the bootstrap morning, its post-open pass + top-up, and a re-run), every order pinned to that
paper account number. Effect on every existing slot's record: none. Rejected: turning the live cash policy on for a
running paper slot (slot2 is the SB-3 flagship, whose own fills are its G3 evidence, and its 5% collar would mean a
~5.7% morning buffer; slots 3 and 6 trade whole shares at the auction, not the live fractional path, and the paper
shadow simulator doesn't model the top-up, so their tracking checks would alert on a running slot); the exam slots
1, 5, 8 and 9 are never touched. Pass = every `-bq` leg accepted and filled or expired cleanly, reconciliation
clean the next morning, cash after the top-up within 1.0-1.5% of equity.

**Timing of the switch-on (the first trade is the next morning):**

- Every `live-trade` run, a dry run too, needs `LIVE_ENABLED = yes` (lock L1), and once it is set the dispatchers
  add a live dispatch to every morning and post-open phase. So the day −1 dry run happens on the switch-on day,
  **after 09:25 ET**, when that day's morning window (06:00–09:25 ET) is closed: the dry run plans for the next
  session and nothing can trade until the next morning. Set before 09:25 on a trading day, the same morning's
  dispatch would trade at once.
- The **first execute run is a bootstrap**: no live trade exists yet, so it enters the current target in the first
  morning window after `LIVE_ENABLED = yes`, whatever slot8's rebalance calendar (it does **not** wait for the
  next slot8 rebalance day).

**Automatic after step 5, in order:**

1. The dispatchers (cloud routine + Mac fallback, `ops/fallback.py`) see config/live.json and add a `live-trade.yml`
   dispatch to each morning and post-open phase; the backup crons are 12:55 and 14:50 UTC.
2. Switch-on day, after 09:25 ET: Claude dispatches `live-trade` with execute=false (a live dry run on the real
   account, every lock applies) and compares its plan with slot8's for the next session (Part G G7).
3. Next trading morning (day 0): the bootstrap enters the target with collared `L-` orders (whole shares
   pre-open); the post-open pass buys the fractional remainders, then the top-up invests the leftover cash.
4. Every evening the monitor's `live` job checks the account and writes its health, alerts and any hold flag to
   `live-reports`; the next morning's run obeys a flag. The combined health and the Friday digest get a live section.
5. To stop, always in this order (Part E, "Emergency procedure"): `ALPHA_BOT_KILL_SWITCH` = `halt` (keep) or
   `flatten` (sell) → dispatch `live-trade` with **execute = true** (cancels today's resting orders; under `flatten`
   it sells) → only then, to keep live off, `LIVE_ENABLED` = `no` (it skips every job, the cancelling run too).

**Small-account check for core at this size** (GO_LIVE_PLAN row T4g, 2026-12-27)

Two checks, both at the first amount, both must pass (`golive_plan.start_check`):

- **GO_LIVE G5** (DEV 2016–2022, collared orders, liquidity costs, 2027 fees): drag vs research ≤ 25 bps/yr and TE
  ≤ 30 bps (bar unchanged). Re-run 2026-12-28 with the LIVE engine's trade day and settings (`scripts/scaling_playbook.py
  --g5-live`: `small_account_fidelity.live_steps` = `live_mode.live_rebalance_config` / `live_postopen_config`,
  imported, never restated; tests/test_scaling_g5_live.py pins them to `LiveModeEngine`): minimum trade 0.5% of the
  capital, ~2.46% morning buffer, whole shares pre-open, the post-open pass and the top-up to the 1% target. R4-1
  `core_portfolio`, fractional legs: $500 drag +24.7 / TE 17.6 (PASS, drag at the limit: per-order fee rounding is
  13.7 bps/yr of it), $750 +20.3 / 17.5 (PASS), $1,000 +18.0 / 17.5 (PASS); idle cash ~1.4%. Whole shares only: FAIL
  at all three (TE 244–461). The earlier rows (paper settings: 1% buffer, $25 minimum trade) read $500 FAIL (TE 57.4),
  $750 FAIL (+28.1 / 34.4), $1,000 PASS (TE 29.8). Rows in `reports/live_readiness/scaling_results.json`.
- **Fidelity on the book's own paper record** (`scripts/small_account_fidelity.py`, slot8 2026-11-02 → 12-24, 12
  trading sessions; bar pre-set in `backtest/small_account_fidelity.py`, unchanged). Re-run 2026-12-28 after audit 2
  N3: the check now takes the live engine's own settings (`live_mode.live_rebalance_config`; it had restated a 1%
  cash buffer while the engine sizes pre-open with the collar-covering ~2.46%, so the PASS published earlier that day
  was wrong: with the real buffer entry cash was 2.5% > 2.0%, FAIL at all three) and models the engine's two steps
  (morning whole shares, then the post-open pass and its new leftover-cash top-up to the 1% target buffer).
  Fractional: entry max error 0.08 pp, cash 1.1%, no leg dropped; vs a $1M account mean / max 0.26 / 0.66 pp at
  $500, 0.24 / 0.59 at $750, 0.26 / 0.66 at $1,000: **PASS at all three** (bar 1.5 / 3.0). Whole shares can't buy
  SPY ($734 a share): FAIL. Without the top-up (the engine before N3) the same run fails at all three on entry cash.

T4g combines this with G5 (`golive_plan.start_check`): with the live settings both pass at $500, $750 and $1,000
(fractional legs, which paper shows Alpaca accepts), so core passes T4g at all three; at $500 G5's drag (+24.7) sits
at its 25 bps limit. A play-money account (live_locks L5 exception) is outside the table,
but these checks still say what core would do at that size.

## Part G: the first 30 days (rung R1 of the Part D ladder)

| When | What | Stop rule |
|---|---|---|
| Day −14 | Hook 8 merged with the **buying-power clip** (Part D.4) and the account-config check; its drills pass on `FakeBroker` with a no-borrow buying-power model. | not merged → no go-live |
| Day −7 | Read-only live connection check (account, positions, clock, **`/v2/account/configurations`**: `max_margin_multiplier = "1"`, `no_shorting = true`, `fractional_trading = true`). `scripts/liquidity_probe.py` re-run; every leg of the chosen strategy is `fractionable` and passes P6 at the R1 amount. No orders. | any error or config mismatch → fix before go-live |
| Day −1 | The switch-on day: `LIVE_ENABLED=yes` after 09:25 ET (the morning window 06:00–09:25 ET is closed), then the live **dry run**: full plan on the live account for the next session, compared with the paper slot's plan for the same day; check that no planned buy reserves more than the buying power at its limit price. | plans differ beyond rounding → `halt` before the next morning |
| Day 0 | The next trading morning: the first executed run is a **bootstrap** (no live trade exists yet), entering the current target in the first morning window after `LIVE_ENABLED=yes` with collared orders, whatever the strategy's rebalance calendar (it does not wait for a rebalance day). Whole shares pre-open, then the post-open pass buys the fractional remainders and the top-up invests the leftover cash. | — |
| Days 1–30 | Paper slot keeps running the same strategy. Daily: live vs simulator (`small_account` model in the live account mode: no-borrow + clip, collar, 2027 TAF; the engine's own shadow simulator replays the live decisions with the live trade day since 2026-12-28, `shadow.simulate_equity(live=True)`: whole shares at the open, post-open fractions, the leftover-cash top-up to the 1% target, so the comparison carries no cash-policy gap) vs paper (fills, fees, positions, equity, buying-power clips). The monitor runs for live too; its weekly digest gets a live section. | reconciliation halt not self-healed within 2 runs → `halt`, Claude fixes; live-vs-sim cumulative gap beyond ±0.50% or a fill worse than 25 bps → investigate before the next rebalance; fees > 2× model → investigate; a clipped buy not completed within 2 runs → bug; Part D demotion rules D1–D5 apply from day 1 |
| Day 30 | Written review in ISSUES.md: tracking, slippage per leg vs the per-symbol model, fees, clips and repairs, every alert and its fix; ladder criteria P2–P5 so far. | — |
| Month 3 | First promotion review (P1–P8, Part D ladder). Claude proposes R2 only if every criterion passes; Jeff decides. | any P fails → stay at R1 for another 3 months |

### Vehicle switch at go-live (signal → traded symbol map; built 2026-11-01)

The live account trades cheaper funds than the paper slots, with the same signals
(`research/results/execution_vehicles_2026-11.md`): **SPY → IVV, EFA → IEFA, GLD → GLDM, BIL → SGOV**, and
DBC → PDBC only if the account is taxable. IEF, TLT and the leveraged funds keep their symbols. The engine side is
built: an optional per-slot `vehicles:` map in `config/paper_slots.yml` (`execution/vehicles.py`, wired in
`execution/live.py`; tests in `tests/test_vehicles.py`).

- **What stays on the research symbol:** the bars the strategy sees and its target weights.
- **What uses the traded fund, at its own prices:** orders, positions, reconciliation, the price-sanity check, the
  sizing price and the collar (the vehicle's own prior close), the decision log and so the shadow simulator, and
  the reports. Bad data on a signal symbol also freezes its vehicle.
- **Checked every run:** both symbols of a pair must be `tradable` and `fractionable` on Alpaca. If not, that leg
  trades the signal symbol and an engine alert (LOG) is raised. If the vehicle is already held, the pair is kept,
  so a broker flag glitch never forces a sell-and-rebuy.
- **Paper keeps no map**, so the forward record stays continuous (a test enforces it). With no map, the engine's
  orders, reports and state are byte-identical to before (golden test against the pre-map code).
- **Transitions:**
  - The live account starts in cash, so day 0 simply buys the vehicles.
  - A map added while the account holds the old symbol, a map removed, or both symbols held are each traded as
    **one rotation**: reason `vehicle_transition` if nothing else trades, sells first, and the rotation's own
    turnover added to the turnover limit.
  - The engine's never-borrow budgeting applies unchanged to the traded funds. Buys are reserved at each fund's
    own limit price, within the smaller of buying power and the cash on hand before the auction, at any margin
    multiplier. Unfilled sell proceeds count for nothing. The repair run buys the rest after the sells fill.

Go-live steps:
1. **Day −7:** re-measure spreads and auction depth for the vehicles (`scripts/execution_vehicle_study.py`, with
   the liquidity probe) and confirm every vehicle is `fractionable`.
2. **Day −1 (G7):** run the live dry run with `--vehicles-preview` (or, before the map is in the file,
   `--vehicles '{"SPY":"IVV","BIL":"SGOV"}'`, dry-run only). It prints each signal → traded pair, both prior
   closes, and the mapped orders. The plan must match the paper slot's plan for the same day, apart from the
   symbol swap and price-level rounding.
3. **Day 0:** the live slot's `vehicles:` entry lands in the same reviewed commit as its keys and cap. Paper slots
   stay unmapped.
4. **G3 and the first 30 days:** compare live with its own simulator (same map), and live with paper allowing the
   pre-registered vehicle gap (≤ 15 bps/yr on the S&P leg). A larger gap is investigated like any tracking break.

### Recommended first size (from the small-account and scaling simulations)

Sources: `reports/live_readiness/small_account_and_order_policy.md` (2026-10-31) and
`reports/live_readiness/scaling_playbook.md` / `research/results/2026-11_scaling_playbook.md` (2026-11-01: $2k → $1M,
liquidity-aware costs from a read-only Alpaca probe, collared orders, 2027 FINRA TAF, no-borrow account mode).

- **Fees are negligible at every size:** B1 0.29–1.2 bps/yr ($2.56 over 7 years at $2k, $311 at $1M); R4-1
  0.4–3.9; R7-1 1.0–7.2. The FINRA TAF pause (2026-10-01 → 12-31) doesn't change this.
- **With fractional legs, size doesn't matter for B1 or R4-1** (re-run 2026-11-02 with the never-borrow engine
  and its post-open buy leg): B1 drag vs research ≈ −2 ± 2 bps/yr (collar noise), TE 25–27 bps from $2k to $1M;
  R4-1 +5–7 bps/yr, TE 19–20 from $10k (at $2k/$5k it skips trades under the $25 minimum). Market impact is
  < 1 bp/yr for both even at $1M.
- **Whole shares only:** G5 (drag ≤ 25, TE ≤ 30) first passes at **$25k** (B1 TE 30, R4-1 23); at $10k TE is
  34–38 with 1.6–1.9% idle cash (collared orders).
- **No-borrow account (Part D.4):** with the post-open buy leg the never-borrow rule costs ≈ 0 (B1 TE 26–27 at
  $10k–$1M, = the old margin-like model); without it (clipped buys wait a session) B1 paid ≈ 13 bps/yr and TE
  ≈ 45 bps, outside G5. G5 is judged by the Part B owner with the account mode that will be used.
- **R7-1 (leveraged ETFs)** costs +27 bps/yr in spreads at $2k, +55 at $100k, +124 at $1M (EFO, TYD), and its
  5% collar on 3× funds gives TE ≈ 113 bps vs research. Ceiling ≈ $25k (Part D ladder).
- **Recommendation: $5,000**, if the first paper runs confirm Alpaca accepts the fractional `day` leg (ISSUES.md
  → Backlog → "Collared orders: verify on paper"). If they don't (whole shares only), **$25,000 or, better, wait for a fix**: $10,000
  no longer passes G5 with collared orders. Below $5,000 works for B1 alone but leaves no room for a challenger
  and a drawdown could take equity under Alpaca's $2,000 limited-margin line. Larger first amounts don't improve
  tracking; the ladder, not the first deposit, is how the account grows.

## Limitations of this evidence

- The scaling study applies today's (Aug–Oct 2026) volumes and spreads to 2016–2022 trades, with a √-law impact
  rule of thumb (± 2×); spreads come from 5 sessions × 3 one-minute windows. The no-borrow buying-power behavior
  (pending sells not counted) is modeled from Alpaca's docs and forum, grade C until tested on paper.

- The small-account simulation uses total-return-adjusted prices: dividends are reinvested
  implicitly rather than arriving as cash, and early-year prices are lower than the actual prices
  then, which slightly understates whole-share granularity. No partial fills, no market impact
  (≈ 0 at these sizes), no interest on idle cash, no taxes.
- The order-policy study assumes the opening auction prints at the daily open and that a `day`
  limit fills at its limit if the day's range reaches it (optimistic under thin liquidity). Real
  flash crashes can trade through limits during halts; the collar bounds the price, not the timing.
- Normal-day "cost" of the collar comes from a handful of gap days (5 for B1 over 30 years at 2%),
  so its sign is noise: read it as "no measurable cost", not as a benefit.
- Fractional *limit* orders and pre-market fractional `day` orders at Alpaca are unverified until
  the first paper runs.
- The 2% collar was chosen for B1 (slot1). Under it, R3-1 `spy_carver` missed a leg on 6.9%
  of its DEV order days: re-check the collar for any challenger before it goes live.
