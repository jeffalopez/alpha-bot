# Pre-registration: FR-X4 `geo_leadlag` (EXPLORATION track)

Registered: 2026-10-31, before any results. Results seen so far for this idea: **none.** No
headquarters location, CBSA, peer return, IC, quintile spread or backtest of this signal has been
computed on any data. Known context (not evidence for this idea): DEV has already been seen through
round 1 (A1 `quality_core` and friends), R4-1 Lazy Prices (IC ≈ 0.01, FAIL) and the round-2 STMOM
test; none of those used location. That's why this is **exploration**: one run, never deployable
directly.

Source of the spec: the task brief for this round (RESEARCH.md → *Freakonomics-style incentive and
linkage edges*, exploration item 4 "geographic lead-lag"). That section's body is missing from
RESEARCH.md (only its index link was committed, see `explore_freakonomics_r1.md`), so the brief is the
spec of record; the section entry is written with the results.

## 1. Hypothesis
Over the point-in-time v2 top-500 US stocks, the equal-weight past-month return of **other firms
headquartered in the same CBSA (metro area) but in a different 2-digit SIC industry** predicts the
focal firm's next-month return: the monthly cross-sectional Spearman IC is positive (≈ +0.01 to
+0.02), and the top quintile of the signal beats SPY and the equal-weight universe after costs
(Parsons, Sabbatucci & Titman 2020 report a 5–6%/yr long-short spread before costs).

## 2. Causal mechanism: who pays us, and why
- **Story:** information about a local economy (labor market, real estate, local demand, regional
  credit) shows up first in the prices of some local firms and only later in others. Sell-side
  analysts and most investors are organized **by sector, not by region**, so nobody's job is to carry
  a Seattle bank's news over to a Seattle retailer. Parsons, Sabbatucci & Titman (RFS 2020,
  "Geographic Lead-Lag Effects") find the effect is *unrelated* to analyst coverage, size or trading
  thinness (unlike industry lead-lag, which lives in small, neglected stocks), so it plausibly
  survives in a large-cap universe like ours.
- **Other side:** sector-organized investors who update a stock on its own and its industry's news,
  and under-weight a cross-industry local signal (limited attention, Hong-Torous-Valkanov 2007 style
  gradual diffusion).
- **What would kill it:** publication (2020; working paper since ~2016) and quant arbitrage; our
  universe being only the largest ~500 names (fewer peers per metro, faster diffusion); a large-cap
  sample in which metro returns are mostly national-market noise; and the signal being a disguised
  short-term reversal or industry-momentum bet.
- No conditioning on post-outcome variables: HQ, SIC and membership are all as known at each
  decision date.

