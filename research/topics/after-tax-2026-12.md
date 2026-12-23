# After-tax standings of the paper slots vs SPY (measurement added 2026-12-22)

> **Last reviewed:** 2026-12-22 · **Re-verify by:** 2027-10-31 (2027 rates and brackets; same as tax-aware.md)
> **Grade summary:** method and rules **A** (statute: holding period, wash sales, 1256, qualified dividends; IRS Pub.
> 550), rates are **assumptions**; the forward standings are **C** as evidence (52 sessions, everything short-term,
> a falling market) and only show the plumbing works; the long-run tax gap stays C6's (**B**, DEV backtests)
> **Related slots:** all paper slots and virtual ledgers; GO_LIVE Part A (account type); FWD-TLH
> ([prereg](../prereg/fwd_tlh_2026-12.md))
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first. Code: `src/alpha_bot/monitor/after_tax.py`,
> `config/tax_rates.yml`, `tests/test_after_tax.py`. Earlier work this builds on (not redone):
> [c6_after_tax](../results/c6_after_tax.md) (backtests, brackets), [tlh_2026-11](../results/tlh_2026-11.md),
> [tax-aware](tax-aware.md). *General information for research, not tax advice.*

## Plain English for Jeff

- The weekly page now shows, for every account, **what would be left if everything were sold today and every tax
  paid**, next to SPY bought and held on the same terms.
- Right now the numbers are not informative: the record is 7 weeks old, every gain or loss is short-term, and the
  market fell, so taxes shrink every gap by about 40% (a loss is a tax saving). The real difference appears after a
  year, when SPY's gain becomes long-term (taxed ~24%) while the trading books keep realizing short-term gains
  (~41%).
- What the measurement already shows is **how much each book trades**, which is what decides its tax bill: the
  growth books and the day-trade labs sell their whole account many times a year; the stock books once a year.
  In a taxable account the growth books (slot2 SB-3, slot5) and the labs would hand most of any edge to the IRS.
  That agrees with C6's backtests: B1 trails SPY by ≈ 2 points a year after tax, the core by ≈ 4.6.
- So the go-live advice doesn't change: an IRA first (no tax inside it); if the money must be taxable, plain SPY (with
  the tax-loss-harvesting swap now under forward test) or only the lowest-turnover books.

## Method (one page; details in the module docstring)

- **Lots from each slot's own fills** (`paper_adjust.slot_fills`: shadow fills + execution.csv, or the lab's orders),
  **FIFO** (Alpaca's only lot method; HIFO/LIFO/MINTAX selectable), through `backtest/tax.py`'s lot engine (C6's,
  tested). Positions held when a record starts (slot2's switch from STMOM to SB-3 on 2026-11-27) are opened at that
  day's close, so the measurement is "since the start", like the return.
- **Realized short- vs long-term** (> 1 year); GLD/IAU long-term = collectibles (28% cap); DBC (Section 1256) 60/40
  whatever the holding period; leveraged/bond/T-bill funds' distributions are ordinary income.
- **Wash sales**: same symbol only, ±30 days, from the fills up to the as-of date; the disallowed loss goes into the
  replacement's basis with the holding period tacked on (deferred, not lost). **Substantially identical different
  funds (SPY/IVV/VOO) are out of scope**, as is the household's other accounts (an IRA/401(k) buying an S&P fund
  would make a washed loss permanent: C6).
- **Dividends** from the paper-adjustment ledger (what a live account would have received). Qualified share = the
  fund's typical share (SPY 95%, stocks 100%, bond/T-bill funds 0%) × the holding test (held > 60 days in the 121 days
  around the ex-date; shares still held are assumed to stay). REIT/foreign non-qualified dividends aren't identified.
