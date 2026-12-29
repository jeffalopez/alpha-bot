# Gap analysis 2026-11: what haven't we researched, and what might we have missed?

> **Last reviewed:** 2026-11-14 · **Re-verify by:** 2027-05-14 (Alpaca IRA facts 2027-02-14)
> **Grade summary:** coverage map = facts about our own repo (A); Alpaca IRA for Trading API users A (issuer blog), its
> details B (Broker-API docs, may differ); gate power argument A as statistics / C as a number for our gates
> (not yet measured); Russell reconstitution B (old, gross) / C (decay); every other prior is from existing topic
> files, graded there.
> **Related slots:** all
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Senior-reviewer gap analysis requested by Jeff ("this needs to be the best stock bot ever: what other angles,
> what did we miss?"). Read only: no backtest, no trial, no config change. Sources: RESEARCH.md and every
> `research/topics/*.md` header (CLAUDE.md §5 first), `research/QUEUE.md`, `research/trials.csv`, ISSUES.md backlog and
> decisions, the forward-exam prereg. Fresh web search only for three topics with no coverage: Alpaca IRA accounts,
> power of multiple-testing gates (Harvey-Liu), Russell reconstitution.

## Plain-English summary (for Jeff)

1. **We have covered far more than most retail projects.** 1,006 registry rows across ~175 strategy labels: ≈ 318 on
   timing the market, ≈ 383 on ETF allocation, ≈ 173 on stock factors, ≈ 94 on events/text/alternative data, 37
   intraday, plus 30+ topic files. Nearly every textbook edge has been either tested or ruled out on evidence.
2. **The honest finding stands:** published edges mostly don't survive costs, decay and the short-side problem
   (anomaly profits live in the short leg, and we can't short). Nothing we have beats SPY at grade A. What we *do* have
   at grade A is crash protection (the core's drawdowns ≈ 0.22× the market's in 99 bears).
3. **The biggest gaps are not new signals.** They are: (a) the goal itself is not written down precisely enough to
   decide go-live; (b) the account type: Alpaca now offers IRAs to API users (new fact, May 2026), and in a taxable
   account none of our books beats SPY after tax; (c) we have never measured whether our own gates could detect a
   real but small edge (if they can't, "nothing passed" says little); (d) paper trading cannot measure real execution
   costs, so the first real-money test is the first real execution test; (e) we aren't archiving free daily data that
   has no free history, so data-blocked ideas will stay blocked forever.
4. **Genuine new research angles that remain** are few and small: stock-level direct indexing (taxable only),
   cheap veto overlays (lottery, news shock, borrow fee) that share one missing piece of code, and forward-only
   options-implied and short-side signals. Expect tenths of a percent a year, not points.

## 1. Coverage map (what's already researched, tested or deployed)

Counts are `research/trials.csv` rows on 2026-11-14 (all kinds: 329 reruns, 208 exploration, 195 stress, 200+
robustness/plateau, 49 dev). "Family" = the SPA family as logged.

| Area (taxonomy) | Covered by | Verdict | Coverage |
|---|---|---|---|
| **Market timing on SPY** (vol target, VIX target, crash-only, SMA/trend, Carver, macro modifier, growth-trend, Halloween, QQQ, intl copies) | `spy_voltarget` 88 + 44 intl, `spy_carver` 41, `spy_crash_only` 46, `qqq_voltarget` 16, `b1_macro_modifier` 16, R2-2, C3, halloween 11, mom-qqq | DD help B/C; Sharpe gain not reliable OOS [A]; holdout look #1 ❌; family **exhausted** (QUEUE rule 3) | Saturated |
| **Multi-asset / ETF allocation** (trend sleeve, gold, bonds, commodities, risk-off asset, tranching, lag, stacking, superbot, factor ETFs, SCV tilt, GEM, country/sector rotation, TLT month-end) | `core_*` ~95, `etf_trend_sleeve` 40, `return_stack` 30, `scv_tilt` 22, `b1_*` 60+, SB-1/2/3, D8, R5-1, C1 | Core DD **A**; Sharpe B−, holdout #2 ❌; rotation ideas ❌ | Saturated |
| **Leverage** (margin, SSO, LETFs, return stacking) | `core_levered_*`, `lev0_constant_spy`, R7-1 `core_growth` (slot5), P7 | R7-1 PASS on seen data (C); stacking ❌ (B); never-borrow rule | Well covered |
| **Stock factors, long-only** (quality/profitability, low vol, momentum 12-1, STMOM, industry momentum, net issuance, accruals, GP, SUE, 52-week high, small/mid composite, ML ranker, Roni's method, OSAP pre-2016) | A1, X3, lowvol 20, mom12_1 12, stmom 10, NI-SM 19, NI-Q 15, SM-1, `devleg_*` 14, `osap_*` 9, E1 LightGBM, `ml_feature_composite` | all ❌ vs SPY; MPP 2025 fits (short leg) ✎ 12-29 [B, disputed]; anomaly decay [A] | Saturated |
| **Events** (PEAD/8-K, EAP, Friday dumps, 13D, comment letters, red flags, merger arb, insider clusters, congress) | E-PEAD8K, EAP-1, E-FRI8K, E-13D, CL-1, E-VETO, X-MA, opp_insider, CG-1 | all ❌ or "not promising" (E-13D a forward-log lead) | Well covered |
| **Text / LLM** (Lazy Prices, text peers, LLM filings reader, Fed reader) | R4-1 Lazy Prices, X1, FWD-AI-1/2, FWD-FED-1 | ❌ in backtest; forward-only tests running (C priors) | Covered; forward |
| **Alternative data** (13F best ideas, Wikipedia attention, geographic lead-lag, hype veto, short interest, FTD, EDGAR logs, USAspending, patents, ETF flows) | X13F, XWIKI, FR-X4, X2, sweep rows 5–16 | ❌ or blocked (no free history) | Covered; blocked items listed |
| **Seasonality / calendar** (turn of month, Halloween, FOMC cycle, month-end, Treasury auctions, dividend month) | TOM 3, `tom-oos` + `fomc-cycle` queued, `dividend-month` blocked | mostly ❌ on their own tests; ~~JKP: seasonality fails global replication [A]~~ ✎ 12-29: JKP's exception is a US CAPM-alpha result [B] | Covered |
| **Behavioral / news shocks** (disposition, anchoring, mood, lottery, dip-buying, news vs no-news drift) | news-shocks.md, behavioral-psychology.md (2026-11-14) | dip edge none (B); NS-1/2/3 + lottery-veto queued but **blocked on code** | Just covered |
| **Options** (put-writing, covered calls, protective puts, VRP) | macro-cross-asset-options.md, `b1_plus_put_50_50`, `b1_plus_cll` | ❌ (diluted B1; puts lose to holding less equity) [B]; Alpaca options history only 2024+ (holdout) | Covered for overlays; **not for options-implied signals** |
| **Macro / cross-asset predictors** | GWZ 2024 [A], X-MM, C3, yield curve, credit spread | ❌ | Covered |
| **Intraday / overnight** | S3, R2I-1…5, slots 4/7 labs, Gao intraday momentum, noise-area momentum | nothing graduates; ~~overnight drift ≈ gone since 2021 (B)~~ ✎ 12-29: its 2–3 a.m. hour ≈ 0 since 2021, full gap unknown (B) | Covered (labs = learning) |
| **Portfolio construction** (1/N vs optimizers, Ledoit-Wolf inverse-vol allocator, bands, tranches, marginal admission rule) | practitioner-lessons.md, `portfolio/allocator.py`, core-tranche, core-lag1 | built; core execution robust (B) | Covered |
| **Execution and costs** (OPG/CLS auctions, collars, post-open pass, vehicles IVV/SGOV, fractional, rate limits) | broker-alpaca-live.md, execution_vehicles_2026-11 | A facts; **paper has no real auctions, dividends or fees** | Covered on paper; **live unmeasured** |
| **Taxes** (after-tax C6, TLH on SPY pair, wash sales, HIFO, account location) | tax-aware.md, c6_after_tax.md, tlh_2026-11.md | taxable: every book trails SPY after tax (B); TLH +0.1–0.35 pp (B−) | Covered for ETFs; **stock-level direct indexing not tested**; **Alpaca IRA unknown until today** |
| **Cash / capital efficiency** (T-bills vs SHY, SGOV, LETF financing) | b1-shy-riskoff, vehicles, leverage-costs-taxes.md | small +bp gains (B−) | Covered |
| **Validation methodology** (SPA, DSR/PSR, PBO/CSCV, Harvey-Liu haircut, speed limit, plateau, preregs, excess-of-T-bill Sharpe, holdout discipline, audits) | validation-methods.md, results-round1.md, audits | strong; open debts: DSR variance rule, bootstrap block length | Strong on false positives; **false negatives (power) unmeasured** |
| **Forward program** (9 paper slots, ~15 virtual tests, forward exam FX-2026-11, slot checkpoints) | forward_exam_2026-11.md, slot_checkpoints_2026-11.md | exam is honestly a fidelity/breakage test; 126 sessions ≈ Sharpe SE 1.4 | Covered; **selection accounting across forward tests informal** |
| **Ops / engineering** (verified releases, Mac fallback, kill switch, reconciliation, telemetry, paper_adjust) | ARCHITECTURE.md, broker-alpaca-live.md | mature for a one-person bot | Covered; **broker/data-vendor failure runbook thin** |
| **Goal framing** (Sharpe vs SPY, after tax, risk tolerance, benchmark) | GO_LIVE Part A, practitioner-lessons "honest target", `intl-diversifier` dropped as "a goal question for Jeff" | **never decided**; Needs Jeff "risk tolerance" open | **Gap** |

## 2. Ranked gaps (top 14)

Priority: **P1** = do next (cheap, decision-relevant), **P2** = worth doing this quarter, **P3** = only if cheap or
forward-only, **P4** = noted, don't spend on it now. "Edge" means honest after-cost expectation for this bot.

### G1 (P1) · The objective is not specified tightly enough to make the go-live decision

- **What:** The north star is "beat SPY risk-adjusted, after cost". Our own evidence says: no book beats SPY on return
  (A); the risk-adjusted edge exists only through 2000–02 and 2008 (B); in bull years the books trail by 1–3 pp/yr
  (practitioner-lessons "honest target"); after tax in a taxable account every book trails SPY by 2–4.6 pp/yr (C6, B).
  The forward exam explicitly does *not* test "beats SPY" (prereg §1). So going live means betting on crash protection
  at a known bull-market cost. Whether that trade is worth it is a *preference*, not a research result, and it has
  never been written down: the ISSUES.md "Risk tolerance" item is open and `intl-diversifier` was dropped as "a goal
  question for Jeff" without the question being asked.
- **Why it matters here:** without a stated objective (e.g. "max drawdown ≤ 25% while giving up ≤ 1.5 pp/yr in bull
  markets", or "same risk as SPY, more return", which is slot5's design), we can't choose among B1, core and growth,
  and every "PASS" is against a bar the owner hasn't endorsed. It also guards against the most common real-world
  failure: the owner abandons a sound low-volatility book after 3–5 years of trailing SPY in a bull market.
- **Evidence:** our own (A/B, linked above). Abandonment/behavior-gap literature: not re-read this session [C].
- **Data / cost:** none / ½ day. Rolling 3-, 5- and 10-year "probability of trailing SPY and by how much" for each
  candidate from the 1926–2022 deep history (already loaded for R8-BEAR) is a measurement, not a trial.
- **Next action:** write a one-page "regret profile" (rolling-window trail/lead distribution, worst 5-year shortfall,
  drawdown saved) for B1, core, growth vs SPY and a vol-matched SPY/T-bill mix, then put two plain choices to Jeff
  in *Needs Jeff* ("smooth ride" vs "SPY risk, more return"). This decides which forward-exam candidate matters.
- ✎ 2026-11-15 **done:** [regret_profile_2026-11](../results/regret_profile_2026-11.md). B1 trails SPY in ~75% of windows by ~0.3 pp/yr; core trails ~2/3 of the time by 1–3 pp/yr with crashes a third as deep; growth beats SPY in ~2/3 of 5-year windows but ≈ a same-risk SPY mix. Choice put to Jeff.

### G2 (P1) · Account type: Alpaca now offers IRAs to Trading API users (new fact)

- **What:** Alpaca's blog (published 2026-05-13, updated 2026-07-06) says Roth and Traditional IRAs are available to
  Trading API users (US tax residents), with equities and options trading through the same API; contributions and
  distributions go through the web portal, not the API [A, issuer]. The Broker-API IRA docs add: limited margin (1×),
  options up to level 2, no crypto, contributions tagged by tax year, and "rollovers and IRA transfers are not yet
  supported" [B: Broker API, may differ for Trading API]. Our files didn't know this; RESEARCH.md and GO_LIVE treat
  the IRA question as open.
- **Why it matters:** C6 found account type is *decisive*: in an IRA there is no tax drag, and the growth book
  (76–91% short-term gains) only makes sense there. A 1× margin limit matches our never-borrow rule. If Jeff's money
  sits in a 401(k)/IRA at another broker, the "rollovers not supported" caveat may force an ACATS transfer (the blog
  says portfolio transfers work) or a separate contribution-funded account (capped by the IRS annual limit).
- **Data / cost:** free / 1 hour. Facts only.
- **Next action:** verify in Alpaca's Trading-API docs and support: IRA paper account availability, fractional and
  OPG/CLS orders in IRAs, leveraged-ETF eligibility, incoming rollover/ACATS. Add an entry to broker-alpaca-live.md
  and a one-line fact to GO_LIVE Part A's account-type question. (Account settings stay Jeff's call, CLAUDE.md §3.)
- ✎ 2026-11-22 (weekly scout): mostly closed → [alpaca-accounts-liquidity](alpaca-accounts-liquidity.md#alpaca-ira-accounts-what-an-ira-changes-for-the-bot-weekly-scout-2026-11-22):
  no-credit limited-margin IRA that buys with unsettled proceeds (A); rollover/ACATS conflict and IRA fractional/OPG/LETF
  eligibility still unverified (check on the live IRA before the first trade).

### G3 (P1) · We've never measured our gates' power: "nothing passed" may mean "the test couldn't see it"

- **What:** Our gates control false positives well (SPA over the family, DSR with global N, plateau, speed limit,
  prereg, holdout discipline). We have never measured the **false-negative rate**: the probability that a strategy
  with a true +0.1/+0.2/+0.3 excess Sharpe over SPY would pass SPA p ≤ 0.10 + speed limit + IC t ≥ 2 on 7 years of DEV.
  Our own note: the Sharpe SE over 7 years ≈ 0.38 (strategy-evidence.md), so a +0.2 edge is ≈ 0.5 SE: by simple
  arithmetic its pass probability at p ≤ 0.10 is well under 25%, before the family SPA penalty. Harvey-Liu (JF 2020)
  show standard multiple-testing hurdles lack power and argue for setting hurdles from the ratio of misses to false
  discoveries, not the false-discovery rate alone [A, journal; numbers not read].
- **Why it matters:** two decisions hinge on it. (1) Return claims: with low power, the right response is longer
  histories (1926+ French, 1963+ OSAP, INTL), which we already do for ETF ideas, and *not* more DEV trials. (2)
  **Implementation-level changes** (risk-off asset, vehicles, TLH, rebalance timing, cost cuts) have strong priors and
  no plausible downside, yet are held to the same significance bars. A Bayesian "adopt if the expected value net of
  cost is positive and the downside is bounded" track for those would capture real basis points (b1-shy +0.3 pp/yr,
  vehicles +5–11 bps) without loosening return-claim gates.
- **Data / cost:** our own simulator / 1–2 days. Inject a known edge (SPY returns + a constant daily alpha with
  realistic tracking error) into the runner, run the frozen gate suite 1,000 times, report the pass rate by edge size.
  Not a trial (synthetic data), log as `kind="stress"`-like methodology run.
- **Next action:** add a "gate power" section to validation-methods.md with the curve; then a written rule (ISSUES →
  Decisions) separating *return claims* (current gates) from *implementation changes* (prior-weighted, non-inferiority
  bars like core-lag1's). Also close the two open validation debts (G9).
- ✎ **Done 2026-11-18** (power curve + rule): on DEV a real +1 pp/yr edge at TE 4% passes SPA ≈ 27% (15% in a
  40-variant family); 50% power needs ≈ 26 years, 80% ≈ 72; the speed limit sets a ≈ 0.35 pp × turnover minimum edge.
  Return-claim vs implementation-change rule recorded → [gate_power_2026-11](../results/gate_power_2026-11.md),
  [validation-methods](validation-methods.md#gate-power-gap-g3-2026-11-18-own-simulation-synthetic-data-not-a-trial). G9 done 2026-11-18 (see G9).

### G4 (P1, needs Jeff for money) · Paper trading cannot measure execution; a tiny live pilot can

- **What:** Alpaca paper has no real opening/closing auctions, pays no dividends, charges no fees and books no splits
  (RESEARCH.md #14, #29, grade A). The G3 shadow test therefore compares the simulator to *another simulator*. The
  forward exam's H1 "fidelity" can't see real auction fills, real spreads on EFO/TYD/thin LETFs, or partial fills.
- **Why it matters:** execution is the one place where we have an A-grade lever (auction orders) and also the place
  where backtest → live decay hides. The first $5,000 live test (GO_LIVE) will be the first real execution data, and
  it is planned only after the exam (≥ 2027-05). A $500–1,000 execution-only pilot (IVV + SGOV, same OPG/collar/post-open
  code, no strategy) would give 6 months of real fills before the exam verdict.
- **Evidence:** our own paper probes (A); practitioner decay (B).
- **Data / cost:** live account money (Jeff, §3 trigger) / small engineering (the live path is backlog item "Live
  mode code path", which must exist anyway).
- **Next action:** add to *Needs Jeff* as an option, not a recommendation to trade: "a $500–1,000 execution pilot,
  SPY-equivalent only, to measure real fills". Only after the live-mode code path and four-lock check are built.

### G5 (P2) · Start a free forward-data archive for everything with no free history

- **What:** Several ideas are blocked only because free *history* doesn't exist, while free *daily snapshots* do:
  IBKR's public stock-loan fee file (borrow-fee veto; MPP JF 2025 says high-fee names are where anomalies die, A),
  FINRA daily short-sale volume (history only from 2018-08), ETF shares outstanding (creation/redemption flows,
  Brown-Davies-Ringgenberg, B), Alpaca's free indicative options chain (implied vol / skew per name, G10), CEF NAVs
  (backlog), Form 144 / 10b5-1 flags (EDGAR, 2023+ only). None of these can be tested today; all of them could be
  tested on clean, never-seen data in 2–3 years if we start saving them now.
- **Why it matters:** this is the only way to grow *unseen* data, which is our scarcest resource (holdout touched
  twice, DEV saturated). The cost compounds in our favor; the cost of not doing it compounds against us.
- **Data / cost:** free / one small daily job (minutes budget: pick the Mac fallback, not Actions, per CLAUDE.md §7);
  storage of a few MB/day. Must snapshot with a fetch timestamp so tests are point-in-time.
- **Next action:** a short design note (which files, schedule, storage path, retention) and a `data/archive_*.py`
  collector per source; register nothing yet. Start with the IBKR borrow file and FINRA short volume (cheapest).
- ✎ **2026-11-18 done:** `data/forward_archive.py` (FINRA CNMS short volume, EDGAR Form 144 index, SPDR ETF shares
  outstanding) in the monitor beside borrow fees; Alpaca options skipped (needs keys in a keyless step: Jeff item);
  design, dates and what each unblocks → [forward-data-archive](forward-data-archive.md).

### G6 (P2) · One missing veto-overlay class blocks three queued ideas

- **What:** `lottery-veto` (Bali-Cakici-Whitelaw MAX, B), `ns2-news-veto` (news-shock drift, B) and `borrow-fee-veto`
  (A/B) are all *subtract-names-from-a-cap-weighted-book* overlays, each blocked on the same missing "veto overlay on
  the cap-weighted universe" strategy class; `ns1-mac5-tilt` needs a small SPY/BIL tilt class.
- **Why it matters:** vetoes are the one long-only way to use the short-leg evidence (where anomalies actually live,
  MPP 2025 [A]); they keep the portfolio close to SPY (low tracking error, low turnover), which suits a "beat SPY by a
  little" goal. Honest edge: +0.1–0.5 pp/yr gross on the top 500 (behavioral-psychology.md H2), likely ≈ 0–0.3 net.
- **Data / cost:** free (Alpaca universe, EDGAR 8-K acceptance times) / 1–2 days of main-session engineering.
- **Next action:** build `strategies/veto_overlay.py` (a cap-weighted top-500 base + pluggable veto predicate, monthly,
  buffer), with tests; then set the three queue entries to `queued`. Pre-register them as **one family** so the SPA
  counts all of them.

### G7 (P2, only if real money goes taxable) · Stock-level direct indexing with tax-loss harvesting

- **What:** Our TLH test used an SPY ↔ substitute-ETF pair (+0.10–0.35 pp/yr). The literature's larger number is for
  *stock-level* harvesting on a 500-name book: 0.82%/yr with the wash-sale rule, before costs, CRSP 1926–2018
  (Chaudhuri-Burnham-Lo FAJ 2020) [B], mostly deferral plus rate arbitrage (tax-aware.md). Individual stocks give many
  more harvest opportunities than one index. We already have the pieces: point-in-time top-500 universe,
  fractional shares, `backtest/tax.py` / `backtest/tlh.py`.
- **Why it matters:** it is the only "beat SPY after tax" lever with real literature support, it doesn't depend on
  any return anomaly, and tracking error to SPY is small. **Caveats:** Alpaca is FIFO-only (harvest whole positions);
  the benefit decays as the basis falls without new cash; it's worth nothing in an IRA (G2).
- **Data / cost:** free / 2–3 days (a measurement like the TLH study, not a trial).
- **Next action:** only if G1/G2 conclude the money is taxable. Then extend `backtest/tlh.py` to a top-500 cap-weighted
  book at FIFO, report pp/yr liquidated vs held to step-up, tracking error vs SPY and order count at $5k/$50k.

### G8 (P2) · Forward-program selection accounting is informal

- **What:** The exam itself is pre-registered and single-shot. Around it, though, selections are made from forward
  records: slot2 → SB-3 "if its virtual record looks sound" (2026-12-01), slot checkpoint REPLACE rules, which of ~15
  virtual tests later gets promoted, and the eventual pick among three exam candidates. Each selection on forward data
  is a trial on forward data; nothing counts them.
- **Why it matters:** forward data is now our only clean out-of-sample data. Choosing the best of 15 virtual records
  after a year is exactly the data-snooping the holdout rules prevent.
- **Next action:** add a `research/forward_registry.csv` (or a `kind="forward_selection"` row type) logging every
  forward-based switch with the number of alternatives looked at; state in the exam notes that a promotion from the
  virtual set needs its own prereg with a family count. 1 hour.

### G9 (P2) · Close the open validation debts before the next verdict

- **What:** (a) DSR variance is dominated by intraday rows, so DSR ≈ 0 for every daily trial; a written variance rule
  is required "before the next DSR-based verdict" (ISSUES backlog); (b) 21-session stress-bootstrap blocks understate
  multi-year bears (B1's real 2000–02 −44.9% is past the simulated 5-year p99), which feeds slot kill bands;
  (c) `validation spa` needs a `--window` filter.
- **Why it matters:** (b) directly sets kill rules for live money; a too-tight band halts a sound strategy, a too-loose
  one misses a broken one.
- **Next action:** stationary bootstrap (Politis-Romano) with 63/126-session mean block length for `backtest/stress.py`;
  a per-family DSR variance decision in Decisions. Both are already in the backlog: raise them to "before 2027-02-03"
  (first checkpoint).
- ✎ **Done 2026-11-18** (all three): (a) DSR variance by class (daily / intraday), N global, per-family V rejected;
  no past verdict flips; (b) stress blocks 63 sessions by default and review band = worse of bootstrap p99 and the
  deepest real episode (stationary bootstrap not adopted); (c) `validation spa --window`. Rules and numbers:
  [validation-methods](validation-methods.md#dsr-variance-rule-gap-g9a-decided-2026-11-18-claude-a-as-arithmetic-b-as-a-modelling-choice).

### G10 (P3) · Options-implied stock signals, forward-only

- **What:** Implied-volatility skew and put-call implied-vol spreads predict next-month stock returns in the
  literature (Xing-Zhang-Zhao JFQA 2010; Cremers-Weinbaum JFQA 2010) — **not re-read this session, [C] unverified**;
  likely concentrated in the short side (steep-skew names underperform) and decayed. Alpaca's option history starts
  2024 (inside the holdout), so no backtest is possible.
- **Why it matters:** it's a genuinely new information source (not price, not filings) and fits the veto pattern
  (drop steep-skew names). Low prior for large caps.
- **Next action:** include per-name 25-delta skew for the top 500 in the G5 archive; revisit in 2028 with ≥ 2 years of
  unseen data. Read the two papers before any prereg.

### G11 (P3) · Broker and data-vendor failure modes

- **What:** Ops are strong for missed runs and bad data. Thinner: (a) an Alpaca outage or account restriction on a
  rebalance day (the kill switch holds positions, but what is the maximum tolerated days-out-of-sync before a manual
  step?); (b) the research stack depends on Yahoo's unofficial endpoints and Ken French files: if Yahoo changes, every
  `longhist` rerun breaks; (c) SIPC/excess-SIPC coverage and Alpaca's clearing arrangement for the live amount.
- **Next action:** freeze a checksummed snapshot of every `longhist` series used by a registered prereg (reruns then
  never depend on Yahoo); add a short "broker down / account restricted" runbook section to GO_LIVE. Verify SIPC facts
  at go-live (broker-alpaca-live.md).

### G12 (P3) · Use 1926+ and international evidence for the *goal* question, not just for strategies

- **What:** International equity was dropped from the queue as "a goal question". The core already holds EFA, but
  the benchmark choice (SPY vs a global market portfolio) is unresolved. A US investor's "beat SPY" target is itself a
  bet on US exceptionalism, which drove the 2010s.
- **Next action:** fold into G1's memo as one line with numbers we already have (R8-BEAR international bears, SCV-INTL,
  country ETFs); no new trial.

### G13 (P4) · Russell reconstitution (June) for the small/mid slot

- **What:** Russell additions/deletions show large June price pressure (Madhavan FAJ 2003, 1996–2002; Chen RQFA 2006:
  R1000 additions +10.9% from late May to June 30) [B, gross, old]; a 2007 EFMA paper finds it weakening in 2002–05
  and later work documents crowding [C]. Memberships aren't free historically (reconstructable from rank-day market
  caps, but our share counts are weak for multi-class filers).
- **Why it matters:** only as an *execution* note for slot6 (ranks 501–2000): avoid rebalancing names that cross the
  1000/2000 boundary in the last week of June. Not a return source for us.
- **Next action:** none now; mention in slot6's execution notes if slot6 ever goes beyond learning.

### G14 (P4) · Crypto sleeve

- **What:** Never tested (macro-cross-asset-options.md lists BTC weekly trend ≤ 3–5% as exploration). DEV 2016–2022
  contains the 2017 bubble and 2022 crash; any backtest is dominated by one asset's path (one-asset luck, "too good to
  be true" risk, CLAUDE.md §3). Alpaca fees 15–25 bps, no crypto in Alpaca IRAs (G2), drawdowns 75–85%.
- **Next action:** don't, unless Jeff asks. If ever: pre-2016 data barely exists, so it would be a forward-only C test.

## 3. Already covered — don't redo

Each line: what, verdict, where. Re-running these on DEV is re-using seen data (QUEUE rule 3).

- **Any SPY vol-target / trend / crash / VIX / macro timing variant** (~320 rows, exhausted; holdout look #1 ❌):
  results-rounds2-3.md, results-rounds6-7.md, results-audit-holdouts.md. NS-3 shock-freeze is the last allowed one,
  pre-2016 gate only.
- **Classic long-only stock factors in the top 500** (quality, low vol, momentum, STMOM, net issuance, accruals,
  GP, SUE, 52-week high, composite, LightGBM): all ❌; MPP 2025 and Chen-Velikov explain why → strategy-evidence.md,
  sweep_2026-11.md. Don't add another factor composite.
- **Smart-beta / factor ETFs on their backtests** (−0.44%/yr after launch, A) → sweep_2026-11.md row 18; C1.
- **ETF rotation** (sector RS, country momentum, GEM, broad 33-ETF trend, GTAA-5 dropped): ❌ → results-research-queue.md,
  results-round5.md.
- **Options overlays** (put-writing, covered calls, protective puts) ❌ → macro-cross-asset-options.md.
- **Macro predictors** (yield curve, credit spreads, unemployment trend, NFCI) ❌ (GWZ 2024 A) → same file.
- **Return stacking via SSO** ❌ (B) → results-stacking.md.
- **Event drifts on EDGAR** (PEAD-8K, EAP, Friday dumps, comment letters, red-flag vetoes, merger arb, insider
  clusters, congress): ❌ → results-exploration-edgar.md, results-exploration-stocks.md, sec-comment-letters.md.
- **Attention data** (Wikipedia, hype veto, EDGAR logs, Google Trends): ❌/overlap → alt-data-behavioral.md.
- **Index-addition effect (S&P 500)**: gone (Greenwood-Sammon, A) → sweep_2026-11.md.
- **Dip-buying, war/pandemic shocks, mood effects, anchoring** → news-shocks.md, behavioral-psychology.md (2026-11-14).
- **Intraday/overnight edges**: nothing graduates; labs are learning only → results-intraday.md, intraday-literature.md.
- **Short interest / FTD history**: blocked (FINRA free files from 2021-06) → alt-data-behavioral.md. Use G5 instead.
- **LLM trading agents / LLM news sentiment backtests**: evidence against (FINSABER, LiveTradeBench) and look-ahead
  in pre-cutoff data → sweep_2026-11.md row 17, ai-ml-prediction.md. Forward-only tests (FWD-AI-1/2, FWD-FED-1) are the
  right design and already run.
- **Execution vehicle choice, risk-off asset, rebalance tranching, one-day lag**: done (B/B−) → execution_vehicles_2026-11,
  results-research-queue.md.
- **TLH on an ETF pair, after-tax ranking, asset location**: done → tax-aware.md, c6_after_tax.md (G7 is the only
  untested tax angle).
- **Leveraged-ETF facts and the growth book**: done; live use is Jeff's decision → leverage-costs-taxes.md.
- **Forward-exam power**: acknowledged in the prereg (§2: 126 sessions, Sharpe SE ≈ 1.4; a +0.3 edge needs decades,
  practitioner-lessons.md). Don't try to make the exam an edge test; G1 and G3 are the answers to that limit.

## 4. What this means for "the best stock bot ever"

The honest professional answer: the best long-only retail bot is not the one with the cleverest signal, because the
evidence (A-grade) says long-only signals net ≈ 0 after costs and decay. It is the one that (1) knows exactly what it is
trying to do (G1), (2) keeps every after-tax and after-cost basis point (G2, G7, vehicles), (3) protects against the
crashes that actually destroy retail wealth (our A-grade result, already built), (4) measures itself honestly with tests
that can tell "no edge" from "can't tell" (G3, G8, G9), (5) executes as modeled (G4), and (6) keeps generating new
unseen data instead of re-mining old data (G5, forward tests). On that list the bot is already strong on (3), (4-false
positives) and (6-forward tests); the cheapest remaining wins are G1, G2 and G3.

## Sources

**Opened this session (fresh search, 2026-11-14):**
- Alpaca, "Retirement, Reimagined: IRA Accounts with Alpaca" (published 2026-05-13, updated 2026-07-06):
  https://alpaca.markets/blog/alpaca-introduces-individual-retirement-accounts-for-trading-api-users/ [A, issuer]
- Alpaca docs, "IRA Accounts Overview" (Broker API): https://docs.alpaca.markets/us/docs/ira-accounts-overview [B for
  Trading API users]
- Harvey, C. R. and Y. Liu (2020), "False (and Missed) Discoveries in Financial Economics", *Journal of Finance* 75(5)
  2503–2553, doi 10.1111/jofi.12951; arXiv 2006.04269: https://arxiv.org/abs/2006.04269 [abstract read; A as method]
- Madhavan, A. (2003), "The Russell Reconstitution Effect", *FAJ* 59(4) 51–64:
  https://ideas.repec.org/a/taf/ufajxx/v59y2003i4p51-64.html [B, abstract]
- Chen, H. (2006), "On Russell Index Reconstitution", *RQFA* 26(4) 409–430:
  https://ideas.repec.org/a/kap/rqfnac/v26y2006i4p409-430.html [B, abstract]
- "Russell Reconstitution Effect Revisited", EFMA 2007:
  https://efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2007-Austria/papers/0693.pdf [C, search snippet only]

**From existing topic files (not re-opened; grades as recorded there):** Muravyev-Pearson-Pollet JF 2025,
Huang-Song-Xiang JFQA 2024, Jensen-Kelly-Pedersen JF 2023, McLean-Pontiff JF 2016, Chen-Velikov JFQA 2023
(sweep_2026-11.md, strategy-evidence.md); Chaudhuri-Burnham-Lo FAJ 2020 (tax-aware.md); Goyal-Welch-Zafirov RFS 2024
(macro-cross-asset-options.md); Bali-Cakici-Whitelaw JFE 2011 (behavioral-psychology.md); Baltussen-van Bekkum-Da JFE
2019 (news-shocks.md); Brown-Davies-Ringgenberg RF 2021 (sweep_2026-11.md); Suhonen-Lennkh-Perez JPM 2017 and
DeMiguel-Garlappi-Uppal RFS 2009 (practitioner-lessons.md).

**Named but not read (unverified, [C]):** Xing-Zhang-Zhao JFQA 2010 and Cremers-Weinbaum JFQA 2010 (options-implied
signals, G10); Politis-Romano JASA 1994 (stationary bootstrap, G9); Micheli-Neuman arXiv 2020 (Russell crowding).

**Own repo facts:** `research/trials.csv` (1,006 rows, 2026-11-14), `research/QUEUE.md`, `research/prereg/forward_exam_2026-11.md`,
ISSUES.md (Backlog, Needs Jeff, Decisions), RESEARCH.md conclusions #1–#29.
