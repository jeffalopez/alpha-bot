# Tax-aware investing: tax-loss harvesting (TLH), wash sales, deferral vs permanent benefit

> **Last reviewed:** 2026-11-02 · **Re-verify by:** 2027-10-31 (tax rules, rates; `substantially identical` guidance);
> literature: none (re-read a paper before quoting a number not marked as read)
> **Grade summary:** tax rules **A** (statute / IRS Pub. 550); "TLH adds after-tax value" **B** for stock-level direct
> indexing, **B−** for an ETF pair on one index; size of the *permanent* benefit **C** (depends on rates, horizon,
> step-up); SPY↔IVV/VOO not substantially identical **C** (practice, no IRS ruling)
> **Related slots:** live-account design (docs/GO_LIVE.md, ISSUES.md → Needs Jeff: account type); slot1 B1, slot8 core
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Our own test: [research/results/tlh_2026-11.md](../results/tlh_2026-11.md) (code `src/alpha_bot/backtest/tlh.py`).
> Related: [leverage-costs-taxes](leverage-costs-taxes.md) → Structural edges (TLH literature summary, Alpaca FIFO),
> [research/results/c6_after_tax.md](../results/c6_after_tax.md) (after-tax standing of the live candidates);
> forward: [after-tax-2026-12](after-tax-2026-12.md) (every slot vs SPY if sold today), FWD-TLH [prereg](../prereg/fwd_tlh_2026-12.md).

General information for research, **not personal tax advice**. Source of each item: *RESEARCH.md* (already in
the knowledge base, still fresh), *fresh* (searched 2026-11-02), or *standard rule* (statute text not re-fetched).

## 1. The rules (US federal; grade A unless marked)

- **Holding period.** Long-term only if held *more than* one year: bought 2020-01-02 → long-term from a sale on
  2021-01-03 (IRS Pub. 550 ch. 4) *[standard rule; also C6]*.
- **Rates (2026).** Short-term gains, interest and non-qualified dividends are ordinary income (10–37%). Long-term
  gains and qualified dividends: 0% / 15% / 20%, plus 3.8% NIIT above $200k single / $250k MFJ MAGI. Gold
  grantor-trust ETFs (GLD/IAU): long-term gain is "collectibles", max 28%. §1256 futures pools (DBC): 60% LT /
  40% ST, marked to market each Dec 31, **no wash-sale rule** *[RESEARCH.md / C6, Rev. Proc. 2025-32]*.
