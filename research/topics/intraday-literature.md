# Intraday: auction fills, overnight drift, flow effects (literature)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** 2027-01-31 (Alpaca order rules); academic findings yearly
> **Grade summary:** B mostly; audit: the overnight drift has about vanished since 2021 (by its authors' account)
> **Related slots:** slot4 and slot7 day-trade labs
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Intraday round 2: auction fills, overnight drift, and flow effects".

## Intraday round 2: auction fills, overnight drift, and flow effects

**Researched:** 2026-10-31 (fresh web search, full text of Baltussen-Da-Soebhag 2025) · **Audit 2026-11-01**
(primary papers, NY Fed, exchange/Alpaca docs; ✎ = corrected, [A/B/C] = grade; details in
`research/audit/2026-11_literature_intraday_altdata_audit.md`) · **Re-verify by:** 2027-01-31 for Alpaca
order rules; academic findings yearly. **Audit headline: the overnight drift behind R2I-2 and the labs has
≈ vanished since 2021 by its authors' own account (item 2); Lou-Polk-Skouras was mis-cited (item 3).**

**Question:** round 1 found intraday edges of ≈ 5–8 bp against ≈ 5 bp costs. Are there
intraday-style edges > 10 bp a trade, or with very low turnover, that still work after 2015?
Can we trade more cheaply? Ranked by usefulness to this bot:

1. **Auction orders are the main cost lever.** [A, Alpaca docs]
   - Alpaca `time_in_force="opg"` / `"cls"` route to the primary exchange's auction. OPG is rejected
     09:28–19:00 ET, CLS 15:50–19:00; whole shares only. Exchange cutoffs are later (Arca MOC to 15:59,
     Nasdaq 15:55), so Alpaca's 15:50 binds.
   - No spread is crossed; SEC fee on sells ✎ ≈ 0.21 bp (FY2026 $20.60/M; was 0.28); impact ≈ 0 at $100k.
     ✎ **But the auction price isn't free:** closing prices deviate from the midquote and revert overnight
     (item 11) [A], and ETF close→open returns are inflated by more than 6%/yr by imbalances and wide
     overnight spreads (Lachance, JFM 2021) [A]. Daily-bar overnight returns overstate what auction
     orders capture; our 1 bp/side base is optimistic.
   - **Caveat: Alpaca *paper* fills OPG/CLS like market orders** at the bid/ask, not the auction price
     (✎ forum reports only [B]; the paper docs are silent on auctions).
   - Our check: the SIP daily `open` matches the first minute's open within 0.2 bp, and the
     daily `close` is the official close. Daily bars can therefore price auction fills.
2. **Overnight drift, conditional (Boyarchenko-Larsen-Whelan 2023, RFS)** [A in sample, **C today**].
   - Close → open earns more than half the E-mini S&P return (✎ 1998–2020, 3.6% of 5.9%/yr), mostly
     at 2–3 a.m. ET (European open; also Bondarenko-Muravyev, JFQA 2023 [A]).
   - Concentrated after end-of-day sell-offs, ✎ measured as *signed futures volume* 15:15–16:15 (not a
     price return): ✎ ≈ +17%/yr overnight (not "+20%"); after buy imbalances the reversal is ✎ "much
     more modest" (not negative). It scales with VIX (≈ 0 at VIX 12).
   - Mechanism: dealers who absorbed the selling are paid for holding inventory overnight.
   - ✎ **Decay:** BLW, "The Disappearing Overnight Drift" (NY Fed, 2026-07-01): 2021–2025 the 2–3 a.m.
     return ≈ 0 in ES, NQ and YM; closing-imbalance dispersion fell 6.5% → 2.9% and the link "much
     narrower". The NightShares overnight ETFs (NSPY/NIWM) closed after 14 months.
   - Tradable with one CLS buy and one OPG sell. → **R2I-2** (our SPY/QQQ 15:00 → 15:50 return is a
     price *proxy* for BLW's volume signal; its DEV edge leaned on 2020).
3. **Unconditional overnight ("night trading")** (Cliff-Cooper-Gulen 2008 [B]; Lou-Polk-Skouras
   JFE 2019 [A]; Knuteson, self-published [C]).
   - Cliff-Cooper-Gulen (1993–2006): overnight beat daytime in all 14 ETFs studied.
   - ✎ **Lou-Polk-Skouras don't say the market's intraday return is ≈ 0.** Their result is
     cross-sectional (momentum earns overnight, other anomalies intraday); with an opening VWAP ≈ 40%
     of the equity premium is intraday, and "all overnight" is partly an ETF-open artefact.
   - ✎ No paper documents a Treasury overnight drift (Hendershott-Livdan-Rösch, JFE 2020 [A]: beta is
     priced overnight only).
   - Alpha Architect (SPY 1993–2020): the edge holds gross and net in sample but is
     statistically weak, and smaller after 2000.
   - Pays 2 sides every day. → **R2I-1** (the baseline for R2I-2).
4. **Calendar rebalancing flows (Harvey-Mazzoleni-Melone 2025)** [B].
   - About $20T follows fixed stock/bond targets. When stocks are overweight, equity returns are about
     **−17 bp** (bonds +3 bp), ✎ resolving within ≈ two weeks (EDHEC 2026 slides; "next day" not
     confirmed). Strongest in the last week of the month.
   - Long-only reading: own SPY into month-end only when stocks lagged bonds month-to-date. → **R2I-3.**
5. **Turn of the month.**
   - Long-run evidence (1980–2024 rule: buy the close of T−1, sell the close of day 3)
     persists. Post-ETF work finds it concentrated in the first day of the month. [B]
   - Only 24 sides a year, so it's cost-insensitive. → **R2I-4.**
6. **Cross-sectional end-of-day reversal (Baltussen-Da-Soebhag 2025)** [A].
   - Stocks that fell from the open to 15:30 rebound in the last 30 minutes: **3.78 bp/day**
     VW L-S (t 10.7; 1993–2019); ✎ 3.41 bp is a six-factor alpha in the top size quintile.
   - ✎ The authors: "might not be exploitable by many investors after transaction costs". ❌
7. **Leveraged-ETF and gamma end-of-day flows.**
   - LETF rebalancing explains about ⅓ of late-day volatility (2006–2011, Rodier et al.); Barbon et al.:
     the sign is set by dealer gamma (paid OptionMetrics data). Market-level intraday momentum
     (✎ Gao-Han-Li-Zhou JFE 2018, SPY 1993–2013 [A]; Baltussen-Da-Lammers-Martens JFE 2021, gamma-driven
     [A]) has no peer-reviewed post-2013 test; our round 1 found ≈ 0 net. ❌
8. **Pre-FOMC drift:** it disappeared after 2015 (Kurov-Wolfe-Gilbert 2021, FRL) [B]. ❌
9. **Opening-gap fade / gap fill:** there are only blog base rates. ❌
10. **ORB / Zarattini follow-ups:** no spread, no slippage, 4× leverage; an independent 2015–2026
    replication on five indices nets ≈ 0. ❌
11. **Closing-auction price pressure reverses overnight** (Bogousslavsky-Muravyev, ✎ "Who trades at the
    close?", JFM 66, 2023; stocks 2010–2018) [A]. Deviations from the midquote revert half soon after
    the close and fully overnight. It supports the R2I-2 mechanism and warns that buying in the close
    auction on heavy-buy days pays that pressure.
12. ✎ **Month-end Treasury returns** (Hartley-Schwarz, Wharton WP 2019, 1990–2018) [B]: Treasuries earn
    their excess return in the last few days of the month (≈ 20–25 bp/month at 10y) from index-extension
    rebalancing; post-2018 evidence is blog-level. Needs a multi-night hold with a CLS exit
    (draft `research/prereg/draft_20261101_tlt_month_end.md`).

**What it means for the bot:** auction fills plus ≤ 1 round trip a day (or monthly) is the
only way intraday-style ideas clear costs. **Tested as R2I-1 … R2I-5. Nothing graduated**
([results](results-intraday.md#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)). ✎ **Audit: all six slot4/slot7
lab sleeves grade C as edges** (decayed conditional drift; an unconditional drift partly due to the ETF
open; no primary support for `r_spy`, `o_iwm`, `o_tlt`). They stay useful as auction-fill meters and decay
monitors, the labs' stated purpose.

Sources: [Baltussen-Da-Soebhag EOD reversal](https://academicweb.nd.edu/~zda/EOD.pdf) ·
[Barbon et al. LETF/options flows](https://papers.ssrn.com/abstract=3925725) ·
[LETF end-of-day (CXO)](https://www.cxoadvisory.com/?p=22247) ·
[BLW: The Disappearing Overnight Drift (2026)](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) ·
[BLW staff report](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf) ·
[Lou-Polk-Skouras](https://personal.lse.ac.uk/polk/research/TugOfWar.pdf) ·
[Lachance JFM 2021](https://ideas.repec.org/a/eee/finmar/v52y2021ics138641812030032x.html) ·
[Overnight costs (Alpha Architect)](https://alphaarchitect.com/trading-costs-wipe-out-the-overnight-return-anomaly/) ·
[Harvey et al. slides (EDHEC)](https://www.edhec.edu/sites/default/files/2026-03/slides_EDHEC_Michele%20Mazzoleni%20%281%29.pdf) ·
[TOM 1980–2024](https://www.etftrends.com/etf-strategist-channel/turn-month-effect/) ·
[Pre-FOMC drift disappearing](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) ·
[ORB replication](https://www.mql5.com/en/blogs/post/776235) ·
[Bogousslavsky-Muravyev (JFM)](https://ideas.repec.org/a/eee/finmar/v66y2023ics1386418123000502.html) ·
[Hartley-Schwarz](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2019/12/17-19.Schwarz.pdf) ·
[Alpaca OPG/CLS rules](https://docs.alpaca.markets/docs/orders-at-alpaca) ·
[Alpaca paper OPG/CLS fills](https://forum.alpaca.markets/t/accurate-opg-and-cls-prices-for-paper-trading/3762)

## Turn of the month: long-history and international evidence (queue refill, 2026-11-02)

**Researched:** 2026-11-02 by a research agent (fresh search; only the abstract and the FAJ/Purdue listing pages were
readable, so the grade is **C** by the abstract-only rule) · for queue entry `tom-oos`.

- **McConnell & Xu, "Equity Returns at the Turn of the Month", *FAJ* 64(2): 49–64 (2008)** [C, abstract]: TOM =
  last trading day of the month through the 3rd trading day of the next (4 days). CRSP 1926–2005: the average daily
  value-weighted (equal-weighted) US return over the TOM is 0.15% (0.22%); **all of the US excess market return
  1987–2005 (and 1897–2005) came in the TOM window**, the other days earned ≈ 0. 1987–2005 is out of sample for
  Lakonishok & Smidt (1988, DJIA 1897–1986). Present in **31 of 35 countries**, all size groups; not explained by
  volume or fund flows. [Purdue CIBER WP 43](https://docs.lib.purdue.edu/ciberwp/43),
  [RePEc](https://ideas.repec.org/a/taf/ufajxx/v64y2008i2p49-64.html).
- Seen by us: R2I-4 (SPY, auction fills, DEV 2016–2022, +2.7%/yr, Sharpe 0.38, mostly 2020) → [results-intraday](results-intraday.md).
- **For the bot:** an honest out-of-sample test for us is pre-2016 US (Ken French daily, 1928–1992; PRE_DEV 1993–2015)
  and the 7 country ETFs 2000–2022 (mostly after McConnell-Xu's 2005 end). Costs matter: 24 sides/yr at 10 bps ≈ 2.4%/yr
  against a ≈ 7%/yr gross TOM premium. Risk-adjusted claim only (≈ 25% of days invested) → `research/prereg/draft_20261102_tom-oos.md`.
