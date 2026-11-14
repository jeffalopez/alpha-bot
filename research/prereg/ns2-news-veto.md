# Pre-registration: NS-2 `ns2-news-veto`, 8-K-dated bad-news veto on A1 `quality_core` (EXPLORATION track)

Copy of `research/prereg/TEMPLATE.md`, filled in and **committed alone before the first run** (no code written, no
8-K table built, no return of any kind computed for this idea). Nothing below may change after a result is seen.
Amendments are allowed only before any result, must be dated, and may only make the bars stricter. Hand-run script like
CL-1 / EAP-1 (`scripts/explore_news_veto.py`), not the YAML runner: the runner cannot feed an acceptance-time event table
to a top-500 strategy. No front-matter block for that reason.

Registered: 2026-11-14, before any results (venue `mac_sandbox`, research agent). Results seen so far for this idea:
**none**. No shock count, 8-K count, CAR or overlay return has been computed. Seen for the parent: A1 `quality_core`'s DEV
results (CL-1 parent rerun: Sharpe in excess of T-bills 0.547, CAGR 11.44%, SPY 0.617 on the same days), so DEV is not
fresh for A1 itself, only for this veto. Seen for related ideas (all FAIL / not promising, all on the same top-500
universe and DEV window, `research/topics/results-exploration-edgar.md`, `research/results/`):
- **E-VETO** (60-day red-flag 8-K veto on A1): Sharpe −0.018 vs A1; pooled red-flag CAR60 +0.9% (no drift).
- **E-PEAD8K** (drift after 8-K Item 2.02, timed to acceptance): not promising (large-cap PEAD gone).
- **E-FRI8K** (bad-news 8-Ks dumped Friday night / holiday eve): no extra drift vs weekday releases.
- **EAP-1** (earnings-announcement premium on predicted 8-K 2.02 dates): FAIL on every bar.
- **CL-1** (SEC comment-letter 50-session exit on EW and A1): FAIL on every bar; overlay lowered both parents.
The prior is therefore **weak**: every 8-K-keyed signal on large caps so far was priced within 1–5 days. What is new
here is the *conditioning on a large price move on the filing day* (news + shock), which is the case the literature says
drifts (Chan 2003; Jiang-Li-Wang 2021), not the filing alone.

Family tag: **`news_shock_veto`** (new; no registry row carries it). Related but distinct: E-VETO (untagged
`quality_core` exploration rows), `quality_core_hype_veto`, `comment_letters`. Those vetoed different events; this one
is counted on its own and the selection across it and them is disclosed, not hidden.

## 1. Hypothesis
For A1 `quality_core` (point-in-time top-500 US stocks, DEV), excluding a name for 60 sessions after any session in which
its SPY-adjusted close-to-close return is ≤ −5% **and** an 8-K was accepted between the prior session's close and that
session's close raises the sleeve's excess-of-T-bill Sharpe and CAGR versus A1 without the veto, after costs (5 bps; 10
bps sensitivity). Expected effect if real: small, ≈ +0.1–0.5 %/yr vs A1 (few held names are hit; news-shock drift of
−1% to −3% over 60 sessions in the literature); not expected to beat SPY on its own.

## 2. Causal mechanism: who pays us, and why
- **Underreaction to hard news** (Chan 2003, JFE: big moves *with* a news headline keep drifting for months, moves
  without news reverse; Jiang-Li-Wang 2021, JFE: pervasive underreaction to news after high-frequency jumps;
  Cline-Walkling-Yore: executive-departure news drifts). An 8-K on the shock day is our free, point-in-time proxy for
  "there was firm-specific news". Grade B (`research/topics/news-shocks.md` → NS-2).
