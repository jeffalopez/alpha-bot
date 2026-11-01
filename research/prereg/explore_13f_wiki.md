# Pre-registration: 13F best ideas (X13F) and Wikipedia attention (XWIKI) — EXPLORATION track

Registered 2026-10-31, **before any code for these studies existed and before any 13F holding,
pageview, or return from them was seen.** Ideas #5 and #3 of RESEARCH.md → *Unconventional and
alternative-data edges* (exploration list). Exploration track (ISSUES.md → Decisions): a "pass"
never deploys anything. It only lets an idea graduate to a separate confirmation-track
pre-registration (pre-2016 data, holdout, paper incubation).

**Who pays us and why (Ilmanen/Pedersen rule).**
- X13F: small concentrated managers' highest-conviction positions are information-based bets;
  the counterparties are the diffuse sellers who don't have that information (Cohen-Polk-Silli
  2010 "Best Ideas"). Disclosure lags up to 45 days, so we only collect the slow-diffusing part.
- XWIKI: an attention shock draws uninformed retail buying (Barber-Odean). Either the price
  keeps drifting while attention diffuses (continuation), or the attention-driven overpricing
  reverts (reversal) and the late buyers pay us.

## Common rules (both studies)

- **Window:** DEV only. Evaluation 2016-01-04 → 2022-12-30. All inputs are clipped to
  ≤ 2022-12-31 (`research.clip_to_dev`, 13F filings with `FILING_DATE ≤ 2022-12-31`, pageviews
  ≤ 2022-12-31). Forward returns that would need 2023 prices are dropped, never fetched.
- **Universe:** the point-in-time monthly top-500 (`load_universe(n=500)`, cached pickle).
  Survivorship-aware as documented in ARCHITECTURE.md. Prices: Alpaca `adjustment=all`.
- **Engine:** `backtest/vector.py` (decide at close t, fill at open t+1, 5 bps slippage base,
  long-only, delisted names sold at last close). Benchmark: SPY buy-and-hold, same window
  and cost model.
- **Costs:** base 5 bps (`kind="exploration"`), stress 10 bps (`kind="stress"`).
- **Metrics reported for each portfolio:** Sharpe, CAGR, max drawdown, beta/alpha vs SPY,
  annual turnover, **PSR of daily excess returns over SPY (P[SR_excess > 0])**, per-year
  return and excess vs SPY.
- **IC (fundamental law, RESEARCH.md → Books):** monthly cross-sectional **Spearman** rank
  correlation between the signal known at month-end close *m* and the adjusted close-to-close
  return from *m* to the next month-end, over that month's top-500 members with a valid signal
  (≥ 50 names required). Reported: mean IC, t = mean / sd × √(months), share of months > 0,
  per-year mean IC.
- **Registry rows (`research/trials.csv`):** every portfolio run below, base and stress,
  plus one IC row per study (`kind="exploration"`, `sharpe` left blank so the IC row counts
  toward N but not toward the Sharpe variance; IC statistics in `notes`/`params`).
- **Fixed:** no parameter in this file changes after the first run. No variants are added.
  Sharpe > 1.5 or IC t > 5 is treated as a probable bug and investigated before reporting.

## X13F — 13F best ideas of concentrated small managers

### Data
- SEC **Form 13F data sets** (structured quarterly SUBMISSION / COVERPAGE / SUMMARYPAGE /
  INFOTABLE TSVs; zip per *filing* quarter), 2013q2 … 2022q4. Fallback to raw 13F-HR XML
  only if a data set is missing.
- **Filings used:** `SUBMISSIONTYPE = 13F-HR` originals with `REPORTTYPE = 13F HOLDINGS
  REPORT`; one per (manager CIK, period of report), the earliest filed. Amendments (13F-HR/A)
  are ignored (they would be usable only from their own, later, filing date).
- **Holdings:** INFOTABLE rows with `SSHPRNAMTTYPE = SH` and no `PUTCALL`, summed per CUSIP
  (managers split one security across rows). `VALUE` is in $ thousands for all DEV filings.
