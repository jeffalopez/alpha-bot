# Costs, leveraged funds, taxes: are the after-cost results honest? (round 1, reviewer `costs`, Dec 29 2026)

**Short answer.** The backtest engine charges costs fairly. SPY gets the same start, end, slippage and dividends as
every book, and T-bill accrual is right. No error found flips a pre-tax verdict. The weak spots are measurement and
wording. One is time-limited: the tax-loss test that starts at the Dec 31 close has a pass bar it cannot fail in the
usual case. No finding here changes an order. Scripts are in `costs_scripts/` (`po.py` writes the pickle the others read).

## Findings, ranked

### 1. FWD-TLH's "tax value >= 0" bar is close to automatic (P1, decide before the Dec 31 close; no orders)
- `monitor/after_tax.py:295-302` adds rate x net gain for each term separately. Short-term losses are credited at 40.8%
  while long-term gains are taxed at 23.8%, with no netting between them. The law nets them first, and any leftover
  offsets only $3,000 a year of other income (the repo's own `tlh.year_tax` does this correctly).
- So each harvested $1 shows a 17 cent gain by construction. Run (`tlh.py`): $100k, one harvest, sold after 2 years:

  | Harvest at | End value | Module says | Law, no outside gains |
  |---|---|---|---|
  | -5% | +21% | $850 (0.42 pp/yr) | $510 (0.26) |
  | -10% | +21% | $1,700 (0.85) | $510 (0.26) |
  | -20% | +10% | $3,400 (1.70) | $510 (0.26) |

- The study being checked expects 0.0-0.35 pp/yr. Bar 2 of `prereg/fwd_tlh_2026-12.md` would pass on arithmetic, and a
  PASS makes the swap the default for a taxable account.
- `loss_credit: false` does not fix it: it only zeroes a net negative total, it does not net ST against LT.
- What already covers it: the docs disclose the assumption that the investor has other gains. Those must be *short-term*
  gains for 40.8% to be right; Jeff's planned account has none.
- Fix (measurement only): also report the tax value with netting and the $3k cap, and require that to be >= 0 too. The
  prereg allows dated, stricter amendments before day 0. Confidence: high.

### 2. The "post-open cost is about 4 bp" claim: the benchmark change holds up, but the number leaves out missed orders (P1 for the claim)
Re-derived from `execution.csv` and the pass reports: slot2 +4.3, slot3 +3.8, slot6 +5.3, slot5 -0.3, all as published.
- **Was the benchmark picked after seeing the data? Yes. Did that create the result? No.** 50 bp was already the pass's
  own spread guard. Sweeping the cut-off from 5 to 200 bp gives +3.4 to +5.2 bp pooled for slots 2/3/6.
- **The interval is too tight.** The new reference drops 18% of the pooled notional (36% of slot3, 46% of slot6), all of
  it wide-quote fills. Putting those back at their quote mid where one exists gives +5.9 bp, interval -0.5 to +13.2,
  against the published +2.0 to +6.5.
- **Filled orders are capped at +25 bp vs the last trade** by the guard limit, so wide-quote fills cannot show a higher cost.
- **Orders that never filled are left out:** 34 of 545 (3 / 11 / 20 in slots 2 / 3 / 6). Later fill vs arrival price (or
  vs the limit where no arrival price exists) adds about +6 / +25 / +45 bp of filled notional. This is very noisy: a few
  names (IDXX, SAM, ARCB, CARG) dominate, it is mostly the Nov 2-5 start-up, and two orders were never refilled. It does
  not prove a 45 bp cost. It shows the data cannot support "about 4 bp all-in".
- The doc says 563 filled post-open orders; the files hold 545 orders, 511 filled.
- Suggested wording: "about 4-6 bp on orders that fill; missed orders not costed". No trading change. Confidence: high
  on the arithmetic, low on the size of the missed-order cost.

### 3. The new benchmark hides slot5's one expensive fund (P2)
All five of slot5's now-unjudged fills are EFO ($191k), the fund already flagged as a go-live blocker. Notional-weighted
they cost +77 bp vs the IEX mid and +59 bp vs the open. The move from +4.1 to -0.3 bp comes from dropping them. The doc's
"exam slots trade liquid ETFs at 0-1 bp" is untrue for EFO (issuer 30-day median spread now 0.20%). Fix: print EFO on its
own line, or charge half the issuer spread when unjudged.

### 4. Weekly reports for slots 2 and 3 state a cost the backtest never charged (P2, wrong number)
`costlog.digest_line` prints "the backtest assumed X bps". X is SM-1's small-cap model (15 bp floor) for every slot. The
slot3 report of Dec 25 says 39.9 bp and "1.08x the model". `quality_core` and `stmom_top500_long` were tested at a flat 5 bp
(stress 10 / 20). Against 5 bp, the 11 slot3 fills cost 43.0 bp, about 8.6x. True for slot6 only (31.2 modeled, 64.3
paid, 24 fills). Those fills are the few opening orders paper happened to fill, so none of this predicts live auctions.

### 5. Leveraged-fund cost is understated at today's rates, which favours the growth books (P2; partly known)
Measured drag since 2023 minus what the simulation charges, times average DEV weight:

| Fund | Measured | Simulated | bp/yr of equity |
|---|---|---|---|
| UPRO | 2.67% | 1.91% | +27 |
| UGL | 2.48% | 1.69% | +3 |
| EFO | 2.54% | 1.78% | +3 |
| TMF | 2.91% | 2.04% | +2 |
| TYD | 1.79% | 2.08% | -2 |
| **Total** | | | **about +34 bp/yr** |

- The tracking study says this itself, and its "worst" run already fails the +2 pp bar for 1993-2015 (10.76% vs 10.94%).
- Not carried through: SB-3 (slot2's flagship) was tested a day later on the old flat 0.50% spread and never re-run with
  the measured cost model. I expect a loss of roughly 20-35 bp/yr in 1993-2015 (estimate, not run). Its 4 pp lead there
  survives. In 2016-2022 UPRO, TMF and UGL are real prices, so little changes.
- Paper and forward records use the real funds, so they already pay the true cost.

### 6. Research cash earns more than the fund the bot holds (P2, favours the books)
`CASH` accrues the 3-month bill yield with no fee; live cash is BIL. FRED yearly averages vs BIL's returns: CASH was about
0.24 pp/yr higher in 2016-2022 (0.68 pp in 2022) and 0.05 pp in 2008-2015. At DEV cash weights that flatters core by about
7 bp/yr, B1 by 3 and growth by 1. BIL returns are rounded to 0.1, so read this as +-0.05 pp. One study notes the 0.2 pp
gap; the core and B1 result pages do not.

### 7. Recent trading is 2-3.5x the backtest's pace (P2, watch)
After Nov 5 (35 sessions), traded value per year over starting equity: slot1 9.8x (backtest 2.7), slot5 18.3x (6.5-7.8),
slot8 7.9x (3.3-3.7). The virtual twin's decisions show the same swings, driven by the 10% fall, so this looks like the
market and not a bug. At 5 bp the extra trading costs about 55 bp/yr for slot5 while it lasts. The after-tax page's
"8.0x sold a year" should carry the same warning.

### 8. Stale facts (P2)
| Item | In the repo | Now |
|---|---|---|
| FINRA TAF 2027 | `leverage-costs-taxes.md` cost list and `scaling_playbook.py:57`: $0.000232, cap $11.61 | $0.000195, cap $9.79 through 2028 (SR-FINRA-2026-020). `paper_adjust.py` is already right |
| Federal brackets | `tax.py`: 2026 | 2027 out (Rev. Proc. 2026-35): joint 37% above $793,650; 15% gains rate up to $633,600; standard deduction $33,200 |
| California | `tax.py`: 2025, deduction $5,706 / $11,412 | 2026: $5,900 / $11,800; first joint bracket to $22,912 |
| CAT fee | "rate not published" type notes | Fee 2027-1: $0.000008/share (was $0.000001); negligible |
| EFO size | about $25M | $21.8M |

Still right: SEC fee $20.60 per $1M (until 60 days after the FY2027 budget is enacted), UPRO 0.88%, EFO 1.28% gross / 0.95% net.
Not re-checked: Direxion's TMF/TYD fees, UGL's fee, Alpaca's own fee numbers (its pages list none).

**IRA limit and the ladder.** 2027: $7,500 ($8,600 from age 50). Roth phase-out: $158-173k single, $250-260k joint. The
plan is IRA-first with rung R2 at $25,000. Contributions alone cannot reach that before January 2029 (2026 to 2029
limits, under 50, $7,500 each). Alpaca's Broker API docs say rollovers are not supported; its Trading API post mentions
ACATS transfers. `GO_LIVE.md` flags the question but gives no numbers.

## Pre-tax edge each book needs just to tie SPY (taxable account)
My model, not a backtest: SPY returns 10% a year, each book's mix of short-term, long-term and income comes from the C6
ledgers, no losing years. Checked against C6 at $150k income: SPY, B1 and core land within 0.2 pp; growth comes out 0.6 pp
too harsh, so its figures are upper-end. In percentage points a year, 10 / 20 years:

| Household | SPY at the end | B1 | Core | Growth |
|---|---|---|---|---|
| CA, about $600k joint (ST 48.1%, LT 28.1%) | sold | 1.1 / 1.8 | 1.6 / 2.4 | 5.4 / 6.4 |
| CA, about $600k joint | never sold | 3.7 / 3.6 | 4.3 / 4.3 | 9.0 / 9.0 |
| CA top bracket (53.1% / 36.1%) | sold | 1.3 / 2.2 | 1.8 / 2.8 | 5.9 / 7.3 |
| CA, $150k joint (C6's main case) | sold | 0.7 / 1.3 | 0.9 / 1.4 | 2.1 / 2.8 |
| IRA vs SPY in the same IRA | any | 0 | 0 | 0 |

- Stock books (slots 3 and 6), assuming 75% of gains are short-term: about 3.7 pp at $600k over 10 years.
- C6's main household ($150k) is not high-bracket, and the weekly page assumes no state tax. Both understate the hurdle
  for a high-income Californian. The repo assumes California from his time zone; it is not confirmed.
- The IRA-first decision stands, and more strongly for growth.

## Checked and found sound
- `benchmark_equity`: SPY runs through the same engine, dates, next-open fill and slippage; missed dividends patched.
- `cash_index`: bond-equivalent formula, prior day's yield, calendar days / 365, weekends included. Daily compounding
  overstates by about 3 bp/yr at a 5% rate, 1 bp at 3%. `rf_from_levels` alignment is right.
- `synthetic_fund`: daily reset, calendar-day fee, (m-1) financing, gap at the open, splice at inception. It charges
  gross fees, which is conservative. UPRO's 2010-2022 match (1.91 vs 1.91) is in the raw JSON.
- `tax.py`: 2026 federal brackets, netting, wash sales, 60/40 and the CA schedule as coded.
- `small_account.py` / `paper_adjust.py` fee arithmetic, including the TAF pause to Dec 31.
- Small caps: SM-1's model charges 37 bp a side x 4 turns = 1.5%/yr, reasonable for ranks 501-2000. No real auction data
  exists to test it; paper cannot supply it.
- ETF costs: the 5-10 bp charged is conservative for SPY-class funds, too low for EFO and TYD.

## Not verified
- UPRO/TMF/UGL/EFO/TYD tracking was checked from the repo's saved results, not re-run: no price data was reachable.
- Collar misses in the backtests: read the study, did not re-run it.

Sources: [TAF filing](https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-020.pdf) ·
[CAT fee](https://www.finra.org/sites/default/files/2026-12/SR-FINRA-2026-031.pdf) ·
[SEC fee](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) ·
[IRA limits](https://irs.gov/newsroom/401k-limit-increases-to-25500-for-2027-ira-limit-remains-7500) ·
[2027 brackets](https://www.irs.gov/pub/irs-drop/rp-26-35.pdf) ·
[California 2026](https://www.ftb.ca.gov/about-ftb/newsroom/tax-news/2026/10.html) ·
[UPRO](https://www.proshares.com/our-etfs/leveraged-and-inverse/upro) ·
[EFO](https://www.proshares.com/our-etfs/leveraged-and-inverse/efo) ·
[Alpaca IRA docs](https://docs.alpaca.markets/docs/ira-accounts-overview) ·
[Alpaca IRA post](https://alpaca.markets/blog/alpaca-introduces-individual-retirement-accounts-for-trading-api-users/) ·
[T-bill averages](https://fred.stlouisfed.org/data/RIFSGFSM03NA) · [BIL returns](https://chartrow.com/quote/bil/returns)