- **Who is on the other side:** dip-buyers and anchored holders who treat a news-driven drop as a temporary discount
  (disposition effect, anchoring to the pre-shock price), and quality screens (like A1's) that still rank the name
  highly on stale fundamentals.
- **Why it might not survive:** large caps are covered by many analysts and price news fast (our E-VETO / E-FRI8K /
  CL-1 results); the 8-K proxy is noisy (most large-cap −5% days with an 8-K are earnings releases, Item 2.02, where
  large-cap PEAD is gone, Martineau 2022); a veto that sells after a drop also forgoes the liquidity-driven rebound.
- Nothing is conditioned on outcomes: the shock and the 8-K are both known at the shock session's close; the veto takes
  effect at that close's decision (fill next open).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Chan 2003 (1980–2000), Jiang-Li-Wang 2021 (1996–2017) [B]; nothing on 2016+ large caps |
| Pervasive | Documented across sizes, stronger in small caps [B]; large-cap evidence weakest |
| Robust | Unknown; 2 item definitions tested (below); no plateau (see §5) |
| Investable | A veto: one exit per event, re-entry at the next parent rebalance; speed limit below |
| Intuitive | §2 (underreaction to news, anchoring) |

## 4. Exact spec (frozen)
**8-K table (EDGAR only, free, repo SEC client: User-Agent, rate limit; the cached submissions JSON is reused).**
- Issuers: every CIK mapped to a top-500 v2 instrument by `explore_eap_8k.instrument_spans` (ticker → CIK chain,
  including `edgar.cik_history` predecessors), exactly as EAP-1 / CL-1.
- Filings: `data/events.load_submissions(cik, start=2015-12-01)`; form exactly **`8-K`** (amendments `8-K/A` excluded);
  acceptance time = the JSON `acceptanceDateTime` converted UTC → US/Eastern (tz-naive), as EAP-1. Rows with no
  acceptance time are dropped. Nothing accepted after 2022-12-30 16:00 ET is used (holdout lock; the loader's
  `INDEX_END` refuses 2023+).
- **Known session** of an 8-K = `backtest/events.known_sessions`: the session d with acceptance < d 16:00 ET and ≥ the
  prior session's 16:00 (accepted at or after 16:00 → next session; weekends/holidays → next session). The fixed 16:00
  cut is used on early-close days too (an 8-K accepted 13:00–16:00 on a half day maps to that day: it is still known
  before that day's decision, so no look-ahead, only a slightly wider window).
- An 8-K is mapped to **every** instrument of its CIK whose price span covers the acceptance date (5-day pad), as EAP-1.
- **Item sets:** trial `any` = any 8-K; trial `items` = 8-Ks whose JSON `items` contain at least one of **5.02, 4.02,
  8.01, 1.05** (`events.parse_items`). Note: Item 1.05 (material cybersecurity incidents) only exists from 2023-12-18,
  so it cannot occur in DEV; it is kept for fidelity to the queued spec and changes nothing here.

**Shock events.** For instrument i and session s of the DEV calendar (`explore_theme_mom.load()` panels: top-500 v2,
dq1 fixes, 30% delisting haircut, CASH column):
- r_i,s = close_i,s / close_i,s−1 − 1 (panel closes, previous calendar session; NaN if either close is missing);
  r_SPY,s from the dividend-patched total-return benchmark (`research._total_return_benchmark`).
- **Event** if r_i,s − r_SPY,s ≤ **−0.05**, instrument i is in the point-in-time top-500 universe on s
  (`panels.universe`), and ≥ 1 8-K of the trial's item set has known session s.
- Close-to-close is used for every event (it covers the whole window [prior close, s close], i.e. both pre-open and
  intraday acceptances); the "open-to-close" variant in the topic file is not run.

**Overlay (`strategies/rq_news_veto.py::A1NewsShockVeto`, reusing `rq_comment_letters._ExitOverlay`).**
- Parent: A1 `quality_core` = `rq_ni_quarterly.QualityCoreDevPanel` with `signals` from `stock_inputs_dev.pkl`,
  `start="auto"` (first decision 2016-03-31); the overlay runs over exactly the parent's dates.
- Decision row d = s (a weight row is decided at its close and fills at the next open, `backtest/vector.py`), so the
  veto starts at the first decision after the event is known. Instrument i's weight is 0 on rows d … d + 59 (60
  sessions out: fills s+1 … re-entry order on row d + 60, fill s+61). A new event inside a window extends it.
- Excluded weight is redistributed **pro rata** to the other names of the row (row total = the parent's, fully invested
  as the parent). Rebalance dates = parent month-ends ∪ event rows ∪ re-entry rows. On the extra (event / re-entry)
  rows the target is the parent's weights drifted with closes since its last month-end (`drifted_weights`, the CL-1
  amendment rule), with the vetoed names zeroed and the rest scaled pro rata; the pro-rata top-up is usually below the
  parent's rebalance band, so in practice only the vetoed name trades and its proceeds are fully redistributed at the
  parent's next month-end. A name not held by the parent cannot be bought inside its window. Long-only, no leverage.

