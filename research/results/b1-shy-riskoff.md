# Research result: `b1-shy-riskoff` → **PASS**

- Pre-registration: `research/prereg/b1-shy-riskoff.md` (sha256 `2238c700cc76`, committed in `779d6e3c479d`); kind `exploration`, family `riskoff_asset`
- Strategy `alpha_bot.strategies.library:SpyVolTarget` params `{"band": 0.1, "cash_symbol": "SHY", "sigma_target": 0.16, "vol_window": 20}`; free params none
- Code `779d6e3c479d`, run 2026-11-02T06:25:01+00:00 on mac_sandbox; 8 registry rows (4 trials, the rest `rerun`); registry N = 542 trials
- Holdout (2023-01-01 → today): **not evaluated** (the runner cannot; only `backtest/holdout.py` can).

## Bars (pre-registered; PASS needs all)

| Bar | Result | Detail |
|---|---|---|
| PRE_DEV: sharpe_tbill > b1.sharpe_tbill | ✅ | 0.4454 > 0.4242 |
| PRE_DEV: cagr > b1.cagr | ✅ | 0.0812 > 0.0783 |
| PRE_DEV: abs_max_drawdown <= b1.abs_max_drawdown | ✅ | 0.4386 <= 0.4525 |
| PRE_DEV: speed_limit_pass == 1 | ✅ | 1.0000 == 1.0000 |

## Runs vs SPY buy-and-hold (same dates, same costs)

| Run | Window | bps | Period | Sharpe | SPY | Sharpe(T-bill) | CAGR | SPY CAGR | Max DD | SPY DD | PSR(excess) | DSR | Speed limit | Kind |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.640 | 0.548 | 0.445 | 0.0812 | 0.0894 | -0.439 | -0.552 | 0.175 | 0.001 | pass | robustness_predev |
| b1 | PRE_DEV | 10 | 1993-01-29 → 2015-12-31 | 0.617 | 0.548 | 0.424 | 0.0783 | 0.0894 | -0.453 | -0.552 | 0.133 | 0.001 | pass | rerun |
| main | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.649 | 0.548 | 0.454 | 0.0825 | 0.0895 | -0.435 | -0.552 | 0.194 | 0.001 | pass | stress |
| b1 | PRE_DEV | 5 | 1993-01-29 → 2015-12-31 | 0.626 | 0.548 | 0.433 | 0.0797 | 0.0895 | -0.449 | -0.552 | 0.149 | 0.001 | pass | rerun |
| main | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.622 | 0.548 | 0.427 | 0.0785 | 0.0894 | -0.446 | -0.552 | 0.141 | 0.001 | pass | stress |
| b1 | PRE_DEV | 20 | 1993-01-29 → 2015-12-31 | 0.599 | 0.548 | 0.406 | 0.0757 | 0.0894 | -0.460 | -0.552 | 0.104 | 0.000 | pass | rerun |
| main | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.740 | 0.672 | 0.656 | 0.0938 | 0.1159 | -0.206 | -0.337 | 0.179 | 0.071 | pass | exploration |
| b1 | DEV | 10 | 2016-01-04 → 2022-12-30 | 0.745 | 0.672 | 0.662 | 0.0947 | 0.1159 | -0.196 | -0.337 | 0.185 | 0.073 | pass | rerun |

## Gates (CLAUDE.md §6)

- Hansen SPA PRE_DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.083); members b1, main
- Hansen SPA DEV @10 bps over 2 family series: p(SPA_c) = 1.000 (vol-matched 0.268); members b1, main

## Registry match (identical specs already in research/trials.csv)

| Run | Window | bps | Sharpe new / registry | CAGR new / registry | Max DD new / registry | Returns identical | Match |
|---|---|---|---|---|---|---|---|
| b1 | PRE_DEV | 10 | 0.6173 / 0.6173 | 0.07832 / 0.07832 | -0.45255 / -0.45255 | None | ✅ |
| b1 | PRE_DEV | 5 | 0.6262 / 0.6262 | 0.07966 / 0.07966 | -0.44903 / -0.44903 | None | ✅ |
| b1 | PRE_DEV | 20 | 0.5994 / 0.5994 | 0.07567 / 0.07567 | -0.45951 / -0.45951 | None | ✅ |
| b1 | DEV | 10 | 0.7452 / 0.7452 | 0.09469 / 0.09469 | -0.19587 / -0.19587 | None | ✅ |

**Reproduced:** True

Data fingerprints: `{"DEV": "041656fa1ed2ea4a", "PRE_DEV": "1d4e890ce6263ccc"}`

## Research engineer's reading (2026-11-02)

Venue `mac_sandbox`: run on the Mac by the main session's research agent ahead of the daily cloud engineer, with the cloud routine's scrubbed environment (PATH/locale only, empty fresh HOME, CI=true, ALPHA_BOT_RESEARCH_ONLY=1), fresh free data, 0 Actions minutes. Prereg committed alone before the code and the run; one run.

**Verdict: PASS.** PRE_DEV 1993–2015 @10 bps: excess-of-T-bill Sharpe 0.445 > B1-with-cash 0.424 (+0.021);
CAGR 8.12% > 7.83% (+0.29 pp/yr, the prior said +0.1–0.3); max DD 43.9% ≤ 45.3%; speed limit passes. DEV report
@10 bps: 0.656 vs 0.662 excess Sharpe, CAGR 9.4% vs 9.5% (2022 rate shock: slightly worse). Registry N 542 (+4);
family `riskoff_asset` SPA p 1.00 raw / 0.083 vol-matched (not a bar). Hard-rule 10: no flag.
Meaning: parking B1's de-risked share in short Treasuries instead of T-bills added about 0.3 pp/yr over 23 years with
no deeper drawdown, but it slightly lost in 2016–22, so the gain is regime-dependent. Candidate for a forward test
(added as virtual `b1_shy`); it would replace BIL with SHY in B1's (slot1, and the core's B1 sleeve) risk-off leg only
after a confirmation prereg. Grade **B−** (implementation-level, consistent with the prior, not significance-tested).
