# Cross-source data check 2026-11: Alpaca SIP vs Yahoo

**Date:** 2026-11-01 · **By:** Claude (campaign agent C11) · **Re-verify by:** 2027-05-01 (or after any loader change)
**Code:** `src/alpha_bot/data/crosscheck.py`, `scripts/data_crosscheck.py` (`dev`, `live`, `scan`),
daily monitor check `src/alpha_bot/monitor/crosscheck.py`. **Data:** read-only Alpaca market-data and
corporate-actions calls (slot1 keys), Yahoo chart API. No orders. Research data was compared on DEV only
(2016-01-04 → 2022-12-31); the "live" check used the last 30 sessions (2026-09-21 → 2026-10-30) for data
quality only, no strategy statistics.

## Plain-English summary

1. **Today's data is clean.** Over the last 30 sessions, all 195 symbols the slots trade or could trade
   (every slot ETF, the research ETFs, 150 large/mid/small stocks) agree with Yahoo to within 0.33% on every
   one of 5,850 symbol-days, and the median gap is effectively zero. Nothing found affects Monday's runs.
2. **Alpaca's daily close is sometimes a bad print, not the official close.** Root cause found for the
   known EWA 2019-03-06 defect and for most March-2020 gaps: Alpaca builds the daily bar's close from the
   last trade it receives, and that includes off-exchange (FINRA TRF, ADF) prints reported at 16:00–16:08
   that are not "last-sale eligible" (EWA: a "price variation" trade, condition H, 10% away; SPY 2020-03-12:
   a 16:07 TRF print at 255.24, a price from 09:04, against an official close of 248.11). One bad close
   makes two opposite daily-return errors. 33% of all level flags are in March 2020.
3. **Alpaca's adjusted bars ignore spin-offs** (XLF/XLRE 2016-09-19 −17.8%, PFE/Viatris, MRK/Organon,
   IBM/Kyndryl, BDX/Embecta, BGC/Newmark −38%), even when Alpaca's own corporate-actions feed lists the
   spin-off. `universe.reconcile_adjusted` only catches moves beyond −40% / +70%, so smaller ones stay in the
   stock research panels as fake one-day losses. See the scan section for how many.
4. **Dividends:** Alpaca misses some (SPY ×2 already patched; most sector SPDRs 2016-03-18; bond ETFs
   2016-08-01; ADRs like VALE and BBVA), and applies some twice (DBC 2018-12-24/26, XLF 2016). Yahoo is not
   perfect either: it lacks dividends for BGC and AAMI (BrightSphere), and our own adjustment over-counts
   AT&T's dividends before the 2022 WarnerMedia spin-off (Yahoo treats the spin-off as a split but leaves
   the dividend amounts unscaled).
5. **Research impact:** the ETF research (rounds 3–7, 265 registry rows on Yahoo/longhist or deephist) used Yahoo, which is clean for
   the traded ETFs, so it's unaffected. The Alpaca stock panels (A1, R2-1, SM-1, Lazy Prices, 13F, E13D,
   wiki) carry the spin-off and late-print defects; they are listed for review in ISSUES.md, not re-run.
6. A new LOG-tier monitor check (2.9 s for 100 held names in a real run) compares each slot's held symbols with Yahoo after every close and
   records any > 0.5% gap. It never blocks trading and shows up in the weekly digest.

## Method

For each symbol, `crosscheck.symbol_report` compares:

- **Returns:** daily close-to-close total returns on the dates both sources have; a day is flagged when
  they differ by more than 0.5 percentage points.
- **Levels:** Alpaca split-adjusted closes (`bulk_split`) vs Yahoo split-adjusted closes, normalized by the
  21-session rolling median ratio; flagged above 0.5%. This catches one-off bad prints.
- **Missing days** both ways, inside the overlap only (Alpaca zero-volume filler bars dropped first).
- **Distributions:** every Yahoo ex-date checked against Alpaca's own adjustment step (adjusted / raw) with
  `benchmark.patch_missing_distributions` (applied / missing / misdated / ambiguous).
- Each return flag gets a likely cause: `close_mismatch` (a level flag that day or the day before),
  `split`, `distribution` (within one session of a Yahoo ex-date) or `unexplained`.

Alpaca side = what research actually read: `bulk_all` adjusted bars after our split repair (ETFs) and the
research universe panel's close after `reconcile_adjusted` (stocks; `universe_top500v2`, else
`universe_top2000v2`). Yahoo side = `longhist.total_return_bars` (Yahoo split-adjusted close plus our
dividend adjustment, clipped at 2022-12-31), the series the ETF research used.

