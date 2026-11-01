# Going live: checklist and runbook

> **Status (2026-10-31): NOT live, and not close.** Everything runs on Alpaca *paper* accounts.
> No live key exists, no live workflow exists, and the code refuses non-paper brokers
> (`AlpacaBroker`, `LiveEngine`). This document says what has to be true before that changes,
> who decides what, and how the first month would run. Going live needs **Jeff and Claude to
> agree** (ISSUES.md → Decisions, CLAUDE.md §3–4).

Part A is for Jeff, in plain English. Part B is the exact gates Claude checks. Parts C–G are the
design: key isolation, capital cap, kill switch, first 30 days, and the code still to build.

---

## Part A: for Jeff (plain English)

**What "going live" means.** The bot would trade a small amount of your real money in a separate
Alpaca *live* account, using the same strategy and the same code that has been running on paper.
Nothing about how decisions are made changes; only the account does.

**What you decide (nobody else can):**

1. **The amount.** Pick an amount you'd be fine losing entirely. The bot runs unattended and a
   strategy can lose money for years, even when it works as designed (B1 fell 43% in the 2000–02
   rehearsal). Claude's recommendation for the first test is **$5,000** (why: Part G). Anything
   from $5,000 to $25,000 behaves the same way in the simulations; below $5,000 the bot works for
   B1 alone but tracks its own model less cleanly.
2. **The account type: taxable or IRA.**
   - *Taxable:* gains are taxed each year. B1 trades several times a year, so most gains would be
     short-term (taxed like salary). Losses can offset other gains. Simple to add or withdraw money.
   - *IRA (Traditional or Roth):* no tax on trades inside the account, which suits a strategy that
     trades. But deposits are capped by annual IRA limits, withdrawals have rules, and losses inside
     an IRA can't be deducted. A repurchase inside an IRA can also permanently cancel a loss you took
     in a taxable account (wash-sale rule).
   - If you're unsure, ask your tax preparer. Claude's default would be an IRA if you have room in
     it, because trading-heavy strategies lose the least to taxes there. The choice also decides
     whether a tax-loss-harvesting module is worth building (only for taxable).
3. **Whose money it is.** If the money is shared (a spouse or anyone else), get their agreement
   first. The approval note in ISSUES.md records that you did.
4. **Cash only, no margin.** The plan is a cash account (no borrowing) for the first test. The code
   never borrows anyway; asking Alpaca for a no-margin/cash account is a second lock.
5. **A small spending decision (optional, recommended): GitHub Pro, about $4/month.** It lets the
   live keys be stored so that only the official `main` branch can use them (Part C). Without it
   there's a free fallback that is safe but weaker.

**What you do on go-live day (about 20 minutes, once):**

1. Open the Alpaca live account (type from point 2), fund it with **only** the agreed amount, and
   don't set up automatic deposits.
2. Create the live API key in Alpaca and paste it into GitHub yourself (Part C has the exact
   names). Claude never sees or handles live keys.
3. Write (or tell Claude to write) the approval line in ISSUES.md with the date, the amount, the
   account type, and "co-owner consent: yes/not applicable".
4. Turn the live switch on in GitHub: Settings → Secrets and variables → Actions → Variables →
   `LIVE_ENABLED` = `yes`.

**How to stop it, any time, for any reason (no permission needed from anyone):**

- **Pause trading, keep what it holds:** GitHub → Settings → Secrets and variables → Actions →
  Variables → set `ALPHA_BOT_KILL_SWITCH` to `halt`. Delete the variable to resume.
- **Sell everything at the next market open:** same place, set it to `flatten`.
- **Turn live off completely:** set `LIVE_ENABLED` to `no` (or delete it), or GitHub → Actions →
  `live-trade` → "Disable workflow".
- **Emergency, from your phone:** in the Alpaca app or dashboard, "Close all positions", then
  revoke the API key. The bot can't trade without the key.

**What you won't be asked to do:** watch it, approve trades, or react to losses. Claude monitors
everything automatically and fixes bugs; you only hear about real-money decisions (more money,
or stopping for good).

