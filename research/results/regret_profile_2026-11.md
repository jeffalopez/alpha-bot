# Regret profile: how often each live book trails SPY (2026-11-15)

Gap analysis G1 ([gap-analysis-2026-11](../topics/gap-analysis-2026-11.md)). **Descriptive, not a trial.** Saved
research return series at 10 bps (registry `returns_hash`), spliced monthly, through 2022-12-31 (holdout untouched).
Script `scripts/regret_profile.py`, numbers `regret_profile_2026-11.json`.

- B1: R8-BEAR French-daily rerun 1926-07..2015 (`deeb797dc73e9659`) + DEV (`9b66510a6d36d36e`).
- Core: R8-BEAR monthly proxy 1961-03..1992 (`1e5cfc352cfb3555`) + PRE_DEV (`18af8e35772140a2`) + DEV (`51025d89a7ed0a0b`).
- Growth: R8-BEAR monthly proxy 1961-03..1992 (`6816b8aa294645c6`; **synthetic: 3× funds didn't exist**) + PRE_DEV
  (`018be83942fda3e5`) + DEV (`1ead0112dd211c7d`).
- "SPY" = each segment's own benchmark (CRSP market before 1993, SPY total return after). "Vol-matched mix" = SPY ×
  (book vol / SPY vol) + T-bills, fixed weight; for growth (w 1.24) it needs borrowing, so it is a yardstick only.

| Book | Period | CAGR (SPY) | Max DD (SPY) | Trails SPY: 3y / 5y / 10y windows | Median gap 5y | Bad case 5y (10th pct) | Worst 5y |
|---|---|---|---|---|---|---|---|
| B1 | 1926–2022 | 9.4% (9.8%) | −68% (−84%) | 77% / 76% / 73% | −0.3 pp/yr | −2.6 | −15.3 (to 1937-06) |
| Core | 1961–2022 | 8.7% (10.0%) | −17% (−51%) | 70% / 65% / 68% | −1.8 | −7.3 | −12.3 (to 2014-02) |
| Growth | 1961–2022 | 11.0% (10.0%) | −43% (−51%) | 41% / 33% / 17% | +1.6 | −2.8 | −6.3 (to 1991-09) |

Versus the vol-matched mix (same risk as the book, from SPY + T-bills): B1 trails in ~30% of windows (median +1.0
pp/yr), core in 32% / 32% / 11% (median +0.8 to +1.3), growth ~50% (≈ 0).

**Reading.** (1) B1 trails SPY most of the time but by little (median −0.3 pp/yr), and wins big in crashes (1930s).
(2) Core gives up about 1–3 pp/yr in most stretches, sometimes 7+ pp/yr over 5 years (the 2010s bull market), for
crashes a third as deep (−17% vs −51%); per unit of risk it beats SPY + T-bills in ~70–90% of windows. (3) Growth beat
SPY in two-thirds of 5-year windows with somewhat smaller crashes, but its pre-1993 part is synthetic and its edge vs
a same-risk SPY mix is ≈ zero: its extra return is mostly extra risk. Pre-tax; in a taxable account every book
trails more (C6). Grade C (descriptive; proxies before 1993).

**Decision this informs:** which kind of ride the real money takes (ISSUES.md → Needs Jeff).
