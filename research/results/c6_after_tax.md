# C6: after-tax analysis of the live candidates (taxable account)

**Date:** 2026-11-01 · **Author:** Claude (campaign agent C6) · **Windows:** PRE_DEV 1993-01-29 → 2015-12-31 and
DEV 2016-01-04 → 2022-12-30 only (the holdout was never loaded) · **Re-verify tax figures by:** 2027-01-31
(2027 brackets; CA 2026 schedules) · **Code:** `src/alpha_bot/backtest/tax.py`, `scripts/tax_analysis.py`,
`tests/test_tax.py` · **Raw output:** `reports/tax/after_tax_250000.json`, `reports/tax/after_tax_10000.json`

**Not a trial.** Strategies, parameters and pre-tax fills are unchanged, and nothing is logged to `research/trials.csv`.
Lot methods and wash-sale scenarios are accounting choices applied to the same fills. Proposals below that would
change trades are marked as needing a pre-registration.

## Plain English for Jeff

- **Taxes take a big bite, and they hurt the trading strategies more than plain SPY.** Buying SPY and holding it
  means you pay tax only on its small dividends each year. The big gain is taxed once, when you sell, and only
  at the lower long-term rate. Every one of our strategies sells along the way, so it pays tax every year, and
  some of that tax is at your full salary rate.
- **In a regular (taxable) account in California, none of the strategies clearly beats SPY after tax.**
  - The growth book (`core_growth`) beats SPY by about 2.5 points a year before tax. After tax that falls to
    about 0.7 points in 1993–2015, and it turns into a loss in 2016–2022. Over 75% of its gains are short-term,
    so they're taxed like salary.
  - B1 and the core portfolio still have lower risk than SPY. In 1993–2015, though, B1's
    "return per unit of risk" edge disappears once you compare it with SPY that you simply never sell.
  - The core portfolio keeps a clear risk advantage after tax. It just earns less.
- **In an IRA or Roth IRA none of this applies.** There's no tax on trades inside the account, so every strategy
  keeps its full pre-tax result. That's where these strategies belong if the money gets large.
- **For the planned $5–10k test, a taxable account is still fine.** The difference is about $100–$350 a year.
  Two cheap protections:
  1. If you (or your wife) buy an S&P 500 fund in a 401(k) or IRA every payday, a loss B1 takes on SPY can be
     wiped out by the "wash-sale" rule. At $10k that cost about 0.9 points a year in the 1993–2015 test. The fix
     is a 401(k) fund that tracks a *different* index (for example total US market), or a bot that trades a
     different-index fund.
  2. A broker that lets you sell your highest-cost shares first ("HIFO") saves 0.1–0.7 points a year. Alpaca
     doesn't offer that today.
- **Before moving the $250k:** ask a CPA or fee-only advisor which retirement accounts can hold it (IRA rollover,
  Roth conversion). If it has to stay taxable, prefer SPY plus the core portfolio and keep the growth book out.

## Method (what `backtest/tax.py` does)

1. **Fills.** The vector engine's fills are rebuilt from its weights: shares = weight × equity / adjusted close.
   They're priced at the open ± 5 bps, so slippage lands in basis and in proceeds. Check: ledger shares
   match the engine to ≤ 2e-15 of equity. Realized + unrealized + income matches the engine's P&L to the same
   precision (`recon_*` in the JSON).
