# Research result: `ni-quarterly` → **FAIL**

- Pre-registration: `research/prereg/ni-quarterly.md` (sha256 `37153dae275b`, committed in `8a82f6b7d10e`); kind `exploration`, family `netiss`
- Strategy `alpha_bot.strategies.rq_ni_quarterly:NiQuarterly` params `{}`; free params ['top_n', 'hold_months']
- Code `b17947d5768d`, run 2026-11-03T02:14:58+00:00 on mac_sandbox; 21 registry rows (15 trials, the rest `rerun`); registry N = 661 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| DEV: sharpe_tbill > ew.sharpe_tbill | ✅ | 0.5461 > 0.4722 |
| DEV: cagr > ew.cagr | ✅ | 0.1120 > 0.0828 |
| DEV: psr_excess >= 0.8 | ❌ | 0.5141 >= 0.8000 |
| DEV: dsr > 0.95 | ❌ | 0.0475 > 0.9500 |
| DEV: spa_p <= 0.1 | ❌ | 0.7475 <= 0.1000 |
| DEV: speed_limit_pass == 1 | ❌ | 0.0000 == 1.0000 |
| DEV @20 bps: sharpe > bench.sharpe | ❌ | 0.5923 > 0.6789 |
| DEV: plateau, every neighbour psr_excess >= 0.70 (TEMPLATE §5) | ❌ | 0/12 neighbours |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.599 | 0.680 | 0.546 | 0.1120 | 0.1169 | -0.422 | -0.338 | 0.514 | 0.047 | FAIL | exploration |
| top_nx0.75 | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.580 | 0.680 | 0.528 | 0.1082 | 0.1169 | -0.414 | -0.338 | 0.479 | 0.042 | FAIL | exploration |
| top_nx1.25 | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.570 | 0.680 | 0.518 | 0.1065 | 0.1169 | -0.433 | -0.338 | 0.466 | 0.040 | FAIL | exploration |
| hold_monthsx0.75 | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.569 | 0.680 | 0.517 | 0.1056 | 0.1169 | -0.437 | -0.338 | 0.455 | 0.040 | FAIL | exploration |
| hold_monthsx1.25 | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.608 | 0.680 | 0.556 | 0.1147 | 0.1169 | -0.433 | -0.338 | 0.543 | 0.050 | FAIL | exploration |
| ew | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.537 | 0.680 | 0.472 | 0.0828 | 0.1169 | -0.323 | -0.338 | 0.076 | 0.034 | FAIL | rerun |
| a1 | DEV | 10 | 2016-03-31 → 2022-12-30 | 0.589 | 0.680 | 0.537 | 0.1118 | 0.1169 | -0.388 | -0.338 | 0.527 | 0.045 | FAIL | rerun |
| main | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.602 | 0.680 | 0.550 | 0.1129 | 0.1170 | -0.422 | -0.338 | 0.522 | 0.048 | FAIL | stress |
| top_nx0.75 | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.585 | 0.680 | 0.532 | 0.1092 | 0.1170 | -0.414 | -0.338 | 0.488 | 0.044 | FAIL | stress |
| top_nx1.25 | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.574 | 0.680 | 0.522 | 0.1073 | 0.1170 | -0.432 | -0.338 | 0.473 | 0.041 | FAIL | stress |
| hold_monthsx0.75 | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.573 | 0.680 | 0.521 | 0.1066 | 0.1170 | -0.437 | -0.338 | 0.464 | 0.041 | FAIL | stress |
| hold_monthsx1.25 | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.611 | 0.680 | 0.559 | 0.1154 | 0.1170 | -0.433 | -0.338 | 0.549 | 0.051 | FAIL | stress |
| ew | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.538 | 0.680 | 0.473 | 0.0830 | 0.1170 | -0.323 | -0.338 | 0.077 | 0.034 | FAIL | rerun |
| a1 | DEV | 5 | 2016-03-31 → 2022-12-30 | 0.593 | 0.680 | 0.541 | 0.1127 | 0.1170 | -0.388 | -0.338 | 0.535 | 0.046 | FAIL | rerun |
| main | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.592 | 0.679 | 0.540 | 0.1105 | 0.1168 | -0.423 | -0.338 | 0.500 | 0.046 | FAIL | stress |
| top_nx0.75 | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.571 | 0.679 | 0.519 | 0.1060 | 0.1168 | -0.415 | -0.338 | 0.460 | 0.040 | FAIL | stress |
| top_nx1.25 | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.562 | 0.679 | 0.510 | 0.1046 | 0.1168 | -0.433 | -0.338 | 0.449 | 0.038 | FAIL | stress |
| hold_monthsx0.75 | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.560 | 0.679 | 0.507 | 0.1034 | 0.1168 | -0.438 | -0.338 | 0.435 | 0.038 | FAIL | stress |
| hold_monthsx1.25 | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.603 | 0.679 | 0.550 | 0.1133 | 0.1168 | -0.433 | -0.338 | 0.530 | 0.049 | FAIL | stress |
| ew | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.533 | 0.679 | 0.468 | 0.0821 | 0.1168 | -0.324 | -0.338 | 0.073 | 0.033 | FAIL | rerun |
| a1 | DEV | 20 | 2016-03-31 → 2022-12-30 | 0.580 | 0.679 | 0.529 | 0.1096 | 0.1168 | -0.388 | -0.338 | 0.505 | 0.043 | FAIL | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA DEV @10 bps over 7 family series: p(SPA_c) = 0.748 (vol-matched 1.000); members a1, ew, hold_monthsx0.75, hold_monthsx1.25, main, top_nx0.75, top_nx1.25

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| ew | DEV | 10 | 0.5366 / 0.6185 | 0.08275 / 0.11025 | -0.32346 / -0.36976 | False | ❌ |
| a1 | DEV | 10 | 0.5886 / 0.5950 | 0.11180 / 0.11353 | -0.38849 / -0.38862 | False | ❌ |
| ew | DEV | 5 | 0.5377 / 0.6204 | 0.08298 / 0.11068 | -0.32350 / -0.36970 | False | ❌ |
| a1 | DEV | 5 | 0.5927 / 0.5751 | 0.11271 / 0.10825 | -0.38793 / -0.38801 | False | ❌ |
| a1 | DEV | 20 | 0.5801 / 0.5874 | 0.10965 / 0.11166 | -0.38835 / -0.38871 | False | ❌ |

