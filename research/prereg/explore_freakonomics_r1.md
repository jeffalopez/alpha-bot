# Pre-registration: FR1 X1 `text_peer_leadlag`, X2 `hype_veto`, X3 `opp_insider_cluster` (EXPLORATION track)

Registered: 2026-10-31, before any results. Results seen so far for these ideas: **none against
returns.** No forward return, IC, CAR or backtest of any X1–X3 signal has been computed. Item 1
(Business) text has not been extracted yet; capex has never been read from XBRL; the routine-trader
flag has never been used in a signal. Known context (not evidence for these ideas): DEV has seen A1
`quality_core` (round 1), the Lazy Prices 10-K signal (R4-1 FAIL: IC ≈ 0.01, overlay +0.02 Sharpe) and
the A2/A3 composites that include the all-trades insider count. That's why all three are
**exploration**: one run each, never deployable directly.

Source of the specs: the task brief for this round (RESEARCH.md → *Freakonomics-style incentive and
linkage edges*, exploration list items 1–3; that section's body was missing from RESEARCH.md at
registration time, only its index link was committed, so the brief is the spec of record and the
section is (re)written with the results).

Common setup (all three):
- **Universe:** `load_universe(500, tag="v2")` (point-in-time top 500 by 60-session median dollar
  volume, price > $5, EDGAR-augmented), DEV clip 2016-01-01 → 2022-12-31 (`research.clip_to_dev`),
  delisting haircut −30% on bad delistings as A1 (`apply_delisting_haircut`).
- **Timing:** decision at the close of each month-end session, fill at the next open (vector engine).
  ICs use `validation.cross_sectional_ic(entry="next")` (open after decision k → open after k+1),
  `min_names = 20`, universe = month-end members.
- **IC t-statistic:** Newey-West with **3 lags** (`validation.newey_west_t`; ⌊4·(T/100)^(2/9)⌋ = 3 for
  T ≈ 80 months), plus the naive t. Mean, hit rate, by-year are reported.
- **Costs:** 5 bps base; 10 and 20 bps logged as `kind="stress"`. SPY buy-and-hold over the same dates.
- **Holdout:** never touched. Text and insider data are ≤ 2022 by hard guard; XBRL facts are taken only
  from 10-K accessions filed ≤ 2022-12-31.
- **Free parameters:** each idea has ≤ 3, set below to literature or house defaults, never estimated.
- **Reported, not bars (exploration):** DSR with N = full registry, Hansen SPA vs SPY over the idea's
  rows (excess, B = 5,000), Harvey-Liu haircut, per-year table. Promotion of anything would need a new
  confirmation pre-registration with plateau neighbors.

---

## X1 — Hidden text-peer lead-lag (Hoberg-Phillips style)

### 1. Hypothesis
Over the v2 top-500, a firm whose **text-based product-market peers outside its own SIC-2 industry**
rose last month while it did not will catch up: signal `s = Σ_j w_j r_j / Σ_j w_j − r_i` (past-month
returns, w = Item 1 TF-IDF cosine) has a positive 1-month Spearman IC (≈ +0.01 to +0.03) and the top
quintile beats SPY after costs.

### 2. Mechanism
- **Story:** limited attention to economic links that standard industry codes hide (Cohen & Frazzini
  2008 customer momentum; Menzly & Ozbas 2010 supply-chain lead-lag; Hoberg & Phillips 2016/2018
  text-based network industries and "Text-Based Industry Momentum", JFQA 2018: momentum in TNIC peers
  that are *not* SIC peers is the stronger, slower-diffusing part; Lee, Sun, Wang & Zhang 2019
  technology links). News about a hidden peer is under-reacted to by investors who sort by SIC.
- **Other side:** investors and analysts covering by SIC/GICS who don't map cross-industry rivals.
- **What would kill it:** post-publication arbitrage (TNIC data are public since ~2016), a
  large-cap-only universe (faster diffusion), and the own-return term being a short-term reversal bet
  that costs turnover.

### 3. Berkin-Swedroe
| Criterion | Evidence |
|---|---|
| Persistent | Hoberg-Phillips 2018: 1996–2012 TNIC momentum; Menzly-Ozbas 1986–2005 |
| Pervasive | Lead-lag across industries/sizes in all three papers (stronger in small caps) |
| Robust | Works for customer, supplier, tech and text links; one definition here, no sweep |
| Investable | Monthly signal, but high turnover (1-month returns): speed limit is a bar |
| Intuitive | Inattention to non-obvious links (§2) |