2. **Lots.** FIFO (Alpaca's behavior) by default, with HIFO, LIFO and MINTAX as alternatives. A holding is
   long-term only if sold *more than* one year after purchase (Pub. 550: bought 2020-01-02 → long-term from
   2021-01-03).
3. **Distributions.** Taken from the same Yahoo dividend records that build the total-return prices (the proxy
   fund's records before ETF inception). They're taxed when paid and reinvested as a new lot (DRIP), so they
   match the total-return backtest.
   - Assumed character:
     - SPY: 95% qualified.
     - EFA: 70% qualified.
     - IEF/TLT: interest, CA-exempt as US Treasury.
     - CASH (T-bill index, BIL live): the whole return is interest, CA-exempt.
     - Leveraged funds UPRO/EFO/TYD/TMF: 0% qualified (swap income is ordinary).
   - In the leveraged funds' synthetic years, a yearly yield equal to their 2009–2022 actual average was assumed
     (UPRO 0.25%, EFO 0.10%, TYD 2.5%, TMF 1.5%).
   - Yahoo combines capital-gain distributions with dividends, so all of them are treated as dividends. That's
     conservative for the bond funds.
4. **Wash sales (§1091).** Any loss is matched to purchases of the same security within ±30 days: shares
   bought before the sale and still held, the bot's own later buys, and `external_buys` in other accounts. They
   are matched earliest first, and each share replaces only once. The disallowed loss goes into the
   replacement's basis, and the holding period is tacked on. An IRA/401(k) replacement loses the loss for good
   (Rev. Rul. 2008-5). Simplification: DRIP lots created *after* a loss sale aren't counted as replacements.
5. **Special kinds.**
   - GLD is a grantor trust: long-term gains are "collectibles," taxed at most 28%.
   - **DBC and UGL are K-1 commodity pools holding futures: Section 1256 applies.** They're marked to market
     every Dec 31 and taxed 60% long-term / 40% short-term regardless of holding period, with no wash-sale rule.
     (The C6 brief assumed §1256 doesn't apply, but it does for these two. Pub. 550's 60/40 text was checked this
     session. ProShares' UGL page says it issues a K-1.)
6. **Law.**
   - Federal, 2026 (Rev. Proc. 2025-32):
     - Brackets: single 10% to $12,400 … 37% above $640,600; MFJ 10% to $24,800 … 37% above $768,700.
     - Standard deduction $16,100 single / $32,200 MFJ.
     - Long-term gains and qualified dividends: 0% up to $49,450 / $98,900 of taxable income, 15% up to
       $545,500 / $613,700, then 20%.
     - 3.8% NIIT above $200k / $250k MAGI.
     - Net capital losses: $3,000 a year against ordinary income, with ST/LT carryover (short-term used first).
     - The 28% collectibles cap.
   - **State: CA by default** (an assumption from Jeff's Pacific time zone; it's a parameter): FTB 2025 schedules
     (2026 isn't published), standard deduction $5,706 / $11,412, all gains taxed as ordinary income, Treasury
     interest exempt, +1% above $1M.
   - Tax each year = tax(wages + portfolio) − tax(wages alone). It's paid at the year's last close by selling
     pro rata. A refund (losses against wages) is reinvested.
   - Today's 2026 law, in today's dollars, is applied to every past year. Over 23 years the bracket thresholds
     don't grow with the portfolio, which slightly overstates PRE_DEV taxes for every strategy.
7. **End of window.** Three numbers:
   - **gradual**: the headline. Everything is sold at the end, and the gain is taxed as 10 equal yearly slices
     at the same income.
   - **lump**: sold in one year, so the gain jumps brackets.
   - **held**: never sold, with deferred gains untaxed.

   SPY's after-tax result depends almost entirely on this choice. The strategies realize their gains as they go,
   so it barely matters for them.

Households:
- MFJ $150k wages, CA (main).
- Single $100k, CA.
- MFJ $300k, CA.
- MFJ $150k with no state tax.

Starting capital $250k (Jeff's possible future amount). A $10k run is shown for the first live test.

## Results ($250k start, FIFO, after-tax CAGR = gradual exit; lump / held in brackets)

### PRE_DEV 1993-01-29 → 2015-12-31

| Strategy | Pre-tax CAGR | Vol | Max DD | MFJ $150k CA | Single $100k CA | MFJ $300k CA | MFJ $150k no state | Short-term share of gross realized gains | Trades/yr |
|---|---|---|---|---|---|---|---|---|---|
| SPY B&H | +8.94% | 18.9% | −55.2% | +7.59% (7.36 / 8.47) | +7.58% | +7.41% | +8.09% | n/a (no sales) | 0 |
| B1 `spy_voltarget` | +7.96% | 13.8% | −44.9% | +6.17% (6.16 / 6.29) | +6.14% | +5.94% | +6.77% | 17% | 18 |
| R4-1 `core_portfolio` | +7.80% | 7.9% | −12.5% | +6.01% (6.01 / 6.00) | +5.98% | +5.66% | +6.51% | 28% | 88 |
| R7-1 `core_growth` | +11.48% | 20.1% | −45.4% | +8.30% (8.29 / 8.22) | +8.10% | +7.81% | +9.16% | 91% | 220 |

### DEV 2016-01-04 → 2022-12-30

| Strategy | Pre-tax CAGR | Vol | Max DD | MFJ $150k CA | Single $100k CA | MFJ $300k CA | MFJ $150k no state | Short-term share | Trades/yr |
|---|---|---|---|---|---|---|---|---|---|
| SPY B&H | +11.60% | 19.0% | −33.7% | +9.35% (9.17 / 11.15) | +9.33% | +8.96% | +10.22% | n/a | 0 |
| B1 | +9.62% | 13.3% | −19.5% | +7.41% (7.41 / 7.24) | +7.38% | +7.01% | +8.20% | 15% | 18 |
| core_portfolio | +6.69% | 7.5% | −11.3% | +5.14% (5.14 / 5.00) | +5.12% | +4.85% | +5.65% | 21% | 100 |
| core_growth | +13.16% | 19.3% | −28.8% | +8.97% (8.97 / 8.97) | +8.79% | +8.27% | +10.26% | 76% | 239 |

### Tax drag (pre-tax − after-tax CAGR, main household, gradual) and tax paid per year

| Strategy | Drag PRE_DEV | Drag DEV | Mean tax paid / equity / yr (PRE_DEV, DEV) | Worst year | Drag at $10k (PRE_DEV, DEV) |
|---|---|---|---|---|---|
| SPY | 1.35 pp | 2.24 pp | 0.43%, 0.40% | 0.7% | 1.24, 2.14 pp |
| B1 | 1.80 pp | 2.21 pp | 1.51%, 2.15% | 11.2% (a big de-risking sale of old lots) | 1.35, 2.12 pp |
| core_portfolio | 1.79 pp | 1.55 pp | 1.65%, 1.57% | 6.2% | 1.67, 1.50 pp |
| core_growth | 3.18 pp | 4.19 pp | 2.87%, 3.66% | 10.6% | 2.71, 3.22 pp |

Notes on the drag:
- SPY's DEV drag is mostly the end-of-window sale of 7 years of gains. Held, its drag is 0.45 pp a year: just the
  tax on dividends.
- About 27–36% of every strategy's tax is California's.
- core_growth ends DEV with $73k of unused short-term loss carryover, mostly from 2022. It isn't credited, so
  its DEV figure is a little pessimistic.

### Does the ranking vs SPY change? (main household; after-tax CAGR − SPY's, and CAGR ÷ pre-tax vol)

| Strategy | PRE_DEV pre-tax | PRE_DEV after-tax | DEV pre-tax | DEV after-tax |
|---|---|---|---|---|
| SPY | 0 / 0.47 | 0 / 0.40 (held: 0.45) | 0 / 0.61 | 0 / 0.49 (held: 0.59) |
| B1 | −0.98 pp / 0.58 | −1.43 pp / 0.45 | −1.98 pp / 0.72 | −1.95 pp / 0.56 |
| core_portfolio | −1.14 pp / 0.98 | −1.59 pp / 0.76 | −4.91 pp / 0.89 | −4.21 pp / 0.68 |
| core_growth | **+2.54 pp** / 0.57 | **+0.71 pp** / 0.41 | **+1.56 pp** / 0.68 | **−0.39 pp** / 0.47 |

(CAGR ÷ vol is a simple return-per-risk ratio, not the registry's excess Sharpe. Taxes barely change volatility,
since they scale the book, so the ratio moves with after-tax CAGR.)

- **core_growth:** its CAGR lead over SPY falls by 1.8–2.0 pp a year. It flips negative on DEV for CA households,
  and on DEV with no state tax it's +0.05 pp. Its return-per-risk falls to SPY's level or below (0.41 vs 0.40–0.45
  on PRE_DEV; 0.47 vs 0.49–0.59 on DEV). **In a taxable account it no longer beats SPY on any measure.**
- **B1:** its return-per-risk edge shrinks from +0.11 to +0.05 vs SPY taxed at a gradual sale (PRE_DEV), and to
  0 vs SPY that is never sold (0.45 vs 0.45). On DEV it goes from +0.11 to +0.07, and to −0.03 vs SPY held.
  **After tax, B1's risk-adjusted edge is within noise or gone.**
- **core_portfolio:** keeps a large return-per-risk lead (0.76 vs 0.40–0.45; 0.68 vs 0.49–0.59). The CAGR gap
  to SPY stays where it was (it's a low-volatility book).
- The ranking is the same for all four households, except that with no state tax core_growth ties SPY on DEV
  (+0.05 pp).
  - core_growth: higher income (MFJ $300k: NIIT, 24–32% brackets) widens its gap to SPY by about 0.3 pp, and no
    state tax narrows it by 0.35–0.45 pp.
  - B1 and core: the household moves the gap by ≤ 0.35 pp in either direction.

### Lot method and wash-sale scenarios (main household, gradual)

| Strategy | HIFO vs FIFO | MINTAX vs FIFO | 401(k) wash trap at $250k | 401(k) wash trap at $10k |
|---|---|---|---|---|
| SPY | 0 | 0 | 0 (no SPY losses sold) | 0 |
| B1 | +0.25 / +0.19 pp | +0.26 / +0.21 pp | −0.04 / −0.03 pp | **−0.86 / −0.34 pp** |
| core_portfolio | +0.18 / +0.10 pp | +0.20 / +0.10 pp | −0.04 / −0.04 pp | −0.39 / −0.23 pp |
| core_growth | +0.53 / +0.72 pp | +0.57 / +0.74 pp | −0.02 / −0.05 pp | −0.28 / −0.30 pp |

(PRE_DEV / DEV.)
- The 401(k) trap: $1,000 every two weeks into an S&P 500 index fund in a retirement account, treated as
  substantially identical to SPY. The IRS has never ruled on whether same-index funds are substantially identical,
  so this is a risk scenario, not a certainty.
- Washes inside the account mostly *defer* a loss (B1 PRE_DEV washed $636k of losses into replacement basis)
  rather than destroy it, so own-account washes cost little.

## Account type per strategy (recommendation)

| Strategy | Best home | Why |
|---|---|---|
| SPY buy-and-hold | **Taxable** is fine (the most tax-efficient holding) | Gains deferred, long-term rates, step-up at death |
| B1 | **Roth IRA > traditional IRA > taxable** | Realizes gains every year; after tax its edge is within noise |
| core_portfolio | **Roth/traditional IRA**; acceptable in taxable | Bond/T-bill income is ordinary (CA-exempt Treasuries help); still clearly best risk-adjusted after tax |
| core_growth | **Roth/traditional IRA only** | 76–91% short-term gains; in taxable it loses its edge; leveraged funds also wait on Jeff's go-live decision |

- **Roth vs traditional:** in a traditional IRA, every dollar withdrawn is taxed as ordinary income. That cuts
  every strategy (and SPY held in the same IRA) by the same proportion, so the ranking doesn't change. A Roth
  keeps the full pre-tax result. Contribution and rollover rules, not returns, decide which one is possible.
- **HSA-style accounts:** federal tax-free, but **California doesn't recognize HSAs** (contributions aren't
  deductible and earnings are taxed every year by CA, per FTB guidance; verify before relying on it). In CA, an
  HSA is roughly "no federal tax, full CA tax." It's still better than taxable for the trading strategies.
  Treasury interest (core's bonds, T-bills) is CA-exempt anyway.
- **Asset location if both account types exist:** put the trading strategies in the IRA/Roth, and SPY (or a
  total-market fund) held untouched in taxable.
- **First live test ($5–10k):** the ISSUES.md decision for a taxable account stands. The dollar drag is about
  $100–350 a year. Do check the 401(k) wash interaction first (above).

## Tax-aware tweaks (proposals only, nothing changed)

**Accounting only (same trades, no trial needed):**
1. **HIFO / MINTAX lot selection:** +0.1–0.3 pp/yr for B1 and core, +0.5–0.7 pp/yr for core_growth.
   - Alpaca appears to offer only FIFO (RESEARCH.md, grade C; forum requests for lot selection unanswered), and
     specific identification must be confirmed by the broker at the time of sale.
   - So this needs a broker with HIFO/specific-lot support (Schwab, Fidelity and IBKR offer it), plus our own lot
     ledger (this module) for the bot's records.
2. **Keep T-bills in BIL/SGOV** (CA-exempt), not a bank sweep (CA-taxable). Already the plan.
3. **Avoid the cross-account wash trap.** Make sure the household's 401(k)/IRA S&P 500 purchases aren't
   substantially identical to the bot's SPY leg.
   - Preferred: a different-index fund on one side, e.g. total US market (VTI/ITOT/SCHB) or Russell 1000 (IWB),
     vs the bot's S&P 500.
   - Gray zone: **SPY↔IVV↔VOO all track the S&P 500.** Most practitioners treat them as *not* substantially
     identical, but the IRS has never ruled and some advisors disagree. They're fine for the planned
     SPY→VOO/IVV cost switch. As a wash-sale "substitute" they're the less safe choice.

**These change trades, so each needs a pre-registered trial on DEV before use:**
4. **Wash-safe re-entry.** When a strategy buys back within 30 days of selling at a loss, buy a different-index
   substitute (VTI for SPY; for the core, e.g. IEF → a different-maturity Treasury fund) and switch back after 31
   days. The model says own-account washes are mostly deferrals, so the gain is small. The cross-account case
   is the real one.
5. **Holding-period-aware selling.**
   - A lot within ~30 days of turning long-term isn't sold for a band move: widen the band for it, or sell other
     lots. In a taxable account, also widen the rebalance band for lots with large short-term gains.
   - Main target: core_growth, whose 0.2% band and daily leverage changes create its 76–91% short-term share.
6. **Tax-loss harvesting in December.** Realize losses on lots under water and swap to a non-identical substitute.
   It's the standard direct-indexing benefit (RESEARCH.md: 0.5–1 pp/yr early, decaying), but on 1–6 ETFs it's
   smaller.
7. **Vehicle swaps for taxable accounts:**
   - GLD → hold gold in the IRA. The 28% collectibles rate applies to IAU too.
   - DBC → PDBC (1099, no K-1). Gains are still mostly ordinary or 60/40-like; the swap is for paperwork, not tax.
   - Leveraged ETFs: only in the IRA.

## Caveats

- Distribution character is assumed per fund, not taken from each year's 1099. Capital-gain distributions are
  treated as dividends.
- The leveraged funds' pre-2009 distributions are an assumption. Real leveraged ETFs paid little (UPRO
  0.05–0.6%/yr in 2009–2022), but a big swap-income year could make a fund distribute more.
- Ignored:
  - AMT, itemized deductions (SALT), CA exemption-credit phase-outs, and state-specific carryover differences.
  - Estimated-tax timing: tax is paid at Dec 31, not quarterly or in April.
  - The small gain realized when shares are sold to pay the tax.
- 2026 law and today's dollar thresholds are applied to 1993–2022.
- DEV is only 7 years, so the end-of-window choice dominates SPY's after-tax number. PRE_DEV (23 years) is the
  better guide.
- B1 here uses the research `CASH` T-bill index (taxed as interest), as BIL would be live.

## Sources

- Fresh search, 2026-11-01:
  - 2026 brackets and standard deduction: [The Tax Adviser on Rev. Proc. 2025-32](https://www.thetaxadviser.com/news/2025/oct/annual-inflation-adjustments-announced-for-tax-year-2026/)
    and [KPMG summary](https://kpmg.com/us/en/taxnewsflash/news/2025/10/tnf-rev-proc-2025-32-inflation-adjustments-for-2026-individual-taxpayers.html).
  - 2026 0/15/20% thresholds: [Kiplinger](https://kiplinger.com/taxes/irs-updates-capital-gains-tax-thresholds)
    and [Experian](https://www.experian.com/blogs/ask-experian/long-term-capital-gains-tax-rates/).
  - CA: [FTB 2025 540 tax rate schedules](https://www.ftb.ca.gov/forms/2025/2025-540-tax-rate-schedules.pdf)
    (PDF read directly). 2025 standard deduction per [Plante Moran](https://www.plantemoran.com/explore-our-thinking/insight/2025/09/state-and-local-tax-advisor-september-2025).
  - §1256 60/40 and year-end mark-to-market: [IRS Pub. 550](https://www.irs.gov/publications/p550) (text checked).
    UGL issues a K-1: [ProShares UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/UGL/).
  - Substantially identical: [Morningstar](https://www.morningstar.com/financial-advice/wash-sale-challenge-what-is-substantially-identical).
    Alpaca lot selection: [Alpaca forum](https://forum.alpaca.markets/t/selecting-tax-lots-at-year-end/10270).
- From RESEARCH.md (Structural edges, 2026-10-31, still fresh):
  - The wash-sale window, spouse accounts, and IRA repurchases (Rev. Rul. 2008-5).
  - The $3,000 loss limit and carryover.
  - Alpaca's FIFO and wash-sale reporting.
  - The TLH literature.
- Standard rules not re-fetched this session (Pub. 550 ch. 4 and Pub. 544):
  - Holding period "more than 1 year", counted from the day after acquisition.
  - Wash-sale basis and holding-period carryover (§1091(d)).
  - The 28% collectibles rate (§1(h)(4)).
  - Collectibles treatment for grantor-trust gold ETFs.
  - CA non-conformity on HSAs.
