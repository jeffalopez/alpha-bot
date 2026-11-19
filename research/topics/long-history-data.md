# Long price history (pre-2016) for ETF robustness checks

> **Last reviewed:** 2026-11-01 · **Re-verify by:** 2027-01-31 (free endpoints change without notice)
> **Grade summary:** A (re-probed 2026-11-01)
> **Related slots:** slot1 B1, slot5 R7-1, slot8 R4-1 (robustness gates)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Long price history (pre-2016) for ETF robustness checks".

## Long price history (pre-2016) for ETF robustness checks

**Researched:** 2026-10-31 (fresh web search plus direct probing of each source; RESEARCH.md
had no entry) · **Re-verify by:** 2027-01-31 (free endpoints change without notice)

**Why:** DEV has about 6 usable years, which allows only about 5 independent trials (see
[Timing… → trial budget](strategy-evidence.md#timing-allocation-ml-and-intraday-evidence-review)). ETF-level
strategies can also be checked on 1993–2015, which includes 2000–02 and 2008. The code is
`data/longhist.py` (`load_long_history`, `long_panels`); the period is
`backtest/periods.py → PRE_DEV`.

**Source comparison (probed 2026-10-31):**

| Source | Status | Adjustment | Terms | Verdict |
|---|---|---|---|---|
| **Yahoo chart API** (`query1.finance.yahoo.com/v8/finance/chart/SYM?period1=0…&events=div,split`) | Works with plain `requests` and a browser User-Agent. No key; full history back to inception (SPY 1993-01-29) | OHLC is split-adjusted. Dividend events (including mutual-fund capital-gain distributions) carry ex-dates. `adjclose` = split + dividend | Unofficial. Secondary summaries of Yahoo's terms: personal, non-commercial use only; redistribution and automated collection "without permission" are forbidden (primary text not re-read). A gray zone: acceptable for private research at low request rates, never for redistribution | ✅ **Chosen** (ETFs + proxies) |
| **FRED** (`fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3`) | Works, no key. DTB3 daily since 1954 | n/a (yield series) | US-government data, public domain (cite FRED) | ✅ **Chosen** for the cash proxy |
| Stooq CSV (`stooq.com/q/d/l/?s=spy.us&i=d`) | **Blocked.** Returns a JavaScript proof-of-work page. Since early 2026, downloads need a CAPTCHA-issued API key and have undisclosed quotas (pandas-datareader issue #1012) | Stooq's US data is split- and dividend-adjusted | Personal use | ❌ Can't be automated now |
| Tiingo free tier | Needs an account and an API key (a CLAUDE.md §3 credentials trigger). About 500 symbols/month, 50 requests/hour, 1,000/day (third-party figures) | Good adjusted OHLC | Personal use, no redistribution | Backup only. Jeff would have to create a key |
| yfinance (Python library) | Wraps the same Yahoo endpoint | Same | Same | Not needed: one `requests` call does the job without a new dependency |

*Audit 2026-11-01 (**A**, re-probed):* the Yahoo chart call still works (SPY from 1993-01-29, 8,497 bars,
136 dividends). FRED DTB3 CSV works with no key. Stooq still serves a JavaScript challenge page. Yahoo's
terms and the Tiingo limits are **C**. "Alpaca's SIP daily close includes post-close prints" is **C**
(it fits the data but isn't confirmed by Alpaca). Re-verify by stays 2027-01-31.

**Adjustment method (ours):** we start from Yahoo's split-adjusted OHLC and its dividend
events. Every bar before an ex-date is multiplied by `1 − D/close(ex−1)` (the CRSP/Yahoo
method), using only ex-dates ≤ the requested `end`, and the series is normalized so the last
close is the real price. Over 1993–2015 this reproduces Yahoo's own `adjclose` to **0.0 bp**
on every ETF and proxy, except where we repaired a bad record (see the next list). Volume is
split-adjusted shares.

**Data defects found and handled:**
- **Misdated distributions.** Yahoo stamped VUSTX's 6.4% Dec-1992 distribution on 12-31
  instead of the real ex-date, 12-11, which creates a fake −5.7% day and a fake +6.8% day.
  `repair_dividend_dates()` moves a ≥2.5% distribution to the matching NAV drop within 30
  days, but only when that drop is ≥4σ of the window's other daily moves. It fires once
  across all 23 series (VUSTX 1992). A looser rule made false moves in Dec-2008 (VGTSX, VNQ),
  so the σ guard matters.
- Mutual-fund proxies are NAV-only: open = high = low = close, volume 0. Because the vector
  engine fills at the next open, these fill at the next day's NAV, a one-day delay.

**Cross-validation vs Alpaca (adjustment=all).** DEV 2016-01-04 → 2022-12-30: 1,761 daily
close-to-close returns per ETF, on identical calendars (no missing days on either side).

| ETF | Max \|daily diff\| | Date | Days > 10 bp | Corr | CAGR Yahoo | CAGR Alpaca | CAGR diff |
|---|---|---|---|---|---|---|---|
| SPY | 269 bp | 2020-03-13 | 44 | 0.9948 | 11.63% | 11.48% | **+15.4 bp** |
| QQQ | 18 bp | 2022-09-19 | 2 | 1.0000 | 14.45% | 14.50% | −5.4 bp |
| IWM | 140 bp | 2020-03-17 | 47 | 0.9989 | 8.23% | 8.23% | +0.1 bp |
| EFA | 216 bp | 2020-03-17 | 7 | 0.9983 | 4.83% | 4.83% | +0.0 bp |
| EEM | 126 bp | 2020-03-17 | 28 | 0.9994 | 4.97% | 4.97% | +0.1 bp |
| TLT | 18 bp | 2016-08-01 | 3 | 0.9999 | −0.66% | −0.69% | +2.7 bp |
| IEF | 14 bp | 2016-08-01 | 1 | 0.9999 | 0.22% | 0.20% | +2.0 bp |
| AGG | 263 bp | 2020-03-13 | 6 | 0.9377 | 0.84% | 0.79% | +5.0 bp |
| GLD | 321 bp | 2020-03-17 | 8 | 0.9912 | 7.42% | 7.42% | 0.0 bp |
| DBC | 139 bp | 2018-12-26 | 6 | 0.9992 | 9.82% | 10.04% | −21.4 bp |
| VNQ | 957 bp | 2020-03-17 | 16 | 0.9735 | 4.72% | 4.72% | +0.3 bp |
| BIL | **10,003 bp** | 2017-11-30 | 1 | 0.0004 | 0.89% | 11.41% | **−1,052 bp** |
| SHY | 5 bp | 2016-08-01 | 0 | 0.9970 | 0.58% | 0.57% | +0.9 bp |

What explains the gaps (checked against raw bars and dividend records):
- **Alpaca's adjusted BIL series is broken.** It doesn't apply BIL's 1-for-2 reverse split on
  2017-11-30, so Alpaca shows a fake **+100% day**. Yahoo has it right. **Fixed 2026-10-31 in
  the loaders** (`data/corporate_actions.py`, used by `BulkBars` and `AlpacaDataSource`): Alpaca's
  own corporate-actions feed lists the split (`reverse_splits`, ex 2017-11-30, old_rate 2 →
  new_rate 1), so the repair is evidence-based. Repaired Alpaca BIL: DEV CAGR 0.89% (Yahoo 0.89%),
  max daily move 0.06%. A scan of all 1,252 cached adjusted symbols found no other unadjusted
  split in DEV (52 clean-ratio jumps checked; the rest are real moves or already adjusted).
- **Alpaca misses two SPY dividends** (ex-dates 2016-03-18 and 2018-06-15, about 0.5% each):
  the Alpaca adjusted/raw ratio doesn't step on those dates, and Alpaca's corporate-actions feed
  doesn't list them either. That accounts for SPY's +15 bp/yr, so our DEV SPY benchmark is
  understated by about 1% in total. The effect is small and slightly favors strategies when
  they're compared with SPY. **Fixed 2026-10-31** (`data/benchmark.py`,
  `benchmark_total_return`): Alpaca bars are kept and only the missed distributions are patched
  from longhist's Yahoo dividend calendar (detected where the adjusted/raw factor fails to step by
  `1 − D/close`). It patches exactly those two dates; patched SPY DEV CAGR is 11.633% vs Yahoo
  11.634% (unpatched 11.480%), on identical calendars. We patch Alpaca rather than use Yahoo total
  return directly so the benchmark keeps the same SIP closes as the strategy panels (Yahoo's
  official closes differ by up to ~2.9% on single March-2020 days, which would add noise to
  excess returns). `research.run_dev` and `holdout.run_holdout` patch by default.
  **⚠ Prior DEV SPY benchmark figures were understated by ~15 bp/yr.** Every registry row and
  every SPY CAGR/Sharpe quoted in this file before 2026-10-31 used unpatched Alpaca SPY (e.g. SPY
  DEV CAGR ≈ 11.48% should read ≈ 11.63%). Those rows were not re-run or edited; strategy edges
  vs SPY quoted there are ~0.15%/yr too generous. Rows from patched runs carry
  `[bench:spy_tr_patched]` in `notes`.
- **On volatile days, Alpaca's daily close isn't the official close.** On 2020-03-12 Alpaca's
  raw SPY close is 255.24 vs the official 248.11 (Yahoo); on 03-18 it's 235.69 vs 240.00.
  This fits post-close prints being included in the SIP daily bar (likely, not confirmed).
  It's noise rather than bias: IWM, EFA, EEM, GLD, and VNQ CAGRs agree to <1 bp. It
  explains every large single-day diff in March 2020.
- DBC 2018-12-26: a one-day 136 bp disagreement around the Dec-2018 distribution (ex
  12-24). It's unresolved which vendor is right. Cost: −21 bp/yr over DEV.
- **22 more ETFs checked 2026-10-31** (round 5: MDY, EWJ, EWG, EWU, EWC, EWA, EWZ, FXI, the nine
  sector SPDRs, TIP, LQD, HYG, SLV, UUP; `longhist_checks.py crossval --symbols … --fetch`, which
  downloads missing Alpaca DEV bars): identical calendars, CAGRs within ±12 bp/yr (sector SPDRs
  +5 to +12 bp, consistent with Alpaca missing some distributions, as for SPY). Two Alpaca defects:
  **XLF's adjusted bars ignore the 2016-09-19 XLRE spin-off** (a fake −17.8% day, CAGR −282 bp/yr;
  Yahoo treats the spin-off as a price adjustment and is continuous), and **EWA has a bad
  2019-03-06 print** (+10.0%, then −9.3% the next day). Large March-2020 one-day gaps (EWZ 922 bp,
  XLE 577 bp, MDY 318 bp) are the known SIP-close timing noise; two-day sums agree. **Repaired
  2026-11-18** in every Alpaca loader (`data/corporate_actions.KNOWN_BAR_PATCHES`, applied by `BulkBars` and
  `AlpacaDataSource` after the split repair): XLF's 2016-03-18, 06-17 and 09-19 ex-date returns are set to the
  official ones (CAGR gap vs Yahoo −282 → +8 bp/yr), EWA's 2019-03-06 close to the official 21.41-equivalent.
  Their March-2020 late prints remain (the generic late-print class, `data/panel_fixes.py`).
- Bond ETFs: 5–18 bp one-day differences on a few ex-dates (dividend timing).

**Proxies for pre-inception history** (`extend=True`, Yahoo tickers), with tracking measured
over each overlap (ETF inception → 2022):

| ETF | Proxy | Starts | Monthly corr | Tracking error (ann.) | CAGR proxy − ETF |
|---|---|---|---|---|---|
| SPY | VFINX (Vanguard 500) | 1980 | 0.998 | 0.9% | +0.9 bp |
| QQQ | ^NDX (price only, no dividends) | 1985-10 | 0.999 | 0.9% | −55 bp |
| IWM | NAESX (Vanguard Small-Cap) | 1980 | 0.990 | 2.9% | +102 bp |
| EFA | VGTSX (Total International, includes EM) | 1996-04 | 0.987 | 2.9% | +44 bp |
| EEM | VEIEX | 1994-05 | 0.982 | 4.1% | +45 bp |
| TLT | VUSTX (active long Treasury) | 1986-05 | 0.991 | 2.4% | −9 bp |
| IEF | VFITX (active intermediate Treasury) | 1991-10 | 0.981 | 2.3% | −47 bp |
| AGG | VBMFX | 1986-12 | 0.970 | 1.0% | +4 bp |
| VNQ | VGSIX | 1996-05 | 0.9995 | 0.7% | −9 bp |
| SHY | VFISX | 1991-10 | 0.957 | 0.5% | +26 bp |

There's no proxy for **GLD** (starts 2004-11) or **DBC** (starts 2006-02). The free
candidates track badly: GC=F is front-month futures from 2000 with roll jumps, and ^SPGSCI is
a spot index with no roll yield or collateral. For **BIL** (starts 2007-05), use `CASH`
instead. `CASH` is built from DTB3 (bond-equivalent yield, accrued daily at the previous
day's rate). Against BIL over 2007–2022 it returns 0.78% vs 0.65% CAGR; the 13 bp gap is
about BIL's expense ratio.

**What it means for the bot:**
- PRE_DEV = 1993-01-29 → 2015-12-31, SPY's own history. With `extend=True`, SPY and IWM reach
  back to 1980 through proxies. Proxies are second-best: use them to ask "does it survive the
  1980s and 1987?", not for headline numbers.
- A multi-asset ETF strategy's window is limited by its youngest ETF. GTAA-5 with DBC and VNQ
  has a real window of 2006-02 → 2015 (which still covers 2008); it's longer only with
  proxies.
- Run each finished DEV candidate on PRE_DEV **once**, log it as `kind="robustness_predev"`
  (`periods.run_predev`), and never re-tune after seeing the result.
- The Alpaca BIL bug is fixed in the loaders (2026-10-31); DEV results that held BIL before
  `stock_inputs.repair_unadjusted_splits` existed are still suspect.

Sources: [pandas-datareader #1012 (Stooq key)](https://github.com/pydata/pandas-datareader/issues/1012) ·
[Fund Manager forum: Stooq limits](https://fundmanagersoftware.com/forum/viewtopic.php?p=28786) ·
[Stooq on API Evangelist](https://providers.apievangelist.com/providers/stooq/) ·
[Tiingo docs: rate limits](https://www.tiingo.com/documentation/general) ·
[QuantStart: Tiingo coverage](https://www.quantstart.com/articles/evaluating-data-coverage-with-tiingo/) ·
[yfinance README (points to Yahoo's terms)](https://github.com/ranaroussi/yfinance) ·
[FRED DTB3](https://fred.stlouisfed.org/series/DTB3) ·
[Faber, A Quantitative Approach to Tactical Asset Allocation](https://papers.ssrn.com/abstract=962461)
