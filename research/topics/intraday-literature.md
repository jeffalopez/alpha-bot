# Intraday: auction fills, overnight drift, flow effects (literature)

> **Last reviewed:** 2026-11-30 (Alpaca bar aggregation vs 23/5; 11-29 scout: 23/5 trading, 0DTE gamma, paper fill readout) · **Re-verify by:** 2027-01-31 (Alpaca order rules; 23/5 launch status); academic findings yearly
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

## Weekly research scout 2026-11-29 (focus: day trading / auctions / fill realism)

**Researched:** 2026-11-29 (catch-up run; fresh search, nothing on these topics in RESEARCH.md before). No trials run.

1. **23/5 US equity trading starts Sun 2026-12-06 (target, pending SIP readiness)** [A for dates/rules: Nasdaq trader
   notice DN2026-8; SEC approval of Nasdaq's night session 2026-04-10; session rules as summarised by Databento, B].
   - Venues at launch: Nasdaq, NYSE Arca, Cboe EDGX, MEMX, 24X; night session 21:00–04:00 ET. If the SIPs miss the
     date, 24X alone may trade overnight from 2027-01-24.
   - **The 09:30 opening and 16:00 closing auctions are unchanged**; the official close is still set at 16:00. No
     auction opens the night session; Nasdaq rejects auction orders at night, Arca rejects MOO/LOC overnight.
   - Overnight trades print with the Form T condition: they count in consolidated volume but **do not update the
     consolidated last sale or daily high/low**; SIP assigns 21:00–24:00 trades to the *next* trade date.
   - Liquidity is thin: ≈ 0.9% of US share volume in Aug 2026 (+359% y/y), 43% of it in ten names.
   - **For the bot:** the labs' CLS→OPG legs and every daily strategy keep the same auction anchors. Two things to
     watch: (a) Alpaca's daily bars after 12-06 (a daily bar's `open` must stay the 09:30 opening print and the
     volume field may now include night trades; our fill_realism `auction_px` reads the official open/close, so it
     is safe if Alpaca keeps the Form T exclusion); (b) the overnight drift (item 2) is now partly tradable
     continuously, which more likely erodes than adds to the remaining close→open premium. No change needed now.
   - **Alpaca bar aggregation (fresh read 2026-11-30, [Alpaca market-data FAQ](https://docs.alpaca.markets/docs/market-data-faq)) [A for Alpaca's
     rules, A for our own baseline]:** bars are built from SIP trades by condition code; the trade's SIP timestamp is
     truncated to the New York day for daily bars. `T` (extended hours, which is how Form T night prints come) adds
     to daily **volume** but sets neither daily open/close nor high/low; *minute* bars do use `T` trades. `U`, `I`
     (odd lot), `Q`/`M` (official open/close markers), `H`, `C`, `N`, `R`, `V`, `W`, `7` never set the open; `Z`,
     `4`, `P`, `G` set daily high/low (open/close only as the day's first trade), which is why a daily high can sit
     above the 09:30–16:00 minute range (NVDA 2026-11-17: 46 bp, a non-minute print). So the 1-min 09:30 open is
     **not** a valid reference: its first trade is often a `T`-flagged print in the first ms of 09:30 (MSFT 11-24:
     minute 490.79 vs daily 490.13, the first `@` round lot; the Nasdaq cross, 490.17, came 1.6 s later). Rebuilt
     from the trade tape with these rules, the daily open matched exactly on 140/140 symbol-days (20 symbols,
     11-17…11-27). **For the bot:** by Alpaca's rules night prints can't move the daily open/high/low/close; the
     monitor's `daily_bar_23x5` check (`monitor/bar_guard.py`) verifies it from 12-07, with a default-off fix flag
     (`ALPHA_BOT_DAILY_OPEN_SOURCE=regular`, `data/session_bars.py`). Side effect to expect: 21:00–24:00 night
     volume lands on that *calendar* day's bar (Alpaca dates by timestamp), not the SIP's next trade date.
2. **0DTE options dampen, not amplify, intraday S&P moves** (Adams et al., "Do S&P500 Options Increase Market
   Volatility? Evidence from 0DTEs", SSRN 5641974, working paper) [C: read via Quantpedia's summary, SSRN blocked].
   Realized S&P vol ≈ 60 bp annualized lower on 0DTE days (pre-2022 Tue/Thu identification); market makers stay net
   **long** gamma on expiry days; higher net gamma predicts lower 10-minute vol, stronger E-mini order-flow reversal
   and *negative* high-frequency momentum (fades within ≈ 1 h). A Princeton thesis (2026-04) also rejects the
   gamma-feedback channel as the main driver. Related: option-*return* momentum papers (Da-Goyenko-Zhang;
   Bali-Goyal-Mörke-Weigert, CFR WP 26-02) are about option returns, out of scope (long-only stocks/ETFs).
   **For the bot:** consistent with item 7 (gamma-driven market intraday momentum) staying ❌; no reason to reopen it.
3. **Closing auctions keep growing in absolute size** [B, vendor/exchange data]: record NYSE close (3.57 bn shares,
   2026-03) and Nasdaq closing cross (Russell recon 2026-06); close share of total volume ≈ 6.6% (Liquidnet, Mar 2026)
   to 9.6% (Rosenblatt, Jun 2026); NYSE D-orders > 55% of its close. **For the bot:** depth at our size (≤ $100k
   legs) was never binding; supports item 1 (auction orders as the cost lever) for live, nothing new for paper.
4. **Our own paper fill-realism readout, month 1 (2026-11-02 → 11-27)** [A as a measurement of Alpaca *paper*,
   B as evidence about live; `reports/slot{4,7}/fill_realism.csv` on `paper-reports`, 157 filled legs]:
   - Paper OPG sells: **11 of 13 logged were partial fills** (mean fill 55%; e.g. TLT 20/253, 34/335), far above the
     documented "random partial 10% of the time" ([broker-alpaca-live](broker-alpaca-live.md)); the remainder is
     repaired by a late `day` sell ≈ 15 min after the open (71 legs, mean +14.5 bp vs the official open, sd 69 bp:
     ordinary post-open drift, not cost). Paper OPG therefore measures the simulator, as concluded for CLS.
   - Late `day`-limit entries vs the official close (72 legs, all filled): median +4.5 bp, mean +7.4 bp, p90 +37 bp
     (≈ 8 min of drift plus the spread) vs the 1 bp/side model. This is the paper venue's cost, not the live CLS cost.
   - **For the bot:** lab P&L on paper is dominated by venue artefacts; the auction cost question can only be
     answered on a live account (GO_LIVE already assumes this). The fill-realism report should keep separating
     OPG-filled and repaired quantities.

Sources: [Nasdaq trader notice DN2026-8](https://www.nasdaqtrader.com/TraderNews.aspx?id=DN2026-8) ·
[Databento: 23/5 trading in US equities](https://databento.com/blog/us-equities-overnight-trading) ·
[Markets Media: Nasdaq aims for 2026-12-06](https://www.marketsmedia.com/nasdaq-aims-to-debut-23-5-trading-on-6-december-2026/) ·
[Harvard CorpGov: NYSE Arca and Nasdaq extended trading](https://corpgov.law.harvard.edu/2026/10/21/nyse-arca-and-nasdaq-to-launch-extended-trading-what-companies-should-consider/) ·
[Quantpedia on Adams et al. 0DTE](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/) ·
[Princeton thesis 2026 (0DTE)](https://theses-dissertations.princeton.edu/entities/publication/61115cd1-cb09-4a8b-9230-ff488fc2a386) ·
[Bali et al. CFR WP 26-02](https://ideas.repec.org/p/zbw/cfrwps/336775.html) ·
[Rosenblatt Jun 2026 volumes](https://www.rblt.com/market-structure-reports/us-securities-volumes-june-2026) ·
[Liquidnet Q2 2026](https://www.liquidnet.com/expert-insights/iliquidity-landscape-us-edition-q2-2026-market-structure-outlook) ·
[Alpaca paper trading docs](https://docs.alpaca.markets/docs/paper-trading)
