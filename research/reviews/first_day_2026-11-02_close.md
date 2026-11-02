# First-day close review: Mon 2026-11-02

Reviewed 2026-11-02 at about 17:30 ET, against `paper-reports` @ 3117c97 (monitor 21:50 UTC, dashboard 21:53 UTC,
release 6285f91). Trading ran `last-green`; `last-green` was promoted to 0125808 (= main) at 22:08 UTC, after
the close. No workflows were dispatched, and no strategy, parameter, risk limit, slot or key was changed.

## In plain English (5 lines)

1. All nine paper accounts traded on day one. None is halted or degraded, and no account has a code-caused problem.
2. Paper has no real opening auction, so most 9:30 orders expired. The "after the open" pass then bought most of the
   positions within cash. Only the momentum account (slot2) is still ~96% cash: today's code had no pass for it.
   Tomorrow's code completes every unfilled order after the open.
3. The dashboard said some accounts' orders "didn't fill" even though they now hold their positions. That's fixed.
4. Some small-company buys paid a high price because the free price feed shows very wide quotes. This is explained
   and logged. A guard against it is on the to-do list.
5. GitHub's scheduled jobs ran hours late again, and the Mac backup ran the trading instead. Nothing for Jeff to do.

## Per-slot status (after the close, broker view)

| slot | strategy | equity | day | held | flags | open alerts (all LOG) |
|:--|:--|--:|--:|:--|:--|:--|
| slot1 | spy_voltarget | 99,221 | −0.8% | SPY 96%, BIL 3% | none | none (green) |
| slot2 | stmom_top500_long | 1,000,649 | +0.1% | 6 names, cash 96% | none | cash_drag |
| slot3 | quality_core | 991,736 | −0.8% | 40 of 50 names, cash 23% | none | bp_clipped, cash_drag |
| slot4 | daylab | — | — | cash | none | entry_not_filled (QQQ CLS 0/43) |
| slot5 | core_growth | 977,624 | −2.2% | 5 funds, cash 4% | none | bp_clipped, cash_drag |
| slot6 | smallmid_composite | 987,727 | −1.2% | 89 of 100, cash 14% | none | bp_clipped, cash_drag |
| slot7 | daylab | — | — | IWM 22% overnight | none | entry_not_filled (IWM 78/106, TLT 0/365) |
| slot8 | core_portfolio | 992,678 | −0.7% | 4 funds, cash 2% | none | bp_clipped |
| slot9 | buy_and_hold (control) | 989,273 | −1.1% | SPY 98% | none | bp_clipped |

There are no `DEGRADE`, `HALT_SAFE` or `RESYNC` files, all nine `health/<slot>.json` exist, and the state files
saved. Overall health is yellow (tier LOG) because of the alerts above, which are expected on day one.

## Fills vs expected

- **Opening (OPG) legs:** 9 of 238 filled in full, 6 partly, 223 expired. This is the known paper artifact: Alpaca
  paper has no opening auction (the 11-03 decision entry probed it: 89% of limits had the open inside the limit).
  The decision is already made and in `last-green`: the post-open pass completes every unfilled leg.
- **Post-open pass (~10:15 ET, run by the Mac fallback):** it sent 156 orders on slots 1/3/5/6/8/9 and filled 135
  in full. Weighted shortfall vs the IEX quote mid at submission: slot1 +0.3, slot3 +22.5, slot5 +3.3, slot6 −8.7,
  slot8 +2.0 and slot9 +0.5 bps. Slot2 got no pass: its morning wasn't clipped, and today's release only topped up
  clipped buys. From 11-03 the pass is due whenever the morning sent legs.
- **Execution quality vs the official open:** not measurable yet. The monitor reads official opens from daily bars,
  and the free data plan serves only complete sessions (through yesterday). So the 150 *filled* orders' rows stay
  pending (`execution.json` "pending") and join on the 11-03 monitor. Only the unfilled/not-submitted rows
  finalized today, which is why `health.json` shows "filled 0" today. That is expected, not a join error.
  `fill_explanations_needed.md` doesn't exist yet for the same reason.
