# RONI-1: Roni's "Investing 101" method, rules-based, DEV 2017–2022: ❌ FAIL (grade C)

Run once on 2026-11-01 (Mac, DEV only, nothing from 2023 on) · pre-registration
[`research/prereg/explore_roni_method.md`](../prereg/explore_roni_method.md) (committed before the run) · code
`strategies/explore_roni.py` (`roni_method`), runner `scripts/explore_roni_method.py` · registry: 13 rows tagged
`[family:roni_method]` in `research/trials.csv` (registry N after logging: **499 trials**).

## Plain-English verdict (for Jeff)

**No, the method does not beat the S&P 500 (SPY) on our test period, after costs and adjusted for risk.**
We turned the parts of Roni's deck a computer can do into fixed rules and ran them on the 500 biggest US stocks
as they actually were each month from the end of 2016 to the end of 2022:

- **Full method:** +6.7% a year vs SPY's +11.2%. Risk-adjusted (Sharpe) 0.48 vs SPY's 0.64. It did fall less in
  the worst slump (−26% vs −34%), mostly because it sat partly in cash.
- **It made money, and it still lost to the index.** It was up in 4 of 6 years (flat in 2018, −19% in 2022) and
  grew $100k to about $148k, but plain SPY grew it to about $189k. "I was profitable" and "I beat the index"
  are different claims.
- **Which step matters?** The chart-timing rule (only hold a stock above its 200-day average) **cost the most**:
  without it the method made +10.2% a year (Sharpe 0.57), close to SPY but still behind (about −0.6 points a year,
  well inside the noise). The trend rule bought a smaller drawdown with about 3.5 points a year of return. The
  insider-buying boost changed almost nothing (it touched only 1–20 stocks a month) and was slightly negative.
- **None of the 9 variants we pre-registered beat SPY**, so this isn't one unlucky setting.
- **Grade C** (inside the noise; we can't say it's worse than SPY with confidence either, but there is no sign of
  an edge). It stays a research result: no paper account, strategy or live code changed.

Steps 1–2 of the deck (reading the 10-K and earnings calls) were **not tested**: a computer would need an AI
model to read them, which is a paid service we don't use without Jeff's OK. A good human reader might add value
there; this test can't say.

## What exactly was tested (steps 3–7)

| Deck step | Rule used (all point-in-time: SEC filings by filing date + 1 day, Form 4 by filing date) |
|---|---|
| 1–2 Read 10-K, earnings calls | **omitted** (needs a paid LLM read) |
| 3 Balance sheet | total debt / total assets < 0.50 ("no more debt than assets", made stricter so it bites) |
| 4 Income statement | revenue and net income both positive and growing (latest 12 months vs the 12 before); R&D allowed; rank by gross profitability |
| 5 Insider buying | +0.10 rank boost when more insiders bought than sold on the open market (last 90 days, plans excluded) |
| 6 Chart timing | hold only while the stock is above its 200-day average (a stand-in for chart support) |
| 7 Risk rules | 25 names, equal slots, scale in 1/3 per month over 3 months, 10% cap, rules-based exits, rest in T-bills (BIL) |

