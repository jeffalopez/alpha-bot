# Results: research-queue runs (the 2026-11-01 refill and the seed queue)

> **Last reviewed:** 2026-11-02 · **Re-verify by:** none (results); re-run from the frozen prereg before relying on a number
> **Grade summary:** **B** core execution is robust (one-session delay −0.02 Sharpe; 4 tranches ≈ no change); **B** R3-1
> is a risk reducer only outside US large caps (DD ≈ ½ in 7 countries, IWM, 1928–60; Sharpe edge 2/7, not on IWM);
> **B** post-2002 Halloween effect is gone (US tie, 4/7 countries); **B−** B1 with SHY as risk-off asset (+0.3 pp/yr
> 1993–2015, slightly worse 2016–22); **B** the trend sleeve is definition-sensitive; **C** MOM-QQQ, GEM, country momentum
> (point estimates beat SPY pre-2016, SPA fails); **C** NI-Q quarterly net issuance (beats EW top-500, not SPY)
> **Related slots:** slot1 (B1 risk-off leg), slot8 / virtual `core_portfolio` (execution); virtual `b1_shy`, `core_tranche`
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).

### Mac batch 2026-11-02: 10 preregs + 1 rerun, one run each

Every item of [`research/QUEUE.md`](../QUEUE.md) (the 2026-11-01 refill, priorities 1–11) was run once on the Mac by the
main session's research agent, ahead of the daily cloud engineer, through `alpha_bot.research.runner` with the cloud
routine's scrubbed environment (empty HOME, fresh free data; venue `mac_sandbox`, 0 Actions minutes). Each prereg was
committed alone before its strategy code and its run; new code: `strategies/rq_*.py` with synthetic-data tests
(bounds, no look-ahead, defaults = prereg). Registry N 523 → 606 (+83 trial rows; reruns not counted). Windows: DEV
2016–22 and pre-2016 only; nothing on or after 2023-01-01. Each results file ends with the reading (verdict, bars,
meaning, grade).

| Id | Question | Verdict | Key numbers (@10 bps, gate window) | Grade |
|---|---|---|---|---|
| [rerun-r3-1-spy-carver](../results/rerun-r3-1-spy-carver.md) | Does R3-1 still reproduce from a cold cache? | ✅ reproduced | PRE_DEV Sharpe 0.759 vs SPY 0.548 | n/a |
| [mom-qqq](../results/mom-qqq.md) | B1 on QQQ beats SPY 1993–2015? | ❌ SPA p 0.18 | CAGR 11.4% vs 8.9%, excess Sharpe 0.595 vs 0.407 | C |
| [r31-oos](../results/r31-oos.md) | R3-1 beats buy-and-hold in 7 countries 2000–22 and US 1928–60? | ❌ Sharpe 2/7 | DD ≤ 0.7× in 7/7; 1928–60 DD 43.5% vs 83.7% | B (DD) / C |
| [core-lag1](../results/core-lag1.md) | Does a one-session execution delay hurt the core? | ✅ | excess Sharpe 0.693 vs 0.716; DD 11.0% vs 10.4% | B |
| [core-tranche](../results/core-tranche.md) | Does a 4-tranche trend sleeve keep the core's record? | ✅ | 0.709 vs 0.716; DD 10.8% vs 10.4%; turnover equal | B |
| [halloween-postpub](../results/halloween-postpub.md) | Sell in May after 2002, US + 7 countries? | ❌ | US 0.454 vs 0.456; 4/7 countries; DD better 7/7 | B |
| [r31-iwm](../results/r31-iwm.md) | R3-1 on IWM beats IWM 1993–2015? | ❌ | 0.368 vs 0.378; DD 27.1% vs 58.6% | B (DD) / C |
| [b1-shy-riskoff](../results/b1-shy-riskoff.md) | B1 with SHY instead of T-bills? | ✅ | 0.445 vs 0.424; CAGR +0.29 pp; DD 43.9% vs 45.3% | B− |
| [trend-def-12m](../results/trend-def-12m.md) | Trend sleeve robust to a 12-month-only signal? | ❌ narrow | PRE_DEV 0.818 vs 0.674; DEV 0.364 vs 0.470 (bar −0.10) | B |
| [gem-dual-mom](../results/gem-dual-mom.md) | Antonacci GEM beats SPY 1997–2015? | ❌ SPA p 0.23 | 0.546 vs 0.304; CAGR 9.8% vs 6.0%; DEV Sharpe 0.37 vs 0.67 | C |
| [country-mom](../results/country-mom.md) | Top-3-of-8 country momentum beats SPY 1997–2015? | ❌ SPA p 0.42, speed limit | 0.390 vs 0.327; turnover 5.5×/yr | C |

