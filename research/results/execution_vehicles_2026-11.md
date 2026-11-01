# Execution vehicles for live money (study 2026-11)

**Date:** 2026-11-01 · **Re-verify by:** 2027-02-01 (expense ratios, waivers, fund structure); spreads and
auction sizes re-measure at go-live · **Script:** `scripts/execution_vehicle_study.py` → `reports/execution_vehicles/results.json`
· **Scope:** every leg traded by the live candidates: slot1 B1 `spy_voltarget`, slot8 R4-1 `core_portfolio`,
slot5 R7-1 `core_growth`. **Not a strategy test:** no strategy performance is evaluated; DEV (2016–2022) is
used only for leg weights/turnover and fund-vs-fund tracking; 2023+ is touched only for fees, issuer-published
fund-vs-index tracking and the last 30 sessions of quotes (2026-09-21 → 2026-10-30). Read-only throughout; no
orders. Source of facts: fresh primary-source research (issuer pages, SEC filings) on 2026-11-01; RESEARCH.md
had only the one-line "+6–7 bps/yr" estimate (research/topics/leverage-costs-taxes.md → Free cost wins).

## Plain-English summary

1. **Paper stays as it is.** All paper slots keep trading SPY, EFA, GLD, BIL and the rest, so the forward record
   is continuous. The swaps below happen only in the live account, starting on its first day. A live account
   starts in cash, so switching costs nothing: no sale and no tax.