## 3. Berkin-Swedroe criteria (each: evidence + source)
| Criterion | Evidence (cite) |
|---|---|
| Persistent (incl. pre-2016) | PST 2020: US sample from the 1970s/80s to the 2010s (we can't verify pre-2016 here) |
| Pervasive | PST 2020: not concentrated in small or low-coverage stocks (unlike industry lead-lag) |
| Robust | One definition here (CBSA, SIC-2, EW peers, 1 month); no sweep in exploration |
| Investable | Monthly signal; turnover is the risk (1-month peer returns) → speed limit reported |
| Intuitive | Sector-organized analysts and investors don't carry local news across industries (§2) |

## 4. Exact spec (frozen)
- **Universe (focal stocks and peer pool):** `load_universe(500, tag="v2")` (point-in-time top 500 by
  60-session median dollar volume, price > $5, EDGAR-augmented), clipped to DEV 2016-01-01 →
  2022-12-31 (`research.clip_to_dev`), −30% delisting haircut on bad delistings
  (`apply_delisting_haircut`), as A1/R4-1. **The brief asks for a top-1000 peer pool; no
  `universe_top1000*` build is cached, so the peer pool is the same top 500 (reduced power: fewer
  peers per metro, lower coverage). This is recorded as a limitation, not changed after results.**
- **Firm identity:** instrument → CIK chain from `data/cache/edgar/text/universe_ciks.pkl`; v2
  instruments missing there are resolved from `data/delisted` (`delisted.pkl`: ticker with a
  first/last Form-4 date range that overlaps the instrument's DEV membership; unique match only).
  Unresolved instruments get no signal (count reported). Instruments of the same chain (share
  classes) are one firm.
- **HQ location (point-in-time):** for every 10-K of every chain (10-K list = the cached
  `filing_index.pkl`, 2013-01-01 → 2022-12-31, plus `filing_text.list_filings` for added CIKs), the
  SEC header `<accession>-index-headers.html` (fallback `<accession>.hdr.sgml`), fetched at ≤ 5 req/s
  with the project User-Agent and the `filing_text.assert_pre_holdout` guard before each request.
  Parsed: the `<FILER>` block whose `<CIK>` equals the filing CIK (else the first filer):
  `BUSINESS-ADDRESS` `CITY`, `STATE`, `ZIP` (first 5 digits), falling back to `MAIL-ADDRESS` only if
  the business address is missing; `ASSIGNED-SIC`. HQ and SIC of a chain on date d = those of its
  latest 10-K with acceptance date (New York) + 1 day ≤ d, valid until the next 10-K becomes available
  and dropped when older than 456 days (`edgar.MAX_STALE_DAYS`).
- **ZIP → CBSA (frozen order, first hit wins):**
  1. ZIP5 as a 2020 ZCTA → the county with the largest land-area overlap (Census 2020 ZCTA–county
     relationship file `tab20_zcta520_county20_natl.txt`) → CBSA via the Census Vintage 2021 CBSA
     population-estimates file `cbsa-est2021-alldata.csv` (March 2020 OMB delineation, Bulletin
     20-01; metropolitan and micropolitan areas).
  2. Else city + state → Census 2020 place-by-county file (`national_place_by_county2020.txt`): the
     CBSA if all counties of the matching place(s) are in one CBSA.
  3. Else ZIP3: the CBSA holding > 50% of the ZCTAs that share the ZIP's first 3 digits.
  4. Else (incl. non-US addresses) no CBSA.

  **Amendment 2026-10-31, before any result** (found while checking header parsing on the first
  ~2,300 cached headers; no signal, IC or return had been computed): "US address" = header `STATE` ∈
  the 50 states + DC, or EDGAR code `X1` ("UNITED STATES"). Every other code is an EDGAR
  country/province code (e.g. `L2` Ireland, `D0` Bermuda, `A6` Ontario, `2Q` the *country* Georgia)
  and gets no CBSA, even when its postal code looks like a US ZIP. No bar changes.
  All three files are US Census Bureau public-domain products (no registration, no terms beyond
  attribution). HUD's USPS ZIP–CBSA crosswalk needs an account/API token, so it isn't used.
- **SIC-2:** first two digits of the header `ASSIGNED-SIC` of the 10-K in force; missing or `0000`
  → the firm can be neither focal nor peer.
- **Signal at month-end decision d** (last DEV session of each month):
  r_j = adjusted close(d) / adjusted close(previous month-end session) − 1 (NaN if either is
  missing). Peer pool P(d) = universe members at d with a valid r, a CBSA and a SIC-2 at d; a firm's
  return = mean over its member instruments. For focal i (member at d, CBSA c, SIC-2 s):
  peers = firms in P(d) with CBSA c and SIC-2 ≠ s (the focal firm is excluded automatically).
  **Require ≥ 5 peers**, else NaN. `geo_i(d)` = equal-weight mean of the peers' r.
- **(a) IC test (primary):** monthly Spearman IC of `geo` vs the next month's own return (open after
  d → open after the next month-end; `validation.cross_sectional_ic(entry="next", lags=(1,),
  min_names=20)`) over month-end members with a signal. t-statistic: **Newey-West with 3 lags**
  (`validation.newey_west_t`; ⌊4·(T/100)^(2/9)⌋ = 3 for T ≈ 80 months); naive t, hit rate and the
  per-year table reported.
- **(b) Portfolio:** at each month-end, members with a signal are ranked (pct, average ties). Enter if
  pct rank > 0.80 (top quintile); a held name stays while pct rank > 0.60 (top 40%) and it's a member
  with a signal. Equal weight, 10% cap, fully invested in the held names (cash if none), monthly,
  decision at close d, fill at the next open (vector engine, `research.run_dev`, `max_weight=0.10`,
  default band). Costs 5 bps (row kind `exploration`) and 10 bps (kind `stress`).
  Comparators on identical dates: SPY buy-and-hold (run_dev's benchmark, TR-patched) and the
  **equal-weight universe** (all month-end members, EW, monthly, same engine and costs; logged as
  `ew_universe_v2`).
- **Descriptive (not bars):** equal-weight Q5 − Q1 monthly spread (`round4_text.quintile_spread`), the
  EW mean of all covered names, coverage (% of month-end members with a CBSA; with a signal), top
  metros by covered firm-months, IC by year.

| Parameter | Value | Source |
|---|---|---|
| Minimum peers | 5 | task brief (PST require a minimum city portfolio size; ≥ 5 is the standard small-portfolio floor) |
| Return window | 1 month | PST 2020 (monthly lead-lag, past-month peer return) |
| Entry / exit fractions | 0.20 / 0.40 | quintile sorts in PST; buffer ratio as X1 (exit = 2× entry fraction) |

- Code: `data/geo.py` (headers, crosswalk, PIT HQ panel), `strategies/explore_geo.py::GeoLeadLag`
  (`geo_leadlag`), `EqualWeightUniverse` (`ew_universe_v2`); runner `scripts/explore_geo_leadlag.py`.

## 5. Plateau test
Not run (exploration). Promotion needs a new confirmation pre-registration with ±25% neighbors on
min peers (4, 6) and the entry fraction (0.15, 0.25).

## 6. Primary metric
The lag-1 IC t-statistic (Newey-West, 3 lags). Portfolio: PSR of daily excess-over-SPY returns,
Sharpe, CAGR, max drawdown, per-year table, vs SPY and vs the EW universe.

## 7. Pass bars (decided now)
- **(a) IC: mean lag-1 IC > 0 and NW t ≥ 2.0.** This alone decides PASS/FAIL of the exploration
  (Grinold-Kahn: evaluate a stock signal by its cross-sectional IC first). A significantly negative
  IC (t ≤ −2) is a FAIL, not a "reverse it" finding.
- **"Promising" (worth a confirmation pre-registration)** additionally needs (b): top-quintile
  PSR(daily excess vs SPY) ≥ 0.80 at 5 bps, Sharpe above the EW universe's at 10 bps, and the Carver
  speed limit (excess basis, 10 bps) PASS.
- Reported, not bars: DSR with N = full registry, Harvey-Liu haircut, Hansen SPA vs SPY over this
  idea's rows (excess, B = 5,000).

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 only. The signal needs a prior month-end, so decisions run
  2016-02 → 2022-11 for the IC (≈ 82 months).
- **PRE_DEV:** not available for this signal (no pre-2016 bars in the stock universe). None.
- **Holdout:** never touched. Headers are fetched only for 10-Ks filed and accepted ≤ 2022-12-31
  (hard guard); no 2023+ price row reaches the strategy.

## 9. Track
Exploration: one run, labeled exploratory, never deployable directly.

## 10. Trial accounting
Expected registry rows: 6 — `geo_leadlag_ic` (exploration, no Sharpe), `geo_leadlag_q5q1`
(exploration, descriptive, no Sharpe), `geo_leadlag` @5 bps (exploration, returns saved) and @10 bps
(stress), `ew_universe_v2` @5 bps (exploration comparator, returns saved) and @10 bps (stress).
Re-runs of identical specs use `kind="rerun"`.