- **Fills > 25 bps worse than their benchmark:** 41 post-open fills vs the IEX mid. All are **explained** (wide
  single-venue IEX quote, 10–3,100 bps; 37 of 41 inside the IEX bid/ask, 13 at the ask, all within the collar). The
  table with client order ids is in [done-2026-11](../../docs/history/done-2026-11.md#2026-11-02-close-review-post-open-fill-explanations-forward-exam-a5-rule).
  Worst: slot6 APPN +822, slot6 QLYS +762, slot6 LRN +743, slot6 HNGE +742 and slot3 EAT +717 bps. The real cost
  of paying the ask of wide small-cap books is now an open Known Bug (post-open spread guard).
- **Biggest pre-open fills vs the 10-30 decision close:** slot6 SBH +165, YOU +159, M +158; slot2 ZTS +98; slot1
  SPY +50 bps. That is overnight drift, not cost. The judgement vs the official open comes on 11-03.

## Post-open top-ups

| slot | sent | filled in full | notional | note |
|:--|--:|--:|--:|:--|
| slot1 | 2 | 2 | $4.8k | topped up the clipped BIL/SPY remainder |
| slot3 | 50 | 40 | $775k | 10 day limits unfilled → repair next run |
| slot5 | 5 | 5 | $960k | whole book bought after the open |
| slot6 | 94 | 83 | $798k | 11 unfilled |
| slot8 | 4 | 4 | $980k | whole book |
| slot9 | 1 | 1 | $983k | whole SPY position |

## Day-lab entries

The labs placed CLS market buys at 15:24 ET. Paper has no closing auction: slot4 QQQ 0/43 expired; slot7 IWM 78/106
partly filled at 279.06 (−2.9 bps vs the official close 279.14); TLT 0/365. `fill_realism.csv` has the one IWM row.
This is already addressed: from 11-03, paper labs enter with a late `day` limit (`paper_close_style: day_limit_late`).

## Dashboard check (phone, GitHub markdown)

It renders cleanly: one bullet per account, short tables, no broken numbers. These were wrong and are **fixed in
this push** (they take effect after the next promote):

- "Sent orders, but none filled" on slots 3/5/8/9, while they hold 77–98% invested. The "Today" line ignored the
  post-open pass. It now reads e.g. "First day: bought 1,290.82 shares of SPY; 0 of 1 opening orders filled in
  full; 1 of 1 filled in full after the open".
- "didn't fill because the price opened outside the allowed range". For paper OPG expiries this is wrong. It now
  reads "expired unfilled (the paper broker has no real opening auction)"; real collar misses keep the price wording.
- "What we learned: 9 of 238 filled … retried next trading day" now adds "the post-open pass then filled 135 of
  156 in full".
- "Since start +0.0%" next to "Today −0.8%": the equity log gains its first close only at the next run. It now
  shows "—" until then.
- Budget sentence: "5 non-essential runs skipped (self-tests, data prewarm or virtual forward tests)". They were
  release tests. It now names the classes actually skipped.

Left as is: "8 of 9 need attention" is technically true (LOG alerts), and it should clear as the cash/clip alerts
resolve over the next sessions.

## Actions minutes

The month stands at **525 of 2,000** (26%), projected 1,384, tier green. Today (UTC 11-02) billed about 193
minutes: release 129 (17 release runs: pushes plus verifications), paper-trade 32, monitor 23, daylab 9. Release verification was most of
it, more than the "one per batch" rule intends, because several change batches merged during the day. The budget
guard classified the skipped push-triggered release tests as surplus-class; trading and monitoring were never
skipped.

## Ops

- GitHub crons ran 8–10 h late or not at all (only the 13:42 UTC paper-trade schedule fired in the morning; the
  21:30 monitor was dispatched by the Mac at 21:49). The Mac fallback ran the morning (09:15 ET) and post-open
  (10:16 ET) phases for every slot ("missing on paper-reports after the deadline"), and it worked. This was known
  (daylab.yml comment, dispatch-first fallback); no change.
- There is no `ops/selftest.json` on paper-reports, and the monitor reused the recent self-test pass (expected).

## Issues

**Fixed (this push):** dashboard post-open counting / paper-expiry wording / first-day "—"; budget skip wording.
Tests: `tests/test_dashboard_today.py` (3 new), `tests/test_budget.py` (1 new). Ruff clean, full pytest
2211 passed.

**Open:** post-open spread guard (Known Bugs); slot2 stays ~96% cash until the 11-03 post-open pass; official-open
join and OPG fill explanations on the 11-03 monitor; whether `execution.json` lookups fit `MAX_LOOKUPS = 60`
(slot6 has 91 pending, so it takes two monitor runs).
