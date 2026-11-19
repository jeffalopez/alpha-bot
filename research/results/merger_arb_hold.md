# X-MA-H: cash merger arbitrage held to close, DEV 2016–2022, 2026-11-18

- **Prereg:** [`research/prereg/merger_arb_hold.md`](../prereg/merger_arb_hold.md) (commit `a8c0f0cc7ea6`, before any
  run). Exploration track: DEV had already been seen for this deal list through X-MA
  ([X-MA results](../topics/results-exploration-stocks.md#exploration-x-cef--x-ma--x-mm-cef-discounts-cash-merger-arb-b1-macro-modifier-2026-10-31)).
- **Code:** `src/alpha_bot/strategies/merger_hold.py` (hold-to-close simulator), `src/alpha_bot/data/merger_breaks.py`
  (8-K item-1.02 break dates), `scripts/merger_arb_hold.py` (`data`, `run --log`), tests `tests/test_merger_hold.py`.
  Output [merger_arb_hold.json](merger_arb_hold.json). Data: X-MA's cached deal list (353 deals, sha256 prefix
  `c8a395345c9742fd`) and panels, SEC submissions JSON (cached), Alpaca bars. All local; holdout untouched.
- **Registry:** 10 rows run once: 8 `exploration` (base, 6 plateau, SPY-remainder goal composite) + 2 `stress`
  (2× and 4× costs). **N 751 → 761.** No reruns.

## Plain-English verdict (for Jeff)

Merger arbitrage means buying a company that has agreed to be bought for cash, a little below the agreed price, and
collecting the gap when the deal closes. Our first version (X-MA) traded in and out every week and lost its small
profit to trading costs. This version buys each deal once and holds it to the end, the way merger-arb funds do.

- **It made less than plain T-bills:** 0.4% a year vs BIL's 0.9% over 2016–2022, with a worst fall of −13%.
- **Why:** holding to the end means also holding the deals that fall apart. Three blow-ups (Rogers −61% when DuPont
  walked away in 2022, Akorn −59% in 2018, Pacific Biosciences −37% in 2019), each at about 10% of the book, wiped out
  the small gains of the ~156 deals that closed. X-MA's weekly rule worked, by construction, as a stop-loss: it sold
  once the gap blew out past its 15% cap. Holding cut trading only from 16× to 10× a year, because every deal is still a full round trip.
- **As "SPY plus a deal sleeve"** (deals instead of T-bills next to SPY): 6.2% a year vs SPY's 11.6%, with a smaller
  worst fall (−17.7% vs −33.8%). Less money than SPY, as expected: a deal book earns T-bill-like returns.
- **Verdict: FAIL** on both tests. Merger arbitrage is closed as a T-bill substitute on our data.

## Results (DEV 2016-01-04 → 2022-12-30, costs on)

| Run | CAGR | Sharpe (rf 0 / T-bill) | Vol | Max DD | Excess vs BIL /yr | PSR vs BIL | Turnover/yr | Avg cost bps | In deals (avg) | Crash 18Q4 / 20-03 |
|---|---|---|---|---|---|---|---|---|---|---|
| **base** (T-bill + 2%, cap 15%, 120 d) | 0.37% | 0.09 / −0.10 | 5.7% | −13.2% | −0.51% | **0.44** | 9.9× | 7.0 | 72% (7.3 deals) | +0.7% / −1.7% |
| premium 1.5% / 2.5% | 0.41% / 0.44% | 0.10 / 0.11 | 5.7% | −13.0% / −13.2% | −0.48% / −0.44% | 0.44 / 0.45 | 10.5× / 9.0× | 6.9 / 7.0 | 74% / 69% | |
| cap 11.25% / 18.75% | 0.28% / 0.70% | 0.08 / 0.14 | 5.7% / 6.6% | −13.6% / −13.7% | −0.60% / −0.19% | 0.42 / 0.51 | 9.8× / 9.4× | 7.1 | 71% / 77% | |
| horizon 90 d / 150 d | 0.70% / 0.44% | 0.15 / 0.11 | 5.7% / 5.8% | −13.7% / −13.2% | −0.18% / −0.44% | 0.50 / 0.45 | 11.0× / 8.3× | 7.0 / 7.3 | 75% / 73% | |
| base @ 2× / 4× costs (stress) | −0.32% / −1.70% | −0.03 / −0.27 | 5.7% | −14.5% / −17.2% | −1.20% / −2.57% | 0.31 / 0.12 | 9.9× | 14.0 / 27.9 | | |
| **goal composite** (deals + SPY) | 6.20% | 0.71 / 0.59 | 9.0% | −17.7% | | | 9.8× | 7.1 | 71% | −0.5% / −6.9% |
| X-MA base (weekly band, for reference) | 1.30% | 0.74 | 1.8% | −3.0% | +0.41% | 0.73 | 16.3× | 5 (flat) | 43% (4.4) | +1.5% / −1.7% |
| BIL / SPY buy-and-hold | 0.89% / 11.60% | 3.51 / 0.68 | 0.25% / 18.7% | −0.2% / −33.8% | | | | | | +0.5% / −13.4%; +0.2% / −23.1% |

Per year, base vs BIL (vs SPY): 2016 +4.3% vs 0.1% (13.3%), 2017 +4.8 / 0.7 (21.8), **2018 −2.9** / 1.8 (−4.5),
2019 +0.4 / 2.0 (31.1), 2020 +2.7 / 0.4 (18.5), 2021 +0.1 / −0.1 (28.6), **2022 −6.2** / 1.4 (−18.2). β to SPY 0.14.

Deals (base): 184 entries; exits 133 cash-outs at the deal price, 23 bars ended above the deal price (unparsed bump
or rival bid: sold at the last close), 9 item-1.02 breaks, 8 time stops (365 days), 1 other end; the rest still held
on 2022-12-30. Median deal return +1.2% over a median 67 days (mean +0.5%, best +21.8%, worst −60.9%). Worst five:
ROG 2021 −60.9% (break, DuPont, 308 days), AKRX 2017 −58.8% (time stop: Fresenius walked away, Akorn filed no 1.02),
PACB 2018 −37.1% (time stop: Illumina deal stalled at the FTC), SPWH 2020 −22.7% (break, FTC), MGI 2017 −8.8% (break,
CFIUS). Delisting classes on the deal list: 318 ended as acquisitions, 2 EDGAR 8-K 1.03 (AKRX, which we had already
exited; MYCC, ClubCorp's $17.12 cash sale to Apollo, labelled 1.03 by the EDGAR classifier: its last close $17.10 was
within 3% of the deal price, so the cash-out rule applies before any haircut).

## Bars (pre-registered)

**A. Cash-substitute vs BIL: ❌ FAIL (5 of 6 bars fail).** PSR 0.44 (< 0.80); plateau 0.42–0.51 (< 0.70); speed
limit ❌ (cost 0.17 SR/yr vs limit 0.015: the pre-cost excess Sharpe is only 0.06); max DD −13.2% (< −10%); crash
windows ✅ (+0.7%, −1.7%); 2× costs CAGR −0.32% < BIL. **B. Standalone vs SPY: ❌ FAIL, as expected.** SPA over the
15-row merger-arb family (X-MA 7 + X-MA-H 8) p(SPA_c) = 1.00 (every member trails SPY by 6–12 pp/yr); goal composite
CAGR 6.2% < 11.6%, speed limit vs SPY ❌; only its drawdown bar passes (−17.7% vs −33.8%).

**Power.** Against BIL the tracking error turned out ≈ 5.7%/yr, not the ≈ 2% assumed from X-MA (break losses on
concentrated 10% positions). At that TE a true +1%/yr edge is IR ≈ 0.18, which PSR ≥ 0.80 on 7 years catches only
≈ 35% of the time, so DEV alone can't rule out a small edge. But the point estimate is negative (−0.5%/yr) and the
mechanism check says why: the hold-to-close book loses its gains to a few breaks. Grade **B** for the verdict (deal
list hand-checked, break rule hand-checked, cash-out and haircut rules point-in-time); C for "no edge at all".

## Checks for a bug

- **Look-ahead in deal outcomes:** entry uses only the spread, T-bill and announcement date at the decision close;
  a deal whose break is already filed is never entered; the break exit fires the session *after* the filing date;
  bars ending is the event itself; the cash-out price is the deal price known on the last bar. Tests:
  `tests/test_merger_hold.py` (break timing, entry blocking, weekly decisions, no top-ups, haircut path, slots).
- **Too bad to be true?** The losses are three named, public deal failures of the right size; X-MA's band exit
  would, by construction, have sold them once the annualized spread passed 15%. The 2016–17 years (+4–5% vs BIL ~0.4%) match the
  literature's arb premium before breaks.
- **Break rule accuracy** (hand check before the run, prereg): 8 of 15 flagged filings are real breaks, 7 false
  alarms (early exits a few days before closing, conservative). Missed breaks hit the 365-day time stop.

## What it means

- Merger arb on our point-in-time deal list doesn't beat T-bills after costs in either form: trading the band
  (X-MA, +0.4%/yr at 5 bps, negative at 10) or holding to close (X-MA-H, −0.5%/yr). The spread is too small for a
  10-name long-only book to carry its break risk; real arb funds diversify across many more deals and hedge.
- No backlog item to advance to paper. The idea family is closed on this data; reopening needs a new mechanism
  (e.g. a pre-registered break-risk exit with its own prereg, or many more, smaller positions), not a re-tune.