---

## Part B: go-live gates (Claude checks every one; all must pass)

Each gate names its evidence. Claude records the evidence (links to reports, numbers) in ISSUES.md
in one "Go-live evidence" entry before proposing go-live. Any gate that fails means no proposal.

| # | Gate | Pass criterion | Evidence |
|---|---|---|---|
| G1 | **Holdout pass** | The strategy to go live passed its pre-registered holdout rule in its single look (B1: Sharpe ≥ SPY's and smaller max drawdown at 10 bps, 2023-01-01 → look date). A challenger needs its own pre-registered look. | `research/holdout_log.csv` row + research/topics/results-audit-holdouts.md entry |
| G1 | **Holdout pass OR pre-registered forward exam pass** (`research/prereg/forward_exam_2026-11.md`) | Either the strategy passed its pre-registered holdout rule in its single look (B1's rule was Sharpe ≥ SPY's and smaller max drawdown at 10 bps, 2023-01-01 → look date), **or** it passed the pre-registered forward exam: a single-shot verdict at session 126 of its own paper slot on implementation fidelity, behavior bands, crash cushion and no shortfall vs its own simulation; beating SPY is reported, not required. A challenger needs its own pre-registration and its own forward clock. | `research/holdout_log.csv` row + RESEARCH.md entry, or the exam verdict in RESEARCH.md + `reports/forward_exam/` |
| G2 | **Reliability suite** | `pytest -q` and `ruff check .` green on `main`, including the execution failure drills (`tests/test_execution.py`: API errors mid-run, landed timeouts, partial fills, rejections, missing data, kill switch) **and** the order-policy and small-account tests. The live code path (Part F) has its own drills on `FakeBroker` with `paper=False`, including "live key missing", "cap mismatch", "LIVE_ENABLED unset". | CI run on the go-live commit |
| G3 | **Paper shadow test ≥ 3 months** | ≥ 63 sessions and ≥ 3 executed rebalances on the champion paper slot, with the collared order policy on for the last ≥ 21 sessions. Paper vs simulator (`execution/shadow.py`, same order policy, dividends added back): annualized tracking error **≤ 100 bps**, cumulative gap **within ±0.50%**, no 5-session break. Implementation shortfall: notional-weighted mean fill slippage vs the official open **≤ 5 bps** (the backtest assumption); every single fill worse than 25 bps explained in writing. | `reports/paper/*.json`, `health.json`, `reports/weekly/` |
| G4 | **Monitor green ≥ 4 weeks** | `health.json` green for the last 4 consecutive weekly digests: no open HALT_SAFE or DEGRADE alert, no reconciliation halt that needed a human, every LOG alert of the period resolved with a cause. | `reports/weekly/*.md`, `alerts/resolved/` |
| G5 | **Small-account simulation acceptable at the chosen amount** | At the approved capital and the order style that will actually be used (fractional legs only if G3 shows Alpaca accepted them; otherwise `opg_whole`): drag vs the research backtest **≤ 25 bps/yr** and tracking error vs research **≤ 30 bps** over DEV (`backtest/small_account.py`). | `reports/live_readiness/small_account_and_order_policy.md` (re-run if the strategy or engine defaults changed) |
| G6 | **Protective orders live in the engine** | Collared limit orders (default 2%) wired into the engine (Part F hooks 1–6), tested, and used on paper for ≥ 21 sessions without an unexplained missed fill. | tests + paper reports |
| G7 | **Key isolation and caps verified** | Part C set up by Jeff; a **read-only** live connection check (account + positions, no orders) succeeded; a dry run on the live account produced the same plan as the paper slot for the same day; capital cap from `config/live.json` matches the ISSUES.md approval. | dry-run report under `reports/live/` |
| G8 | **Fresh facts** | research/topics/broker-alpaca-live.md entries on Alpaca order types, fees, paper limits and GitHub environments are inside their re-verify dates (re-verify if not). | its header and RESEARCH.md → Index dates |
| G9 | **Jeff's approval** | ISSUES.md → Decisions has a dated line: amount, account type (taxable / IRA type), cash-only, co-owner consent, and Jeff's explicit "go". `LIVE_TRADING_APPROVED=yes` is set only after that line exists. | ISSUES.md |

> **G1 amendment (2026-11-01).** Both holdout looks failed: B1 at look #1 and R4-1 `core_portfolio` at look #2
> (`research/holdout_log.csv`). CLAUDE.md §6 and ISSUES.md → Decisions forbid further looks for that
> vol-target/trend family, which includes R7-1. As written, G1 could never pass again. The forward exam was
> registered before any forward data existed (first fills 2026-11-02), and its thresholds come only from
> 1993–2022 history. It tests what a short sample can test (the code and the model behave as designed), not
> an edge vs SPY. G2–G9 are unchanged, and real money still needs Jeff's dated approval (G9).

Not a gate, by design: recent P&L. The holdout and paper period test *the code and the model*,
not luck. A losing paper quarter doesn't block go-live if G1–G9 pass; a winning one doesn't
replace any of them.

---

## Part C: live-key isolation

### What GitHub offers on this repo (researched 2026-10-31, research/topics/broker-alpaca-live.md → Live readiness)

The repo is **private** on a personal **GitHub Free** account. From GitHub's docs on deployment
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
   file allowed to mention `ALPACA_LIVE_`; a test fails the build if any other workflow does. It is
   **not committed until G1–G9 pass.**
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

### `live-trade.yml` template (do not commit before go-live)

```yaml
name: live-trade
on:
  schedule:
    - cron: "55 12 * * 1-5"      # 5 min after paper; script no-ops outside [06:00, 09:25) ET
    - cron: "55 13 * * 1-5"
  workflow_dispatch: {}
permissions: { contents: write }
concurrency: { group: live-trade, cancel-in-progress: false }
jobs:
  live:
    if: github.ref == 'refs/heads/main' && vars.LIVE_ENABLED == 'yes'
    runs-on: ubuntu-latest
    environment: live                     # Option A: env secrets + main-only deployment branch
    timeout-minutes: 15
    env:
      TRADING_MODE: live
      LIVE_TRADING_APPROVED: "yes"
      ALPACA_LIVE_API_KEY: ${{ secrets.ALPACA_LIVE_API_KEY }}
      ALPACA_LIVE_SECRET_KEY: ${{ secrets.ALPACA_LIVE_SECRET_KEY }}
      LIVE_CAPITAL_CAP: ${{ vars.LIVE_CAPITAL_CAP }}
      ALPHA_BOT_KILL_SWITCH: ${{ vars.ALPHA_BOT_KILL_SWITCH }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -e .
      # ...check out live-reports into $OUT as paper-trade.yml does...
      - run: >
          python -m alpha_bot.execution.live --live --strategy "$(jq -r .strategy config/live.json)"
          --capital-cap "$LIVE_CAPITAL_CAP" --order-policy collar --execute
          --state-dir "$OUT/state/live" --report-dir "$OUT/reports/live"
      # ...commit state/reports to live-reports...
```

---

## Part D: capital cap (layered)

1. **The account balance is the real cap.** Only the approved amount is deposited; no automatic
   deposits. Withdrawals of gains are Jeff's choice.
2. **Engine cap:** `--capital-cap` = the approved amount; the engine already sizes with
   `min(account equity, cap)`, so gains above the cap stay in cash rather than compounding.
3. **Hard check (to build, Part F hook 8):** if the market value of positions exceeds
   cap × 1.10, halt and alert (something bought more than planned).
4. **No margin:** the engine uses non-marginable buying power and its own cash check; the account
   is opened as cash/no-margin as a second lock.
5. **Raising the cap** needs a new dated ISSUES.md approval from Jeff, an edit to
   `config/live.json` on `main`, and an edit to `LIVE_CAPITAL_CAP` by Jeff. Any mismatch → refuse.
   No raise in the first 3 months of live trading.

## Part E: kill switch

| Setting (`ALPHA_BOT_KILL_SWITCH`) | Effect at the next run | Who uses it |
|---|---|---|
| unset | normal | default |
| `halt` | no orders; positions kept; reconciliation and reports still run | Jeff any time; Claude on a bug it can't fix within a run |
| `flatten` | sell everything at the next open (collared limit orders at a wider 5% collar, retried; see Part F hook 7), then stay flat | Jeff any time; Claude only with Jeff's agreement, or on a confirmed bug that leaves wrong positions |

The switch also works through a `KILL_SWITCH` file in the state directory. The monitor's
HALT_SAFE/DEGRADE flags pause trading on bugs automatically and resume when checks clear; they
never flatten. Loss-based pauses don't exist by design (hands-off decision): stop rules are about
**bugs and tracking**, not P&L.

## Part F: integration hooks in `execution/live.py` (hooks 1–7 done 2026-10-31; hook 8 not built)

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
8. Live mode, behind every lock in Part C: `--live` flag; `load_live_settings()`; a separate
   `AlpacaLiveBroker` (the paper `AlpacaBroker` stays paper-only); `LiveEngine` accepts a non-paper
   broker only when `--live` and all locks pass; `L-` client-id prefix; position-value hard check
   (Part D.3); halt if the account isn't a cash account or has margin enabled.

## Part G: the first 30 days

| When | What | Stop rule |
|---|---|---|
| Day −7 | Read-only live connection check (account, positions, clock). No orders. | any error → fix before go-live |
| Day −1 | Live **dry run**: full plan on the live account, compared with the paper slot's plan for the same day. | plans differ beyond rounding → bug |
| Day 0 | First executed run on the next B1 rebalance day (not a forced bootstrap on a random day: bootstrap enters the current target at the next open with collared orders). | — |
| Days 1–30 | Paper champion keeps running the same strategy. Daily: live vs simulator vs paper (fills, fees, positions, equity). The monitor runs for live too; its weekly digest gets a live section. | reconciliation halt not self-healed within 2 runs → `halt`, Claude fixes; live-vs-sim cumulative gap beyond ±0.50% or a fill worse than 25 bps → investigate before the next rebalance; fees > 2× model → investigate |
| Day 30 | Written review in ISSUES.md: tracking, slippage, fees, every alert and its fix. | — |
| Month 3 | Earliest point to discuss a larger amount, only with Jeff's new approval. | — |

### Recommended first size (from the small-account simulation)

Source: `reports/live_readiness/small_account_and_order_policy.md` (DEV 2016–2022, engine defaults,
5 bps slippage, SEC + FINRA TAF fees rounded up per order).

- **Fees are negligible at every size:** 0.35–1.2 bps/yr for B1 ($2.56–$9.43 over 7 years),
  up to 3.3 bps/yr for the 6-ETF blend at $2k.
- **The real-account drag vs the research backtest is ~15 bps/yr for B1 at every size**, and size
  doesn't change it. About half is the engine's 1% cash buffer (idle cash), the rest is sizing at
  the prior close and filling at the open. Tracking error vs research ≈ 19 bps for B1 at any size.
- **Size matters only for whole shares and the $25 minimum trade.** With fractional legs, B1
  tracks the same at $2k as at $25k. The blend (6 ETFs) skips 217 small trades at $2k vs 70 at $5k
  and 1 at $10k. Whole-shares-only at $2k: tracking error ≈ 100 bps and 5.6% idle cash; at $10k
  ≈ 27 bps.
- **Recommendation: $5,000**, if the first paper runs confirm Alpaca accepts the fractional `day`
  leg (ISSUES.md → first execute run check); **$10,000** if they don't (whole shares only). Below
  $5,000 is acceptable for B1 alone with fractional shares, but leaves no room to run a challenger
  later in the same account. Nothing in the simulation argues for more than $10,000 for a first
  test: larger amounts don't improve tracking.

## Limitations of this evidence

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
- The 2% collar was chosen for B1 (the champion). Under it, R3-1 `spy_carver` missed a leg on 6.9%
  of its DEV order days: re-check the collar for any challenger before it goes live.
