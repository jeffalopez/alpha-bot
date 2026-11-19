# GTAA-5 multi-asset trend sleeve: duplicate check (no run, no trial)

Date: 2026-11-18. Item: `docs/BACKLOG_LATER.md` → "Diversifying sleeve: multi-asset trend (GTAA-5), on DEV *and*
pre-2016". Sources: RESEARCH.md and the repo only (no web search; Faber's evidence is already graded B in
`research/topics/strategy-evidence.md`). **Nothing was run and nothing was logged in `research/trials.csv`.**

## Verdict: effectively a duplicate of the tested `etf_trend` family. Closed without a run.

The spec is Faber GTAA-5: SPY, EFA, IEF, VNQ, DBC, each held at 20% when its month-end price is above its
10-month SMA, otherwise that 20% goes to T-bills. It is not byte-identical to any registered spec, but the parts
that differ are parameter choices inside a family whose hypothesis has been tested on every window the repo's
data can reach. Running it now would add a trial to that family and bring no new evidence.

| Element | GTAA-5 | Already tested |
|---|---|---|
| Hypothesis | Long-only multi-asset time-series trend, T-bills otherwise, as a diversifier | Same: R3-2 `etf_trend_sleeve` (32 rows), R3-2 blend with B1, R4-1 core, R5-1 `broad_trend_sleeve`, D8, R7-1 core_growth (the levered growth use) |
| Assets | SPY, EFA, IEF, VNQ, DBC | R3-2: SPY, EFA, IEF, TLT, GLD, DBC (4 of 5 shared). R5-1's 33-ETF universe includes VNQ as its `real_estate` group under the same trend rule |
| Signal | Price > 10-month SMA | R3-2: average of 1/3/6/12-month excess return. Faber himself reports the result is robust across 6–12-month lookbacks, so this is a lookback variant, not a new mechanism. The 10-month SMA is already in the registry on SPY (`faber_sma_10m`) and in C3 (`sma_months = 10`, long history) |
| Weights | Equal, 20% each | R3-2: inverse 63-day vol. A sizing variant of the same exposures |

**The requested new evidence doesn't exist in the repo's data.** The item asks for long history as the primary
evidence. Pre-ETF proxies in `data/longhist.py`: EFA ← VGTSX from 1996-04, VNQ ← VGSIX from 1996-05, IEF ← VFITX
from 1991-10, and **no free proxy for DBC** (starts 2006-02; GC=F and ^SPGSCI were rejected for bad tracking,
`research/topics/long-history-data.md`). `data/deephist.py` covers only US equity, a 10-year Treasury, gold and
cash before 1993. So the full five-asset spec first has a signal at about 2006-12, and its only pre-2016 window,
2006-12 → 2015, is the window R3-2's primary PRE_DEV run (2007-02-28 → 2015), R4-1 and R5-1 (2008-01 → 2015)
already used. DEV 2016–22 is used heavily for the same family. Every earlier window for multi-asset trend
(1993–2015 core, 1970–92 and 1928–60 deep-history proxies, R8-BEAR 1926–2015) has also been seen
(`research/results/long-history-near-misses.md` rejects those re-tests for the same reason). Swapping in a
substitute for DBC, or dropping it, would change the classic frozen spec, which the item rules out.

**Goal fit is weak in any case.** Faber's own record (B) is "about the same return as buy-and-hold, smaller
drawdown, lower CAGR than equities in strong bull markets". That is the "smooth but trails" profile that Jeff's
2026-11-17 goal decision says isn't a go-live candidate on its own. A SPY + GTAA-5 blend at no more than SPY's
drawdown can't out-earn SPY unless GTAA-5 itself beats SPY's return. The levered "growth-book" use of a trend
sleeve already exists as R7-1 `core_growth` (slot5). With a 9-year usable window, a ≤ 2 pp/yr edge would also be
underpowered under the 2026-11-18 gate-power rule (`research/results/gate_power_2026-11.md`).

## What would reopen it

A free, point-in-time commodity total-return series (with roll yield and collateral) plus EAFE and REIT total
returns back to the 1970s, added to `longhist`/`deephist` with a tracking check against DBC/EFA/VNQ. With those, a
pre-registered one-time GTAA-5 run on unseen 1973–1992 data would be new evidence. Until then, nothing to run.