- **Netting and the $3,000 offset (§1211(b), §1212(b)).** ST and LT net separately, then against each other. A
  net capital loss offsets up to **$3,000 a year** ($1,500 married filing separately) of ordinary income; the rest
  **carries forward indefinitely**, keeping its ST/LT character (ST used first). A carryforward dies with the
  taxpayer (it doesn't pass to the estate or heirs) *[standard rule]*.
- **Wash sale (§1091).** A loss is disallowed if you buy *substantially identical* stock or securities (or an
  option/contract to buy them) **within 30 days before or after** the sale (a 61-day window). The disallowed loss
  is **added to the replacement shares' basis** and their holding period includes the sold shares' (§1091(d)), so
  in your own taxable account the loss is *deferred*, not lost *[standard rule; C6 tests]*.
  - It applies across **all of your accounts and your spouse's**, including IRAs and 401(k)s. A replacement bought
    in an IRA/Roth makes the loss **permanently** disallowed (no basis adjustment in an IRA; Rev. Rul. 2008-5)
    *[RESEARCH.md, A]*.
  - **Easy-to-miss replacements:** automatic dividend reinvestment (DRIP), a monthly contribution or 401(k)
    payroll purchase of the same fund, and a robo-advisor or spouse's account buying it. Brokers report wash
    sales only for the *same CUSIP in the same account* (Alpaca: same symbol, same account) *[RESEARCH.md, B]*;
    the taxpayer must catch the rest.
- **"Substantially identical" for funds: no IRS definition or ruling.** Pub. 550 says only that you must consider
  all the facts. Two funds tracking **different indexes** (S&P 500 vs CRSP US Total Market (VTI) / S&P Total
  Market (ITOT) / Russell 1000 (IWB) / Dow Jones US Large-Cap (SCHX)) are widely treated as *not* substantially
  identical **[B: practice; Morningstar, Kitces]**. Two funds tracking **the same index** (SPY, IVV, VOO all
  track the S&P 500) are treated as not identical by many advisors and robo-advisors because issuer, structure
  and fees differ, but the IRS has never ruled and some practitioners disagree **[C]**. This study treats
  same-index pairs as a **gray zone** and models the downside (IRS says identical → every harvest is washed).
- **Step-up and gifts (§1014, §170).** Shares held until death get a basis step-up to market value; shares given to
  a qualified charity avoid the gain and (generally) give a deduction at market value for long-term holdings. In
  either case the gain embedded by harvesting is **never taxed**, so the deferral becomes permanent
  *[standard rule]*.

## 2. What the literature says (graded)

| Claim | Source (what was read) | Grade |
|---|---|---|
| Tax-timing option: in a frictionless model it's optimal to realize losses immediately and defer gains; a ST/LT rate gap adds value to realizing some LT gains and resetting to ST | Constantinides (1983), *Econometrica* 51(3) 611–636 (classic; not re-read this session) | A as theory; numbers not used |
| Stock-level TLH on a 500-stock CRSP portfolio, 1926–2018: **1.08%/yr tax alpha before costs, 0.82%/yr with the wash-sale rule**, at 35% ST / 15% LT; costs cut ≈ 13 bp; higher in volatile markets | Chaudhuri, Burnham & Lo (FAJ 2020, 76(3) 99–108; RESEARCH.md + fresh abstract/summaries; the PDF was rate-limited 2026-11-02) | B (stock-level, not an ETF pair; "tax alpha" counts savings when taken, not after the deferred tax is repaid) |
| TLH value depends on market path, cash flows (new money creates new high-basis lots), tax rates; HIFO accounting adds value | Berkin & Ye (FAJ 2003, 59(4) 91–102, "Tax Management, Loss Harvesting, and HIFO Accounting"; abstract-level) | B |
| Arnott, Berkin & Ye (2001, *J. Wealth Management*) "Loss harvesting: what's it worth to the taxable investor?": benefit largest early, decays without new cash | not found in this session's search; cited via Vanguard/CFA blog | C (unverified) |
| The benefit decays without new cash: AQR's cumulative harvested losses level off near 30% of initial capital after years 5–10 | AQR, JBIS 2023 *[RESEARCH.md]* | B |
| Vanguard (2024, 400-stock, 15 yr): 0.47–1.27%/yr across investor profiles, as low as **0.12%/yr for an ETF-like case** | Vanguard *[RESEARCH.md]* | B |
| **Most of the "tax alpha" is deferral**: a harvested loss lowers basis, so the later gain repays most of it. What's left is an interest-free loan (Kitces's example: ≈ 0.2–0.4%/yr long run at 15–23.8%) plus **bracket arbitrage** (harvest at ordinary/ST rates or against the $3k ordinary offset, repay at the LT rate, or never with step-up/charity). Harvesting can *hurt* if the future rate is higher (e.g. it pushes you into a higher LT bracket) | Kitces, "Evaluating the tax deferral and tax bracket arbitrage benefits of TLH" (Dec 2014, fresh read 2026-11-02) | B (practitioner analysis, arithmetic checkable) |
| Robo-advisor claims (Wealthfront, Betterment: ≈ 1–2%/yr "tax alpha") | vendor white papers | C (vendor; no liquidation tax; early-years) |