| Parameter | Value | Source |
|---|---|---|
| Shock threshold | SPY-adjusted ≤ −5% | `news-shocks.md` NS-2 (Savor 2012 / Chan 2003 use large-move cut-offs of this size) |
| Veto length | 60 sessions | NS-2 spec; Chan 2003 drift horizon (months); E-VETO used 60 days |
| Item set | any / {5.02, 4.02, 8.01, 1.05} | NS-2 spec (2 trials, fixed now) |

- Costs: 5 bps per side base; 10 bps sensitivity; Carver speed limit at 10 bps.
- Windows: DEV only (2016-01-01 → 2022-12-31).
- Code path: `strategies/rq_news_veto.py` (event builder + overlay), `scripts/explore_news_veto.py --phase build`
  (EDGAR only, no prices) and `--phase study` (one logged run). Outputs (new files only) under
  `~/alpha-bot/data/cache/explore/ns2_news_veto/`.

## 5. Plateau test
None: the queue fixes exactly 2 trials and the threshold and length are literature/spec defaults, not tuned. Without a
plateau a PASS here is exploration evidence only (it would justify a forward-only confirmation prereg, not a deploy).

## 6. Primary metric
Veto minus A1: excess-of-T-bill Sharpe and CAGR, DEV, 5 bps. Secondary: daily (veto − A1) mean and t, PSR(excess vs
SPY), max drawdown, turnover, per-year returns, events per year, events that started while A1 held the name, A1 names
touched.

**Descriptive (not a trial, no bar, not logged as a registry row):** 60-session CAR vs SPY of the vetoed names, from
the next open after the shock session (s+1 open) through s+60's close (`backtest/events.event_cars`, gross), mean,
clustered-by-month t, n, also at 1/5/20 sessions, for both item sets and for the subset held by A1 on s.

## 7. Pass bars (all decided now; per trial)
- **V1 (vs A1):** veto excess-of-T-bill Sharpe > A1's AND veto CAGR > A1's, at 5 bps.
- **V2 (cost sensitivity):** veto excess-of-T-bill Sharpe > A1's at 10 bps.
- **G1:** Hansen SPA vs SPY (`validation.spa_test`, excess mode, stationary bootstrap, 5,000 draws, seed 0) over the
  family `news_shock_veto` = the 2 trials at 5 bps on their common days: p(SPA_c) ≤ 0.10.
- **G2:** Carver speed limit at 10 bps, excess basis (`validation.summarize(..., cost_bps=10)`), passes.
- **G3:** PSR(daily excess vs SPY) ≥ 0.80 and DSR > 0.95 with N = the full registry after logging (673 rows before
  this run).
- **G4:** excess-of-T-bill Sharpe > SPY's at 10 bps.
- **Verdict per trial:** PASS = V1 + V2 + G1–G4. **"Veto-promising"** (not a pass) = V1 + V2 with any G failing: it
  would justify a forward-only confirmation prereg of the veto on slot3, nothing more. Anything else: **FAIL**. The
  idea passes if either trial passes (G1 already accounts for picking the better of the two).
- Too-good results (e.g. veto − A1 > +2 %/yr, or SPA p < 0.01 for an overlay that touches a few % of the book) are
  treated as a probable bug (look-ahead in the event dating) and investigated before any verdict.

Exploration only: no result deploys anything or changes any live config.

## 8. Data windows
DEV 2016-01-01 → 2022-12-31 only. No PRE_DEV (no free point-in-time pre-2016 stock panel). **Holdout (2023+) not
touched in any form:** no 2023+ price, filing or acceptance time is read; panels are clipped to DEV
(`research.clip_to_dev`) and the 8-K table is clipped at 2022-12-30 16:00 ET.

## 9. Track
Exploration (A1's DEV results are seen; the veto signal is not).

## 10. Trial accounting
Counted rows: 2 trials at 5 bps (`exploration`: `any`, `items`) + 2 sensitivity rows at 10 bps (`stress`, same two
configs) = **4 counted rows**. Parent A1 at 5 and 10 bps: 2 rows `kind="rerun"` (not trials). The descriptive CAR is
not logged. Registry N after the run ≈ 677. Every row's notes carry `[family:news_shock_veto]` and `ns2-news-veto.md`.
A genuine bug fix after the run is re-run once and logged `kind="rerun"`, with the fix described in the results file.