**Reproduced:** False

Data fingerprints: `{"DEV": "314663ef0f3f7cf1"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent. **Not** the scrubbed empty-HOME environment
of the 2026-11-02 refill batch: this idea needs the local DEV fundamentals panel `~/alpha-bot/data/cache/stock_inputs_dev.pkl`
(84 month-ends 2016-01-29 → 2022-12-30, 1,165 of the universe's 1,189 instruments; nothing on or after 2023-01-01) and
the cached top-500 universe, so it ran with the normal HOME (`ALPHA_BOT_RESEARCH_VENUE=mac_sandbox`, research-only
env set by the runner). Prereg committed alone (`8a82f6b`) before the code (`b17947d`) and the one run. 0 Actions minutes.

**Verdict: FAIL** (5 of 8 bars). DEV 2016-03-31 → 2022-12-30 @10 bps: excess-of-T-bill Sharpe 0.546 vs EW top-500
0.472 ✅ and CAGR 11.2% vs 8.3% ✅, but vs SPY: Sharpe 0.599 vs 0.680, CAGR 11.2% vs 11.7%, max DD −42.2% vs −33.8%;
PSR(excess) 0.51 ❌; DSR 0.05 (N 661) ❌; family SPA p 0.75 ❌; speed limit ❌ (cost 0.018 Sharpe/yr vs a limit of 0.008 on a
pre-cost excess Sharpe of 0.031); @20 bps Sharpe 0.592 < SPY 0.679 ❌; plateau 0/12 neighbours ≥ PSR 0.70 ❌. Registry N
646 → 661 (+15 trials; 6 comparator rows `rerun`).

**Two caveats, both found after the run (the verdict stands as registered):**
1. **The net-issuance panel starts 2017-01-31** (it needs a share count 12 months earlier, and the panel's first
   values appear then: 23 names, 524 from 2017-02-28). The prereg assumed 2016-03-31, so NI-Q sat in cash for its first
   10 months while SPY rose 13.0%. *Post-hoc, invested window only* (2017-02-01 → 2022-12-30, same saved series, not a
   new trial): NI-Q Sharpe 0.640 vs SPY 0.632, CAGR 12.9% vs 11.1%, excess vs SPY +2.3%/yr (t 0.62), PSR(excess) 0.73;
   neighbours PSR 0.67–0.76; A1 0.584 / 11.5% / PSR 0.61. Even on that window it would miss the PSR 0.80 bar, and the
   DSR and SPA gates are far away. The FAIL is not an artefact of the cash months.
2. **The runner's EW top-500 comparator is understated** by an engine artefact: with ~500 names at 1/500 = 0.2% each
   and the engine's default rebalance band of 0.002, entries and exits whose weight change sits just below the band are
   skipped. With a 0.0005 band (diagnostic, not logged) EW is Sharpe 0.584, CAGR 10.4% (the runner's row: 0.537 /
   8.3%; the same comparator on the v2 universe goes the other way, 0.641 vs 0.587). So bars B1–B2 (beat EW) pass by
   less than the table says: NI-Q − fair EW ≈ +0.9%/yr full window (t 0.26), +3.6%/yr on the invested window (t 1.0).
   Any future comparator that equal-weights the whole top 500 should pass a smaller `band`.

**Correlation with the live sleeves (from the saved 10 bps series):** daily return correlation with A1
`quality_core` (slot3) 0.89, with EW 0.92, with SPY 0.91; correlation of excess-over-SPY returns with A1's 0.38.
NI-Q − A1 = −0.1%/yr (t −0.03) on the full window, +1.2%/yr (t 0.31) on the invested window. Per year vs SPY:
2016 (Apr–Dec, in cash) −11.1 pp, 2017 −0.5, 2018 −4.3, 2019 −1.1, 2020 −5.8, 2021 +8.0, 2022 +10.9: the whole edge is 2021–22 (the buyback-heavy
value/energy rebound), the same pattern as A1. The prereg made the slot3 / slot6 composite check conditional on a
PASS, so no composite trial was run. **Not worth adding to slot3 or slot6:** net issuance is already one of A1's three
components and one of SM-1's; on its own, quarterly, it is a noisier version of the same bet (t < 1 against SPY, A1
and EW alike), and DEV is in-sample for this signal anyway.

Meaning: the round-1 finding that net issuance's IC rises with horizon (t ≈ 2–2.5 at lags 3–6) does **not** turn into
a long-only large-cap portfolio that beats SPY after costs on DEV; the slower schedule cuts turnover (1.6×/yr vs A1's
2.0×) but there is too little excess for even that to clear the speed limit. This closes the large-cap quarterly
issuance lead on DEV; the small/mid version stays covered by SM-1 (slot6, forward). No slot, virtual or config change.
Grade **C** (DEV in-sample for the signal, t < 1, edge confined to two years).

**Correction 2026-11-02 (caveat 2 fixed; [detail](../../docs/history/done-2026-11.md#2026-11-02-research-tool-fixes-ew-universe-rebalance-band-deephist-t-bills)):** the runner now gives `ew_universe_v2` a band of
0.25 × 1/N. Rerun (`kind=rerun`, rows 985–987): EW @10 bps Sharpe 0.584, excess-of-T-bill Sharpe 0.528, CAGR
10.4%. B1 0.546 > 0.528 ✅ and B2 11.2% > 10.4% ✅ still pass, by less; the verdict (FAIL) is unchanged.