Symbols: all 14 slot ETFs (slots 1, 4, 5, 7, 8, 9 and the virtual tests: SPY BIL EFA IEF TLT GLD DBC UPRO
EFO TYD TMF UGL QQQ IWM), 31 research ETFs (rounds 3–5 and the country gate), and 150 stocks: the 60 largest
research top-500 names by DEV dollar volume (members > 95% of DEV), 40 random names from today's live
top-500 universe (slot2/slot3) and 50 from today's live rank 501–2000 band (slot6), seed 0.

Where the sources disagree, the tie-break is a third look: Alpaca's raw bars and trades, Alpaca's
corporate-actions feed, and the economic event (spin-off ratio, dividend amount).

Files: `data_crosscheck_2026-11_dev_{summary,distributions}.csv`, `…_scan_{extreme,spinoffs}.csv` (this folder; returns and
yields only). Rows with price levels (`…_dev_flags.csv`, `…_live_rows.csv`) are in the gitignored
`~/alpha-bot/data/cache/crosscheck_results/` (Yahoo data is never committed).

## Results: live check (last 30 sessions)

| Symbols | Symbol-days | > 0.5% | Max gap | Median gap |
|---|---|---|---|---|
| 195 | 5,850 | **0** | 0.33% | ~0 bp |

Levels compared on the adjusted basis (Alpaca `adjustment=all` close vs Yahoo adjclose, both as of
2026-10-30) plus the daily adjusted return. (A first pass compared Alpaca's adjusted close with Yahoo's
*raw* close and flagged 209 symbol-days, all exactly the size of a dividend paid since; that was the
comparison basis, not the data, and `window_check` now uses adjclose. The daily monitor compares today's
bar, where adjusted = raw.)

## Results: ETFs on DEV

| Symbol | Return flags | Worst day (bp) | CAGR Alpaca − Yahoo (bp/yr) | Verdict |
|---|---|---|---|---|
| SPY | 7 | 269 (2020-03-13) | −15.4 | 2 missing dividends (patched in research since 10-31) + 5 late-print days, Mar 2020 |
| BIL | 0 | 3 | −0.3 | clean (2017 split repaired) |
| EFA, GLD, IWM | 2–5 | 140–321 | ~0 | late prints, Mar 2020 only |
| IEF, TLT | 0 | 14–18 | −2.0 / −2.7 | one missed 2016-08-01 dividend each |
| DBC | 1 | 139 (2018-12-26) | **+21.4** | dividend applied twice (feed lists it 12-24 and 12-26) |
| UPRO | 9 | 1,318 (2020-03-13) | +1.1 | late prints: 2020-03-12 Alpaca close 31.49 vs last regular trade 28.34 |
| TMF | 3 | 209 | **−25.4** | 2020-12-10 distribution (3.9%) only half applied |
| EFO, TYD | 250 / 91 | 793 / 234 | ~0 | illiquid (~1k shares/day): 178/181 days with no Alpaca bar; stale last trades vs Yahoo's close |
| UGL, QQQ | 0 | 11–18 | +0.3 / +5.4 | clean (QQQ 2022-09-19 dividend over-applied, tiny) |
| **XLF** | 11 | **1,844 (2016-09-19)** | **−282** | XLRE spin-off ignored (−17.8% fake day); 2016 dividends applied 2–4× |
| **EWA** | 4 | **990 (2019-03-06)** | +0.1 | bad print: 16:00:00.58 TRF trade at 23.52, condition H (price variation); real close 21.41 |
| Other research ETFs (AGG … EWD) | 0–9 | ≤ 957 | −12 … +4 | late prints Mar 2020; missed 2016-03-18 (sector SPDRs) and 2016-08-01 (bond ETFs) dividends |

No missing days in either source except EFO and TYD.

### Root causes

**Late off-exchange prints set Alpaca's close (EWA, SPY, GLD, UPRO, sector ETFs, many stocks).** Alpaca
trades API (SIP), read-only probes:

| Symbol, day | Alpaca daily close | Last regular-hours minute | Trade that set the close |
|---|---|---|---|
| EWA 2019-03-06 | 23.52 | 21.42 | 16:00:00.58 FINRA TRF (`x=T`), 38,232 sh, condition `H` (price variation) |
| SPY 2020-03-12 | 255.24 | 248.10 | 16:07:10.9 TRF prints at 255.24 (condition `F`), a price last seen at 09:04 |
| SPY 2020-03-18 | 235.69 | 241.01 | 16:07:11.8 TRF prints |
| GLD 2020-03-16 | 137.56 | 141.96 | 16:07:12 ADF (`x=D`) prints |

These late reports carry conditions that the consolidated tape doesn't use to update the last sale, but
Alpaca's daily bar does. Yahoo uses the listing exchange's official close. Effect: a fake move on day t and
the reverse on t+1; no level drift, but wrong daily returns, wrong vol estimates and wrong signals for any
rule that decides at the close of t.