### 4. Exact spec (frozen)
- **Text:** Item 1 (Business) of each cached 10-K (`data/filing_text.py`, TEXT_VERSION 6 adds an Item 1
  rule: "Item 1. Business" → next "Item 1A/1B/2" header, longest-span rule; heading fallback "Business"
  → "Risk Factors/Unresolved Staff Comments/Properties"; min 500 words). Tokens = `filing_text.tokenize`
  (lowercase words ≥ 2 letters, stop words dropped). Only natively extracted Item 1s are used
  (`method != "fallback_full"`), for both the focal firm and candidates.
- **Peers (per focal 10-K):** candidates = every other CIK chain's latest native Item 1 accepted
  **strictly before** the focal 10-K's acceptance and at most 456 days old. Excluded: the same chain,
  any candidate with the **same 2-digit SIC** as the focal firm, and any candidate or focal firm with no
  SIC (SIC = `stock_inputs` meta, today's code). TF-IDF with IDF fitted on **all native Item 1 docs
  accepted strictly before the focal one** (smoothed `ln((1+N)/(1+df)) + 1`, raw term counts). Peers =
  top 10 by cosine; weights w_j = cosine.
- **Validity:** a focal firm's peer set is usable from its acceptance date (New York) + 1 day until its
  next 10-K's availability, dropped after 456 days.
- **Signal at month-end d:** r = adjusted close(d) / close(previous month-end) − 1. Peer chain → its
  universe instrument(s) via the ticker → CIK-chain map; the first (sorted) instrument with valid
  closes on both dates is used. `s_i = Σ w_j r_j / Σ w_j − r_i` over peers with a return, needs ≥ 3 such
  peers and a valid own return, else NaN.
- **(a) IC:** 1-month (lag-1) Spearman IC of `s` over month-end members. NW t (3 lags).
- **(b) Portfolio:** at each month-end, universe members with a signal are ranked (pct, average ties).
  Enter if pct rank > 0.80 (top quintile); a held name stays while pct rank > 0.60 (top 40%) and it's a
  member with a signal (the 50/100 buffer of A1, translated to quintiles: exit threshold = 2× the entry
  fraction). Equal weight, 10% cap, fully invested in the held names, monthly.
- **Descriptive (not a bar, logged):** ICs of the two components separately (peer term `Σ w r / Σ w`
  alone, and `−r_i` alone) to show whether any IC comes from peers or from own-stock reversal.

| Parameter | Value | Source |
|---|---|---|
| Peers per firm | 10 | Hoberg-Phillips TNIC calibrated to SIC-3 granularity (~10 peers per firm) |
| Return window | 1 month | Cohen-Frazzini 2008, Menzly-Ozbas 2010, Hoberg-Phillips 2018 (monthly) |
| Entry / exit fractions | 0.20 / 0.40 | quintile sorts in the papers; A1's 50/100 buffer ratio |

- Code: `strategies/freakonomics.py::TextPeerLeadLag` (`text_peer_leadlag`); runner
  `scripts/explore_freakonomics_r1.py x1`.

### 7. Pass bars (all must hold)
- IC: mean 1-month IC > 0 and NW t ≥ 2.0. A significantly negative IC is a FAIL.
- Portfolio at 5 bps: PSR(daily excess vs SPY) ≥ 0.80.
- Carver speed limit, excess basis, 10 bps: PASS.

---

## X2 — Hype "talk without walk" veto

### 1. Hypothesis
Firms whose 10-K buzzword density jumps the most year over year (top decile) **while** their real
investment (R&D + capex) grows less than the median firm's are "talking without walking"; they
underperform the rest of the universe over the next 12 months (calendar-time flagged − unflagged
spread < 0, ≈ −2 to −5%/yr), and vetoing them from A1 `quality_core` raises its Sharpe.

### 2. Mechanism
- **Story:** managers with equity incentives (option vesting, issuance, insider sales) cater to
  investor attention with fashionable language (Cooper, Dimitrov & Rau 2001 dot-com name changes; Cheng
  et al. 2019 / Sharma et al. 2020 "blockchain" pivots that reversed; SEC "AI-washing" enforcement 2024).
  Talk that isn't backed by spending is cheap talk; the price premium it buys reverses as fundamentals
  fail to follow (Freakonomics: look at what people *do*, not what they *say*).
- **Other side:** attention-driven buyers reacting to narratives (retail, thematic funds).
- **What would kill it:** buzzwords that reflect genuine strategy shifts financed off-balance-sheet
  (acquisitions, opex), large-cap firms being better monitored, and few flagged names in a top-500.

### 3. Berkin-Swedroe
| Criterion | Evidence |
|---|---|
| Persistent | Dot-com 1998–99 and blockchain 2017–18 episodes both reversed (CDR 2001; Cheng et al. 2019) |
| Pervasive | Episodic, theme-dependent; untested broadly. A weak point, hence exploration |
| Robust | One frozen lexicon, one cut; no sweep |
| Investable | Annual signal, veto only: tiny turnover impact |
| Intuitive | Cheap talk vs costly action (§2) |

### 4. Exact spec (frozen)
- **Lexicon (frozen, 44 phrases, SHA-256 of the sorted, newline-joined list =
  `0f6e20da87a53606c26aac1dce6b440a1e3b40db710bda590d26c9afb5b4d619`):**
  artificial intelligence · machine learning · deep learning · neural network · neural networks ·
  generative ai · ai · predictive analytics · big data · data analytics · cloud based · cloud computing ·
  software as a service · internet of things · iot · digital transformation · digitalization ·
  digitization · omnichannel · blockchain · distributed ledger · cryptocurrency · cryptocurrencies ·
  bitcoin · metaverse · web3 · nft · nfts · disruptive · game changing · game changer · cutting edge ·
  next generation · revolutionary · transformative · transformational · paradigm shift · breakthrough ·
  state of the art · world class · best in class · innovation · innovations · innovative.
  Matching: text lowercased, hyphens/slashes → spaces, whitespace collapsed; one regex alternation
  (longest phrase first) with word boundaries, non-overlapping matches counted.
- **Density** = 10,000 × matches / words over the concatenation of Items 1, 1A and 7. Δ = density(this
  10-K) − density(prior-year 10-K of the same chain, 270–450 days earlier, `filing_text.match_priors`),
  computed only over the sections natively extracted in **both** years (at least one of Item 1 or
  Item 7 among them), else NaN.
- **Investment growth** (from XBRL `companyfacts`, the 10-K's **own** accession): I = R&D + capex for
  the latest annual period (340–390 days) and the annual period ending 1 year (±10 days) earlier, both
  as reported in that 10-K. R&D tags = `edgar.DURATION_METRICS["rnd"]` (missing → 0); capex tags =
  `PaymentsToAcquirePropertyPlantAndEquipment`, then `PaymentsToAcquireProductiveAssets` (required in
  both years). g = ln(I_t / I_{t−1}), needs both > 0, else NaN.
- **Point-in-time:** Δ and g of a 10-K are usable from acceptance (New York) + 1 day, for **365 days**
  or until the chain's next 10-K, whichever comes first.
- **Flag at month-end d:** among members with non-NaN Δ, pct rank of Δ > 0.90 (top decile) **and**
  Δ > 0, **and** among members with non-NaN g, pct rank of g ≤ 0.50 (below median). Missing g or Δ →
  not flagged.
- **(a) CAR test:** monthly calendar-time portfolios: equal-weight next-month return (next-open entry)
  of flagged members minus unflagged members (members with a non-NaN Δ). Because a flag stays on for 12
  months, the mean monthly spread × 12 is the 12-month CAR of flagged vs unflagged; t = NW (3 lags).
  Descriptive: event-level mean 12-month market-adjusted CAR (open after availability → 252 sessions
  later, minus SPY) for flagged vs unflagged 10-Ks whose window ends inside DEV.
- **(b) Veto:** A1 `quality_core` exactly as round 1 (v2 panels, 50 names, buffer 50/100, 10% cap,
  monthly) with flagged names' composite set to NaN (can't enter; held ones are sold). Comparator: plain
  A1 on identical data (an identical spec to R4-1's A1-on-v2 comparator, so logged `kind="rerun"`).

| Parameter | Value | Source |
|---|---|---|
| Δ cut | top decile | standard decile sort; brief |
| Investment cut | below median | brief ("below-median growth") |
| Flag life | 365 days | 12-month CAR horizon (brief); annual 10-K cycle |

- Code: `strategies/freakonomics.py::QualityCoreHypeVeto` (`quality_core_hype_veto`), hype data in
  `data/hype_text.py`; runner `scripts/explore_freakonomics_r1.py x2`.

### 7. Pass bars (both must hold)
- (a) mean monthly flagged − unflagged spread < 0 with NW t ≤ −2.0.
- (b) Sharpe(veto) − Sharpe(A1) ≥ 0.05 at 10 bps **and** PSR(daily veto − A1) at 10 bps ≥ 0.80.

---

## X3 — Opportunistic-only insider cluster buys (Cohen-Malloy-Pomorski)

### 1. Hypothesis
Dropping **routine** insiders (those who traded in the same calendar month in each of the 3 prior
years) from the insider purchase signal raises its 1-month IC above the existing all-trades score, and
a long-only portfolio of names with **opportunistic cluster buys** (≥ 2 distinct opportunistic buyers
within 30 days), held 3 months, beats SPY after costs.

### 2. Mechanism
- **Story:** Cohen, Malloy & Pomorski (JF 2012): routine trades (calendar-driven: bonuses, liquidity,
  diversification) carry no information; opportunistic trades predict returns (≈ 82 bps/month
  value-weighted long-short) and news. Cluster buys add confirmation (several insiders spending their
  own money).
- **Other side:** sellers to insiders who know less; the market under-reacts to Form 4 filings.
- **What would kill it:** our large-cap universe (insider buying is rare and less informative in big
  firms), publication decay, and few events (thin portfolio, idiosyncratic risk).

### 3. Berkin-Swedroe
| Criterion | Evidence |
|---|---|
| Persistent | CMP 2012: 1989–2007; Lakonishok-Lee 2001; Seyhun 1986 |
| Pervasive | Stronger in small caps; present across industries |
| Robust | Routine definition is CMP's; cluster rule is `edgar.insider_buy_signal`'s default |
| Investable | Event-driven, monthly; turnover checked by the speed limit |
| Intuitive | Information vs liquidity trading (§2) |

### 4. Exact spec (frozen)
- **Trades:** `edgar.load_insider_trades(start_year=2012, end_year=2022)` (SEC Insider Transactions
  Data Sets; 2012 start so every trade from 2015 on has the 3 prior years `edgar.flag_routine` needs),
  Form 4 code P, 10b5-1 plan trades excluded. **Opportunistic** = `routine == False`. Trades are keyed
  by **filing date**, usable from filing date + 1 day. Instrument ↔ issuer CIK via the same
  `stock_inputs` map and `edgar.cik_history` as the existing `insider` signal.
- **Scores at month-end d (cutoff = d − 1 day):** opportunistic score = distinct opportunistic buyers
  with filings in (cutoff − 90 d, cutoff]; existing all-trades score = the `stock_inputs` `insider`
  panel (distinct non-10b5-1 buyers, same window), recomputed by the same function on the same trades.
- **(a) IC:** 1-month Spearman IC of both scores over month-end members (NW t, 3 lags), plus the
  monthly IC difference (opportunistic − all) with its NW t.
- **(b) Portfolio:** opportunistic cluster at decision k = ≥ 2 distinct opportunistic buyers with
  filings in (cutoff − 30 d, cutoff]. Held at decisions k, k+1, k+2 (3 months) while a universe member
  with prices. Equal weight, 10% cap per name; **weight not allocated to names goes to SPY** (so the
  portfolio is always fully invested and its excess over SPY is the picks' contribution). Monthly.

| Parameter | Value | Source |
|---|---|---|
| Score window | 90 days | house `insider` signal (`stock_inputs.insider_panel`) |
| Cluster rule | ≥ 2 buyers / 30 days | `edgar.insider_buy_signal` defaults |
| Holding | 3 months | CMP 2012 / Lakonishok-Lee horizons |

- Code: `strategies/freakonomics.py::OppInsiderCluster` (`opp_insider_cluster`); runner
  `scripts/explore_freakonomics_r1.py x3`.

### 7. Pass bars (all must hold)
- IC: opportunistic mean IC > 0 with NW t ≥ 2.0, **and** opportunistic mean IC > all-trades mean IC.
- Portfolio at 5 bps: PSR(daily excess vs SPY) ≥ 0.80.
- Carver speed limit, excess basis, 10 bps: PASS.

---

## 5. Plateau test
**None, deliberately**, for all three (exploration, one spec each). A pass leads to a confirmation
pre-registration with ±25% neighbors; it is not itself evidence for deployment.

## 6. Primary metrics
X1: NW t of the 1-month IC; PSR(excess vs SPY) of the portfolio. X2: NW t of the flagged − unflagged
spread; ΔSharpe and PSR(diff) of the veto at 10 bps. X3: NW t of the opportunistic IC and its excess over
the all-trades IC; PSR(excess vs SPY) of the portfolio.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 only. No PRE_DEV (text starts 2013; no pre-2016 top-500 panels).
- **Holdout:** not touched.

## 9. Track
Exploration. Never deployable directly.

## 10. Trial accounting
Registry rows expected: **14 trials + 3 reruns**, all `kind="exploration"` except 10/20 bps rows
(`stress`) and the A1 comparator (`rerun`).
- X1: IC (1, no Sharpe), components IC (1, descriptive, no Sharpe), portfolio @5 (1) + @10/@20 (2) = 5.
- X2: CAR test (1, no Sharpe), veto @5 (1) + @10/@20 (2) = 4; A1 comparator @5/10/20 = 3 reruns.
- X3: opportunistic IC (1), all-trades IC (1), portfolio @5 (1) + @10/@20 (2) = 5.
Total = 5 + 4 + 5 = **14 trials** + 3 reruns.
Each runs once; an identical re-run is `kind="rerun"`.
