# Freakonomics-style incentive and linkage edges

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none for the academic findings (re-check yearly); HUD data access 2027-01-31 if ever needed
> **Grade summary:** B (single peer-reviewed studies, no independent OOS replication); our tests all FAILED
> **Related slots:** none (exploration only)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Freakonomics-style incentive and linkage edges (exploration scouting)" and "Freakonomics-style edges: geographic lead-lag (item 4)" (item 4 of the first list is the second entry).

## Freakonomics-style incentive and linkage edges (exploration scouting)

**Written:** 2026-10-31 (the scouting commit e0a8fe0 added only the index link; this body was
reconstructed from that round's brief, no new web search) · re-check yearly. The idea: look at what
people are paid to do or can't help doing, not what they say. Each item is one cheap,
pre-registered exploration trial.

**Exploration list:**
1. **Hidden text-peer lead-lag** (Hoberg & Phillips text-based network industries; Cohen & Frazzini
   2008 customer momentum; Menzly & Ozbas 2010; Lee, Sun, Wang & Zhang 2019 technology links) [A/B].
   10-K Item 1 product descriptions find rivals that SIC codes miss. Investors who sort by
   industry code under-react to news at those hidden peers. → **X1, tested 2026-10-31: ❌ FAIL.**
2. **Hype "talk without walk" veto** (Cooper, Dimitrov & Rau 2001 dot-com name changes; Cheng et
   al. 2019 blockchain pivots; SEC "AI-washing" cases 2024). A buzzword surge in the 10-K
   without matching R&D and capex is cheap talk, catering to attention. Use it as a veto on
   the long book. → **X2, tested: ❌ FAIL (wrong sign).** ✎ Audit 2026-11: Cheng-De Franco-Jiang-Lin
   is *Management Science* 65(12) 2019 [B]; its blockchain pop **mostly reverses within 30 days**
   rather than drifting down, which fits the wrong sign we found.
3. **Opportunistic-only insider buys** (Cohen, Malloy & Pomorski JF 2012). Drop "routine"
   insiders, who trade in the same month every year. Opportunistic trades carry the
   information, and cluster buys add confirmation (opportunistic-only: 82 bp/month value-weighted,
   routine ≈ 0) [A−]. → **X3, tested: ❌ FAIL.**
4. Geographic lead-lag (Parsons-Sabbatucci-Titman RFS 2020). ✎ Audit 2026-11: was "Not tested"; it was →
   **FR-X4, tested 2026-10-31: ❌ FAIL** (IC t 1.69; see the geographic lead-lag entry).
5. Friday or after-hours 8-K bad-news veto (DellaVigna & Pollet JF 2009: Friday **earnings**
   announcements get ≈ 15% less immediate and ≈ 70% more delayed response, 1984–2006 [B]; ✎ the paper
   covers earnings only, not all 8-Ks; a selection-bias critique exists, Michaely-Rubin-Vedrashko JFE 2016,
   not re-read). Not tested.

**Status:** items 1–3 failed in our large-cap DEV window (see *Our backtest results →
Freakonomics round 1*); item 4 failed as FR-X4. Item 5 remains in the backlog. Sources: Hoberg & Phillips (JPE 2016;
"Text-Based Industry Momentum", JFQA 2018); Cohen & Frazzini (JF 2008); Menzly & Ozbas (JF
2010); Cohen, Malloy & Pomorski (JF 2012); Cooper, Dimitrov & Rau (JF 2001); DellaVigna & Pollet
(JF 2009). Primary links: [Cohen-Malloy-Pomorski](https://www.nber.org/papers/w16454) ·
[DellaVigna-Pollet](https://www.nber.org/papers/w11683) ·
[Cheng et al.](https://ideas.repec.org/a/inm/ormnsc/v65y2019i12p5901-5913.html).

## Freakonomics-style edges: geographic lead-lag (item 4)

**Researched:** 2026-10-31 (this entry covers exploration item 4, geographic lead-lag; items 1–3 are
pre-registered in `research/prereg/explore_freakonomics_r1.md` and get their own entries) · no
re-verify date (academic findings; the HUD access note below is time-sensitive, re-check by
2027-01-31 if HUD data is ever needed).

The scouting round's exploration list (task brief; this section's body was missing when its index
link was committed, so it's reconstructed here): 1 text-peer lead-lag, 2 hype "talk without walk"
veto, 3 opportunistic insiders, 4 geographic lead-lag, 5 Friday-8-K veto. One pre-registered
exploration trial each, never deployable directly.

### Item 4: geographic lead-lag (Parsons, Sabbatucci & Titman, RFS 2020)
- **Finding:** firms headquartered in the same city but in *different sectors* show a return lead-lag;
  a long-short on it earns ~5–6%/yr risk-adjusted, about half the industry lead-lag effect
  (Audit 2026-11: confirmed on the RFS abstract [B]; no independent out-of-sample replication found). Unlike
  industry lead-lag (strongest in small, thinly traded, low-coverage stocks), the geographic effect is
  *unrelated* to those investor-scrutiny proxies, which is why it looked promising for a large-cap
  universe. Proposed mechanism: analysts and investors are organized by sector, not region (analysts
  common to the leader and the lagger matter, whatever the total coverage).
- **Free data route (built, `data/geo.py`):** HQ = business address in each 10-K's SEC header
  (`<acc>-index-headers.html` / `.hdr.sgml`; address and assigned SIC as of the filing date, so it's
  point-in-time and catches HQ moves). ZIP → CBSA from US Census public-domain files: 2020 ZCTA–county
  relationship, Vintage 2021 CBSA population estimates (March 2020 OMB delineation), 2020
  place-by-county. HUD's USPS ZIP–CBSA crosswalk now sits behind an account/API token (plain download
  returned an empty HTTP 202 on 2026-10-31), so it isn't used. EDGAR address state code `X1` means
  "UNITED STATES"; other non-state codes are countries or provinces (e.g. `2Q` is the *country*
  Georgia, `L2` Ireland, `D0` Bermuda).
- **Our test (DEV, exploration): ❌ FAIL.** IC +0.017, Newey-West t 1.69 vs the 2.0 bar; Q5 − Q1
  ≈ +7.9%/yr gross (t 2.2, descriptive); top quintile Sharpe 0.77 vs SPY 0.69 at 5 bps, but the
  excess speed limit fails and the edge sits mostly in 2020 Bay Area holdings. Details: Our backtest
  results → FR-X4.
- **What it means for the bot:** not a standalone signal at top-500 breadth. With ~19 metros carrying
  the signal, the cross-section has few independent bets, and in tech-heavy metros "different SIC-2"
  peers are still mostly tech (San Jose members are 94% SIC-2 35/36/38/48/73), so part of the
  "geographic" signal is sector co-movement. Worth revisiting only as a *new* hypothesis with a much
  wider peer pool (top-1000+) and a coarser sector exclusion (e.g. same GICS / Fama-French 12 sector).

Sources: [IDEAS/RePEc entry, RFS 33(10) 4721–4770](https://ideas.repec.org/a/oup/rfinst/v33y2020i10p4721-4770..html) ·
[RFS DOI 10.1093/rfs/hhz145](https://doi.org/10.1093/rfs/hhz145) ·
[SEC EDGAR state and country codes](https://www.sec.gov/submit-filings/filer-support-resources/edgar-state-country-codes) ·
[Census 2020 ZCTA–county relationship](https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt) ·
[Census Vintage 2021 CBSA estimates](https://www2.census.gov/programs-surveys/popest/datasets/2020-2021/metro/totals/cbsa-est2021-alldata.csv) ·
[Census 2020 places by county](https://www2.census.gov/geo/docs/reference/codes2020/national_place_by_county2020.txt) ·
[HUD USPS crosswalk (token required)](https://www.huduser.gov/portal/datasets/usps_crosswalk.html)