- **Market weight of a CUSIP:** its share of the aggregate 13F value of **all** filers' holdings
  (same SH/no-option filter) for the **previous** period of report (q−1). This is a
  free proxy for market-cap weight (institutional ownership ≈ 70–80% of US equity) and is
  point-in-time: q−1's 45-day filing deadline passed before quarter q ended.
- **CUSIP → ticker:** OpenFIGI v3 mapping API (free, keyless: 25 requests/min, 10 CUSIPs per
  request), candidate tickers = the US composite ticker if present, else the plain tickers of
  the same share class on other venues. **Every mapping is verified by price:** the median
  13F-implied price (VALUE × 1000 / SSHPRNAMT across filers) at the period end must be within
  5% of the candidate instrument's raw Alpaca close on that date (period ends are matched to
  the last session ≤ the period end). Unverified CUSIPs are unmapped.

### Manager filter (all evaluated on data filed on or before that manager's filing date)
1. Total 13F value (SH, no options) between **$20M and $2B**.
2. **≥ 8 consecutive quarterly holdings reports** (periods q−7 … q, all originals).
3. `OTHERINCLUDEDMANAGERSCOUNT` = 0 or blank (no umbrella filers).
4. **≥ 5 positions** and **top-10 weight ≥ 50%** of total value.
5. **Low turnover:** mean over q−3 … q of the quarterly weight turnover
   ½ Σ |w_q − w_{q−1}| (over the union of CUSIPs) **≤ 0.25**.

### Best idea
- For an eligible manager's filing for period q: best idea = **argmax over its holdings of
  (portfolio weight − market weight)**. If that CUSIP isn't a mapped, price-verified US
  common stock with raw close ≥ $5 at the period end, the manager is **skipped** for that
  filing (no substitution with the runner-up, which would bias toward investable names).
- **Non-best ideas:** all its other mapped, priced holdings (one unit each).

### Portfolios (`kind="exploration"` at 5 bps, `kind="stress"` at 10 bps)
- **X13F-1 (main) `thirteenf_best_ideas`:** a manager's best idea is first held at the
  decision on the close of the first session ≥ **filing date + 1 calendar day** (repo
  convention: a filing dated D is usable on D+1), filled at the next open. It is held until
  the same manager's next eligible filing replaces it, or dropped 135 days after the filing
  if no newer filing arrived. Target weight of a stock ∝ number of managers whose active best
  idea it is (equal weight per manager). Rebalanced only on sessions where the target set
  changes (band 0.002).
- **X13F-2 `thirteenf_non_best`:** the same managers, same timing, equal weight per
  (manager, non-best holding) pair.
- Also reported (not trials): SPY buy-and-hold, and **GURU** (Global X Guru ETF) buy-and-hold
  if Alpaca has its bars.

### IC row
- Score = **best-idea count**: number of eligible managers whose active best idea (same
  gating as X13F-1, as of each month-end close) is the stock; 0 for other top-500 members.

### Graduation bar (exploration → confirmation pre-registration)
X13F-1 at **10 bps**: PSR(excess vs SPY) ≥ 0.90 **and** excess return > 0 in ≥ 4 of the
7 DEV years **and** X13F-1 beats X13F-2 in CAGR. **Or** best-idea-count IC mean > 0 with
t ≥ 2.0.

## XWIKI — Wikipedia attention shock

### Data
- **Ticker → article:** Wikidata (SPARQL) items with **P5531 (Central Index Key)** and an
  English Wikipedia sitelink, joined on the instrument's SEC CIK (from `stock_inputs.resolve_ciks`,
  Form-4-issuer CIK first). Fallback when the CIK has no item: P414 (stock exchange) statements
  whose P249 (ticker symbol) qualifier equals the ticker and whose exchange is NYSE, Nasdaq,
  or NYSE American. Mapping is today's Wikidata (not point-in-time; coverage is reported).
