# What can a very small, patient account do that big funds can't? (round 1, reviewer `research-small-account`)

2026-12-29. Web research plus the repo at 4f377f84. No code run on market data, no backtest, no trade, no account touched.
**Assumptions (Jeff to correct):** he can use a Roth IRA; taxable rates 15% federal on gains/qualified dividends, 24% ordinary,
9.3% California (the repo's C6 study assumes California). Not tax advice. Dollars are *extra* dollars versus plain SPY or, for
cash, versus T-bills. Grades: A = official source or several papers; B = one good study or our own measurement; C = blog, vendor or my estimate [J].

## Answer in plain words
- **The small-account edge is real but it is not in the bot.** It is in rules made for small people: IRA space, sign-up and
  transfer bonuses, and "fewer than 100 shares go first" clauses. None needs a forecast. All are capped, so funds ignore them.
- **At $1,000 nothing here matters much.** The largest single item is a $50 sign-up credit. A perfect +1%/yr strategy earns $10.
- **At $25k-$250k, where the money sits is worth more than any strategy in the repo.** Staying out of tax is worth about
  1.2%/yr to an index holder and 2.0-4.6%/yr to B1/core. No tested book has a reliable edge near that.
- **One date matters:** the 2026 IRA contribution window closes **2027-04-15**; the bot's earliest verdict is **2027-05-06**.
  Waiting for the verdict before opening an IRA throws away the 2026 allowance ($7,500) for good. The repo doesn't mention it.

## Ranking (by expected dollars per hour, then evidence)

| # | Idea | $1k | $25k | $250k | Jeff-hours | Evidence | Main risk | Via Alpaca/bot? | In repo? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Tax-free account first (IRA/Roth), index fund inside | ~$12/yr | ~$290/yr | ~$2,900/yr | 1-2 once | **A** rule, B size | money locked to 59½ (Roth contributions aren't); entry capped at $7,500/yr unless an old 401(k)/IRA is moved | Yes (IRA live since May 2026) | Known; **deadline missed** |
| 2 | Transfer / sign-up bonus on index money he'd hold anyway | $50 once | $250-750 once | $1,000-7,500 once | 2-3 each | **A** (issuer terms) | 1-5 year hold, clawback, bonus taxed in a taxable account | No (Alpaca pays only a $50 fee refund on transfers of $10k+) | **Not covered** |
| 3 | Idle cash: 0-0.5% bank account → T-bill fund | ~$40/yr | ~$950/yr | n/a | 0.5 once | **A** | none worth naming | Yes (SGOV) | Covered for bot cash only |
| 3b | same, but cash already in Alpaca's sweep | ~$4/yr | ~$100/yr | ~$1,000/yr | 0 | A | none | Yes | Done (SGOV map); numbers stale |
| 4 | Cheaper S&P fund (IVV/SPYM, not SPY) | $1/yr | $30/yr | $300/yr | 0 | **A/B** | don't sell an appreciated SPY lot to do it | Yes | Done (vehicle study) |
| 5 | Odd-lot tenders and split-offs (≤ 99 shares) | $0-150/yr | $0-1,500/yr, very lumpy | same as $25k (hard cap) | 6-10/yr | **C+** (rule A, returns C) | parent stock moves for ~3 weeks; cap binds; offer pulled | **No**: $100 fee per action in Alpaca's docs, no API election | Listed "don't: fees"; **never tested** |
| 6 | Tax-loss swap on one index fund (taxable only) | $1-3 | $25-90/yr | $250-875/yr | 0 if automated | B− (ours) | tracking noise as large as the gain | Yes | Studied; FWD-TLH starts 12-31 |
| 7 | Direct indexing with stock-level loss harvesting (taxable only) | n/a | $50-200/yr | $500-1,500/yr, fading | 2 once (bought as a service) | B theory, C size | mostly a tax loan; without other gains only $3k/yr of loss is usable | Poor (FIFO lots) | Gap G7, open |
| 8 | Closed-end fund discounts / terminations | $0 | $0-250/yr | $0-2,500/yr | 20+/yr | C after costs | leverage, dilutive rights offers, discount widens | Trades yes, NAV data no | Stopped at data gate |
| 9 | Box-spread borrowing instead of margin | n/a | ~$85/yr on $6k borrowed | ~$900/yr on $62k borrowed | 5+ | A rate, but no return by itself | leverage | Yes in taxable (index options since 2026-09-02); **no in the IRA** (level 2 cap) | "Not confirmed": now stale |
| 10 | I-bonds vs T-bills | -$4 to -$9 | $10k/person cap: -$40 to -$90 if cashed at 12 months | same | 1 | A | 12-month lock, 3-month penalty | No | Not covered |
| 11 | SPAC trust, merger arb, CVRs | ~$0 | ~$0 | ~$0 | 20+/yr | B | broken deals | partly | Merger arb ❌ twice |
| 12 | Spin-offs, index deletions, micro-caps | ~$0 net | ~$0 | ~$0 | 10+/yr | B− / C | concentrated small-value risk | partly | S&P effect gone (A); SM-1 ❌ |
| 13 | Rights offerings | ~$0 | ~$0 | ~$0 | 5+/yr | B | dilution if you forget | $100 fee | Not covered |
| 14 | Dividend capture | < $0 | < $0 | < $0 | 50+/yr | B against | turns 15% income into 24% | Yes | Not covered |
| 15 | Prediction markets | < $0 | < $0 | < $0 | 50+/yr | B against | average loss | No | Out of scope |

Rows 1, 3: "$/yr" assumes all that money can be placed there. Hours are Jeff's, not the bot's.

## The three that deserve something

### 1. Decision for Jeff: open the IRA before April 15, and don't make it wait for the bot
- 2026 limit $7,500 ($8,600 at 50+), last day **2027-04-15**; 2027 limit also $7,500. Roth phase-out: 2026 $153-168k single,
  $242-252k joint; 2027 $158-173k and $250-260k [A, IRS and Morningstar].
- My arithmetic (7% total return, 1.1% dividends, all sold at the end): one $7,500 Roth contribution ends **$5,700 ahead** of the
  same after-tax money in a taxable account after 20 years at 15% + 9.3%, or $3,600 ahead with no state tax. That is 1.16 or 0.70 pp/yr.
- `docs/GO_LIVE_PLAN.md` §6 step 2 has him open and fund the IRA with $1,000 *after* the verdict (T0 row: "no real money" before
  2027-05-06). That is right for the *bot*. A plain IVV contribution is not the bot and needn't wait.
- Suggested wording: "Put this year's IRA money in an S&P fund by April 15. The bot's $1,000 comes later, from the 2027 allowance."
- If he has an unused employer 401(k) match, that comes before all of this. I found nothing in the repo that says either way.

### 2. Decision for Jeff: get paid once for parking index money you'd hold anyway
Checked on issuer pages this week, unless marked:

| Offer | Pays | Hold | Ends |
|---|---|---|---|
| E*TRADE new brokerage *or* IRA | $50 at $1k, $150 at $5k, $300 at $20k, $600 at $100k, $1,000 at $200k | 12 months | 2027-02-28 |
| Public transfer, IRA or taxable | 1%, no cap, paid monthly over 60 months | leave any time; you keep what was paid | open |
| Robinhood IRA contribution | 3% with Gold ($5/mo, keep 1 year), 1% without | 5 years | open |
| Robinhood IRA transfer | 1% | 5 years | open |
| Webull taxable transfer | 2%, max $5,000, paid over 36 months | 36 months | 2026-12-31 |
| Clear Street, new taxable account | 3%, max $10,000, up front (terms hosted on a blog) | 5 years | 2026-12-31 |
| Wells Fargo Premier | $2,000 for $250k in new money | 90 days | 2027-01-13 |

- Worth it: 1% spread over five years (0.2%/yr) beats the repo's whole fund-swap saving (0.12%/yr). Robinhood's 3% on $7,500 is
  $225 less about $60 of Gold = ~$165. On $1,000 Gold costs more than it pays: take the 1% ($10) or E*TRADE's $50.
- Robinhood says its IRA match counts as interest inside the IRA, not as a contribution. Taxable-account bonuses are taxable income.
- Move *shares* in kind by ACATS so nothing is sold. Keep the bot's $1,000 at Alpaca; its code is Alpaca-only.
- Skip: the two offers ending Dec 31 (not worth rushing), and cash-only offers that would mean selling appreciated shares.
- One offer per person as the terms say. Don't churn accounts.
- Public's API also accepts IRA accounts, free. Note for the broker runbook (gap G11); auction orders there are unverified.

### 3. A pre-registered test: OL-1, "the 99-share rule"
**Why it exists.** Issuer tenders and split-offs often buy holders of fewer than 100 shares *in full* while everyone else is cut
back. In Medtronic's October 2026 split-off of MiniMed others got 18.3% accepted; odd lots got 100%. A fund can't scale 99 shares.
**What is known.** The preference is in SEC filings [A]. Realized results are one blogger's three posts [C, self-selected]:

| Deal | Outlay | Result | Days |
|---|---|---|---|
| J&J → Kenvue, Aug 2023 | $17,171 | +$1,350 (7.9%) | 10 |
| Cummins → Atmus, Mar 2024 | $26,320 | +$4,819 (18.3%) | 22 |
| Lennar → Millrose, Nov 2025 | $12,107 | +$891 (7.4%); other readers $0-790, one down $200 midway | 19 |
| **Medtronic → MiniMed, Oct 2026** | ~$9,000 | **not verified; I estimate about zero.** The ratio hit its 4.5939 cap; MiniMed was reported ~12% below $22.50, so 4.5939 x ~$19.8 ≈ $91 against a ~$91 share | ~25 |

Ordinary cash tenders are smaller. 2026 filings with odd-lot priority I found without a systematic search: Yext ($5.75, others
prorated 38.5%), Expensify ($0.98-1.20 against a $0.97 close), Optimum ($2.50; a deal blog put it near $1.05, about +$145),
Arbutus ($5.00, others 55.6%), Utah Medical ($75 against $70.67), Seer ($2.05-2.35 against $1.43; **expires today, too late**).
Yext and Arbutus both cleared at the *bottom* of their range, so assume the bottom price, never the top.

**Why my number is only $0-1,500/yr.** One or two split-offs a year [J], roughly +5% average hoped for, but holding a single stock for
three weeks swings it by about ±8% [J]. The latest deal shows that the published discount can vanish. It can lose.

**Test design (zero money; freeze before looking at any event list):**
- Universe: every SC TO-I, and every S-4/424B3 exchange offer, containing "odd lots", via the repo's own `fts_search`
  (`src/alpha_bot/data/edgar_search.py`:99). Exclude non-traded funds. Log every event, including withdrawn ones.
- History: DEV 2016-2022 only. Forward: from registration. 2023-01 to registration stays locked. All deals named above
  fall in that gap and are already seen: they are the reason for the test, never evidence in it.
- Rule: buy 99 shares at the close 5 sessions before expiry only if gross spread at the bottom price, or at the *capped* ratio, is
  ≥ 4%. For split-offs, withdraw and sell if the announced final ratio leaves < 2%. Sell what is received at the first open.
- Charge 10 bp each side, $0 and $100 action fees as two cases, and T-bill interest on the outlay. Report dollars per event and per hour.
- Pass: mean net profit > 0 with t ≥ 2 on split-offs and tenders *separately*, no single event > 50% of profit, and ≥ $50 per hour
  at 1 hour per event. Fail either: drop that type.
- Power: with 5% mean and 8% spread, about 11 events give an *expected* t of 2, so pass odds are only ~50% then; ~20 give ~80%.
  That is still far better than the 26 years a +1%/yr strategy needs in the repo's own power study.
- Even after a pass the bot can only *alert*. Jeff buys and ticks the "odd lots" box himself at a broker that doesn't charge.
  An IRA is best (gains are short-term). Total holdings across all his accounts must stay under 100 shares and *all* must be tendered.

## Stop thinking about these, and why
- **Dividend capture.** Skilled institutions kept ~0.24% a trade after costs (1999-2007) [B, secondary source]. Held under 61 days,
  the dividend loses its low tax rate. The better-known "dividend month" effect is already `blocked` in the queue.
- **Prediction markets.** 46,282 Kalshi contracts to April 2025: the average contract lost 22% after fees, takers 31%, makers 12%.
  Only contracts above ~50c showed small gains (makers 1.9% after fees). That is gambling with a spreadsheet [B].
- **Box ETFs (BOXX) and lending through boxes.** IRS Notice 2026-62 and Rev. Rul. 2026-20 (2026-09-28) name box-spread funds as a
  strategy under review and leave retroactive guidance open. My after-tax sum: box 3.69% vs one-year T-bill 3.60%, i.e. $9 a year
  per $10k, because T-bills escape state tax.
- **Section 351 "swap into an ETF without tax".** The same ruling treats the common pre-arranged version as a taxable sale.
- **Futures leverage.** The June 2026 E-mini roll cost SOFR + 0.81%, CME's richest June since at least 2007. One *micro* contract is
  about $38k of stock (IVV ~$759), more than a $25k account. Boxes are cheaper (1-year 5.12% vs 4.74% Treasury; undated quote, C).
  Cheap leverage is still just more risk, and the plan never borrows.
- **I-bonds as a trade.** The 5.51% headline lasts six months. Cashed at 12 months after the penalty: about 3.7-4.2% if the next
  inflation half runs 2-4%, vs about 4.6% on a one-year T-bill. As a long hold, 1.40% fixed vs ~2.31% on 5-year TIPS. Fine as savings, not an edge.
- **SPAC trusts.** Since redemption value is T-bills in a trust, the return is about a T-bill less friction. Alpaca's page doesn't
  mention SPAC redemptions. I found no current average yield-to-trust figure, so this row is judgement.
- **Merger arb and CVRs.** Two pre-registered fails in the repo. I found no study showing CVRs are mispriced after costs.
- **Spin-offs.** 146 US deals 2001-2012: +17% over 22 months vs benchmark; parents not significant; the ETF trailed the paper
  portfolio. One study, small sample, and Alpaca's spin-off data is unreliable.
- **Index deletions.** The seller's paper claims +5%/yr for five years, before costs, and admits it matched small-cap value and
  lagged the S&P 500 over the last decade. Already covered by the repo's small-value tilt.
- **Micro-caps, rights offerings, lending out SPY shares.** SM-1 paid ~37 bp a side and ended below SPY per unit of risk (0.59 vs 0.63). Rights shift ~7% of the
  offering to holders who exercise, but only by avoiding a loss; at Alpaca a $100 fee applies. SPY lending income is ~0.
- **Closed-end funds as a strategy.** 14.9-18.2%/yr in a 1984-2011 paper is long-short and before costs. A daily NAV archive costs
  nothing and is already on the backlog; archive or drop, don't trade.

## Repo facts to update (all P2, documents only, no trading change)
1. `docs/GO_LIVE_PLAN.md`:111 and `docs/GO_LIVE.md`:35: add the 2027-04-15 deadline for 2026 contributions and $7,500 for both years.
   Checked: no file outside history mentions the date or amount. Confidence high.
2. `research/topics/leverage-costs-taxes.md`:44 "Box-spread financing on Alpaca is not yet confirmed": index options (SPX, SPXW, XSP...)
   are live since 2026-09-02 with same-expiry multi-leg at level 3, but an Alpaca IRA is capped at level 2. Margin treatment unverified.
3. Same file :60: sweep 3.56% is now "up to 3.82%" (2026-12-11); the Fed raised to 4.00-4.25% on 2026-12-09; 3-month bills sold
   at 4.28% on 12-14. SGOV's lead over the sweep is now nearer 0.3-0.4 pp than 2-10 bp [J: SGOV's own yield not re-read].
