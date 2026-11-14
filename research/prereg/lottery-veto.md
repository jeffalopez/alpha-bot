# Pre-registration: LOT-1 `lottery-veto`, cap-weighted universe minus lottery stocks (EXPLORATION track)

Copy of `research/prereg/TEMPLATE.md`, filled in and **committed alone before the first run**. Nothing below may change
after a result is seen. Amendments are allowed only before any result, must be dated, and may only make the bars
stricter. Hand-run script (`scripts/rq_lottery_veto.py`), like LV-1 / CL-1, not the YAML runner: the runner cannot
feed a month-end market-cap panel to a strategy, cannot switch universe to ranks 501–2000 within one prereg, and has
no per-name spread-cost model. No front-matter block for that reason.

Registered: 2026-11-14, before any results (venue `mac_sandbox`, research agent, Mac, normal HOME for the local
panels). Queue entry `lottery-veto` (family **`lottery_veto`**; the topic file's draft tag `lottery_avoid` is not
used). Spec source: `research/topics/behavioral-psychology.md → Testable hypotheses (ranked) → H2` (graded A/B for
the literature, weak prior for us).

**Results seen so far for this idea: none.** No MAX5, salience (ST) or cap-weighted top-500 / ranks-501–2000 return has
been computed on DEV. Only plumbing was run before registration (no returns): the market-cap panels were built and
eligibility counted (top-500: 500 members, median 456 with a market cap and a score per month-end; ranks 501–2000:
median 1,498 members, 1,284 eligible; both universes' first membership month-end is 2016-03-31). Related results that
*were* seen: LV-1 `lowvol_top500` (low-volatility EW top 100, IC t 0.73, FAIL), the A1 hype veto and E-VETO red-flag
vetoes (FAIL), SM-1 (ranks 501–2000 composite, FAIL; its EW-universe benchmark), and SPY / EW top-500 DEV paths. H1
`psy-osap` (the pre-DEV OSAP screen that would mark MaxRet dead or alive) has **not** been run; per H2 the idea is
runnable regardless, with the prior left at "weak".

## 1. Hypothesis
In the point-in-time US top-500 universe, a portfolio that holds every eligible stock at market-cap weight **except**
the top decile by MAX5 (mean of the 5 largest daily returns over the last 21 sessions), re-formed monthly, has a higher
excess-of-T-bill Sharpe than the same cap-weighted universe without the veto and than SPY total return, net of
costs, on DEV 2016-04-29 → 2022-12-30. Expected effect if real: **+0.1 to +0.5 pp/yr** vs the unvetoed portfolio
(Bali-Cakici-Whitelaw 2011's MAX decile underperforms, Hou-Xue-Zhang 2020's value-weighted replication keeps a gap
only in the top decile, ≈ 0.60 vs ≈ 1.0 %/month; the veto removes only a few % of cap weight).

**Honest power limit (stated before the run).** The veto portfolio tracks its unvetoed parent closely (tracking error
expected ≈ 1–3 %/yr). An edge of 0.1–0.5 pp/yr is an information ratio of ≈ 0.03–0.5, i.e. a t-statistic of ≈ 0.1–1.3
over 6.7 years. **A true edge of the expected size is undetectable at t ≥ 2 in this window**; vs SPY the excess
Sharpe would need to be ≈ +0.33 for PSR ≥ 0.80. The expected outcome is FAIL whatever the truth. The run is
exploration: it can kill the idea (a wrong-signed, large gap) but cannot confirm it. The verdict uses only the
pre-stated bars below.

## 2. Causal mechanism: who pays us, and why
- **Lottery preference / skewness seeking** (Barberis-Huang 2008 probability weighting; Kumar 2009): investors overpay
  for stocks with recent extreme upside, so high-MAX stocks earn less afterwards (BCW 2011: −1.03 %/month decile
  spread, t 2.83, 1962–2005).
- **Salience** (Bordalo-Gennaioli-Shleifer 2013; Cosemans-Frehen JFE 2021): days on which a stock's return stands out
  from the market are over-weighted, so stocks with salient upside are overpriced (ST).
- **Other side:** retail lottery buyers and attention-driven flows; limits to arbitrage (shorting costs) keep it alive
  in the short leg. We never short: we only stop holding the overpriced names, so borrow fees do not apply.
- **Why it might disappear:** published 2011/2021; the HXZ replication is insignificant value-weighted (−0.36 %/month,
  t 1.27); Cakici-Zaremba (2022) say salience is mostly short-term reversal in microcaps; large caps are the most
  efficiently priced; 2016–2022 rewarded exactly the high-MAX growth names (TSLA, NVDA, AMD) for long stretches.
- No conditioning on outcomes: MAX5 / ST use closes ≤ d, caps use filings known by d − 1.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | BCW 2011 (1962–2005, US); HXZ 2020 (1967–2016): weak value-weighted [A, per topic file] |
| Pervasive | International MAX evidence mixed (Cakici-Zaremba 2022: outside microcaps salience "does not exist") |
| Robust | Two definitions (MAX5, ST) and two size bands pre-registered below; no plateau grid (H2 fixes 3 variants) |
| Investable | Long-only, monthly, cap-weighted; turnover = the veto list's churn plus cap re-weighting; speed limit below |
| Intuitive | §2 (probability weighting, salience) |

## 4. Exact spec (frozen)
**Universes (point-in-time; membership as of each date, delisted names included).**
- (A) top-500 v2: `data.universe.load_universe(500, tag="v2")` (Alpaca bars, EDGAR dead tickers added, 60-day median
  dollar-volume rank, $5 price floor), daily membership mask `panels.universe`.
- (B) ranks 501–2000: `load_universe(2000, tag="v2_2000")`, mask = dollar-volume rank in [501, 2000] at the latest
  month-end ≤ t (`smallmid.rank_band_mask`) AND the build's own membership, exactly as SM-1.
- Delistings: the standard −30% haircut (`backtest.delisting.apply_delisting_haircut`); (B) with EDGAR end reasons,
  as SM-1. Panels clipped to DEV (`research.clip_to_dev`); nothing dated 2023+ is loaded into any statistic.

**Market cap at decision d** = XBRL share count (`round2.share_events`: dei cover-page / CommonStockSharesOutstanding /
weighted-average basic, largest per periodic filing; filed ≤ d − 1 day, ≤ 400 days old, unit-error filters,
$100M–$5T bounds) × split factor × **raw** close on d (`round2.build_stmom_inputs`, the R2-1 builder). CIKs from the
standard resolver output of the 2026-10-30 snapshot (`explore/smallmid/inputs.pkl`). Filings after 2022-12-31 dropped.
Names without a market cap (mostly foreign private issuers filing 20-F, which have no 10-K/10-Q share count) are
ineligible for **both** the veto portfolio and its comparator.

**Signals** (daily return = adjusted close / previous close − 1, no filling; window = the last 21 sessions ending at d;
≥ 15 valid returns required, else no score):
- **MAX5** = mean of the 5 largest daily returns in the window (BCW 2011's robust variant).
- **ST** (Cosemans-Frehen 2021): r̄_s = equal-weight mean return of the universe's members on day s;
  σ_is = |r_is − r̄_s| / (|r_is| + |r̄_s| + θ), θ = 0.1; days ranked by σ within the stock's window (1 = most salient,
  ties by date order); ω_is = δ^rank / mean(δ^rank), δ = 0.7; ST = mean(ω·r) − mean(r). Higher = more lottery-like.

**Portfolio (`strategies/rq_lottery_veto.py::LotteryVeto`, `lottery_veto`).** At each month-end close d: eligible =
universe member on d, close on d, market cap > 0, score present. N = number eligible. Veto the round(0.10·N) highest
scores; a name vetoed at the previous decision stays vetoed while its descending rank ≤ round(0.20·N) (it returns
only once below the 80th percentile). Hold all other eligible names at weight ∝ market cap on d (vetoed weight
redistributed pro rata), no name cap, fully invested, no cash asset. Orders fill at the next open; positions drift
until the next decision. Rebalance band 0.0001 (so small cap-weighted entries are not skipped) for every portfolio.

**Comparator (`CapWeightUniverse`, `capweight_universe`)** = the same class with veto_frac 0: identical eligibility
(including "MAX5 score present"), cap-weighted, monthly, same band, same costs. Variants (i) and (ii) share the
top-500 comparator (ST and MAX5 need the same 21 returns; on the common window their eligibility differs only at the
2016-03-31 decision, which precedes the window). SPY total return (`[bench:spy_tr_patched]`) buy-and-hold over exactly
the same dates, same flat cost.

**Pre-registered variants (H2, 3 counted, family `lottery_veto`):**
| Label | Universe | Signal | Costs (base / stress) |
|---|---|---|---|
| (i) `i_max5_top500` (primary) | (A) | MAX5 | 5 bps flat / 10 bps |
| (ii) `ii_st_top500` | (A) | ST | 5 bps flat / 10 bps |
| (iii) `iii_max5_r501_2000` | (B) | MAX5 | SM-1 range cost (k 0.10, floor 15 bps, 21-day median range, `backtest.costs.range_cost_bps`) / 2× |

The optional sentiment-gated fourth variant is **not** run (H2: no point-in-time sentiment index; Novy-Marx 2014).

| Parameter | Value | Source |
|---|---|---|
| Window | 21 sessions (1 month) | BCW 2011 |
| k (largest returns averaged) | 5 | BCW 2011 robust MAX(5) |
| Veto fraction / keep band | top 10% / stays out while above the 80th percentile | decile convention (BCW, HXZ); H2 buffer |
| θ, δ (ST only) | 0.1, 0.7 | Cosemans-Frehen 2021 defaults |

No parameter is estimated on DEV. No plateau grid: H2 fixes the family at 3 variants, and the selection across them is
controlled by the family SPA.

**Window.** Common to every run: first decision at the close of **2016-04-29** (the first month-end at which both
universes have members for the whole 21-session ST window; membership starts 2016-03-31), first fill 2016-05-02,
through 2022-12-30. ≈ 6.7 years.

**Code / command.** `PYTHONPATH=src .venv/bin/python scripts/rq_lottery_veto.py run --dir <scratch>` (after `inputs`,
which builds only the market-cap panels). Computes everything, then logs all rows at the end. **Run exactly once.**

## 5. Plateau test
Not run (see §4). Consequence: CSCV PBO is not computable (< 4 configs) and is not a bar.

## 6. Primary metric
Excess-of-T-bill Sharpe (FRED DTB3, `research.resolve_rf("auto")`) of the veto portfolio vs (a) its unvetoed
comparator and (b) SPY TR, same dates. Secondary: PSR of daily (veto − comparator) and (veto − SPY), CAGR, total
return, max drawdown, turnover, per-year table, veto-set size / cap share / churn.

## 7. Pass bars (decided now; a variant PASSES only if every bar holds; the idea PASSES if any variant passes)
1. **IC:** monthly Spearman IC of −score (lag 1, next-open entry, eligible names) mean > 0, plain t ≥ 2 and
   Newey-West(3) t ≥ 2 (template stock-signal bar; computed before the portfolios).
2. Excess-of-T-bill Sharpe > the unvetoed comparator's, at base cost.
3. PSR of daily (veto − comparator) ≥ 0.80.
4. Excess-of-T-bill Sharpe > SPY's, at base cost **and** at stress cost.
5. Excess-of-T-bill Sharpe > the comparator's at stress cost.
6. PSR(excess vs SPY) ≥ 0.80.
7. DSR > 0.95 with N = the full registry (`trial_stats()` after this idea's rows are logged).
8. **Hansen SPA vs SPY**, excess mode, family = the 3 variants at base cost, stationary bootstrap, 5,000 draws, seed 0:
   p(SPA_c) ≤ 0.10.
9. **Carver speed limit at 10 bps**, `basis="excess"` vs SPY (`validation.speed_limit_from_returns`, costs already in the
   returns added back at the run's realized average cost). Variant (iii) must **also** pass it at its realized
   modeled cost.
10. Harvey-Liu BHY-haircut excess-over-SPY Sharpe > 0 (`validation.summarize`).

Reported, not bars: SPA of each veto vs its own comparator (K = 3), the vol-matched rf-financed SPA vs SPY, IWM is not
used (variant (iii)'s cap-weighted comparator is its size benchmark).

## 8. Data windows
- **DEV only** (above). **PRE_DEV:** none — no point-in-time pre-2016 stock universe with delisted names exists here;
  so even a full PASS cannot be promoted without unseen data (forward paper or a later pre-2016 universe).
- **Holdout:** not touched. A PASS would need a new confirmation prereg before any holdout look.

## 9. Track
Exploration; never deployable directly.

## 10. Trial accounting
Rows (all logged at the end, one run): IC × 3 (`lottery_veto_ic`, kind exploration, no Sharpe) + variants (i)(ii)(iii)
at base (exploration) and stress (stress) = 6 + comparators (top-500, ranks 501–2000) at base (exploration, marked
"comparator (not a hypothesis)") and stress (stress) = 4. **13 rows**, all counted in N. Family trials = 3.
A genuine bug fix after the run would be logged `kind="rerun"` with the reason; parameters never change.