- **Pageviews:** Wikimedia REST per-article API, `en.wikipedia`, `all-access`, agent `user`,
  daily, 2015-07-01 → 2022-12-31, **summed over the article and all its current redirects**
  (so page moves, e.g. a rename, don't break the series). Missing days = 0 after the first
  non-zero day.

### Signal (point-in-time)
- At the close of session t (calendar date t), only views for UTC days ≤ t−1 are used (day t
  isn't complete at the US close).
- `abn_t = log(1 + mean views over days t−5 … t−1) − log(1 + mean views over days t−260 … t−20)`.
- Valid only if the baseline window has ≥ 200 days of data and baseline mean ≥ 10 views/day.

### Portfolios (top-500 members with a valid signal; quintiles by `abn` at each Friday close,
i.e. the last session of each week; fill at the next open; equal weight)
- **XWIKI-1 (main) `wiki_attention_cont`:** long the **top** quintile (highest abn), held
  **1 week** (weekly rebalance). Continuation hypothesis.
- **XWIKI-2 `wiki_attention_rev`:** long the **bottom** quintile (lowest abn), held **4 weeks**
  as four overlapping weekly tranches of ¼ weight each (each tranche held 4 weeks). Reversal
  hypothesis: high-attention names give back, so the long-only expression owns the neglected
  names.
- Reported (descriptive, part of the IC row, not separate trials): mean weekly Q5 − Q1
  equal-weight return spread for 1-week and 4-week forward horizons, with t-stats.

### IC row
- Monthly IC of `abn` at month-end vs the next month's return (definition above).

### Graduation bar
XWIKI-1 or XWIKI-2 at **10 bps** with PSR(excess vs SPY) ≥ 0.95 (Bonferroni for two
portfolios) **and** excess > 0 in ≥ 4 of 7 years. **Or** |IC| t ≥ 2.0 with the sign matching
a portfolio that also has PSR(excess) ≥ 0.80.

## Rows this registration will add

X13F-1, X13F-2, XWIKI-1, XWIKI-2: 4 exploration + 4 stress rows, plus 2 IC rows =
**10 rows**.

## Amendment 2026-10-31 (data cleaning only; written before any holding, pageview or return was looked at)

Found while checking that the parser works (aggregate values of single CUSIPs came out above
$5T, i.e. some filers report `VALUE` in dollars instead of thousands):
- **Market-weight proxy** uses Σ shares × the cross-filer **median** implied price (not Σ VALUE),
  so a filer's unit error can't inflate a CUSIP's aggregate. Rows whose own implied price is
  outside [0.5, 2] × that median (share-count typos) and debt CUSIPs (letters in issue
  characters 7–8, e.g. convertibles reported as SH) are left out of the aggregate.
- **Manager unit check:** a filing is skipped if the median, over its holdings, of
  (its implied price ÷ the cross-filer median implied price) is outside [0.5, 2].
- **"US common stock"** = OpenFIGI `securityType` "Common Stock" or "REIT" (ETFs, ADRs, LPs,
  closed-end funds excluded, consistent with the top-500 universe's name filter).
- Holdings rows are stored only for filers below $2.5B, so a manager whose 13F total was
  ≥ $2.5B in any quarter restarts its consecutive-filings streak (conservative).
- Instruments outside the top-500 universe use Alpaca `adjustment=all` bars split by
  `bulk.split_segments` without the universe's raw/adjusted reconciliation.
- XWIKI fallback mapping is used only for the latest segment of a ticker (no `~` suffix).

## Amendment 2026-11-01 (engine plumbing, made AFTER an unlogged dry run of X13F — disclosed)

The unlogged dry run showed X13F-2 holding only 255 of its ~1,760 target names at 66% gross:
its per-name targets (~0.05%) sit below the 0.002 rebalance band, so the engine never bought
them. That is an execution artefact, not the pre-registered portfolio, so **X13F-2 runs with
band 0**. X13F-1 keeps band 0.002 as registered (~210 names at ~0.5%, 93% gross). No other
parameter changed; the X13F-1 and XWIKI numbers are unaffected. The dry-run X13F-1 numbers are
the ones logged (identical spec). Because X13F-2's corrected result was seen before logging, the
X13F-1 > X13F-2 leg of the graduation bar is judged on the corrected X13F-2 (stricter: the
corrected X13F-2 is the better-performing version).
