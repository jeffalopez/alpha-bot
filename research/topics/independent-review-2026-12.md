# Independent review of the research and code (2026-12-29)

> **Last reviewed:** 2026-12-29 · **Re-verify by:** 2027-05-14 (after the forward exam)
> **Grade summary:** no new A-grade edge; three new ideas tested, none promoted (C); the published numbers hold up
> **Related slots:** all

Asked for by the owner: outside reviewers with different jobs (quant, statistician, execution engineer, risk manager,
allocator, plain-SPY advocate, data and AI-test auditors), then second reviewers trying to disprove every finding.
No order was placed and no slot, schedule or registered test was changed. This page holds what matters for later work.

## What held up
- **No look-ahead.** Rewriting all prices and filings after a date left earlier weights bit-identical for nine strategies;
  known-Sharpe, exact-cost and planted-signal worlds came back right.
- **B1 replicates** with code written from scratch: 2016–22 CAGR 9.62%, excess Sharpe 0.672, max DD −19.53% (ours: same);
  1993–2015 7.96% / 0.433 / −44.90% (ours 7.97%). The prices were a separate copy but also Yahoo-derived, so this tests
  the code, not the vendor. R3-1 matched within 0.003 Sharpe. R4-1 only partly checked, R7-1 and SB-3 not (no data).
- **SPA, PBO, DSR, haircuts, bootstrap** implementations have the right size.
- **The forward record** reconciles: 638 fills agree across three records. `core_growth` / SB-3 trailing SPY by about 7 points is
  what a vol-targeted, levered book does in a fall and quick rebound (≈ 3.7 points from changing exposure), not a defect.

## What to be careful with
- **B1 is sensitive to tiny price differences:** 3–5 bp of noise in the closes moves its 2016–22 Sharpe between 0.79 and 0.84.
  Sharpe gaps under ~0.03 between B1 variants can't be ranked.
- **How long it takes to know** (years of forward data for 80% power at a true +2%/yr vs SPY): B1 ≈ 100, core ≈ 290,
  growth ≈ 250. A forward-exam PASS shows that a book follows its model; it says almost nothing about beating SPY.
- **The go-live rule (`GO_LIVE_PLAN`) would propose a book with zero true edge about half the time** (49–55% simulated with
  the plan's own code; 36–41% at history's own mean). It isn't frozen: tighten or relabel it before May.
- **Paper dividends:** the ledger's price source missed DBC $0.8643 (ex 2026-12-21) and AVUV $0.5969 (ex 12-16), while paper did
  credit a few small stock dividends. `paper_adjust` now reports both as a cross-check (`adjusted_return_checked`); the
  booked series is unchanged because the slot checkpoints read it. Corrected through 12-24: slot5 −8.92% (was −9.19%),
  slot8 −2.40% (−2.55%), slot2 −0.64% (−0.90%). **Open for the exam auditor:** how to treat a dividend that paper does pay.
- **Growth's exam tracking (A1):** most of the 1.00% allowance is used, mainly by paper's missing opening auction. Rule on
  that before the result is known, not after.

## New ideas tested (pre-registered before any result; 1965–2022, equity 9.97%/yr, max DD −50.8%)
Eight runs in all, outside the repo's registry because the price data can't be committed. **Count them: N + 8.**

| Idea | Gap vs equity, pp/yr [95% CI] | Max DD | Since mid-2012 | Verdict |
|---|---|---|---|---|
| Equity + 30% long/short trend (stocks, Treasuries, gold) | +1.95 [0.7, 3.2] | −46.6% | +0.41 [−2.2, 2.9] | ❌ missed 1 of its bars; weak since publication (C) |
| Equity + Treasuries only when slope and trend are positive | +0.88 [0.1, 1.7] | −47.0% | −0.58 | passed its bars, but no better than an always-on overlay (C); parked |
| Core at a steady ~2× (cut-down version) | +1.93 [−0.1, 4.1] | −33.5% | −0.09 | ❌ 2 narrow misses; ≈ SPY's return with about a third less fall |

- A second person rebuilt the trend overlay from its written rule alone: +1.91.
- **Gold trap:** monthly *average* gold prices used as month-end prices create about 2.1 pp/yr of fake trend profit per 1× of
  gold. Lag them a month or use real closes.
- The closest investable form, 70% S&P 500 fund + 30% RSST: forward guess +0.3 pp/yr before tax (−0.2 to +0.8). RSST's
  worst fall was −30.8% against −18.8% for the S&P. A forward test would need centuries; information-only at most.

## Don't redo
Steady-leverage core, paid-duration overlay, home-made 3-market trend, box spreads in an IRA, levered low-vol, country CAPE,
long-term reversal, dividend capture, SPAC / rights / index-deletion trades for a small account.
