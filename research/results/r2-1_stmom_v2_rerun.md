# R2-1 `stmom_top500_long`: one re-run on the v2 (survivorship-complete) universe

Date: 2026-11-01. Follow-up (c) of `research/audit/2026-11_own_research_audit.md` (§1 row 9, §5): R2-1's only DEV
evidence was on the v1 top-500 universe, which lacks the EDGAR dead tickers. DEV only (2016–2022); no 2023+ data.

## What was run

- Script: `scripts/rerun_stmom_v2.py`, run once with logging. Registry row: `kind="rerun"` (not a trial, so N stays
  297), universe `alpaca_top500v2_mdv60_px5_2026-10-30+haircut30`, `returns_hash` `b53cc37f0ca91782`.
- Frozen spec, unchanged from `research/prereg/round2_stmom.md` and `scripts/run_round2.py`: same class and params
  (`skip_last` 3, `min_sessions` 15, 5% cap), 5 bps, the same `build_stmom_inputs` and the same $5 / −30% delisting
  haircut as R2-1 and A1-on-v2.
- The only change is the input universe, `load_universe(500, tag="v2")`. CIKs and SIC 6000–6999 flags come from the
  `stock_inputs.resolve_ciks` build of the same 2026-10-30 snapshot (`explore/smallmid/inputs.pkl`). That map agrees
  with the v1 map on every name the two share. Coverage: 1,007 of 1,033 DEV members have a CIK (v1: 978 of 999). The
  names with no CIK (AMSG, BBIG, JAH, plus foreign filers) have no share count, so the strategy can't select them,
  the same as in v1.
- v2 adds 39 dead names to the DEV membership: 208 of 41,000 member-months (0.5%). The book held 24 of them at some
  point (BHI, CLVS, CSC, CVC, ENDP, ETE, GXP, HAR, HOT, JUNO, KITE, MDVN, MSCC, PNRA, RAX, RSPP, SCTY, SNI, TSO, TWC,
  TYC, WFT, WNR, WWAV).

## Before / after (DEV 2016-03-31 → 2022-12-30, 1,701 days, 5 bps)

| | v1 (rerun row, hash b4bb6ae0…) | v2 (this rerun) | SPY |
|---|---|---|---|
| Sharpe (rf = 0) | 0.5197 | **0.5206** | 0.6863 |
| Sharpe excess of T-bills | 0.4694 | **0.4703** | 0.6250 |
| CAGR | 9.66% | 9.68% | 11.70% |
| Max drawdown | −34.24% | −34.24% | |
| Annual turnover | 14.91 | 14.93 | |
| Active return vs SPY | −0.99%/yr | −0.98%/yr | |
| PSR(excess over SPY), bar ≥ 0.80 | 0.404 ❌ | 0.405 ❌ | |
| Speed limit at 10 bps (excess basis) | cost 0.141 vs limit −0.006 ❌ | cost 0.142 vs limit −0.005 ❌ | |
| 2019–22 Sharpe | 0.550 | 0.550 | 0.669 |

The daily returns correlate at 0.9999 with the v1 series (the gap: 0.33%/yr tracking, mean +0.01%/yr).

## Verdict

**There was no survivorship bias to worry about here.** With the dead tickers added, every number moves by ≤ 0.001
Sharpe and R2-1 fails the same pre-registered bars (PSR, speed limit). The audit's caveat "STMOM evidence is
v1-universe only" can be closed: grade **C (no edge vs SPY)** stands, now on the survivorship-complete universe. slot2
stays a learning slot (no config change).