2. **The one swap that matters is SPY → IVV.**
   - **Why SPY costs more:** SPY is an old-style trust (a UIT). It may not lend its shares, it holds dividends in
     a non-interest-bearing account until paying them out, and it charges 0.0945% a year.
   - **The measured gap:** over the last 5 years SPY trailed the S&P 500 by 0.14 percentage points a year
     (issuer data to 2026-09-30). IVV trailed by 0.02 and VOO by 0.04. So holding IVV instead of SPY keeps about
     **0.12 percentage points a year** more of the market's return.
   - **Why IVV and not VOO:** IVV opens as cleanly as SPY (opening price within 1.3 bps of the quote midpoint,
     vs VOO's 2.0). Its opening auction trades $25M on a typical day, so a $1M order is under 5% of it. VOO is a
     fine second choice.
3. **Smaller swaps:** EFA → IEFA (0.32% → 0.07%), GLD → GLDM (0.40% → 0.10%), BIL → SGOV (0.135% → 0.09%). They
   trade as cheaply as or more cheaply than the funds they replace. They are small because those legs are small.
4. **Keep:** IEF, TLT, UPRO, TMF, TYD, EFO, UGL. The cheaper "substitutes" for IEF and TLT track different
   maturities (IEF's are about 35% less sensitive to interest rates), so swapping them would quietly change the
   strategy. SPXL is only 0.04% cheaper than UPRO and did not do better in 2016–2022.
5. **DBC → PDBC only if the account is taxable.** PDBC follows the same commodity index, costs 0.59% instead of
   0.85%, and sends an ordinary 1099 tax form instead of a K-1. It did not track better in 2016–2022, so this is
   a paperwork choice, not a return gain.
6. **What it adds up to (dollars a year, with the fund swaps above; 2016–2022 average holdings):**

   | Strategy | Saved per year | $10k | $100k | $1M |
   |---|---|---|---|---|
   | B1 `spy_voltarget` (slot1) | ≈ 0.11% | ≈ $11 | ≈ $114 | ≈ $1,140 |
   | R4-1 `core_portfolio` (slot8) | ≈ 0.10% (+0.01% with PDBC) | ≈ $10 | ≈ $104 (+$8) | ≈ $1,040 (+$81) |
   | R7-1 `core_growth` (slot5) | ≈ 0.05% (+0.02% with PDBC) | ≈ $5 | ≈ $45 (+$21) | ≈ $455 (+$209) |

   Counting fees only, without the extra SPY trust drag, it is about 0.06% (B1, core) and 0.03% (growth). That
   is real money for no extra risk, but it is small: about a tenth of the estimated tax drag of B1's trading in
   a taxable account (30–100 bps/yr).
7. **Bigger finding: two R7-1 funds are too thin for real money above roughly $100k.**
   - **EFO** (2× EAFE) trades about $0.2M a day and had an opening-auction trade on only 3 of 30 days. Its quoted
     spread is about 18 bps.
   - **TYD** (3× 7–10y Treasuries) trades about $0.7M a day and had an opening trade on 20 of 30 days.
   - **No same-leverage substitute exists.** UST (2×) is thinner still.
   - **Paper hides this.** Alpaca's paper simulator fills opening orders at the first quote, so slot5's paper
     fills will look fine when live fills would not.
   - This is a **go-live blocker for R7-1 at $100k or more**, logged in ISSUES.md. The fix would be a
     pre-registered change to those two legs, such as an unlevered substitute plus cash.
8. **Every fund in the study is fractionable on Alpaca.** If the fractional leg fails on paper from 2026-11-02 and
   live trading has to use whole shares (`opg_whole`) at about $10k, consider SPYM instead. It costs 0.02% and
   one share is about $89, against about $759 for IVV.
9. **Tax-loss harvesting (taxable account only):** use a fund that tracks a *different* index as the
   temporary substitute, such as IVV ↔ SCHX or IWB, IEFA ↔ VEA or SPDW, and TLT ↔ SPTL or VGLT.
   - **Never pair same-index funds** (IVV ↔ VOO ↔ SPYM, DBC ↔ PDBC). Vanguard itself names the S&P 500-for-S&P 500
     swap as a possible wash sale.
   - **Leave gold alone:** every gold trust holds the same metal, so treat no gold fund as a safe substitute.
   - **B1 creates wash sales on its own:** it buys back within 30 days after most sells, and that disallows
     losses whatever fund it uses.
10. **Engineering prerequisite (not built):**
    - **What's missing:** the engine has no "signal symbol → trade symbol" map. Strategies must keep computing
      on SPY, EFA and the other research funds, while the live account orders IVV and the other swaps. It is
      sized at the traded fund's own price, and the collar uses that fund's prior close.
    - **Who builds it:** this is an `execution/*` change, so it was not made here (ISSUES.md backlog).
    - **Pre-registration at go-live:** the live account trades the map below, and the G3 paper shadow test
      allows the expected vehicle gap (≤ 15 bps/yr on the S&P leg).

## Recommended per-leg vehicle map for LIVE money

Pre-registered change at go-live: the paper slots keep their current symbols; the live account trades the right
column. Signals stay computed on the research symbol (left).

| Leg (signal) | Used by | Live vehicle | Expense ratio change | Why |
|---|---|---|---|---|
| SPY | slot1, 5, 8 | **IVV** (VOO 2nd choice; SPYM if whole shares at ≤ $25k) | 0.0945% → 0.03% | 5-y tracking difference vs S&P 500: SPY −0.14, VOO −0.04, IVV −0.02 pp/yr [A]; SPY is a UIT (no lending, dividends held in cash) [A]; IVV auction-vs-mid 1.3 bps ≈ SPY's 1.2 |
| EFA | 5, 8 | **IEFA** | 0.32% → 0.07% | MSCI EAFE IMI (adds small caps); DEV daily correlation 0.998, beta 1.00; auction $4.9M vs EFA $3.4M, same 1.0 bp spread |
| IEF | 5, 8 | **IEF** (keep) | 0.15% | 0.03% substitutes are 3–10y (duration 4.8 vs 6.8 yrs; DEV beta 0.63); saving ≤ 1 bp of equity |
| TLT | 5, 8 | **TLT** (keep) | 0.15% | SPTL/VGLT duration 13.2–13.7 vs 14.9 (DEV beta 0.93–0.94); saving ≈ 0.4 bp of equity; SPTL's auction is only $0.3M with a 4 bp spread |
| GLD | 5, 8 | **GLDM** (IAU 2nd) | 0.40% → 0.10% | Same LBMA gold price; 5-y TD GLD −0.47, IAU −0.29, GLDM −0.13 pp/yr [A]; auction $2.4M, spread 1.2 bps |
| DBC | 5, 8 | **DBC** (IRA) / **PDBC** (taxable) | 0.85% → 0.59% net | Same DBIQ Optimum Yield index; PDBC = 1940 Act, 1099, no K-1; DEV CAGR gap PDBC − DBC −22 bps/yr (no measured gain); both auctions ≈ $0.3M, auction-vs-mid 8–9 bps |
| BIL | 1, 5, 8 | **SGOV** | 0.135% → 0.09% | Auction $40M vs $12M, same 1 bp spread; 1-y NAV 3.74% vs 3.66%; 30-day SEC yield 3.79% vs Alpaca high-yield cash 3.56% APY [A] |
| UPRO | 5 | **UPRO** (keep) | 0.88% | SPXL 0.84% net, but DEV gap SPXL − UPRO −2.7 bps/yr and a wider auction (5.2 vs 3.6 bps) |
| TMF | 5 | **TMF** (keep) | 0.90% net | only 3× 20+y fund; auction $0.85M |
| UGL | 5 | **UGL** (keep) | 0.95% | K-1 (commodity pool); UGLD (Direxion 2×, launched 2026-05, ≈ $3M AUM) too small |
| EFO | 5 | **EFO: blocker ≥ $100k** | 0.95% net | ADV $0.2M, auction on 3/30 days, spread ≈ 18 bps; no other 2× EAFE fund |
| TYD | 5 | **TYD: blocker ≥ $100k** | 1.07% net | ADV $0.7M, auction 20/30 days, spread 15–19 bps; UST (2×) thinner |

## 1. Fees, structure and tracking difference (primary sources, as of 2026-11-01)

TD = fund NAV total return − index total return, pp/yr, issuer data to 2026-09-30 unless noted. Grade A = issuer
page or SEC filing read directly; B = older/indirect issuer filing; C = third-party.

| Fund | Net ER | Index | Structure / tax form | TD 1y / 5y / 10y | Grade |
|---|---|---|---|---|---|
| SPY | 0.0945% | S&P 500 | UIT: "may not engage in any securities lending"; dividends held non-interest-bearing; 1099 | −0.14 / −0.14 / −0.15 | A |
| VOO | 0.03% | S&P 500 | 1940 Act ETF class | −0.04 / −0.04 / −0.04 | A |
| IVV | 0.03% | S&P 500 | 1940 Act | −0.03 / −0.02 / −0.02 | A |
| SPYM (ex-SPLG, renamed 2025-10-31) | 0.02% | S&P 500 (linked index before 2020-01-24) | 1940 Act | −0.04 / −0.03 / −0.05* | A (fee-cut date C) |
| EFA | 0.32% | MSCI EAFE (net) | 1940 Act | −0.98† / −0.02 / −0.07 | A |
| IEFA | 0.07% | MSCI EAFE IMI (net) | 1940 Act | −0.65† / +0.25 / +0.18 | A |
| VEA | 0.03% | FTSE Dev. All Cap ex US | 1940 Act | −0.84† / +0.03 / −0.05 | A |
| SCHF | 0.03% (from 2025-06-10) | FTSE Developed ex US | 1940 Act | +0.17 / +0.15 / +0.12 (to 2024-12-31) | A |
| SPDW | 0.03% | S&P Dev. ex-US BMI | 1940 Act | +0.68 / +0.43 / +0.27 | A |
| IEF | 0.15% | ICE US Treasury 7-10Y (dur. 6.82) | 1940 Act | −0.11 / −0.12 / −0.12 | A |
| VGIT / SCHR / SPTI | 0.03% | Bloomberg US Treasury 3-10Y (dur. ≈ 4.8) | 1940 Act | VGIT 0.00 / −0.02 / −0.04 | A |
| TLT | 0.15% | ICE US Treasury 20+Y (dur. 14.9) | 1940 Act | −0.11 / −0.09 / −0.10 | A |
| SPTL / VGLT / SCHQ | 0.03% | Bloomberg US Long Treasury (dur. 13.2–13.7) | 1940 Act | SPTL −0.02 / −0.03 / −0.04 | A |
| GLD | 0.40% | LBMA Gold PM | grantor trust; collectibles rate ≤ 28% | −0.44 / −0.47 / −0.44 | A |
| IAU | 0.25% | LBMA Gold | grantor trust | −0.28 / −0.29 / −0.27 | A |
| GLDM | 0.10% | LBMA Gold PM | grantor trust | −0.11 / −0.13 / −0.15 (since 2018) | A |
| SGOL / BAR / AAAU | 0.17% / 0.1749% / 0.18% | gold bullion | grantor trusts | not found | A (fees, 10-K/10-Q) |
| DBC | 0.85% | DBIQ Opt. Yield Diversified ER | commodity pool, **K-1** | not found (page 406) | A (prospectus 2026-08-26) |
| PDBC | 0.59% net (0.74% gross; waiver to 2027-08-31) | same DBIQ OY benchmark | 1940 Act + Cayman sub, 1099 | vs TR index −3.24 / −1.51 / −1.29 (to 2025-12-31; benchmark mismatch, unexplained) | B |
| BIL | 0.1352% | Bloomberg 1-3M T-Bill | 1940 Act | −0.13 / −0.15 / −0.15 | A |
| SGOV | 0.09% | ICE 0-3M Treasury | 1940 Act | 1-y NAV 3.74% (benchmark rows look linked; not used) | A |
| USFR / TBIL / SHV / CLIP | 0.15 / 0.15 / 0.15 / 0.07% | FRN / 3M bellwether / short Tsy / 1-3M bill | 1940 Act | USFR ≈ −0.18 (2024); CLIP ≈ −0.05 | A/B |
| UPRO / SPXL | 0.88% / 0.84% net (waivers to 2027-09-30 / 09-01) | 3× S&P 500 daily | 1940 Act | n/a | A |
| TMF / TYD | 0.90% / 1.07% net (to 2027-09-01) | 3× 20+y / 7-10y | 1940 Act | n/a | A (TYD: 497K 2026-02-27, fixes the old C grade) |
| EFO / UGL | 0.95% net / 0.95% | 2× EAFE / 2× gold | 1940 Act / commodity pool (K-1) | n/a | A |

\* SPYM's 10-y figure uses its linked pre-2020 benchmark. † 1-y international gaps come from quarter-end fair-value
pricing, not cost (VEA's quarter: −0.65% vs index +0.34%). Treasury interest in the cash and Treasury funds is
generally exempt from state tax; the qualifying share is published yearly by each issuer (not checked per fund).

**Cross-check on our own data (DEV 2016-01-05 → 2022-12-30, Yahoo total return, `pairs`):**
- **S&P 500 funds:** IVV/VOO vs SPY correlation 0.999; return gap VOO +7.0 and IVV −2.7 bps/yr.
- **IVV's −2.7 is a data artifact:** its 2016 gap is −46 bps from a dividend-date effect; 2017–22 years are +1 to
  +8. Close-to-close data on Yahoo carry ±10–40 bps/yr of noise per year; SPYM's series is worst (2019 +77 bps).
  So the issuer NAV tracking differences above are the primary evidence, and the DEV figures only confirm
  direction.
- **Gold:** IAU − GLD +10 to +28 bps every year; GLDM − GLD +14 to +31 bps every year. This matches the fee gaps.
- **Cash:** SGOV − BIL +14 / +18 bps in 2021 / 2022.
- **Treasuries:** SPTL − TLT swings −39 to +179 bps a year. This is the duration mismatch, not cost, and it is why
  TLT is kept.

## 2. Spreads, opening-auction depth, fractional (Alpaca SIP, read-only, 30 sessions to 2026-10-30)

- **Auction $:** the primary-listing opening print (condition "O" on the listing exchange), 30-session median
  with the 10th percentile in brackets.
- **Auction vs mid:** |auction price − first NBBO mid after the print|. This is an unsigned proxy for the
  effective cost of an opening order, an upper bound because it includes the first second's price move.
- **Spread:** median quoted NBBO spread in 10-second windows at 09:35, 12:00 and 15:45 ET.
- **Frac.:** Alpaca `fractionable`. Every fund is also `tradable` and `active`.

| Fund | Frac. | Price | Median ADV $M | Median open auction $k (p10) | Auction vs mid bp | Spread bp 09:35 / 12:00 / 15:45 |
|---|---|---|---|---|---|---|
| SPY | yes | 755.72 | 30,390.0 | 100,743 (74,177) | 1.2 | 0.3 / 0.3 / 0.3 |
| VOO | yes | 694.81 | 4,344.4 | 70,238 (54,291) | 2.0 | 0.6 / 0.4 / 0.4 |
| IVV | yes | 759.18 | 3,790.5 | 24,757 (20,829) | 1.3 | 0.7 / 0.6 / 0.5 |
| SPYM | yes | 88.95 | 952.9 | 9,420 (6,298) | 1.6 | 1.1 / 1.1 / 1.1 |
| SCHX | yes | 29.73 | 380.4 | 1,651 (1,002) | 1.7 | 3.3 / 3.3 / 3.3 |
| IWB | yes | 413.05 | 166.6 | 2,448 (1,604) | 3.0 | 3.1 / 1.0 / 0.7 |
| VTI | yes | 371.57 | 1,075.0 | 21,524 (16,329) | 2.0 | 0.8 / 0.5 / 0.5 |
| ITOT | yes | 164.93 | 208.3 | 1,525 (1,088) | 3.3 | 0.6 / 0.6 / 0.6 |
| EFA | yes | 103.37 | 1,295.6 | 3,382 (2,344) | 2.4 | 1.0 / 1.0 / 1.0 |
| IEFA | yes | 96.31 | 817.2 | 4,881 (3,555) | 2.6 | 1.0 / 1.0 / 1.0 |
| VEA | yes | 69.44 | 658.7 | 6,798 (5,097) | 2.2 | 1.4 / 1.4 / 1.4 |
| SCHF | yes | 26.98 | 264.2 | 1,798 (1,487) | 1.8 | 3.7 / 3.7 / 3.7 |
| SPDW | yes | 49.35 | 141.7 | 805 (654) | 5.0 | 2.0 / 2.0 / 2.0 |
| IEF | yes | 91.76 | 1,021.2 | 3,425 (2,113) | 0.6 | 1.1 / 1.1 / 1.1 |
| VGIT | yes | 57.75 | 333.5 | 2,762 (1,903) | 0.9 | 1.8 / 1.8 / 1.8 |
| SCHR | yes | 24.15 | 81.7 | 1,078 (545) | 2.1 | 4.2 / 4.2 / 4.2 |
| SPTI | yes | 27.79 | 83.8 | 370 (199) | 1.8 | 3.6 / 3.7 / 3.7 |
| TLT | yes | 81.84 | 3,231.0 | 10,394 (5,724) | 1.9 | 1.3 / 1.3 / 1.3 |
| SPTL | yes | 24.99 | 385.2 | 287 (164) | 2.1 | 4.1 / 4.1 / 4.1 |
| VGLT | yes | 52.53 | 221.4 | 1,203 (503) | 1.0 | 2.0 / 2.0 / 2.0 |
| SCHQ | yes | 29.78 | 34.6 | 104 (40) | 1.7 | 3.4 / 3.4 / 3.5 |
| TLH | yes | 96.06 | 320.5 | 509 (240) | 1.1 | 1.1 / 1.1 / 1.1 |
| GLD | yes | 355.78 | 2,882.2 | 17,211 (10,943) | 1.6 | 1.0 / 0.8 / 0.5 |
| IAU | yes | 72.92 | 333.5 | 2,703 (1,871) | 1.9 | 1.3 / 1.3 / 1.3 |
| GLDM | yes | 76.83 | 308.3 | 2,392 (1,667) | 1.2 | 1.2 / 1.2 / 1.2 |
| SGOL | yes | 36.95 | 101.6 | 441 (232) | 1.3 | 2.5 / 2.5 / 2.5 |
| BAR | yes | 38.22 | 7.6 | 87 (39) | 3.8 | 7.3 / 4.9 / 4.9 |
| AAAU | yes | 38.27 | 50.8 | 212 (116) | 1.3 | 2.4 / 2.5 / 2.5 |
| DBC | yes | 33.61 | 21.3 | 300 (137) | 9.0 | 3.0 / 3.0 / 3.0 |
| PDBC | yes | 20.02 | 90.2 | 367 (179) | 7.7 | 5.1 / 5.0 / 5.1 |
| BCI | yes | 25.74 | 33.6 | 144 (94) | 5.8 | 3.8 / 3.8 / 3.8 |
| GSG | yes | 37.02 | 68.1 | 107 (27) | 9.8 | 2.8 / 2.7 / 2.7 |
| COMT | yes | 38.56 | 6.6 | 67 (20) | 16.2 | 28.3 / 28.7 / 13.4 |
| BIL | yes | 91.70 | 933.7 | 12,353 (7,203) | 0.5 | 1.1 / 1.1 / 1.1 |
| SGOV | yes | 100.73 | 2,116.1 | 40,559 (27,911) | 0.5 | 1.0 / 1.0 / 1.0 |
| USFR | yes | 50.40 | 306.2 | 4,570 (3,202) | 1.0 | 2.0 / 2.0 / 2.0 |
| TBIL | yes | 49.86 | 110.0 | 1,690 (842) | 1.0 | 2.0 / 2.0 / 2.0 |
| SHV | yes | 110.44 | 333.7 | 3,529 (1,974) | 0.5 | 0.9 / 0.9 / 0.9 |
| CLIP | yes | 100.39 | 23.5 | 376 (172) | 0.5 | 1.0 / 1.0 / 1.0 |
| UPRO | yes | 141.21 | 281.4 | 1,325 (790) | 3.6 | 2.7 / 2.0 / 2.0 |
| SPXL | yes | 270.35 | 465.8 | 2,691 (1,446) | 5.2 | 3.1 / 2.6 / 2.4 |
| SSO | yes | 67.67 | 254.5 | 1,547 (475) | 3.6 | 1.4 / 1.4 / 1.4 |
| EFO | yes | 70.46 | 0.2 | 0 (0) | 4.4 | 19.3 / 18.5 / 17.2 — auction printed on 3/30 sessions |
| TYD | yes | 21.53 | 0.7 | 5 (0) | 10.1 | 18.9 / 15.1 / 17.2 — auction printed on 20/30 sessions |
| UST | yes | 40.05 | 0.2 | 0 (0) | 13.1 | 26.4 / 26.1 / 25.4 — auction printed on 7/30 sessions |
| TMF | yes | 29.85 | 179.5 | 848 (296) | 5.0 | 3.6 / 3.6 / 3.7 |
| UBT | yes | 14.67 | 1.6 | 19 (3) | 13.1 | 41.2 / 33.6 / 28.7 — auction printed on 28/30 sessions |
| UGL | yes | 39.46 | 122.2 | 162 (72) | 3.3 | 2.2 / 2.2 / 2.2 |

Our order sizes are the average traded weight per order × equity, from the DEV turnover in §3:
- **B1's S&P leg:** ≈ 3.5% of equity per order (45 orders a year), i.e. $35k at $1M. That is 0.1% of IVV's
  median auction.
- **Core:** ≈ 1.4% per S&P order. The diversifier legs are 2–3% per order, ≤ $30k at $1M. That is ≤ 1% of the
  IEFA/GLDM/SGOV/IEF/TLT auctions and ≈ 5% of DBC's.
- **R7-1:** the thin legs are the problem:
  - **EFO:** ≈ 2% per order, $20k at $1M, about 10% of a whole day's volume, with no auction most days.
  - **TYD:** ≈ 1.2% per order, $12k at $1M.
  - **UGL:** ≈ $12k at $1M, about 7% of its auction.
  - **At $10k all orders are tiny** ($100–$350).

## 3. How the $/yr was computed

Average weights and turnover come from the frozen strategies on DEV at 10 bps (`weights` part).
- **B1:** SPY 87.5% / cash 12.4%.
- **Core:** SPY 49.9%, cash 27.4%, IEF 8.5%, GLD 4.1%, TLT 3.5%, EFA 3.5%, DBC 3.1%.
- **Growth:** UPRO 35.5%, SPY 27.3%, DBC 8.0%, TYD 5.9%, IEF 4.0%, EFO 4.0%, UGL 3.9%, cash 3.5%, GLD 2.6%,
  TMF 2.6%, TLT 1.5%, EFA 1.2%.

Turnover is counted from end-of-day weight changes above 0.2% of equity. That is approximate and an upper bound
for the 3× legs, which drift daily.

Saving per leg = mean weight × (incumbent − new) cost, where cost is the 5-year issuer TD:
- **SPY → IVV:** 12 bps.
- **GLD → GLDM:** 34 bps.
- **BIL → SGOV:** 8 bps, from 1-year NAV returns 3.74% vs 3.66%.
- **EFA → IEFA:** 25 bps, the fee gap, because the indexes differ.

Minus the execution change, (new − old auction-vs-mid) × leg turnover: +0.1 to +0.3 bps/yr, negligible. A fee-only
version, ignoring SPY's trust drag, is in the summary.

| | bps/yr (TD basis, net of execution) | fee-only | $10k | $100k | $1M | + PDBC (taxable) |
|---|---|---|---|---|---|---|
| B1 | 11.4 | 6.2 | $11 | $114 | $1,136 | — |
| Core | 10.4 | 6.6 | $10 | $104 | $1,041 | +0.8 bp ($81 at $1M) |
| Growth | 4.6 | 3.0 | $5 | $45 | $455 | +2.1 bp ($209 at $1M) |

These are differences between funds, not a strategy result. They add straight to every strategy's net return.
They do not change any research verdict, because research was and stays on the SPY-based series.

## 4. Tax-loss-harvesting pairs (taxable account only; wash-sale caution)

- **What the IRS says:** IRS Pub 550 defines "substantially identical" only as "all the facts and
  circumstances". It has no ETF-specific guidance [A].
- **What brokers say [B]:**
  - Vanguard: an S&P 500 fund for an S&P 500 fund may be a wash sale.
  - Schwab: an identical ETF from another issuer "could trigger a wash sale"; different indexes "might not".
  - Betterment: the conservative choice is a different index.
  - Wealthfront: pairs VTI with ITOT, i.e. different indexes.
- **Rule adopted:** a harvest substitute must track a **different index**. Same-index pairs are never used.

| Holding | Conservative substitute (different index) | DEV fit vs incumbent | Avoid (same index / same asset) |
|---|---|---|---|
| IVV (S&P 500) | SCHX (DJ US Large-Cap TSM), IWB (Russell 1000); VTI/ITOT (total market) | corr 0.998, TE 1.3%/yr (SCHX/IWB); 0.996, TE 1.7–1.8% (VTI/ITOT) | VOO, SPYM, SPY |
| IEFA (EAFE IMI) | VEA (FTSE, includes Canada), SPDW (S&P BMI), SCHF | corr 0.994–0.996 vs EFA | EFA is a different index, MSCI EAFE vs IMI: usable but closest |
| TLT (ICE 20+) | SPTL, VGLT (Bloomberg Long) | corr 0.99–0.996, beta 0.93–0.94 | — |
| IEF (ICE 7-10) | VGIT/SCHR (Bloomberg 3-10): shorter duration, beta 0.63, a stop-gap only | corr 0.97 | — |
| GLDM (gold) | none safe: all trusts hold the same metal (no guidance, C) | — | GLD, IAU, SGOL, BAR, AAAU |
| PDBC / DBC | BCI (Bloomberg Commodity): poor fit, corr 0.82 | — | DBC ↔ PDBC (same DBIQ index) |
| SGOV | not needed (no losses of note) | — | — |

**Caution for B1:** it re-buys the S&P leg within 30 days of most sells (≈ 45 orders a year), so in a taxable
account most of its realized losses would be wash sales, whatever the vehicle is.
- Alpaca's 1099 flags wash sales only for an identical symbol in the same account. Losses on a substitute, or in
  a spouse's or IRA account, are the owner's responsibility, and an IRA repurchase disallows the loss
  permanently (research/topics/leverage-costs-taxes.md).
- Harvesting needs our own lot ledger (ISSUES.md backlog "Tax-aware backtesting") and is out of scope until the
  account type is decided.

## 5. Caveats and grades

- **Fees and fund structure:** A (issuer pages and SEC filings, 2026-11-01). The SPYM fee-cut date is C. Schwab
  pages refuse scripts (403), so the Schwab figures come from SEC 497K filings.
- **Tracking differences:** A as published. The 1-year international rows and the SGOV/SHV benchmark rows are not
  usable as cost.
- **Spreads and auction sizes:** A as measured (SIP, 30 sessions). This was a calm, high-volume autumn tape;
  re-measure before go-live. The auction-vs-mid figure is a noisy unsigned proxy.
- **Dollar savings:** B. They depend on DEV average weights and on future fees staying put.
- **EFO/TYD blocker:** A for the liquidity facts. The capacity threshold of "≈ $100k" is a judgment based on
  orders > 2% of ADV and no reliable auction.
- **Not done:** per-fund securities-lending revenue, per-fund state-tax percentages, and the live UGLD 1099
  status.

## Sources

- **S&P 500 funds:**
  - [SPY prospectus 2026-01-27](https://www.sec.gov/Archives/edgar/data/884394/000119312526023648/d935960d497.htm) ·
    [SPY](https://www.ssga.com/us/en/intermediary/etfs/spdr-sp-500-etf-trust-spy)
  - [VOO fact sheet](https://fund-docs.vanguard.com/F0968.pdf) ·
    [IVV](https://www.ishares.com/us/products/239726/ishares-core-sp-500-etf)
  - [SPYM](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-portfolio-sp-500-etf-spym) ·
    [SPLG → SPYM supplement](https://www.sec.gov/Archives/edgar/data/1064642/000119312525245123/d272135d497.htm)
- **Developed ex-US:**
  - [EFA](https://www.ishares.com/us/products/239623/ishares-msci-eafe-etf) ·
    [IEFA](https://www.ishares.com/us/products/244049/ishares-core-msci-eafe-etf) ·
    [VEA](https://fund-docs.vanguard.com/F0936.pdf)
  - [SCHF 497K](https://www.sec.gov/Archives/edgar/data/1454889/000110465926020707/tm266454-7_497k.htm) ·
    [SCHF fee cut](https://www.sec.gov/Archives/edgar/data/1454889/000110465925057434/tm2517395-1_497.htm) ·
    [SPDW](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-portfolio-developed-world-ex-us-etf-spdw)
- **Treasuries:**
  - [IEF](https://www.ishares.com/us/products/239456/ishares-710-year-treasury-bond-etf) ·
    [VGIT](https://fund-docs.vanguard.com/F3143.pdf) ·
    [SCHR 497K](https://www.sec.gov/Archives/edgar/data/1454889/000088454626000185/c497k.htm) ·
    [SPTI](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-portfolio-intermediate-term-treasury-index-etf-spti)
  - [TLT](https://www.ishares.com/us/products/239454/ishares-20-year-treasury-bond-etf) ·
    [SPTL](https://www.ssga.com/us/en/intermediary/etfs/state-street-spdr-portfolio-long-term-treasury-index-etf-sptl) ·
    [VGLT](https://fund-docs.vanguard.com/F3144.pdf) ·
    [SCHQ 497K](https://www.sec.gov/Archives/edgar/data/1454889/000088454626000184/c497k.htm) ·
    [TLH](https://www.ishares.com/us/products/239453/ishares-1020-year-treasury-bond-etf)
- **Gold:**
  - [GLD](https://www.ssga.com/us/en/intermediary/etfs/spdr-gold-shares-gld) ·
    [IAU](https://www.ishares.com/us/products/239561/ishares-gold-trust-fund) ·
    [GLDM](https://www.ssga.com/us/en/intermediary/etfs/spdr-gold-minishares-trust-gldm)
  - [SGOL 10-Q](https://www.sec.gov/Archives/edgar/data/1450923/000199937126017412/sgol-10q_063026.htm) ·
    [BAR 10-K](https://www.sec.gov/Archives/edgar/data/1690437/000149315226037707/form10-k.htm) ·
    [AAAU 10-Q](https://www.sec.gov/Archives/edgar/data/1708646/000119312526340527/d129602d10q.htm)
- **Commodities:**
  - [DBC prospectus](https://www.sec.gov/Archives/edgar/data/1328237/000119312526368455/d105975d424b3.htm) ·
    [PDBC 497K](https://www.sec.gov/Archives/edgar/data/1595386/000119312526079092/d67468d497k.htm) ·
    [BCI 497K](https://www.sec.gov/Archives/edgar/data/1597934/000199937126020973/bci-497k_092126.htm)
  - [GSG](https://www.ishares.com/us/products/239757/ishares-sp-gsci-commodityindexed-trust-fund) ·
    [COMT](https://www.ishares.com/us/products/270319/ishares-commodity-etf)
- **Cash and T-bills:**
  - [BIL](https://www.ssga.com/us/en/intermediary/etfs/spdr-bloomberg-1-3-month-t-bill-etf-bil) ·
    [SGOV](https://www.ishares.com/us/products/314116/ishares-0-3-month-treasury-bond-etf) ·
    [SHV](https://www.ishares.com/us/products/239466/ishares-short-treasury-bond-etf)
  - [USFR 497K](https://www.sec.gov/Archives/edgar/data/1350487/000121465926012371/usfr926497k.htm) ·
    [TBIL](https://www.sec.gov/Archives/edgar/data/831114/000139834426002671/fp0097507-1_497ixbrl.htm) ·
    [CLIP](https://www.globalxetfs.com/funds/clip/) ·
    [Alpaca high-yield cash](https://alpaca.markets/blog/alpaca-launches-high-yield-cash-program-for-trading-api-users-enabling-growth-on-deposits/)
- **Leveraged funds:**
  - [UPRO](https://www.proshares.com/our-etfs/leveraged-and-inverse/upro) ·
    [SPXL 497K](https://www.sec.gov/Archives/edgar/data/1424958/000119312526078624/d230576d497k.htm) ·
    [TMF 497K](https://www.sec.gov/Archives/edgar/data/1424958/000119312526078552/d64996d497k.htm) ·
    [TYD 497K](https://www.sec.gov/Archives/edgar/data/1424958/000119312526078521/d33665d497k.htm)
  - [EFO](https://www.proshares.com/our-etfs/leveraged-and-inverse/efo) ·
    [UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl) ·
    [UGLD 497K](https://www.sec.gov/Archives/edgar/data/1424958/000119312526239882/d133136d497k.htm)
- **Wash sales and tax-loss harvesting:**
  - [IRS Pub 550](https://www.irs.gov/publications/p550)
  - [Vanguard TLH](https://investor.vanguard.com/investor-resources-education/taxes/offset-gains-loss-harvesting) ·
    [Schwab wash sales](https://www.schwab.com/learn/story/primer-on-wash-sales) ·
    [Betterment TLH](https://www.betterment.com/resources/tax-loss-harvesting-methodology) ·
    [Wealthfront TLH](https://research.wealthfront.com/whitepapers/tax-loss-harvesting/)
