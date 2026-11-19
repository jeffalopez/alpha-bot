# ETF creation/redemption flow reversal (EFR-1, SPDR sectors)

*Last reviewed:* 2026-11-19 · *Re-verify by:* 2027-05-19 (SSGA file timing and format) · *Grade summary:* source
timing A (live file + HTTP header, one observation); mechanism B (BDR 2017 draft read; final RF 2021 version
paywalled, abstract only); our test A (pre-registered, 12 logged rows) · *Related slots:* none.

Research source: fresh search 2026-11-19 (RESEARCH.md had only sweep_2026-11 #12's one-line note and the G5 archive
row). Results: [research/results/etf-flow-reversal.md](../results/etf-flow-reversal.md).

## The literature (Brown, Davies & Ringgenberg)

- **Paper:** "ETF Arbitrage, Non-Fundamental Demand, and Return Predictability", Review of Finance 25(4) 2021,
  937-972 (abstract: long low-flow / short high-flow ETFs earns 1.1-2.0%/month). Read: the 2017-12 draft "ETF
  Arbitrage and Return Predictability" (AEA 2018 programme PDF) [B].
- **Measure:** monthly % change in shares outstanding (net AP creations − redemptions). Monthly on purpose: funds
  use T or T+1 accounting for creations, the convention changed over time and is not public, and APs can delay
  creation up to T+6 (Evans-Moussawi-Pagano-Sedunov) [B].
- **Findings (2007-16, 1,707 ETFs):** next-month returns fall across flow deciles; event-time gap ≈ 1% that reverses
  over 1-3 months; D10 (inflows) −1.0 to −1.6%/month vs D1 (Table 6). **Driven by levered/inverse ETFs**; unlevered
  D1 − D10 ≈ 0.19%/month (2.3%/yr). **Sector-equity ETFs:** D1 × Sector −0.68 (t −1.5), D10 × Sector +1.02 (t 2.3),
  i.e. roughly no effect left for sector funds (Table 7) [B].
- **What it means for us:** the free SPDR history makes a test possible, but the paper itself predicts ≈ 0 for
  big sector funds. Prior: probably fails.

## Data and timing (State Street NAV history)

- File: `navhist-us-en-<t>.xlsx` (see [forward-data-archive](forward-data-archive.md) #2): Date, NAV, Shares
  Outstanding, Total Net Assets. **History starts 2006-05-31** for SPY and the 9 original sector SPDRs (not 1998).
  It is the issuer's current, possibly restated, history (no as-of vintages; the G5 archive adds those from 2026-11).
- **Publication lag [A, one observation]:** HTTP Last-Modified 2026-11-18 06:01 UTC (01:01 ET), newest row
  2026-11-17; a fetch at 23:04 ET on 11-18 still showed 11-17. A row dated t is public before the t+1 open, never on
  t. EFR-1 uses rows dated ≤ the previous session (lag 1) and checked lag 2. Re-check against archive `fetched_utc`
  stamps at the 2026-12 roll-over.
- **Quality:** no splits or re-basing 2006-22; one broken row in every fund on 2014-10-07 (TNA ≠ NAV × shares by up
  to 90%, share spike reversed next day); one-day share spikes in XLB/XLF/XLY 2006-07 (small funds). Point-in-time
  cleaning used: drop rows with |TNA/(NAV × shares) − 1| > 1%, then median of the last 3 rows
  (`data/ssga_shares.py`).

## Our test (EFR-1, 2026-11-19): ❌ FAIL

50% SPY + 50% in the 3 sectors with the largest 1-month share outflows, monthly, 10 bps. Primary window pooled
2006-08 → 2022-12 (G3 rule: longest history): CAGR 8.15% vs SPY 9.04% (−0.78 pp/yr, t −0.85), turnover 8.4×, SPA p
0.73 over 5 configs, rank IC +0.009 (t 0.35). PRE_DEV +0.43 pp, DEV −2.45 pp. Equal-weight-sector control +0.16 pp.
Lag-0 look-ahead placebo no better (−0.45 pp): no timing artefact. **Closed for sector SPDRs.** Not "underpowered":
the point estimate is negative and the IC ≈ 0.

## Sources

- Brown, Davies, Ringgenberg, RF 2021: [RePEc](https://ideas.repec.org/a/oup/revfin/v25y2021i4p937-972..html) ·
  [revfin.org](https://revfin.org/?p=2019) · 2017 draft: [AEA 2018 programme](https://www.aeaweb.org/conference/2018/preliminary/paper/HGzHsdRe)
- State Street NAV history (live file and headers, 2026-11-18): https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xlk.xlsx