- **Rates** (`config/tax_rates.yml`, assumptions): top 2026 federal, 37% short-term/ordinary, 20% long-term/qualified,
  + 3.8% NIIT, no state → **40.8% / 23.8%**. Flat (no brackets: C6 has those). A net loss is worth its rate
  (`loss_credit: true`, the SEC's after-tax-return convention for a fund sale; false = worth nothing).
- **Liquidation value** = equity (dividend- and fee-adjusted) − tax on everything realized + dividends + selling
  every lot at that close. Taxes aren't deducted along the way (paper pays none): over years this understates the
  drag of high-turnover books (the tax paid each April stops compounding).
- **SPY, same terms**: bought at the start, dividends taxed (95% qualified), the price gain taxed as if sold today
  (short- or long-term by days held). Paper slots use the report's SPY price and total returns. Virtual ledgers use
  total-return prices for the book and SPY alike (dividends inside the gain), from the simulator's own fills; they
  fill in on the next virtual run.
- **Fail-soft**: a slot that can't be measured shows "—" on the page.

## Current standings (paper slots, 2026-10-30 → 2026-12-21 close; read-only computation)

Pre-tax = the weekly table's paper return (raw broker figure) and its gap to SPY's price return. After tax = the
dividend/fee-adjusted return minus the tax due, vs SPY after tax over the same days. "Sold/yr" = sales proceeds per
year as a multiple of starting equity (turnover that realizes gains).

| Slot | Book | Pre-tax return | Pre-tax vs SPY | After tax (if sold today) | After tax vs SPY | Sold/yr | Realized short-term | Wash-deferred | Tax due |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| slot1 | B1 `spy_voltarget` | −3.68% | −0.47% | −1.90% | −0.24% | 3.7× | +$2 | $1,923 | −$1,447 |
| slot2 | SB-3 `superbot_growth` (from 11-27) | −1.58% | −2.02% | −0.87% | −1.37% | 16.6×¹ | −$3,954 | $2,009 | −$6,025 |
| slot3 | `quality_core` | −4.89% | −1.68% | −2.80% | −1.14% | 1.0× | +$3,109 | $0 | −$19,756 |
| slot5 | growth `core_growth` | −9.99% | −6.78% | −5.89% | −4.23% | 8.0× | −$73,619 | $30,787 | −$39,189 |
| slot6 | `smallmid_composite` | −1.90% | +1.31% | −0.96% | +0.70% | 1.2× | +$5,624 | $50 | −$7,319 |
| slot8 | core `core_portfolio` | −3.18% | +0.03% | −1.69% | −0.03% | 3.4× | −$5,878² | $14,206 | −$12,318 |
| slot9 | control: SPY held | −3.90% | −0.69% | −2.08% | −0.42% | 0 | $0 | $0 | −$15,160 |
| slot4 | day lab (100k) | +3.64%³ | n/a | +2.14%³ | n/a | 115× | +$4,959 | $40,296 | +$1,498 |
| slot7 | day lab (100k) | −0.46%³ | n/a | −0.33%³ | n/a | 116× | +$574 | $28,566 | −$132 |

SPY over the same days: −3.21% price, −2.89% total return, **−1.66% after tax** (a short-term loss credited at 40.8%).
¹ Includes selling the 76 STMOM positions it inherited on 11-27. ² Plus −$216 long-term (DBC's 60% 1256 share).
³ Labs: dividend/fee-adjusted equity; not ranked.

**Reading it:** every after-tax gap is about 0.6 × the pre-tax gap, because everything is short-term and the market
fell (losses credited at 40.8% on both sides). The control (slot9) is −0.42% after tax vs SPY: paper fill noise
after tax. Nothing here is evidence about the books; it is the baseline the page will track as gains turn long-term.

## What it means for go-live

1. **Turnover is the tax problem, and it is visible now.** At 40.8% vs 23.8% and with SPY deferring its gain, a
   book's after-tax drag grows with how often it sells at a gain. The growth books trade the most (slot5 8×/yr,
   SB-3 the same engine with more funds): C6 found > 75% of `core_growth`'s gains short-term, turning a +2.5 pp/yr
   pre-tax edge into a loss after tax on DEV. **Not for a taxable account.**
2. **B1 and the core (3–4×/yr) sell and re-buy the same funds** (SPY, BIL, DBC) within 30 days, so their losses are
   mostly wash-deferred (slot8 $14k, slot5 $31k in 7 weeks): harmless alone (deferred), but they can't harvest
   losses, and a household 401(k)/IRA buying an S&P fund would make those washes permanent (C6, −0.3 to −0.9 pp/yr).
   C6 DEV after tax: B1 ≈ −2.0, core ≈ −4.6 pp/yr vs SPY. **Taxable only with a reason.**
3. **The stock books (slot3, slot6) turn over ≈ 1×/yr**: their realized gains are still short-term (a 1-year hold
   would make them long-term), so a taxable version would want a > 1-year holding rule, which is a new strategy
   needing its own prereg (not proposed here).
4. **Day labs** (≈ 115×/yr) are all short-term and almost every loss is washed: learning tracks only, never taxable.
5. **Account type stays decisive** (GO_LIVE Part A): IRA first. Taxable fallback = plain SPY, with the SPY↔SCHX
   tax-loss-harvesting swap if FWD-TLH passes ([prereg](../prereg/fwd_tlh_2026-12.md), forward from 2026-12-31).
6. **Watch next:** the first after-tax gaps worth reading come after 2027-10-30 (SPY's gain turns long-term); before
   that, read the "Sold/yr" and wash-deferred columns, not the after-tax returns.

## Sources

Rules and rates: [tax-aware](tax-aware.md) §1 (IRS Pub. 550, IRC §1091, §1256, Rev. Proc. 2025-32; RESEARCH.md,
fresh until 2027-10-31). The loss-credit convention for after-tax returns on sale: SEC Form N-1A instructions
(standard rule, not re-fetched this session, C). Backtest after-tax gaps: [c6_after_tax](../results/c6_after_tax.md).
