# repl: independent data set and first replication (Dec 29 2026)

Scripts: `repl_backtest.py` (B1, R3-1, trend sleeve, partial R4-1), `repl_checks.py` (robustness). Both are fresh code and import
nothing from `alpha_bot`. Data and sources: `../data/README.md` (Yahoo-derived: keep it out of the repo). No 2023+ row was
backtested: the loader refuses any file that reaches 2023.

## Result: the engine and the B1 / R3-1 numbers replicate
5 bp per side on every dollar traded (cash leg too), decide at close, fill next open, cash = 3-month bill.

| Rule, window | | CAGR | Sharpe | Excess Sharpe | Vol | Max DD | Turnover |
|---|---|---|---|---|---|---|---|
| B1 1993-01-29–2015 | mine | 7.96 | 0.626 | 0.433 | 13.75 | −44.90 | 2.48 |
| | repo | 7.97 | 0.626 | 0.433 | 13.75 | −44.90 | 2.48 |
| B1 2007-02-28–2015 | mine | 7.56 | 0.587 | 0.542 | 14.12 | −35.07 | 2.70 |
| | repo | 7.56 | 0.587 | 0.542 | 14.12 | −35.08 | 2.70 |
| B1 DEV 2016-01-04–2022 | mine | 9.62 | 0.755 | 0.672 | 13.34 | −19.53 | 2.69 |
| | repo | 9.62 | 0.755 | 0.672 | 13.34 | −19.53 | 2.69 |
| R3-1 1993–2015 | mine | 8.35 | 0.777 | 0.538 | 11.13 | −20.03 | 3.43 |
| | repo | 8.34 | 0.774 | 0.536 | 11.16 | −20.04 | 3.44 |
| R3-1 DEV | mine | 8.04 | 0.755 | 0.654 | 11.05 | −16.61 | 3.86 |
| | repo | 8.03 | 0.755 | 0.654 | 11.05 | −16.62 | 3.86 |

SPY buy-and-hold also matches (8.95 / 6.63 / 11.60% CAGR; Sharpe 0.548 / 0.404 / 0.672). The tiny R3-1 1993 gap is the
pre-1993 warm-up (repo: VFINX total return; mine: S&P price index). My re-estimated FDM on that index: 1.153 vs frozen 1.132.
So: no look-ahead, cost, fill-timing or cash-accounting error in these rows.
**Limit:** the prices are a separate copy but come from Yahoo too, as the repo's long-history series does. It tests the code,
not the vendor. Second price source for the *signal* (zipline's SPY prices, 1993–2015): Sharpe 0.627 vs 0.628, DD −45.5 vs −44.9.

## Mismatch 1 (P2): the headline Round-1 B1 row
Registry `spy_voltarget` DEV from 2016-02-02 (Alpaca bars): 10.17%, 0.795, excess 0.711, DD −19.92%.
Same rule and window on Yahoo-derived bars: **10.45%, 0.819, excess 0.733, DD −19.53%**. SPY: 12.56% / 0.719 (repo 12.41% / 0.722).
B1's Sharpe lead over SPY is +0.100, not the published +0.073 (+0.074 after the repo's March-2020 fix).
By year, mine / published: 2016 16.8/16.5, 2017 21.7/21.7, **2018 −4.5/−6.5**, 2019 25.1/25.7, 2020 9.5/10.1, 2021 26.5/26.3, 2022 −15.5/−15.7.
SPY 2018 is −4.6%, the repo's table says −5.0%. The repo already knows its Alpaca SPY bars miss 2 dividends and carry 5 late-print
closes in March 2020 (`research/results/data_crosscheck_2026-11.md`). Those March closes cannot explain 2018. My inference, not
proven (no Alpaca bars here): small close differences flip band trades in 2018. The jitter test below shows that is enough.
The error is conservative (B1 understated) and changes no grade. The Yahoo-based rows (0.755) are the ones to quote.