**Spin-offs are not adjusted (XLF, PFE, MRK, IBM, BDX, BGC).** XLF on 2016-09-19 (XLRE distribution):
Alpaca raw −18.3%, adjusted −17.8%; Yahoo +0.6%. Alpaca's corporate-actions feed lists no XLF spin-off,
only cash dividends, one of them twice. PFE 2020-11-17 (Viatris) and BDX 2022-04-01 (Embecta) *are* in the
feed as `spin_offs`, but the adjusted bars still show −3.5% and −1.3% (Yahoo +1.8% and +1.2%). MRK
2021-06-03 (−2.6% vs +2.1%) and IBM 2021-11-04 (−4.9% vs −0.6%) are not in the feed. BGC 2018-12-03
(Newmark): −38.3% vs −4.1%, just inside `reconcile_adjusted`'s −40% threshold, so it stays in the panel.

**Dividends:** missed (SPY 2016-03-18/2018-06-15, the nine sector SPDRs 2016-03-18, IEF/TLT/AGG/HYG/LQD/TIP/
SHY 2016-08-01, VALE ×4, BBVA ×5, AVGO 2018 ×2 around its re-domicile), applied twice (DBC 2018-12, XLF
2016-03/06/09), or partly applied (TMF 2020-12-10). Yahoo-side defects found by the tie-break: AAMI and BGC
lack dividends on Yahoo (Alpaca's adjusted move matches the raw drop and the dividend); AT&T's dividends
before 2022-04 are over-counted by our Yahoo adjustment (Yahoo treats the WBD spin-off as a 1.32 split but
doesn't scale the old dividends), so T's −196 bp/yr gap is Yahoo's, not Alpaca's (Alpaca's step on
2019-01-09 = 1.64% = $0.51 / $31.28, correct; it also adjusted the WBD spin-off).

**Illiquid levered ETFs (EFO, TYD):** ~180 DEV sessions without a single trade. Yahoo carries a bar
(previous close) on those days, Alpaca doesn't, and Alpaca's close can be a stale morning trade. Not a
vendor bug; a real liquidity fact that matters for slot5's fills.

## Results: stocks on DEV (150-name sample)

126 of 150 names agree within 1 bp/yr of CAGR. 84 have no flag at all. The rest:

| Cause | Names | Effect | Which source is wrong |
|---|---|---|---|
| Late prints (mostly Mar 2020) | 55 | ±1–10% fake day pairs, ~0 CAGR | Alpaca |
| Spin-off not adjusted | PFE, MRK, IBM, BDX, BGC | −1.3% … −38% fake day, −39 … −470 bp/yr | Alpaca |
| Stock distributions not adjusted | ATRO (2016-10-06 −17.9% vs −5.6%; 2018-10-11 −14.8% vs +0.7%) | −372 bp/yr | Alpaca |
| ADR / re-domicile dividends missed | VALE, BBVA, AVGO | −25 … −119 bp/yr | Alpaca |
| Cash merger + ticker reused next day | BHVN 2022-10-04: −94.5% (old Biohaven cashed out by Pfizer, new Biohaven trades under the same ticker) | fake −94.5% day in the rank 501–2000 panel | Alpaca panel (`reconcile_adjusted` treats it as a real crash because raw agrees) |
| Yahoo dividend gaps / mis-scaling | AAMI, BGC (dividends), T (pre-2022 dividends ×1.32) | +81, −196 bp/yr | Yahoo |
| Sub-$2 tick noise | ENPH 2016–17 | many small flags | neither |
| Pre-listing shells, no trades | WULF (299 days), WGS, TMDX | missing Alpaca days | neither |

## Results: whole-panel scan (DEV)

Two checks over every instrument in the three research panels (`universe_top500`, `top500v2`,
`top2000v2`), DEV only (`scan_extreme.csv`, `scan_spinoffs.csv`):

**Corporate-actions records vs the adjusted move.** Alpaca's feed (from ~mid-2018, incomplete: no MRK, IBM,
XLF or BGC record) lists 14 distinct spin-offs and 11 stock dividends for panel members. If the adjusted
move equals the raw move on the ex-date, the action was ignored:

| Action | Adjusted | Ignored (adjusted move = raw move) |
|---|---|---|
| Spin-offs (14) | DTE/DTM, GE/WAB, STLA, VAR/VREX, AIV/AIRC | **BDX/EMBC −1.3%, PFE/VTRS −3.5%, IP/SLVM −4.8%, O/ONL −2.2%, ZBH/ZIMV −2.4%, FNF/FG −4.5%, FBIN/MBC −6.9%, LGND/OABI −19.6%, BAM/BAMR −0.4%** |
| Stock dividends (11) | all 11 move the factor, but SAN 2020-11-12 comes out **+58.5%** (raw −5.9%), CLAR +20.5% / +12.9%, ZYXI +5.2% (raw −7.3%): wrong factors | none |

So 9 of 14 listed spin-offs were ignored, plus the unlisted ones (MRK, IBM, BGC −38%, XLF, HON/REZI
2018-10-30 ≈ −2%). Some big ones were handled (DHR/Fortive 2016, HPE/DXC and Micro Focus 2017, T/WBD 2022).

**Extreme one-day moves left in the panels** (|r| > 25% down / 40% up, member on the day): 1,526 in
`top2000v2`, 204 in `top500v2`. Nearly all have raw = adjusted and are real (biotech trial failures, the
2020-03-09 oil crash, TAL 2021-07-23). Only 8 member days disagree with raw (EQT 2018-11-13 Equitrans
spin-off −57% vs raw −46%; ENOV, AIV, QRTEA, TRTX, DXC). Fake ones hiding among the "real" ones, found by the
sample and the feed: **BHVN 2022-10-04 −94.5%** (ticker handoff after the Pfizer cash-out) and **UHAL
2022-11-10 −89.9%** (9-for-1 distribution of non-voting UHAL.B shares, not adjusted). Both are rank
501–2000 names in the SM-1 universe.

Scale: at the book level this is small for the top-500 strategies (≈ 20–30 events of a few percent each
over 7 years in a 500-name universe: well under 5 bp/yr for an equal-weight book). For the rank 501–2000
book (SM-1, ~100 names at ~1% each), one −90% fake day on a held name costs ~0.9% of equity, and BHVN
(a quiet merger-arb stock before the deal closed) is the kind of name low-volatility/quality signals pick.
Whether SM-1 held BHVN or UHAL on those days can only be answered by re-running it.

## Research datasets affected

| Dataset | Used by | Defect | Material? |
|---|---|---|---|
| Yahoo `longhist` ETFs (rounds 3–7, country gate; 265 rows) | R3-x, R4-1, R5-1, R6-1, R7-1, robustness | none for the traded ETFs; XLF/EWA clean on Yahoo | **No** |
| Alpaca SPY+BIL (B1, B2, R2-2, X-MM) | rows 27–36, 132–135, 141, 185–194, 453 | 5 late-print days in Mar 2020 (±1.8–2.7%), 2 missed dividends (benchmark patched since 10-31; strategy SPY leg not) | **Probably not**: errors cancel within 2 days; they enter B1's 20-day vol for ~4 weeks when vol was already > 60%. Needs a sizing (not a rerun) before the B1 go-live proposal |
| Alpaca stock panels: top-500 / top-500v2 / top-2000v2 (97 rows) | A1, R2-1, SM-1, Lazy Prices, 13F, E13D, EVETO, wiki, devleg, ML, geo, text peers (rows in ISSUES.md) | unadjusted spin-offs (9 of 14 listed, plus unlisted), bad stock-dividend factors (SAN +58.5%), BHVN/UHAL fake −90% days, late prints | **Yes at the name level**; book level likely < 5 bp/yr for top-500 books, unknown for SM-1 (BHVN/UHAL). Listed for review, not re-run |
| Informal blends rows 42–48 (b1_dbc_80_20 etc.) | exploration_informal | DBC +21 bp/yr (double dividend) if Alpaca was used | No (≤ 4 bp/yr at 20%) |

## What the live bot reads today

Slots read Alpaca adjusted bars over their lookback (≤ 1,400 sessions, back to ~2021-03). Inside that
window the sample shows no ETF defect larger than a late print; the 30-session check is clean. The stock
slots (2, 3, 6) rank on 1–12 month returns, so an unadjusted spin-off in the last year would give a
spin-off parent a fake loss; the new monitor check flags it the day it happens for held names.

## Follow-ups (not done here; execution/* and loaders untouched)

1. Loader fix (data/universe.py or a shared `corporate_actions` step): apply Alpaca's `spin_offs` and
   `stock_dividends` records (and a Yahoo-ratio patch where the feed has none, like
   `benchmark.patch_missing_distributions`), and treat "raw and adjusted both −X% on a day the ticker
   changed hands" as a new instrument. Then rebuild the panels and re-run the affected candidates as
   `kind="rerun"`.
2. Close repair: where the daily close differs from the last regular-hours minute close by > 0.5%,
   prefer the official close (Yahoo or the 15:59/16:00 minute bar). Needed before any close-decision
   strategy relies on Alpaca closes on volatile days.
3. Size the B1 SPY late-print effect (swap the five closes, compare; logged as `rerun`).
