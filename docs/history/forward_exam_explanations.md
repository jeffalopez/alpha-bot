# FX-2026-11 forward exam: written explanations (A5 fills > 25 bps, A6 disagreements)

Register the evaluator reads (`research/forward_exam.explained_tokens`: an order id or `slotN YYYY-MM-DD` in
ISSUES.md or `docs/history/*.md` marks that item explained). Prereg §5 A5: "each explained in writing with a cause
that isn't the strategy". Append-only, dated; one row per order id. Slippage = fill vs the official open, positive
= worse (the evaluator's A4/A5 measure). Times ET. Source: paper-reports `reports/<slot>/execution.csv` (fill,
`quote_bid`/`quote_ask` at submission, `filled_at`, `phase`), checked 2026-11-18.

## Causes

- **P (post-open drift; paper has no opening auction).** Alpaca PAPER let the OPG leg expire (exam notes
  2026-11-03), so the engine's post-open pass bought/sold later the same morning at the then-market price. The fill
  is at or inside the NBBO at submission: what A5 sees is the market's move between the 09:30 open and the fill,
  not a spread or impact cost and not a strategy decision. It is two-sided (slot5's 11-06 UPRO sell filled 190 bps
  BETTER than the open). A live account has a real auction.
- **T (thin-quote fractional remainder).** A sub-share `day` limit remainder of EFO (2× EAFE, the thinnest exam
  symbol) filled by paper at 09:30:00 against an IEX quote 430-640 bps wide, below its bid. Notional ≈ $25 each.
- **W (wide EFO quote, post-open).** An EFO post-open sell on a 290 bps-wide quote (`price_ref` wide_no_trade):
  the fill is inside the quote; the open print it is measured against sat near the top of that quote.
- **B (deferred by the buying-power cap).** The remainder of a rebalance's buys that the engine's never-borrow
  cap (Alpaca `non_marginable_buying_power`, which on the paper margin account nets out the 3× fund margin
  requirement) deferred to the next morning's repair; that repair then filled post-open (P).

## A5 fills (2026-11-02 → 2026-11-17, checked 2026-11-18)

| Slot | Order id | Side | Slippage | Notional | Fill (ET) | Quote at submission | Cause |
|---|---|---|---:|---:|---|---|---|
| slot1 | ab-20261102-slot1-448013-SPY-bp | buy | +30.3 | $1,583 | 10:15 | 761.75 / 761.77 | P: day 0, SPY +30 bps open→10:15 |
| slot8 | ab-20261102-slot8-028f07-EFA-bp | buy | +46.8 | $74,171 | 10:15 | 104.15 / 104.16 | P: day 0 |
| slot8 | ab-20261102-slot8-028f07-SPY-bp | buy | +29.1 | $591,286 | 10:15 | 761.29 / 761.62 | P: day 0 |
| slot5 | ab-20261102-slot5-69cbf9-EFA-bp | buy | +46.8 | $17,779 | 10:15 | 104.17 / 104.18 | P: day 0 |
| slot5 | ab-20261102-slot5-69cbf9-EFO-bp | buy | +101.8 | $99,160 | 10:15 | 70.12 / 72.30 | P + W: day 0, 306 bps quote |
| slot5 | ab-20261102-slot5-69cbf9-SPY-bp | buy | +30.0 | $149,597 | 10:15 | 761.75 / 761.77 | P: day 0 |
| slot5 | ab-20261102-slot5-69cbf9-UPRO-bp | buy | +91.2 | $561,447 | 10:15 | 144.54 / 144.61 | P: day 0, 3× SPY's +30 bps |
| slot5 | ab-20261103-slot5-69cbf9-UPRO-bp | buy | +49.5 | $18,098 | 10:01 | 140.04 / 140.11 | P: bootstrap completion |
| slot5 | ab-20261106-slot5-69cbf9-EFA-bp | buy | +59.2 | $53,016 | 10:03 | 101.89 / 101.91 | P: 11-05 de-lever rebalance |
| slot5 | ab-20261106-slot5-69cbf9-EFO-sf | sell | +222.3 | $25 | 09:30 | 67.09 / 71.54 | T |
| slot5 | ab-20261106-slot5-69cbf9-SPY-bp | buy | +60.2 | $328,203 | 10:03 | 739.52 / 739.57 | P: same pass sold UPRO −190 bps |
| slot5 | ab-20261109-slot5-69cbf9-SPY-bp | buy | +64.1 | $80,075 | 09:45 | 746.45 / 746.76 | B + P: rest of 11-06's buys |
| slot5 | ab-20261117-slot5-69cbf9-EFO-sf | sell | +229.2 | $22 | 09:30 | 67.49 / 70.44 | T |
| slot5 | ab-20261117-slot5-69cbf9-EFO-sp | sell | +74.6 | $4,065 | 09:44 | 67.05 / 69.02 | W |

What A4 is made of (notional-weighted bps vs the open, all fills through 2026-11-17): slot1 −7.2 (auction fills
+0.5, post-open −27.0); slot8 +10.1 (auction +0.1, post-open +10.1, all of it day 0: +21.1 on day 0, −25.1 after);
slot5 +11.2 (auction/pre-open +4.3 on $3.5k, post-open +11.2 on $2.0M; day 0 +69.0, after day 0 −42.2); slot9
control +29.1 (its one day-0 post-open fill, $983k at 10:15). The morning orders' own fills (OPG auction and
pre-open fractional legs) average +0.0 to +4.3 bps per slot; their only outliers are the two ~$25 EFO remainders (T).