## Finding 2 (P2, interpretation): B1 is a close-price knife-edge at the ±0.02 Sharpe level
I added random noise to the closes used for the signal only (100 draws each, same window; true value 0.819):

| Noise per close | Sharpe mean | SD | Range | 2018 return range |
|---|---|---|---|---|
| 1 bp | 0.819 | 0.004 | 0.809–0.828 | −4.9 … −4.5% |
| 3 bp | 0.814 | 0.009 | 0.788–0.835 | −6.4 … −4.3% |
| 5 bp | 0.816 | 0.011 | 0.790–0.843 | −6.5 … −4.2% |
| 10 bp | 0.817 | 0.015 | 0.771–0.856 | −6.5 … −4.2% |

A 3–5 bp difference in closes can move one year by about 2 points. Consequences: (a) paper vs virtual vs SPY-official B1 can
diverge by ~2 points a year with no bug, so drift alarms and the May 6 verdict should not read that as an execution fault;
(b) Sharpe gaps under about 0.03 between B1 variants (downside-vol, 15/25-day window and so on) can't be ranked.
The starting band state barely matters: starting weights 0.50–1.00 give Sharpe 0.818–0.826, 101 earlier start dates 0.817–0.820.

## Fill timing (not a mismatch)
Next-close instead of next-open fills: B1 1993–2015 0.648 vs 0.626, 2007–15 0.575 vs 0.587, DEV 0.759 vs 0.755. No systematic edge.
Charging nothing on the cash leg adds about 0.005 Sharpe.

## R4-1: only a partial check, NOT a replication
DBC was not found anywhere usable and EFA only as raw closes to July 2016. So I ran the exact allocator and sleeve rules with
4 of 6 sleeve assets (SPY, IEF, TLT, GLD) and next-close fills (closes only).

| DEV 2016–2022 | CAGR | Sharpe | Excess | Vol | Max DD | Turnover |
|---|---|---|---|---|---|---|
| Sleeve, 4 assets | 3.42 | 0.693 | 0.471 | 5.03 | −8.19 | 4.20 |
| repo, 6 assets | 3.55 | 0.748 | 0.516 | 4.82 | −6.28 | 4.46 |
| R4-1, 4-asset sleeve | 7.03 | 0.965 | 0.812 | 7.33 | −10.79 | 3.67 |
| repo R4-1 | 6.69 | 0.899 | 0.751 | 7.52 | −11.33 | 3.73 |

Same size and shape, so the published R4-1 row is plausible, and the allocator rule works as written. It is not verified.
**R7-1 was not attempted:** no UPRO, TMF, UGL, EFO, TYD, DBC or post-2016 EFA. To verify both, someone with Yahoo or Alpaca
access must export EFA and DBC (R4-1) plus the five funds (R7-1) as adjusted open/close to 2022-12-30.

## Extra evidence: B1 on 1928–1992 (rule unchanged, one run, one try)
S&P 500 price index + a flat 4.5%/yr dividend assumption, French monthly bill rate, next-close fills, 5 bp. Approximate.

| Window | B1 CAGR / Sharpe / excess / DD | S&P buy and hold |
|---|---|---|
| 1928–1992 | 9.50 / 0.739 / 0.466 / −61% | 9.95 / 0.590 / 0.398 / −84% |
| 1928–1959 | 8.03 / 0.593 / 0.516 / −61% | 8.76 / 0.475 / 0.426 / −84% |
| 1960–1992 | 10.90 / 0.918 / 0.410 / −36% | 11.08 / 0.826 / 0.385 / −44% |

In all three windows B1 gives up a little return for a shallower fall and a slightly better Sharpe. The only window here where it
made more money than SPY is 2007–2015, which starts just before the 2008 crash (7.56% vs 6.63%).
That fits the repo's own grade: a risk reducer, not a return enhancer.

## Tries counted
B1 and R3-1 frozen rules, 2 fill modes, 1 cost variant, 1 partial sleeve, 1 partial R4-1, 1 long-history run, 500 jitter draws and
112 start-state runs (robustness, no selection). No new rule was proposed.
