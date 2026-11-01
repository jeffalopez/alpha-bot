# Pre-registration: CG-1 `congress_leaders` — House leaders' disclosed stock purchases (EXPLORATION track)

Registered 2026-11-01, **before any return, CAR or portfolio number was computed**. Seen so far: only data
coverage (how many PTRs the House Clerk lists per year, how many are electronically filed). Source idea:
`research/topics/alt-data-behavioral.md` → Congressional trading (Wei & Zhou 2025: leaders beat matched peers
after taking the role, NBER WP, grade C; Eggers-Hainmueller 2013 and Chen & Sacerdote 2026: average members are
uninformed). Exploration results are labeled exploratory and never deployed directly.

Not run through `research/runner.py`: the signal needs a custom data source (parsed House PTRs) that the
runner's `data:` block can't express. The spec below is the frozen equivalent; code: `scripts/explore_congress.py`
(phases `build` and `map` touch no prices or returns; `study` is run once).

## 1. Hypothesis
Common-stock purchases by House **leaders** (Speaker, floor leaders, whips, Assistant Democratic Leader, and
chairs / ranking members of standing committees, in the Congress in which they traded), bought at the open of
the first session **after the public filing date**, earn a positive abnormal return vs SPY over the next 126
sessions (net of 10 bps round trip), and an all-stock "SPY unless a leader just bought something" portfolio
beats SPY on excess-of-T-bill Sharpe after costs, with alpha that survives market beta, size (IWM−SPY) and
tech (XLK−SPY) exposure. Expected effect if real: CAR₁₂₆ of +1–3 %; all-member purchases ≈ 0.

