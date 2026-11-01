# Research data fixes `dq1` (P9, 2026-11): Alpaca stock panels, and SM-1 / A1 / R2-1 re-run

**Date:** 2026-11-01 · **By:** Claude (P9) · **Re-verify by:** 2027-05-01 (or when a new fix version is built)
**Follows:** [`data_crosscheck_2026-11.md`](data_crosscheck_2026-11.md), follow-ups 1 and 2.
**Code:** `src/alpha_bot/data/panel_fixes.py`, `scripts/build_data_fixes.py`, `scripts/rerun_data_fixes.py`,
`tests/test_panel_fixes.py` (15 offline tests, one fixture per defect class). `data/universe.load_universe` now returns
the fixed copy by default (`fixes="auto"`); `fixes=None` gives the panels as downloaded.
**Data:** read-only Alpaca market-data, corporate-actions and calendar calls, and Yahoo's chart API. DEV only
(2016-01-04 → 2022-12-31): no event after 2022 was fetched or fixed, and no 2023+ statistic was computed. No orders.
The live path (`data/live.py`, `execution/*`, `BulkBars`, `AlpacaDataSource`) is unchanged.

## Plain-English summary

1. **No verdict changed.** SM-1, A1 and R2-1 were re-run with their exact frozen specs on the corrected data.
   They fail the same pre-registered bars as before. Every Sharpe ratio moved by less than 0.004.
2. **SM-1's closest bar moved further away.** SM-1 failed only its IC bar (Newey-West t ≥ 2.0), at t 1.991. On the
   fixed data it is t 1.978. SM-1 never held BHVN or UHAL on their fake −90% days, so those defects didn't touch it.
3. **The biggest defect class was late prints, not spin-offs.** In March 2020, Alpaca's daily close was often a
   late off-exchange print rather than the official close. Examples: CCL 2020-03-12 shows −15% in Alpaca, but the
   official close was −31%; NCLH −21% vs −36%. 690 closes were corrected across the top-2000 panel, 418 of them in
   March 2020. Each one creates a pair of fake daily moves that cancel by the next day, so books barely change.
4. **Spin-offs fixed:** 19 spin-offs Alpaca ignored or mis-factored and 9 stock dividends with wrong factors, in the
   top-2000 panel. Among them: YUM/YUMC 2016 (a fake −29.7% day; A1 held YUM at 2%, worth +0.6 pp of equity),
   TGNA/CARS −35%, PNR/NVT −33%, BGC/NMRK −38%, UHAL's UHAL.B distribution −90%, SAN +58.5%.
   BHVN's 2022-10-04 ticker handoff is now two separate instruments.
5. **The benchmark changed slightly.** Two SPY closes in March 2020 were late prints. Fixing them lowers SPY's DEV
   Sharpe from 0.686 to 0.680, about the same amount as each strategy's change. So every comparison with SPY
   moves by roughly nothing.
6. **Takeaway:** the old Alpaca stock-panel results stand. From now on, research loads the fixed panels by default.

## What was fixed (DEV, events ≤ 2022-12-31)

