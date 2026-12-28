# Post-open pass execution cost: real or benchmark artifact? (2026-12-28)

> **Last reviewed:** 2026-12-28 · **Re-verify by:** 2027-03-31 (once ~3 months of post-open fills carry `quote_last`)
> **Grade summary:** IEX-mid benchmark artifact **A** (own data, mechanism visible fill by fill); true cost ≈ +4–5 bp per
> traded dollar **B** (IEX last-trade reference, small n, paper fills without impact); passive-execution savings **C** (estimate)
> **Related slots:** slot2, slot3, slot6 (the artifact); slots 1/5/8/9 forward exam (measurement only, execution unchanged)
> Data: `~/alpha-bot-fallback/paper-reports/reports/<slot>/execution.csv` + `execution.json` + `<day>.postopen.json`,
> fills 2026-11-02 to 2026-12-24 (563 filled post-open orders, 7 slots). Read-only; no broker or data calls.
> Analysis scripts were throwaway (session scratchpad); every number below can be reproduced from those files.

## Question

Against the fill-time reference (the post-open pass's own quote mid at submission), post-open fills cost slot2
+14.5 bp, slot3 +19.3 bp, slot6 −11.9 bp (notional-weighted). Is that execution cost, or the benchmark?

## Answer: mostly the benchmark (grade A for the artifact; B for the size of the true cost)

**The quote is IEX-only** (`data/live.py latest_quotes(feed="iex")`, free plan). Paper fills marketable limits
at the consolidated NBBO touch (broker-alpaca-live.md, paper vs live #5). For liquid names IEX ≈ NBBO; for single
stocks IEX's displayed quote is often one side at the NBBO and the other far away, so its mid is not the market's.

1. **Cost scales with the IEX spread, not with anything we did.** All slots, by IEX quoted spread at submission
   (notional-weighted bp vs IEX mid; median IEX half-spread):

   | IEX spread | n | vs IEX mid | median | sd | IEX half-spread |
   |:--|--:|--:|--:|--:|--:|
   | < 5 bp | 100 | +0.6 | +0.6 | 2 | 0.5 |
   | 5–10 | 39 | −1.6 | 0.0 | 21 | 3.5 |
   | 10–25 | 62 | +1.7 | +4.3 | 16 | 7.7 |
   | 25–50 | 61 | +10.4 | +14.7 | 19 | 18 |
   | 50–100 | 39 | +7.6 | +10.8 | 26 | 32 |
   | 100–300 | 42 | +19 | +36 | 55 | 71 |
   | ≥ 300 | 166 | +27 | +34 | **350** | 415 |

   Where the IEX quote is tight, the fill costs exactly the half-spread (+0.6 bp): a marketable limit crossing the
   spread, as designed. Above 50 bp the per-fill noise is hundreds of bp.
2. **Fills sit at −1, 0 or +1 IEX half-spreads from the IEX mid (trimodal).** For IEX spreads ≥ 100 bp
   (n = 208), x = (fill − IEX mid)/(IEX half-spread): 43 fills at x ≈ +1 (the IEX far touch *was* the NBBO), 31 at
   x ≈ −1 (the IEX near touch was the NBBO, e.g. slot2 AWK sell 2026-11-30: IEX 143.73/152.96, filled 152.72,
   "−298 bp"), 78 in the middle. On average (notional-weighted) fills were **58 bp (slot2), 120 bp (slot3), 440 bp
   (slot6) better than the displayed IEX far touch**: the NBBO was much tighter than the IEX quote.
3. **A handful of such fills drive the headline.** slot3's +19.3: EAT +717 bp (IEX spread 1,434 bp) alone is +11.9;
   TMUS, FANG, HCA, ADBE add ~19 more, W/DLTR/FICO (−230 to −282) take ~12 back. slot6's −11.9: KURA −810,
   LINC −773, SEZL −857, BJRI −801 vs APPN +822, GFF +771, LRN +743 (IEX spreads 1,400–1,830 bp). slot2: SNPS, NOW,
   INTU, ZS, VST (+190 to +300) vs AZO, DHI (−190 to −250). By day: slot2's 11-03 (bootstrap, +14) and 11-30
   (strategy switch, 72 sells, +18) carry 68% of its notional; every day since 12-01 is ≤ +2.1 bp except 12-02
   (2 fills, $12k, +61).
4. **Not staleness, not slow fills, not one side.** Quote age at submit: median 4 s (slot2), 5 s (slot3), 34 s
   (slot6); no monotone pattern by age. Submit→fill: median 2–5 s; the 50 fills > 300 s (thin names, limits resting) are *cheaper* (−82 bp vs IEX mid). Both buys
   and sells look positive under wide quotes (slot2 buys +40, sells +34), so it is not drift in one direction.
   The 2026-11-02 rows predate the spread guard (`live.spread_guard`, 2026-11-03) and record no last trade.

**A consistent reference gives the real cost.** The pass itself already stops trusting a mid wider than 50 bp and
prices off the IEX last trade (`price_ref = guard_last`). Its report keeps that trade implicitly (`postopen_prices`
guard limits = last × (1 ± 0.25%), tick-rounded; inverted within a tick). Mid when IEX ≤ 50 bp, else that last trade
(cluster bootstrap by slot-day, 95% CI):

| slot | old (IEX mid) | new reference | 95% CI | coverage of notional | vs last on wide-quote fills |
|:--|--:|--:|:--|--:|--:|
| slot2 | +14.5 | **+4.3** | +1.0 … +6.5 | 100% | +7.6 (+0.3 … +11.0), n 91 |
| slot3 | +19.3 | **+3.8** | +0.5 … +8.7 | 64% | +6.0 (+3.0 … +8.8), n 28 |
| slot6 | −11.9 | **+5.3** | +1.0 … +11.3 | 54% | +8.8 (+7.8 … +11.0), n 41 |
| slot5 | +4.1 | −0.3 | −1.2 … +0.8 | 94% | (5 wide fills, no last) |
| slot1 / 8 / 9 | +0.9 / +1.1 / +0.5 | unchanged | | 100% | |

Pooled slots 2/3/6: **+4.3 bp (+2.0 … +6.5)** per traded dollar: tight-IEX fills +2.7 (+1.2 … +4.5), wide-quote fills
vs the last trade +7.6 (+3.8 … +10.2). That is roughly what crossing an NBBO spread costs (large caps ~2–6 bp
half-spread at 10:00 ET, small/mid caps more). Caveats: the last trade is IEX's too (can be seconds to minutes old);
the guard caps a filled order at last ± 25 bp, so fills are mildly selected; paper has no market impact.

## What would a pro do, and what would it save?

Cost per rebalance in bp of **equity** = post-open turnover × cost per traded dollar. Median post-open turnover on a
normal day (excluding bootstrap/switch days): slot2 9%, slot3 11%, slot6 4.5%, slots 5/8 7–10% (cost ≈ 0).

| option | saving (bp of equity per normal rebalance) | why not now |
|:--|:--|:--|
| Passive limit at mid / near touch, N min, then escalate | slot2 ≈ 0.1–0.2, slot3 ≈ 0.1–0.2, slot6 ≈ 0.05–0.15 (capture 30–50% of a ~4–5 bp cost; adverse selection takes the rest). Switch days (slot2 11-30, 143% turnover): ≈ 2–3. ≈ 5–10 bp/yr for weekly slot2 | Inside the CI noise; Alpaca paper can't validate it (no queue: a resting limit fills as soon as the NBBO touches it, so paper overstates passive fills); a peg is not among the order types the bot uses (cancel/replace emulation, more states vs the never-borrow budget, top-up pass and idempotent ids; peg availability unverified, grade C); changes exam-slot execution |
| Smaller collar | 0: fills are at the touch, far inside the 2% collar (and the 25 bp guard) | Only adds non-fills (cash drag) |
| SIP quotes for pricing | ≈ 0 on cost (paper already fills at the NBBO); better guard limits on thin names (fewer non-fills: slot3 11/102, slot6 20/176 post-open orders unfilled) | Real-time SIP is a paid data plan: Jeff's call (§3); the free plan has SIP ≥ 15 min old, enough to *measure* after the fact |
| Wait for the opening rotation to settle (later pass) | ≈ 0.1 (spreads narrow after ~10:00) | The pass submits 09:43–10:16 ET (median 09:45); later adds open-to-fill tracking error vs the simulators |
| Live account | The opening auction fills the legs (no spread paid); the post-open pass then trades only what cash couldn't fund before the auction (rotation buys, leftovers): roughly half the paper turnover | Nothing to change before live |

**Decision: no trading-code change.** Nothing is clearly better at a size we can detect: the true cost is
≈ 4–5 bp per traded dollar (≈ 0.2–0.5 bp of equity per normal rebalance), most of it the NBBO spread any
marketable order pays, and paper cannot test passive execution. Exam slots 1/5/8/9 trade liquid ETFs at
≈ 0–1 bp: nothing to save there. Revisit passive execution only for a live account with ≥ 3 months of its own fills,
or if a switch-heavy strategy (100%+ turnover days) goes live.

## What changed (benchmark only; `execution/telemetry.py`, observation code)

- `fill_ref`: a post-open order's IEX mid is its reference only when the IEX spread is ≤ 50 bp
  (`MID_REF_MAX_SPREAD_BPS` = `live.SPREAD_GUARD`); wider → the last trade the pass read (`quote_last`), else no
  reference (`fill_ref_kind = postopen_wide_quote`, reported, not judged on the mid).
- Such a fill still needs a written explanation when it is more than 25 bp beyond the displayed IEX far touch (the
  NBBO's is at least as good, so that is a sure lower bound on what it overpaid).
- Records written before `quote_last` existed (to 2026-12-27) recover the guard's last trade from the pass report
  (`guard_refs`, first pass only, never a top-up `-bq` order). The submission record also keeps `quote_last_ts`.
- `summary()['postopen']` adds `fill_ref_coverage` and `unjudged_wide_quote`; the weekly line states coverage < 100%.
- Consumers: drift's `fill_slippage` (LOG level) and the engine report read the same function, so paper alerts no
  longer fire on IEX-quote artifacts. No order, size, timing or decision changes (exam slots' execution
  byte-identical). Exam-slot *measurement*: slot5's post-open figure moves +4.1 → −0.3 bp (5 wide-quote fills now
  unjudged); slots 1/8/9 unchanged.

**Next measurement step (not done; data call):** in the monitor's after-close join, look up the historical SIP NBBO
at each post-open submit time (free plan: SIP ≥ 15 min old) and use its mid as the reference. That would cover the
remaining unjudged fills and replace the IEX last trade.