## 2. Mechanism: who pays us, and why
- Leaders control the agenda and see policy and procurement news early (Wei & Zhou's "power" channel); if their
  purchases embed that information, part of it may still be unpriced when the PTR becomes public (up to 45 days
  after the trade).
- Counterparty: whoever sells the stock at the time of disclosure without the policy information; the edge
  should be small because PTRs are public, widely scraped (Quiver, Capitol Trades, NANC/KRUZ ETFs) and late.
- What kills it: the delay (median lag likely ~2–4 weeks), heavy publicity since 2020, and the fact that much of
  the "Pelosi effect" is mega-cap tech beta (NANC). The factor regression is there to catch exactly that.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence |
|---|---|
| Persistent | Ziobrowski et al. (2004, 2011) found Senate/House outperformance in 1985–2001 data; Eggers-Hainmueller 2013 found none for average members 2004–08 [B]; Wei-Zhou 2025 leaders effect [C, unverified details] |
| Pervasive | Unknown (US only by construction) |
| Robust | Plateau ±25 % on the horizon below |
| Investable | Daily EW rebalancing, top-1000 names only, 5 bps/side; speed limit below |
| Intuitive | §2 |

## 4. Exact spec (frozen)
**Data (step 1).**
- House Clerk bulk index `https://disclosures-clerk.house.gov/public_disc/financial-pdfs/<Y>FD.zip`, Y = 2015–2022
  (the 2012–2014 zips list no PTRs, so the pre-2016 extra window is impossible; Alpaca prices also start 2016-01-04).
  PTR = `FilingType == "P"`; filing (disclosure) date = `FilingDate`; filings dated after 2022-12-31 are never read.
- PDFs `.../ptr-pdfs/<Y>/<DocID>.pdf`; only electronically filed ones (DocID starts with "2") are parsed
  (`data/congress.py::parse_ptr_text`); scanned paper PTRs are a reported coverage gap. A transaction row needs a
  ticker in parentheses; rows marked "Filing status: Deleted" are dropped.
- **Senate eFD is skipped.** Its search requires agreeing in-session to the statement "I understand the prohibitions
  on obtaining and use of financial disclosure reports" (5 U.S.C. app. § 105(c)); an automated agent should not
  accept a legal attestation on the owner's behalf. House-only is a documented limitation.
- Leadership roster: GPO Congressional Directory (govinfo) for the 114th–117th Congresses (packages
  CDIR-2016-02-12, CDIR-2018-07-27, CDIR-2020-07-22, CDIR-2022-10-26): "Officers and Officials of the House" (party
  leadership) and "Standing Committees of the House" (chair; first name of the minority column = ranking member).
  One snapshot per Congress applies to the whole Congress. A trade belongs to the Congress in session on its
  transaction date (filing date if the transaction date is missing or after the filing). Filer ↔ roster match:
  last name + first given-name initial, and same state for committee roles (`congress.leader_roles`).

**Signal.**
- Event = (member, ticker, filing date) with ≥ 1 common-stock purchase (type P; asset type ST or untagged; options
  excluded), de-duplicated. Owner (self / spouse / joint / dependent) is not filtered.
- Universe: the ticker maps to an instrument of the point-in-time Alpaca top-2000 v2 build that trades on the
  decision and entry sessions, with dollar-volume **rank ≤ 1000 at the last month-end ≤ the decision session**.
- Timing: decision at the close of the last session ≤ filing date; **entry at the open of the first session after
  the filing date** (d+1). Events with decision before 2016-01-29 (first month-end with ranks) are dropped.

**Event study.** CAR_h = Σ (r_stock − r_SPY) over sessions 1..h after entry (day 1 = open→close; harness
`backtest/events.py`, stocks cashed out at their last bar), net of 10 bps round trip; mean, median, hit rate,
t-stat clustered by entry month. h ∈ {5, 20, 60, 95, 126, 158, 252}; **primary h = 126**. Groups: leaders
(primary), all members (comparison, expected ≈ 0), non-leaders, party leaders only, committee-only leaders.
Leaders − non-leaders difference (clustered). Sensitivity: entry 2 sessions later. Per-year table. Horizons that
would need a session after 2022-12-30 are dropped (never truncated into 2023).

**Portfolio.** Daily decision weights: equal weight over every distinct instrument with a leader event whose
window covers the decision row (rows p … p+H−1, p = decision session), else 100 % SPY. Filled at the next open by
`run_vector_backtest` (band 0.002), 5 bps per side (= 10 bps round trip), stress 10 bps per side. SPY buy-and-hold
(total-return patched) over the same dates from the 2016-01-29 close to 2022-12-30. Delisting haircut 30 % as in
other top-N studies. Comparison: the same portfolio on all members' events.

| Parameter | Value | Source |
|---|---|---|
| H (holding sessions) | 126 | 6-month horizon of the insider-trading literature (Lakonishok & Lee, RFS 2001); congressional studies use 6–12 months (Ziobrowski et al. 255 days, reported as h = 252) |
| Top-N universe | 1000 | fixed by the brief (point-in-time top-1000), not tuned |
| Costs | 5 bps/side | CLAUDE.md §6 minimum; stress 10 bps/side |

Free parameters: **1** (H).

## 5. Plateau
H at 95 and 158 (×0.75, ×1.25), leaders, 5 bps/side; both logged. Pass needs both neighbours' PSR(excess) ≥ 0.70.

## 6. Primary metrics
Event study: leaders' net CAR₁₂₆ and its month-clustered t. Portfolio: PSR of daily (portfolio − SPY).
Secondary: excess-of-T-bill Sharpe vs SPY's, CAGR, max drawdown, per-year table, beta, and the 3-factor
alpha (daily OLS of r − rf on SPY − rf, IWM − SPY, XLK − SPY; Newey-West 5 lags), also CAPM alpha/beta.

## 7. Bars ("promising" = every bar holds; decided now)
1. Leaders' mean net CAR₁₂₆ > 0 with clustered t ≥ 2.0.
2. Leaders − non-leaders CAR₁₂₆ > 0 (point estimate; the leader-specific claim).
3. PSR(portfolio − SPY) ≥ 0.80 (H = 126, 5 bps/side).
4. DSR > 0.95 with N = the full registry.
5. Hansen SPA (excess vs SPY) over {H95, H126, H158}: p(SPA_c) ≤ 0.10.
6. Carver speed limit at 10 bps, excess basis.
7. Excess-of-T-bill Sharpe > SPY's at 10 bps/side (20 bps round trip).
8. 3-factor alpha > 0 with NW t ≥ 2.0.
9. Plateau: both neighbours' PSR(excess) ≥ 0.70.

A pass earns only a new CONFIRMATION pre-registration (which would also need the Senate data question and a
legal answer on § 105(c) "commercial purpose" before any live use). A fail is recorded as such; nothing is retuned.

## 8. Windows
DEV only: filings 2016-01-29 → 2022-12-30. No PRE_DEV window exists (no PTRs in the 2012–2014 index; no Alpaca
stock prices before 2016). Holdout (2023+) is not touched.

## 9. Track
Exploration.

## 10. Trial accounting
Registry rows (`research/trials.csv`): leaders H126 @5 (exploration), H95 @5, H158 @5 (plateau, exploration),
leaders H126 @10 (stress), all-members H126 @5 (exploration), leaders H126 lag+2 @5 (exploration, sensitivity),
and one descriptive event-study row without returns: **7 rows**, all logged whatever the result.

## Amendment A (2026-11-01, before any return was computed)
Found while testing the `map` phase on a partial PDF download (counts only; no prices beyond "does the instrument
trade on this date", no returns):
1. **Start date.** The top-2000 v2 build's dollar-volume ranks are empty at the 2016-01-29 and 2016-02-29
   month-ends (60-session median needs history); the first ranked month-end is **2016-03-31**. The rule in §4
   ("events with decision before the first month-end with ranks are dropped") is unchanged; its date was wrong.
   Event study and portfolios start at the 2016-03-31 decision close; SPY over the same dates.
2. **Historical tickers.** Alpaca instruments carry the current symbol (FB's history is under META, UTX's under
   RTX~20200402). A PTR ticker that matches no trading instrument is mapped through its issuer CIK on that date in
   the EDGAR Form 3/4/5 ticker history (`data/delisted.py` table, ±30/180-day slack) and the top-2000 v2
   instrument → CIK map (`congress.resolve_instrument`). Mapping only; nothing else changes.