4. `research/topics/alt-data-behavioral.md`:144 dismisses odd-lot tenders on Alpaca's fee alone. True at Alpaca, not elsewhere. The $100
   is still only in the *Broker API* docs; whether Trading API users pay it remains unconfirmed.
5. `research/topics/tax-aware.md`: add Notice 2026-62 / Rev. Rul. 2026-20 so nobody proposes BOXX or a 351 exchange later.

## Checked and sound (don't redo)
SPY→IVV map and its 0.12%/yr; TLH size and "mostly deferral"; IRA-first decision; merger-arb rejection; CEF data gate; S&P deletion
effect gone; skipping share lending. FWD-TLH is a plumbing test: with the IRA decision made, its result can't affect the first $1,000.

## Not verified
Fidelity's and Schwab's tender fees (their pages list none; bloggers say $0, Merrill $30, SoFi $50); number of split-offs per year; Alpaca
sweep eligibility inside an IRA; IRA box/futures rules at other brokers; Jeff's tax bracket, state, Roth eligibility, 401(k) match.

## Sources (read this session)
- Accounts/tax: [IRS 2027 limits](https://irs.gov/newsroom/401k-limit-increases-to-25500-for-2027-ira-limit-remains-7500) · [2026 deadline](https://www.morningstar.com/personal-finance/2027-tax-info-key-deadlines-tax-brackets-contribution-limits) · [PwC on Notice 2026-62](https://www.pwc.com/us/en/tax-services/publications/insights/assets/pwc-treasury-irs-issue-notice-202662-and-revenue-ruling-202620.pdf)
- Bonuses: [E*TRADE brokerage](https://us.etrade.com/promo/brokerage), [IRA](https://us.etrade.com/promo/retirement), [12-month rule](https://us.etrade.com/what-we-offer/how-it-works/promo) · [Public](https://public.com/disclosures/matchprogram), [API](https://public.com/api) · [Robinhood IRA](https://robinhood.com/us/en/about/retirement), [match terms](https://cdn.robinhood.com/assets/robinhood/legal/match.pdf) · [Webull](https://www.webull.com/ko-yield/1793759620931-9aaef0) · [Clear Street terms](https://www.doctorofcredit.com/wp-content/uploads/2026/11/3-Percent-Cash-Match-TCs_v1.0.pdf) · [Wells Fargo](https://accountoffers.wellsfargo.com/premierbonus)
- Alpaca: [voluntary actions fee](https://docs.alpaca.markets/us/docs/voluntary-corporate-actions) · [index options](https://alpaca.markets/blog/alpaca-launches-index-options-via-trading-api), [levels](https://docs.alpaca.markets/us/docs/index-options.md) · [IRA options cap](https://alpaca.markets/support/can-ira-trade-options) · [cash rate](https://alpaca.markets/blog/alpaca-launches-high-yield-cash-program-for-trading-api-users-enabling-growth-on-deposits/) · [transfer credit](https://files.alpaca.markets/disclosures/library/ACATS+Promotions+Terms+%26+Conditions.pdf)
- Odd lots: [Medtronic results](https://www.sec.gov/Archives/edgar/data/0001613103/000162828026065819/a425-finalresultsofexchang.htm), [cap hit](https://www.sec.gov/Archives/edgar/data/0001613103/000162828026065402/a425-finalexchangeratio108.htm), [terms](https://www.sec.gov/Archives/edgar/data/0001613103/000162828026061692/a425-minimedsplitxoffqa.htm), [prospectus](https://www.sec.gov/Archives/edgar/data/0002062583/000162828026064932/minimedgroupinc-424b3.htm), [12% fall](https://protos.com/how-minimed-ended-up-with-99-of-its-float-sold-short/) · [Yext](https://www.businesswire.com/news/home/20260320379296/en/Yext-Inc.-Announces-Final-Results-of-Modified-Dutch-Auction-Tender-Offer) · [Expensify](https://www.sec.gov/Archives/edgar/data/0001476840/000147684026000044/exhibita1i-offertopurchase.htm) · [Seer](https://www.sec.gov/Archives/edgar/data/0001726445/000119312526480850/d76776dex99a1a.htm) · [Utah Medical](https://www.sec.gov/Archives/edgar/data/0000706698/000109690626001428/utmd_exa1a.htm) · [Arbutus](https://finviz.com/news/397595/arbutus-announces-final-results-of-its-us230-million-modified-dutch-auction-tender-offer) · blogs: [Optimum](https://www.doctorofcredit.com/odd-lot-tender-opportunity-buy-optu-for-1-05-sell-for-2-5-145-money-maker/), [Lennar](https://www.mymoneyblog.com/lennar-millrose-properties-odd-lot-tender.html), [Cummins](https://www.mymoneyblog.com/cummins-atmus-filtration-odd-lot-tender-exchange-offer.html), [J&J](https://mymoneyblog.com/johnson-and-johnson-kenvue-odd-lot-arbitrage-deal.html)
- Rates: [bill auction](https://www.newsquawk.com/headlines/us-sells-6-month-bills-at-high-rate-4435-bc-276x-sells-3-month-bills-at-high-rate-4280-bc-272x) · [Fed](https://www.truist.com/wealth/insights/economic-commentary/ec-6) · [bill curve](https://stockmarketwatch.com/bonds/reports/december-2026) · [I-bond](https://tipswatch.com/2026/10/30/treasury-sets-i-bonds-fixed-rate-of-1-40-composite-rate-rises-to-5-51/) · [boxes](https://www.frenzycap.com/box-spreads) · [CME roll](https://www.cmegroup.com/articles/2026/funding-the-us-equity-market-to-new-heights.html)
- Studies: [Kalshi](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) · [spin-offs](https://business.purdue.edu/faculty/mcconnell/publications/The%20Stock%20Price...2013%20jpm.2015.42.1.143.pdf) · [rights](https://econpapers.repec.org/RePEc:eee:jfinec:v:120:y:2016:i:2:p:252-268) · [deletions](https://www.advisorperspectives.com/commentaries/2024/08/13/nixed-upside-getting-dumped) · [CEF summary](https://www.cxoadvisory.com/mutual-hedge-funds/enhanced-exploitation-of-closed-end-fund-discounts/) · [dividend capture summary](https://ilmatematico.substack.com/p/dividend-capture-strategy-analysis)