**What it changes for the bot.** Nothing live. (1) The core's record does not depend on same-day execution or on its
month-end rebalance date, so the self-heal design (a missed run trades the next session) is fine. (2) R3-1 and B1 are
drawdown tools, not return tools, everywhere we have looked; the core's 60% equity-timing budget is justified by risk,
not by alpha. (3) B1 with SHY is the one implementation tweak that helped (+0.3 pp/yr pre-2016) and is now a virtual
forward test (`b1_shy`); a live switch would need a confirmation prereg. (4) The 12-month vs blended trend definition
flips between regimes: a caveat on the trend sleeve's evidence, no change. (5) Calendar (Halloween), growth-tilted
(QQQ) and rotation (GEM, country momentum) ideas do not survive the family SPA; they stay out.

**Caveats.** (a) The runner's DEEPHIST `sharpe_tbill` uses the monthly DTB3 cash return, which starts 1954-02: for the
1928–60 (r31-oos) and 1928–69 (Halloween) windows it covers 1954+ only (Known Bug in ISSUES.md). r31-oos's DEEPHIST
Sharpe bar passed on that subsample, but its verdict fails on INTL anyway; Halloween's DEEPHIST was a report. (b)
Hard-rule 10's "max DD under ⅓ of SPY's" fires mechanically for the multi-asset core and trend-sleeve runs (core-lag1,
core-tranche, trend-def-12m); their frozen comparators reproduce the audited registry rows with the same property, so
it is the known R4-1/R3-2 characteristic, not a new look-ahead. (c) Plateau neighbours were run at all three PRE_DEV
costs (the runner's behaviour), so the trial counts are higher than some drafts' §10 estimates. (d) The r31-oos results
commit message (`ca57c5a`) names code `74afe4e2ed1c`, a typo: the run's code is `74afe4e6587a`, as its results json says
(history is not rewritten).

### NI-Q `ni-quarterly` (seed entry, run on the Mac 2026-11-02)

Blocked only because the DEV fundamentals panel (`~/alpha-bot/data/cache/stock_inputs_dev.pkl`, `scripts/build_stock_inputs.py`)
exists only on the dev Mac; run there through `alpha_bot.research.runner` (venue `mac_sandbox`, normal HOME so the panel and
the cached top-500 universe are visible). Prereg committed alone first; code `strategies/rq_ni_quarterly.py` (the A1
machinery with only `net_issuance`, re-formed at calendar quarter-ends, top 50 / exit 100). Exploration track: round 1's
DEV IC (t ≈ 2–2.5 at lags 3–6) is where the idea came from. Registry N 646 → 661 (+15 trials; 6 comparator reruns).

| Id | Question | Verdict | Key numbers (DEV 2016-03-31 → 2022-12-30, @10 bps) | Grade |
|---|---|---|---|---|
| [ni-quarterly](../results/ni-quarterly.md) | Does quarterly net issuance beat EW top-500 and SPY long-only? | ❌ 5/8 bars fail | Sharpe 0.599 vs SPY 0.680, EW 0.537; CAGR 11.2% vs 11.7% / 8.3%; PSR 0.51; SPA p 0.75; speed limit fails | C |

**What it changes.** Nothing live. The IC that rises with horizon does not become a long-only large-cap edge over SPY
after costs; daily correlation with A1 `quality_core` (slot3) 0.89, NI-Q − A1 ≈ 0 (t −0.03), so it adds nothing to slot3
or slot6 (both already hold net issuance as one component). **Caveats:** (a) the net-issuance panel only starts 2017-01-31
(it needs a share count 12 months back), so NI-Q held cash its first 10 months; on the invested window alone (post-hoc,
same series) it is Sharpe 0.64 vs SPY 0.63, +2.3%/yr (t 0.62), PSR 0.73, still below the bar. (b) The runner's EW
top-500 comparator is understated by the engine's 0.002 band at 1/500 weights (fine-band EW: Sharpe 0.584, CAGR 10.4%);
any comparator that equal-weights the whole top 500 should pass a smaller `band`.
