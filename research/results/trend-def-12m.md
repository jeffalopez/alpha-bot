# Research result: `trend-def-12m` → **FAIL**

- Pre-registration: `research/prereg/trend-def-12m.md` (sha256 `105e64b01d7f`, committed in `7a4760ebe624`); kind `exploration`, family `etf_trend_def`
- Strategy `alpha_bot.strategies.round3:EtfTrendSleeve` params `{"assets": ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC"], "cash_symbol": "CASH", "horizons": [252], "vol_window": 63}`; free params none
- Code `7a4760ebe624`, run 2026-11-02T06:25:46+00:00 on mac_sandbox; 8 registry rows (4 trials, the rest `rerun`); registry N = 546 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill >= sleeve.sharpe_tbill -0.1 | ✅ | 0.8184 >= 0.5745 |
| PRE_DEV: abs_max_drawdown <= sleeve.abs_max_drawdown × 1.25 | ✅ | 0.1034 <= 0.1155 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |
| DEV: sharpe_tbill >= sleeve.sharpe_tbill -0.1 | ❌ | 0.3643 >= 0.3700 |
| DEV: abs_max_drawdown <= sleeve.abs_max_drawdown × 1.25 | ✅ | 0.0710 <= 0.0797 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.924 | 0.404 | 0.818 | 0.0550 | 0.0662 | -0.103 | -0.552 | 0.333 | 0.130 | pass | robustness_predev |
| sleeve | PRE_DEV | 10 | 2007-02-28 → 2015-12-31 | 0.779 | 0.404 | 0.674 | 0.0462 | 0.0662 | -0.092 | -0.552 | 0.295 | 0.059 | pass | rerun |
| main | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.948 | 0.404 | 0.843 | 0.0566 | 0.0663 | -0.103 | -0.552 | 0.340 | 0.146 | pass | stress |
| sleeve | PRE_DEV | 5 | 2007-02-28 → 2015-12-31 | 0.817 | 0.404 | 0.712 | 0.0486 | 0.0663 | -0.092 | -0.552 | 0.305 | 0.074 | pass | rerun |
| main | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.874 | 0.404 | 0.769 | 0.0519 | 0.0661 | -0.105 | -0.552 | 0.319 | 0.101 | pass | stress |
| sleeve | PRE_DEV | 20 | 2007-02-28 → 2015-12-31 | 0.703 | 0.404 | 0.599 | 0.0414 | 0.0661 | -0.093 | -0.552 | 0.275 | 0.037 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.598 | 0.672 | 0.364 | 0.0277 | 0.1159 | -0.071 | -0.337 | 0.076 | 0.033 | pass | exploration |
| sleeve | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.702 | 0.672 | 0.470 | 0.0332 | 0.1159 | -0.064 | -0.337 | 0.095 | 0.057 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.117); members main, sleeve
- Hansen SPA DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.526); members main, sleeve

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| sleeve | PRE_DEV | 10 | 0.7795 / 0.7795 | 0.04619 / 0.04619 | -0.09237 / -0.09237 | None | ✅ |
| sleeve | PRE_DEV | 5 | 0.8172 / 0.8172 | 0.04858 / 0.04858 | -0.09184 / -0.09184 | None | ✅ |
| sleeve | PRE_DEV | 20 | 0.7035 / 0.7035 | 0.04143 / 0.04143 | -0.09334 / -0.09334 | None | ✅ |
| sleeve | DEV | 10 | 0.7016 / 0.7016 | 0.03317 / 0.03317 | -0.06377 / -0.06377 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "e1b4bc494478ba3e", "PRE_DEV": "df887ddaa1c1e219"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: FAIL (narrowly).** PRE_DEV 2007-02..2015 @10 bps: 12-month-only sleeve excess Sharpe 0.818 vs frozen
0.674 (≥ −0.10 ✅, it is *better* by +0.14); max DD 10.3% vs 9.2% (≤ 1.25× ✅); speed limit ✅. DEV @10 bps: 0.364 vs
0.470 (gap −0.106, bar −0.10 ❌ by 0.006); DD 7.1% vs 6.4% ✅. Registry N 546 (+4). Hard-rule 10: max DD < ⅓ of SPY's
fires mechanically, but this is a multi-asset trend sleeve (not an equity strategy) and its frozen comparator
reproduces the audited registry rows with the same property; not SUSPECT.
Meaning: the core's trend sleeve is definition-sensitive: the canonical 12-month signal was much better 2007–15 and
worse 2016–22, so neither definition dominates. Caveat logged on the sleeve's evidence; nothing changes. Grade **B**
(for "definition-sensitive").