**Net reading (B−).** For a single-index ETF the opportunities are fewer than for 500 individual stocks: an index
falls ≥ 5% below a lot's cost only in drawdowns and in the first months after a purchase. The value is real
for (a) monthly contributors (each new lot is a fresh harvest candidate), (b) investors with ordinary income and a
high ST/ordinary vs LT rate gap, (c) holders until death or charity. It is smallest for a one-time deposit
that is liquidated and taxed in full at the end.

**Our test (2026-11-02, [tlh_2026-11](../results/tlh_2026-11.md), B−).** SPY with a zero-tracking clone substitute,
24/15 rates, 5% threshold, 5 bps:
- DEV: **+0.10 pp/yr** liquidated, +0.18 held to step-up; monthly deposits +0.06 / +0.26.
- 2001–2015 (two bear markets): +0.35 / +0.59.
- Pure deferral (flat 15/15): +0.03 (DEV) / +0.12. The rest is rate arbitrage and step-up, which confirms the
  "mostly deferral + arbitrage" reading.
- The benefit vanishes at $1M for a pure holder (only the $3k offset uses the losses).
- Real substitutes' tracking (VTI −0.40 pp/yr DEV, +0.74 in 2001–15) is as large as the tax value.
- On B1/core, harvesting adds ≤ 0.1 pp on top of HIFO; neither strategy beats SPY after tax on DEV.

## 3. Practical implications for the live account (B)

1. **Pairs.** Defensible (different index): SPY/IVV/VOO ↔ VTI / ITOT / SCHB (total market) or IWB / SCHX (large
   cap). Gray zone: SPY ↔ IVV ↔ VOO (same index). Avoid: share classes of the same fund (VOO ↔ VFIAX, the
   Vanguard ETF and mutual fund share a portfolio).
2. **Household-wide wash check.** A 401(k)/IRA that buys an S&P 500 fund every payday will wash an S&P 500 loss
   in the taxable account permanently (C6 measured −0.3 to −0.9 pp/yr at $10k). Make the retirement account buy
   a fund on a different index from both legs of the pair, or harvest only into/out of the other index.
3. **Turn off DRIP** in the taxable account; reinvest dividends through the bot so it can pick the unblocked
   ticker.
4. **Lot selection.** Per-lot harvesting needs specific-lot/HIFO at the broker (Schwab, Fidelity, IBKR do; Alpaca
   is FIFO-only *[RESEARCH.md, C]*). At a FIFO broker, harvest **whole positions** only (sell every share of the
   ticker), which the simulator's `position` mode models.
5. **Record-keeping.** Our own lot ledger must be the source of truth for the 61-day window across accounts.

## Sources

- IRS Publication 550 (Investment Income and Expenses), ch. 4: wash sales, holding period, capital loss limits:
  https://www.irs.gov/publications/p550 *[C6, 2026-11-01]*; Rev. Rul. 2008-5 *[RESEARCH.md]*.
- Chaudhuri, Burnham, Lo (2020): https://dspace.mit.edu/handle/1721.1/135992 ·
  https://rpc.cfainstitute.org/research/financial-analysts-journal/2020/0015198x-2020-1760064 *[fresh 2026-11-02]*
- Berkin & Ye (2003): https://ideas.repec.org/a/taf/ufajxx/v59y2003i4p91-102.html *[fresh 2026-11-02]*
- Kitces (2014): https://www.kitces.com/blog/evaluating-the-tax-deferral-and-tax-bracket-arbitrage-benefits-of-tax-loss-harvesting/
  *[fresh 2026-11-02]*
- Vanguard TLH papers: https://corporate.vanguard.com/content/dam/corp/research/pdf/tax_loss_harvesting_why_a_personalized_approach_is_important.pdf
  *[RESEARCH.md]*; AQR JBIS 2023 *[RESEARCH.md]*
- Substantially identical: https://www.morningstar.com/financial-advice/wash-sale-challenge-what-is-substantially-identical
  *[C6]*
- Constantinides, G. (1983) "Capital Market Equilibrium with Personal Tax", Econometrica 51(3) *[standard citation,
  not re-read]*