| Defect class | Rule (`data/panel_fixes.py`) | top500 v1 | top500 v2 | top2000 v2 |
|---|---|---|---|---|
| Ticker handoff (same ticker, new security) | Alpaca cash/stock merger or rename record for the ticker (±3 days), ticker keeps trading, raw move ≥ +50% / −33% → cut into `X~YYYYMMDD` + `X`; new piece joins the universe at the next month-end | 1 (BHVN) | 1 | 1 |
| Late print taken as the daily close | Screen: daily close > max(0.5%, 6× the name's median gap) from **both** the closing-auction minute bar and the last regular-hours minute bar; confirm: Yahoo's official close agrees with the minute bars, not the daily close; replace with Yahoo's close on Alpaca's raw basis | 323 (185 member days) | 323 (185) | 690 (489) |
| Spin-off ignored / wrong factor | Economic ex-date return (P_ex + rate × S_ex) / P_prev − 1 from Alpaca raw prices; fix if the adjusted return is > 1% (log) away, or > 5% when Alpaca did apply a factor | 14 | 14 | 19 |
| Stock dividend wrong factor | Exact target P_ex × rate / P_prev − 1; 1% tolerance | 0 | 0 | 9 |
| Rejected (no price for a target) | AIV/AIRC.WI 2020-12-15 (reverse spin; `reconcile_adjusted` already split it), STLA/FURCF 2021-03-15 (OTC spin-off price missing) | 1 | 1 | 2 |

Files: [`data_fixes_2026-11_summary.csv`](data_fixes_2026-11_summary.csv), [`…_distributions.csv`](data_fixes_2026-11_distributions.csv)
(every event with adjusted, raw, target and Yahoo returns and the decision), [`…_handoffs.csv`](data_fixes_2026-11_handoffs.csv),
[`…_close_repairs.csv`](data_fixes_2026-11_close_repairs.csv) (instrument, date, daily close vs official close, no price levels),
[`…_extremes.csv`](data_fixes_2026-11_extremes.csv), [`…_crosscheck_stocks.csv`](data_fixes_2026-11_crosscheck_stocks.csv),
[`…_crosscheck_etfs.csv`](data_fixes_2026-11_crosscheck_etfs.csv). Rows with price levels and the full fix logs are in
the gitignored `~/alpha-bot/data/cache/corporate_actions/`.

### Distribution decisions (top-2000 panel; the others are subsets)

**Fixed:** spin-offs JCI/ADNT, YUM/YUMC, XRX/CNDT, BIIB/BIVV, TGNA/CARS, PNR/NVT, TRN/ACA, BGC/NMRK, PFE/VTRS, MRK/OGN,
IP/SLVM, IBM/KD, O/ONL, ZBH/ZIMV, BDX/EMBC, LGND/OABI, UHAL/UHAL.B, FNF/FG, FBIN/MBC. Stock dividends: SAN 2020-11-12
(+58.5% → −1.8%), CLAR ×2 (+20.5% → +7.8%, +12.9% → +4.1%), CBSH ×3, MDC, ZYXI, SUM.
**Kept (Alpaca already right within tolerance):** APD/VSM, HON/ASIX, CAG/LW, VAR/VREX, MET/BHF, DOV/APY, HON/GTX,
HON/REZI, GE/WAB, FTV/VNT, BAM/BAMR, DTE/DTM, EXC/CEG, TR ×2.
**Not in any panel:** WRK/NGVT, WYN/WH, BN/BAM, PUK/JXN, SPWR/MAXN, RXN/RBC.

How the hand list was checked: the 22 spin-offs the feed lacks (`KNOWN_SPINOFFS`) are public distribution terms. Each
ex-date was checked against the spin-off's first regular-way bar in Alpaca's raw data. Three of my first-draft dates
were a day off (BIIB, DOV, HON/REZI), and two ratios were wrong (TRN/ACA is 1-for-3, FTV/VNT is 0.4); all five
were corrected before the build. Yahoo is reported but not trusted for the target, because Yahoo ignores some
distributions itself: SAN, CBSH 2022, BIIB/BIVV and YUM/YUMC show the raw drop on Yahoo, and XRX shows a wrong
+37.6%. Of the 36 events Yahoo could check, it agrees with our target within 1.5% on 23. The other 13 are
these Yahoo misses, plus vendor-adjusted events that we kept within the 5% tolerance (APD, HON/ASIX, DOV, GE, FTV),
plus LGND, BGC and FBIN, where the spin-off's first-day price is uncertain.

### Why the close repair needs Yahoo

The first rule replaced the daily close whenever it differed from the last regular-hours minute bar. I checked
that rule against Yahoo's official close on the names with cached Yahoo data, and it was wrong 93% of the time.
Alpaca's minute bars leave out some genuine official closing prints. For example, BIIB 2016-12-19: the official close
was 278.77, matching both Alpaca's daily bar and Yahoo, while the last minutes show 273.60 and 274.90. So most screen
hits were real closing-auction moves. The rule now requires the closing-auction minute to disagree as well, and
Yahoo to confirm the minute bars. Of the 32,248 screen candidates in the top-2000 panel, 690 passed both checks.
Symbols missing from Yahoo (342 dead tickers) get no close repair. This is conservative: it leaves some defects in
place rather than "fixing" correct prices.

### Validation against Yahoo (DEV)

| Check | Before | After |
|---|---|---|
| 179-stock cross-check sample: days with return gap > 0.5% | 365 | **227** |
| ... names with any such day | 89 | **46** |
| ... names with \|CAGR gap\| > 10 bp/yr | 37 | 29 |
| Member days with an extreme move (top2000 v2) | 1,526 | 1,516 (20 fake ones gone, 10 real ones now visible) |
| SPY (benchmark) return flags / worst day | 7 / 269 bp | 3 / 80 bp |
| XLF (via `fix_bars`, Yahoo ratio for XLRE) CAGR gap | −282 bp/yr | +36 bp/yr (2016 dividend over-application remains) |
| GLD, EFA flags | 4, 2 | 0, 0 |

Fixing late prints also reveals some real moves that were hidden. CCL, NCLH and AER now show their actual
2020-03-12 losses (−31%, −36%, −33%), and PCG its real +75% on 2019-01-24. The extreme-day count therefore rises
in the top-500 panels (201 → 204), even though three fake days were removed (YUM 2016-11-01, OXY 2020-03-13 +43%,
HLT 2020-03-18). The few remaining gaps against Yahoo are mostly on Yahoo's side: BIIB/BIVV, XRX and BGC dividends.

## Re-runs (identical frozen specs, DEV 2016-03-31 → 2022-12-30, `kind="rerun"`, N unchanged)

Each spec was run twice. The **before** run used the original panels, and it reproduced every registered return
series exactly (max daily difference 0.0). The **after** run used the `dq1` panels and is logged as registry rows
573–580 (0-based). Fundamental and text inputs are unchanged. The one instrument created by a handoff cut,
`BHVN~20221003`, inherits its parent's inputs. As a control, running the "after" code path on the original panels
reproduces the registered numbers exactly.

| Run (frozen spec) | Sharpe before → after | xT-bill Sharpe | CAGR | PSR(excess vs SPY) | Pre-registered bars | Verdict |
|---|---|---|---|---|---|---|
| **SM-1** `smallmid_composite` 1× cost (hash cf356d43 → 9e969c4d) | 0.6333 → 0.6331 | 0.588 → 0.588 | 13.59% → 13.59% | 0.732 → 0.727 | (1) xS > IWM ✅→✅ (2) 2× > IWM ✅→✅ (3) IC t_NW ≥ 2: **1.991 → 1.978 ❌→❌** (4) speed limit ✅→✅ | FAIL → **FAIL** |
| SM-1 2× cost (71b78db4 → e44c4fde) | 0.5740 → 0.5738 | 0.529 → 0.528 | 11.92% → 11.92% | 0.627 → 0.623 | (part of bar 2) | — |
| **A1** `quality_core` v1 (dc358f32 → 5fb489cf) | 0.5895 → **0.5927** | 0.538 → 0.541 | 11.16% → 11.27% | 0.526 → 0.535 | Sharpe > SPY ❌→❌; PSR ≥ 0.80 ❌→❌ | FAIL → **FAIL** |
| **A1** v2 (3a5e8565 → f069c681) | 0.5965 → **0.5985** | 0.545 → 0.547 | 11.36% → 11.44% | 0.548 → 0.554 | same ❌→❌ | FAIL → **FAIL** |
| **R2-1** `stmom_top500_long` v1 (b4bb6ae0 → 540f246c; 20 bps 8fe2c8fb) | 0.5197 → 0.5183 | 0.469 → 0.468 | 9.66% → 9.63% | 0.404 → 0.397 | PSR ≥ 0.80 ❌→❌; DSR > 0.95 ❌→❌; Sharpe@20 bps 0.420 vs SPY 0.679 ❌→❌; speed limit ❌→❌ | FAIL → **FAIL** |
| **R2-1** v2 (b53cc37f → d459086c; 20 bps 3614f6b2) | 0.5206 → 0.5190 | 0.470 → 0.469 | 9.68% → 9.64% | 0.405 → 0.398 | same ❌→❌ | FAIL → **FAIL** |
| SPY benchmark (same window) | 0.6863 → 0.6801 | 0.625 → 0.619 | — | — | — | — |

Where the changes come from:
- **A1 (+0.002 to +0.003):** a distribution-only build gives 0.5998 (+0.003), almost all from YUM 2016-11-01, which A1
  held at 2.1%. The close repairs take back 0.0014 (16 repaired closes on held names, mostly March 2020).
- **SM-1 (−0.0003):** no distribution or handoff event fell on a held name (SM-1 never held BHVN or UHAL on those
  days). 15 close repairs on held names, 2016–2022.
- **R2-1 (−0.0015):** 22 close repairs on held names, nothing else.
- Every strategy's daily return series correlates ≥ 0.9998 with its original. The largest single-day change is 0.64%
  (A1 on the YUM day).

**No verdict changed.** SM-1 stays FAIL with the IC t-stat moving away from the bar. A1 and R2-1 remain below SPY on
the same days, with the same costs. Grades are unchanged: A1, R2-1 and SM-1 stay **C** ("no edge vs SPY"). The 97
other registry rows on these panels (data_crosscheck → Research datasets affected) weren't re-run. Given these three
results, any change to them should be well under 0.01 Sharpe. The top-2000 panel changed most, so if one of them is
ever reconsidered, re-run it on `dq1` first.

## Limits

- **Spin-offs before mid-2018 that aren't on the hand list stay unadjusted.** Alpaca's corporate-actions feed starts
  around mid-2018, and `KNOWN_SPINOFFS` covers 22 well-known large-cap events. Smaller or less-known spin-offs
  (a few percent of the price) can remain as fake one-day losses. They are conservative and noise-sized at the
  book level.
- **Late prints on names Yahoo doesn't have** (342 dead tickers) and **small late prints** (below the name's own
  screen threshold, under ~0.5–2%) stay in. Open, high and low aren't rebuilt, so SM-1's range-based cost model
  still sees the bad print's high or low on the 690 repaired days. That cost effect is small and conservative.
- Adjusted volume isn't rescaled for the stock-dividend corrections.
- Ticker handoffs are found only through the feed (mid-2018 onward) or the hand list (BHVN). Earlier same-day
  handoffs (DLPH, ARNC, HRI, OCGN) were already split by `reconcile_adjusted`.
- Not applied to the Alpaca ETF loaders used by B1 (SPY + BIL via `BulkBars`). `fix_bars` does the same job for one
  symbol: SPY's 2 confirmed March 2020 late prints are the "B1 late-print sizing" follow-up, still open in ISSUES.md.