Universe = the A1 panel (top 500 by dollar volume as of each date, `dq1` fixes, −30% delisting haircut).
Window: first decision 2016-12-30 → 2022-12-30 (a 200-day average needs a year of history; our price data starts
2016-01-04), SPY total return over the same dates. Costs 5 bps per side (A1's model), stress at 10 / 20 bps and
a per-name spread model (`costs.range_cost_bps`, floor 5 bps: average 21.8 bps).

**How it differs from what we tested before:** A1 `quality_core` ranks 50 names on a GP + accruals + issuance
composite, fully invested; A2/A3 add an insider-*buyer count* as one of 6–7 ranks; X3 tests opportunistic insider
buys. RONI-1 is the first with hard leverage/growth screens, a *net* buyer-minus-seller insider boost, a per-stock
trend gate into cash, and scale-in (prereg table).

## Results (5 bps unless noted; Sharpe in excess of T-bills; SPY 0.573, CAGR 11.2%, max DD −33.8%)

| Config | Sharpe | CAGR | Max DD | Beta | Turnover/yr | Excess vs SPY /yr | PSR(excess) |
|---|---|---|---|---|---|---|---|
| **main** | 0.404 | 6.7% | −26.1% | 0.70 | 4.9 | −4.7% | 0.14 |
| ablation `no_insider` | 0.429 | 7.1% | −25.8% | 0.69 | 4.9 | −4.3% | 0.16 |
| ablation `no_trend` | 0.507 | 10.2% | −33.4% | 0.98 | 2.7 | −0.6% | 0.44 |
| debt/assets 0.375 / 0.625 | 0.455 / 0.429 | 7.9% / 7.0% | −27.4% / −26.2% | | | −3.5% / −4.5% | 0.22 / 0.15 |
| 19 / 31 names | 0.318 / 0.460 | 5.3% / 7.7% | −27.9% / −26.0% | | | −6.0% / −3.9% | 0.09 / 0.19 |
| boost 0.075 / 0.125 | 0.403 / 0.386 | 6.7% / 6.4% | −26.1% / −26.3% | | | −4.7% / −5.0% | 0.14 / 0.12 |
| main @ 10 / 20 bps | 0.389 / 0.359 | 6.5% / 5.9% | | | | | 0.13 / 0.10 |
| main @ spread model | 0.354 | 5.9% | −26.5% | | | −5.5% | 0.10 |

Per year, main / no_trend / SPY: 2017 +23.2 / +16.6 / +20.9 · 2018 −0.2 / +4.3 / −4.5 · 2019 +14.9 / +23.0 / +31.1 ·
2020 +11.6 / +22.9 / +18.5 · 2021 +15.4 / +22.5 / +28.6 · 2022 −18.8 / −20.4 / −18.2 (%). Sub-periods (Sharpe, rf = 0):
main 2017–19 0.96 vs SPY 1.16, 2020–22 0.16 vs 0.41. The trend gate cost 11 points in 2020 and 8 in 2019, and
saved only 1.6 points in 2022: the usual pattern of a trend filter in a V-shaped crash and a strong bull market
(sell after the fall, re-buy higher), as with B2 in round 1. Its turnover is also twice `no_trend`'s (4.9 vs 2.7).

**Gates (pre-registered, all fail):** PSR(excess) 0.14 (bar 0.80) · DSR 0.02 with N = 499 (bar 0.95) · Hansen SPA
over the 9-config family p(SPA_c) = 1.00 (every config's mean excess is negative; best `no_trend` −0.6%/yr,
t −0.17) · Carver speed limit at 10 bps: absolute PASS (cost 0.030 vs 0.124), excess FAIL (no pre-cost edge:
pre-cost excess Sharpe −0.42) · Harvey-Liu BHY excess Sharpe −0.44 · Sharpe at 20 bps 0.36 < SPY 0.57 · CSCV
PBO 0.59 · plateau: no neighbour reaches PSR 0.70 · IC of the main score +0.023 (t 1.32, 71 months; bar t ≥ 2).

## How much came from 2016–2022 tech leadership?

- **Tech names drove the method's gains, but it missed the giants that drove SPY.** Tech stocks (today's SIC
  3570–3579, 3600–3699, 7370–7379) averaged 19% of the portfolio and supplied **4.9 of its 8.8 points a year** of
  (arithmetic) return, about 55% (2020 alone: +12.8 points; 2022: −5.8). Top contributors: ADBE, AMD, INTU, VEEV,
  NOW, RHT, plus retailers ORLY, TSCO, LULU.
- The mega-cap leaders (Apple, Microsoft, Amazon, Alphabet, Meta, Nvidia, Tesla, Netflix) averaged only **2.8%**
  of the portfolio (0.4 points a year), while the cap-weighted S&P 500 held them at very roughly 15–25% over the
  period (approximate, not computed here). Equal-weighting 25 screened names structurally underweights the
  largest winners.
- Context: the tech sector ETF XLK returned **18.5% a year** (price only) on the same dates vs SPY's 11.2%. Our
  window is a tech-led bull market, which favors a cap-weighted index over an equal-weight stock picker.
- Without the trend gate tech supplied 3.8 of 12.4 points a year (31%): the screened stocks did fine on their own;
  the timing rule is what sank the full method.

## Why "profitable 6 years in a row" isn't "beat SPY"

1. **A rising market makes almost everyone profitable.** From 2020 to 2025 US stocks mostly went up (one bear year,
   2022). Making money in that stretch says little; the question is whether you did better than simply owning
   the index for the same risk. Our test shows exactly this gap: profitable overall, still ~4.5 points a year
   behind SPY.
2. **Most professional stock pickers trail the index over long periods.** S&P's SPIVA U.S. Year-End 2025 scorecard:
   **85.6% of actively managed US large-cap funds underperformed the S&P 500 over the 10 years to 2025**, and
   past winners rarely keep winning (SPIVA persistence scorecard) [A, official data; from RESEARCH.md →
   practitioner-lessons, verified 2026-11-01, no new search]. Sources:
   [SPIVA U.S. Year-End 2025](https://www.spglobal.com/spdji/en/spiva/article/spiva-us-year-end-2025/) ·
   [Persistence scorecard YE2025](https://www.spglobal.com/spdji/en/documents/spiva/persistence-scorecard-year-end-2025.pdf).
3. **Six years is short.** Detecting a real +0.3 Sharpe edge at 95% confidence takes decades of data
   ((2/0.3)² ≈ 44 years); six good years are consistent with luck or with simply holding stocks in a bull market.
4. **Self-reported results skip the comparison.** Without the index return over the same dates, the same
   deposits/withdrawals and the same risk, "profitable" can't be ranked.

## Caveats (what this test can't say)

- Steps 1–2 (judgment from reading filings and calls) are omitted; Roni's own picks may differ from any rule set.
- DEV was already studied (A1, B2, X3), so this is exploration-grade evidence, not a clean out-of-sample test; no
  holdout look was taken (an exploration that fails doesn't earn one).
- SIC codes are today's, not point-in-time; financials are never held (no gross profitability, as in A1).
- The first launch crashed on a plumbing bug before any backtest (it had printed only the IC line); fixed in
  commit 5436161, spec unchanged, run once.

**Grade C.** Nothing to promote. If anything is worth a later look, it is the screened GP portfolio without the
trend gate (`no_trend`, ≈ SPY), and only as a new pre-registration on different data.
